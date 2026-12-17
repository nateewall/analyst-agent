"""The most impactful change in each changed phase (cashflow-phases.md, "The most
impactful change in each phase").

In each changed phase the optimized plan's Roth conversions, and its withdrawal mix,
are each taken out of the phase's years and the plan is replayed by its own rules on
the average-return path (`engines.base.UndoReplays`). A change's effect is the plan's
goal less the goal with the change taken out: the estate after heirs' tax on a plan
judged at its need, what the path can spend a year on a plan judged at the most it can
spend. The change with the largest effect above the floor labels the phase; two above
it within the floor of each other are about the same; otherwise no change labels it.

Each tested phase gets one link of grade ``replay`` (``undo_effect``), whose terms hold
every figure the test read, keyed by the change and never by a year: each change's
effect, or that a spending plan's quicker test found it within the floor either way,
or that taking it out leaves the path short of the need; the later years' conversions
and withdrawals by account, with the change and without it; the HSA's change in the
span; and, for the withdrawal mix, the plan's draws less the replay's by account and
whether the mix takes nothing out. `outcome` reads the label back from the terms, so
the packet and the table read the same thing. Nothing here holds an undone plan's
balances or its estate before heirs' tax.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from ..contracts.phases import Link, Phase, PhaseChange
from ..engines.base import Change, UndoReplays
from . import rules

LINK_ID = "undo_effect"
CHANGES: tuple[Change, ...] = ("conversions", "withdrawals")
WITHDRAWAL_LINES = ("pretax_withdrawal", "taxable_withdrawal", "roth_withdrawal")
ACCOUNTS = ("taxable", "pretax", "roth", "hsa")
# The accounts the withdrawal phrase names, in its order.
PHRASE_ACCOUNTS = (
    ("pretax", "pre-tax accounts"),
    ("taxable", "taxable accounts"),
    ("roth", "Roth accounts"),
)
WITHDRAWAL_MIX = "the withdrawal mix"

Kind = Literal["label", "tie", "none", "short"]


def tested(change: PhaseChange) -> tuple[Change, ...]:
    """The changes a phase tests: the conversions where that line moved, the withdrawal
    mix where a pre-tax, taxable or Roth withdrawal line moved. A rule line (the RMD,
    the HSA, the surplus) is never tested, so a phase where only one moved tests
    nothing."""
    out: list[Change] = []
    if change.line("roth_conversion").moved != "same":
        out.append("conversions")
    if any(change.line(k).moved != "same" for k in WITHDRAWAL_LINES):
        out.append("withdrawals")
    return tuple(out)


def lead_change(change: PhaseChange) -> Change | None:
    """The change the phase's lead decision line belongs to."""
    if change.lead is None:
        return None
    return "conversions" if change.lead == "roth_conversion" else "withdrawals"


def _spending_effect(handle: UndoReplays, undo, goal: float) -> float | None:
    """The quicker test on a plan judged at the most it can spend: the change taken out,
    the path is replayed at the plan's own figure less the floor and plus the floor. A
    full search runs only where the first falls short (the change adds more than the
    floor a year) or the second funds (it lowers spending by more than the floor);
    otherwise the effect is within the floor either way and None."""
    floor = rules.EFFECT_FLOOR
    if not handle.mean_funds_at(undo, max(0.0, goal - floor)) or handle.mean_funds_at(
        undo, goal + floor
    ):
        return goal - handle.mean_goal(undo)
    return None


def _phase_link(
    handle: UndoReplays, phase: Phase, change: PhaseChange, goal: float, check: float
) -> Link:
    spending = handle.goal == "spending"
    a, n = phase.first_plan_year, phase.years
    later_from = a + n
    terms: dict[str, float] = {
        "spending": float(spending),
        "floor": rules.EFFECT_FLOOR,
        "self_check": check,
    }
    own_later = handle.later_dollars(None, later_from)
    terms.update({f"later_{k}": v for k, v in own_later.items()})
    own_span = handle.span_draws(None, a, n)
    for c in tested(change):
        undo = (a, n, c)
        if spending:
            effect = _spending_effect(handle, undo, goal)
        elif handle.mean_funds_at(undo):
            effect = goal - handle.mean_goal(undo)
        else:
            effect = None
            terms[f"{c}_short"] = 1.0
        span = handle.span_draws(undo, a, n)
        if c == "withdrawals":
            for k in ACCOUNTS:
                terms[f"withdrawals_{k}_drawn"] = own_span[k] - span[k]
            same_draws = all(abs(own_span[k] - span[k]) <= rules.NOTHING_OUT * n for k in ACCOUNTS)
            if same_draws and effect is None and spending:
                # Within the floor either way: search fully, to tell a mix that takes
                # nothing out from one that moves spending a little.
                effect = goal - handle.mean_goal(undo)
            terms["withdrawals_nothing_out"] = float(
                same_draws and effect is not None and abs(effect) < rules.NOTHING_OUT
            )
        else:
            terms[f"{c}_hsa_moved"] = own_span["hsa"] - span["hsa"]
        if effect is not None:
            terms[c] = effect
        elif spending:
            terms[f"{c}_within_floor"] = 1.0
        later = handle.later_dollars(undo, later_from)
        terms.update({f"{c}_later_{k}": v for k, v in later.items()})
    link = Link(
        link_id=LINK_ID,
        grade="replay",
        phase_id=phase.phase_id,
        terms=terms,
        passed=False,
    )
    return link.model_copy(update={"passed": outcome(link, phase).kind in ("label", "tie")})


def undo_links(
    phases: Sequence[Phase],
    changes: Sequence[PhaseChange],
    handle: UndoReplays | None,
    *,
    estate_after: float | None,
) -> tuple[tuple[Link, ...], str]:
    """One ``undo_effect`` link per changed phase, and the comparison's ``undo``: the
    reader's version, or ``missing`` with no link where there is no reader, the
    engine reports no estate, the replay with nothing taken out does not reproduce the
    published estate after heirs' tax to the cent (the self-check), or a plan judged at
    its need does not fund it on the average-return path."""
    if handle is None or estate_after is None:
        return (), "missing"
    check = abs(handle.mean_estate(None) - estate_after)
    if check > rules.CENT:
        return (), "missing"
    if handle.goal == "estate" and not handle.mean_funds_at(None):
        return (), "missing"
    goal = handle.mean_goal(None)
    links = tuple(
        _phase_link(handle, phase, change, goal, check)
        for phase, change in zip(phases, changes, strict=True)
        if tested(change)
    )
    return links, handle.version


@dataclass(frozen=True)
class Outcome:
    """What a phase's ``undo_effect`` link says.

    ``kind`` is ``label`` (one change adds the most), ``tie`` (two add about the same),
    ``none`` (no change adds more than the floor) or ``short`` (taking a change out
    leaves the path short of the need, so the estates do not compare: nothing is said).
    ``label`` is the labelled change, or both on a tie in `CHANGES`' order. ``effects``
    holds each effect computed; a change in ``within`` is known only to be within the
    floor either way (a spending plan's quicker test). ``nothing_out`` is whether the
    withdrawal mix takes nothing out."""

    phase_id: str
    spending: bool
    tested: tuple[Change, ...]
    effects: dict[str, float]
    within: frozenset[str]
    nothing_out: bool
    kind: Kind
    label: tuple[Change, ...]


def outcome(link: Link, phase: Phase) -> Outcome:
    t = link.terms
    tested_ = tuple(c for c in CHANGES if c in t or f"{c}_within_floor" in t or f"{c}_short" in t)
    effects = {c: t[c] for c in tested_ if c in t}
    nothing_out = bool(t.get("withdrawals_nothing_out", 0.0))
    floor = t.get("floor", rules.EFFECT_FLOOR)
    kind: Kind
    label: tuple[Change, ...] = ()
    if any(f"{c}_short" in t for c in tested_):
        kind = "short"
    else:
        above = {
            c: e
            for c, e in effects.items()
            if e > floor and not (c == "withdrawals" and nothing_out)
        }
        if not above:
            kind = "none"
        elif len(above) == 2 and abs(above["conversions"] - above["withdrawals"]) <= rules.NEAR_TIE:
            kind, label = "tie", CHANGES
        else:
            kind, label = "label", (max(above, key=above.__getitem__),)
    return Outcome(
        phase_id=phase.phase_id,
        spending=bool(t.get("spending", 0.0)),
        tested=tested_,
        effects=effects,
        within=frozenset(c for c in tested_ if f"{c}_within_floor" in t),
        nothing_out=nothing_out,
        kind=kind,
        label=label,
    )


def small(result: Outcome, c: Change) -> bool:
    """Whether taking ``c`` out moves the goal by the floor or less, either way."""
    if c in result.within:
        return True
    effect = result.effects.get(c)
    return effect is not None and abs(effect) <= rules.EFFECT_FLOOR


def withdrawal_phrase(link: Link, phase: Phase) -> str:
    """What taking the withdrawal mix out removes, from the plan's draws against the
    replay's by account over the span, with the floor a year: for example "drawing less
    from pre-tax accounts and more from Roth accounts than its fallback order would";
    "the withdrawal mix" where no account moves by the floor."""
    floor = rules.EFFECT_FLOOR * phase.years
    parts = []
    for account, noun in PHRASE_ACCOUNTS:
        drawn = link.terms.get(f"withdrawals_{account}_drawn", 0.0)
        if drawn > floor:
            parts.append(f"more from {noun}")
        elif drawn < -floor:
            parts.append(f"less from {noun}")
    if not parts:
        return WITHDRAWAL_MIX
    listed = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
    return f"drawing {listed} than its fallback order would"


def link_of(links: Sequence[Link], phase_id: str) -> Link | None:
    """A phase's ``undo_effect`` link, passed or not."""
    return next((k for k in links if k.link_id == LINK_ID and k.phase_id == phase_id), None)


__all__ = [
    "CHANGES",
    "LINK_ID",
    "Outcome",
    "lead_change",
    "link_of",
    "outcome",
    "small",
    "tested",
    "undo_links",
    "withdrawal_phrase",
]
