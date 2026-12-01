"""The draft LLM gateway adapter, driven by a fake transport so no gateway is needed."""

import json

from analyst_agent import Analyst
from analyst_agent.agent import LLMPolicy
from analyst_agent.fixtures import demo_deps, job_loss_at_58
from analyst_agent.llm_gateway import (
    GatewayRequest,
    GatewayResponse,
    GatewayUsage,
    LLMGatewayChatModel,
)


class FakeTransport:
    def __init__(self, misbehave: str = "") -> None:
        self.misbehave = misbehave
        self.requests: list[GatewayRequest] = []

    def send(self, request: GatewayRequest) -> GatewayResponse:
        self.requests.append(request)
        if self.misbehave == "refuse":
            return GatewayResponse(model="claude-haiku-5-5", stop_reason="refusal")
        claims = json.loads(request.messages[-1].content)["claims"]
        return GatewayResponse(
            model="claude-haiku-5-5",
            content=" ".join(c["statement"] for c in claims),
            usage=GatewayUsage(input_tokens=2000, output_tokens=300),
        )


def run(misbehave: str = ""):
    transport = FakeTransport(misbehave)
    model = LLMGatewayChatModel(model="claude-haiku-5-5", transport=transport)
    deps = demo_deps(policy=LLMPolicy(model), serving="llm_gateway")
    return deps, transport, Analyst(deps).run(job_loss_at_58())


def test_a_run_words_its_claims_through_the_gateway():
    deps, _, response = run()
    assert (response.status, response.standard_reply_used) == ("answered", False)
    manifest = deps.log.records[0].manifest
    assert (manifest.model, manifest.serving) == ("claude-haiku-5-5", "llm_gateway")
    render = deps.log.of("render")[0].body
    assert (render["input_tokens"], render["output_tokens"]) == (2000, 300)


def test_the_request_is_one_system_and_one_user_message():
    _, transport, _ = run()
    (request,) = transport.requests
    assert [m.role for m in request.messages] == ["system", "user"]
    assert (request.model, request.effort, request.max_tokens) == (
        "claude-haiku-5-5",
        "medium",
        16000,
    )


def test_a_gateway_refusal_sends_the_code_written_reply():
    deps, _, response = run("refuse")
    assert response.standard_reply_used
    assert deps.log.of("render")[0].body["declined"] is True


def fake_gateway_model(settings):
    """A provider factory over the fake transport, for dry runs of tests/live."""
    return LLMGatewayChatModel(model=settings.model, transport=FakeTransport())
