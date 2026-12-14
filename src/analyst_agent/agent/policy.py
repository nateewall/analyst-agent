"""The agent's one power in this prototype: word a locked list of claims.

Everything else is code: the engines compute, the weakness library measures, the
comparison decides what improved, and the output guard checks the wording. Two
implementations ship with the scaffold: `ScriptedPolicy` (no model, used by tests and
the demo) and `LLMPolicy` (a chat model, reached through the configured provider).
"""

from typing import Any, Protocol

from ..contracts import ExplanationPacket, Frozen, Render


class Wording(Frozen):
    """The model's wording of the claims, and what it cost."""

    text: str
    # The model declined to word the claims. The code-written reply is sent instead.
    declined: bool = False
    # What the model wrote before it declined, if anything: kept for the log only.
    declined_text: str | None = None
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    seconds: float | None = None
    # What the call cost in USD, when it went through the spend ledger.
    cost_usd: float | None = None
    # Why the reply ended, as the model reported it ("end_turn", "max_tokens", "refusal").
    stop_reason: str | None = None
    # What the API said about the stop, when it said more (a refusal's category).
    stop_details: dict[str, Any] | None = None
    # The API's id for the reply, to trace it with the provider.
    message_id: str | None = None
    # The calls the policy sent for this wording, retries included. Retries a client
    # makes by itself are not counted.
    calls: int | None = None
    # The call failed, after any retries: the error's type and message. The text is
    # empty and the code-written reply is sent.
    error: str | None = None


def describe_error(error: BaseException) -> str:
    """An error as the logs keep it: its type and message, cut to 500 characters."""
    return f"{type(error).__name__}: {error}"[:500]


class AgentPolicy(Protocol):
    model_id: str

    def word_claims(self, packet: ExplanationPacket, render: Render) -> Wording:
        """Word a locked list of claims. The output guard checks the result."""
        ...
