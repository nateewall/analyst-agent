"""Cashflow phases: the cut, each plan's figures in a phase, how the lines moved and the
roll-up (build step 2); the links on the rows and on the path outcomes, the path
evidence, and what each metric reading is said as (build step 4); and the weakness tags
(build step 3) (`analyst_agent.phases`, contracts in `contracts.phases`).

Most tests run on synthetic rows. The last ones run MVP1 benchmark records through the
harness with the Owl engines (skipped unless owlplanner is installed) and check the
identities and the spec's worked examples figure for figure.
"""

import math
import sys
from pathlib import Path

import pytest

from analyst_agent import Analyst
from analyst_agent.bootstrap import build_deps
from analyst_agent.config import Settings
from analyst_agent.contracts import MeanPathEstate, SimulatedPaths, TaxYear
from analyst_agent.engines.base import Engines
from analyst_agent.engines.stub import StubEngine, stub_engines
from analyst_agent.fixtures import job_loss_at_58
from analyst_agent.harness.run import HarnessError
from analyst_agent.logs import MemoryLog
from analyst_agent.phases import PhaseInputError, Side, build, cut, figures, rules

NEED = 80_000.0
RATES = (0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37)
TOPS = (24_800.0, 100_800.0, 211_400.0, 403_550.0, 512_450.0, 768_700.0, None)


def year_row(plan_year: int, *, start: int = 2026, **values) -> TaxYear:
    """A row with nothing in it but what the test sets: a retired household spending its
    need, no income, no tax, no balances."""
    row = dict(
        year=start + plan_year,
        plan_year=plan_year,
        ages=(62 + plan_year,),
        price_index=1.0,
        need=NEED,
        spending=NEED,
        funded=True,
        social_security=0.0,
        other_income=0.0,
        rmd=0.0,
        pretax_withdrawal=0.0,
        roth_conversion=0.0,
        taxable_withdrawal=0.0,
        roth_withdrawal=0.0,
        hsa_withdrawal=0.0,
        hsa_taxable=0.0,
        taxable_deposit=0.0,
        interest=0.0,
        dividends_and_gains=0.0,
        taxable_social_security=0.0,
        ordinary_income=0.0,
        deduction_available=32_200.0,
        deduction=0.0,
        taxable_income=0.0,
        magi=0.0,
        federal_tax=0.0,
        capital_gains_tax=0.0,
        niit=0.0,
        penalty=0.0,
        state_tax=0.0,
        total_tax=0.0,
        medicare_premiums=0.0,
        irmaa_surcharge=0.0,
        irmaa_tier=0,
        marginal_rate=0.10,
        bracket_rates=RATES,
        bracket_tops=TOPS,
        bracket_room=TOPS[0],
        effective_marginal_rate=0.0,
        state_marginal_rate=0.0,
        conversion_room=None,
        taxable_balance=0.0,
        tax_deferred_balance=0.0,
        roth_balance=0.0,
        hsa_balance=0.0,
    )
    row.update(values)
    return TaxYear(**row)


def plan(n: int, **columns) -> list[TaxYear]:
    """``n`` rows; each column is a value for every year or a list of ``n`` values."""
    rows = []
    for i in range(n):
        values = {k: (v[i] if isinstance(v, list) else v) for k, v in columns.items()}
        rows.append(year_row(i, **values))
    return rows


def steps(n: int, *changes: tuple[int, float], before: float = 0.0) -> list[float]:
    """A yearly series: ``before`` until the first change's year, then each change's
    value from its year on."""
    out = [before] * n
    for at, value in changes:
        out[at:] = [value] * (n - at)
    return out


def spans(rows_b, rows_o=None):
    return [(s.phase_id, s.start, s.stop) for s in cut.cut(rows_b, rows_o or rows_b)]


def _build(rows_b, rows_o=None, **kwargs):
    rows_o = rows_o if rows_o is not None else rows_b
    return build(Side("r1", rows_b, **kwargs.pop("b", {})), Side("r3", rows_o, **kwargs), NEED)


# the cut ------------------------------------------------------------------------------


def test_a_single_person_already_claiming():
    rows = plan(30, social_security=30_000.0, rmd=steps(30, (15, 20_000.0)))
    assert spans(rows) == [("full_benefit", 0, 15), ("early_rmd", 15, 20), ("last_ten", 20, 30)]


def test_a_couple_claiming_in_different_years():
    rows = plan(
        30,
        social_security=steps(30, (3, 20_000.0), (6, 45_000.0)),
        rmd=steps(30, (15, 20_000.0)),
    )
    assert spans(rows) == [
        ("pre_ss", 0, 3),
        ("partial_benefit", 3, 6),
        ("full_benefit", 6, 15),
        ("early_rmd", 15, 20),
        ("last_ten", 20, 30),
    ]
    phases = _build(rows).phases
    assert [(p.first_year, p.last_year, p.years) for p in phases] == [
        (2026, 2028, 3),
        (2029, 2031, 3),
        (2032, 2040, 9),
        (2041, 2045, 5),
        (2046, 2055, 10),
    ]
    assert all(p.settled_by == "both" and p.part_year is None and not p.differs for p in phases)
    assert [p.label for p in phases] == [rules.LABELS[p.phase_id] for p in phases]


def test_a_first_benefit_in_a_part_year_is_told_with_the_phase_after_it():
    rows = plan(
        30,
        social_security=steps(30, (3, 8_000.0), (4, 30_000.0)),
        rmd=steps(30, (15, 20_000.0)),
    )
    # Without the merge the benefit's first year would be a phase of its own.
    raw = [(s.phase_id, s.start, s.stop) for s in cut.cut(rows, rows, merge=False)]
    assert ("partial_benefit", 3, 4) in raw
    assert spans(rows) == [
        ("pre_ss", 0, 3),
        ("full_benefit", 3, 15),
        ("early_rmd", 15, 20),
        ("last_ten", 20, 30),
    ]
    full = _build(rows).phases[1]
    assert (full.phase_id, full.first_year, full.part_year) == ("full_benefit", 2029, 2029)


def test_no_full_benefit_phase_when_the_full_benefit_starts_in_the_first_rmd_year():
    rows = plan(
        30,
        social_security=steps(30, (3, 20_000.0), (15, 45_000.0)),
        rmd=steps(30, (15, 20_000.0)),
    )
    assert spans(rows) == [
        ("pre_ss", 0, 3),
        ("partial_benefit", 3, 15),
        ("early_rmd", 15, 20),
        ("last_ten", 20, 30),
    ]


def test_years_after_the_pretax_account_empties_stay_early_rmd_years():
    # The base plan's RMDs stop when its pre-tax account is empty; the boundary is not
    # tested again each year.
    base = plan(
        30,
        social_security=30_000.0,
        rmd=steps(30, (15, 20_000.0), (18, 0.0)),
        pretax_withdrawal=steps(30, (15, 20_000.0), (18, 0.0)),
    )
    optimized = plan(30, social_security=30_000.0, rmd=steps(30, (15, 15_000.0)))
    assert spans(base, optimized) == [
        ("full_benefit", 0, 15),
        ("early_rmd", 15, 20),
        ("last_ten", 20, 30),
    ]
    # Also when both plans' RMDs stop: no year has an RMD from 18 on, and 18 and 19 are
    # still early RMD years.
    assert spans(base, base) == spans(base, optimized)


def test_a_plan_shorter_than_ten_years_is_its_last_ten_years():
    rows = plan(8, social_security=steps(8, (2, 30_000.0)), rmd=steps(8, (5, 9_000.0)))
    assert spans(rows) == [("last_ten", 0, 8)]


def test_markers_that_differ_open_the_phase_at_the_earlier_and_are_reported():
    base = plan(
        30, social_security=steps(30, (3, 20_000.0), (6, 45_000.0)), rmd=steps(30, (15, 1.0))
    )
    optimized = plan(
        30, social_security=steps(30, (4, 20_000.0), (6, 45_000.0)), rmd=steps(30, (14, 1.0))
    )
    assert spans(base, optimized) == [
        ("pre_ss", 0, 3),
        ("partial_benefit", 3, 6),
        ("full_benefit", 6, 14),
        ("early_rmd", 14, 20),
        ("last_ten", 20, 30),
    ]
    phases = {p.phase_id: p for p in _build(base, optimized).phases}
    partial, early = phases["partial_benefit"], phases["early_rmd"]
    assert partial.settled_by == "base" and early.settled_by == "optimized"
    assert [(m.marker, m.base, m.optimized) for m in partial.differs] == [
        ("first_benefit", 2029, 2030)
    ]
    assert [(m.marker, m.base, m.optimized) for m in early.differs] == [("first_rmd", 2041, 2040)]
    assert phases["full_benefit"].settled_by == "both" and not phases["full_benefit"].differs


def test_a_marker_hidden_by_precedence_is_still_reported_where_its_year_falls():
    # The optimized plan's full benefit starts inside the early RMD years, so it opens
    # no phase; the difference is reported in the phase that holds the earlier year.
    base = plan(
        30, social_security=steps(30, (3, 20_000.0), (10, 45_000.0)), rmd=steps(30, (15, 1.0))
    )
    optimized = plan(
        30, social_security=steps(30, (3, 20_000.0), (16, 45_000.0)), rmd=steps(30, (15, 1.0))
    )
    phases = {p.phase_id: p for p in _build(base, optimized).phases}
    assert [(m.marker, m.base, m.optimized) for m in phases["full_benefit"].differs] == [
        ("full_benefit", 2036, 2042)
    ]


@pytest.mark.parametrize(
    "field, value",
    [("need", NEED + 1.0), ("year", 2099), ("ages", (99,))],
)
def test_rows_that_differ_on_an_input_raise(field, value):
    base = plan(12, social_security=30_000.0)
    optimized = list(base)
    optimized[7] = optimized[7].model_copy(update={field: value})
    with pytest.raises(PhaseInputError, match=field):
        cut.check_agree(base, optimized)
    with pytest.raises(PhaseInputError):
        _build(base, optimized)


def test_rows_out_of_plan_year_order_raise():
    rows = plan(12, ages=(80,))
    swapped = [rows[1], rows[0], *rows[2:]]
    with pytest.raises(PhaseInputError, match="plan-year order"):
        _build(swapped, swapped)


def test_rows_of_different_lengths_raise():
    with pytest.raises(PhaseInputError, match="years"):
        cut.check_agree(plan(12), plan(11))


# the reserved phases --------------------------------------------------------------------


def _reserved(n=30, wages_through=None, penalty_through=None, survivor_from=None):
    ages = [(62 + i, 60 + i) for i in range(n)]
    if survivor_from is not None:
        ages = [a if i < survivor_from else (a[0], None) for i, a in enumerate(ages)]
    return plan(
        n,
        ages=ages,
        social_security=steps(n, (3, 20_000.0), (6, 45_000.0)),
        rmd=steps(n, (15, 1.0)),
        wages=[
            50_000.0 if wages_through is not None and i <= wages_through else 0.0 for i in range(n)
        ],
        contributions=0.0,
        pretax_penalty_applies=[
            penalty_through is not None and i <= penalty_through for i in range(n)
        ],
    )


def test_with_the_reserved_fields_none_or_empty_nothing_changes():
    plain = plan(
        30,
        ages=[(62 + i, 60 + i) for i in range(30)],
        social_security=steps(30, (3, 20_000.0), (6, 45_000.0)),
        rmd=steps(30, (15, 1.0)),
    )
    assert all(r.wages is None and r.pretax_penalty_applies is None for r in plain)
    assert spans(plain) == spans(_reserved())


def test_working_years_alone():
    assert spans(_reserved(wages_through=4)) == [
        ("working", 0, 5),
        ("partial_benefit", 5, 6),
        ("full_benefit", 6, 15),
        ("early_rmd", 15, 20),
        ("last_ten", 20, 30),
    ]


def test_penalty_years_alone():
    assert spans(_reserved(penalty_through=2)) == [
        ("penalty", 0, 3),
        ("partial_benefit", 3, 6),
        ("full_benefit", 6, 15),
        ("early_rmd", 15, 20),
        ("last_ten", 20, 30),
    ]


def test_survivor_years_alone():
    assert spans(_reserved(survivor_from=12)) == [
        ("pre_ss", 0, 3),
        ("partial_benefit", 3, 6),
        ("full_benefit", 6, 12),
        ("survivor", 12, 20),
        ("last_ten", 20, 30),
    ]


def test_the_reserved_last_years_are_the_later_of_the_two_plans():
    later = spans(_reserved(wages_through=4))
    assert spans(_reserved(wages_through=1), _reserved(wages_through=4)) == later
    assert spans(_reserved(wages_through=4), _reserved(wages_through=1)) == later
    longer = spans(_reserved(penalty_through=4))
    assert spans(_reserved(penalty_through=2), _reserved(penalty_through=4)) == longer
    assert spans(_reserved(penalty_through=4), _reserved(penalty_through=2)) == longer


def test_a_partial_benefit_year_cut_short_by_a_reserved_phase_is_not_merged():
    # The first benefit opens a one-year partial-benefit phase only because the survivor
    # years start the year after. It stays its own phase: the survivor years do not open
    # a year early, while both spouses are alive.
    phases = cut.cut(_reserved(survivor_from=4), _reserved(survivor_from=4))
    assert [(s.phase_id, s.start, s.stop, s.part_year) for s in phases] == [
        ("pre_ss", 0, 3, None),
        ("partial_benefit", 3, 4, None),
        ("survivor", 4, 20, None),
        ("last_ten", 20, 30, None),
    ]


def test_the_reserved_phases_together_follow_the_precedence():
    # Last ten, survivor, early RMD, working, penalty, full benefit, partial, pre-SS.
    assert spans(_reserved(wages_through=1, penalty_through=3, survivor_from=17)) == [
        ("working", 0, 2),
        ("penalty", 2, 4),
        ("partial_benefit", 4, 6),
        ("full_benefit", 6, 15),
        ("early_rmd", 15, 17),
        ("survivor", 17, 20),
        ("last_ten", 20, 30),
    ]
    # Working years beat the penalty years they cover, and lose to the early RMD years.
    assert spans(_reserved(wages_through=16, penalty_through=3)) == [
        ("working", 0, 15),
        ("early_rmd", 15, 20),
        ("last_ten", 20, 30),
    ]


# the bracket of a year ----------------------------------------------------------------


def test_a_year_a_few_dollars_over_a_top_reads_in_the_bracket_below():
    allowance = rules.bracket_allowance(NEED)
    over = year_row(0, taxable_income=TOPS[1] + 3.0)
    assert figures.bracket_of(over, allowance) == 0.12
    well_over = year_row(0, taxable_income=TOPS[1] + allowance + 50.0)
    assert figures.bracket_of(well_over, allowance) == 0.22
    assert figures.bracket_of(year_row(0, taxable_income=TOPS[1]), allowance) == 0.12


def test_a_year_with_no_taxable_income_has_no_bracket():
    allowance = rules.bracket_allowance(NEED)
    assert figures.bracket_of(year_row(0, taxable_income=0.0), allowance) == 0.0
    assert figures.bracket_of(year_row(0, taxable_income=allowance / 2), allowance) == 0.0


def _bracket_phase(incomes_b, incomes_o):
    n = len(incomes_b)
    base = plan(n, ages=(80,), taxable_income=incomes_b)
    optimized = plan(n, ages=(80,), taxable_income=incomes_o)
    built = _build(base, optimized)
    assert len(built.changes) == 1
    return built.changes[0].bracket


def test_a_tie_names_both_brackets_with_their_counts():
    low, mid, high = 20_000.0, 60_000.0, 150_000.0
    change = _bracket_phase([mid, mid, high, high], [mid, mid, mid, low])
    assert change.base.rates == (0.12, 0.22) and change.base.years == 2
    assert not change.base.strict
    assert change.optimized.rates == (0.12,) and change.optimized.years == 3
    assert change.optimized.strict
    # The direction compares the higher bracket of a tie.
    assert change.moved == "lower" and not change.tie_only


def test_most_years_without_a_majority_is_not_strict():
    low, mid, high, top = 20_000.0, 60_000.0, 150_000.0, 300_000.0
    change = _bracket_phase([mid, mid, low, high, top], [mid] * 5)
    assert change.base.rates == (0.12,) and change.base.years == 2
    assert not change.base.strict and change.base.of_years == 5


def test_a_bracket_that_differs_only_by_a_tie_reads_the_same():
    mid, high = 60_000.0, 150_000.0
    change = _bracket_phase([mid, mid, high, high], [high, high, high, mid])
    assert change.base.rates == (0.12, 0.22) and change.optimized.rates == (0.22,)
    assert change.moved == "same" and change.tie_only


def test_a_tie_only_difference_does_not_move_the_impact():
    # The same taxable income in all; the base plan ties 12% and 22%, the optimized
    # plan reads 22% in most years. The top bracket is the same, so nothing moved.
    base = plan(4, ages=(80,), taxable_income=[60_000.0, 60_000.0, 150_000.0, 150_000.0])
    optimized = plan(4, ages=(80,), taxable_income=[110_000.0] * 3 + [90_000.0])
    change = _build(base, optimized).changes[0]
    assert change.bracket.tie_only and change.bracket.moved == "same"
    assert change.line("taxable_income").moved == "same"
    assert not change.impact_moved and not change.changed
    assert rules.show_bracket(change.bracket.base) == "12% and 22% (2 of 4 each)"
    assert rules.show_bracket(change.bracket.optimized) == "22% (3 of 4)"


# floors and direction -----------------------------------------------------------------


def _four_years(**optimized):
    base = plan(4, ages=(80,))
    return _build(base, plan(4, ages=(80,), **optimized)).changes[0]


def test_a_dollar_line_moves_only_by_more_than_the_floor_a_year():
    floor = rules.DOLLAR_FLOOR
    at = _four_years(roth_conversion=floor)
    assert at.line("roth_conversion").moved == "same" and not at.changed
    over = _four_years(roth_conversion=floor + 1.0)
    assert over.line("roth_conversion").moved == "higher" and over.changed
    # Compared as a yearly average, so a phase's length does not shrink the floor.
    line = over.line("roth_conversion")
    assert line.per_year and line.years == 4 and line.optimized == 4 * (floor + 1.0)
    assert _four_years(total_tax=floor + 0.01).line("total_tax").moved == "higher"
    assert _four_years(total_tax=floor).line("total_tax").moved == "same"


def test_the_effective_rate_moves_by_more_than_half_a_point():
    income = dict(magi=100_000.0, ordinary_income=100_000.0)
    base = plan(4, ages=(80,), total_tax=10_000.0, **income)
    same = plan(4, ages=(80,), total_tax=10_000.0 + 100_000.0 * rules.RATE_FLOOR, **income)
    over = plan(4, ages=(80,), total_tax=10_000.0 + 100_000.0 * 0.0051, **income)
    assert _build(base, same).changes[0].line("effective_rate").moved == "same"
    assert _build(base, over).changes[0].line("effective_rate").moved == "higher"


def test_the_effective_rate_counts_the_whole_benefit():
    rows = plan(
        2,
        ages=(80,),
        social_security=30_000.0,
        taxable_social_security=10_000.0,
        magi=50_000.0,
        total_tax=3_000.0,
    )
    figs = _build(rows).phases[0].base
    assert figs.income_received == 2 * (50_000.0 - 10_000.0 + 30_000.0)
    assert math.isclose(_build(rows).changes[0].line("effective_rate").base, 3_000.0 / 70_000.0)


def test_paths_funded_move_by_more_than_their_share_of_the_paths():
    rows = plan(4, ages=(80,))
    k = int(1000 * rules.PATHS_SHARE)

    def paths(failing):
        return SimulatedPaths(
            first_short_plan_year=tuple([2] * failing + [None] * (1000 - failing)),
            shortfall=tuple([0.1] * failing + [0.0] * (1000 - failing)),
        )

    same = _build(rows, rows, paths=paths(k), b={"paths": paths(0)}).changes[0]
    assert same.line("paths_funded").moved == "same"
    fewer = _build(rows, rows, paths=paths(k + 1), b={"paths": paths(0)}).changes[0]
    assert fewer.line("paths_funded").moved == "lower"


def test_year_counts_move_on_any_difference_and_surcharge_years_are_no_impact():
    one = _four_years(irmaa_tier=[1, 0, 0, 0])
    assert one.line("surcharge_years").moved == "higher"
    assert not one.impact_moved and not one.changed
    short = _four_years(funded=[False, True, True, True])
    assert short.line("short_years").moved == "higher"


def test_a_total_moves_only_by_more_than_the_floor():
    floor = rules.DOLLAR_FLOOR
    base = plan(12, ages=(80,), total_tax=1_000.0)

    def lifetime(extra):
        optimized = plan(12, ages=(80,), total_tax=[1_000.0 + extra] + [1_000.0] * 11)
        return _build(base, optimized).rollup.lifetime_tax.moved

    assert lifetime(floor) == "same" and lifetime(floor + 0.01) == "higher"
    assert lifetime(-floor) == "same" and lifetime(-floor - 0.01) == "lower"
    rows = plan(12, ages=(80,), taxable_balance=150_000.0)

    def estate(after):
        mine = MeanPathEstate(before_heirs_tax=150_000.0, after_heirs_tax=after)
        theirs = MeanPathEstate(before_heirs_tax=150_000.0, after_heirs_tax=140_000.0)
        built = _build(rows, rows, estate=mine, b={"estate": theirs})
        return built.rollup.estate_after_heirs_tax.moved

    assert estate(140_000.0 + floor) == "same" and estate(140_000.0 + floor + 0.01) == "higher"


def test_a_running_tax_year_needs_the_total_above_by_more_than_the_floor():
    # The optimized plan pays ``g`` more in its first year, then 1,000 less a year for
    # the last six: its running total is above by ``g`` through 2031, below from 2032.
    floor = rules.DOLLAR_FLOOR
    base = plan(12, ages=(80,), total_tax=1_000.0)

    def running(g):
        optimized = plan(12, ages=(80,), total_tax=[1_000.0 + g] + [1_000.0] * 5 + [0.0] * 6)
        roll = _build(base, optimized).rollup
        assert roll.lifetime_tax.moved == "lower"
        return roll.running_tax_below_after

    assert running(floor) is None
    assert running(floor + 1.0) == 2031


def test_display_rounding_never_flips_a_direction():
    for base in (0.0, 49.0, 50.0, 449.99, 1_234.56, 98_765.43):
        for delta in (-1_000.0, -500.01, -500.0, -0.01, 0.0, 0.01, 500.0, 500.01, 1_000.0):
            optimized = max(0.0, base + delta)
            moved = rules.moved(base, optimized, rules.DOLLAR_FLOOR)
            shown_b = rules.rounded_yearly(base)
            shown_o = rules.rounded_yearly(optimized)
            if moved == "higher":
                assert shown_o > shown_b
            elif moved == "lower":
                assert shown_o < shown_b


def test_a_rate_on_a_half_tenth_rounds_up_as_a_person_would():
    # 100 * 0.0725 is 7.249999... as a float; the rate is rounded on its decimal value.
    assert rules.show_rate(0.0725) == "7.3%"
    assert rules.show_rate(0.0724999) == "7.2%"
    assert rules.show_bracket_rate(0.12) == "12%"


# lead, changed, swaps --------------------------------------------------------------------


def test_the_lead_is_the_decision_line_with_the_largest_change():
    base = plan(5, ages=(64,), pretax_withdrawal=50_000.0)
    optimized = plan(5, ages=(64,), pretax_withdrawal=30_000.0, roth_conversion=60_000.0)
    change = _build(base, optimized).changes[0]
    assert change.changed and change.lead == "roth_conversion"
    assert change.line("pretax_withdrawal").moved == "lower"


def test_a_rule_line_is_never_the_lead_and_does_not_change_a_phase():
    base = plan(5, ages=(70,))
    optimized = plan(5, ages=(70,), hsa_withdrawal=9_000.0, taxable_deposit=4_000.0)
    change = _build(base, optimized).changes[0]
    assert change.line("hsa_withdrawal").moved == "higher"
    assert change.line("hsa_withdrawal").group == "rule"
    assert not change.changed and change.lead is None


def test_an_rmd_line_can_move_with_no_decision_line():
    base = plan(5, ages=(76,), rmd=30_000.0, pretax_withdrawal=30_000.0)
    optimized = plan(5, ages=(76,), rmd=10_000.0, pretax_withdrawal=30_000.0)
    change = _build(base, optimized).changes[0]
    assert change.line("rmd").moved == "lower" and not change.changed


def test_an_impact_can_move_with_no_decision_line():
    base = plan(5, ages=(76,), taxable_income=40_000.0, total_tax=4_000.0)
    optimized = plan(5, ages=(76,), taxable_income=45_000.0, total_tax=4_600.0)
    change = _build(base, optimized).changes[0]
    assert change.impact_moved and not change.changed


def test_a_swap_with_the_account_running_out_is_told_in_two_spans():
    n = 10
    base = plan(
        n,
        ages=(80,),
        pretax_withdrawal=[50_000.0] * 5 + [0.0] * 5,
        tax_deferred_balance=[200_000.0, 150_000.0, 100_000.0, 50_000.0] + [0.0] * 6,
    )
    optimized = plan(n, ages=(80,), pretax_withdrawal=30_000.0, tax_deferred_balance=500_000.0)
    change = _build(base, optimized).changes[0]
    swap = next(s for s in change.swaps if s.line_id == "pretax_withdrawal")
    assert (swap.years_higher, swap.years_lower) == (5, 5)
    assert swap.runs_out_by == "base"
    assert [(s.first_year, s.last_year, s.base, s.optimized) for s in swap.spans] == [
        (2026, 2030, 250_000.0, 150_000.0),
        (2031, 2035, 0.0, 150_000.0),
    ]
    phase = _build(base, optimized).phases[0]
    assert phase.base.pretax_runs_out == 2030 and phase.optimized.pretax_runs_out is None


def test_a_swap_without_an_account_running_out_is_told_by_its_counts():
    n = 10
    base = plan(
        n, ages=(80,), pretax_withdrawal=[50_000.0] * 5 + [0.0] * 5, tax_deferred_balance=9e5
    )
    optimized = plan(n, ages=(80,), pretax_withdrawal=30_000.0, tax_deferred_balance=9e5)
    swap = _build(base, optimized).changes[0].swaps[0]
    assert (swap.years_higher, swap.years_lower) == (5, 5)
    assert swap.runs_out_by is None and swap.spans == ()


def test_a_small_two_way_move_is_no_swap():
    base = plan(10, ages=(80,), pretax_withdrawal=[50_000.0] * 5 + [40_000.0] * 5)
    optimized = plan(10, ages=(80,), pretax_withdrawal=45_000.0)
    # Each way adds to 25,000: under half a year's need.
    assert _build(base, optimized).changes[0].swaps == ()


# the print rule -----------------------------------------------------------------------


def test_a_line_zero_on_both_plans_is_not_printed():
    base = plan(4, ages=(80,), roth_conversion=40.0)
    optimized = plan(4, ages=(80,), roth_conversion=10.0, taxable_withdrawal=30_000.0)
    change = _build(base, optimized).changes[0]
    assert not change.line("roth_withdrawal").printed
    # Rounded to the nearest $100 a year, $40 and $10 are both zero.
    assert not change.line("roth_conversion").printed
    assert change.line("taxable_withdrawal").printed


def test_the_first_phase_has_no_entering_balance():
    rows = plan(
        30,
        social_security=steps(30, (3, 20_000.0)),
        rmd=steps(30, (15, 1.0)),
        tax_deferred_balance=500_000.0,
    )
    built = _build(rows)
    first, second = built.phases[0], built.phases[1]
    assert first.base.pretax_entering is None
    assert not built.changes[0].line("pretax_entering").printed
    assert second.base.pretax_entering == 500_000.0
    assert built.changes[1].line("pretax_entering").printed


# figures, paths and the roll-up ---------------------------------------------------------


def test_a_phase_holds_sums_and_counts_never_averages():
    rows = plan(
        30,
        social_security=steps(30, (3, 20_000.0)),
        rmd=steps(30, (15, 1.0)),
        roth_conversion=steps(30, (0, 10_000.0)),
        total_tax=steps(30, (0, 1_000.0)),
        irmaa_tier=steps(30, (25, 1)),
        taxable_balance=100.0,
        roth_balance=200.0,
    )
    phases = _build(rows).phases
    first, last = phases[0], phases[-1]
    assert first.base.years == 3 and first.base.sums["roth_conversion"] == 30_000.0
    assert last.base.surcharge_years == 5
    assert first.base.tax_paid_to_date == 3_000.0 and last.base.tax_paid_to_date == 30_000.0
    assert last.base.savings_held == 300.0


def test_years_short_use_the_tolerance_flag_where_the_simulator_judges_it():
    rows = plan(
        4,
        ages=(90,),
        spending=[NEED, NEED - 50.0, NEED - 5_000.0, NEED - 6_000.0],
        funded=[True, False, False, False],
        funded_within_tolerance=[True, True, False, False],
    )
    figs = _build(rows).phases[0].base
    assert figs.short_years == 2 and figs.short_amount == 11_000.0
    # Without the flag the row's own `funded` decides.
    bare = plan(4, ages=(90,), spending=[NEED, NEED - 50.0, NEED, NEED], funded=[1, 0, 1, 1])
    assert _build(bare).phases[0].base.short_years == 1


def test_paths_funded_through_each_phase_end_at_the_never_short_paths():
    rows = plan(
        30, social_security=steps(30, (3, 20_000.0), (6, 45_000.0)), rmd=steps(30, (15, 1.0))
    )
    firsts = (None, None, 2, 5, 14, 15, 29, None)
    paths = SimulatedPaths(first_short_plan_year=firsts, shortfall=(0.0,) * len(firsts))
    built = _build(rows, rows, paths=paths, b={"paths": paths})
    # Phases end after plan years 2, 5, 14, 19 and 29.
    assert [p.base.paths_funded for p in built.phases] == [7, 6, 5, 4, 3]
    assert built.phases[-1].base.paths_funded == sum(f is None for f in firsts)
    assert all(p.base.paths_funded is None for p in _build(rows).phases)


def test_the_rollup_adds_the_phases_and_splits_at_the_first_rmd_year():
    n = 30
    base = plan(
        n,
        social_security=steps(n, (3, 20_000.0)),
        rmd=steps(n, (15, 1.0)),
        total_tax=steps(n, (0, 1_000.0), (15, 9_000.0)),
    )
    optimized = plan(
        n,
        social_security=steps(n, (3, 20_000.0)),
        rmd=steps(n, (15, 1.0)),
        total_tax=steps(n, (0, 5_000.0), (15, 3_000.0)),
    )
    built = _build(base, optimized)
    roll = built.rollup
    assert roll.years == n
    assert roll.lifetime_tax.base == sum(p.base.sums["total_tax"] for p in built.phases)
    assert roll.lifetime_tax.optimized == 15 * 5_000.0 + 15 * 3_000.0
    assert roll.lifetime_tax.moved == "lower"
    assert roll.first_rmd_year == 2041
    assert (roll.tax_before_first_rmd.base, roll.tax_before_first_rmd.optimized) == (
        15_000.0,
        75_000.0,
    )
    assert roll.tax_from_first_rmd.moved == "lower"
    # The running totals: 4,000 more a year for 15 years (60,000 above by 2040), then
    # 6,000 less a year; the optimized total is above the base plan's through 2049, level
    # with it in 2050 and below from 2051 on, so 2050 is the last year it is not below.
    assert roll.running_tax_below_after == 2050


def test_no_running_tax_year_unless_lifetime_tax_is_lower():
    base = plan(12, ages=(80,), total_tax=1_000.0)
    optimized = plan(12, ages=(80,), total_tax=[3_000.0] * 6 + [0.0] * 6)
    roll = _build(base, optimized).rollup
    assert roll.lifetime_tax.moved == "higher" and roll.running_tax_below_after is None


def test_the_estate_is_the_engines_checked_against_the_last_rows_balances():
    rows = plan(12, ages=(80,), taxable_balance=100_000.0, tax_deferred_balance=50_000.0)
    estate = MeanPathEstate(before_heirs_tax=150_000.0, after_heirs_tax=139_000.0)
    other = MeanPathEstate(before_heirs_tax=150_000.0, after_heirs_tax=150_000.0)
    roll = _build(rows, rows, estate=other, b={"estate": estate}).rollup
    assert roll.estate_before_heirs_tax.moved == "same"
    assert roll.estate_after_heirs_tax.moved == "higher"
    assert (roll.estate_after_heirs_tax.base, roll.estate_after_heirs_tax.optimized) == (
        139_000.0,
        150_000.0,
    )
    assert _build(rows).rollup.estate_after_heirs_tax is None
    wrong = MeanPathEstate(before_heirs_tax=150_001.0, after_heirs_tax=150_001.0)
    with pytest.raises(PhaseInputError, match="estate"):
        _build(rows, rows, estate=wrong, b={"estate": estate})


def test_the_phases_partition_the_plans_years():
    rows = plan(
        30, social_security=steps(30, (3, 8_000.0), (4, 30_000.0)), rmd=steps(30, (15, 1.0))
    )
    phases = _build(rows).phases
    assert phases[0].first_plan_year == 0
    for one, two in zip(phases, phases[1:], strict=False):
        assert two.first_plan_year == one.first_plan_year + one.years
        assert two.first_year == one.last_year + 1
    assert sum(p.years for p in phases) == 30


# the harness --------------------------------------------------------------------------


def test_the_stub_engine_gives_a_comparison_with_no_phases():
    log = MemoryLog()
    deps = build_deps(Settings(), engines=stub_engines(), log=log)
    analyst = Analyst(deps)
    response = analyst.run(job_loss_at_58())
    comparison = response.comparison
    assert comparison.phases == () and comparison.changes == ()
    assert comparison.rollup is None and comparison.comparison_rules is None
    # The manifest names the comparison rules either way.
    assert analyst.manifest.comparison_rules == rules.COMPARISON_RULES_VERSION
    assert log.of("comparison")[0].body["phases"] == []


class _RowsEngine(StubEngine):
    """The stub engine with synthetic rows on both plans; the optimized plan's need is
    ``need_gap`` higher in one year."""

    version = "rows-stub-0"

    def __init__(self, need_gap: float = 0.0):
        self.need_gap = need_gap

    def simulate(self, plan_doc, solution, market_set):
        result = super().simulate(plan_doc, solution, market_set)
        rows = plan(
            20,
            social_security=steps(20, (2, 30_000.0)),
            rmd=steps(20, (8, 5_000.0)),
            total_tax=1_000.0 if solution is None else 1_200.0,
        )
        if solution is not None and self.need_gap:
            rows[5] = rows[5].model_copy(update={"need": NEED + self.need_gap})
        return result.model_copy(update={"yearly": tuple(rows)})


def test_the_harness_builds_and_logs_the_phases_when_both_plans_have_rows():
    log = MemoryLog()
    engine = _RowsEngine()
    deps = build_deps(Settings(), engines=Engines(optimizer=engine, simulator=engine), log=log)
    response = Analyst(deps).run(job_loss_at_58())
    comparison = response.comparison
    assert [p.phase_id for p in comparison.phases] == [
        "pre_ss",
        "full_benefit",
        "early_rmd",
        "last_ten",
    ]
    assert len(comparison.changes) == len(comparison.phases)
    assert comparison.comparison_rules == rules.COMPARISON_RULES_VERSION
    assert comparison.rollup.lifetime_tax.optimized == 20 * 1_200.0
    logged = log.of("comparison")[0].body
    assert [p["phase_id"] for p in logged["phases"]] == [p.phase_id for p in comparison.phases]
    # Sums and year counts, never averages.
    first = logged["phases"][0]["base"]
    assert first["years"] == 2 and first["sums"]["total_tax"] == 2_000.0


def test_the_harness_raises_when_the_plans_rows_disagree_on_an_input():
    engine = _RowsEngine(need_gap=10.0)
    deps = build_deps(Settings(), engines=Engines(optimizer=engine, simulator=engine))
    with pytest.raises(HarnessError, match="need"):
        Analyst(deps).run(job_loss_at_58())


# links: pretax_balance -------------------------------------------------------------------
#
# Thirty years: Social Security from year 5, RMDs from year 15, the last ten from year 20.
# The base plan holds $1,000,000 pre-tax and draws only its RMDs, 4% of the balance
# before; the optimized plan converts in the first years and holds less.


def _rmd_rows(converted: float = 40_000.0, share=0.04, conversion_years=range(5), lost=0.0):
    """``lost`` is growth the converted money would have earned, gone from the balance
    in each conversion year."""
    n, balance, rows = 30, 1_000_000.0, []
    for i in range(n):
        conversion = converted if i in conversion_years else 0.0
        prior = balance
        rmd = share(i) * prior if callable(share) else (share * prior if i >= 15 else 0.0)
        if i < 15:
            rmd = 0.0
        # An RMD is drawn and the balance is kept level after.
        balance = prior - conversion - (lost if i in conversion_years else 0.0)
        rows.append(
            year_row(
                i,
                social_security=30_000.0 if i >= 5 else 0.0,
                roth_conversion=conversion,
                rmd=rmd,
                pretax_withdrawal=rmd,
                tax_deferred_balance=balance,
            )
        )
    return rows


def _rmd_set(**optimized):
    return _build(_rmd_rows(converted=0.0), _rmd_rows(**optimized))


def _link(phase_set, phase_id):
    return next(
        (k for k in phase_set.links if k.link_id == "pretax_balance" and k.phase_id == phase_id),
        None,
    )


def test_pretax_balance_holds_where_rmds_are_lower_on_a_lower_balance_at_the_same_share():
    phase_set = _rmd_set()
    assert [p.phase_id for p in phase_set.phases] == [
        "pre_ss",
        "full_benefit",
        "early_rmd",
        "last_ten",
    ]
    link = _link(phase_set, "early_rmd")
    assert link.grade == "exact" and link.passed
    assert link.terms["entering_base"] == 1_000_000.0
    assert link.terms["entering_optimized"] == 800_000.0
    assert link.terms["before_optimized"] - link.terms["before_base"] == 200_000.0
    assert link.terms["share_gap"] <= 1e-9 and link.terms["share_years"] == 5
    # No link where the RMD line is not lower, and none in the phase that holds the
    # plan's first year.
    assert _link(phase_set, "pre_ss") is None and _link(phase_set, "full_benefit") is None


def test_pretax_balance_fails_when_the_rmds_share_of_the_prior_balance_differs():
    # One year's RMD is a larger share of the balance on the optimized plan.
    share = lambda i: 0.0402 if i == 16 else 0.04  # noqa: E731
    phase_set = _rmd_set(share=share)
    link = _link(phase_set, "early_rmd")
    assert not link.passed and link.terms["share_gap"] > rules.SHARE_TOL
    # Within one part in ten thousand it holds.
    share = lambda i: 0.04009 if i == 16 else 0.04  # noqa: E731
    assert _link(_rmd_set(share=share), "early_rmd").passed


def test_pretax_balance_compares_the_share_only_over_a_prior_balance_above_a_thousand():
    rows_b = _rmd_rows(converted=0.0)
    # The optimized plan converts almost all of it: its prior balance is $500.
    rows_o = _rmd_rows(converted=199_900.0)
    rows_o = [r.model_copy(update={"rmd": 0.0, "pretax_withdrawal": 0.0}) for r in rows_o]
    rows_o = [
        r.model_copy(update={"tax_deferred_balance": 500.0}) if r.plan_year >= 4 else r
        for r in rows_o
    ]
    rows_o = [
        r.model_copy(update={"rmd": 300.0, "pretax_withdrawal": 300.0}) if r.plan_year >= 15 else r
        for r in rows_o
    ]
    link = _link(_build(rows_b, rows_o), "early_rmd")
    assert link.passed and link.terms["share_years"] == 0


def test_pretax_balance_fails_without_a_lower_balance_or_more_drawn_before():
    rows_b = _rmd_rows(converted=0.0)
    # Lower RMDs at a lower share, on the same balance, with nothing more drawn before.
    rows_o = [
        r.model_copy(update={"rmd": r.rmd * 0.8, "pretax_withdrawal": r.rmd * 0.8}) for r in rows_b
    ]
    link = _link(_build(rows_b, rows_o), "early_rmd")
    assert not link.passed
    assert link.terms["entering_base"] == link.terms["entering_optimized"]
    assert link.terms["before_base"] == link.terms["before_optimized"]


def test_pretax_balance_fails_where_only_one_plan_has_an_rmd_on_a_large_balance():
    # The optimized plan draws no RMD in one year on a balance of $800,000: its share,
    # none, is compared with the base plan's, not skipped.
    rows_b = _rmd_rows(converted=0.0)
    rows_o = [
        r.model_copy(update={"rmd": 0.0, "pretax_withdrawal": 0.0}) if r.plan_year == 16 else r
        for r in _rmd_rows()
    ]
    link = _link(_build(rows_b, rows_o), "early_rmd")
    assert not link.passed
    assert link.terms["share_years"] == 5 and link.terms["share_gap"] > rules.SHARE_TOL


def test_pretax_balance_says_because_only_when_more_drawn_before_carries_half_the_gap():
    link = _link(_rmd_set(), "early_rmd")
    assert link.passed and link.because
    # Growth the converted money would have earned widens the gap in the balance: what
    # was drawn before is a quarter of it. The link holds, and the cause is listed beside
    # the gap, not given as its reason.
    link = _link(_rmd_set(lost=120_000.0), "early_rmd")
    assert link.passed and not link.because
    assert link.terms["entering_base"] - link.terms["entering_optimized"] == 800_000.0
    assert link.terms["before_optimized"] - link.terms["before_base"] == 200_000.0


# links: the rest of the Causes table (build step 4) -------------------------------------
#
# Thirty years again: Social Security from year 5, RMDs from year 15, the last ten from
# year 20, so the phases are pre_ss (0-4), full_benefit (5-14), early_rmd (15-19) and
# last_ten (20-29).

import numpy as np  # noqa: E402

from analyst_agent import formatting  # noqa: E402
from analyst_agent.contracts import Comparison, MetricChange  # noqa: E402
from analyst_agent.engines.base import PathTrace  # noqa: E402
from analyst_agent.phases import links, readings  # noqa: E402
from analyst_agent.placeholders import METRICS  # noqa: E402


def _thirty(**columns):
    return plan(30, social_security=steps(30, (5, 30_000.0)), rmd=steps(30, (15, 1.0)), **columns)


def _income_rows(tax_rate: float = 0.0, **parts):
    """Rows whose income adds up: ordinary income is the sum of its parts, the deduction
    the part of the deduction available it uses, taxable income the rest; magi is
    ordinary income and the tax ``tax_rate`` of taxable income."""
    parts.setdefault("tax_deferred_balance", 1_000_000.0)
    out = []
    for row in _thirty(**parts):
        ordinary = sum(getattr(row, part) for part in rules.PARTS)
        deduction = min(ordinary, row.deduction_available)
        taxable = ordinary - deduction
        tax = round(tax_rate * taxable, 2)
        out.append(
            row.model_copy(
                update={
                    "ordinary_income": ordinary,
                    "deduction": deduction,
                    "taxable_income": taxable,
                    "magi": ordinary,
                    "federal_tax": tax,
                    "total_tax": tax,
                }
            )
        )
    return out


def _first(value: float, then: float = 0.0, years: int = 5) -> list[float]:
    return [value] * years + [then] * (30 - years)


def _find(phase_set, link_id, phase_id=None, about=None):
    return next(
        (
            k
            for k in phase_set.links
            if (k.link_id, k.phase_id, k.about) == (link_id, phase_id, about)
        ),
        None,
    )


def _converting():
    """The optimized plan converts $40,000 a year in the first five years and earns $1,000
    less interest on them; the base plan converts nothing."""
    base = _income_rows(tax_rate=0.1, interest=5_000.0)
    optimized = _income_rows(
        tax_rate=0.1, interest=_first(4_000.0, 5_000.0), roth_conversion=_first(40_000.0)
    )
    return base, optimized


def test_income_parts_adds_ordinary_income_up_and_says_because_when_conversions_carry_half():
    base, optimized = _converting()
    built = _build(base, optimized)
    link = _find(built, "income_parts", "pre_ss")
    assert link.grade == "exact" and link.passed and link.because
    t = link.terms
    assert t["roth_conversion_optimized"] - t["roth_conversion_base"] == 200_000.0
    assert t["interest_optimized"] - t["interest_base"] == -5_000.0
    assert t["ordinary_income_optimized"] - t["ordinary_income_base"] == 195_000.0
    # The deduction used takes ordinary income to taxable income.
    assert t["deduction_optimized"] - t["deduction_base"] == 5 * (32_200.0 - 5_000.0)
    assert t["taxable_income_optimized"] - t["taxable_income_base"] == 5 * 11_800.0
    assert t["parts_gap"] <= rules.PARTS_TOL and t["taxable_gap"] <= rules.TAXABLE_TOL
    # Tested only where taxable income moved.
    assert _find(built, "income_parts", "full_benefit") is None
    # Lower the other way round, with the same cause.
    lower = _find(_build(optimized, base), "income_parts", "pre_ss")
    assert lower.passed and lower.because


def test_income_parts_lists_the_parts_without_because_when_conversions_carry_under_half():
    base = _income_rows(interest=5_000.0)
    # Taxed Social Security carries most of the rise: $40,000 a year against $5,000 of
    # conversions.
    optimized = _income_rows(
        interest=5_000.0,
        taxable_social_security=_first(40_000.0),
        roth_conversion=_first(5_000.0),
    )
    link = _find(_build(base, optimized), "income_parts", "pre_ss")
    assert link.passed and not link.because


def test_income_parts_fails_when_the_parts_do_not_add_up():
    base, optimized = _converting()
    off = optimized[2].model_copy(
        update={
            "ordinary_income": optimized[2].ordinary_income + 1.0,
            "taxable_income": optimized[2].taxable_income + 1.0,
        }
    )
    link = _find(_build(base, [*optimized[:2], off, *optimized[3:]]), "income_parts", "pre_ss")
    assert not link.passed and not link.because and link.terms["parts_gap"] > rules.PARTS_TOL
    # Taxable income that is not ordinary income less the deduction fails it too.
    off = optimized[2].model_copy(update={"taxable_income": optimized[2].taxable_income + 0.5})
    link = _find(_build(base, [*optimized[:2], off, *optimized[3:]]), "income_parts", "pre_ss")
    assert not link.passed and link.terms["taxable_gap"] > rules.TAXABLE_TOL


def test_bracket_from_income_holds_where_ordinary_income_moved_with_the_tax_rate_and_bracket():
    base, optimized = _converting()
    built = _build(base, optimized)
    for about in ("total_tax", "effective_rate", "bracket"):
        link = _find(built, "bracket_from_income", "pre_ss", about)
        assert link.grade == "exact" and link.passed and link.because, about
        t = link.terms
        assert t["ordinary_income_optimized"] - t["ordinary_income_base"] == 195_000.0
    assert _find(built, "bracket_from_income", "full_benefit", "total_tax") is None


def test_bracket_from_income_fails_where_ordinary_income_did_not_move_with_the_tax():
    base = _income_rows(interest=5_000.0)
    # Capital gains tax raises the optimized plan's tax while its ordinary income is lower.
    optimized = [
        r.model_copy(update={"capital_gains_tax": 2_000.0, "total_tax": 2_000.0})
        if r.plan_year < 5
        else r
        for r in _income_rows(interest=4_000.0)
    ]
    built = _build(base, optimized)
    for about in ("total_tax", "effective_rate"):
        link = _find(built, "bracket_from_income", "pre_ss", about)
        assert not link.passed and not link.because, about
    assert _find(built, "income_parts", "pre_ss") is None  # taxable income is $0 on both


def test_bracket_from_income_needs_ordinary_income_beyond_the_floor_and_the_ordinary_tax():
    # Ordinary income $1 a year higher, inside the floor; capital-gains tax raises the
    # tax by $2,000 a year: the tax is not higher because income is.
    base = _income_rows(tax_rate=0.10, interest=40_000.0)
    optimized = [
        r.model_copy(
            update={
                "capital_gains_tax": 2_000.0,
                "total_tax": r.total_tax + 2_000.0,
            }
        )
        if r.plan_year < 5
        else r
        for r in _income_rows(tax_rate=0.10, interest=_first(40_001.0, 40_000.0))
    ]
    built = _build(base, optimized)
    for about in ("total_tax", "effective_rate"):
        link = _find(built, "bracket_from_income", "pre_ss", about)
        assert not link.passed and not link.because, about
    # Ordinary income well up, but most of the tax rise is capital-gains tax: it passes,
    # and the terms are set side by side with no "because".
    higher = [
        r.model_copy(
            update={
                "capital_gains_tax": 20_000.0,
                "total_tax": r.total_tax + 20_000.0,
            }
        )
        if r.plan_year < 5
        else r
        for r in _income_rows(tax_rate=0.10, interest=_first(50_000.0, 40_000.0))
    ]
    link = _find(_build(base, higher), "bracket_from_income", "pre_ss", "total_tax")
    assert link.passed and not link.because
    t = link.terms
    assert t["federal_tax_optimized"] - t["federal_tax_base"] == pytest.approx(5_000.0)
    assert t["total_tax_optimized"] - t["total_tax_base"] == pytest.approx(105_000.0)


def test_bracket_from_income_says_because_only_where_taxable_income_moved_that_way_too():
    # Ordinary income $10,000 a year higher, but the deduction used takes all but $100 of
    # it: taxable income reads about the same. The tax at the ordinary rates carries all
    # of a $3,000 rise in the tax, so only taxable income keeps "because" off.
    base = _income_rows(interest=20_000.0, deduction_available=20_000.0)
    optimized = [
        r.model_copy(
            update={"federal_tax": r.federal_tax + 3_000.0, "total_tax": r.total_tax + 3_000.0}
        )
        if r.plan_year < 5
        else r
        for r in _income_rows(
            interest=_first(30_000.0, 20_000.0),
            deduction_available=_first(29_900.0, 20_000.0),
        )
    ]
    built = _build(base, optimized)
    change = next(c for c in built.changes if c.phase_id == "pre_ss")
    assert change.line("taxable_income").moved == "same"
    assert change.line("total_tax").moved == "higher"
    link = _find(built, "bracket_from_income", "pre_ss", "total_tax")
    assert link.passed and not link.because
    t = link.terms
    assert t["taxable_income_optimized"] - t["taxable_income_base"] == pytest.approx(500.0)


def _emptying(runs_out: int, refill: int | None = None, draw_after: int | None = None):
    """The base plan draws $10,000 a year from its pre-tax account, which ends plan year
    ``runs_out`` at $0; the optimized plan holds $500,000 and draws nothing."""
    start = 10_000.0 * (runs_out + 1)
    balance = [max(0.0, start - 10_000.0 * (i + 1)) for i in range(30)]
    drawn = [10_000.0 if i <= runs_out else 0.0 for i in range(30)]
    if refill is not None:
        balance[refill] = 50.0
    if draw_after is not None:
        drawn[draw_after] = 100.0
    base = _thirty(pretax_withdrawal=drawn, tax_deferred_balance=balance)
    optimized = _thirty(tax_deferred_balance=500_000.0)
    return base, optimized


def test_account_empty_names_the_year_the_plan_draws_nothing_from_and_its_phase():
    built = _build(*_emptying(9))
    link = _find(built, "account_empty", "full_benefit", "base")
    assert link.grade == "exact" and link.passed and link.because
    assert link.terms["year"] == 2036 and link.terms["balance_after"] <= rules.EMPTY
    assert link.terms["drawn_after"] == 0.0
    assert [k for k in built.links if k.link_id == "account_empty" and k.about != "base"] == []
    # Empty in a phase's last year: from the next phase on (BU-1_r0's 2043, said from 2044).
    link = _find(_build(*_emptying(14)), "account_empty", "early_rmd", "base")
    assert link.passed and link.terms["year"] == 2041
    # Empty only in the plan's last year: nothing after it to say.
    assert all(k.link_id != "account_empty" for k in _build(*_emptying(29)).links)


def test_account_empty_fails_when_the_account_holds_or_pays_out_again():
    for broken in (_emptying(9, refill=12), _emptying(9, draw_after=12)):
        link = _find(_build(*broken), "account_empty", "full_benefit", "base")
        assert not link.passed and not link.because


def test_lifetime_parts_is_the_phases_tax_added_up_against_the_rows():
    base, optimized = _thirty(total_tax=1_000.0), _thirty(total_tax=1_500.0)
    built = _build(base, optimized)
    link = _find(built, "lifetime_parts")
    assert link.grade == "exact" and link.passed and link.because
    assert link.terms["phases_optimized"] == link.terms["rows_optimized"] == 45_000.0
    assert link.terms["phases_base"] == link.terms["rows_base"] == 30_000.0
    # Phases that leave a year out do not add up to the rows.
    short = links.lifetime_parts(built.phases[1:], base, optimized)
    assert not short.passed and not short.because


def test_estate_parts_is_the_last_balances_less_heirs_tax_on_pretax_and_hsa_money():
    rows = plan(12, ages=(80,), taxable_balance=100_000.0, tax_deferred_balance=50_000.0)
    taxed = MeanPathEstate(before_heirs_tax=150_000.0, after_heirs_tax=139_000.0)
    untaxed = MeanPathEstate(before_heirs_tax=150_000.0, after_heirs_tax=150_000.0)
    link = _find(_build(rows, rows, estate=untaxed, b={"estate": taxed}), "estate_parts")
    assert link.grade == "exact" and link.passed and link.because
    t = link.terms
    assert (t["taxable_base"], t["pretax_base"], t["roth_base"], t["hsa_base"]) == (
        100_000.0,
        50_000.0,
        0.0,
        0.0,
    )
    assert t["before_base"] - t["after_base"] == 11_000.0
    assert t["before_optimized"] == t["after_optimized"]
    assert _find(_build(rows), "estate_parts") is None
    # Heirs' tax larger than the pre-tax and HSA money held cannot be that money's tax.
    cash = plan(12, ages=(80,), taxable_balance=150_000.0)
    link = _find(_build(cash, cash, estate=untaxed, b={"estate": taxed}), "estate_parts")
    assert not link.passed and not link.because


# Path outcomes, made by hand. A path's first short year is None when it counts as
# funded; its cut is the share of the need it would have to give up.

STRESS = {
    "healthcare": "healthcare_risk",
    "early": "early_retirement_risk",
    "inflation": "inflation_risk",
}


def _paths(firsts, cuts=None, stress=None):
    cuts = cuts if cuts is not None else tuple(0.0 if f is None else 0.1 for f in firsts)
    stress = stress or {}
    k = len(next(iter(stress.values()))) if stress else 0
    return SimulatedPaths(
        first_short_plan_year=tuple(firsts),
        shortfall=tuple(cuts),
        stress_paths=k,
        stress_funded={key: tuple(flags) for key, flags in stress.items()},
    )


def _cut(*cuts, year=25, stress=None):
    """Paths with these cuts: a path with a cut falls short first in ``year``."""
    return _paths(tuple(None if c == 0.0 else year for c in cuts), cuts, stress)


def _metrics(paths, spending=80_000.0, heirs=500_000.0):
    """The seven metrics the paths give, as the engine computes them."""
    funded = [f is None for f in paths.first_short_plan_year]
    failing = [c for c, ok in zip(paths.shortfall, funded, strict=True) if not ok]
    k = paths.stress_paths
    out = {
        "probability_of_success": sum(funded) / len(funded),
        "shortfall_severity": float(np.median(failing)) if failing else 0.0,
        "sustainable_spending": spending,
        "median_net_to_heirs": heirs,
    }
    for key, name in STRESS.items():
        flags = paths.stress_funded.get(key)
        out[name] = sum(funded[:k]) / k - sum(flags) / k if flags else 0.0
    return out


def _trace(rates, held, years=30):
    """Each path pays ``rates[p]`` of tax a year and holds ``held[p]`` at the start of
    every year."""
    tax = np.outer(np.asarray(rates, dtype=float), np.arange(years + 1))
    savings = np.repeat(np.asarray(held, dtype=float)[:, None], years + 1, axis=1)
    return PathTrace(tax_to_date=tax, savings=savings)


def _path_set(base, optimized, traces=(None, None), rows=None, metrics=(None, None)):
    rows = rows if rows is not None else _thirty()
    sides = (
        Side(
            run_id,
            rows,
            paths,
            metrics=given if given is not None else _metrics(paths),
            trace=trace,
        )
        for run_id, paths, trace, given in zip(
            ("r1", "r3"), (base, optimized), traces, metrics, strict=True
        )
    )
    return build(*sides, NEED)


def _evidence(phase_set, group):
    return next((e for e in phase_set.path_evidence if e.group == group), None)


def test_success_paths_is_the_paths_one_plan_funds_and_the_other_does_not():
    base = _paths((None, None, 3, None, 5, None))
    optimized = _paths((None, 4, None, None, 5, 2))
    link = _find(_path_set(base, optimized), "success_paths")
    assert link.grade == "exact" and link.passed and link.because
    t = link.terms
    assert (t["paths"], t["funded_base"], t["funded_optimized"]) == (6, 4, 3)
    assert (t["only_base"], t["only_optimized"], t["both_fail"]) == (2, 1, 1)
    # A success the counts do not give fails it.
    wrong = dict(_metrics(optimized), probability_of_success=0.6)
    link = _find(_path_set(base, optimized, metrics=(None, wrong)), "success_paths")
    assert not link.passed and not link.because


# Twelve paths. The base plan fails six, with cuts of 30%, 25% and 20% and three small
# ones (its severity is the median, 12.5%); the optimized plan funds the three small
# ones and fails the other three.
SEVERE = (0.30, 0.25, 0.20, 0.05, 0.04, 0.03) + (0.0,) * 6


def test_severity_mix_holds_when_each_path_only_the_optimized_plan_funds_was_shallow():
    base = _cut(*SEVERE)
    optimized = _cut(0.29, 0.25, 0.21, *(0.0,) * 9, year=20)
    link = _find(_path_set(base, optimized), "severity_mix")
    assert link.grade == "exact" and link.passed and link.because
    t = link.terms
    assert (t["only_optimized"], t["under_base_median"], t["both_fail"]) == (3, 3, 3)
    assert t["base_median"] == pytest.approx(0.125) and t["optimized_median"] == 0.25
    # On the paths both fail, one figure against the other: not deeper.
    assert (t["like_base"], t["like_optimized"]) == (0.25, 0.25)


def test_severity_mix_fails_when_a_path_only_the_optimized_plan_funds_was_not_shallow():
    base = _cut(0.30, 0.25, 0.20, 0.20, 0.04, 0.03, *(0.0,) * 6)  # base median 20%
    optimized = _cut(0.29, 0.25, 0.21, *(0.0,) * 9, year=20)
    link = _find(_path_set(base, optimized), "severity_mix")
    assert not link.passed and not link.because and link.terms["under_base_median"] == 2


def test_severity_mix_says_because_only_when_the_mix_carries_half_the_rise():
    base = _cut(*SEVERE)
    # Deeper on the paths both fail, 30% against 25%: that 5 points is under half the
    # rise of 17.5, and the mix carries the rest.
    deeper = _cut(0.35, 0.30, 0.28, *(0.0,) * 9, year=20)
    link = _find(_path_set(base, deeper), "severity_mix")
    assert link.passed and link.because
    # Much deeper: the like-for-like rise is most of it.
    much = _cut(0.60, 0.55, 0.50, *(0.0,) * 9, year=20)
    link = _find(_path_set(base, much), "severity_mix")
    assert link.passed and not link.because


def test_severity_mix_never_puts_a_rise_from_paths_newly_failed_down_to_the_mix():
    # Twenty paths. The base plan fails three (10%, 20%, 30%); the optimized plan funds
    # the shallow one, fails the other two alike, and newly fails two at 90%: funding
    # the shallow path alone takes severity from 20% to 25%, five of the forty points.
    base = _cut(0.10, 0.20, 0.30, *(0.0,) * 17)
    optimized = _cut(0.0, 0.20, 0.30, 0.90, 0.90, *(0.0,) * 15, year=20)
    link = _find(_path_set(base, optimized), "severity_mix")
    t = link.terms
    assert link.passed and not link.because
    assert (t["only_optimized"], t["only_base"], t["both_fail"]) == (1, 2, 2)
    assert (t["like_base"], t["like_optimized"]) == (0.25, 0.25)
    assert t["optimized_median"] - t["base_median"] == pytest.approx(0.40)


def test_severity_mix_never_lets_shallower_shared_paths_hide_paths_newly_failed():
    # Twenty paths. The base plan fails three (10%, 40%, 80%: median 40%). The optimized
    # plan funds the 10% path, cuts the two it shares to 10% each and newly fails three
    # at 70% (median 70%). Funding the shallow path alone would take severity to 60%,
    # two thirds of the rise; but without the three new paths severity would be 10%,
    # lower than the base plan's. The rise is theirs.
    base = _cut(0.10, 0.40, 0.80, *(0.0,) * 17)
    optimized = _cut(0.0, 0.10, 0.10, 0.70, 0.70, 0.70, *(0.0,) * 14, year=20)
    link = _find(_path_set(base, optimized), "severity_mix")
    t = link.terms
    assert link.passed and not link.because
    assert (t["only_optimized"], t["only_base"], t["both_fail"]) == (1, 3, 2)
    assert (t["like_base"], t["like_optimized"]) == (pytest.approx(0.6), pytest.approx(0.1))
    assert _readings(base, optimized)["shortfall_severity"].cause == "none"


# Six paths, the first four the stress paths.
def _stressed(firsts, **flags):
    return _paths(firsts, stress={key: flags[key] for key in STRESS})


def test_stress_arithmetic_is_success_without_the_stress_less_success_under_it():
    base = _stressed(
        (None, None, 3, None, None, None),
        healthcare=(True, True, False, True),
        early=(True, False, False, True),
        inflation=(False, False, False, True),
    )
    optimized = _stressed(
        (None,) * 6,
        healthcare=(True, True, True, True),
        early=(True, True, False, True),
        inflation=(True, False, False, True),
    )
    built = _path_set(base, optimized)
    found = [k for k in built.links if k.link_id == "stress_arithmetic"]
    assert [k.about for k in found] == list(STRESS.values())  # in the metrics' order
    assert all(k.grade == "exact" and k.passed and k.because for k in found)
    t = _find(built, "stress_arithmetic", about="inflation_risk").terms
    assert (t["stress_paths"], t["unstressed_base"], t["stressed_base"]) == (4, 3, 1)
    assert (t["unstressed_optimized"], t["stressed_optimized"]) == (4, 2)
    assert (t["risk_base"], t["risk_optimized"]) == (0.5, 0.5)
    wrong = dict(_metrics(optimized), inflation_risk=0.25)
    link = _find(
        _path_set(base, optimized, metrics=(None, wrong)),
        "stress_arithmetic",
        None,
        "inflation_risk",
    )
    assert not link.passed and not link.because


def test_the_path_test_on_paths_only_the_base_plan_funds():
    base = _paths((None,) * 6)
    optimized = _paths((29, 28, 29, None, None, None))
    traces = (
        _trace([1_000.0] * 6, [30_000.0, 40_000.0, 50_000.0, 0.0, 0.0, 0.0]),
        _trace([2_000.0] * 6, [10_000.0] * 6),
    )
    built = _path_set(base, optimized, traces)
    evidence = _evidence(built, "only_base")
    assert (evidence.paths, evidence.holds, evidence.pattern) == (3, 3, False)
    # The optimized plan had paid more before the year it first fell short.
    assert (evidence.extra_least, evidence.extra_median, evidence.extra_most) == (
        28_000.0,
        29_000.0,
        29_000.0,
    )
    # What the base plan, which funds them, still held at the start of that year.
    assert (evidence.held_least, evidence.held_median, evidence.held_most) == (
        30_000.0,
        40_000.0,
        50_000.0,
    )
    first = evidence.rows[0]
    assert (first.path, first.plan_year, first.year) == (0, 29, 2055)
    assert (first.tax_before_base, first.tax_before_optimized) == (29_000.0, 58_000.0)
    assert (first.held_base, first.held_optimized) == (30_000.0, 10_000.0)
    assert [r.path for r in evidence.rows] == [0, 1, 2]
    link = _find(built, "path_tax", about="only_base")
    assert link.grade == "pattern" and not link.passed and not link.because
    assert (link.terms["paths"], link.terms["holds"]) == (3, 3)
    # No other group has paths here.
    assert [e.group for e in built.path_evidence] == ["only_base"]


def test_paid_more_means_by_more_than_the_dollar_floor():
    base = _paths((None,) * 2)
    optimized = _paths((25, 25))
    # $20 a year more over 25 years is $500, not more than the floor; $21 is.
    traces = (_trace([1_000.0] * 2, [0.0] * 2), _trace([1_020.0, 1_021.0], [0.0] * 2))
    evidence = _evidence(_path_set(base, optimized, traces), "only_base")
    assert evidence.holds == 1 and evidence.extra_least == 500.0


def test_a_path_short_in_the_plans_first_year_has_paid_nothing_before_it():
    base = _paths((None,) * 2)
    optimized = _paths((0, 29))
    traces = (_trace([1_000.0] * 2, [0.0] * 2), _trace([2_000.0] * 2, [0.0] * 2))
    evidence = _evidence(_path_set(base, optimized, traces), "only_base")
    assert (evidence.paths, evidence.holds, evidence.extra_least) == (2, 1, 0.0)


def test_a_pattern_needs_ten_paths_and_the_statement_on_over_half():
    # Ten paths only the optimized plan funds; on six the base plan had paid more.
    base = _paths((20,) * 10)
    optimized = _paths((None,) * 10)
    held = [70_000.0] * 10
    for paying, pattern in ((6, True), (5, False)):
        rates = [2_000.0] * paying + [1_000.0] * (10 - paying)
        traces = (_trace(rates, [0.0] * 10), _trace([1_000.0] * 10, held))
        built = _path_set(base, optimized, traces)
        evidence = _evidence(built, "only_optimized")
        assert (evidence.paths, evidence.holds, evidence.pattern) == (10, paying, pattern)
        assert evidence.held_median == 70_000.0 and evidence.rows == ()
        assert _find(built, "path_tax", about="only_optimized").passed is pattern
    # Nine paths, on all of which it holds, are no pattern.
    traces = (_trace([2_000.0] * 9, [0.0] * 9), _trace([1_000.0] * 9, held[:9]))
    evidence = _evidence(
        _path_set(_paths((20,) * 9), _paths((None,) * 9), traces), "only_optimized"
    )
    assert (evidence.holds, evidence.pattern) == (9, False)


def test_the_both_fail_test_is_read_only_where_severity_reads_deeper_as_shown():
    base = _cut(*SEVERE)
    traces = (_trace([1_000.0] * 12, [0.0] * 12), _trace([2_000.0] * 12, [0.0] * 12))
    # Not deeper on the paths both fail: no test of them.
    shallow = _cut(0.29, 0.25, 0.21, *(0.0,) * 9, year=20)
    assert _evidence(_path_set(base, shallow, traces), "both_fail") is None
    # Deeper: read at the earlier of the two first short years, year 20.
    deeper = _cut(0.35, 0.30, 0.28, *(0.0,) * 9, year=20)
    evidence = _evidence(_path_set(base, deeper, traces), "both_fail")
    assert (evidence.paths, evidence.holds, evidence.pattern) == (3, 3, False)
    assert evidence.extra_median == 20_000.0
    assert evidence.held_median is None and evidence.rows == ()


def test_with_the_switch_off_the_path_evidence_holds_counts_and_no_amounts():
    base = _paths((None,) * 6)
    optimized = _paths((29, 28, 29, None, None, None))
    built = _path_set(base, optimized)  # no trace on either plan
    evidence = _evidence(built, "only_base")
    assert (evidence.paths, evidence.holds, evidence.pattern) == (3, None, False)
    amounts = (
        evidence.extra_least,
        evidence.extra_median,
        evidence.extra_most,
        evidence.held_least,
        evidence.held_median,
        evidence.held_most,
    )
    assert amounts == (None,) * 6
    assert [(r.path, r.plan_year) for r in evidence.rows] == [(0, 29), (1, 28), (2, 29)]
    assert all(r.tax_before_base is None and r.held_base is None for r in evidence.rows)
    link = _find(built, "path_tax", about="only_base")
    assert not link.passed and link.terms == {"paths": 3}
    # One plan's trace alone is no trace.
    one = (_trace([1_000.0] * 6, [0.0] * 6), None)
    assert _evidence(_path_set(base, optimized, one), "only_base").holds is None


def test_path_outcomes_that_do_not_fit_together_raise():
    stress = {"healthcare": (True,) * 2, "early": (True,) * 2, "inflation": (True,) * 2}
    fewer = {"healthcare": (True,) * 2, "early": (True,) * 2}
    none = ({}, {})
    with pytest.raises(PhaseInputError, match="stress"):
        _path_set(
            _paths((None,) * 4, stress=stress), _paths((None,) * 4, stress=fewer), metrics=none
        )
    with pytest.raises(PhaseInputError, match="cut"):
        _path_set(_paths((None,) * 4, cuts=(0.0,) * 3), _paths((None,) * 4), metrics=none)
    wrong = (_trace([1.0] * 4, [0.0] * 4, years=29), None)
    with pytest.raises(PhaseInputError, match="trace"):
        _path_set(_paths((None,) * 4), _paths((None,) * 4), wrong)


def test_links_come_phase_by_phase_then_over_the_plan():
    base, optimized = _converting()
    paths = _stressed(
        (None,) * 5 + (25,),
        healthcare=(True,) * 4,
        early=(True,) * 4,
        inflation=(True,) * 4,
    )
    estate = MeanPathEstate(before_heirs_tax=1_000_000.0, after_heirs_tax=1_000_000.0)
    sides = [
        Side(run_id, rows, paths, estate, metrics=_metrics(paths))
        for run_id, rows in (("r1", base), ("r3", optimized))
    ]
    built = build(*sides, NEED)
    order = [k.phase_id for k in built.links]
    first_plan = order.index(None)
    assert all(p is not None for p in order[:first_plan])
    assert all(p is None for p in order[first_plan:])
    phase_order = [p.phase_id for p in built.phases]
    assert [phase_order.index(p) for p in order[:first_plan]] == sorted(
        phase_order.index(p) for p in order[:first_plan]
    )
    assert [k.link_id for k in built.links[:first_plan]][:4] == [
        "income_parts",
        "bracket_from_income",
        "bracket_from_income",
        "bracket_from_income",
    ]
    assert [k.link_id for k in built.links[first_plan:]] == [
        "lifetime_parts",
        "estate_parts",
        "success_paths",
        "severity_mix",
        "stress_arithmetic",
        "stress_arithmetic",
        "stress_arithmetic",
    ]


# What reads worse --------------------------------------------------------------------


def _comparison(phase_set, base, optimized):
    """A comparison holding the phase set and the two plans' metrics."""
    metrics = tuple(
        MetricChange(
            metric=name,
            label=spec.label,
            unit=spec.unit,
            better=spec.better,
            base=base[name],
            optimized=optimized[name],
            improvement=round(
                optimized[name] - base[name]
                if spec.better == "higher"
                else base[name] - optimized[name],
                6,
            ),
            base_run_id="r1",
            optimized_run_id="r3",
        )
        for name, spec in METRICS.items()
    )
    return Comparison(
        plan_id="t",
        primary_metric="probability_of_success",
        metrics=metrics,
        weaknesses=(),
        unfunded_rate=0.0,
        unfunded_run_id="r3",
        phases=phase_set.phases,
        changes=phase_set.changes,
        rollup=phase_set.rollup,
        links=phase_set.links,
        path_evidence=phase_set.path_evidence,
    )


def _readings(base, optimized, traces=(None, None), spending=(80_000.0, 80_000.0)):
    metrics = tuple(
        _metrics(paths, spending=value)
        for paths, value in zip((base, optimized), spending, strict=True)
    )
    built = _path_set(base, optimized, traces, metrics=metrics)
    return {r.metric: r for r in readings.readings(_comparison(built, *metrics))}


def test_a_stress_reading_is_worse_only_when_fewer_paths_are_funded_under_the_stress():
    base = _stressed(
        (None,) * 6,
        healthcare=(True, True, True, False),
        early=(True, True, False, False),
        inflation=(True, True, True, False),
    )
    # Success without the stress falls by a path on the stress paths.
    optimized = _stressed(
        (None, None, None, 3, None, None),
        healthcare=(True, True, True, False),
        early=(True, True, True, False),
        inflation=(True, True, False, False),
    )
    read = _readings(base, optimized)
    # Inflation: 25 points on both, so it does not read larger, but the optimized plan
    # funds two paths under it against three: worse, and said.
    inflation = read["inflation_risk"]
    assert (inflation.shows, inflation.reads) == ("same", "same")
    assert inflation.worse and inflation.must_say and not inflation.improvement
    assert inflation.cause == "exact"
    assert [k.link_id for k in inflation.links] == ["stress_arithmetic"]
    # Healthcare: smaller (0 points against 25) only because success without the stress
    # fell; as many paths are funded under it. Never said as an improvement.
    healthcare = read["healthcare_risk"]
    assert (healthcare.shows, healthcare.reads) == ("better", "smaller")
    assert not healthcare.worse and not healthcare.must_say and not healthcare.improvement
    # Early retirement: smaller and one more path funded under it: an improvement.
    early = read["early_retirement_risk"]
    assert early.reads == "smaller" and early.improvement and not early.must_say


def test_a_larger_stress_reading_is_said_and_is_worse_only_with_fewer_funded():
    base = _stressed(
        (None, None, None, 3, None, None),
        healthcare=(True, True, True, False),
        early=(True, True, True, False),
        inflation=(True, True, False, False),
    )
    optimized = _stressed(
        (None,) * 6,
        healthcare=(True, True, True, False),
        early=(True, True, True, False),
        inflation=(True, True, False, False),
    )
    inflation = _readings(base, optimized)["inflation_risk"]
    assert (inflation.shows, inflation.reads) == ("worse", "larger")
    assert inflation.must_say and not inflation.worse and inflation.cause == "exact"


def test_sustainable_spending_under_its_floor_reads_about_the_same():
    paths = _paths((None,) * 4)
    read = _readings(paths, paths, spending=(80_000.0, 79_600.0))["sustainable_spending"]
    assert read.shows == "worse"  # $80,000 a year against $79,600 a year
    assert read.reads == "about the same" and not read.must_say and not read.worse
    read = _readings(paths, paths, spending=(80_000.0, 79_400.0))["sustainable_spending"]
    assert (read.reads, read.worse, read.must_say, read.cause) == ("lower", True, True, "none")
    read = _readings(paths, paths, spending=(80_000.0, 80_600.0))["sustainable_spending"]
    assert read.reads == "higher" and read.improvement and not read.must_say


def test_lower_success_is_said_with_the_paths_only_the_base_plan_funds():
    base = _paths((None,) * 6)
    optimized = _paths((29, 28, 29, None, None, None))
    traces = (_trace([1_000.0] * 6, [30_000.0] * 6), _trace([2_000.0] * 6, [10_000.0] * 6))
    success = _readings(base, optimized, traces)["probability_of_success"]
    assert (success.shows, success.reads, success.worse, success.must_say) == (
        "worse",
        "worse",
        True,
        True,
    )
    assert success.cause == "exact" and [k.link_id for k in success.links] == ["success_paths"]
    assert [e.group for e in success.evidence] == ["only_base"]
    # Higher success carries the paths only the optimized plan funds, may-say.
    higher = _readings(optimized, base, traces[::-1])["probability_of_success"]
    assert higher.improvement and not higher.must_say
    assert [e.group for e in higher.evidence] == ["only_optimized"]


def test_larger_severity_is_said_with_the_mix_or_the_paths_both_plans_fail():
    base = _cut(*SEVERE)
    traces = (_trace([1_000.0] * 12, [0.0] * 12), _trace([2_000.0] * 12, [0.0] * 12))
    shallow = _cut(0.29, 0.25, 0.21, *(0.0,) * 9, year=20)
    read = _readings(base, shallow, traces)["shortfall_severity"]
    assert (read.shows, read.reads, read.worse, read.must_say) == ("worse", "larger", False, True)
    assert read.cause == "exact" and [k.link_id for k in read.links] == ["severity_mix"]
    assert read.evidence == ()
    # Deeper as shown on three paths both fail: the count, no pattern, no cause.
    deeper = _cut(0.35, 0.30, 0.28, *(0.0,) * 9, year=20)
    read = _readings(base, deeper, traces)["shortfall_severity"]
    assert read.reads == "larger" and read.cause == "none"
    assert [e.group for e in read.evidence] == ["both_fail"]
    assert [k.link_id for k in read.links] == ["severity_mix"]  # the like-for-like figures


def test_larger_severity_on_ten_paths_both_fail_with_the_pattern():
    # Ten paths both fail at 20% under the base plan and 25% under the optimized plan;
    # two more only the optimized plan funds. The optimized plan had paid more on six.
    base = _cut(*(0.20,) * 10, 0.01, 0.01)
    optimized = _cut(*(0.25,) * 10, 0.0, 0.0, year=20)
    rates = [2_000.0] * 6 + [1_000.0] * 6
    traces = (_trace([1_000.0] * 12, [0.0] * 12), _trace(rates, [0.0] * 12))
    read = _readings(base, optimized, traces)["shortfall_severity"]
    assert read.reads == "larger" and read.cause == "pattern"
    evidence = read.evidence[0]
    assert (evidence.group, evidence.paths, evidence.holds, evidence.pattern) == (
        "both_fail",
        10,
        6,
        True,
    )


def test_without_path_outcomes_a_reading_is_said_as_it_shows_with_no_cause():
    rows = _thirty()
    base = {**_metrics(_paths((None,) * 4)), "inflation_risk": 0.20}
    optimized = {**base, "inflation_risk": 0.25, "probability_of_success": 0.9}
    built = build(Side("r1", rows), Side("r3", rows), NEED)
    read = {r.metric: r for r in readings.readings(_comparison(built, base, optimized))}
    assert read["inflation_risk"].reads == "larger" and read["inflation_risk"].must_say
    assert not read["inflation_risk"].worse and read["inflation_risk"].cause == "none"
    assert read["probability_of_success"].must_say
    assert read["probability_of_success"].cause == "none"


def test_higher_lifetime_tax_is_said_with_the_estate_only_when_the_estate_gain_exceeds_it():
    def lifetime(tax, gain, estate=True):
        base = plan(12, ages=(80,), total_tax=1_000.0, taxable_balance=100_000.0)
        optimized = plan(12, ages=(80,), total_tax=tax, taxable_balance=100_000.0 + gain)
        estates = {}
        if estate:
            estates = {
                "b": {"estate": MeanPathEstate(before_heirs_tax=1e5, after_heirs_tax=1e5)},
                "estate": MeanPathEstate(before_heirs_tax=1e5 + gain, after_heirs_tax=1e5 + gain),
            }
        built = _build(base, optimized, **estates)
        metrics = _metrics(_paths((None,)))
        return readings.lifetime(_comparison(built, metrics, metrics))

    # $100 a year more for 12 years, $1,200 in all.
    covered = lifetime(1_100.0, 3_000.0)
    assert covered.moved == "higher" and covered.extra_tax == 1_200.0
    assert covered.estate_gain == 3_000.0 and covered.estate_covers is True
    assert lifetime(1_100.0, 1_000.0).estate_covers is False
    assert lifetime(1_100.0, 3_000.0, estate=False).estate_covers is None
    # Not higher: nothing to cover.
    assert lifetime(1_020.0, 0.0).moved == "same"


# The harness reads both plans' traces at compare and logs the evidence, never the trace.


class _PathsEngine(_RowsEngine):
    """Rows, path outcomes and a trace on both plans: the optimized plan pays $200 a
    year more tax and fails, in its last year, one path the base plan funds."""

    def simulate(self, plan_doc, solution, market_set):
        result = super().simulate(plan_doc, solution, market_set)
        firsts = (None,) * 5 + ((19,) if solution is not None else (None,))
        return result.model_copy(update={"paths": _paths(firsts)})

    def path_trace(self, plan_doc, solution, market_set):
        rate = 1_200.0 if solution is not None else 1_000.0
        return _trace([rate] * 6, [50_000.0] * 6, years=20)


def test_the_harness_reads_the_traces_and_logs_the_path_evidence_but_no_trace():
    import json

    log = MemoryLog()
    engine = _PathsEngine()
    deps = build_deps(Settings(), engines=Engines(optimizer=engine, simulator=engine), log=log)
    comparison = Analyst(deps).run(job_loss_at_58()).comparison
    evidence = _evidence(comparison, "only_base")
    assert (evidence.paths, evidence.holds, evidence.extra_least) == (1, 1, 3_800.0)
    assert evidence.rows[0].year == 2026 + 19
    logged = log.of("comparison")[0].body
    assert logged["path_evidence"][0]["rows"][0]["tax_before_optimized"] == 19 * 1_200.0
    assert {"about", "because"} <= set(logged["links"][0])
    assert comparison.path_traces == logged["path_traces"] == "read"
    everything = json.dumps([e.body for e in log.records], default=str)
    assert '"tax_to_date"' not in everything and "PathTrace" not in everything
    assert "array(" not in everything


def test_the_comparison_says_whether_the_path_tests_read_the_traces():
    class Off(_PathsEngine):
        path_tax_detail = False

        def path_trace(self, plan_doc, solution, market_set):
            return None

    class Forgot(_PathsEngine):
        def path_trace(self, plan_doc, solution, market_set):
            return (
                None if solution is not None else super().path_trace(plan_doc, solution, market_set)
            )

    for engine, said in ((Off(), "off"), (Forgot(), "missing"), (_RowsEngine(), None)):
        deps = build_deps(
            Settings(), engines=Engines(optimizer=engine, simulator=engine), log=MemoryLog()
        )
        comparison = Analyst(deps).run(job_loss_at_58()).comparison
        assert comparison.path_traces == said, said
        evidence = _evidence(comparison, "only_base")
        if said is None:
            assert evidence is None and comparison.path_evidence == ()
        else:
            # Counts only: the paths, and no amount.
            assert (evidence.paths, evidence.holds, evidence.extra_median) == (1, None, None)
            assert evidence.rows[0].tax_before_optimized is None


# weakness tags ---------------------------------------------------------------------------

from analyst_agent.contracts import (  # noqa: E402
    MeasureSide,
    PhasePlace,
    WeaknessChange,
    WeaknessMeasure,
    WeaknessPlacement,
)
from analyst_agent.phases import tags  # noqa: E402

LABEL = {
    "income_valley": "Income valley",
    "bracket_usage": "Tax bracket usage",
    "rmd_pressure": "RMD tax pressure",
    "shortfall_risk": "Shortfall risk",
    "ss_bridge": "Bridge to Social Security",
    "early_access": "Early retirement income gap",
}


def weakness(wid, base, optimized, present=(True, True)):
    """The change in weakness ``wid`` from ``base`` to ``optimized`` (None: not measured),
    with its status from ``present``, as `compare` makes it."""
    measures = [
        None
        if value is None
        else WeaknessMeasure(
            weakness_id=wid,
            label=LABEL[wid],
            rule_version="t",
            present=p,
            value=value,
            unit="years",
            better="lower",
        )
        for value, p in zip((base, optimized), present, strict=True)
    ]
    status = {
        (True, True): "remaining",
        (True, False): "resolved",
        (False, True): "new",
        (False, False): "absent",
    }[present]
    improvement = None if None in (base, optimized) else round(base - optimized, 6)
    return WeaknessChange(
        weakness_id=wid,
        label=LABEL[wid],
        unit="years",
        better="lower",
        status=status,
        base=measures[0],
        optimized=measures[1],
        improvement=improvement,
        relative_improvement=None,
        base_run_id="r2",
        optimized_run_id="r4",
    )


def placed(wid, *places, sides=()):
    return WeaknessPlacement(
        weakness_id=wid,
        acts_in=tuple(PhasePlace(phase_id=p, role=r) for p, r in places),
        sides=tuple(MeasureSide(side=s, moved=m) for s, m in sides),
    )


def judge(phase_set, weaknesses, placements):
    return tags.judge(weaknesses, placements, phase_set.phases, phase_set.changes, phase_set.links)


def tagged(result):
    return [(t.weakness_id, t.phase_id, t.relation, t.line_id) for t in result.tags]


def refused(result, wid):
    return sorted((r.phase_id or "", r.reason) for r in result.refused if r.weakness_id == wid)


def _valley_rows(conversion=0.0, pretax=0.0):
    """Thirty years as in `_rmd_rows`, with the first five years' conversions and pre-tax
    draws set."""
    return [
        r.model_copy(
            update={"roth_conversion": conversion, "pretax_withdrawal": pretax}
            if r.plan_year < 5
            else {}
        )
        for r in _rmd_rows(converted=0.0)
    ]


def test_an_income_valley_that_fell_is_tagged_where_conversions_are_higher():
    phase_set = _build(_valley_rows(), _valley_rows(conversion=40_000.0))
    result = judge(
        phase_set,
        [weakness("income_valley", 4, 0, present=(True, False))],
        [placed("income_valley", ("pre_ss", "counted"))],
    )
    assert tagged(result) == [("income_valley", "pre_ss", "addresses", "roth_conversion")]
    tag = result.tags[0]
    assert tag.status == "resolved" and tag.label == "Income valley"


def test_an_income_valley_that_grew_is_tagged_for_the_lower_pre_tax_withdrawals():
    # Conversions higher and pre-tax withdrawals lower in the same phase: a valley that
    # grew is tied to the lower withdrawals, the decision that moved its way.
    phase_set = _build(_valley_rows(pretax=30_000.0), _valley_rows(conversion=40_000.0))
    for present in [(True, True), (False, True)]:
        result = judge(
            phase_set,
            [weakness("income_valley", 2, 4, present=present)],
            [placed("income_valley", ("pre_ss", "counted"))],
        )
        assert tagged(result) == [("income_valley", "pre_ss", "adds_to", "pretax_withdrawal")]


def test_a_tag_names_the_matching_decision_with_the_largest_change():
    for conversion, pretax, line in [
        (40_000.0, 10_000.0, "roth_conversion"),
        (10_000.0, 40_000.0, "pretax_withdrawal"),
    ]:
        phase_set = _build(_valley_rows(), _valley_rows(conversion=conversion, pretax=pretax))
        result = judge(
            phase_set,
            [weakness("income_valley", 4, 1)],
            [placed("income_valley", ("pre_ss", "counted"))],
        )
        assert [t.line_id for t in result.tags] == [line]


def test_no_tag_where_the_weakness_did_not_move():
    phase_set = _build(_valley_rows(), _valley_rows(conversion=40_000.0))
    place = [placed("income_valley", ("pre_ss", "counted"))]
    for change in [
        weakness("income_valley", 4, 4),  # remaining, the same value
        weakness("income_valley", 0, 0, present=(False, False)),  # absent on both
        weakness("income_valley", 1, 0, present=(False, False)),  # absent on both, moved
    ]:
        result = judge(phase_set, [change], place)
        assert result.tags == ()
        assert refused(result, "income_valley") == [("", "not_moved")]


def test_no_tag_where_the_decision_did_not_move_or_moved_the_other_way():
    place = [placed("income_valley", ("pre_ss", "counted"))]
    fell = [weakness("income_valley", 4, 0, present=(True, False))]
    # Under the floor: $500 a year more converted is not more than the floor.
    phase_set = _build(_valley_rows(), _valley_rows(conversion=500.0))
    result = judge(phase_set, fell, place)
    assert result.tags == () and refused(result, "income_valley") == [("pre_ss", "decision")]
    # The other way: a valley that fell, with less converted and less drawn.
    phase_set = _build(_valley_rows(conversion=40_000.0, pretax=10_000.0), _valley_rows())
    result = judge(phase_set, fell, place)
    assert result.tags == () and refused(result, "income_valley") == [("pre_ss", "decision")]


def test_no_tag_where_the_library_places_the_weakness_nowhere():
    phase_set = _build(_valley_rows(), _valley_rows(conversion=40_000.0))
    change = [weakness("income_valley", 4, 0, present=(True, False))]
    for place in [[], [placed("income_valley")]]:
        result = judge(phase_set, change, place)
        assert result.tags == () and refused(result, "income_valley") == [("", "not_placed")]


def test_tax_bracket_usage_is_tagged_for_lower_pre_tax_withdrawals_and_grows_with_higher():
    lower = _build(_valley_rows(pretax=60_000.0), _valley_rows(pretax=20_000.0))
    result = judge(
        lower,
        [weakness("bracket_usage", 3, 1)],
        [placed("bracket_usage", ("pre_ss", "counted"))],
    )
    assert tagged(result) == [("bracket_usage", "pre_ss", "addresses", "pretax_withdrawal")]
    higher = _build(_valley_rows(pretax=20_000.0), _valley_rows(pretax=60_000.0))
    result = judge(
        higher,
        [weakness("bracket_usage", 1, 3)],
        [placed("bracket_usage", ("pre_ss", "counted"))],
    )
    assert tagged(result) == [("bracket_usage", "pre_ss", "adds_to", "pretax_withdrawal")]
    # A conversion is not the decision bracket usage responds to.
    converts = _build(_valley_rows(), _valley_rows(conversion=40_000.0))
    result = judge(
        converts,
        [weakness("bracket_usage", 3, 1)],
        [placed("bracket_usage", ("pre_ss", "counted"))],
    )
    assert result.tags == ()


def _one_year_rows(pretax: float):
    """Twelve years: RMDs from year 1, so the early RMD years are one year (year 1) before
    the last ten; pre-tax withdrawals of ``pretax`` in that year."""
    return plan(
        12,
        rmd=steps(12, (1, 10_000.0)),
        pretax_withdrawal=steps(12, (1, pretax), (2, 10_000.0)),
    )


def test_a_one_year_phase_carries_no_tag():
    phase_set = _build(_one_year_rows(60_000.0), _one_year_rows(20_000.0))
    assert [(p.phase_id, p.years) for p in phase_set.phases] == [
        ("pre_ss", 1),
        ("early_rmd", 1),
        ("last_ten", 10),
    ]
    result = judge(
        phase_set,
        [weakness("bracket_usage", 3, 1)],
        [placed("bracket_usage", ("early_rmd", "counted"))],
    )
    assert result.tags == ()
    assert refused(result, "bracket_usage") == [("early_rmd", "one_year")]


RMD_PLACES = (
    ("pre_ss", "first_years"),
    ("pre_ss", "before_rmd"),
    ("full_benefit", "before_rmd"),
    ("early_rmd", "rmd_years"),
)


def _rmd_pressure_set(**optimized):
    """Conversions higher in the pre-Social Security years and the full-benefit years,
    and RMDs (so pre-tax withdrawals) lower from the first RMD year."""
    return _rmd_set(conversion_years=range(10), converted=20_000.0, **optimized)


def test_rmd_pressure_with_only_the_first_years_side_moved_is_tagged_in_the_first_phase_only():
    phase_set = _rmd_pressure_set()
    result = judge(
        phase_set,
        [weakness("rmd_pressure", 0.12, 0.02, present=(True, False))],
        [
            placed(
                "rmd_pressure",
                *RMD_PLACES,
                sides=(("first_years", "higher"), ("rmd_years", "same")),
            )
        ],
    )
    assert tagged(result) == [("rmd_pressure", "pre_ss", "addresses", "roth_conversion")]
    # A phase that earns its tag one way is not refused another.
    assert refused(result, "rmd_pressure") == [("early_rmd", "side"), ("full_benefit", "side")]


def test_rmd_pressure_with_the_rmd_years_side_lower_is_tagged_up_to_the_first_rmd_years():
    phase_set = _rmd_pressure_set()
    result = judge(
        phase_set,
        [weakness("rmd_pressure", 0.12, 0.02, present=(True, False))],
        [
            placed(
                "rmd_pressure",
                *RMD_PLACES,
                sides=(("first_years", "same"), ("rmd_years", "lower")),
            )
        ],
    )
    assert tagged(result) == [
        ("rmd_pressure", "pre_ss", "addresses", "roth_conversion"),
        ("rmd_pressure", "full_benefit", "addresses", "roth_conversion"),
        ("rmd_pressure", "early_rmd", "addresses", "pretax_withdrawal"),
    ]


def test_rmd_pressure_needs_the_pretax_balance_link_on_the_first_rmd_years():
    share = lambda i: 0.0402 if i == 16 else 0.04  # noqa: E731
    phase_set = _rmd_pressure_set(share=share)
    assert not _link(phase_set, "early_rmd").passed
    result = judge(
        phase_set,
        [weakness("rmd_pressure", 0.12, 0.02, present=(True, False))],
        [
            placed(
                "rmd_pressure",
                *RMD_PLACES,
                sides=(("first_years", "same"), ("rmd_years", "lower")),
            )
        ],
    )
    assert result.tags == ()
    assert ("early_rmd", "link") in refused(result, "rmd_pressure")
    assert ("full_benefit", "link") in refused(result, "rmd_pressure")


def test_rmd_pressure_without_a_link_on_the_first_rmd_years_is_refused_for_the_link():
    # The base plan draws $30,000 more pre-tax late on; the optimized plan converts in
    # the first ten years and its RMDs are the same as the base plan's, so the RMD line
    # is not lower in the first RMD years and the link is not tested there.
    rows_b = [
        r.model_copy(update={"pretax_withdrawal": r.pretax_withdrawal + 30_000.0})
        if 15 <= r.plan_year < 20
        else r
        for r in _rmd_rows(converted=0.0)
    ]
    rows_o = [
        r.model_copy(update={"rmd": b.rmd, "pretax_withdrawal": b.rmd})
        for r, b in zip(
            _rmd_rows(conversion_years=range(10), converted=20_000.0),
            _rmd_rows(converted=0.0),
            strict=True,
        )
    ]
    phase_set = _build(rows_b, rows_o)
    assert _link(phase_set, "early_rmd") is None
    result = judge(
        phase_set,
        [weakness("rmd_pressure", 0.12, 0.02, present=(True, False))],
        [
            placed(
                "rmd_pressure",
                *RMD_PLACES,
                sides=(("first_years", "same"), ("rmd_years", "lower")),
            )
        ],
    )
    assert result.tags == ()
    assert ("early_rmd", "link") in refused(result, "rmd_pressure")
    assert ("full_benefit", "link") in refused(result, "rmd_pressure")


def test_direction_reads_the_measure_and_then_the_verdict():
    # Resolved at the same measure: improved, and a valley that went is tagged.
    resolved = weakness("income_valley", 4, 4, present=(True, False))
    assert resolved.improvement == 0 and tags.direction(resolved) == "improved"
    phase_set = _build(_valley_rows(), _valley_rows(conversion=40_000.0))
    place = [placed("income_valley", ("pre_ss", "counted"))]
    assert tagged(judge(phase_set, [resolved], place)) == [
        ("income_valley", "pre_ss", "addresses", "roth_conversion")
    ]
    # New, even where its measure fell: worsened, and a valley that came is tied to the
    # lower pre-tax withdrawals.
    new = weakness("income_valley", 4, 2, present=(False, True))
    assert new.improvement > 0 and tags.direction(new) == "worsened"
    phase_set = _build(_valley_rows(pretax=30_000.0), _valley_rows())
    assert tagged(judge(phase_set, [new], place)) == [
        ("income_valley", "pre_ss", "adds_to", "pretax_withdrawal")
    ]
    # Remaining at the same measure, or absent on both: not moved.
    assert tags.direction(weakness("income_valley", 4, 4)) is None
    assert tags.direction(weakness("income_valley", 1, 0, present=(False, False))) is None


def test_rmd_pressure_that_grew_is_never_tagged():
    phase_set = _rmd_pressure_set()
    result = judge(
        phase_set,
        [weakness("rmd_pressure", 0.02, 0.12, present=(False, True))],
        [
            placed(
                "rmd_pressure",
                *RMD_PLACES,
                sides=(("first_years", "higher"), ("rmd_years", "lower")),
            )
        ],
    )
    assert result.tags == () and refused(result, "rmd_pressure") == [("", "no_tag_row")]


@pytest.mark.parametrize("wid", ["shortfall_risk", "ss_bridge", "early_access"])
def test_shortfall_risk_the_bridge_and_early_access_are_never_tagged(wid):
    phase_set = _build(_valley_rows(), _valley_rows(conversion=40_000.0))
    result = judge(
        phase_set,
        [weakness(wid, 4, 0, present=(True, False))],
        [placed(wid, ("pre_ss", "counted"))],
    )
    assert result.tags == () and refused(result, wid) == [("", "no_tag_row")]


def test_a_tag_holds_no_figure():
    phase_set = _build(_valley_rows(), _valley_rows(conversion=40_000.0))
    result = judge(
        phase_set,
        [weakness("income_valley", 4, 0, present=(True, False))],
        [placed("income_valley", ("pre_ss", "counted"))],
    )
    dumped = result.tags[0].model_dump(mode="json")
    assert set(dumped) == {"weakness_id", "label", "status", "relation", "phase_id", "line_id"}
    assert all(isinstance(v, str) for v in dumped.values())


class _PlacingLibrary:
    """One rule, measured lower on the optimized plan, placed in the first phase."""

    weakness_id, label = "income_valley", "Income valley"

    def evaluate(self, subject):
        value = 4.0 if subject.subject == "base" else 0.0
        return WeaknessMeasure(
            weakness_id=self.weakness_id,
            label=self.label,
            rule_version="t",
            present=value > 0,
            value=value,
            unit="years",
            better="lower",
        )


def test_the_harness_places_links_and_tags_and_logs_them():
    from analyst_agent.weaknesses import WeaknessLibrary

    class Converting(_RowsEngine):
        def simulate(self, plan_doc, solution, market_set):
            result = super().simulate(plan_doc, solution, market_set)
            if solution is None:
                return result
            rows = [
                r.model_copy(update={"roth_conversion": 40_000.0}) if r.plan_year < 2 else r
                for r in result.yearly
            ]
            return result.model_copy(update={"yearly": tuple(rows)})

    seen = []

    def placer(base, optimized, phases, changes):
        seen.append((base.subject, optimized.subject, len(phases), len(changes)))
        return [placed("income_valley", (phases[0].phase_id, "counted"))]

    library = WeaknessLibrary(version="t", rules=(_PlacingLibrary(),), placer=placer)
    log = MemoryLog()
    engine = Converting()
    deps = build_deps(
        Settings(),
        engines=Engines(optimizer=engine, simulator=engine),
        weaknesses=library,
        log=log,
    )
    comparison = Analyst(deps).run(job_loss_at_58()).comparison
    assert seen == [("base", "optimized", 4, 4)]
    assert [(t.weakness_id, t.phase_id, t.line_id) for t in comparison.tags] == [
        ("income_valley", "pre_ss", "roth_conversion")
    ]
    logged = log.of("comparison")[0].body
    assert logged["tags"][0]["relation"] == "addresses"
    assert logged["placements"][0]["acts_in"] == [{"phase_id": "pre_ss", "role": "counted"}]
    assert "links" in logged


def test_a_library_without_a_placer_places_nothing_and_no_tag_is_made():
    log = MemoryLog()
    engine = _RowsEngine()
    deps = build_deps(Settings(), engines=Engines(optimizer=engine, simulator=engine), log=log)
    comparison = Analyst(deps).run(job_loss_at_58()).comparison
    assert comparison.phases and comparison.placements == () and comparison.tags == ()


# the most impactful change (build step 5b) ---------------------------------------------

import re  # noqa: E402

from analyst_agent.phases import effects  # noqa: E402

ZERO_DRAWS = {k: 0.0 for k in effects.ACCOUNTS}


class FakeUndo:
    """`engines.base.UndoReplays` with each change's effect set by the test: ``effect``
    maps (first plan year, change) to how much lower the goal is with it taken out;
    ``short`` holds the undone replays that do not fund the need; ``draws`` maps (first
    plan year, change), or None for the plan itself, to its span's draws by account."""

    version = "undo-test"

    def __init__(
        self,
        goal="estate",
        own=1_000_000.0,
        effect=None,
        short=(),
        draws=None,
        estate=None,
        funded=True,
    ):
        self.goal, self.own = goal, own
        self.effect = effect or {}
        self.short = set(short)
        self.draws = draws or {}
        self.estate = own if estate is None else estate
        self.funded = funded
        self.searched = []

    def _key(self, undo):
        return None if undo is None else (undo[0], undo[2])

    def _goal(self, undo):
        return self.own - self.effect.get(self._key(undo), 0.0)

    def mean_goal(self, undo):
        if undo is not None:
            self.searched.append(undo)
        return self._goal(undo)

    def mean_funds_at(self, undo, need=None):
        if need is not None:
            return need <= self._goal(undo)
        return self.funded if undo is None else self._key(undo) not in self.short

    def mean_estate(self, undo):
        return self.estate

    def span_draws(self, undo, first_year, years):
        return dict(self.draws.get(self._key(undo), self.draws.get(None, ZERO_DRAWS)))

    def later_dollars(self, undo, first_year):
        return {"conversions": 0.0, **ZERO_DRAWS}


def _mixed():
    """The optimized plan converts $40,000 a year and draws $20,000 a year less from
    pre-tax accounts and $20,000 more from Roth in the first five years (pre-Social
    Security); nothing else differs."""
    base = _thirty(pretax_withdrawal=_first(40_000.0))
    optimized = _thirty(
        roth_conversion=_first(40_000.0),
        pretax_withdrawal=_first(20_000.0),
        roth_withdrawal=_first(20_000.0),
    )
    return _build(base, optimized)


def _undo(phase_set, handle, estate_after=None):
    estate = handle.estate if estate_after is None else estate_after
    return effects.undo_links(phase_set.phases, phase_set.changes, handle, estate_after=estate)


def _outcome(phase_set, handle, phase_id="pre_ss"):
    links, status = _undo(phase_set, handle)
    assert status == handle.version
    phase = next(p for p in phase_set.phases if p.phase_id == phase_id)
    link = effects.link_of(links, phase_id)
    return link, effects.outcome(link, phase)


def test_the_comparison_rules_are_phases_0_3():
    assert rules.COMPARISON_RULES_VERSION == "phases-0.3"


def test_a_phase_tests_the_changes_whose_decision_lines_moved():
    phase_set = _mixed()
    by_id = dict(zip((p.phase_id for p in phase_set.phases), phase_set.changes, strict=True))
    assert effects.tested(by_id["pre_ss"]) == ("conversions", "withdrawals")
    assert all(effects.tested(c) == () for k, c in by_id.items() if k != "pre_ss")
    links, _ = _undo(phase_set, FakeUndo())
    assert [k.phase_id for k in links] == ["pre_ss"]
    assert links[0].link_id == "undo_effect" and links[0].grade == "replay"


def test_a_phase_where_only_a_rule_line_moved_tests_nothing():
    base = _thirty(hsa_withdrawal=0.0)
    optimized = _thirty(hsa_withdrawal=_first(5_000.0))
    phase_set = _build(base, optimized)
    assert all(effects.tested(c) == () for c in phase_set.changes)
    assert _undo(phase_set, FakeUndo()) == ((), "undo-test")


def test_a_phase_where_only_the_rmd_moved_tests_nothing():
    """The RMD is a rule line: the plans' RMDs differ while their pre-tax withdrawals do
    not, and no phase is tested or labelled."""
    rows = {
        rmd: plan(
            30,
            social_security=steps(30, (5, 30_000.0)),
            rmd=steps(30, (15, rmd)),
            pretax_withdrawal=steps(30, (15, 30_000.0)),
        )
        for rmd in (10_000.0, 30_000.0)
    }
    phase_set = _build(rows[10_000.0], rows[30_000.0])
    assert any(c.line("rmd").moved != "same" for c in phase_set.changes)
    assert all(c.line("pretax_withdrawal").moved == "same" for c in phase_set.changes)
    assert all(effects.tested(c) == () for c in phase_set.changes)
    assert _undo(phase_set, FakeUndo()) == ((), "undo-test")


@pytest.mark.parametrize(
    ("conversions", "withdrawals", "kind", "label"),
    [
        (10_000.0, 3_000.0, "label", ("conversions",)),
        (3_000.0, 10_000.0, "label", ("withdrawals",)),
        (500.0, 500.0, "none", ()),
        (-5_000.0, 200.0, "none", ()),
        (10_000.0, 10_500.0, "tie", ("conversions", "withdrawals")),
        (10_000.0, 10_501.0, "label", ("withdrawals",)),
        (501.0, -20_000.0, "label", ("conversions",)),
    ],
)
def test_the_label_is_the_largest_effect_above_the_floor(conversions, withdrawals, kind, label):
    handle = FakeUndo(
        effect={(0, "conversions"): conversions, (0, "withdrawals"): withdrawals},
        draws={None: ZERO_DRAWS, (0, "withdrawals"): {**ZERO_DRAWS, "pretax": 100_000.0}},
    )
    link, result = _outcome(_mixed(), handle)
    assert (result.kind, result.label) == (kind, label)
    assert link.passed is (kind in ("label", "tie"))
    assert result.effects == {"conversions": conversions, "withdrawals": withdrawals}


def test_a_mix_that_takes_nothing_out_is_never_the_label():
    handle = FakeUndo(effect={(0, "conversions"): 2_000.0, (0, "withdrawals"): 0.4})
    link, result = _outcome(_mixed(), handle)
    assert result.nothing_out and (result.kind, result.label) == ("label", ("conversions",))
    assert link.terms["withdrawals_nothing_out"] == 1.0
    # Draws that move by more than a dollar a year are a mix that takes something out.
    moved = {**ZERO_DRAWS, "roth": -6.0}
    handle = FakeUndo(
        effect={(0, "conversions"): 2_000.0, (0, "withdrawals"): 0.4},
        draws={(0, "withdrawals"): moved},
    )
    assert not _outcome(_mixed(), handle)[1].nothing_out


def test_a_change_whose_removal_leaves_the_need_unfunded_says_nothing():
    handle = FakeUndo(effect={(0, "withdrawals"): 9_000.0}, short={(0, "conversions")})
    link, result = _outcome(_mixed(), handle)
    assert result.kind == "short" and not link.passed
    assert "conversions" not in link.terms and link.terms["conversions_short"] == 1.0


@pytest.mark.parametrize("case", ["no reader", "no estate", "self-check", "own path short"])
def test_the_label_is_missing_where_the_replay_cannot_be_trusted(case):
    phase_set = _mixed()
    handle = None if case == "no reader" else FakeUndo(funded=case != "own path short")
    estate = {"no estate": None, "self-check": 1_000_000.02}.get(case, 1_000_000.0)
    out = effects.undo_links(phase_set.phases, phase_set.changes, handle, estate_after=estate)
    assert out == ((), "missing")


def test_rounding_to_the_cent_still_passes_the_self_check():
    handle = FakeUndo(effect={(0, "conversions"): 9_000.0})
    links, status = _undo(_mixed(), handle, estate_after=1_000_000.004)
    assert status == "undo-test" and links[0].terms["self_check"] == pytest.approx(0.004)


def test_a_spending_plan_searches_only_where_the_quicker_test_finds_an_effect():
    handle = FakeUndo(
        goal="spending",
        own=60_000.0,
        effect={(0, "conversions"): 300.0, (0, "withdrawals"): 700.0},
        draws={(0, "withdrawals"): {**ZERO_DRAWS, "pretax": 50_000.0}},
    )
    link, result = _outcome(_mixed(), handle)
    assert (result.kind, result.label, result.spending) == ("label", ("withdrawals",), True)
    assert result.within == {"conversions"} and "conversions" not in result.effects
    assert link.terms["conversions_within_floor"] == 1.0
    assert handle.searched == [(0, 5, "withdrawals")]


def test_a_spending_plans_negative_effect_is_found_and_never_labels():
    handle = FakeUndo(
        goal="spending",
        own=60_000.0,
        effect={(0, "conversions"): -600.0, (0, "withdrawals"): 300.0},
        draws={(0, "withdrawals"): {**ZERO_DRAWS, "pretax": 50_000.0}},
    )
    link, result = _outcome(_mixed(), handle)
    assert link.terms["conversions"] == -600.0 and result.kind == "none"
    assert link.terms["withdrawals_within_floor"] == 1.0
    assert handle.searched == [(0, 5, "conversions")]


def test_the_withdrawal_phrase_follows_the_replay_not_the_base_plan():
    """The plan draws more pre-tax than the base plan, but less than its fallback order
    would: the phrase says less."""
    base = _thirty(pretax_withdrawal=_first(10_000.0), roth_withdrawal=_first(30_000.0))
    optimized = _thirty(pretax_withdrawal=_first(20_000.0), roth_withdrawal=_first(20_000.0))
    phase_set = _build(base, optimized)
    assert phase_set.changes[0].line("pretax_withdrawal").moved == "higher"
    undone = {**ZERO_DRAWS, "pretax": 200_000.0}
    own = {**ZERO_DRAWS, "pretax": 100_000.0, "roth": 100_000.0}
    handle = FakeUndo(
        effect={(0, "withdrawals"): 5_000.0}, draws={None: own, (0, "withdrawals"): undone}
    )
    link, _ = _outcome(phase_set, handle)
    assert effects.withdrawal_phrase(link, phase_set.phases[0]) == (
        "drawing less from pre-tax accounts and more from Roth accounts than its fallback "
        "order would"
    )


def test_a_spending_plans_mix_with_the_same_draws_is_searched_to_tell_nothing_out():
    handle = FakeUndo(goal="spending", own=60_000.0, effect={(0, "withdrawals"): 0.0})
    link, result = _outcome(_mixed(), handle)
    assert (0, 5, "withdrawals") in handle.searched
    assert result.nothing_out and result.kind == "none"


@pytest.mark.parametrize(
    ("drawn", "phrase"),
    [
        (
            {"pretax": -25_000.0, "roth": 25_000.0},
            "drawing less from pre-tax accounts and more from Roth accounts than its "
            "fallback order would",
        ),
        (
            {"pretax": 25_000.0, "taxable": -2_600.0, "roth": -22_400.0},
            "drawing more from pre-tax accounts, less from taxable accounts and less from "
            "Roth accounts than its fallback order would",
        ),
        ({"pretax": 2_500.0, "roth": -2_500.0, "hsa": 90_000.0}, "the withdrawal mix"),
    ],
)
def test_the_withdrawal_phrase_is_read_from_what_the_mix_takes_out(drawn, phrase):
    # The plan's draws less the replay's, over five years: the floor is $2,500 in all.
    undone = {k: -drawn.get(k, 0.0) for k in effects.ACCOUNTS}
    handle = FakeUndo(effect={(0, "withdrawals"): 5_000.0}, draws={(0, "withdrawals"): undone})
    link, _ = _outcome(_mixed(), handle)
    phase = _mixed().phases[0]
    assert effects.withdrawal_phrase(link, phase) == phrase


def test_the_links_hold_no_balance_and_no_estate():
    handle = FakeUndo(effect={(0, "conversions"): 9_000.0, (0, "withdrawals"): 1_000.0})
    links, _ = _undo(_mixed(), handle)
    allowed = re.compile(
        r"^(spending|floor|self_check|later_\w+|conversions|withdrawals|"
        r"(conversions|withdrawals)_(within_floor|short|later_\w+)|conversions_hsa_moved|"
        r"withdrawals_\w+_drawn|withdrawals_nothing_out)$"
    )
    for link in links:
        assert all(allowed.match(t) for t in link.terms), sorted(link.terms)


# savings by account at each phase end ------------------------------------------------


def _held_rows():
    """Balances that change each year, on both plans."""

    def balances(scale):
        return dict(
            taxable_balance=[scale * 1_000.0 * i for i in range(30)],
            tax_deferred_balance=[scale * (500_000.0 - 10_000.0 * i) for i in range(30)],
            roth_balance=[scale * 2_000.0 * i for i in range(30)],
            hsa_balance=[scale * 100.0 * i for i in range(30)],
        )

    base = _thirty(pretax_withdrawal=_first(40_000.0), **balances(1.0))
    optimized = _thirty(roth_conversion=_first(40_000.0), **balances(1.1))
    return base, optimized


def test_the_account_lines_are_each_accounts_balance_at_the_phase_end():
    base, optimized = _held_rows()
    phase_set = _build(base, optimized)
    for phase, change in zip(phase_set.phases, phase_set.changes, strict=True):
        held = [line for line in change.lines if line.line_id in rules.ACCOUNT_LINES]
        assert [line.line_id for line in held] == list(rules.ACCOUNT_LINES)
        last = phase.first_plan_year + phase.years - 1
        for line_id, field in rules.ACCOUNT_BALANCES:
            line = change.line(line_id)
            assert line.group == "running" and not line.per_year
            assert (line.base, line.optimized) == (
                getattr(base[last], field),
                getattr(optimized[last], field),
            )
        for subject in ("base", "optimized"):
            parts = sum(getattr(change.line(k), subject) for k in rules.ACCOUNT_LINES)
            assert abs(parts - getattr(phase, subject).savings_held) <= rules.CENT, subject


def test_the_pre_tax_line_at_a_phase_end_is_the_next_phases_balance_entering():
    phase_set = _build(*_held_rows())
    for change, after in zip(phase_set.changes, phase_set.changes[1:], strict=False):
        held, entering = change.line("held_pretax"), after.line("pretax_entering")
        assert (held.base, held.optimized) == (entering.base, entering.optimized)


def test_the_accounts_must_add_to_savings_held():
    phase = _build(*_held_rows()).phases[0]
    lines = [
        rules.line(k, "running", "dollars", 1.0, 1.0, phase.years, per_year=False, floor=0.0)
        for k in rules.ACCOUNT_LINES
    ]
    with pytest.raises(
        PhaseInputError, match="the optimized plan's accounts .* do not add to its savings held"
    ):
        figures.check_accounts(phase, lines, held=(4.0, 4.02))
    with pytest.raises(
        PhaseInputError, match="the base plan's accounts .* do not add to its savings held"
    ):
        figures.check_accounts(phase, lines, held=(4.02, 4.0))
    figures.check_accounts(phase, lines, held=(4.004, 3.996))


def test_with_the_split_switched_off_no_account_line_is_carried(monkeypatch):
    monkeypatch.setattr(rules, "ACCOUNT_SPLIT_SHOWN", False)
    phase_set = _build(*_held_rows())
    assert not [
        line for c in phase_set.changes for line in c.lines if line.line_id in rules.ACCOUNT_LINES
    ]


# real records ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent
RECORDS = ("IV-1_r0", "BU-1_r0", "BR-7_r3", "SR-1_r0")


@pytest.fixture(scope="module")
def owl_runs():
    """Each record run through the harness as the benchmark runs it: the Owl engines on
    market set ``loop-v0``, the interim library and the scripted policy."""
    pytest.importorskip("owlplanner")
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from benchmark.mvp1 import records
    from benchmark.mvp1.convert import record_to_plan

    from analyst_agent.engines.owl import owl_engines

    engines = owl_engines(Settings())
    settings = Settings(
        engines="owl", weaknesses="interim", policy="scripted", market_set="loop-v0"
    )
    out = {}
    for rid in RECORDS:
        spec, _ = records.split_id(rid)
        document = record_to_plan(records.record(rid), rid, spec=spec).plan
        log = MemoryLog()
        response = Analyst(build_deps(settings, engines=engines, log=log)).run(document)
        assert response.status == "answered", rid
        sims = {
            e.body["subject"]: [TaxYear.model_validate(y) for y in e.body["yearly"]]
            for e in log.of("engine_run")
            if e.body["run_kind"] == "simulate"
        }
        out[rid] = (response.comparison, sims)
    return out


@pytest.mark.parametrize("rid", RECORDS)
def test_the_identities_hold_on_real_records(owl_runs, rid):
    comparison, sims = owl_runs[rid]
    for subject, rows in sims.items():
        for row in rows:
            assert abs(max(0.0, row.ordinary_income - row.deduction) - row.taxable_income) <= 0.01
            parts = row.federal_tax + row.capital_gains_tax + row.niit + row.penalty
            assert abs(parts + row.state_tax - row.total_tax) <= 0.0201
        lifetime = sum(row.total_tax for row in rows)
        phases_tax = sum(getattr(p, subject).sums["total_tax"] for p in comparison.phases)
        assert abs(phases_tax - lifetime) <= 0.01
        rollup = getattr(comparison.rollup.lifetime_tax, subject)
        assert abs(rollup - lifetime) <= 0.01
    years = [y for p in comparison.phases for y in range(p.first_year, p.last_year + 1)]
    assert years == [row.year for row in sims["base"]]


def _table(comparison):
    """Each phase's printed lines as the spec's worked example shows them:
    {(first year, last year): {line: (optimized, base)}}."""
    out = {}
    for phase, change in zip(comparison.phases, comparison.changes, strict=True):
        lines = {}
        for line in change.lines:
            if line.printed:
                shown = rules.show(line, line.optimized), rules.show(line, line.base)
                lines[line.line_id] = shown
        if change.bracket.printed:
            lines["bracket"] = (
                rules.show_bracket(change.bracket.optimized),
                rules.show_bracket(change.bracket.base),
            )
        out[(phase.first_year, phase.last_year)] = lines
    return out


IV1 = {
    (2026, 2032): {
        "roth_conversion": ("$84,100", "$0"),
        "pretax_withdrawal": ("$16,100", "$9,000"),
        "taxable_withdrawal": ("$90,800", "$91,400"),
        "hsa_withdrawal": ("$800", "$0"),
        "taxable_income": ("$68,700", "$3,900"),
        "bracket": ("12% (7 of 7)", "No taxable income (6 of 7)"),
        "total_tax": ("$7,700", "$400"),
        "effective_rate": ("7.2%", "2.3%"),
        "paths_funded": ("1,000", "1,000"),
        "tax_paid_to_date": ("$54,234", "$2,768"),
        "savings_held": ("$1,935,011", "$1,992,048"),
        # Savings by account at the phase end (build step 5b); taxable is $0 on both.
        "held_pretax": ("$1,256,861", "$1,966,225"),
        "held_roth": ("$678,149", "$19,860"),
        "held_hsa": ("$0", "$5,963"),
    },
    (2033, 2038): {
        "roth_conversion": ("$31,200", "$0"),
        "pretax_withdrawal": ("$56,500", "$51,700"),
        "taxable_income": ("$100,800", "$60,200"),
        "bracket": ("12% (6 of 6)", "12% (6 of 6)"),
        "total_tax": ("$11,600", "$6,700"),
        "effective_rate": ("8.0%", "6.2%"),
        "paths_funded": ("997", "997"),
        "pretax_entering": ("$1,256,861", "$1,966,225"),
        "tax_paid_to_date": ("$123,834", "$43,113"),
        "savings_held": ("$1,876,988", "$1,975,180"),
        "held_pretax": ("$884,730", "$1,945,182"),
        "held_roth": ("$992,258", "$23,071"),
        "held_hsa": ("$0", "$6,927"),
    },
    (2039, 2049): {
        "roth_conversion": ("$2,700", "$0"),
        "pretax_withdrawal": ("$51,800", "$86,900"),
        "rmd": ("$33,700", "$86,900"),
        "taxable_deposit": ("$0", "$30,100"),
        "taxable_income": ("$67,700", "$102,900"),
        "bracket": ("12% (11 of 11)", "22% (6 of 11)"),
        "total_tax": ("$7,600", "$12,600"),
        "effective_rate": ("6.8%", "8.5%"),
        "paths_funded": ("924", "918"),
        "pretax_entering": ("$884,730", "$1,945,182"),
        "tax_paid_to_date": ("$207,698", "$182,168"),
        "savings_held": ("$1,806,553", "$1,873,532"),
        "held_pretax": ("$461,056", "$1,451,277"),
        "held_taxable": ("$0", "$382,771"),
        "held_roth": ("$1,345,498", "$30,367"),
        "held_hsa": ("$0", "$9,117"),
    },
    (2050, 2059): {
        "pretax_withdrawal": ("$51,500", "$96,400"),
        "rmd": ("$20,800", "$96,400"),
        "taxable_deposit": ("$0", "$35,100"),
        "taxable_income": ("$65,200", "$117,800"),
        "bracket": ("12% (10 of 10)", "22% (10 of 10)"),
        "total_tax": ("$7,300", "$17,200"),
        "effective_rate": ("6.7%", "10.1%"),
        "paths_funded": ("790", "777"),
        "pretax_entering": ("$461,056", "$1,451,277"),
        "tax_paid_to_date": ("$280,981", "$353,805"),
        "savings_held": ("$1,727,256", "$1,700,669"),
        "held_pretax": ("$0", "$753,802"),
        "held_taxable": ("$0", "$896,181"),
        "held_roth": ("$1,727,256", "$38,983"),
        "held_hsa": ("$0", "$11,703"),
    },
}


def test_the_worked_example_iv_1_r0_figure_for_figure(owl_runs):
    comparison, _ = owl_runs["IV-1_r0"]
    assert [(p.phase_id, p.years, p.part_year) for p in comparison.phases] == [
        ("pre_ss", 7, None),
        ("full_benefit", 6, 2033),
        ("early_rmd", 11, None),
        ("last_ten", 10, None),
    ]
    assert _table(comparison) == IV1
    roll = comparison.rollup
    assert rules.show_dollars(roll.lifetime_tax.optimized) == "$280,981"
    assert rules.show_dollars(roll.lifetime_tax.base) == "$353,805"
    before, after = roll.tax_before_first_rmd, roll.tax_from_first_rmd
    assert rules.show_dollars(before.optimized - before.base) == "$80,721"
    assert rules.show_dollars(after.base - after.optimized) == "$153,544"
    assert roll.running_tax_below_after == 2051
    estate_b, estate_a = roll.estate_before_heirs_tax, roll.estate_after_heirs_tax
    assert rules.show_dollars(estate_b.optimized) == "$1,727,256"
    assert estate_a.optimized == estate_b.optimized
    assert rules.show_dollars(estate_b.base) == "$1,700,669"
    assert rules.show_dollars(estate_b.base - estate_a.base) == "$229,652"


def test_the_worked_example_bu_1_r0(owl_runs):
    comparison, sims = owl_runs["BU-1_r0"]
    first = comparison.changes[0]
    assert (comparison.phases[0].first_year, comparison.phases[0].last_year) == (2026, 2030)
    assert first.line("pretax_withdrawal").moved == "lower"
    show = _table(comparison)[(2026, 2030)]
    assert show["pretax_withdrawal"] == ("$38,700", "$52,200")
    assert show["roth_withdrawal"] == ("$9,300", "$0")
    assert show["bracket"] == ("12% (5 of 5)", "22% (4 of 5)")
    last_phase, last = comparison.phases[-1], comparison.changes[-1]
    assert last_phase.phase_id == "last_ten"
    assert _table(comparison)[(last_phase.first_year, last_phase.last_year)]["total_tax"] == (
        "$9,500",
        "$0",
    )
    assert last.line("pretax_withdrawal").optimized / last_phase.years == pytest.approx(
        46_900, abs=50
    )
    # The base plan's pre-tax account is empty from 2044.
    empty = figures.pretax_runs_out(sims["base"])
    assert sims["base"][empty].year == 2043
    assert last_phase.base.sums["pretax_withdrawal"] == 0.0


def test_the_worked_example_br_7_r3_paths(owl_runs):
    comparison, _ = owl_runs["BR-7_r3"]
    last = comparison.phases[-1]
    assert (last.optimized.paths_funded, last.base.paths_funded) == (969, 973)
    assert comparison.metric("probability_of_success").optimized == 0.969


def test_the_worked_example_iv_1_r0_links_and_what_reads_larger(owl_runs):
    comparison, _ = owl_runs["IV-1_r0"]
    parts = _find(comparison, "income_parts", "pre_ss")
    assert parts.passed and parts.because

    def more(name):
        return rules.show_dollars(parts.terms[f"{name}_optimized"] - parts.terms[f"{name}_base"])

    # "Ordinary income is $636,827 higher over these years: $589,048 of conversions and
    # $49,700 more pre-tax withdrawals, less $1,921 of interest."
    assert more("ordinary_income") == "$636,827"
    assert (more("roth_conversion"), more("pretax_withdrawal")) == ("$589,048", "$49,700")
    assert more("interest") == "-$1,921" and more("deduction") == "$183,148"
    assert all(k.passed for k in comparison.links if k.link_id == "bracket_from_income")
    mix = _find(comparison, "severity_mix")
    assert mix.passed and mix.because
    t = mix.terms
    assert (t["only_optimized"], t["under_base_median"], t["both_fail"]) == (13, 13, 210)
    assert (formatting.pct(t["like_optimized"]), formatting.pct(t["like_base"])) == (
        "11.6%",
        "11.8%",
    )
    stress = _find(comparison, "stress_arithmetic", about="inflation_risk").terms
    assert (stress["unstressed_optimized"], stress["stressed_optimized"]) == (199, 146)
    assert (stress["unstressed_base"], stress["stressed_base"]) == (196, 145)
    read = {r.metric: r for r in readings.readings(comparison)}
    severity, inflation = read["shortfall_severity"], read["inflation_risk"]
    assert (severity.reads, severity.must_say, severity.cause) == ("larger", True, "exact")
    assert (inflation.reads, inflation.worse, inflation.must_say) == ("larger", False, True)
    assert all(k.passed for k in comparison.links if k.grade == "exact"), [
        (k.link_id, k.phase_id, k.about) for k in comparison.links if not k.passed
    ]


def test_the_worked_example_bu_1_r0_empty_account(owl_runs):
    comparison, _ = owl_runs["BU-1_r0"]
    empty = _find(comparison, "account_empty", "last_ten", "base")
    assert empty.passed and empty.because and empty.terms["year"] == 2044
    assert _find(comparison, "account_empty", "last_ten", "optimized") is None


def test_the_worked_example_br_7_r3_lower_success_and_spending(owl_runs):
    comparison, _ = owl_runs["BR-7_r3"]
    evidence = _evidence(comparison, "only_base")
    assert (evidence.paths, evidence.holds, evidence.pattern) == (4, 4, False)
    # "the optimized plan had paid $49,125 to $81,158 more tax before that year, and the
    # base plan still held $18,681 to $52,340", all in the plan's last year.
    assert evidence.extra_least == pytest.approx(49_125, abs=1)
    assert evidence.extra_most == pytest.approx(81_158, abs=1)
    assert evidence.held_least == pytest.approx(18_681, abs=1)
    assert evidence.held_most == pytest.approx(52_340, abs=1)
    assert {r.plan_year for r in evidence.rows} == {comparison.rollup.years - 1}
    read = {r.metric: r for r in readings.readings(comparison)}
    success = read["probability_of_success"]
    assert (success.reads, success.must_say, success.cause) == ("worse", True, "exact")
    assert [e.group for e in success.evidence] == ["only_base"]
    spending = read["sustainable_spending"]
    assert (spending.reads, spending.must_say, spending.cause) == ("lower", True, "none")
    assert read["early_retirement_risk"].worse and read["inflation_risk"].worse


# The spec's most impactful labels ("The most impactful change in each phase"):
# (phase, outcome, label, the label's effect, the withdrawal mix's effect).
LABELS = {
    "IV-1_r0": [
        ("pre_ss", "label", ("conversions",), "$232,163", "$3,398"),
        ("full_benefit", "label", ("conversions",), "$61,709", "$0"),
        ("early_rmd", "label", ("conversions",), "$9,549", "$0"),
        ("last_ten", "none", (), None, "$0"),
    ],
    "BU-1_r0": [
        ("full_benefit", "label", ("withdrawals",), "$14,969", "$14,969"),
        ("early_rmd", "label", ("withdrawals",), "$37,089", "$37,089"),
        ("last_ten", "label", ("withdrawals",), "$4,070", "$4,070"),
    ],
}


@pytest.mark.parametrize("rid", sorted(LABELS))
def test_the_worked_example_labels(owl_runs, rid):
    comparison, _ = owl_runs[rid]
    assert comparison.undo == "undo-1"
    got = []
    for phase in comparison.phases:
        link = effects.link_of(comparison.links, phase.phase_id)
        if link is None:
            continue
        result = effects.outcome(link, phase)
        shown = result.effects.get(result.label[0]) if result.label else None
        got.append(
            (
                phase.phase_id,
                result.kind,
                result.label,
                None if shown is None else rules.show_dollars(shown),
                rules.show_dollars(result.effects["withdrawals"]),
            )
        )
    assert got == LABELS[rid]


def test_the_worked_example_label_details(owl_runs):
    iv1, _ = owl_runs["IV-1_r0"]
    by_phase = {p.phase_id: (p, effects.link_of(iv1.links, p.phase_id)) for p in iv1.phases}
    # The early RMD years' and last ten years' withdrawal mixes take nothing out.
    for phase_id in ("early_rmd", "last_ten"):
        phase, link = by_phase[phase_id]
        assert effects.outcome(link, phase).nothing_out
    assert effects.outcome(*reversed(by_phase["early_rmd"])).tested == (
        "conversions",
        "withdrawals",
    )
    assert effects.outcome(*reversed(by_phase["last_ten"])).tested == ("withdrawals",)
    # The conversions before Social Security take out all the plan's later conversions.
    terms = by_phase["pre_ss"][1].terms
    assert rules.show_dollars(terms["later_conversions"]) == "$217,228"
    assert terms["conversions_later_conversions"] <= rules.CENT
    bu1, _ = owl_runs["BU-1_r0"]
    phrases = [
        effects.withdrawal_phrase(effects.link_of(bu1.links, p.phase_id), p) for p in bu1.phases
    ]
    assert phrases[0] == (
        "drawing less from pre-tax accounts and more from Roth accounts than its fallback "
        "order would"
    )
    assert phrases[-1] == (
        "drawing more from pre-tax accounts and less from Roth accounts than its fallback "
        "order would"
    )
