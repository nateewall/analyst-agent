"""The claims contract: the locked list the model may word but not change."""

from typing import Any, Literal

from pydantic import model_serializer

from .common import Frozen
from .phases import LineGroup, Link, Moved, PhaseId
from .runs import Figure
from .weaknesses import WeaknessTag

Tag = Literal["must_say", "may_say", "never_say"]
ClaimKind = Literal[
    "headline",
    "need",
    "recommendation",
    "weakness",
    "options",
    "remaining_weaknesses",
    "metric_worse",
    "metric_better",
    "unfunded",
    "disclosure",
    "protected",
    # Packet 2 (cashflow phases): one claim per phase, the roll-up, a stress reading, a
    # reading said as neither better nor worse, and the paths only the optimized plan
    # funds.
    "phase",
    "rollup",
    "stress",
    "metric_same",
    "paths",
]
# Which plan, or what, each figure of a claim stands for. ``effect`` is how much lower the
# optimized plan's goal would be with one change taken out of a phase's years (a
# `replay` link): neither plan's own figure.
FigureRole = Literal["optimized", "base", "change", "stated", "judged", "count", "effect"]


class Requirement(Frozen):
    """Phrases a wording must hold (or, as a claim's ``forbids``, must not hold).

    One of ``any_of``: case-insensitive regular expressions, matched on the output
    guard's canonical form of the text. With ``near`` (texts matched as anchors are: a
    label, a figure's display) or ``near_any_of`` (regular expressions), only in a
    sentence that holds one of them, or in the sentence after it; with
    ``same_sentence``, only in that sentence, unless ``next_if`` is given: then also in
    the sentence after it when that sentence starts with ``next_if`` (a regular
    expression, such as a pronoun that points back).
    """

    name: str
    any_of: tuple[str, ...]
    near: tuple[str, ...] = ()
    near_any_of: tuple[str, ...] = ()
    same_sentence: bool = False
    next_if: str | None = None


class Line(Frozen):
    """One line of a phase, the roll-up or a stress reading, beneath its claim: the
    measure (a `phases.rules.LINES` id, ``bracket``, a swap's span as
    ``"{line}@{first year}"``, a roll-up or stress id), its noun as code says it at the
    start of a sentence (a span's with its span), both plans' figures with their run ids,
    how it moved, its group and whether the prose must give it. The guard reads it; the
    model is sent only its noun and the figures' displays."""

    line_id: str
    noun: str
    optimized: Figure
    base: Figure
    moved: Moved
    group: LineGroup
    must_say: bool = False


class Claim(Frozen):
    claim_id: str
    kind: ClaimKind
    tag: Tag
    # A neutral sentence written by code. The model may reword it, nothing more.
    statement: str
    figures: tuple[Figure, ...] = ()
    # Text the output guard looks for verbatim: required for a must-say claim,
    # forbidden for a never-say claim.
    anchors: tuple[str, ...] = ()
    headline: bool = False
    # What the output guard reads besides the anchors. None of it reaches the model.
    label: str | None = None
    status: Literal["resolved", "remaining", "new"] | None = None
    # Better, worse or the same, by the figures as they show.
    direction: Literal["better", "worse", "same"] | None = None
    roles: tuple[FigureRole, ...] = ()  # one per figure
    requires: tuple[Requirement, ...] = ()
    forbids: tuple[Requirement, ...] = ()
    options: tuple[str, ...] = ()  # option IDs, on an options claim
    # On a claim that lists several metrics (the better list): each figure pair's label,
    # in the order of the pairs.
    labels: tuple[str, ...] = ()
    # Packet 2: a phase claim's phase and span as code says it ("2026 to 2032"); the
    # lines beneath a phase, roll-up or stress claim; the links code wrote a sentence
    # from (each with that sentence) and the weakness tags a phase carries.
    phase_id: PhaseId | None = None
    span: str | None = None
    lines: tuple[Line, ...] = ()
    links: tuple[Link, ...] = ()
    tags: tuple[WeaknessTag, ...] = ()

    @model_serializer(mode="wrap")
    def _without_unset_packet2_fields(self, handler) -> dict[str, Any]:
        """Packet 2's fields are left out where unset, so packet 1 serializes as it did
        before they existed."""
        data = handler(self)
        for key in PACKET2_FIELDS:
            if key in data and data[key] in (None, (), []):
                del data[key]
        return data


# The claim fields packet 2 added; unset, a claim serializes without them.
PACKET2_FIELDS = ("phase_id", "span", "lines", "links", "tags")


class ExplanationPacket(Frozen):
    packet_id: str
    request_id: str
    plan_id: str
    claims: tuple[Claim, ...]
    # Weaknesses measured on either plan but absent on both: never given a status.
    absent_labels: tuple[str, ...] = ()

    def tagged(self, tag: Tag) -> tuple[Claim, ...]:
        return tuple(c for c in self.claims if c.tag == tag)
