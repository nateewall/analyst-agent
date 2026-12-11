"""The claims contract: the locked list the model may word but not change."""

from typing import Literal

from .common import Frozen
from .runs import Figure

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
]
# Which plan, or what, each figure of a claim stands for.
FigureRole = Literal["optimized", "base", "change", "stated", "judged", "count"]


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


class ExplanationPacket(Frozen):
    packet_id: str
    request_id: str
    plan_id: str
    claims: tuple[Claim, ...]
    # Weaknesses measured on either plan but absent on both: never given a status.
    absent_labels: tuple[str, ...] = ()

    def tagged(self, tag: Tag) -> tuple[Claim, ...]:
        return tuple(c for c in self.claims if c.tag == tag)
