"""Cashflow phases, build step 2: the cut, each plan's figures in a phase, how the lines
moved, and the roll-up (`analyst_agent.phases`, contracts in `contracts.phases`).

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


def _rmd_rows(converted: float = 40_000.0, share=0.04, conversion_years=range(5)):
    n, balance, rows = 30, 1_000_000.0, []
    for i in range(n):
        conversion = converted if i in conversion_years else 0.0
        prior = balance
        rmd = share(i) * prior if callable(share) else (share * prior if i >= 15 else 0.0)
        if i < 15:
            rmd = 0.0
        balance = prior - conversion  # an RMD is drawn and the balance is kept level after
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
