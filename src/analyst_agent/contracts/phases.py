"""Cashflow phases: a plan's years cut at events no strategy moves, each plan's figures in
each phase, and how the optimized plan's figures moved against the base plan's.

Code builds every record here from both plans' yearly rows on the mean path
(`TaxYear`), the path outcomes (`SimulatedPaths`) and the mean-path estate
(`MeanPathEstate`); see `analyst_agent.phases`. They hold sums over a phase and the
number of its years, never yearly averages: code makes an average once, at display.
Amounts are in today's dollars. A year is a calendar year; ``first_plan_year`` counts
from 0 for the plan's first year.

This module imports only `common`, so `contracts.weaknesses`, which holds the
`Comparison`, can import it.
"""

from typing import Literal

from .common import Frozen

PhaseId = Literal[
    "pre_ss",
    "partial_benefit",
    "full_benefit",
    "early_rmd",
    "last_ten",
    "working",
    "penalty",
    "survivor",
]
MarkerId = Literal[
    "first_benefit",
    "full_benefit",
    "first_rmd",
    "last_wages",
    "last_penalty",
    "first_survivor",
]
SettledBy = Literal["base", "optimized", "both"]
Moved = Literal["higher", "lower", "same"]
LineGroup = Literal["decision", "rule", "impact", "cover", "running", "total"]
LineUnit = Literal["dollars", "rate", "years", "paths"]
LinkGrade = Literal["exact", "pattern", "replay", "none"]


class MarkerYears(Frozen):
    """One marker on both plans' rows, as a calendar year (None where the plan never
    reaches it). Reported where the two plans differ; never a run failure."""

    marker: MarkerId
    base: int | None
    optimized: int | None


class BracketYears(Frozen):
    """How many of a phase's years are in one federal bracket, read from the last dollar
    of the year's taxable income less a small allowance. A rate of 0 is a year with no
    taxable income."""

    rate: float
    years: int


class PhaseFigures(Frozen):
    """One plan's figures in one phase.

    ``sums`` holds the phase's sum of each row field the lines read (named as on
    `TaxYear`), and ``income_received``, the effective tax rate's denominator: all
    income received, the whole Social Security benefit in place of its taxable part.
    ``brackets`` counts the years in each bracket, lowest first. ``filled_to_top`` is
    the years whose taxable income ends within the allowance of a bracket's top.
    ``surcharge_years`` counts years with a Medicare surcharge; ``short_years`` the years
    not funded within the path tolerance (by the row's own `funded` flag where the
    simulator does not judge that), with ``short_amount`` the need they left unmet.
    ``paths_funded`` is how many simulated paths have no short year up to the phase's
    last year (None without path outcomes). ``pretax_entering`` is the pre-tax balance
    at the end of the year before the phase (None for the phase that holds the plan's
    first year). ``tax_paid_to_date`` is the tax summed from the plan's first year to the
    phase's last; ``savings_held`` the four balances at the end of the phase's last
    year. ``pretax_runs_out`` is the year the plan's pre-tax account runs out, when that
    year is in the phase and not its last.
    """

    subject: Literal["base", "optimized"]
    run_id: str
    years: int
    sums: dict[str, float]
    income_received: float
    brackets: tuple[BracketYears, ...]
    filled_to_top: int
    surcharge_years: int
    short_years: int
    short_amount: float
    paths_funded: int | None
    pretax_entering: float | None
    tax_paid_to_date: float
    savings_held: float
    pretax_runs_out: int | None = None


class Phase(Frozen):
    """A run of consecutive plan years, with both plans' figures.

    ``settled_by`` says which plan's marker opened the phase (``both`` when they agree,
    and for a phase opened by the plan's first year or by its last ten years).
    ``part_year`` is the year of a one-year partial-benefit phase told with this one.
    ``differs`` holds the markers whose two years differ, in the phase that holds the
    earlier year.
    """

    phase_id: PhaseId
    label: str
    first_year: int
    last_year: int
    first_plan_year: int
    years: int
    settled_by: SettledBy
    part_year: int | None = None
    differs: tuple[MarkerYears, ...] = ()
    base: PhaseFigures
    optimized: PhaseFigures


class LineChange(Frozen):
    """One line of a phase (or of the roll-up) on both plans, and how it moved.

    ``base`` and ``optimized`` are the phase's sums for a dollar line, counts for years
    and paths, and the ratio for a rate (None where the plan has none). With
    ``per_year`` the line is compared, and shown, as a yearly average of its sums over
    ``years``. ``moved`` is decided on the unrounded difference: ``higher`` or ``lower``
    when the plans differ by more than ``floor``, else ``same``. ``printed`` is the
    print rule: a line is printed unless both plans' figures round to zero.
    """

    line_id: str
    group: LineGroup
    unit: LineUnit
    base: float | None
    optimized: float | None
    years: int
    per_year: bool
    floor: float
    moved: Moved
    printed: bool


class BracketReading(Frozen):
    """The bracket with the most years in a phase on one plan: more than one rate when
    brackets tie, each with ``years`` years; ``strict`` when it holds a strict majority
    of the phase's years. A rate of 0 is no taxable income."""

    rates: tuple[float, ...]
    years: int
    of_years: int
    strict: bool


class BracketChange(Frozen):
    """The bracket in most years on both plans. ``moved`` compares the bracket with the
    most years on each side, the higher one on a tie; ``tie_only`` is set where that is
    the same and only a tie differs, so the line reads as the same bracket."""

    base: BracketReading
    optimized: BracketReading
    moved: Moved
    tie_only: bool
    printed: bool


class Span(Frozen):
    """Part of a phase, for a line told in two spans: both plans' sums over it."""

    first_year: int
    last_year: int
    years: int
    base: float
    optimized: float


class Swap(Frozen):
    """A withdrawal line that is higher in some years of a phase and lower in others,
    each way adding up to half a year's need or more. ``spans`` splits the phase after
    the year ``runs_out_by``'s pre-tax account runs out, when that year is in the phase;
    otherwise it is empty and the line is told by its counts of years."""

    line_id: str
    years_higher: int
    years_lower: int
    higher_by: float
    lower_by: float
    runs_out_by: Literal["base", "optimized"] | None = None
    spans: tuple[Span, ...] = ()


class PhaseChange(Frozen):
    """How the optimized plan's figures moved against the base plan's in one phase.

    ``lead`` is the decision line with the largest change, when any decision line moved;
    ``changed`` is whether one did. ``impact_moved`` is whether taxable income, the
    bracket, the tax or the effective rate moved. A rule line (the RMD, the HSA, the
    surplus reinvested) is never the lead.
    """

    phase_id: PhaseId
    first_year: int
    lines: tuple[LineChange, ...]
    bracket: BracketChange
    lead: str | None
    changed: bool
    impact_moved: bool
    swaps: tuple[Swap, ...] = ()

    def line(self, line_id: str) -> LineChange:
        return next(line for line in self.lines if line.line_id == line_id)


class Rollup(Frozen):
    """How the phases add up, over the plan's ``years``.

    ``lifetime_tax`` is the phases' tax added up, split at ``first_rmd_year`` into the
    tax before it and the tax from it (both None when no plan has an RMD year).
    ``lifetime_rate`` is the effective tax rate over the plan. ``running_tax_below_after``
    is the last year the optimized plan's running total of tax is not below the base
    plan's (from the year after, it is below for good), set only when lifetime tax is
    lower and the running total was above by more than the floor in some year. The
    estate lines are the engine's mean-path estate before and after heirs' tax (None
    when the engine reports none), checked against the last row's balances.
    """

    years: int
    lifetime_tax: LineChange
    first_rmd_year: int | None = None
    tax_before_first_rmd: LineChange | None = None
    tax_from_first_rmd: LineChange | None = None
    lifetime_rate: LineChange
    running_tax_below_after: int | None = None
    estate_before_heirs_tax: LineChange | None = None
    estate_after_heirs_tax: LineChange | None = None


class Link(Frozen):
    """A cause code has tested, in one phase (``phase_id``) or over the plan (None).

    ``grade`` is ``exact`` for an identity or arithmetic on figures the comparison
    holds, ``pattern`` for a tested fact about named paths, which is said beside the
    count of paths and never with a cause word, and ``replay`` for a figure from
    replaying the optimized plan with one change taken out of a phase's years, every
    other year left to its rules (`phases.effects`), which is said with "would" and
    never with a cause word (a replay that gives no figure, a withdrawal mix that takes
    nothing out, is said without one). ``about`` names what the link is about
    where one test runs more than once in a place: the plan (``base``, ``optimized``),
    the stress risk, the impact line or the group of paths. ``terms`` holds each figure
    the test read, by name, and ``passed`` whether it held. ``because`` says whether code
    may write "because": the link passed and the term it tests carries at least half
    of the change (an identity that passed carries all of it). ``sentence`` is what code
    writes from it, once the wording is built.
    """

    link_id: str
    grade: LinkGrade
    phase_id: PhaseId | None
    about: str | None = None
    terms: dict[str, float]
    passed: bool
    because: bool = False
    sentence: str | None = None


PathGroup = Literal["only_base", "only_optimized", "both_fail"]


class PathRow(Frozen):
    """One path only the base plan funds, read at the year the optimized plan first
    falls short on it (``plan_year``, counted from 0, and the calendar ``year``): each
    plan's tax paid before that year and savings held at its start, in today's dollars
    (None when the simulator kept no per-path detail)."""

    path: int
    plan_year: int
    year: int
    tax_before_base: float | None = None
    tax_before_optimized: float | None = None
    held_base: float | None = None
    held_optimized: float | None = None


class PathEvidence(Frozen):
    """One path test's result, on the paths of one ``group``: the paths only the base
    plan funds, only the optimized plan funds, or both plans fail (read only where
    shortfall severity reads larger and deeper on them as shown).

    The statement tested: the plan that fails a path had paid more tax before the year
    it first fell short than the other plan, by more than the dollar floor (on paths
    both fail, the optimized plan, before the earlier of the two years). ``paths`` is
    how many were read and ``holds`` on how many it holds; ``pattern`` that they are
    enough paths and it holds on over half. ``extra_*`` is the smallest, median and
    largest difference in tax paid before that year, and ``held_*`` what the plan that
    funds the path still held at its start (None for paths both fail). Without the
    simulator's per-path detail only the count is known: ``holds`` and every amount are
    None. ``rows`` are the paths only the base plan funds, one by one.
    """

    group: PathGroup
    paths: int
    holds: int | None = None
    pattern: bool = False
    extra_least: float | None = None
    extra_median: float | None = None
    extra_most: float | None = None
    held_least: float | None = None
    held_median: float | None = None
    held_most: float | None = None
    rows: tuple[PathRow, ...] = ()
