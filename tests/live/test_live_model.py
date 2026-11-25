"""Live smoke tests against the configured model. Skipped unless ANALYST_AGENT_LIVE=1.

They spend real tokens. Run them in the internal environment once the LLM gateway
(or another provider) is configured:

    ANALYST_AGENT_LIVE=1 ANALYST_AGENT_LIVE_RUNS=10 uv run --env-file .env pytest tests/live

Each run is traced to LangSmith when LANGSMITH_TRACING=true.
"""

import dataclasses
import os

import pytest

from analyst_agent import Gateway, SkillRequest
from analyst_agent.bootstrap import build_demo_deps
from analyst_agent.config import Settings
from analyst_agent.fixtures import EXPERIENCE_AGENT, WORKSPACE_ID
from analyst_agent.logs import MemoryLog

pytestmark = pytest.mark.skipif(
    os.environ.get("ANALYST_AGENT_LIVE") != "1", reason="set ANALYST_AGENT_LIVE=1 to call the model"
)

RUNS = int(os.environ.get("ANALYST_AGENT_LIVE_RUNS", "1"))

# The eight skills a caller can request today.
REQUESTABLE = (
    "least_sacrifice_change",
    "comparable_strategies",
    "rule_of_thumb_check",
    "preset_what_ifs",
    "explain_engine_result",
    "compare_two_strategies",
    "data_gap_report",
    "plan_evaluator",
)


@pytest.mark.parametrize("run", range(RUNS))
@pytest.mark.parametrize("skill", REQUESTABLE)
def test_each_skill_completes_on_the_live_model(skill, run):
    settings = dataclasses.replace(Settings.from_env(), policy="llm")
    log = MemoryLog()
    deps = build_demo_deps(settings, log=log)
    response = Gateway(deps).handle(
        EXPERIENCE_AGENT, SkillRequest(workspace_id=WORKSPACE_ID, skill=skill)
    )
    # Stage 1 exit: no unhandled error. A refusal or hand-off is a finding to read.
    assert response.status in {"answered", "handed_to_advisor", "needs_input"}, response
    if response.status == "answered":
        assert response.text
        assert log.of("guard_decision"), "the output guard ran"
