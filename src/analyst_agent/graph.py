"""The graph LangGraph Studio and `langgraph dev` load (see langgraph.json).

It runs the loop over the demo workspace. Every other component comes from the
environment through `analyst_agent.bootstrap`: set ANALYST_AGENT_POLICY=llm to drive
it with the chat model, ANALYST_AGENT_LLM_PROVIDER to pick the model's route, and
ANALYST_AGENT_ENGINES to swap the stub engines. The defaults need no key. In Studio
the gateway is bypassed: the input is a request envelope, as the gateway would hand
it over.
"""

from .bootstrap import build_demo_deps
from .harness import build_graph

graph = build_graph(build_demo_deps())
