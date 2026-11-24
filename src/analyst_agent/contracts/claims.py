"""The claims contract: the locked list the model may word but not change."""

from typing import Literal

from .common import Frozen
from .runs import Figure

Tag = Literal["must_say", "may_say", "never_say"]
ClaimKind = Literal[
    "robustness",
    "recommendation",
    "target_gap",
    "finding",
    "constraint_cost",
    "rule_of_thumb",
    "comparison",
    "other_dimension_cost",
    "unfunded",
    "disclosure",
    "data_gap",
    "protected",
]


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


class ExplanationPacket(Frozen):
    packet_id: str
    request_id: str
    version_ids: tuple[str, ...]
    claims: tuple[Claim, ...]

    def tagged(self, tag: Tag) -> tuple[Claim, ...]:
        return tuple(c for c in self.claims if c.tag == tag)
