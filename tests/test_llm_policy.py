"""The model-backed policy, driven by a fake chat model so no API key is needed."""

import json
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from analyst_agent import Gateway, SkillRequest
from analyst_agent.agent import LLMPolicy
from analyst_agent.fixtures import EXPERIENCE_AGENT, WORKSPACE_ID, job_loss_at_58


class FakeModel(BaseChatModel):
    """Follows the least-sacrifice skill, with optional misbehaviour."""

    misbehave: str = ""
    bound: list[str] = []
    seen: list[list[Any]] = []

    @property
    def _llm_type(self) -> str:
        return "fake"

    def bind_tools(self, tools, **kwargs):
        return self.model_copy(update={"bound": [t["function"]["name"] for t in tools]})

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        self.seen.append(list(messages))
        return ChatResult(generations=[ChatGeneration(message=self._reply(messages))])

    def _reply(self, messages) -> AIMessage:
        if not self.bound:  # wording the claims
            claims = json.loads(messages[-1].content)["claims"]
            if self.misbehave == "invent":
                return AIMessage(content="Good news: about 90% now.")
            return AIMessage(
                content=[{"type": "text", "text": " ".join(c["statement"] for c in claims)}]
            )
        if self.misbehave == "refuse":
            return AIMessage(content="", response_metadata={"stop_reason": "refusal"})
        brief = json.loads(messages[1].content.split("\n", 1)[1])
        results = [m for m in messages if isinstance(m, ToolMessage)]
        if self.misbehave == "wrong_tool" and not results:
            return self._call("build_report", {"version_ids": [brief["version_id"]]})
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

    def _call(self, name: str, args: dict[str, Any]) -> AIMessage:
        return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"t-{name}"}])


def run(misbehave: str = ""):
    model = FakeModel(misbehave=misbehave, seen=[])
    deps = job_loss_at_58(policy=LLMPolicy(model))
    request = SkillRequest(workspace_id=WORKSPACE_ID, skill="least_sacrifice_change")
    return deps, model, Gateway(deps).handle(EXPERIENCE_AGENT, request)


def test_a_chat_model_drives_the_loop_through_the_same_gate():
    deps, model, response = run()
    assert (response.status, response.stop_reason) == ("answered", "target_met")
    assert deps.log.of("guard_decision")[0].body["passed"] is True
    calls = [
        r.body["tool"]
        for r in deps.log.of("agent_step")
        if r.body.get("skill") == "least_sacrifice_change" and r.body["step"] == "tool_call"
    ]
    assert calls == ["rank_levers", "edit_model"]


def test_the_model_is_bound_only_to_the_active_skills_tools():
    _, model, _ = run()
    adjust_turn = model.seen[0]
    assert "Least-sacrifice change" in adjust_turn[0].content
    # The history is append-only: each tool result follows the reply that asked for it.
    second = model.seen[1]
    assert isinstance(second[-1], ToolMessage) and second[-1].tool_call_id == "t-rank_levers"
    assert second[-2].tool_calls[0]["name"] == "rank_levers"


def test_a_call_outside_the_skill_is_rejected_and_the_loop_carries_on():
    deps, _, response = run("wrong_tool")
    rejected = [r.body for r in deps.log.of("agent_step") if r.body.get("rejected")]
    assert [(r["tool"], r["rejected"]) for r in rejected] == [("build_report", "not_in_skill")]
    assert response.stop_reason == "target_met"


def test_a_model_refusal_is_handed_to_the_advisor():
    _, _, response = run("refuse")
    assert (response.status, response.reason_code) == ("handed_to_advisor", "model_declined")
    assert response.text is None


def test_an_invented_figure_from_the_model_never_reaches_the_reader():
    deps, _, response = run("invent")
    assert "90%" not in response.text
    assert deps.log.of("guard_decision")[0].body["standard_reply_used"] is True
