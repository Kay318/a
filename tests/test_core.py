import json
import unittest
from nova_qa.core import Capability, MockProvider, MockWorkspace, QAAgent, QAError
from nova_qa.runner import PlanRunner


GOOD = json.dumps({'steps': [{'tool': 'search', 'args': {'query': 'coffee'}}]})
CAPS = [Capability('search', 'Synthetic search', {'query': 'str'}, 'fixture-v1')]

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.workspace = MockWorkspace()
        self.now = 100.0

    def make(self, response=GOOD, **options):
        return QAAgent(CAPS, MockProvider(response), self.workspace,
                       clock=lambda: self.now, **options)

    def test_happy_path_and_idempotency(self):
        agent = self.make()
        review = agent.prepare('search', 'workspace/test.py', 'key')
        self.assertEqual(review.status, 'WAITING_APPROVAL')
        self.assertIn("+search(query='coffee')", review.diff)
        self.assertIsNone(self.workspace.read('workspace/test.py'))
        self.assertEqual(agent.prepare('search', 'workspace/test.py', 'key'), review)
        with self.assertRaises(QAError):
            agent.prepare('another', 'workspace/test.py', 'key')
        result = agent.decide(review.operation_id, review.version, True)
        self.assertEqual(result.status, 'SUCCEEDED')
        self.assertEqual(self.workspace.read(review.target), review.candidate)
        with self.assertRaises(QAError):
            agent.decide(review.operation_id, review.version, True)

    def test_invalid_proposals(self):
        cases = ['{', '{"steps": [], "steps": []}',
                 json.dumps({'steps': [{'tool': 'unknown', 'args': {}}]}),
                 json.dumps({'steps': [{'tool': 'search', 'args': {'query': 1}}]}),
                 json.dumps({'steps': [{'tool': 'search', 'args': {'query': 'x', 'extra': 1}}]})]
        for raw in cases:
            with self.subTest(raw=raw), self.assertRaises(QAError):
                self.make(raw).prepare('goal', 'test.py', 'key')

    def test_path_and_budget_fail_closed(self):
        for path in ('../safe.py', '/tmp/test.py', 'a/../x', 'C:/x', 'a\\\\x'):
            with self.subTest(path=path), self.assertRaises(QAError):
                self.make().prepare('goal', path, path)
        with self.assertRaises(QAError):
            self.make(max_tokens=1).prepare('goal', 'safe.py', 'key')
        with self.assertRaises(QAError):
            QAAgent([], MockProvider(GOOD), self.workspace).prepare('goal', 'safe.py', 'key')

    def test_stale_expire_reject_and_cancel(self):
        agent = self.make()
        stale = agent.prepare('goal', 'a.py', '1')
        self.workspace.write('a.py', 'changed')
        self.assertEqual(agent.decide(stale.operation_id, 1, True).status, 'STALE')
        expired = agent.prepare('goal', 'b.py', '2', ttl=1)
        self.now += 1
        self.assertEqual(agent.decide(expired.operation_id, 1, True).status, 'EXPIRED')
        rejected = agent.prepare('goal', 'c.py', '3')
        self.assertEqual(agent.decide(rejected.operation_id, 1, False).status, 'REJECTED')
        cancelled = agent.prepare('goal', 'e.py', '4')
        self.assertEqual(agent.cancel(cancelled.operation_id, 1).status, 'CANCELLED')
        self.assertIsNone(self.workspace.read('b.py'))
        self.assertIsNone(self.workspace.read('c.py'))
        self.assertIsNone(self.workspace.read('e.py'))

    def test_provider_is_replaceable(self):
        class Other:
            def propose(self, goal, capabilities):
                return GOOD
        agent = QAAgent(CAPS, Other(), self.workspace)
        self.assertEqual(agent.prepare('goal', 'x.py', 'key').status, 'WAITING_APPROVAL')

    def test_approved_plan_is_guarded_and_copied(self):
        agent = self.make()
        review = agent.prepare('goal', 'plan.py', 'new')
        with self.assertRaises(QAError):
            agent.approved_plan(review.operation_id)
        agent.decide(review.operation_id, review.version, True)
        steps = agent.approved_plan(review.operation_id)
        self.assertEqual(steps[0]['tool'], 'search')
        steps[0]['args']['query'] = 'tampered'
        self.assertEqual(agent.approved_plan(review.operation_id)[0]['args']['query'], 'coffee')
        agent._plans[review.operation_id] = '[]'
        with self.assertRaises(QAError):
            agent.approved_plan(review.operation_id)
    def test_runner_guard_and_one_shot(self):
        agent = self.make()
        review = agent.prepare('goal', 'plan.py', 'runner')
        calls = []
        runner = PlanRunner({'search': lambda query: calls.append(query) or query.upper()})
        self.assertRaises(QAError, runner.run, agent, review.operation_id)
        agent.decide(review.operation_id, review.version, True)
        self.assertRaises(QAError, PlanRunner({}).run, agent, review.operation_id)
        result = runner.run(agent, review.operation_id)
        self.assertEqual((result.status, result.completed, result.values), ('SUCCEEDED', 1, ('COFFEE',)))
        self.assertRaises(QAError, runner.run, agent, review.operation_id)
        self.assertEqual(calls, ['coffee'])

    def test_runner_stops_on_failure(self):
        response = json.dumps({'steps': [{'tool': 'search', 'args': {'query': 'x'}}] * 3})
        agent = self.make(response=response)
        review = agent.prepare('goal', 'fail.py', 'failure')
        agent.decide(review.operation_id, review.version, True)
        calls = []
        runner = PlanRunner({'search': lambda query: calls.append(query) or 1 / (2 - len(calls))})
        result = runner.run(agent, review.operation_id)
        self.assertEqual((result.status, result.completed, result.failed_index, result.error_type), ('FAILED', 1, 1, 'ZeroDivisionError'))
        self.assertEqual(calls, ['x', 'x'])
        self.assertRaises(QAError, runner.run, agent, review.operation_id)
    def test_workspace_adapter(self):
        from types import SimpleNamespace
        store = {}
        workspace = SimpleNamespace(read=lambda path: store.get(path), write=lambda path, content: store.__setitem__(path, content))
        self.assertRaises(QAError, QAAgent, CAPS, MockProvider(GOOD), object())
        agent = QAAgent(CAPS, MockProvider(GOOD), workspace, clock=lambda: 100.0)
        review = agent.prepare('goal', 'adapter.py', 'adapter')
        self.assertEqual(store, {})
        agent.decide(review.operation_id, review.version, True)
        self.assertEqual(store['adapter.py'], review.candidate)

if __name__ == '__main__':
    unittest.main()
