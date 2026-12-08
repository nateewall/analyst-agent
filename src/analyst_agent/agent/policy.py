"""The agent's one power in this prototype: word a locked list of claims.

Everything else is code: the engines compute, the weakness library measures, the
comparison decides what improved, and the output guard checks the wording. Two
implementations ship with the scaffold: `ScriptedPolicy` (no model, used by tests and
the demo) and `LLMPolicy` (a chat model, reached through the configured provider).
"""

from typing import Protocol

from ..contracts import ExplanationPacket, Frozen, Render


class Wording(Frozen):
    """The model's wording of the claims, and what it cost."""

    text: str
    # The model declined to word the claims. The code-written reply is sent instead.
    declined: bool = False
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    seconds: float | None = None
    # What the call cost in USD, when it went through the spend ledger.
    cost_usd: float | None = None


class AgentPolicy(Protocol):
    model_id: str

    def word_claims(self, packet: ExplanationPacket, render: Render) -> Wording:
        """Word a locked list of claims. The output guard checks the result."""
        ...
