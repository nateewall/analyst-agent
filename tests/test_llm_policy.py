"""The model-backed policy, driven by a fake chat model so no key is needed."""

import json

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from analyst_agent import Analyst
from analyst_agent.agent import LLMPolicy
from analyst_agent.fixtures import demo_deps, job_loss_at_58


class FakeModel(BaseChatModel):
    """Words the claims by joining their statements, with optional misbehaviour."""

    misbehave: str = ""
    seen: list = []

    @property
    def _llm_type(self) -> str:
        return "fake"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        self.seen.append(list(messages))
        claims = json.loads(messages[-1].content)["claims"]
        if self.misbehave == "refuse":
            reply = AIMessage(content="", response_metadata={"stop_reason": "refusal"})
        elif self.misbehave == "invent":
            reply = AIMessage(content="About 90% now.")
        else:
            text = " ".join(c["statement"] for c in claims)
            reply = AIMessage(
                content=[{"type": "text", "text": text}],
                response_metadata={"model_name": "fake-haiku"},
                usage_metadata={"input_tokens": 2100, "output_tokens": 320, "total_tokens": 2420},
            )
        return ChatResult(generations=[ChatGeneration(message=reply)])


def run(misbehave: str = ""):
    model = FakeModel(misbehave=misbehave, seen=[])
    deps = demo_deps(policy=LLMPolicy(model))
    return deps, model, Analyst(deps).run(job_loss_at_58())


def test_the_model_words_the_claims_and_its_tokens_are_logged():
    deps, model, response = run()
    assert (response.status, response.standard_reply_used) == ("answered", False)
    render = deps.log.of("render")[0].body
    assert (render["model"], render["input_tokens"], render["output_tokens"]) == (
        "fake-haiku",
        2100,
        320,
    )
    assert render["seconds"] is not None


def test_the_model_makes_one_call_and_sees_only_the_claims():
    _, model, _ = run()
    assert len(model.seen) == 1
    system, user = model.seen[0]
    assert "name each weakness exactly as labelled" in system.content
    payload = json.loads(user.content)
    assert set(payload) == {"claims", "never_say"}
    assert "seed" in payload["never_say"]


def test_a_refusal_sends_the_code_written_reply():
    deps, _, response = run("refuse")
    assert response.status == "answered" and response.standard_reply_used
    assert deps.log.of("render")[0].body["declined"] is True


def test_an_invented_figure_from_the_model_never_reaches_the_reader():
    _, _, response = run("invent")
    assert "90%" not in response.text
    assert response.standard_reply_used
