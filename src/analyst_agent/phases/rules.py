"""Every floor and display rule of the cashflow phases, in one place.

A line has moved when the two plans differ by more than its floor, decided on the
unrounded difference; then the figure is rounded for display. The floors are display
rules and may be disclosed: they are not weakness thresholds. The owner set the dollar
floor on 2026-12-15 and kept the rate and paths floors on 2026-12-16, all for now.
"""

import math
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from .. import formatting
from ..contracts import Better, Unit
from ..contracts.phases import BracketReading, LineChange, LineGroup, LineUnit, Moved

# phases-0.3 (step 5b): the most impactful label in each changed phase (`effects`) and the
# four account lines under Savings held at each phase end.
COMPARISON_RULES_VERSION = "phases-0.3"

LABELS = {
    "pre_ss": "Pre-Social Security years",
    "partial_benefit": "Partial-benefit years",
    "full_benefit": "Full-benefit years",
    "early_rmd": "Early RMD years",
    "last_ten": "Last ten years",
    "working": "Working years",
    "penalty": "Penalty years",
    "survivor": "Survivor years",
}

# Floors. A yearly dollar line (decision, rule, taxable income, tax) is compared as its
# yearly average, so a phase's length does not shrink the floor; a total over several
# years (a running line, lifetime tax, the estate) against the same dollar amount.
DOLLAR_FLOOR = 500.0
RATE_FLOOR = 0.005  # the effective tax rate: half a point
PATHS_SHARE = 0.005  # paths funded through a phase: this share of the paths

# Reading the rows. Amounts are to the cent, so more than half a cent counts as nonzero.
CENT = 0.005
# A year's Social Security within this of the plan's highest is the full benefit (the
# same rounding allowance the interim library uses).
BENEFIT_TOL = 1.00
# A pre-tax account at or under a dollar has run out.
EMPTY = 1.0
# The bracket of a year is read from its taxable income less this share of the need, so
# a few dollars over a bracket's top do not move the year up a bracket. Not a change
# floor.
BRACKET_ALLOWANCE_SHARE = 0.005
# A withdrawal line higher in some years of a phase and lower in others is a swap when
# each way adds up to this share of a year's need or more.
SWAP_SHARE = 0.5
# The estate the engine reports must be the last row's four balances to the cent.
ESTATE_TOL = 0.01
# The pretax_balance link: an RMD's share of the balance before is equal on both plans
# within one part in ten thousand, compared where either plan has an RMD and both have a
# balance before of more than a thousand dollars.
SHARE_TOL = 1e-4
SHARE_BALANCE = 1_000.0

# The most impactful label (`effects`). A change labels a phase when taking it out of the
# phase's years would lower the plan's goal by more than the dollar floor (a year, on a
# plan judged at the most it can spend); two changes above it within the floor of each
# other are about the same. A withdrawal mix whose replay draws within a dollar a year of
# the plan on each account, and moves the goal by under a dollar, takes nothing out.
EFFECT_FLOOR = DOLLAR_FLOOR
NEAR_TIE = DOLLAR_FLOOR
NOTHING_OUT = 1.0

# Savings by account at each phase end, under Savings held: shown since the owner ruled
# the heirs' tax rate a key assumption the disclosure may state (2026-12-17). With False
# they are built and checked in tests only, and no phase carries them.
ACCOUNT_SPLIT_SHOWN = True
# (line id, the row's end-of-year balance), in the order Savings held adds them.
ACCOUNT_BALANCES = (
    ("held_taxable", "taxable_balance"),
    ("held_pretax", "tax_deferred_balance"),
    ("held_roth", "roth_balance"),
    ("held_hsa", "hsa_balance"),
)
# Their display order, under Savings held.
ACCOUNT_LINES = ("held_pretax", "held_taxable", "held_roth", "held_hsa")

# Links. Ordinary income is the sum of these parts, each rounded to the cent like the
# total, so a year's parts add to it within half a cent for each of the seven values;
# taxable income is ordinary income less the deduction used, within half a cent for each
# of the three.
PARTS = (
    "roth_conversion",
    "pretax_withdrawal",
    "taxable_social_security",
    "interest",
    "hsa_taxable",
    "other_income",
)
PARTS_TOL = 0.035
TAXABLE_TOL = 0.015
# Code writes "because" only when the term a link tests carries at least this share of
# the change it explains.
CARRIES = 0.5
# A figure the engine reports, reproduced from the path outcomes: equal to within float
# noise (a share of paths or a median, never a display).
METRIC_TOL = 1e-9
# Each stress risk and the key its paths are funded under in `SimulatedPaths`.
STRESSES = {
    "healthcare_risk": "healthcare",
    "early_retirement_risk": "early",
    "inflation_risk": "inflation",
}
# The path tests: a plan "had paid more" tax by more than the dollar floor; a pattern is
# claimed on at least this many paths where the statement holds on over half of them.
PATTERN_PATHS = 10
# Sustainable spending reads lower or higher only by more than the dollar floor a year.
SPENDING_FLOOR = DOLLAR_FLOOR

# The lines of a phase, in display order: (line id, group, unit). Dollar lines in the
# decision, rule and impact groups are yearly; the bracket line is a `BracketChange`,
# shown after taxable income.
DECISION = ("roth_conversion", "pretax_withdrawal", "taxable_withdrawal", "roth_withdrawal")
RULE = ("rmd", "hsa_withdrawal", "taxable_deposit")
SUMMED = DECISION + RULE + ("taxable_income", "total_tax")
LINES: tuple[tuple[str, LineGroup, LineUnit], ...] = (
    ("roth_conversion", "decision", "dollars"),
    ("pretax_withdrawal", "decision", "dollars"),
    ("rmd", "rule", "dollars"),
    ("taxable_withdrawal", "decision", "dollars"),
    ("roth_withdrawal", "decision", "dollars"),
    ("hsa_withdrawal", "rule", "dollars"),
    ("taxable_deposit", "rule", "dollars"),
    ("taxable_income", "impact", "dollars"),
    ("total_tax", "impact", "dollars"),
    ("effective_rate", "impact", "rate"),
    ("surcharge_years", "impact", "years"),
    ("short_years", "cover", "years"),
    ("paths_funded", "cover", "paths"),
    ("pretax_entering", "running", "dollars"),
    ("tax_paid_to_date", "running", "dollars"),
    ("savings_held", "running", "dollars"),
)
# The impact lines that make a phase's impact move (the bracket too, not the surcharge).
IMPACT = ("taxable_income", "total_tax", "effective_rate")
# Swaps are tested on the withdrawals an account running out can turn around.
SWAP_LINES = ("pretax_withdrawal", "roth_withdrawal")


def bracket_allowance(need: float) -> float:
    return BRACKET_ALLOWANCE_SHARE * need


def floor_of(group: LineGroup, unit: LineUnit, paths: int | None = None) -> float:
    if unit == "dollars":
        return DOLLAR_FLOOR
    if unit == "rate":
        return RATE_FLOOR
    if unit == "paths":
        return PATHS_SHARE * (paths or 0)
    return 0.0  # years: any difference


def moved(base: float | None, optimized: float | None, floor: float) -> Moved:
    """``higher`` or ``lower`` when the plans differ by more than ``floor``, on the
    unrounded difference (to nine places, so float noise never decides it)."""
    if base is None or optimized is None:
        return "same"
    difference = round(optimized - base, 9)
    if difference > floor:
        return "higher"
    if difference < -floor:
        return "lower"
    return "same"


def carries(term: float, change: float) -> bool:
    """Whether ``term`` moved the same way as ``change`` and is at least `CARRIES` of
    it (on the unrounded figures, to nine places)."""
    term, change = round(term, 9), round(change, 9)
    return change != 0.0 and term * change > 0.0 and abs(term) >= CARRIES * abs(change)


def pattern(holds: int | None, paths: int) -> bool:
    """Whether a statement about ``paths`` paths that holds on ``holds`` is a pattern:
    enough paths, and over half of them."""
    return holds is not None and paths >= PATTERN_PATHS and 2 * holds > paths


Shown = Literal["better", "worse", "same"]


def shows(unit: Unit, better: Better, base: float, optimized: float) -> Shown:
    """Better, worse or the same as the two figures show: the same when their displays
    are equal (the packet's rule for a metric), else by value."""
    if formatting.show(unit, base) == formatting.show(unit, optimized):
        return "same"
    return "better" if (optimized > base) == (better == "higher") else "worse"


def line(
    line_id: str,
    group: LineGroup,
    unit: LineUnit,
    base: float | None,
    optimized: float | None,
    years: int,
    *,
    per_year: bool,
    floor: float,
) -> LineChange:
    """A line on both plans. A yearly line holds sums and is compared, and shown, as
    its yearly average."""
    if per_year:
        compared = [None if v is None else v / years for v in (base, optimized)]
    else:
        compared = [base, optimized]
    return LineChange(
        line_id=line_id,
        group=group,
        unit=unit,
        base=base,
        optimized=optimized,
        years=years,
        per_year=per_year,
        floor=floor,
        moved=moved(compared[0], compared[1], floor),
        printed=not all(_zero(unit, per_year, v, years) for v in (base, optimized)),
    )


# Display ------------------------------------------------------------------------------


def half_up(x: float, step: float = 1.0) -> float:
    """``x`` rounded half away from zero to a multiple of ``step``, on its decimal
    value, as a person would round it."""
    q = (Decimal(repr(x)) / Decimal(repr(step))).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return float(q * Decimal(repr(step)))


def rounded_yearly(x: float) -> float:
    """A yearly average as shown: to the nearest $100."""
    return half_up(x, 100.0)


def show_dollars(x: float, step: float = 1.0) -> str:
    shown = half_up(x, step)
    sign = "-" if shown < 0 else ""
    return f"{sign}${abs(shown):,.0f}"


def percent(x: float) -> float:
    """A rate as a percentage to a tenth of a point, rounded half away from zero on the
    rate's decimal value (scaling the float first would round 0.0725 to 7.2)."""
    q = (Decimal(repr(x)) * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return float(q)


def show_rate(x: float) -> str:
    return f"{percent(x):.1f}%"


def show(change: LineChange, value: float | None) -> str:
    """One plan's figure on a line, as the phase table prints it: a yearly average to
    the nearest $100, a total to the dollar, a rate to a tenth of a point, a count."""
    if value is None:
        return "n/a"
    if change.unit == "dollars":
        if change.per_year:
            return show_dollars(value / change.years, 100.0)
        return show_dollars(value)
    if change.unit == "rate":
        return show_rate(value)
    return f"{int(value):,}"


def show_bracket_rate(rate: float) -> str:
    if rate <= 0.0:
        return "No taxable income"
    return f"{percent(rate):g}%"


def show_bracket(reading: BracketReading) -> str:
    """The bracket in most years with its count: "12% (6 of 6)"; brackets that tie are
    each named, "12% and 22% (2 of 4 each)"."""
    names = " and ".join(show_bracket_rate(r) for r in reading.rates)
    each = " each" if len(reading.rates) > 1 else ""
    return f"{names} ({reading.years} of {reading.of_years}{each})"


def _zero(unit: LineUnit, per_year: bool, value: float | None, years: int) -> bool:
    """Whether a figure rounds to zero as shown (the print rule)."""
    if value is None:
        return True
    if unit == "dollars":
        return (rounded_yearly(value / years) if per_year else half_up(value)) == 0.0
    if unit == "rate":
        return percent(value) == 0.0
    return math.isclose(value, 0.0)
