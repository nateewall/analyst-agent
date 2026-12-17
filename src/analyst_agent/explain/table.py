"""The phase table code prints under every packet-2 reply: every printed line of every
phase, both plans, one column a plan. The harness appends it after the guard has passed
the prose; the model never writes it.

Yearly lines are averages to the nearest $100, totals to the dollar, rates to a tenth of
a point, as `phases.rules.show` gives them. A line is printed unless both plans' figures
round to zero; the bracket follows taxable income; a swap told in two spans prints each
span after its line, except where a span is one year in a tagged phase; years short
carry the amount short, except one year in a tagged phase. No single year's figure is
printed in a tagged phase.
"""

from ..contracts import Comparison
from ..phases import rules
from . import lines as L
from .packet2 import opening, span_of


def _row(name: str, optimized: str, base: str) -> str:
    return f"| {name} | {optimized} | {base} |"


def _short(shown: str, count: float | None, amount: float, tagged: bool) -> str:
    """Years short with the amount short over them: "2 ($14,200)"."""
    if count is None or not L.short_amount_shown(count, tagged):
        return shown
    return f"{shown} ({rules.show_dollars(amount)})"


def phase_table(comparison: Comparison) -> str | None:
    """The table, as Markdown; None when the comparison has no phases."""
    if not comparison.phases:
        return None
    out = ["| | Optimized | Base |", "| --- | ---: | ---: |"]
    tagged_phases = {t.phase_id for t in comparison.tags}
    for phase, change in zip(comparison.phases, comparison.changes, strict=True):
        out.append(f"| **{span_of(phase)}, {opening(phase)}** | | |")
        tagged = phase.phase_id in tagged_phases
        swaps = {s.line_id: s for s in change.swaps}
        for line in change.lines:
            if not line.printed:
                continue
            name = L.TABLE_NOUNS[line.line_id].format(year=phase.last_year)
            optimized, base = rules.show(line, line.optimized), rules.show(line, line.base)
            if line.line_id == "short_years":
                optimized = _short(optimized, line.optimized, phase.optimized.short_amount, tagged)
                base = _short(base, line.base, phase.base.short_amount, tagged)
            out.append(_row(name, optimized, base))
            if line.line_id == "taxable_income" and change.bracket.printed:
                out.append(
                    _row(
                        L.bracket_noun(change.bracket).removeprefix("The ").capitalize(),
                        rules.show_bracket(change.bracket.optimized),
                        rules.show_bracket(change.bracket.base),
                    )
                )
            swap = swaps.get(line.line_id)
            if not L.spans_shown(swap, tagged):
                continue
            for k, span in enumerate(swap.spans):
                when = f"through {span.last_year}" if k == 0 else f"from {span.first_year}"
                out.append(
                    _row(
                        f"{name} {when}",
                        rules.show_dollars(span.optimized / span.years, 100.0),
                        rules.show_dollars(span.base / span.years, 100.0),
                    )
                )
    return "\n".join(out)
