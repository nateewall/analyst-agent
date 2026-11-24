"""The agent's two powers, as an interface: choose a tool call, and word the claims.

Everything else belongs to the harness. Two implementations ship with the scaffold:
`ScriptedPolicy` (deterministic, no model, used by tests and the demo) and `LLMPolicy`
(a chat model bound to the active skill's tools).
"""

from typing import Any, Protocol

from ..contracts import ExplanationPacket, Frozen, Render
from ..skills import SkillContract
from ..tools import ToolSpec


class ToolCall(Frozen):
    id: str
    name: str
    args: dict[str, Any]


class ModelDeclined(Exception):
    """The model declined the request. The harness hands off to the advisor."""


class SkillSession(Protocol):
    """One run of one skill. The conversation lives here and nowhere else."""

    def next_calls(self) -> list[ToolCall]:
        """The tool calls the agent wants next. An empty list means it has no move."""
        ...

    def observe(self, call: ToolCall, result: dict[str, Any]) -> None:
        """Feed one tool result back."""
        ...


class AgentPolicy(Protocol):
    model_id: str

    def start(
        self, skill: SkillContract, tools: list[ToolSpec], brief: dict[str, Any]
    ) -> SkillSession:
        """Begin a skill with its fixed tool set and a typed brief."""
        ...

    def word_claims(self, packet: ExplanationPacket, render: Render) -> str:
        """Word a locked list of claims. The output guard checks the result."""
        ...
