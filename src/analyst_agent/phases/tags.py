"""Weakness tags: a weakness named in a phase.

A weakness is named in a phase only when all three hold: the library's verdict or measure
for it moved between the two plans; the library places it in that phase
(`WeaknessLibrary.place`); and the decision the rule responds to moved the matching way
in that phase, above its floor. A one-year phase carries no tag. Code reads the
placements, the phase changes and the links; it never sees a year a rule counted.

The tag table (`TABLE`) gives, for each weakness and the part a phase plays in it, the
decision lines that may earn the tag and how they must move where the weakness improved
and where it got worse. RMD tax pressure is tagged only where it improved, and needs
more: the side of its measure that moved, and for the first RMD years and the phases
before them the ``pretax_balance`` link on the phase holding the first RMD year.
Shortfall risk is the result, the bridge is the same on both plans, and the early years'
penalties are not reached: they have no row and are never tagged.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from ..contracts import Link, Phase, PhaseChange, WeaknessChange, WeaknessPlacement, WeaknessTag
from ..contracts.phases import Moved

Direction = Literal["improved", "worsened"]
Reason = Literal[
    "not_moved",  # the verdict and the measure are the same, or absent on both plans
    "no_tag_row",  # the tag table has no row for the weakness that way
    "not_placed",  # the library places it in no phase
    "decision",  # no decision line moved the matching way above its floor
    "side",  # the side of the measure the row reads did not move that way
    "link",  # the pretax_balance link is missing or did not pass
    "one_year",  # every condition held, in a one-year phase
]

# (weakness, role) -> (decision lines, how they move where it improved, where it got worse)
TABLE: dict[tuple[str, str], tuple[tuple[str, ...], Moved, Moved | None]] = {
    ("income_valley", "counted"): (("roth_conversion", "pretax_withdrawal"), "higher", "lower"),
    ("bracket_usage", "counted"): (("pretax_withdrawal",), "lower", "higher"),
    ("rmd_pressure", "rmd_years"): (("pretax_withdrawal",), "lower", None),
    ("rmd_pressure", "before_rmd"): (("roth_conversion",), "higher", None),
    ("rmd_pressure", "first_years"): (("roth_conversion",), "higher", None),
}
# RMD tax pressure's extra conditions, by role: the side that must have moved, and how;
# and whether the pretax_balance link on the first RMD years must pass.
SIDES: dict[str, tuple[str, Moved]] = {
    "rmd_years": ("rmd_years", "lower"),
    "before_rmd": ("rmd_years", "lower"),
    "first_years": ("first_years", "higher"),
}
NEEDS_LINK = ("rmd_years", "before_rmd")


@dataclass(frozen=True)
class Refusal:
    """Why a weakness earned no tag, in one phase (``phase_id``) or anywhere (None)."""

    weakness_id: str
    phase_id: str | None
    reason: Reason


@dataclass(frozen=True)
class TagSet:
    tags: tuple[WeaknessTag, ...]
    refused: tuple[Refusal, ...]


def direction(change: WeaknessChange) -> Direction | None:
    """How the weakness moved: ``worsened`` where it is new or its measure grew,
    ``improved`` where its measure fell or, the measure the same, it was resolved; None
    where neither verdict nor measure moved, or it is absent on both plans."""
    if change.status == "absent":
        return None
    if change.status == "new":
        return "worsened"
    if change.improvement is not None and abs(change.improvement) > 1e-9:
        return "improved" if change.improvement > 0 else "worsened"
    return "improved" if change.status == "resolved" else None


def _yearly(change: PhaseChange, line_id: str) -> float:
    line = change.line(line_id)
    return abs((line.optimized or 0.0) - (line.base or 0.0)) / (line.years if line.per_year else 1)


def judge(
    weaknesses: Sequence[WeaknessChange],
    placements: Sequence[WeaknessPlacement],
    phases: Sequence[Phase],
    changes: Sequence[PhaseChange],
    links: Sequence[Link],
) -> TagSet:
    """The tags the three conditions allow, in phase order and then the weaknesses'
    order, and why each weakness that earned none in a phase was refused there."""
    placed = {p.weakness_id: p for p in placements}
    phase_by = {p.phase_id: p for p in phases}
    change_by = {c.phase_id: c for c in changes}
    order = {p.phase_id: k for k, p in enumerate(phases)}
    link_by = {k.phase_id: k for k in links if k.link_id == "pretax_balance"}
    found: list[tuple[int, int, WeaknessTag]] = []
    refused: list[Refusal] = []
    for w_order, change in enumerate(weaknesses):
        wid = change.weakness_id
        moved = direction(change)
        if moved is None:
            refused.append(Refusal(wid, None, "not_moved"))
            continue
        rows = {role: row for (w, role), row in TABLE.items() if w == wid}
        if not any((row[1] if moved == "improved" else row[2]) for row in rows.values()):
            refused.append(Refusal(wid, None, "no_tag_row"))
            continue
        placement = placed.get(wid)
        if placement is None or not placement.acts_in:
            refused.append(Refusal(wid, None, "not_placed"))
            continue
        sides = {s.side: s.moved for s in placement.sides}
        first_rmd = next((p.phase_id for p in placement.acts_in if p.role == "rmd_years"), None)
        rmd_link = link_by.get(first_rmd) if first_rmd is not None else None
        earned: dict[str, str] = {}
        why: dict[str, Reason] = {}
        for place in placement.acts_in:
            phase_id = place.phase_id
            if place.role not in rows or phase_id in earned:
                continue
            lines, if_improved, if_worsened = rows[place.role]
            want = if_improved if moved == "improved" else if_worsened
            if want is None:
                continue
            if place.role in SIDES:
                side, side_moved = SIDES[place.role]
                if sides.get(side) != side_moved:
                    why.setdefault(phase_id, "side")
                    continue
            if place.role in NEEDS_LINK and (rmd_link is None or not rmd_link.passed):
                why.setdefault(phase_id, "link")
                continue
            phase_change = change_by[phase_id]
            matching = [k for k in lines if phase_change.line(k).moved == want]
            if not matching:
                why.setdefault(phase_id, "decision")
                continue
            line_id = max(matching, key=lambda k: (_yearly(phase_change, k), -lines.index(k)))
            if phase_by[phase_id].years == 1:
                why[phase_id] = "one_year"
                continue
            earned[phase_id] = line_id
        for phase_id, line_id in earned.items():
            tag = WeaknessTag(
                weakness_id=wid,
                label=change.label,
                status=change.status,
                relation="addresses" if moved == "improved" else "adds_to",
                phase_id=phase_id,
                line_id=line_id,
            )
            found.append((order[phase_id], w_order, tag))
        for phase_id, reason in why.items():
            if phase_id not in earned:
                refused.append(Refusal(wid, phase_id, reason))
    found.sort(key=lambda x: (x[0], x[1]))
    return TagSet(tags=tuple(t for _, _, t in found), refused=tuple(refused))
