"""The compiled graph: its shape, and the entry point LangGraph Studio loads."""

from analyst_agent.contracts import Caller, RequestEnvelope
from analyst_agent.fixtures import EXPERIENCE_AGENT, WORKSPACE_ID, job_loss_at_58
from analyst_agent.gateway import Gateway
from analyst_agent.harness import build_graph


def test_the_graph_has_the_six_steps_plus_guard_and_respond(deps):
    nodes = set(build_graph(deps).get_graph().nodes) - {"__start__", "__end__"}
    assert nodes == {
        "frame",
        "optimize",
        "simulate",
        "check",
        "adjust",
        "report",
        "guard",
        "respond",
    }


def test_the_agent_never_acts_at_the_check(deps):
    edges = {(e.source, e.target) for e in build_graph(deps).get_graph().edges}
    assert ("simulate", "check") in edges
    assert ("adjust", "check") not in edges and ("adjust", "simulate") not in edges
    assert ("adjust", "optimize") in edges and ("guard", "respond") in edges


def test_the_studio_graph_accepts_a_request_envelope_as_plain_json():
    from analyst_agent.graph import graph

    manifest = Gateway(job_loss_at_58()).manifest
    envelope = RequestEnvelope(
        request_id="req-studio",
        manifest=manifest,
        caller=Caller(
            caller_type="experience_agent",
            tier="standard",
            role="advisor",
            household_key=EXPERIENCE_AGENT.household_key,
        ),
        profile="internal",
        workspace_id=WORKSPACE_ID,
        skill="explain_engine_result",
    )
    state = graph.invoke({"request": envelope.model_dump(mode="json")})
    assert state["response"].status == "answered"
    assert graph.get_input_jsonschema()["properties"]["request"]
