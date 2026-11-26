"""LangSmith tracing, captured by a mock client so no key or network is needed."""

from unittest import mock

import langsmith
from langsmith.run_helpers import tracing_context

from analyst_agent import Gateway, SkillRequest
from analyst_agent.fixtures import EXPERIENCE_AGENT, WORKSPACE_ID, job_loss_at_58
from analyst_agent.tracing import tool_span


def traced_runs(skill: str = "least_sacrifice_change") -> list[dict]:
    client = mock.MagicMock(spec=langsmith.Client)
    with tracing_context(enabled=True, client=client, project_name="test"):
        Gateway(job_loss_at_58()).handle(
            EXPERIENCE_AGENT, SkillRequest(workspace_id=WORKSPACE_ID, skill=skill)
        )
    return [call.kwargs for call in client.create_run.call_args_list]


def test_a_request_is_one_trace_named_after_its_skill_with_the_manifest():
    runs = traced_runs()
    root = runs[0]
    assert root["name"] == "analyst_agent.least_sacrifice_change"
    metadata = root["extra"]["metadata"]
    assert metadata["request_id"] == "req-1"
    assert metadata["manifest"]["engine"] == "stub-0.1+stub-0.1"
    assert "skill:least_sacrifice_change" in root["tags"]


def test_every_tool_call_is_a_tool_run_with_its_actor():
    tools = [r for r in traced_runs() if r["run_type"] == "tool"]
    names = [r["name"] for r in tools]
    assert {"optimize_plan", "simulate_strategy", "rank_levers", "edit_model"} <= set(names)
    actors = {r["name"]: r["extra"]["metadata"]["actor"] for r in tools}
    assert actors["optimize_plan"] == "harness"
    assert actors["edit_model"] == "agent"


def test_spans_are_a_no_op_when_tracing_is_off():
    with tool_span("get_scope", {}, actor="agent", skill="x") as span:
        span.end({"ok": True})
