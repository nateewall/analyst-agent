"""Packet 2's lines: the noun code gives each line of a phase, the roll-up and a stress
reading, the figures it shows in prose and in the phase table, and the one shape every
line is said in: "{Noun} is higher: {optimized}, against {base} under the base plan."

A yearly line is shown as its yearly average to the nearest $100 with " a year" in
prose (the base plan's figure, said second, drops it, as the spec's worked example
does); a total to the dollar; a rate to a tenth of a point; the bracket with its count
of years. The table prints the same figures without " a year".
"""

from ..contracts import BracketChange, BracketReading, Figure, Line, LineChange, Swap
from ..contracts.phases import LineGroup, Moved
from ..phases import rules
from .claims import anchor_of

# The noun of each line as code says it at the start of a sentence.
NOUNS = {
    "roth_conversion": "Roth conversions",
    "pretax_withdrawal": "Pre-tax withdrawals",
    "rmd": "RMDs",
    "taxable_withdrawal": "Taxable-account withdrawals",
    "roth_withdrawal": "Roth withdrawals",
    "hsa_withdrawal": "HSA withdrawals",
    "taxable_deposit": "Surplus reinvested",
    "taxable_income": "Taxable income",
    "total_tax": "Tax",
    "effective_rate": "The effective tax rate",
    "surcharge_years": "Medicare surcharge years",
    "short_years": "Years not funded in full",
    "paths_funded": "Paths funded through {year}",
    "pretax_entering": "The pre-tax balance entering these years",
    "tax_paid_to_date": "Tax paid to date",
    "savings_held": "Savings held",
    "held_pretax": "Pre-tax savings",
    "held_taxable": "Taxable savings at market value",
    "held_roth": "Roth savings",
    "held_hsa": "HSA savings",
}
# The surplus said in prose, with what it is.
SURPLUS = "Surplus reinvested, what a required withdrawal leaves over after spending,"
# The phase table's names, where they differ from the prose's.
TABLE_NOUNS = {
    **NOUNS,
    "rmd": "Of which RMD",
    "effective_rate": "Effective tax rate",
    "short_years": "Years short",
    "pretax_entering": "Pre-tax balance entering",
    "held_pretax": "Of which pre-tax",
    "held_taxable": "Of which taxable (market value)",
    "held_roth": "Of which Roth",
    "held_hsa": "Of which HSA",
}
PLURAL = {
    "roth_conversion",
    "pretax_withdrawal",
    "rmd",
    "taxable_withdrawal",
    "roth_withdrawal",
    "hsa_withdrawal",
    "surcharge_years",
    "short_years",
    "paths_funded",
    "savings_held",
    "held_pretax",
    "held_taxable",
    "held_roth",
    "held_hsa",
}
# The two decisions a tag sentence names, by the line that earned the tag.
TAGGED = {"roth_conversion": "conversions", "pretax_withdrawal": "pre-tax withdrawals"}


def bracket_noun(change: BracketChange) -> str:
    """ "The bracket in most years" on a strict majority on both plans, else "The bracket
    with the most years"; "The bracket" in a one-year phase."""
    if change.base.of_years == 1:
        return "The bracket"
    if change.base.strict and change.optimized.strict:
        return "The bracket in most years"
    return "The bracket with the most years"


def years_shown(n: float) -> str:
    n = int(n)
    return "1 year" if n == 1 else f"{n} years"


def shown(change: LineChange, value: float) -> str:
    """One plan's figure on a line, as prose gives it."""
    if change.unit == "dollars" and change.per_year:
        return rules.show(change, value) + " a year"
    if change.unit == "years":
        return years_shown(value)
    return rules.show(change, value)


def _unit(change: LineChange) -> str:
    if change.unit == "dollars":
        return "dollars_per_year" if change.per_year else "dollars"
    return {"rate": "percent", "years": "years", "paths": "count"}[change.unit]


def _value(change: LineChange, value: float) -> float:
    return value / change.years if change.unit == "dollars" and change.per_year else value


def figures(prefix: str, change: LineChange, runs: dict[str, str]) -> tuple[Figure, Figure]:
    """The optimized plan's figure, then the base plan's, named ``{prefix}.{line}`` and
    ``{prefix}.{line}_base``."""
    out = []
    for subject, suffix in (("optimized", ""), ("base", "_base")):
        value = getattr(change, subject) or 0.0
        out.append(
            Figure(
                name=f"{prefix}.{change.line_id}{suffix}",
                value=_value(change, value),
                unit=_unit(change),
                display=shown(change, value),
                run_id=runs[subject],
            )
        )
    return out[0], out[1]


def line(
    prefix: str,
    change: LineChange,
    runs: dict[str, str],
    *,
    noun: str | None = None,
    must_say: bool = False,
) -> Line:
    optimized, base = figures(prefix, change, runs)
    return Line(
        line_id=change.line_id,
        noun=noun or NOUNS[change.line_id],
        optimized=optimized,
        base=base,
        moved=change.moved,
        group=change.group,
        must_say=must_say,
    )


def bracket_shown(reading: BracketReading) -> str:
    """ "12% in 7 of 7 years", "no taxable income in 6 of 7 years", "12% and 22% in 2 of
    4 years each"; "12%" in a one-year phase."""
    names = " and ".join(rules.show_bracket_rate(r) for r in reading.rates)
    names = names[0].lower() + names[1:] if names.startswith("No") else names
    if reading.of_years == 1:
        return names
    each = " each" if len(reading.rates) > 1 else ""
    return f"{names} in {reading.years} of {reading.of_years} years{each}"


def bracket_line(
    prefix: str, change: BracketChange, runs: dict[str, str], must_say: bool = False
) -> Line:
    out = []
    for subject, suffix in (("optimized", ""), ("base", "_base")):
        reading = getattr(change, subject)
        out.append(
            Figure(
                name=f"{prefix}.bracket{suffix}",
                value=max(reading.rates),
                unit="bracket",
                display=bracket_shown(reading),
                run_id=runs[subject],
            )
        )
    return Line(
        line_id="bracket",
        noun=bracket_noun(change),
        optimized=out[0],
        base=out[1],
        moved=change.moved,
        group="impact",
        must_say=must_say,
    )


def spans_shown(swap: Swap | None, tagged: bool) -> bool:
    """Whether a swap is told in its two spans, with their figures. In a tagged phase a
    one-year span would print a single year's figure, so that swap is told by its counts
    of years."""
    if swap is None or not swap.spans:
        return False
    return not (tagged and any(span.years == 1 for span in swap.spans))


def short_amount_shown(count: float, tagged: bool) -> bool:
    """Whether one plan's amount short is given beside its years short: not when no year
    is short, and not for one year in a tagged phase, where it is that year's figure."""
    return count > 0 and not (tagged and int(count) == 1)


def span_lines(prefix: str, swap: Swap, runs: dict[str, str]) -> list[Line]:
    """A swap told in two spans: one line a span, each a yearly average over its
    years, ``"{line}@{first year}"``, its noun naming its span as the phase table does
    ("Pre-tax withdrawals through 2042", "Pre-tax withdrawals from 2043")."""
    out = []
    for k, span in enumerate(swap.spans):
        when = f"through {span.last_year}" if k == 0 else f"from {span.first_year}"
        change = rules.line(
            f"{swap.line_id}@{span.first_year}",
            "decision",
            "dollars",
            span.base,
            span.optimized,
            span.years,
            per_year=True,
            floor=rules.DOLLAR_FLOOR,
        )
        optimized, base = figures(prefix, change, runs)
        out.append(
            Line(
                line_id=change.line_id,
                noun=f"{NOUNS[swap.line_id]} {when}",
                optimized=optimized,
                base=base,
                moved=change.moved,
                group="decision",
            )
        )
    return out


def total_line(
    line_id: str,
    noun: str,
    optimized: float,
    base: float,
    moved: Moved,
    group: LineGroup,
    unit: str,
    display: tuple[str, str],
    runs: dict[str, str],
    must_say: bool = False,
) -> Line:
    """A line code builds itself (the roll-up's, a stress reading's), named
    ``{line_id}`` and ``{line_id}_base``."""
    return Line(
        line_id=line_id,
        noun=noun,
        optimized=Figure(
            name=line_id,
            value=optimized,
            unit=unit,
            display=display[0],
            run_id=runs["optimized"],
        ),
        base=Figure(
            name=f"{line_id}_base",
            value=base,
            unit=unit,
            display=display[1],
            run_id=runs["base"],
        ),
        moved=moved,
        group=group,
        must_say=must_say,
    )


def short_line(item: Line) -> Line:
    """Years short, as the sentence says them: "2 of these years", "none of these
    years"."""

    def said(f: Figure) -> Figure:
        n = int(f.value)
        return f.model_copy(update={"display": f"{'none' if n == 0 else n} of these years"})

    return item.model_copy(update={"optimized": said(item.optimized), "base": said(item.base)})


def plural(item: Line) -> bool:
    return item.line_id.split("@")[0] in PLURAL


def lowered(text: str) -> str:
    """``text`` with its first letter lowered, unless it starts a name ("RMDs",
    "HSA", "Roth", "Medicare")."""
    first = text.split(" ")[0]
    if first.isupper() or first in ("Roth", "Medicare", "RMDs"):
        return text
    return text[0].lower() + text[1:]


def clause(item: Line, noun: str | None = None) -> str:
    """The line in its one shape, without the full stop. Where both plans show the same
    figure: "{Noun} is {figure} on both plans". The bracket gives its count after the
    plan ("12% in 7 of 7 years, against 10% under the base plan, in 6 of 7 years"), so
    the words that tie a figure to the base plan hold its rate, not its count."""
    noun = noun or item.noun
    verb = "are" if plural(item) else "is"
    optimized, base = item.optimized.display, anchor_of(item.base)
    if item.optimized.display == item.base.display:
        return f"{noun} {verb} {optimized} on both plans"
    said = item.moved if item.moved != "same" else "about the same"
    if item.optimized.unit == "bracket":
        rate, _, count = base.partition(" in ")
        count = f", in {count}" if count else ""
        return f"{noun} {verb} {said}: {optimized}, against {rate} under the base plan{count}"
    return f"{noun} {verb} {said}: {optimized}, against {base} under the base plan"


def sentence(item: Line, noun: str | None = None) -> str:
    return clause(item, noun) + "."
