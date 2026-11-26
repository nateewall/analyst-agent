"""The LLM gateway adapter, driven by a fake transport so no gateway is needed.

The fake answers the least-sacrifice skill the way a model would. The loop runs
through the real adapter, the real policy and the real tool gate.
"""

import json

from analyst_agent import Gateway, SkillRequest
from analyst_agent.agent import LLMPolicy
from analyst_agent.fixtures import EXPERIENCE_AGENT, WORKSPACE_ID, job_loss_at_58
from analyst_agent.llm_gateway import (
    GatewayRequest,
    GatewayResponse,
    GatewayToolCall,
    GatewayUsage,
    LLMGatewayChatModel,
)

# Provider content blocks, which the adapter must replay unchanged.
THINKING = {"type": "thinking", "thinking": "", "signature": "sig-1"}


class FakeTransport:
    def __init__(self, misbehave: str = "") -> None:
        self.misbehave = misbehave
        self.requests: list[GatewayRequest] = []

    def send(self, request: GatewayRequest) -> GatewayResponse:
        self.requests.append(request)
        if not request.tools:  # wording the claims
            claims = json.loads(request.messages[-1].content)["claims"]
            return self._reply(content=" ".join(c["statement"] for c in claims))
        if self.misbehave == "refuse":
            return self._reply(stop_reason="refusal", stop_details={"category": "test"})
        brief = json.loads(request.messages[1].content.split("\n", 1)[1])
        results = [m for m in request.messages if m.role == "tool"]
        ranked = next((json.loads(m.content) for m in results if "options" in m.content), None)
        if ranked is None:
            return self._call("rank_levers", {"version_id": brief["version_id"]})
        top = ranked["options"][0]
        return self._call(
            "edit_model",
            {
                "base_version_id": brief["version_id"],
                "edit": {"kind": "set_lever", "lever": top["lever"], "value": top["value"]},
                "source": "lever_change",
                "reason_code": "least_sacrifice",
            },
        )

    def _call(self, name, args) -> GatewayResponse:
        return self._reply(
            content=[THINKING],
            tool_calls=[GatewayToolCall(id=f"gw-{name}", name=name, arguments=args)],
            stop_reason="tool_use",
        )

    @staticmethod
    def _reply(**fields) -> GatewayResponse:
        fields.setdefault("usage", GatewayUsage(input_tokens=1200, output_tokens=80))
        return GatewayResponse(model="claude-haiku-5-5", **fields)


def run(misbehave: str = ""):
    transport = FakeTransport(misbehave)
    model = LLMGatewayChatModel(model="claude-haiku-5-5", transport=transport)
    deps = job_loss_at_58(policy=LLMPolicy(model), serving="llm_gateway")
    request = SkillRequest(workspace_id=WORKSPACE_ID, skill="least_sacrifice_change")
    return deps, transport, Gateway(deps).handle(EXPERIENCE_AGENT, request)


def test_the_gateway_adapter_drives_the_loop_through_the_same_gate():
    deps, _, response = run()
    assert (response.status, response.stop_reason) == ("answered", "target_met")
    assert deps.log.of("guard_decision")[0].body["passed"] is True
    manifest = deps.log.records[0].manifest
    assert (manifest.model, manifest.serving) == ("claude-haiku-5-5", "llm_gateway")


def test_each_request_carries_only_the_skills_tools_and_one_call_at_a_time():
    _, transport, _ = run()
    adjust = transport.requests[0]
    assert sorted(t.name for t in adjust.tools) == [
        "edit_model",
        "get_sensitivities",
        "rank_levers",
    ]
    assert adjust.parallel_tool_calls is False
    assert (adjust.model, adjust.effort, adjust.max_tokens) == ("claude-haiku-5-5", "medium", 16000)
    assert [m.role for m in adjust.messages] == ["system", "user"]
    # No tool input lets the agent pass a market set, seed, target or threshold.
    schema = json.dumps([t.parameters for t in adjust.tools])
    for forbidden in ("market_set", "seed", "threshold"):
        assert forbidden not in schema


def test_assistant_turns_are_replayed_unchanged():
    _, transport, _ = run()
    second = transport.requests[1]
    assistant, tool = second.messages[-2], second.messages[-1]
    assert assistant.content == [THINKING]
    assert assistant.tool_calls[0].id == "gw-rank_levers"
    assert (tool.role, tool.tool_call_id) == ("tool", "gw-rank_levers")


def test_a_gateway_refusal_is_handed_to_the_advisor():
    _, _, response = run("refuse")
    assert (response.status, response.reason_code) == ("handed_to_advisor", "model_declined")


def test_token_counts_reach_the_ai_message():
    model = LLMGatewayChatModel(model="claude-haiku-5-5", transport=FakeTransport())
    reply = model.invoke([("system", "s"), ("user", json.dumps({"claims": [{"statement": "x"}]}))])
    assert reply.usage_metadata["total_tokens"] == 1280
    assert reply.response_metadata["stop_reason"] == "end_turn"


def fake_gateway_model(settings):
    """A provider factory over the fake transport, for dry runs of tests/live."""
    return LLMGatewayChatModel(model=settings.model, transport=FakeTransport())
