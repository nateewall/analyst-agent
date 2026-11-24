"""The graph LangGraph Studio and `langgraph dev` load (see langgraph.json).

It runs the loop over the demo workspace and the stub engines. Set
ANALYST_AGENT_POLICY=llm to drive it with the chat model; the default is the scripted
policy, which needs no API key. In Studio the gateway is bypassed: the input is a
request envelope, as the gateway would hand it over.
"""

import os

from .agent import LLMPolicy, ScriptedPolicy
from .fixtures import job_loss_at_58
from .harness import build_graph


def _policy():
    return LLMPolicy() if os.environ.get("ANALYST_AGENT_POLICY") == "llm" else ScriptedPolicy()


graph = build_graph(job_loss_at_58(policy=_policy()))
