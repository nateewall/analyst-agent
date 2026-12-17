"""Links: causes code has tested on the two plans' rows, each an identity or arithmetic on
figures the comparison holds (grade ``exact``).

Build step 3 adds the one the weakness tags need, ``pretax_balance``; build step 4 adds
the others of the spec's Causes table.
"""

from collections.abc import Sequence

from ..contracts import Link, Phase, PhaseChange, TaxYear
from . import rules


def pretax_balance(
    phase: Phase, change: PhaseChange, base: Sequence[TaxYear], optimized: Sequence[TaxYear]
) -> Link | None:
    """RMDs are lower in ``phase`` because the pre-tax balance entering it is lower, and
    the balance is lower because more was converted or withdrawn before it.

    Tested where the phase's RMD line is lower, in any phase but the one holding the
    plan's first year. It passes when the RMD's share of the balance before is equal on
    both plans in every year of the phase (within `rules.SHARE_TOL`, where either plan
    has an RMD and both have a balance before over `rules.SHARE_BALANCE`; a year where
    only one plan has an RMD compares its share with none, and fails), the balance
    entering the phase is lower, and conversions plus pre-tax withdrawals before the
    phase are higher, each by more than the floor of its line."""
    start = phase.first_plan_year
    if start == 0 or change.line("rmd").moved != "lower":
        return None
    gap, compared = 0.0, 0
    for i in range(start, start + phase.years):
        b, o = base[i], optimized[i]
        before_b, before_o = base[i - 1].tax_deferred_balance, optimized[i - 1].tax_deferred_balance
        if max(b.rmd, o.rmd) <= rules.CENT or min(before_b, before_o) <= rules.SHARE_BALANCE:
            continue
        compared += 1
        gap = max(gap, abs(o.rmd / before_o - b.rmd / before_b))
    entering = change.line("pretax_entering")
    drawn_b = sum(r.roth_conversion + r.pretax_withdrawal for r in base[:start])
    drawn_o = sum(r.roth_conversion + r.pretax_withdrawal for r in optimized[:start])
    more_drawn = rules.moved(drawn_b, drawn_o, rules.DOLLAR_FLOOR) == "higher"
    return Link(
        link_id="pretax_balance",
        grade="exact",
        phase_id=phase.phase_id,
        terms={
            "rmd_base": change.line("rmd").base,
            "rmd_optimized": change.line("rmd").optimized,
            "entering_base": entering.base,
            "entering_optimized": entering.optimized,
            "before_base": drawn_b,
            "before_optimized": drawn_o,
            "share_gap": gap,
            "share_years": float(compared),
        },
        passed=gap <= rules.SHARE_TOL and entering.moved == "lower" and more_drawn,
    )


def links(
    phases: Sequence[Phase],
    changes: Sequence[PhaseChange],
    base: Sequence[TaxYear],
    optimized: Sequence[TaxYear],
) -> tuple[Link, ...]:
    """Every link tested on the phases, in phase order."""
    found = (
        pretax_balance(phase, change, base, optimized)
        for phase, change in zip(phases, changes, strict=True)
    )
    return tuple(link for link in found if link is not None)
