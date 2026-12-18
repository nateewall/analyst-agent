"""The state one run carries through the graph. Nothing here outlives the run."""

from pydantic import BaseModel, Field

from ..agent.policy import Wording
from ..contracts import Comparison, ExplanationPacket, PlanResponse, RunEnvelope, RunRecord
from ..explain.guard import GuardDecision


class RunState(BaseModel):
    envelope: RunEnvelope
    route: str = ""

    # Every engine run and weakness evaluation, by run ID.
    runs: dict[str, RunRecord] = Field(default_factory=dict)
    base_simulation: str | None = None
    base_weaknesses: str | None = None
    optimization: str | None = None
    optimized_simulation: str | None = None
    optimized_weaknesses: str | None = None

    comparison: Comparison | None = None
    packet: ExplanationPacket | None = None
    wording: Wording | None = None
    # Seconds the harness waited for the wording, failed calls and retries included.
    wording_seconds: float | None = None
    # The prose sent, the model's or the code-written reply's; the phase table code
    # appends after the guard has passed it (None without phases).
    text: str | None = None
    table: str | None = None
    guard_decision: GuardDecision | None = None
    # The code-written reply was sent: the wording was blocked, declined or failed.
    standard_reply_used: bool = False

    # The way out other than a full answer.
    handoff: str | None = None
    handoff_detail: str | None = None
    response: PlanResponse | None = None
