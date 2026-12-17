"""The interim weakness rules (MVP1 step 4), `weaknesses.interim`.

Most tests build a plan's years by hand (`year` and `plan` below), under the 2025 law's
married schedule unless they say otherwise, and call each rule as the library does. The
tests at the end run the library on Owl's plans: the demo client through the run, and
three benchmark records through the engine seams. They are skipped unless owlplanner is
installed.
"""

import dataclasses
import math
import random
import re
import sys
import types
from itertools import pairwise
from pathlib import Path

import pytest

from analyst_agent import Analyst
from analyst_agent.bootstrap import build_deps, build_weaknesses
from analyst_agent.config import Settings
from analyst_agent.contracts import (
    MeasureSide,
    PhasePlace,
    PlanDocument,
    SimulateResult,
    TaxYear,
    WeaknessMeasure,
    WeaknessPlacement,
)
from analyst_agent.explain.guard import BANNED_WORDS
from analyst_agent.fixtures import job_loss_at_58
from analyst_agent.logs import MemoryLog
from analyst_agent.placeholders import MARKET_SETS, PROTECTED_TERMS, MarketSet
from analyst_agent.weaknesses import (
    INTERIM_LIBRARY_VERSION,
    PlanSubject,
    interim,
    interim_weaknesses,
)
from analyst_agent.weaknesses.interim import Facts, RowsError, Thresholds

RATES_2025 = (0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37)
TOPS_2025 = (23_850.0, 96_950.0, 206_700.0, 394_600.0, 501_050.0, 751_600.0, None)
SINGLE_2025 = (11_925.0, 48_475.0, 103_350.0, 197_300.0, 250_525.0, 626_350.0, None)
RATES_2017 = (0.10, 0.15, 0.25, 0.28, 0.33, 0.35, 0.396)
TOPS_2017 = (19_050.0, 77_400.0, 156_150.0, 237_950.0, 424_950.0, 480_050.0, None)
LOW_TOP = TOPS_2025[1]  # the 12% top: the low step top under the 2025 law
PHASE_IN = 0.22 * 1.85  # 22% on a dollar that also makes 85 cents of benefits taxable
RULE_IDS = (
    "income_valley",
    "bracket_usage",
    "shortfall_risk",
    "rmd_pressure",
    "early_access",
    "ss_bridge",
)
ROW_RULES = tuple(w for w in RULE_IDS if w != "shortfall_risk")
UNITS = ("percent", "points", "dollars", "dollars_per_year", "years", "count", "ratio")
PLANS = ("base", "optimized")


def year(i: int, **fields) -> TaxYear:
    """Plan year ``i`` of a retiree of 60 + i living on taxable savings, $20,000 of
    taxable income, at 12%, with pre-tax, taxable and Roth money left."""
    row = dict(
        year=2026 + i,
        plan_year=i,
        ages=(60 + i,),
        price_index=1.0,
        need=80_000.0,
        spending=80_000.0,
        funded=True,
        social_security=0.0,
        other_income=0.0,
        rmd=0.0,
        pretax_withdrawal=0.0,
        roth_conversion=0.0,
        taxable_withdrawal=60_000.0,
        roth_withdrawal=0.0,
        hsa_withdrawal=0.0,
        hsa_taxable=0.0,
        taxable_deposit=0.0,
        interest=0.0,
        dividends_and_gains=0.0,
        taxable_social_security=0.0,
        ordinary_income=0.0,
        deduction_available=0.0,
        deduction=0.0,
        taxable_income=20_000.0,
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
        marginal_rate=0.12,
        bracket_rates=RATES_2025,
        bracket_tops=TOPS_2025,
        bracket_room=None,
        effective_marginal_rate=0.12,
        state_marginal_rate=0.0,
        conversion_room=None,
        taxable_balance=500_000.0,
        tax_deferred_balance=800_000.0,
        roth_balance=50_000.0,
        hsa_balance=0.0,
    )
    return TaxYear(**(row | fields))


def plan(n: int = 20, **fields) -> list[TaxYear]:
    return [year(i, **fields) for i in range(n)]


def changed(rows: list[TaxYear], i: int, **fields) -> list[TaxYear]:
    """The rows with row ``i`` changed, unchecked (so a field may break the contract)."""
    return [*rows[:i], rows[i].model_copy(update=fields), *rows[i + 1 :]]


def run(weakness_id: str, rows, metrics=None, facts=None, t: Thresholds = interim.T):
    return interim.RULES[weakness_id](rows, metrics or {}, facts, t)


# the rates a rule reads ----------------------------------------------------------------


def test_the_next_dollar_rate_is_taxyears_federal_and_state_rates():
    row = year(0, taxable_income=LOW_TOP, effective_marginal_rate=0.22, state_marginal_rate=0.05)
    assert interim.next_rate(row) == pytest.approx(0.27)


@pytest.mark.parametrize(
    ("taxable_income", "federal", "state", "last"),
    [
        (LOW_TOP, 0.22, 0.05, 0.17),
        (LOW_TOP, PHASE_IN, 0.0, 0.222),
        (LOW_TOP + 1.0, 0.22, 0.0, 0.12),
        (LOW_TOP - 0.60, 0.60 * 0.12 + 1.25 * 0.22, 0.0, 0.222),
        (LOW_TOP - 0.50, 0.50 * 0.12 + 0.50 * 0.22, 0.0, 0.12),
        (LOW_TOP - 1.50, 0.12, 0.0, 0.12),
        (LOW_TOP + 1.01, 0.22, 0.0, 0.22),
        (LOW_TOP + 5.0, 0.22, 0.0, 0.22),
        (LOW_TOP - 50.0, PHASE_IN, 0.0, PHASE_IN),
        (TOPS_2025[0], 0.12, 0.0, 0.10),
    ],
    ids=[
        "at-the-12%-top-with-state-tax",
        "at-the-12%-top-in-the-phase-in",
        "a-dollar-over-the-top",
        "60-cents-under-straddled-in-the-phase-in",
        "50-cents-under-straddled",
        "1.50-under-not-reached",
        "just-over-a-dollar-over",
        "5-over",
        "50-under",
        "at-the-10%-top",
    ],
)
def test_the_last_dollar_rate_reads_a_filled_bracket_at_its_own_rate(
    taxable_income, federal, state, last
):
    # Taxable income at a top is in the next bracket, so the next dollar there pays the
    # next bracket's rate although the year's own last dollar did not.
    row = year(
        0,
        taxable_income=taxable_income,
        effective_marginal_rate=federal,
        state_marginal_rate=state,
    )
    assert interim.last_rate(row) == pytest.approx(last, abs=1e-9)


@pytest.mark.parametrize(
    ("rates", "tops", "expected"),
    [
        (RATES_2025, TOPS_2025, [(TOPS_2025[1], 1), (TOPS_2025[3], 3)]),
        (RATES_2025, SINGLE_2025, [(SINGLE_2025[1], 1), (SINGLE_2025[3], 3)]),
        (RATES_2017, TOPS_2017, [(TOPS_2017[1], 1)]),
    ],
    ids=["2025-married", "2025-single", "before-2018-married"],
)
def test_the_step_tops_are_where_the_rate_rises_most(rates, tops, expected):
    assert interim.step_tops(year(0, bracket_rates=rates, bracket_tops=tops)) == expected


@pytest.mark.parametrize(
    ("difference", "reaches"),
    [(0.0950, True), (0.0949, False), (0.0997, True), (0.1, True), (0.0, False)],
)
def test_a_rate_difference_is_judged_to_the_whole_point(difference, reaches):
    assert interim.reaches_points(difference, 10) is reaches


# rows that break the contract ------------------------------------------------------------


GOOD = plan(5)
BROKEN = {
    "plan-year-out-of-order": [GOOD[1], GOOD[0], *GOOD[2:]],
    "a-year-missing": changed(GOOD, 1, year=2028),
    "nan-in-a-field": changed(GOOD, 0, taxable_income=math.nan),
    "none-in-a-field": changed(GOOD, 2, rmd=None),
    "infinite-rate": changed(GOOD, 0, effective_marginal_rate=math.inf),
    "one-rate": changed(GOOD, 0, bracket_rates=(0.10,), bracket_tops=(None,)),
    "tops-and-rates-differ-in-length": changed(GOOD, 0, bracket_tops=TOPS_2025[:-2] + (None,)),
    "last-top-not-open": changed(GOOD, 0, bracket_tops=TOPS_2025[:-1] + (900_000.0,)),
    "an-inner-top-open": changed(GOOD, 0, bracket_tops=(23_850.0, None, *TOPS_2025[2:])),
    "tops-that-do-not-rise": changed(GOOD, 0, bracket_tops=(23_850.0, 23_850.0, *TOPS_2025[2:])),
    "people-change": changed(GOOD, 1, ages=(61, 59)),
    "nan-in-a-field-the-bridge-reads": changed(GOOD, 1, medicare_premiums=math.nan),
}


@pytest.mark.parametrize("rows", BROKEN.values(), ids=BROKEN.keys())
@pytest.mark.parametrize("weakness_id", ROW_RULES)
def test_rows_that_break_the_contract_raise_from_every_rule_that_reads_them(weakness_id, rows):
    metrics = {"probability_of_success": 0.4}
    with pytest.raises(RowsError):
        run(weakness_id, rows, metrics, facts=bridge_facts())
    assert issubclass(RowsError, ValueError)


def without(name: str, kind: str) -> list:
    """GOOD with field ``name`` gone from row 1, as dicts or as plain objects."""
    rows = [r.model_dump() for r in GOOD]
    del rows[1][name]
    return rows if kind == "dict" else [types.SimpleNamespace(**r) for r in rows]


@pytest.mark.parametrize("kind", ["dict", "object"])
@pytest.mark.parametrize(
    "name", ["plan_year", "need", "other_income", "medicare_premiums", "funded", "ages"]
)
@pytest.mark.parametrize("weakness_id", ROW_RULES)
def test_a_row_with_a_field_missing_raises_from_every_rule_that_reads_rows(weakness_id, name, kind):
    metrics = {"probability_of_success": 0.4}
    with pytest.raises(RowsError, match=f"row 1 has no {name}"):
        run(weakness_id, without(name, kind), metrics, facts=bridge_facts())


@pytest.mark.parametrize("success", [math.nan, 1.2, -0.1, math.inf])
def test_a_success_that_is_not_a_share_raises(success):
    metrics = {"probability_of_success": success}
    with pytest.raises(ValueError, match="probability_of_success"):
        run("shortfall_risk", [], metrics)
    with pytest.raises(ValueError, match="probability_of_success"):
        run("ss_bridge", bridge_plan(), metrics, facts=bridge_facts())


# None: only on what no strategy changes ------------------------------------------------


NONE_CASES = {
    "income_valley-no-rows": ("income_valley", [], None),
    "income_valley-no-pre-tax-money": ("income_valley", plan(tax_deferred_balance=0.0), None),
    "income_valley-a-benefit-in-the-first-year": (
        "income_valley",
        plan(social_security=20_000.0),
        None,
    ),
    "income_valley-an-rmd-in-the-first-year": (
        "income_valley",
        plan(rmd=30_000.0, pretax_withdrawal=30_000.0),
        None,
    ),
    "bracket_usage-no-rows": ("bracket_usage", [], None),
    "bracket_usage-no-pre-tax-money": ("bracket_usage", plan(tax_deferred_balance=0.0), None),
    "rmd_pressure-no-rows": ("rmd_pressure", [], None),
    "rmd_pressure-no-pre-tax-money": ("rmd_pressure", plan(tax_deferred_balance=0.0), None),
    "early_access-no-rows": ("early_access", [], None),
    "early_access-nobody-59-or-younger": ("early_access", plan(), None),
    "early_access-a-couple-of-60-and-62": (
        "early_access",
        [year(i, ages=(60 + i, 62 + i)) for i in range(5)],
        None,
    ),
}


@pytest.mark.parametrize(("weakness_id", "rows", "facts"), NONE_CASES.values(), ids=NONE_CASES)
def test_a_rule_that_cannot_apply_returns_none(weakness_id, rows, facts):
    assert run(weakness_id, rows, facts=facts) is None


@pytest.mark.parametrize("metrics", [None, {}, {"probability_of_success": None}])
def test_shortfall_risk_is_none_without_the_success_metric(metrics):
    assert interim.shortfall_risk([], metrics, None) is None


def test_pre_tax_money_drawn_or_converted_in_the_first_year_counts_as_money_at_the_start():
    for drawn in ({"pretax_withdrawal": 10_000.0}, {"roth_conversion": 10_000.0}):
        rows = changed(plan(tax_deferred_balance=0.0), 0, **drawn)
        assert run("rmd_pressure", rows) is not None


def test_someone_living_at_59_in_the_first_year_makes_early_access_apply():
    rows = [year(i, ages=(None, 59 + i)) for i in range(5)]
    assert run("early_access", rows) is not None


# income_valley ------------------------------------------------------------------------


def valley_plan(
    low_years: int = 4,
    rmd_at: int = 8,
    n: int = 20,
    rmd_rate: float = PHASE_IN,
    rmd_income: float = LOW_TOP - 10_000.0,
    draw: str | None = "taxable",
    income: float = 20_000.0,
) -> list[TaxYear]:
    """``low_years`` years with ``income`` of taxable income at 12%, then years of
    $150,000 at 22% until Social Security and RMDs start together at ``rmd_at``."""
    rows = []
    for i in range(n):
        fields: dict = {"taxable_income": income, "effective_marginal_rate": 0.12}
        if draw == "roth":
            fields |= {"taxable_withdrawal": 0.0, "roth_withdrawal": 60_000.0}
        elif draw is None:
            fields |= {"taxable_withdrawal": 0.0, "roth_withdrawal": 0.0}
        if i >= low_years:
            fields |= {"taxable_income": 150_000.0, "effective_marginal_rate": 0.22}
        if i >= rmd_at:
            fields |= {
                "rmd": 60_000.0,
                "pretax_withdrawal": 60_000.0,
                "social_security": 40_000.0,
                "taxable_income": rmd_income,
                "effective_marginal_rate": rmd_rate,
            }
        rows.append(year(i, **fields))
    return rows


def test_four_valley_years_are_an_income_valley():
    m = run("income_valley", valley_plan(low_years=4))
    assert (m["present"], m["value"], m["unit"]) == (True, 4.0, "years")


def test_two_valley_years_are_not():
    m = run("income_valley", valley_plan(low_years=2))
    assert (m["present"], m["value"]) == (False, 2.0)


def test_rmd_years_at_the_same_rate_leave_no_valley():
    m = run("income_valley", valley_plan(rmd_rate=0.12))
    assert (m["present"], m["value"]) == (False, 0.0)


def test_rmd_years_that_fill_the_12_percent_bracket_are_read_at_12_percent():
    # Their next dollar is in the 22% bracket, their last dollar is not.
    rows = valley_plan(rmd_rate=0.22, rmd_income=LOW_TOP)
    assert run("income_valley", rows)["value"] == 0.0
    assert interim.next_rate(rows[-1]) == 0.22 and interim.last_rate(rows[-1]) == 0.12


@pytest.mark.parametrize(("rmd_rate", "valley"), [(0.215, 4.0), (0.2149, 0.0)])
def test_a_valley_year_is_judged_to_the_whole_point(rmd_rate, valley):
    assert run("income_valley", valley_plan(rmd_rate=rmd_rate))["value"] == valley


def test_a_year_lived_on_roth_counts():
    m = run("income_valley", valley_plan(draw="roth"))
    assert (m["present"], m["value"]) == (True, 4.0)


def test_a_year_not_lived_on_savings_does_not_count():
    assert run("income_valley", valley_plan(draw=None))["value"] == 0.0


@pytest.mark.parametrize(("room", "valley"), [(40_000.0, 4.0), (39_000.0, 0.0)])
def test_a_low_year_has_room_under_the_low_step_top(room, valley):
    assert run("income_valley", valley_plan(income=LOW_TOP - room))["value"] == valley


def test_no_rmd_year_gives_no_valley_but_the_rule_applies():
    m = run("income_valley", valley_plan(rmd_at=30))
    assert m is not None and (m["present"], m["value"]) == (False, 0.0)


def test_a_benefit_in_a_later_year_ends_the_window():
    rows = changed(valley_plan(low_years=6), 2, social_security=20_000.0)
    m = run("income_valley", rows)
    assert (m["present"], m["value"]) == (False, 2.0)


# bracket_usage ------------------------------------------------------------------------


def bu_plan(
    crossing: int = 3,
    room_later: bool = True,
    other: float = 500_000.0,
    rmd: float = 0.0,
    beyond: float = 60_000.0,
    over: float = 20_000.0,
    top: float = LOW_TOP,
    n: int = 20,
) -> list[TaxYear]:
    """``crossing`` years whose pre-tax draw (``beyond`` above the RMD) takes taxable
    income ``over`` above ``top``, holding ``other`` in taxable money, then years with
    $30,000 of room under the 12% top, or none."""
    rows = []
    for i in range(n):
        fields: dict = {"taxable_withdrawal": 0.0, "taxable_balance": other, "roth_balance": 0.0}
        if i < crossing:
            fields |= {
                "pretax_withdrawal": beyond + rmd,
                "rmd": rmd,
                "taxable_income": top + over,
                "effective_marginal_rate": 0.22,
            }
        else:
            fields["taxable_income"] = LOW_TOP - (30_000.0 if room_later else 0.0)
        rows.append(year(i, **fields))
    return rows


def test_three_crossing_years_are_a_bracket_usage_weakness():
    m = run("bracket_usage", bu_plan(3))
    assert (m["present"], m["value"], m["unit"]) == (True, 3.0, "years")


def test_two_crossing_years_are_a_bracket_usage_weakness():
    m = run("bracket_usage", bu_plan(2))
    assert (m["present"], m["value"]) == (True, 2.0)


def test_one_crossing_year_is_not():
    m = run("bracket_usage", bu_plan(1))
    assert (m["present"], m["value"]) == (False, 1.0)


def test_a_crossing_with_no_room_in_later_years_does_not_count():
    assert run("bracket_usage", bu_plan(3, room_later=False))["value"] == 0.0


def test_a_crossing_the_taxable_and_roth_money_could_not_cover_does_not_count():
    assert run("bracket_usage", bu_plan(3, other=1_000.0))["value"] == 0.0


def test_income_over_the_top_without_the_extra_draw_is_no_crossing():
    assert run("bracket_usage", bu_plan(3, rmd=100_000.0, beyond=10_000.0))["value"] == 0.0


def test_an_extra_draw_on_top_of_an_rmd_crosses():
    m = run("bracket_usage", bu_plan(3, rmd=100_000.0, beyond=30_000.0))
    assert (m["present"], m["value"]) == (True, 3.0)


@pytest.mark.parametrize(("over", "crossing"), [(5_000.0, 3.0), (4_999.0, 0.0)])
def test_a_crossing_goes_well_over_the_top(over, crossing):
    assert run("bracket_usage", bu_plan(3, over=over))["value"] == crossing


def test_a_draw_that_crosses_the_24_percent_top_counts():
    m = run("bracket_usage", bu_plan(3, top=TOPS_2025[3]))
    assert (m["present"], m["value"]) == (True, 3.0)


def test_the_first_years_opening_money_is_read_from_its_own_flows():
    # Year 0 opens with what it ends with, plus what it drew from taxable and Roth, less
    # what it put in. Year 1 opens with year 0's closing $1,000, too little to cover.
    rows = changed(bu_plan(3), 0, taxable_balance=1_000.0, taxable_withdrawal=30_000.0)
    assert run("bracket_usage", rows)["value"] == 2.0
    deposited = changed(rows, 0, taxable_deposit=15_000.0)
    assert run("bracket_usage", deposited)["value"] == 1.0
    # Money converted to Roth in the year is not money it opened with either.
    rich = changed(bu_plan(3), 0, taxable_balance=1_000.0, roth_balance=30_000.0)
    assert run("bracket_usage", rich)["value"] == 3.0
    converted = changed(rich, 0, roth_conversion=30_000.0)
    assert run("bracket_usage", converted)["value"] == 2.0


# shortfall_risk -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("success", "present", "value"),
    [
        (0.48, False, 0.52),
        (0.479, True, 0.521),
        (0.4799, True, 0.52),
        (0.6431, False, 0.357),
        (1.0, False, 0.0),
        (0.0, True, 1.0),
    ],
)
def test_shortfall_risk_is_one_minus_success(success, present, value):
    # The value is rounded to a tenth of a percent; the verdict reads success itself, so
    # 0.4799 is under the line although its value is 52.0%, as 0.48's is.
    m = run("shortfall_risk", [], {"probability_of_success": success})
    assert (m["present"], m["value"], m["unit"]) == (present, value, "percent")


# rmd_pressure -------------------------------------------------------------------------


def rm_plan(
    today_income: float,
    today_rate: float,
    rmd_rate: float,
    rmd_income: float = LOW_TOP,
    rmd_at: int = 10,
    n: int = 20,
    **fields,
) -> list[TaxYear]:
    """Years that convert at ``today_rate``, then RMD years at ``rmd_rate``."""
    rows = []
    for i in range(n):
        values: dict = {
            "taxable_income": today_income,
            "effective_marginal_rate": today_rate,
            "roth_conversion": 50_000.0,
        }
        if i >= rmd_at:
            values = {
                "taxable_income": rmd_income,
                "effective_marginal_rate": rmd_rate,
                "rmd": 50_000.0,
                "pretax_withdrawal": 50_000.0,
                "social_security": 40_000.0,
            }
        rows.append(year(i, **(values | fields)))
    return rows


def test_12_percent_now_against_a_filled_top_in_the_phase_in_later_is_rmd_pressure():
    m = run("rmd_pressure", rm_plan(30_000.0, 0.12, PHASE_IN))
    assert (m["present"], m["value"], m["unit"]) == (True, 0.102, "points")


def test_a_plan_that_already_fills_the_12_percent_bracket_now_has_little_pressure():
    # Its next converted dollar would cost 22% now, against 22.2% on the RMD years' last.
    m = run("rmd_pressure", rm_plan(LOW_TOP, 0.22, PHASE_IN))
    assert (m["present"], m["value"]) == (False, 0.002)


@pytest.mark.parametrize(
    ("rmd_rate", "present", "value"),
    [(0.215, True, 0.095), (0.2149, False, 0.095), (0.2146, False, 0.095), (0.2144, False, 0.094)],
)
def test_rmd_pressure_is_judged_to_the_whole_point(rmd_rate, present, value):
    # 9.5 points reaches 10. 9.49 does not, although its value is rounded to 9.5 points:
    # the verdict reads the rise itself.
    m = run("rmd_pressure", rm_plan(30_000.0, 0.12, rmd_rate, rmd_income=150_000.0))
    assert (m["present"], m["value"]) == (present, value)


@pytest.mark.parametrize(("rmd_rate", "reaches"), [(0.215, True), (0.2149, False), (0.2146, False)])
def test_income_valley_and_rmd_pressure_draw_the_same_10_point_line(rmd_rate, reaches):
    # The same rise from 12% to the RMD years' rate counts as a valley year's gap
    # exactly when it counts as RMD tax pressure.
    valley = run("income_valley", valley_plan(rmd_rate=rmd_rate))
    pressure = run("rmd_pressure", rm_plan(30_000.0, 0.12, rmd_rate, rmd_income=150_000.0))
    assert (valley["value"] == 4.0, pressure["present"]) == (reaches, reaches)


def test_a_fall_in_the_rate_is_no_pressure():
    m = run("rmd_pressure", rm_plan(150_000.0, 0.22, 0.12, rmd_income=30_000.0))
    assert (m["present"], m["value"]) == (False, 0.0)


def test_no_rmd_year_is_no_pressure_but_the_rule_applies():
    m = run("rmd_pressure", rm_plan(30_000.0, 0.12, 0.22, rmd_at=30))
    assert m is not None and (m["present"], m["value"]) == (False, 0.0)


def test_today_is_the_mean_of_the_first_three_years():
    # A one-off rate in the first year does not decide it alone.
    rows = rm_plan(30_000.0, 0.12, 0.255, rmd_income=150_000.0)
    rows = changed(rows, 0, effective_marginal_rate=0.22)
    m = run("rmd_pressure", rows)
    assert (m["present"], m["value"]) == (True, 0.102)


def test_the_24_percent_and_irmaa_triggers_are_diagnostics_not_verdicts():
    rows = rm_plan(250_000.0, 0.24, 0.24, rmd_income=250_000.0, irmaa_tier=1)
    detail: dict = {}
    m = interim.rmd_pressure(rows, {}, None, interim.T, detail)
    assert (detail["in_24"], detail["irmaa"]) == (True, True)
    assert (m["present"], m["value"]) == (False, 0.0)


# early_access -------------------------------------------------------------------------


def young(n: int = 10, start: int = 55) -> list[TaxYear]:
    return [year(i, ages=(start + i,)) for i in range(n)]


def test_a_young_retiree_with_no_gap_has_none():
    m = run("early_access", young())
    assert (m["present"], m["value"], m["unit"]) == (False, 0.0, "years")


def test_a_penalty_year_is_a_gap():
    m = run("early_access", changed(young(), 1, penalty=1_200.0))
    assert (m["present"], m["value"]) == (True, 1.0)


@pytest.mark.parametrize(("i", "gap"), [(2, 1.0), (4, 1.0), (5, 0.0)], ids=["57", "59", "60"])
def test_an_unfunded_year_is_a_gap_up_to_59(i, gap):
    assert run("early_access", changed(young(), i, funded=False))["value"] == gap


def test_an_unfunded_year_while_a_spouse_is_62_is_not():
    rows = changed([year(i, ages=(58 + i, 62 + i)) for i in range(6)], 0, funded=False)
    assert run("early_access", rows)["value"] == 0.0


def test_after_a_death_only_the_living_count():
    rows = [year(i, ages=(63 if i == 0 else None, 56 + i)) for i in range(6)]
    assert run("early_access", changed(rows, 2, funded=False))["value"] == 1.0


# ss_bridge ----------------------------------------------------------------------------


def bridge_facts(savings: float | None = 1_000_000.0) -> Facts:
    """The plan facts of a retiree with ``savings`` at the start."""
    return Facts(
        birth_years=(1964,),
        claim_ages=(62.0,),
        pia_monthly=(2_500.0,),
        start_savings=savings,
    )


def claim(at: int, amount: float = 30_000.0, paid: float = 1.0):
    """Social Security by plan year: ``amount`` a year from plan year ``at``, of which
    ``paid`` is paid in that year (less than all of it for a claim after January)."""
    return lambda i: 0.0 if i < at else amount * paid if i == at else amount


def bridge_plan(benefit=None, n: int = 30, couple: bool = False, **fields) -> list[TaxYear]:
    """``n`` years of $80,000 of need, with ``benefit(i)`` of Social Security in year
    ``i``; by default a single claiming at the start of plan year 5."""
    benefit = benefit or claim(5)
    return [
        year(
            i,
            social_security=benefit(i),
            ages=(62 + i, 60 + i) if couple else (60 + i,),
            **fields,
        )
        for i in range(n)
    ]


def bridge(rows, success: float = 0.4, savings: float = 1_000_000.0, t: Thresholds = interim.T):
    """The bridge's measure and detail on ``rows``, at ``success`` and ``savings``."""
    detail: dict = {}
    metrics = {"probability_of_success": success}
    m = interim.ss_bridge(rows, metrics, bridge_facts(savings), t, detail)
    return m, detail


def test_a_single_claiming_in_year_5_draws_five_years_of_spending():
    m, d = bridge(bridge_plan())
    assert (m["present"], m["value"], m["unit"], m["better"]) == (True, 0.4, "percent", "lower")
    assert (d["years"], d["first"], d["end"], d["drawn"]) == (5.0, 5, 5, 400_000.0)
    assert (d["savings"], d["success"]) == (1_000_000.0, 0.4)
    assert set(d) == {"years", "first", "end", "drawn", "savings", "success"}


def test_a_claim_in_february_counts_the_claim_year_by_the_part_not_paid():
    # Eleven months of $30,000 are paid in year 5, so it counts 1/12 of its $52,500 gap.
    m, d = bridge(bridge_plan(claim(5, paid=11 / 12)))
    assert d["drawn"] == pytest.approx(400_000.0 + 52_500.0 / 12)
    assert d["years"] == pytest.approx(5 + 1 / 12)
    assert (m["value"], d["first"], d["end"]) == (0.404, 5, 6)


def test_a_later_claim_never_lowers_the_bridge_and_a_month_moves_it_little():
    shares = []
    for month in range(121):
        at, late = divmod(month, 12)
        _, d = bridge(bridge_plan(claim(1 + at, paid=1 - late / 12)))
        shares.append(d["drawn"] / d["savings"])
    steps = [b - a for a, b in pairwise(shares)]
    assert min(steps) >= 0.0
    assert max(steps) <= 0.009


def test_a_couples_year_with_one_benefit_counts_by_the_part_still_to_come():
    # Nothing for two years, then $30,000 of the couple's $50,000 for three:
    # 2 x $80,000 + 3 x $50,000 x 0.4.
    rows = bridge_plan(lambda i: 0.0 if i < 2 else 30_000.0 if i < 5 else 50_000.0, couple=True)
    m, d = bridge(rows)
    assert d["drawn"] == pytest.approx(220_000.0)
    assert (m["value"], d["first"], d["end"]) == (0.22, 2, 5)


def test_a_spouse_who_claimed_before_the_plan_leaves_the_others_bridge():
    # 4 x ($80,000 - $20,000) x 0.6
    rows = bridge_plan(lambda i: 20_000.0 if i < 4 else 50_000.0, couple=True)
    m, d = bridge(rows)
    assert m is not None
    assert (m["value"], d["first"], d["end"]) == (0.144, 0, 4)


def test_a_tiny_second_benefit_barely_moves_the_bridge():
    one = bridge_plan(lambda i: 0.0 if i < 8 else 30_000.0, couple=True)
    tiny = bridge_plan(lambda i: 0.0 if i < 8 else 30_000.0 if i < 16 else 30_012.0, couple=True)
    (a, before), (b, after) = bridge(one), bridge(tiny)
    assert (before["end"], after["end"]) == (8, 16)
    assert 0.0 < after["drawn"] - before["drawn"] < 0.001 * 1_000_000.0
    assert a["value"] == b["value"] == 0.64


def test_other_income_lowers_what_savings_carry():
    m, _ = bridge(bridge_plan(other_income=20_000.0))
    assert m["value"] == 0.3


def test_a_year_whose_other_income_covers_the_need_carries_nothing():
    m, d = bridge(bridge_plan(other_income=100_000.0))
    assert (m["present"], m["value"], d["drawn"]) == (False, 0.0, 0.0)


def test_the_base_medicare_premium_counts_and_the_irmaa_surcharge_does_not():
    _, d = bridge(bridge_plan(medicare_premiums=2_500.0, irmaa_surcharge=1_000.0))
    assert d["drawn"] == pytest.approx(5 * 81_500.0)


def test_a_death_in_the_bridge_leaves_the_survivors_benefit_as_the_full_one():
    rows = [
        year(i, social_security=claim(5)(i), ages=(62 + i, 60 + i if i < 3 else None))
        for i in range(30)
    ]
    m, d = bridge(rows)
    assert (m["value"], d["end"]) == (0.4, 5)


def test_a_smaller_survivors_benefit_after_the_claims_does_not_reopen_the_bridge():
    rows = [
        year(
            i,
            social_security=0.0 if i < 4 else 50_000.0 if i < 15 else 30_000.0,
            ages=(62 + i, 60 + i if i < 15 else None),
        )
        for i in range(30)
    ]
    m, d = bridge(rows)
    assert (m["value"], d["end"]) == (0.32, 4)


def test_a_survivors_benefit_below_the_couples_leaves_the_couples_as_the_full_one():
    # One spouse claims in year 2, the other in year 5, and one dies after year 14. The
    # couple's $50,000 stays the full benefit: 2 x $80,000 + 3 x $50,000 x 0.4.
    def benefit(i: int) -> float:
        return 0.0 if i < 2 else 30_000.0 if i < 5 else 50_000.0 if i < 15 else 30_000.0

    rows = [
        year(i, social_security=benefit(i), ages=(62 + i, 60 + i if i < 15 else None))
        for i in range(30)
    ]
    m, d = bridge(rows)
    assert (m["value"], d["first"], d["end"]) == (0.22, 2, 5)


@pytest.mark.parametrize("amount", [0.75, 1.0, 1.5])
def test_a_year_with_no_benefit_is_never_at_the_full_benefit_however_small(amount):
    m, d = bridge(bridge_plan(lambda i: 0.0 if i < 5 else amount))
    assert (m["value"], d["first"], d["end"]) == (0.4, 5, 5)


def test_a_short_plan_is_measured_at_the_need_it_can_fund():
    m, _ = bridge(bridge_plan(need=60_000.0, spending=60_000.0))
    assert m["value"] == 0.3


@pytest.mark.parametrize(("first", "measured"), [(29_999.0, False), (29_998.0, True)])
def test_a_benefit_within_a_dollar_of_the_highest_is_the_full_benefit(first, measured):
    rows = bridge_plan(lambda i: first if i == 0 else 30_000.0)
    assert (bridge(rows)[0] is not None) is measured


def test_the_share_line_is_judged_from_both_sides():
    at = dataclasses.replace(interim.T, br_share=0.4)
    assert bridge(bridge_plan(), t=at)[0]["present"] is True
    assert bridge(bridge_plan(), savings=1_000_100.0, t=at)[0]["present"] is False
    # A share a hair under the line, within the float slack, is on it.
    assert bridge(bridge_plan(), savings=1_000_000.001, t=at)[0]["present"] is True


def test_the_share_line_is_a_fifth_of_the_savings_at_the_start():
    # The plan draws $400,000: a fifth of $2,000,000, and just under a fifth of $2,000,200.
    assert bridge(bridge_plan(), savings=2_000_000.0)[0]["present"] is True
    assert bridge(bridge_plan(), savings=2_000_200.0)[0]["present"] is False


def test_the_success_line_is_shortfall_risks_and_moves_only_the_verdict():
    line = interim.T.sr_success
    below, at = bridge(bridge_plan(), success=line - 0.001), bridge(bridge_plan(), success=line)
    assert (below[0]["present"], at[0]["present"]) == (True, False)
    assert below[0]["value"] == at[0]["value"]


@pytest.mark.parametrize("success", [0.0, 0.3, 0.479, 0.48, 0.4800004, 0.9, 1.0])
@pytest.mark.parametrize("claim_year", [1, 2, 3, 5, 9])
def test_the_bridge_is_present_only_beside_shortfall_risk(claim_year, success):
    rows = bridge_plan(claim(claim_year))
    metrics = {"probability_of_success": success}
    m = run("ss_bridge", rows, metrics, bridge_facts())
    risk = run("shortfall_risk", rows, metrics)
    assert m["present"] is (m["value"] >= interim.T.br_share and risk["present"])


NO_FACTS = "no plan facts"
AT_RISK = {"probability_of_success": 0.4}
BRIDGE_NONE = {
    "no-rows": ([], 1_000_000.0, AT_RISK),
    "no-plan-facts": (bridge_plan(), NO_FACTS, AT_RISK),
    "savings-unknown": (bridge_plan(), None, AT_RISK),
    "no-savings": (bridge_plan(), 0.0, AT_RISK),
    "half-a-cent-of-savings": (bridge_plan(), 0.005, AT_RISK),
    "savings-not-a-number": (bridge_plan(), math.nan, AT_RISK),
    "infinite-savings": (bridge_plan(), math.inf, AT_RISK),
    "no-benefit-in-any-year": (bridge_plan(lambda i: 0.0), 1_000_000.0, AT_RISK),
    "the-full-benefit-in-the-first-year": (bridge_plan(lambda i: 30_000.0), 1_000_000.0, AT_RISK),
    "no-metrics": (bridge_plan(), 1_000_000.0, None),
    "no-success": (bridge_plan(), 1_000_000.0, {}),
    "a-success-of-none": (bridge_plan(), 1_000_000.0, {"probability_of_success": None}),
}


@pytest.mark.parametrize(("rows", "savings", "metrics"), BRIDGE_NONE.values(), ids=BRIDGE_NONE)
def test_the_bridge_is_none_only_on_plan_facts(rows, savings, metrics):
    facts = None if savings == NO_FACTS else bridge_facts(savings)
    assert interim.ss_bridge(rows, metrics, facts) is None


def test_no_strategy_changes_the_bridges_value_or_window():
    # The need, Social Security, other income and the base premium are plan facts.
    rng = random.Random(11)
    benefit = lambda i: 0.0 if i < 3 else 20_000.0 if i < 6 else 45_000.0  # noqa: E731
    rows = bridge_plan(benefit, couple=True, medicare_premiums=3_000.0)
    m, before = bridge(rows)
    for _ in range(20):
        other, after = bridge(strategy_shuffle(rows, rng), success=rng.random())
        assert other["value"] == m["value"]
        assert {k: v for k, v in after.items() if k != "success"} == {
            k: v for k, v in before.items() if k != "success"
        }


def test_every_text_is_words_with_no_figure_or_line():
    texts = [*interim.MEANINGS.values(), interim.BRIDGE_SAME, interim.BRIDGE_TURNED]
    texts += [interim.ANNUITY, interim.EARLIER, interim.EARLIER_CONVERSIONS, interim.MORE_WORK]
    texts += [phrase for group in interim.BRIDGE_REQUIRES for phrase in group]
    words = interim.SIDE_WORDS.values()
    texts += [interim.SIDES_TEXT.format(first=a, later=b) for a in words for b in words]
    texts += [interim.SIDES_ONE_PLAN.format(first=a, plan=p) for a in words for p in PLANS]
    assert set(interim.MEANINGS) == set(interim.LABELS)
    for text in texts:
        lower = text.lower()
        assert not any(ch.isdigit() for ch in text), text
        assert not any(term in lower for term in PROTECTED_TERMS), text
        assert not any(word in lower for word in BANNED_WORDS), text
    assert interim.MEANINGS["ss_bridge"].count("{value}") == 1
    assert all("{value}" not in m for w, m in interim.MEANINGS.items() if w != "ss_bridge")
    assert interim.BRIDGE_TURNED.count("{status}") == 2
    assert "smaller benefit" in interim.EARLIER  # an earlier claim carries its cost
    assert not hasattr(interim, "OPTIONS")


@pytest.mark.parametrize(
    ("born", "age"),
    [
        (1937, 65.0),
        (1938, 65 + 2 / 12),
        (1943, 66.0),
        (1954, 66.0),
        (1955, 66 + 2 / 12),
        (1959, 66 + 10 / 12),
        (1960, 67.0),
        (1975, 67.0),
    ],
)
def test_full_retirement_age_follows_the_laws_table(born, age):
    assert interim.full_retirement_age(born) == pytest.approx(age)


def _people(*people) -> Facts:
    """Facts for ``(birth year, claim age, monthly benefit)`` per person."""
    return Facts(
        birth_years=tuple(p[0] for p in people),
        claim_ages=tuple(float(p[1]) for p in people),
        pia_monthly=tuple(float(p[2]) for p in people),
        start_savings=1_000_000.0,
    )


@pytest.mark.parametrize(
    ("people", "expected"),
    [
        (((1964, 67, 2_500),), (True, "")),
        (((1964, 70, 2_500),), (True, "")),
        (((1950, 70, 2_500),), (False, "every claim already made")),
        (((1964, 62, 2_500),), (False, "every claim still to come is at the earliest age")),
        (
            ((1964, 65, 2_500),),
            (False, "every claim still to come is already before full retirement age"),
        ),
        # A couple: one claim still to come at full retirement age keeps the option.
        (((1958, 62, 2_000), (1964, 67, 2_500)), (True, "")),
        # A spouse with no benefit of their own is not a claimant.
        (
            ((1964, 62, 2_500), (1966, 70, 0)),
            (False, "every claim still to come is at the earliest age"),
        ),
    ],
)
def test_an_earlier_claim_is_an_option_only_where_a_claim_to_come_is_not_early(people, expected):
    assert interim.earlier_claim(_people(*people), 2026) == expected


def _bridge_text(rows, subject_name: str, claim_age: int = 67):
    body = owl_body(social_security_ages=[claim_age])
    simulation = SimulateResult(
        plan_id="p", strategy_id=None, metrics={"probability_of_success": 0.4}, yearly=tuple(rows)
    )
    document = PlanDocument(plan_id="p", schema_version="owl-case-1", body=body)
    who = PlanSubject(subject=subject_name, plan=document, solution=None, simulation=simulation)
    found = {m.weakness_id: m for m in interim_weaknesses().evaluate(who)}
    return found["ss_bridge"].text


def test_the_earlier_claim_names_the_conversions_only_where_the_optimized_plan_makes_them():
    early = changed(bridge_plan(), 2, roth_conversion=20_000.0)  # before benefits are paid
    late = changed(bridge_plan(), 7, roth_conversion=20_000.0)  # after
    said = {
        (name, who): {o.option_id: o.text for o in _bridge_text(rows, who).options}
        for name, rows in (("early", early), ("late", late))
        for who in ("base", "optimized")
    }
    assert said[("early", "optimized")]["earlier_claim"] == (
        interim.EARLIER + interim.EARLIER_CONVERSIONS
    )
    for key in (("early", "base"), ("late", "base"), ("late", "optimized")):
        assert said[key]["earlier_claim"] == interim.EARLIER, key
    assert all(
        list(options) == ["annuity", "earlier_claim", "more_work"] for options in said.values()
    )


def test_the_bridge_logs_the_option_it_leaves_out_and_never_shows_it():
    text = _bridge_text(bridge_plan(), "optimized", claim_age=62)
    assert [o.option_id for o in text.options] == ["annuity", "more_work"]
    assert [(d.option_id, d.reason) for d in text.dropped_options] == [
        ("earlier_claim", "every claim still to come is at the earliest age")
    ]
    assert (text.same, text.turned, text.requires) == (
        interim.BRIDGE_SAME,
        interim.BRIDGE_TURNED,
        interim.BRIDGE_REQUIRES,
    )


# the plan facts ------------------------------------------------------------------------


def owl_body(**fixed) -> dict:
    """A single's Owl case: born 1964, claiming at 62, with $1,180,000 of savings in
    $k (as the demo client holds them, with no HSA list)."""
    return {
        "case": {
            "basic_info": {"date_of_birth": ["1964-03-15"]},
            "savings_assets": {
                "taxable_savings_balances": [150],
                "tax_deferred_savings_balances": [900],
                "tax_free_savings_balances": [130],
            },
            "fixed_income": {
                "social_security_ages": [62],
                "social_security_pia_amounts": [2500],
            }
            | fixed,
        }
    }


def test_plan_facts_read_an_owl_case():
    assert interim.plan_facts("owl-case-1", owl_body()) == Facts(
        birth_years=(1964,),
        claim_ages=(62.0,),
        pia_monthly=(2_500.0,),
        start_savings=1_180_000.0,
    )


MISSING = "missing"
TAXABLE = "taxable_savings_balances"


@pytest.mark.parametrize(
    ("change", "savings"),
    [
        ({"hsa_savings_balances": [20.5]}, 1_200_500.0),
        ({"hsa_savings_balances": None}, 1_180_000.0),
        ({TAXABLE: [150, 50.25]}, 1_230_250.0),
        ({"spousal_surplus_deposit_fraction": 0.5}, 1_180_000.0),
        ({TAXABLE: []}, 1_030_000.0),
        (MISSING, None),
        ([], None),
        ({TAXABLE: 150}, None),
        ({TAXABLE: [math.nan]}, None),
        ({TAXABLE: [math.inf]}, None),
        ({TAXABLE: [True]}, None),
        ({TAXABLE: ["150"]}, None),
    ],
    ids=[
        "an-hsa-list",
        "no-hsa-list-counts-as-none",
        "two-people",
        "a-key-that-is-not-a-balance",
        "an-empty-list",
        "savings-missing",
        "savings-not-a-mapping",
        "a-list-that-is-not-a-list",
        "a-balance-that-is-nan",
        "a-balance-that-is-infinite",
        "a-balance-that-is-a-bool",
        "a-balance-that-is-not-a-number",
    ],
)
def test_plan_facts_read_the_savings_at_the_start_in_thousands(change, savings):
    # A malformed balance leaves the savings unknown, not the other facts.
    body = owl_body()
    case = body["case"]
    if change == MISSING:
        del case["savings_assets"]
    elif isinstance(change, dict):
        case["savings_assets"] |= change
    else:
        case["savings_assets"] = change
    facts = interim.plan_facts("owl-case-1", body)
    assert facts is not None and facts.claim_ages == (62.0,)
    assert facts.start_savings == savings


@pytest.mark.parametrize(
    ("schema", "body"),
    [
        ("scaffold-demo-0", owl_body()),
        ("owl-case-1", {}),
        ("owl-case-1", {"case": []}),
        ("owl-case-1", {"case": {"basic_info": {"date_of_birth": ["1964-03-15"]}}}),
        ("owl-case-1", owl_body(social_security_ages=[62, 67])),
        ("owl-case-1", owl_body(social_security_ages=[], social_security_pia_amounts=[])),
        ("owl-case-1", owl_body(social_security_ages=["sixty"])),
        ("owl-case-1", owl_body(social_security_pia_amounts=[math.nan])),
        ("owl-case-1", {"case": {**owl_body()["case"], "basic_info": {"date_of_birth": [None]}}}),
    ],
    ids=[
        "another-schema",
        "no-case",
        "case-not-a-mapping",
        "a-missing-key",
        "lengths-that-differ",
        "empty",
        "an-age-that-is-not-a-number",
        "a-benefit-that-is-not-finite",
        "a-birth-date-that-is-not-a-date",
    ],
)
def test_plan_facts_are_none_for_anything_else(schema, body):
    assert interim.plan_facts(schema, body) is None


# the library behind the contract -------------------------------------------------------


def subject(rows, success: float = 0.7, schema: str = "owl-case-1", body=None) -> PlanSubject:
    simulation = SimulateResult(
        plan_id="p",
        strategy_id=None,
        metrics={"probability_of_success": success},
        yearly=tuple(rows),
    )
    document = PlanDocument(
        plan_id="p", schema_version=schema, body=owl_body() if body is None else body
    )
    return PlanSubject(subject="base", plan=document, solution=None, simulation=simulation)


# Plans that between them make every rule present, absent and None.
SAMPLES = {
    "valley": valley_plan(),
    "short-valley": valley_plan(low_years=2),
    "crossings": bu_plan(3),
    "one-crossing": bu_plan(1),
    "rmd-pressure": rm_plan(30_000.0, 0.12, PHASE_IN),
    "filled-now": rm_plan(LOW_TOP, 0.22, PHASE_IN),
    "young": changed(young(), 1, penalty=1_200.0),
    "young-no-gap": young(),
    "bridge": bridge_plan(),
    "no-pre-tax": plan(tax_deferred_balance=0.0),
}


def test_the_library_is_the_six_rules_in_order():
    library = interim_weaknesses()
    assert library.version == INTERIM_LIBRARY_VERSION == "interim-0.4"
    assert [r.weakness_id for r in library.rules] == list(RULE_IDS)
    assert [r.label for r in library.rules] == [
        "Income valley",
        "Tax bracket usage",
        "Shortfall risk",
        "RMD tax pressure",
        "Early retirement income gap",
        "Bridge to Social Security",
    ]


@pytest.mark.parametrize("rows", SAMPLES.values(), ids=SAMPLES)
@pytest.mark.parametrize("success", [0.3, 0.9])
def test_every_measure_has_the_contracts_shape_and_its_verdict_follows_its_value(rows, success):
    # The samples sit away from every line, where rounding the value cannot move the
    # verdict (a verdict is judged before the rounding).
    library = interim_weaknesses()
    for m in library.evaluate(subject(rows, success)):
        assert isinstance(m, WeaknessMeasure)
        assert (m.better, m.rule_version) == ("lower", INTERIM_LIBRARY_VERSION)
        # Each measure says what its value means, in the library's words.
        assert m.text is not None and m.text.meaning == interim.MEANINGS[m.weakness_id]
        assert bool(m.text.options) is (m.weakness_id == "ss_bridge")
        assert m.unit in UNITS and m.unit == interim.UNITS[m.weakness_id]
        assert m.value >= 0 and math.copysign(1.0, m.value) == 1.0  # no -0.0
        assert m.value == round(m.value, interim.DIGITS[m.weakness_id])
        t = interim.T
        line = {
            "income_valley": m.value >= t.iv_years,
            "bracket_usage": m.value >= t.bu_years,
            "shortfall_risk": 1 - m.value < t.sr_success - 1e-9,
            "rmd_pressure": interim.reaches_points(m.value, t.rm_points),
            "early_access": m.value >= t.ea_years,
            # the bridge also needs the plan's shortfall risk
            "ss_bridge": m.value >= t.br_share and success < t.sr_success,
        }
        assert m.present is line[m.weakness_id], m


def test_the_samples_make_every_rule_present_absent_and_none():
    library = interim_weaknesses()
    seen = {wid: set() for wid in RULE_IDS}
    for rows in SAMPLES.values():
        for success in (0.3, 0.9):
            found = {m.weakness_id: m for m in library.evaluate(subject(rows, success))}
            for wid in RULE_IDS:
                m = found.get(wid)
                seen[wid].add("none" if m is None else "present" if m.present else "absent")
    seen["shortfall_risk"].add("none")  # None only without the metric (tested above)
    no_facts = library.evaluate(subject(SAMPLES["bridge"], body={}))
    if "ss_bridge" not in {m.weakness_id for m in no_facts}:
        seen["ss_bridge"].add("none")
    assert all(kinds == {"present", "absent", "none"} for kinds in seen.values()), seen


# The verdict lines: moving one moves `present` and never `value`.
LINES = {
    "iv_years": 1,
    "bu_years": 1,
    "sr_success": 0.95,
    "rm_points": 20,
    "ea_years": 2,
    "br_share": 0.9,
}


@pytest.mark.parametrize("name", LINES)
def test_no_threshold_appears_in_a_measure(name):
    moved = dataclasses.replace(interim.T, **{name: LINES[name]})
    flipped = 0
    for rows in SAMPLES.values():
        for success in (0.3, 0.9):
            for wid in RULE_IDS:
                metrics = {"probability_of_success": success}
                facts = interim.plan_facts("owl-case-1", owl_body())
                before = interim.RULES[wid](rows, metrics, facts, interim.T)
                after = interim.RULES[wid](rows, metrics, facts, moved)
                assert (before is None) == (after is None)
                if before is None:
                    continue
                assert {k: v for k, v in before.items() if k != "present"} == {
                    k: v for k, v in after.items() if k != "present"
                }
                # The rule gives every field but the text, which the library adds.
                assert set(before) == set(WeaknessMeasure.model_fields) - {"text"}
                flipped += before["present"] != after["present"]
    assert flipped, f"moving {name} changed no verdict"


def test_labels_hold_no_figure_and_no_protected_term():
    for rule in interim_weaknesses().rules:
        assert not any(ch.isdigit() for ch in rule.label)
        assert not any(term in rule.label.lower() for term in PROTECTED_TERMS)


def test_the_five_rules_on_rows_do_not_read_the_plan_body():
    library = interim_weaknesses()
    for rows in SAMPLES.values():
        owl = {m.weakness_id: m for m in library.evaluate(subject(rows))}
        for other in (subject(rows, body={}), subject(rows, schema="scaffold-demo-0")):
            blind = {m.weakness_id: m for m in library.evaluate(other)}
            assert "ss_bridge" not in blind
            assert {k: v for k, v in owl.items() if k != "ss_bridge"} == blind


def test_the_same_subject_gives_the_same_measures():
    for rows in SAMPLES.values():
        s = subject(rows)
        assert interim_weaknesses().evaluate(s) == interim_weaknesses().evaluate(s)


def strategy_shuffle(rows: list[TaxYear], rng: random.Random) -> list[TaxYear]:
    """Another strategy for the same plan: new draws, conversions, deposits, balances,
    rates, taxable income, RMDs after the first year, penalties, funded years and IRMAA
    surcharges (the premiums move with them). What no strategy changes stays: the years
    and ages, the need, Social Security, other income, the base Medicare premium, the
    brackets, the first year's RMD, and its pre-tax money (its closing balance plus what
    left it)."""
    out = []
    for i, r in enumerate(rows):
        money = lambda: rng.choice([0.0, rng.uniform(0, 200_000)])  # noqa: E731
        surcharge = rng.choice([0.0, rng.uniform(0, 5_000)])
        fields = {
            "taxable_withdrawal": money(),
            "roth_withdrawal": money(),
            "taxable_deposit": money(),
            "taxable_balance": money(),
            "roth_balance": money(),
            "taxable_income": money(),
            "effective_marginal_rate": rng.uniform(0, 0.45),
            "state_marginal_rate": rng.uniform(0, 0.1),
            "penalty": rng.choice([0.0, 500.0]),
            "funded": rng.random() < 0.7,
            "irmaa_tier": rng.choice([0, 0, 2]),
            "irmaa_surcharge": surcharge,
            "medicare_premiums": r.medicare_premiums - r.irmaa_surcharge + surcharge,
        }
        if i == 0:
            start = r.tax_deferred_balance + r.pretax_withdrawal + r.roth_conversion
            drawn = rng.uniform(0, 1) * start
            converted = rng.uniform(0, 1) * (start - drawn)
            # The first year's RMD is set by the balance before the plan.
            fields |= {
                "pretax_withdrawal": max(drawn, r.rmd),
                "roth_conversion": converted,
                "tax_deferred_balance": max(0.0, start - max(drawn, r.rmd) - converted),
            }
        else:
            rmd = rng.choice([0.0, rng.uniform(0, 60_000)])
            fields |= {
                "rmd": rmd,
                "pretax_withdrawal": rmd + money(),
                "roth_conversion": money(),
                "tax_deferred_balance": money(),
            }
        out.append(r.model_copy(update=fields))
    return out


def test_whether_a_rule_applies_does_not_depend_on_the_strategy():
    rng = random.Random(4)
    facts = interim.plan_facts("owl-case-1", owl_body())
    for name, rows in SAMPLES.items():
        for _ in range(40):
            other = strategy_shuffle(rows, rng)
            for wid in RULE_IDS:
                metrics = {"probability_of_success": rng.random()}
                applies = run(wid, rows, {"probability_of_success": 0.5}, facts) is not None
                assert (run(wid, other, metrics, facts) is not None) == applies, (name, wid)


# selecting it ----------------------------------------------------------------------------


def test_interim_is_a_built_in_library_and_the_default_stays_stub():
    assert Settings.from_env({}).weaknesses == "stub"
    assert build_weaknesses(Settings()).version == "stub-0.1"
    chosen = Settings.from_env({"ANALYST_AGENT_WEAKNESSES": "interim"})
    library = build_weaknesses(chosen)
    assert library.version == INTERIM_LIBRARY_VERSION
    assert [r.weakness_id for r in library.rules] == list(RULE_IDS)
    assert Analyst(build_deps(chosen)).manifest.weaknesses == INTERIM_LIBRARY_VERSION


def test_on_the_stub_engine_only_shortfall_risk_applies():
    # The stub reports no yearly rows and its plans are not Owl cases: five rules are
    # None, and shortfall risk is measured on the stub's figures.
    deps = build_deps(Settings(weaknesses="interim"), log=MemoryLog())
    response = Analyst(deps).run(job_loss_at_58())
    assert response.status == "answered"
    evaluations = [r.body for r in deps.log.of("weakness_evaluation")]
    assert [e["subject"] for e in evaluations] == ["base", "optimized"]
    measured = [
        [(m["weakness_id"], m["present"], m["value"]) for m in e["measures"]] for e in evaluations
    ]
    assert measured == [[("shortfall_risk", False, 0.39)], [("shortfall_risk", False, 0.26)]]
    assert [(w.weakness_id, w.status) for w in response.comparison.weaknesses] == [
        ("shortfall_risk", "absent")
    ]


# placement among the cashflow phases (interim-0.4) ------------------------------------

from analyst_agent.phases import Side  # noqa: E402
from analyst_agent.phases import build as build_phases  # noqa: E402
from analyst_agent.weaknesses import WeaknessLibrary, WeaknessLibraryError  # noqa: E402
from analyst_agent.weaknesses.base import check_part  # noqa: E402

PLACED = ("income_valley", "bracket_usage", "rmd_pressure")
DETAIL_KEYS = {
    "income_valley": {"window", "low_years", "rmd_rate", "rmd_years", "gaps"},
    "bracket_usage": {"crossing_checks"},
    "rmd_pressure": {"rmd_years", "today", "jump", "in_24", "irmaa"},
}


def as_optimized(rows, success: float = 0.7) -> PlanSubject:
    return subject(rows, success).model_copy(update={"subject": "optimized"})


def phases_of(rows_b, rows_o):
    return build_phases(Side("r1", rows_b), Side("r3", rows_o), 80_000.0)


def placements(rows_b, rows_o, library=None):
    phase_set = phases_of(rows_b, rows_o)
    library = library or interim_weaknesses()
    found = library.place(
        subject(rows_b), as_optimized(rows_o), phase_set.phases, phase_set.changes
    )
    return phase_set, {p.weakness_id: p for p in found}


def acts(placement) -> list[tuple[str, str]]:
    return [(p.phase_id, p.role) for p in placement.acts_in]


def test_income_valley_is_placed_in_each_phase_holding_a_year_counted_on_either_plan():
    valley, none = valley_plan(low_years=4), valley_plan(low_years=0)
    phase_set, found = placements(valley, none)
    assert [(p.phase_id, p.first_plan_year, p.years) for p in phase_set.phases] == [
        ("pre_ss", 0, 8),
        ("early_rmd", 8, 2),
        ("last_ten", 10, 10),
    ]
    assert acts(found["income_valley"]) == [("pre_ss", "counted")]
    assert acts(placements(none, valley)[1]["income_valley"]) == [("pre_ss", "counted")]
    # With no year counted on either plan it is placed nowhere.
    assert acts(placements(none, none)[1]["income_valley"]) == []


def _crossing(rows, i):
    """Row ``i`` made a crossing year as `bu_plan` makes them."""
    return changed(
        rows,
        i,
        pretax_withdrawal=60_000.0,
        taxable_income=LOW_TOP + 20_000.0,
        effective_marginal_rate=0.22,
    )


def test_tax_bracket_usage_is_placed_by_its_crossing_years_on_either_plan():
    late = _crossing(_crossing(bu_plan(0), 10), 11)
    assert run("bracket_usage", late)["value"] == 2.0
    phase_set, found = placements(bu_plan(3), late)
    assert [p.phase_id for p in phase_set.phases] == ["pre_ss", "last_ten"]
    assert acts(found["bracket_usage"]) == [("pre_ss", "counted"), ("last_ten", "counted")]


def test_rmd_pressure_is_placed_by_the_first_years_and_the_first_rmd_years_with_its_sides():
    base = rm_plan(30_000.0, 0.12, PHASE_IN, n=30)
    # Converting more now raises the first years' rate; the RMD years are the same.
    higher_now = rm_plan(60_000.0, 0.22, PHASE_IN, n=30)
    phase_set, found = placements(base, higher_now)
    assert [p.phase_id for p in phase_set.phases] == ["pre_ss", "early_rmd", "last_ten"]
    placement = found["rmd_pressure"]
    assert acts(placement) == [
        ("pre_ss", "first_years"),
        ("pre_ss", "before_rmd"),
        ("early_rmd", "rmd_years"),
    ]
    assert [(s.side, s.moved) for s in placement.sides] == [
        ("first_years", "higher"),
        ("rmd_years", "same"),
    ]
    assert placement.sides_text == (
        "Against the base plan, the optimized plan's tax on one more dollar in the plan's "
        "first years is higher, and its tax on the last dollar of the first RMD years is "
        "about the same."
    )
    # RMD years at a lower rate, the first years the same.
    lower_later = rm_plan(30_000.0, 0.12, 0.12, rmd_income=50_000.0, n=30)
    placement = placements(base, lower_later)[1]["rmd_pressure"]
    assert [(s.side, s.moved) for s in placement.sides] == [
        ("first_years", "same"),
        ("rmd_years", "lower"),
    ]
    assert placement.sides_text.endswith(
        "is about the same, and its tax on the last dollar of the first RMD years is lower."
    )


def test_rmd_pressure_with_rmd_years_on_one_plan_only_says_so():
    base = rm_plan(30_000.0, 0.12, PHASE_IN, n=30)
    # The optimized plan's pre-tax account is empty before the RMD years.
    emptied = [
        r.model_copy(update={"rmd": 0.0, "pretax_withdrawal": 0.0}) if r.plan_year >= 10 else r
        for r in base
    ]
    placement = placements(base, emptied)[1]["rmd_pressure"]
    assert acts(placement)[-1] == ("early_rmd", "rmd_years")
    assert [(s.side, s.moved) for s in placement.sides] == [("first_years", "same")]
    assert placement.sides_text.endswith("and only the base plan has RMD years.")


def _pairs():
    """Pairs of plans that between them place every weakness the library places."""
    base = rm_plan(30_000.0, 0.12, PHASE_IN, n=30)
    return [
        (valley_plan(low_years=4), valley_plan(low_years=0)),
        (bu_plan(3), _crossing(_crossing(bu_plan(0), 10), 11)),
        (base, rm_plan(60_000.0, 0.22, PHASE_IN, n=30)),
        (base, rm_plan(30_000.0, 0.12, 0.12, rmd_income=50_000.0, n=30)),
    ]


def _numbers(value) -> list:
    if isinstance(value, bool):
        return []
    if isinstance(value, int | float):
        return [value]
    if isinstance(value, dict):
        return [n for v in value.values() for n in _numbers(v)]
    if isinstance(value, list | tuple):
        return [n for v in value for n in _numbers(v)]
    return []


def test_a_placement_holds_no_year_and_no_number():
    seen = set()
    for rows_b, rows_o in _pairs():
        for placement in placements(rows_b, rows_o)[1].values():
            seen.add(placement.weakness_id)
            assert _numbers(placement.model_dump()) == []
            dumped = placement.model_dump_json()
            assert not any(ch.isdigit() for ch in dumped), dumped
    assert seen == set(PLACED)


def test_the_library_places_only_the_three_rules_that_act_in_phases():
    for rows_b, rows_o in _pairs():
        assert set(placements(rows_b, rows_o)[1]) <= set(PLACED)
    for rows in SAMPLES.values():
        assert set(placements(rows, rows)[1]) <= set(PLACED)
    # A rule that is None on the plans is placed nowhere.
    none = plan(tax_deferred_balance=0.0)
    assert placements(none, none)[1] == {}


@pytest.mark.parametrize("rows", SAMPLES.values(), ids=SAMPLES)
def test_the_rules_detail_holds_no_list_of_counted_years(rows):
    for wid, keys in DETAIL_KEYS.items():
        detail: dict = {}
        found = interim.RULES[wid](rows, {"probability_of_success": 0.7}, None, interim.T, detail)
        if found is None:
            continue
        assert set(detail) == keys, wid
        for value in detail.values():
            if isinstance(value, list | tuple) and value:
                assert not all(isinstance(x, int) for x in value), (wid, value)


def test_the_years_placed_are_the_years_each_rule_counts():
    rng = random.Random(7)
    plans = [*SAMPLES.values(), *(strategy_shuffle(valley_plan(), rng) for _ in range(40))]
    plans += [strategy_shuffle(bu_plan(3), rng) for _ in range(40)]
    for rows in plans:
        for wid, counted in [
            ("income_valley", interim._valley_years),
            ("bracket_usage", interim._crossing_years),
        ]:
            found = run(wid, rows)
            years = counted(rows, interim.T)
            if found is None:
                assert years is None
            else:
                assert len(years) == found["value"]
                assert list(years) == sorted(set(years))


def test_a_library_without_a_placer_places_nothing():
    library = WeaknessLibrary(version="t", rules=interim_weaknesses().rules)
    rows_b, rows_o = _pairs()[0]
    assert placements(rows_b, rows_o, library)[1] == {}


def _placing(*returned):
    return WeaknessLibrary(
        version="t",
        rules=interim_weaknesses().rules,
        placer=lambda base, optimized, phases, changes: list(returned),
    )


@pytest.mark.parametrize(
    ("placement", "error"),
    [
        (WeaknessPlacement(weakness_id="no_such_rule"), "no_such_rule"),
        (
            WeaknessPlacement(
                weakness_id="income_valley",
                acts_in=(PhasePlace(phase_id="survivor", role="counted"),),
            ),
            "survivor",
        ),
        (
            WeaknessPlacement(
                weakness_id="income_valley",
                acts_in=(
                    PhasePlace(phase_id="pre_ss", role="counted"),
                    PhasePlace(phase_id="pre_ss", role="counted"),
                ),
            ),
            "twice",
        ),
        (
            WeaknessPlacement(
                weakness_id="rmd_pressure",
                sides=(
                    MeasureSide(side="rmd_years", moved="lower"),
                    MeasureSide(side="rmd_years", moved="same"),
                ),
            ),
            "twice",
        ),
        (WeaknessPlacement(weakness_id="rmd_pressure", sides_text="Lower by 2 points."), "digit"),
        (WeaknessPlacement(weakness_id="rmd_pressure", sides_text="Lower by two."), "number"),
        (WeaknessPlacement(weakness_id="rmd_pressure", sides_text="Under the threshold."), "term"),
        (WeaknessPlacement(weakness_id="rmd_pressure", sides_text="It is {first}."), "{first}"),
    ],
)
def test_the_library_refuses_a_placement_that_breaks_the_contract(placement, error):
    rows_b, rows_o = _pairs()[0]
    with pytest.raises(WeaknessLibraryError, match=re.escape(error)):
        placements(rows_b, rows_o, _placing(placement))


def test_the_library_refuses_a_weakness_placed_twice():
    rows_b, rows_o = _pairs()[0]
    twice = _placing(
        WeaknessPlacement(weakness_id="income_valley"),
        WeaknessPlacement(weakness_id="income_valley"),
    )
    with pytest.raises(WeaknessLibraryError, match="twice"):
        placements(rows_b, rows_o, twice)


@pytest.mark.parametrize(
    ("part", "error"),
    [
        ("Higher in the first years.", None),
        ("One more dollar costs more.", None),
        ("Higher by 3 points.", "digit"),
        ("Higher by three points.", "number"),
        ("Higher by half.", "number"),
        ("Higher in the third and fourth years.", "number"),
        ("Higher in the twenty-first year.", "number"),
        ("Higher twice over.", "number"),
        ("Higher in one plan year.", "number"),
        ("Higher by a quarter.", "number"),
        ("Higher by ½.", "digit"),
        ("Higher in year Ⅲ.", "digit"),
        ("Higher in the first years, and lower in the last.", None),
        ("Past the solver's line.", "term"),
    ],
)
def test_one_part_of_a_librarys_words_is_checked_on_its_own(part, error):
    if error is None:
        assert check_part(part, "rmd_pressure") == part
    else:
        with pytest.raises(WeaknessLibraryError, match=error):
            check_part(part, "rmd_pressure")


# on Owl -------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def owl():
    pytest.importorskip("owlplanner")
    from analyst_agent.engines.owl import clock

    with clock.pinned(Settings().planning_day):
        yield


def test_the_facts_schema_is_the_owl_engines(owl):
    from analyst_agent.engines.owl import case

    assert interim.OWL_SCHEMA == case.OWL_SCHEMA
    # The savings at the start are read as the adapter reads them.
    assert interim.OWL_BALANCE_KEYS == case._BALANCE_KEYS
    assert interim.OWL_BALANCE_UNIT == case._BALANCE_UNIT


def test_the_owl_demo_finds_an_income_valley_and_rmd_pressure_and_resolves_both(owl):
    from analyst_agent.fixtures import job_loss_at_58_owl

    settings = dataclasses.replace(Settings(), engines="owl", weaknesses="interim")
    deps = build_deps(settings, log=MemoryLog())
    response = Analyst(deps).run(job_loss_at_58_owl())
    assert response.status == "answered", response
    changes = {w.weakness_id: w for w in response.comparison.weaknesses}
    found = {
        wid: (
            None if c.base is None else (c.base.present, c.base.value),
            None if c.optimized is None else (c.optimized.present, c.optimized.value),
            c.status,
        )
        for wid, c in changes.items()
    }
    assert found == {
        "income_valley": ((True, 3.0), (False, 0.0), "resolved"),
        "bracket_usage": ((False, 0.0), (False, 0.0), "absent"),
        "shortfall_risk": ((False, 0.39), (False, 0.38), "absent"),
        "rmd_pressure": ((True, 0.348), (False, 0.075), "resolved"),
        "early_access": ((False, 0.0), (False, 0.0), "absent"),
        "ss_bridge": ((False, 0.407), (False, 0.407), "absent"),
    }
    # Each weakness says what its value measures, in the library's words (interim-0.3).
    text = response.text
    meanings = interim.MEANINGS
    assert (
        f"Income valley: resolved. {meanings['income_valley']} It improved from 3 years to 0 "
        "years, 3 years better." in text
    )
    assert (
        f"RMD tax pressure: resolved. {meanings['rmd_pressure']} It improved from 34.8 points "
        "to 7.5 points, 27.3 points better." in text
    )


# Three benchmark records through the seams, pinned to weakness_table.json: an income
# valley a strategy resolves with RMD pressure that remains, and a long bridge to Social
# Security on a plan that succeeds; a short plan whose shortfall risk and bridge remain
# on the run's 1,000 paths; the benchmark's BR composite, whose bridge is small. The
# bridge's value is a plan fact, the same on both plans.
RECORDS = {
    "IV-1_r3": {
        "income_valley": ((True, 8.0), (False, 0.0)),
        "bracket_usage": ((False, 0.0), (False, 0.0)),
        "rmd_pressure": ((True, 0.22), (True, 0.1)),
        "early_access": (None, None),
        "ss_bridge": 0.271,
    },
    "SR-1_r0": {
        "income_valley": ((True, 3.0), (False, 0.0)),
        "bracket_usage": ((False, 0.0), (False, 0.0)),
        "rmd_pressure": ((True, 0.188), (False, 0.065)),
        "early_access": (None, None),
        "ss_bridge": 0.348,
    },
    "BR-7_r0": {
        "income_valley": ((True, 3.0), (False, 0.0)),
        "bracket_usage": ((False, 0.0), (False, 0.0)),
        "rmd_pressure": ((True, 0.12), (True, 0.102)),
        "early_access": (None, None),
        "ss_bridge": 0.14,
    },
}
TINY = MarketSet("interim-test", 6, 1001, "run")


@pytest.mark.parametrize("rid", RECORDS)
def test_benchmark_records_through_the_seams(rid, owl, monkeypatch):
    # The rows do not depend on the market set, so a few paths give the year rules'
    # measures of the run's 1,000; shortfall risk is checked against the few.
    root = Path(__file__).resolve().parent.parent
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from benchmark.mvp1 import records
    from benchmark.mvp1.convert import record_to_plan

    from analyst_agent.engines.owl import owl_engines

    monkeypatch.setitem(MARKET_SETS, TINY.name, TINY)
    engines = owl_engines(Settings())
    spec, _ = records.split_id(rid)
    document = record_to_plan(records.record(rid), rid, spec=spec).plan
    base = engines.simulator.simulate(document, None, TINY)
    solution = engines.optimizer.optimize(document, "s1")
    optimized = engines.simulator.simulate(document, solution, TINY)
    library = interim_weaknesses()
    found = []
    for name, sim, strategy in (("base", base, None), ("optimized", optimized, solution)):
        s = PlanSubject(subject=name, plan=document, solution=strategy, simulation=sim)
        found.append({m.weakness_id: m for m in library.evaluate(s)})
        risk = found[-1]["shortfall_risk"]
        assert risk.value == round(1 - sim.metrics["probability_of_success"], 3)
    for wid, expected in RECORDS[rid].items():
        if wid == "ss_bridge":
            # Its verdict reads the few paths' success, as shortfall risk's does.
            assert [f[wid].value for f in found] == [expected, expected]
            for f in found:
                risk = f["shortfall_risk"].present
                assert f[wid].present is (f[wid].value >= interim.T.br_share and risk)
            continue
        got = tuple(None if wid not in f else (f[wid].present, f[wid].value) for f in found)
        assert got == expected, wid
