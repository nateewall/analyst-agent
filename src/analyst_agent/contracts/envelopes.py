"""The request, the response, and the version manifest on every record."""

from typing import Literal

from .claims import ExplanationPacket
from .common import Frozen
from .plans import PlanDocument
from .weaknesses import Comparison

Render = Literal["advisor", "client"]
Status = Literal["answered", "handed_to_advisor", "refused"]


class Manifest(Frozen):
    """What was running when a record was written. Model and harness are a pair."""

    model: str
    serving: str
    prompts: str
    harness: str
    engine: str
    engine_contract: str
    weaknesses: str
    weakness_contract: str
    guard_policy: str
    # The version of the claims code writes into the packet; None on records written
    # before it was kept.
    packet: str | None = None
    # The date the engines treated as today, when it is pinned (YYYY-MM-DD); None when
    # the engines do not read the calendar or read the real date.
    planning_date: str | None = None
    # The version of the rules code compares the two plans' phases by (the cut, the
    # floors, the display rules); None on records written before it was kept.
    comparison_rules: str | None = None


class PlanRequest(Frozen):
    """What a caller sends: one base plan. It cannot choose the market set."""

    plan: PlanDocument
    render: Render = "advisor"


class RunEnvelope(Frozen):
    """What the graph receives: the request, with what the harness attached."""

    request_id: str
    manifest: Manifest
    plan: PlanDocument
    render: Render = "advisor"
    # Chosen by the harness from the settings, never by the caller.
    market_set: str


class PlanResponse(Frozen):
    request_id: str
    status: Status
    reason_code: str | None = None
    # On a hand-off, what the engine said, for the advisor: for example "The fast
    # simulator does not yet cover pension income, so this plan needs an advisor's
    # review." None otherwise.
    note: str | None = None
    plan_id: str | None = None
    comparison: Comparison | None = None
    claims: ExplanationPacket | None = None
    # Set only after the output guard passes it, or replaced by the code-written reply.
    # With phases, the prose and then the phase table, which code prints and the guard
    # does not read.
    text: str | None = None
    # The phase table alone (Markdown), as appended to ``text``; None without phases.
    table: str | None = None
    standard_reply_used: bool = False
    run_ids: tuple[str, ...] = ()
