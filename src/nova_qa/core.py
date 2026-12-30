# QA proposal workflow prototype; trusted adapters are supplied by the host.
from __future__ import annotations
import ast
import difflib
import hashlib
import json
import keyword
import time
import uuid
from typing import Any, NamedTuple, Protocol

class QAError(ValueError):
    pass

class Capability(NamedTuple):
    name: str
    description: str
    parameters: dict[str, str]
    source_id: str

class ProposalProvider(Protocol):
    def propose(self, goal: str, capabilities: list[Capability]) -> str: ...

class MockProvider:
    def __init__(self, response: str):
        self.response = response
    def propose(self, goal: str, capabilities: list[Capability]) -> str:
        return self.response
class Workspace(Protocol):
    def read(self, path: str) -> str | None: ...
    def write(self, path: str, content: str) -> None: ...


class MockWorkspace:
    """In-memory only; not an OS filesystem or an isolation boundary."""
    def __init__(self, files: dict[str, str] | None = None):
        self.files = dict(files or {})
    def read(self, path: str) -> str | None:
        return self.files.get(path)
    def write(self, path: str, content: str) -> None:
        self.files[path] = content

def _hash(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()

def _path(path: str) -> str:
    if not isinstance(path, str) or not path or path.startswith('/') or '\\' in path:
        raise QAError('target must be a relative POSIX path')
    if any(part in ('', '.', '..') for part in path.split('/')) or ':' in path:
        raise QAError('unsafe target path')
    return path

def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise QAError('duplicate JSON key')
        result[key] = value
    return result

def _validate(raw: str, registry: dict[str, Capability]) -> list[dict[str, Any]]:
    if not isinstance(raw, str) or len(raw) > 32768:
        raise QAError('proposal too large')
    try:
        obj = json.loads(raw, object_pairs_hook=_unique_pairs)
    except (ValueError, TypeError) as exc:
        raise QAError('invalid JSON') from exc
    if type(obj) is not dict or set(obj) != {'steps'} or type(obj['steps']) is not list:
        raise QAError('expect a steps array')
    if not 1 <= len(obj['steps']) <= 20:
        raise QAError('step count out of bounds')
    for step in obj['steps']:
        if type(step) is not dict or set(step) != {'tool', 'args'}:
            raise QAError('invalid step')
        name, args = step['tool'], step['args']
        if not isinstance(name, str) or name not in registry:
            raise QAError('unknown tool')
        cap = registry[name]
        if type(args) is not dict or set(args) != set(cap.parameters):
            raise QAError('argument names mismatch')
        for key, kind in cap.parameters.items():
            value = args[key]
            types = {'str': str, 'int': int, 'bool': bool}
            if kind not in types or type(value) is not types[kind]:
                raise QAError('argument type mismatch')
            if isinstance(value, str) and len(value) > 1000:
                raise QAError('argument too long')
    return obj['steps']

def _script(steps: list[dict[str, Any]]) -> str:
    lines = []
    for step in steps:
        args = ', '.join(k + '=' + repr(v) for k, v in sorted(step['args'].items()))
        lines.append(step['tool'] + '(' + args + ')')
    result = '\n'.join(lines) + '\n'
    tree = ast.parse(result, mode='exec')
    for node in tree.body:
        if not isinstance(node, ast.Expr) or not isinstance(node.value, ast.Call):
            raise QAError('invalid script')
        call = node.value
        if not isinstance(call.func, ast.Name) or call.args:
            raise QAError('invalid call')
        if any(k.arg is None or not isinstance(k.value, ast.Constant) for k in call.keywords):
            raise QAError('invalid literal')
    return result

class Review(NamedTuple):
    operation_id: str
    status: str
    version: int
    target: str
    candidate: str
    diff: str
    plan_hash: str
    candidate_hash: str
    base_hash: str
    policy_version: str
    expires_at: float

class QAAgent:
    # Synchronous single-process prototype; host adapters are trusted.
    def __init__(self, capabilities: list[Capability], provider: ProposalProvider,
                 workspace: Workspace, policy_version: str = 'mock-v1',
                 max_tokens: int = 2048, clock=time.monotonic):
        if not callable(getattr(workspace, 'read', None)) or not callable(getattr(workspace, 'write', None)):
            raise QAError('workspace must provide read and write')
        self.registry = {}
        for cap in capabilities:
            if (not cap.name.isidentifier() or keyword.iskeyword(cap.name)
                or cap.name in self.registry or not cap.source_id):
                raise QAError('invalid capability')
            for name, kind in cap.parameters.items():
                if not name.isidentifier() or keyword.iskeyword(name) or kind not in ('str', 'int', 'bool'):
                    raise QAError('invalid parameter schema')
            self.registry[cap.name] = Capability(cap.name, cap.description, dict(cap.parameters), cap.source_id)
        self.provider = provider
        self.workspace = workspace
        self.policy_version = policy_version
        self.max_tokens = max_tokens
        self.clock = clock
        self._ops = {}
        self._keys = {}
        self._plans = {}

    def prepare(self, goal: str, target: str, key: str, ttl: float = 300) -> Review:
        target = _path(target)
        if not isinstance(goal, str) or not goal.strip() or not key or ttl <= 0:
            raise QAError('goal, key and positive TTL required')
        registry = list(self.registry.values())
        if not registry:
            raise QAError('no capabilities with evidence')
        estimate = (len(goal) + len(repr(registry)) + 3) // 4
        if estimate > self.max_tokens:
            raise QAError('context budget exceded')
        request_hash = _hash([goal, target, registry, self.policy_version])
        if key in self._keys:
            old_hash, op_id = self._keys[key]
            if old_hash != request_hash:
                raise QAError('idempotency conflict')
            return self._ops[op_id]
        raw = self.provider.propose(goal, registry)
        steps = _validate(raw, self.registry)
        candidate = _script(steps)
        base = self.workspace.read(target)
        diff = ''.join(difflib.unified_diff((base or '').splitlines(True),
                       candidate.splitlines(True), fromfile=target, tofile=target))
        op_id = uuid.uuid4().hex
        review = Review(op_id, 'WAITING_APPROVAL', 1, target, candidate, diff,
                        _hash(steps), _hash(candidate), _hash(base),
                        self.policy_version, self.clock() + ttl)
        self._ops[op_id] = review
        self._plans[op_id] = json.dumps(steps)
        self._keys[key] = (request_hash, op_id)
        return review

    def get(self, operation_id: str) -> Review:
        try:
            return self._ops[operation_id]
        except KeyError as exc:
            raise QAError('unknown operation') from exc

    def decide(self, operation_id: str, expected_version: int, approve: bool) -> Review:
        review = self.get(operation_id)
        if review.status != 'WAITING_APPROVAL' or review.version != expected_version:
            raise QAError('state or version conflict')
        if type(approve) is not bool:
            raise QAError('approval must be boolean')
        status = 'REJECTED'
        if self.clock() >= review.expires_at:
            status = 'EXPIRED'
        elif (review.policy_version != self.policy_version
              or review.base_hash != _hash(self.workspace.read(review.target))
              or review.candidate_hash != _hash(review.candidate)):
            status = 'STALE'
        elif approve:
            self.workspace.write(review.target, review.candidate)
            status = 'SUCCEEDED'
        review = review._replace(status=status, version=review.version + 1)
        self._ops[operation_id] = review
        return review

    def cancel(self, operation_id: str, expected_version: int) -> Review:
        review = self.get(operation_id)
        if review.status != 'WAITING_APPROVAL' or review.version != expected_version:
            raise QAError('state or version conflict')
        review = review._replace(status='CANCELLED', version=review.version + 1)
        self._ops[operation_id] = review
        return review

    def approved_plan(self, op):
        review = self.get(op)
        if review.status != 'SUCCEEDED':
            raise QAError('not approved')
        steps = json.loads(self._plans[op])
        if _hash(steps) != review.plan_hash:
            raise QAError('plan changed')
        return steps