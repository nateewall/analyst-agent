"""The model-backed policy: a chat model bound to the active skill's tools.

The model only ever proposes tool calls. The runner executes them through the tool
gate, so the allowlist, the schemas and the scope checks apply whatever the model
asks for.
"""

import json
import os
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage

from ..contracts import ExplanationPacket, Render
from ..skills import SkillContract
from ..tools import ToolSpec
from .policy import ModelDeclined, ToolCall
from .prompts import render_prompt, skill_prompt

# One model, shared by both profiles (decided 2026-11-24).
DEFAULT_MODEL = "claude-opus-5-5"


def chat_model(model: str | None = None) -> BaseChatModel:
    """The chat model the agent runs on. Reads ANTHROPIC_API_KEY from the environment.

    Thinking is adaptive by default on this model and is controlled through effort.
    No sampling parameters are set: current models reject them.
    """
    from langchain_anthropic import ChatAnthropic

    return ChatAnthropic(
        model=model or os.environ.get("ANALYST_AGENT_MODEL", DEFAULT_MODEL),
        max_tokens=16_000,
        effort=os.environ.get("ANALYST_AGENT_EFFORT", "medium"),
        max_retries=2,
    )


def _declined(reply: AIMessage) -> bool:
    return reply.response_metadata.get("stop_reason") == "refusal"


def _bind(model: BaseChatModel, schemas: list[dict[str, Any]]):
    # One tool call at a time: one typed edit per Adjust turn.
    try:
        return model.bind_tools(schemas, parallel_tool_calls=False)
    except TypeError:
        return model.bind_tools(schemas)


class _LLMSession:
    def __init__(
        self,
        model: BaseChatModel,
        skill: SkillContract,
        tools: list[ToolSpec],
        brief: dict[str, Any],
    ) -> None:
        self.model = _bind(model, [tool.llm_schema() for tool in tools]) if tools else model
        # The history is append-only. Replies are replayed unchanged, thinking blocks
        # included, because current models check that earlier turns were not edited.
        self.messages: list[BaseMessage] = [
            SystemMessage(skill_prompt(skill)),
            HumanMessage(
                "Brief (typed fields set by the harness):\n"
                + json.dumps(brief, indent=2, sort_keys=True)
            ),
        ]

    def next_calls(self) -> list[ToolCall]:
        reply = self.model.invoke(self.messages)
        if _declined(reply):
            raise ModelDeclined(skill_declined_detail(reply))
        self.messages.append(reply)
        return [
            ToolCall(
                id=call.get("id") or f"call-{len(self.messages)}-{index}",
                name=call["name"],
                args=call["args"],
            )
            for index, call in enumerate(reply.tool_calls)
        ]

    def observe(self, call: ToolCall, result: dict[str, Any]) -> None:
        self.messages.append(
            ToolMessage(content=json.dumps(result, sort_keys=True), tool_call_id=call.id)
        )


def skill_declined_detail(reply: AIMessage) -> str:
    details = reply.response_metadata.get("stop_details") or {}
    return str(details.get("category") or "refusal") if isinstance(details, dict) else "refusal"


class LLMPolicy:
    def __init__(self, model: BaseChatModel | None = None) -> None:
        self.model = model or chat_model()
        self.model_id = str(
            getattr(self.model, "model", None)
            or getattr(self.model, "model_name", None)
            or type(self.model).__name__
        )

    def start(
        self, skill: SkillContract, tools: list[ToolSpec], brief: dict[str, Any]
    ) -> _LLMSession:
        return _LLMSession(self.model, skill, tools, brief)

    def word_claims(self, packet: ExplanationPacket, render: Render) -> str:
        """Ask the model to word the claims. Returns "" if it declines; the guard then
        blocks the empty text and the harness sends the standard reply."""
        payload = {
            "claims": [
                {
                    "id": c.claim_id,
                    "tag": c.tag,
                    "headline": c.headline,
                    "statement": c.statement,
                    "figures": [f.display for f in c.figures],
                }
                for c in packet.claims
                if c.tag != "never_say"
            ],
            "never_say": [a for c in packet.tagged("never_say") for a in c.anchors],
        }
        reply = self.model.invoke(
            [
                SystemMessage(render_prompt(render)),
                HumanMessage(json.dumps(payload, indent=2)),
            ]
        )
        return "" if _declined(reply) else reply.text.strip()
