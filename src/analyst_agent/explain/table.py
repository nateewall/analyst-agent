"""The phase table code prints under every packet-2 reply: every printed line of every
phase, both plans, one column a plan. The harness appends it after the guard has passed
the prose; the model never writes it.

Yearly lines are averages to the nearest $100, totals to the dollar, rates to a tenth of
a point, as `phases.rules.show` gives them. A line is printed unless both plans' figures
round to zero; the bracket follows taxable income; a swap told in two spans prints each
span after its line, except where a span is one year in a tagged phase; years short
carry the amount short, except one year in a tagged phase. No single year's figure is
printed in a tagged phase. A phase the optimized plan's replay tested opens with its most
impactful change, a text cell so the figure is never read as a plan's own; savings by
account follow Savings held. The legends follow the table.
"""

from ..contracts import Comparison, Phase
from ..contracts.phases import Link
from ..phases import effects, rules
from . import lines as L
from .packet2 import opening, span_of

LABEL_ROW = "Most impactful, average-return path"
LABEL_LEGEND = (
    "> Most impactful: of the plan's changes in a phase, the one that adds the most to the "
    "estate after heirs' tax on the average-return path (on a plan judged at the most it "
    "can spend, to what it can spend a year). The figure is how much lower that would be "
    "with the change taken out of those years and every other year left to the optimized "
    "plan's rules. The effects of separate changes do not add up."
)
ACCOUNT_LEGEND = (
    "> Savings held, of which: what each kind of account holds at the end of the phase's "
    "last year; the taxable account at market value. The parts may not add to Savings held "
    "because of rounding."
)
CHANGE_NAMES = {"conversions": "Roth conversions", "withdrawals": "Withdrawal mix"}


def _row(name: str, optimized: str, base: str) -> str:
    return f"| {name} | {optimized} | {base} |"


def _short(shown: str, count: float | None, amount: float, tagged: bool) -> str:
    """Years short with the amount short over them: "2 ($14,200)"."""
    if count is None or not L.short_amount_shown(count, tagged):
        return shown
    return f"{shown} ({rules.show_dollars(amount)})"


def label_cell(link: Link, phase: Phase) -> str | None:
    """The most impactful row's text: "Roth conversions: adds $9,549", "Withdrawal mix:
    adds $516 a year", "None adds more than $500", "None: withdrawals already in the
    fallback order"; None where nothing is said (taking a change out leaves the path
    short of the need)."""
    result = effects.outcome(link, phase)
    a_year = " a year" if result.spending else ""

    def adds(c: str) -> str:
        return f"{rules.show_dollars(result.effects[c])}{a_year}"

    if result.kind == "label":
        c = result.label[0]
        return f"{CHANGE_NAMES[c]}: adds {adds(c)}"
    if result.kind == "tie":
        return (
            f"About the same: Roth conversions {adds('conversions')}, "
            f"withdrawal mix {adds('withdrawals')}"
        )
    if result.kind == "none":
        if result.tested == ("withdrawals",) and result.nothing_out:
            return "None: withdrawals already in the fallback order"
        return f"None adds more than $500{a_year}"
    return None


def phase_table(comparison: Comparison) -> str | None:
    """The table, as Markdown, with its legends; None when the comparison has no
    phases."""
    if not comparison.phases:
        return None
    out = ["| | Optimized | Base |", "| --- | ---: | ---: |"]
    tagged_phases = {t.phase_id for t in comparison.tags}
    labelled = accounts = False
    for phase, change in zip(comparison.phases, comparison.changes, strict=True):
        out.append(f"| **{span_of(phase)}, {opening(phase)}** | | |")
        link = effects.link_of(comparison.links, phase.phase_id)
        cell = None if link is None else label_cell(link, phase)
        if cell is not None:
            out.append(f"| {LABEL_ROW} | {cell} | |")
            labelled = True
        accounts = accounts or any(
            line.printed and line.line_id in rules.ACCOUNT_LINES for line in change.lines
        )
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
    legends = [
        legend for legend, shown in ((LABEL_LEGEND, labelled), (ACCOUNT_LEGEND, accounts)) if shown
    ]
    if legends:
        out += ["", *(f"{legend}\n>" for legend in legends[:-1]), legends[-1]]
    return "\n".join(out)
