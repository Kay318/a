# Offline mock demo. The automatic approval below is for this fixture only.
import json
from nova_qa.core import Capability, MockProvider, MockWorkspace, QAAgent
from nova_qa.runner import PlanRunner

caps = [Capability('search', 'Synthetic search', {'query': 'str'}, 'fixture-v1')]
proposal = json.dumps({'steps': [{'tool': 'search', 'args': {'query': 'coffee'}}]})
workspace = MockWorkspace()
agent = QAAgent(caps, MockProvider(proposal), workspace)
review = agent.prepare('search', 'plan.py', 'demo-key')
print('Review:', review.status)
print(review.diff)
# Production integrations must obtain a real person's decision after review.
decision = agent.decide(review.operation_id, review.version, True)
assert decision.status == 'SUCCEEDED'
runner = PlanRunner({'search': lambda query: 'mock result: ' + query})
print(runner.run(agent, review.operation_id))
