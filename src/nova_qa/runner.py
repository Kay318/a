# Synchronous in-process dispatch. Handlers are supplied by the host.
from threading import Lock
from typing import Any, Callable, NamedTuple
from .core import QAAgent, QAError

class RunResult(NamedTuple):
    status: str
    completed: int
    values: tuple[Any, ...]
    failed_index: int | None
    error_type: str | None

class PlanRunner:
    # One-shot per instance; no isolation, retries, or durable state.
    def __init__(self, handlers: dict[str, Callable[..., Any]]):
        if any(not isinstance(name, str) or not callable(fn) for name, fn in handlers.items()):
            raise QAError('invalid handler registry')
        self._handlers = dict(handlers)
        self._claimed = set()
        self._lock = Lock()
    def run(self, agent: QAAgent, operation_id: str) -> RunResult:
        steps = agent.approved_plan(operation_id)
        if any(step['tool'] not in self._handlers for step in steps):
            raise QAError('missing handler')
        with self._lock:
            if operation_id in self._claimed:
                raise QAError('operation already claimed')
            self._claimed.add(operation_id)
        values = []
        for index, step in enumerate(steps):
            try:
                values.append(self._handlers[step['tool']](**step['args']))
            except Exception as exc:
                return RunResult('FAILED', len(values), tuple(values), index, type(exc).__name__)
        return RunResult('SUCCEEDED', len(values), tuple(values), None, None)
