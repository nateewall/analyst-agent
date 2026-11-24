"""The state one request carries through the graph. Nothing here outlives the request."""

from typing import Any

from pydantic import BaseModel, Field

from ..contracts import (
    Ask,
    ExplanationPacket,
    Finding,
    RequestEnvelope,
    ResponseEnvelope,
    StopReason,
)
from ..explain.guard import GuardDecision
from .checks import CheckResult


class LoopState(BaseModel):
    request: RequestEnvelope
    route: str = ""

    # the loop
    version_id: str | None = None  # the version the next pass runs, or the last one run
    strategy_id: str | None = None
    passes: int = 0
    adjust_turns: int = 0
    check_result: CheckResult | None = None
    stop_reason: StopReason | None = None
    best_version_id: str | None = None
    best_gap: float | None = None
    explored: list[str] = Field(default_factory=list)
    passing: list[str] = Field(default_factory=list)
    tried: list[dict[str, Any]] = Field(default_factory=list)

    # ways out other than a full answer
    ask: Ask | None = None
    handoff: str | None = None
    refusal: str | None = None

    # the report
    findings: tuple[Finding, ...] = ()
    packet: ExplanationPacket | None = None
    text: str | None = None
    guard_decision: GuardDecision | None = None
    response: ResponseEnvelope | None = None
