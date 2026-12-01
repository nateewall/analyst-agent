"""The graph LangGraph Studio and `langgraph dev` load (see langgraph.json).

Every component comes from the environment through `analyst_agent.bootstrap`; the
defaults need no key. In Studio the input is a run envelope, as the entry point would
hand it over. Print one with `analyst-agent envelope`.
"""

from .bootstrap import build_deps
from .harness import build_graph

graph = build_graph(build_deps())
