"""Each plan's figures in a phase, how the lines moved, and how the phases add up.

Everything here is read from the yearly rows on the mean path (`TaxYear`), the path
outcomes (`SimulatedPaths`) and the engine's mean-path estate (`MeanPathEstate`). The
records hold sums over a phase and its number of years; a yearly line is compared and
shown as its average, made once, here and at display. The floors and display rules are
in `rules`.
"""

from collections import Counter
from collections.abc import Sequence
from itertools import accumulate
from typing import Any

import numpy as np

from ..contracts import MeanPathEstate, SimulatedPaths, TaxYear
from ..contracts.phases import (
    BracketChange,
    BracketReading,
    BracketYears,
    LineChange,
    Moved,
    Phase,
    PhaseChange,
    PhaseFigures,
    Rollup,
    Span,
    Swap,
)
from . import rules
from .cut import PhaseInputError, PhaseSpan


def bracket_of(row: TaxYear, allowance: float) -> float:
    """The federal bracket that holds the year's taxable income less ``allowance``,
    read from the last dollar (never from the row's `marginal_rate`, the rate on the
    next dollar); 0.0 for a year with taxable income under the allowance."""
    income = row.taxable_income - allowance
    if income <= 0.0:
        return 0.0
    for rate, top in zip(row.bracket_rates, row.bracket_tops, strict=True):
        if top is None or income <= top:
            return rate
    return row.bracket_rates[-1]


def filled_to_top(row: TaxYear, allowance: float) -> bool:
    """Whether the year's taxable income ends within ``allowance`` of a bracket's top."""
    income = row.taxable_income
    return income > allowance and any(
        top is not None and abs(income - top) <= allowance for top in row.bracket_tops
    )


def pretax_runs_out(rows: Sequence[TaxYear]) -> int | None:
    """The plan-year index in which the plan's pre-tax account runs out: the first year
    that ends at or under a dollar after it held more, or after the year drew on it.
    None when it never runs out, or never held anything."""
    for i, row in enumerate(rows):
        if row.tax_deferred_balance > rules.EMPTY:
            continue
        held = rows[i - 1].tax_deferred_balance > rules.EMPTY if i else False
        drew = row.pretax_withdrawal + row.roth_conversion > rules.CENT
        if held or drew:
            return i
    return None


def income_received(row: TaxYear) -> float:
    """All income received: `magi` with the whole Social Security benefit in place of its
    taxable part. The effective tax rate's denominator."""
    return row.magi - row.taxable_social_security + row.social_security


def is_short(row: TaxYear) -> bool:
    """A year short of the need: not funded within the path tolerance, where the
    simulator judges that, else by the row's own `funded` flag."""
    funded = row.funded_within_tolerance
    return not (row.funded if funded is None else funded)


def paths_funded(paths: SimulatedPaths | None, last: int) -> int | None:
    """How many paths have no short year up to plan year ``last``."""
    if paths is None:
        return None
    return sum(f is None or f > last for f in paths.first_short_plan_year)


def effective_rate(tax: float, income: float) -> float:
    return tax / income if income > 1.0 else 0.0


def phase_figures(
    subject: str,
    run_id: str,
    rows: Sequence[TaxYear],
    span: PhaseSpan,
    *,
    allowance: float,
    paths: SimulatedPaths | None,
) -> PhaseFigures:
    years = rows[span.start : span.stop]
    brackets = Counter(bracket_of(r, allowance) for r in years)
    runs_out = pretax_runs_out(rows)
    last = years[-1]
    return PhaseFigures(
        subject=subject,
        run_id=run_id,
        years=len(years),
        sums={field: sum(getattr(r, field) for r in years) for field in rules.SUMMED},
        income_received=sum(income_received(r) for r in years),
        brackets=tuple(BracketYears(rate=k, years=v) for k, v in sorted(brackets.items())),
        filled_to_top=sum(filled_to_top(r, allowance) for r in years),
        surcharge_years=sum(r.irmaa_tier > 0 for r in years),
        short_years=sum(is_short(r) for r in years),
        short_amount=sum(max(0.0, r.need - r.spending) for r in years if is_short(r)),
        paths_funded=paths_funded(paths, span.stop - 1),
        pretax_entering=rows[span.start - 1].tax_deferred_balance if span.start else None,
        tax_paid_to_date=sum(r.total_tax for r in rows[: span.stop]),
        savings_held=_held(last),
        pretax_runs_out=(
            rows[runs_out].year
            if runs_out is not None and span.start <= runs_out < span.stop - 1
            else None
        ),
    )


def reading(figures: PhaseFigures) -> BracketReading:
    """The bracket with the most years on one plan; brackets that tie are each named."""
    most = max(b.years for b in figures.brackets)
    rates = tuple(b.rate for b in figures.brackets if b.years == most)
    return BracketReading(
        rates=rates,
        years=most,
        of_years=figures.years,
        strict=len(rates) == 1 and 2 * most > figures.years,
    )


def bracket_change(base: PhaseFigures, optimized: PhaseFigures) -> BracketChange:
    """The direction compares the bracket with the most years on each side, the higher
    one on a tie; where that is equal and only a tie differs, the line reads the same."""
    b, o = reading(base), reading(optimized)
    high_b, high_o = max(b.rates), max(o.rates)
    moved: Moved = "higher" if high_o > high_b else "lower" if high_o < high_b else "same"
    no_income = (BracketYears(rate=0.0, years=base.years),)
    return BracketChange(
        base=b,
        optimized=o,
        moved=moved,
        tie_only=moved == "same" and b.rates != o.rates,
        printed=not (base.brackets == no_income and optimized.brackets == no_income),
    )


def phase_change(
    phase: Phase,
    base_rows: Sequence[TaxYear],
    optimized_rows: Sequence[TaxYear],
    *,
    need: float,
    paths: int | None,
) -> PhaseChange:
    b, o = phase.base, phase.optimized
    values: dict[str, tuple[float | None, float | None]] = {
        field: (b.sums[field], o.sums[field]) for field in rules.SUMMED
    }
    values.update(
        effective_rate=(
            effective_rate(b.sums["total_tax"], b.income_received),
            effective_rate(o.sums["total_tax"], o.income_received),
        ),
        surcharge_years=(b.surcharge_years, o.surcharge_years),
        short_years=(b.short_years, o.short_years),
        paths_funded=(b.paths_funded, o.paths_funded),
        pretax_entering=(b.pretax_entering, o.pretax_entering),
        tax_paid_to_date=(b.tax_paid_to_date, o.tax_paid_to_date),
        savings_held=(b.savings_held, o.savings_held),
    )
    lines = tuple(
        rules.line(
            line_id,
            group,
            unit,
            *values[line_id],
            phase.years,
            per_year=unit == "dollars" and group in ("decision", "rule", "impact"),
            floor=rules.floor_of(group, unit, paths),
        )
        for line_id, group, unit in rules.LINES
    )
    if rules.ACCOUNT_SPLIT_SHOWN:
        lines += account_lines(phase, base_rows, optimized_rows)
    by_id = {line.line_id: line for line in lines}
    bracket = bracket_change(b, o)
    decided = [by_id[k] for k in rules.DECISION if by_id[k].moved != "same"]
    lead = max(decided, key=_yearly_change).line_id if decided else None
    return PhaseChange(
        phase_id=phase.phase_id,
        first_year=phase.first_year,
        lines=lines,
        bracket=bracket,
        lead=lead,
        changed=bool(decided),
        impact_moved=bracket.moved != "same" or any(by_id[k].moved != "same" for k in rules.IMPACT),
        swaps=swaps(phase, base_rows, optimized_rows, need=need),
    )


def account_lines(
    phase: Phase, base_rows: Sequence[TaxYear], optimized_rows: Sequence[TaxYear]
) -> tuple[LineChange, ...]:
    """What each kind of account holds at the end of the phase's last year, on both plans
    (group ``running``, like Savings held), in display order. They add to Savings held
    to the cent at every phase end, on both plans (`check_accounts`)."""
    last = phase.first_plan_year + phase.years - 1
    b, o = base_rows[last], optimized_rows[last]
    by_id = {
        line_id: rules.line(
            line_id,
            "running",
            "dollars",
            getattr(b, field),
            getattr(o, field),
            phase.years,
            per_year=False,
            floor=rules.floor_of("running", "dollars"),
        )
        for line_id, field in rules.ACCOUNT_BALANCES
    }
    lines = tuple(by_id[line_id] for line_id in rules.ACCOUNT_LINES)
    check_accounts(phase, lines, held=(phase.base.savings_held, phase.optimized.savings_held))
    return lines


def check_accounts(phase: Phase, lines: Sequence[LineChange], *, held: tuple[float, float]) -> None:
    """The account lines add to Savings held within a cent on both plans."""
    by_id = {line.line_id: line for line in lines}
    for subject, total in zip(("base", "optimized"), held, strict=True):
        parts = sum(getattr(by_id[line_id], subject) for line_id, _ in rules.ACCOUNT_BALANCES)
        if abs(parts - total) > rules.CENT:
            raise PhaseInputError(
                f"the {subject} plan's accounts at the end of {phase.last_year} "
                f"({parts:.2f}) do not add to its savings held ({total:.2f})"
            )


def swaps(
    phase: Phase,
    base_rows: Sequence[TaxYear],
    optimized_rows: Sequence[TaxYear],
    *,
    need: float,
) -> tuple[Swap, ...]:
    """Withdrawal lines that are higher in some years of the phase and lower in others,
    each way adding up to half a year's need or more. Where a plan's pre-tax account
    runs out inside the phase (not in its last year), the line is split after that
    year; otherwise it is told by its counts of years."""
    start = phase.first_plan_year
    stop = start + phase.years
    out = []
    for field in rules.SWAP_LINES:
        diffs = [
            getattr(o, field) - getattr(b, field)
            for b, o in zip(base_rows[start:stop], optimized_rows[start:stop], strict=True)
        ]
        higher = sum(d for d in diffs if d > 0)
        lower = -sum(d for d in diffs if d < 0)
        if higher < rules.SWAP_SHARE * need or lower < rules.SWAP_SHARE * need:
            continue
        runs_out = [
            (at, subject)
            for subject, rows in (("base", base_rows), ("optimized", optimized_rows))
            if (at := pretax_runs_out(rows)) is not None and start <= at < stop - 1
        ]
        by, split = None, ()
        if runs_out:
            at, by = min(runs_out)
            split = tuple(
                _span(field, base_rows, optimized_rows, a, z)
                for a, z in ((start, at + 1), (at + 1, stop))
            )
        out.append(
            Swap(
                line_id=field,
                years_higher=sum(d > rules.DOLLAR_FLOOR for d in diffs),
                years_lower=sum(d < -rules.DOLLAR_FLOOR for d in diffs),
                higher_by=higher,
                lower_by=lower,
                runs_out_by=by,
                spans=split,
            )
        )
    return tuple(out)


def rollup(
    phases: Sequence[Phase],
    base_rows: Sequence[TaxYear],
    optimized_rows: Sequence[TaxYear],
    *,
    first_rmd: int,
    estates: tuple[MeanPathEstate | None, MeanPathEstate | None],
) -> Rollup:
    """How the phases add up. ``first_rmd`` is the earlier of the two plans' first RMD
    years, as a plan-year index (the number of years when neither plan has one)."""
    n = len(base_rows)
    tax_b = sum(p.base.sums["total_tax"] for p in phases)
    tax_o = sum(p.optimized.sums["total_tax"] for p in phases)
    lifetime = _total("lifetime_tax", tax_b, tax_o, n)
    split = None
    if first_rmd < n:
        split = tuple(
            _total(
                line_id,
                sum(r.total_tax for r in base_rows[a:z]),
                sum(r.total_tax for r in optimized_rows[a:z]),
                z - a,
            )
            for line_id, a, z in (
                ("tax_before_first_rmd", 0, first_rmd),
                ("tax_from_first_rmd", first_rmd, n),
            )
        )
    rate = rules.line(
        "lifetime_rate",
        "total",
        "rate",
        effective_rate(tax_b, sum(map(income_received, base_rows))),
        effective_rate(tax_o, sum(map(income_received, optimized_rows))),
        n,
        per_year=False,
        floor=rules.RATE_FLOOR,
    )
    estate_b, estate_o = estates
    estate = {}
    if estate_b is not None and estate_o is not None:
        estate = {
            "estate_before_heirs_tax": _total(
                "estate_before_heirs_tax",
                estate_b.before_heirs_tax,
                estate_o.before_heirs_tax,
                n,
            ),
            "estate_after_heirs_tax": _total(
                "estate_after_heirs_tax", estate_b.after_heirs_tax, estate_o.after_heirs_tax, n
            ),
        }
    return Rollup(
        years=n,
        lifetime_tax=lifetime,
        first_rmd_year=base_rows[first_rmd].year if split else None,
        tax_before_first_rmd=split[0] if split else None,
        tax_from_first_rmd=split[1] if split else None,
        lifetime_rate=rate,
        running_tax_below_after=_below_after(lifetime, base_rows, optimized_rows),
        **estate,
    )


def check_paths(
    base: SimulatedPaths | None,
    optimized: SimulatedPaths | None,
    n: int,
    traces: tuple[Any, Any] = (None, None),
) -> None:
    """Both plans' path outcomes must cover the same paths, each first short year a year
    of the plan and each path with its cut; their stress paths must be the same, each
    stress read on all of them; a plan's per-path tax and savings (``traces``) must hold
    each of its paths over every year of the plan."""
    counts, stresses = set(), set()
    for subject, paths, trace in (
        ("base", base, traces[0]),
        ("optimized", optimized, traces[1]),
    ):
        if paths is None:
            continue
        count = len(paths.first_short_plan_year)
        counts.add(count)
        if any(f is not None and not 0 <= f < n for f in paths.first_short_plan_year):
            raise PhaseInputError(f"the {subject} plan's paths fall short outside its years")
        if len(paths.shortfall) != count:
            raise PhaseInputError(f"the {subject} plan's paths and their cuts differ in number")
        k = paths.stress_paths
        if k > count or any(len(flags) != k for flags in paths.stress_funded.values()):
            raise PhaseInputError(
                f"the {subject} plan's stress outcomes do not cover its {k} stress paths"
            )
        stresses.add((k, frozenset(paths.stress_funded)))
        if trace is not None:
            shapes = {np.shape(trace.tax_to_date), np.shape(trace.savings)}
            if shapes != {(count, n + 1)}:
                raise PhaseInputError(
                    f"the {subject} plan's per-path trace is not {count} paths by {n + 1} years"
                )
    if len(counts) > 1:
        raise PhaseInputError("the two plans' path outcomes cover different numbers of paths")
    if len(stresses) > 1:
        raise PhaseInputError("the two plans' stress outcomes differ in stress paths or stresses")


def check_estate(subject: str, estate: MeanPathEstate | None, rows: Sequence[TaxYear]) -> None:
    """The engine's estate before heirs' tax is the last row's four balances to the cent,
    and heirs' tax never adds to it."""
    if estate is None:
        return
    held = _held(rows[-1])
    if abs(estate.before_heirs_tax - held) > rules.ESTATE_TOL:
        raise PhaseInputError(
            f"the {subject} plan's estate before heirs' tax ({estate.before_heirs_tax:.2f}) "
            f"is not its last row's balances ({held:.2f})"
        )
    if estate.after_heirs_tax > estate.before_heirs_tax + rules.ESTATE_TOL:
        raise PhaseInputError(f"the {subject} plan's estate is larger after heirs' tax")


def _held(row: TaxYear) -> float:
    return row.taxable_balance + row.tax_deferred_balance + row.roth_balance + row.hsa_balance


def _yearly_change(line: LineChange) -> float:
    return abs(line.optimized - line.base) / line.years


def _span(
    field: str,
    base_rows: Sequence[TaxYear],
    optimized_rows: Sequence[TaxYear],
    start: int,
    stop: int,
) -> Span:
    return Span(
        first_year=base_rows[start].year,
        last_year=base_rows[stop - 1].year,
        years=stop - start,
        base=sum(getattr(r, field) for r in base_rows[start:stop]),
        optimized=sum(getattr(r, field) for r in optimized_rows[start:stop]),
    )


def _total(line_id: str, base: float, optimized: float, years: int) -> LineChange:
    return rules.line(
        line_id,
        "total",
        "dollars",
        base,
        optimized,
        years,
        per_year=False,
        floor=rules.DOLLAR_FLOOR,
    )


def _below_after(
    lifetime: LineChange, base_rows: Sequence[TaxYear], optimized_rows: Sequence[TaxYear]
) -> int | None:
    """The last year the optimized plan's running total of tax is not below the base
    plan's; from the year after, it is below for good. Set only when lifetime tax is
    lower and the running total was above by more than the floor in some year."""
    if lifetime.moved != "lower":
        return None
    gap = [
        round(o - b, 6)
        for b, o in zip(
            accumulate(r.total_tax for r in base_rows),
            accumulate(r.total_tax for r in optimized_rows),
            strict=True,
        )
    ]
    if max(gap) <= rules.DOLLAR_FLOOR:
        return None
    last = max(i for i, g in enumerate(gap) if g >= 0.0)
    return base_rows[last].year
