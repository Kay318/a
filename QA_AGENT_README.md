# Universal QA Agent - prototype

This is a synchronous, single-process QA workflow core. It is independent of NOVA and uses only the Python standard library at runtime. It is a prototype, not a production-ready agent.

## Run tests

From this directory with Python 3.10 or newer:

PYTHONPATH=src python3 -m unittest discover -s tests -v

## Flow

Register capabilities with names, parameter types (str, int, bool), descriptions and nonempty source IDs. A proposal provider implements propose(goal, capabilities) and returns JSON containing only a steps array. Each step has tool and args; argument names and types must match the registered capability.

QAAgent.prepare(goal, target, key) validates the proposal and returns a Review with candidate, diff, hashes, version, status and expiry. The target is a relative POSIX path. The key is an in-memory idempotency key. Inspect the diff before deciding.

QAAgent.decide(operation_id, version, True) checks expiry, policy and base/candidate hashes, then writes the candidate through the workspace adapter. False rejects it; cancel(operation_id, version) cancels it. Only a succeeded operation exposes approved_plan.

PlanRunner receives a mapping from capability names to trusted host callables. run(agent, operation_id) invokes the approved structured steps in order without executing the generated script. It stops on the first exception and returns a RunResult. A claim is one-shot only within that runner instance.

See tests/test_core.py for runnable mock examples of review, approval, handler dispatch and a workspace adapter. MockProvider and MockWorkspace do not call a model or persist files.

## Company integration

Implement ProposalProvider.propose for the company model or planner. Return the strict JSON shape illustrated by GOOD in tests/test_core.py. Keep model output and retrieved text untrusted; never treat them as approval.

Implement Workspace.read(path) returning a string or None, and Workspace.write(path, content). The host must enforce path confinement, permissions and atomic conflict handling. The prototype check-then-write is not atomic. Bind each approved capability to a narrowly scoped, trusted handler in PlanRunner. Start with simulations and contract tests before connecting real systems.

MarkdownWikiProvider(root, allowlist) offers a separate local Markdown search with source hashes and an approximate token budget. It is not automatically wired to the proposal provider and is not a multi-user security boundary.

## Limits

No company model, NOVA API, device adapter, web UI or durable database is supplied. There is no authentication, authorization, audit log, sandbox, timeout, retry, cancellation of running handlers, distributed locking or durable exactly-once execution. State and claims vanish on restart; multiple runners can execute the same operation. Workspace and handlers are trusted and execute in the host process. Do not use this prototype on production systems without those controls, atomicity and integration testing.
## Offline demo

PYTHONPATH=src python3 example_qa.py

The demo auto-approves a synthetic proposal and invokes only a mock handler. It does not contact a model or a device.

A production design must coordinate the stale check and write with all writers, or change the workspace contract to support an atomic compare-and-swap. The current read/write protocol alone cannot guarantee that.
