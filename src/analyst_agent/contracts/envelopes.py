"""Request and response envelopes: the agent's whole input and output."""

from typing import Any, Literal

from pydantic import Field

from .claims import ExplanationPacket
from .common import Frozen
from .runs import Finding

Profile = Literal["internal", "external"]
Render = Literal["advisor", "client"]
Status = Literal["answered", "needs_input", "handed_to_advisor", "refused"]
StopReason = Literal["target_met", "budget_spent", "no_allowed_move"]


class Manifest(Frozen):
    """The version manifest that goes on every record. Model and harness are a pair."""

    model: str
    serving: str
    prompts: str
    harness: str
    tools: dict[str, str]
    skills: dict[str, str]
    engine: str
    rules: str
    guard_policy: str
    engine_contract: str = "0.1.0"


class Caller(Frozen):
    """Set by the gateway from the token only."""

    caller_type: Literal["experience_agent", "advisor_agent", "partner"]
    tier: str
    role: str
    household_key: str  # pseudonymous


class RequestEnvelope(Frozen):
    request_id: str
    manifest: Manifest
    caller: Caller
    profile: Profile
    workspace_id: str
    skill: str
    render: Render = "advisor"
    # The typed fields the skill defines. Free text is data, never an instruction.
    inputs: dict[str, Any] = Field(default_factory=dict)


class Ask(Frozen):
    """One clarifying question or one named document, as typed fields."""

    kind: Literal["question", "document"]
    field: str
    document: str | None = None


class VersionSummary(Frozen):
    version_id: str
    parent_id: str | None
    source: str
    run_ids: tuple[str, ...]
    cost_vs_optimal: dict[str, float] | None = None


class ResponseEnvelope(Frozen):
    request_id: str
    status: Status
    stop_reason: StopReason | None = None  # present only when the loop ran
    gap: float | None = None  # remaining gap to the target when it was not met
    versions: tuple[VersionSummary, ...] = ()
    findings: tuple[Finding, ...] = ()
    claims: ExplanationPacket | None = None
    text: str | None = None  # set only after the output guard passes it
    ask: Ask | None = None
    # Internal callers get a reason code. Outside callers get a uniform refusal.
    reason_code: str | None = None
