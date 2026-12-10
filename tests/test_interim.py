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
import sys
from pathlib import Path

import pytest

from analyst_agent import Analyst
from analyst_agent.bootstrap import build_deps, build_weaknesses
from analyst_agent.config import Settings
from analyst_agent.contracts import PlanDocument, SimulateResult, TaxYear, WeaknessMeasure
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
}


@pytest.mark.parametrize("rows", BROKEN.values(), ids=BROKEN.keys())
@pytest.mark.parametrize("weakness_id", ROW_RULES)
def test_rows_that_break_the_contract_raise_from_every_rule_that_reads_them(weakness_id, rows):
    facts = Facts(birth_years=(1966,), claim_ages=(62.0,), pia_monthly=(2_000.0,))
    with pytest.raises(RowsError):
        run(weakness_id, rows, facts=facts)
    assert issubclass(RowsError, ValueError)


@pytest.mark.parametrize("success", [math.nan, 1.2, -0.1, math.inf])
def test_a_success_that_is_not_a_share_raises(success):
    with pytest.raises(ValueError, match="probability_of_success"):
        run("shortfall_risk", [], {"probability_of_success": success})


# None: only on what no strategy changes ------------------------------------------------


FACTS_62 = Facts(birth_years=(1964,), claim_ages=(62.0,), pia_monthly=(2_500.0,))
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
    "ss_bridge-no-rows": ("ss_bridge", [], FACTS_62),
    "ss_bridge-no-plan-facts": ("ss_bridge", plan(), None),
    "ss_bridge-claimed-before-the-plan": (
        "ss_bridge",
        plan(),
        Facts(birth_years=(1955,), claim_ages=(62.0,), pia_monthly=(2_500.0,)),
    ),
    "ss_bridge-no-benefit": (
        "ss_bridge",
        plan(),
        Facts(birth_years=(1964,), claim_ages=(62.0,), pia_monthly=(0.0,)),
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


def lifetime(n: int = 30, start: int = 62, dies_after: int | None = None) -> list[TaxYear]:
    return [
        year(i, ages=(None if dies_after is not None and i > dies_after else start + i,))
        for i in range(n)
    ]


def test_a_claim_at_62_by_someone_who_lives_to_91_is_an_8_year_bridge():
    m = run("ss_bridge", lifetime(), facts=FACTS_62)
    assert (m["present"], m["value"], m["unit"]) == (True, 8.0, "years")


@pytest.mark.parametrize(("years", "present"), [(24, True), (23, False)], ids=["85", "84"])
def test_the_claimant_lives_in_the_plan_to_85(years, present):
    m = run("ss_bridge", lifetime(years), facts=FACTS_62)
    assert (m["present"], m["value"]) == (present, 8.0)


def test_a_claimant_who_dies_at_81_has_no_bridge_weakness():
    m = run("ss_bridge", lifetime(dies_after=19), facts=FACTS_62)
    assert (m["present"], m["value"]) == (False, 8.0)


@pytest.mark.parametrize(
    ("age", "present", "value"),
    [(65.0, True, 5.0), (65 + 1 / 12, False, 4.92), (67.0, False, 3.0), (70.5, False, 0.0)],
)
def test_a_claim_after_65_is_no_bridge_weakness(age, present, value):
    facts = Facts(birth_years=(1964,), claim_ages=(age,), pia_monthly=(2_500.0,))
    m = run("ss_bridge", lifetime(), facts=facts)
    assert (m["present"], m["value"]) == (present, value)


def test_a_couples_earliest_claim_still_to_come_is_read():
    rows = [year(i, ages=(62 + i, 60 + i)) for i in range(30)]
    facts = Facts(birth_years=(1964, 1966), claim_ages=(67.0, 62.0), pia_monthly=(2_500.0, 1.0))
    assert run("ss_bridge", rows, facts=facts)["value"] == 8.0
    # A claim made before the plan is not one still to come.
    earlier = Facts(birth_years=(1955, 1966), claim_ages=(62.0, 67.0), pia_monthly=(1.0, 1.0))
    m = run("ss_bridge", rows, facts=earlier)
    assert (m["present"], m["value"]) == (False, 3.0)


def test_a_claim_in_the_plans_first_year_is_still_to_come():
    facts = Facts(birth_years=(1964,), claim_ages=(62.0,), pia_monthly=(2_500.0,))
    assert run("ss_bridge", lifetime(), facts=facts) is not None
    assert lifetime()[0].year == 1964 + 62


def test_a_tie_goes_to_the_first_person():
    rows = [year(i, ages=(62 + i if i < 18 else None, 62 + i)) for i in range(30)]
    facts = Facts(birth_years=(1964, 1964), claim_ages=(64.0, 64.0), pia_monthly=(1.0, 1.0))
    detail: dict = {}
    m = interim.ss_bridge(rows, {}, facts, interim.T, detail)
    assert (detail["claimant"], detail["horizon_age"], m["present"]) == (0, 79, False)


def test_facts_for_another_number_of_people_raise():
    facts = Facts(birth_years=(1964, 1966), claim_ages=(67.0, 62.0), pia_monthly=(1.0, 1.0))
    with pytest.raises(RowsError):
        run("ss_bridge", lifetime(), facts=facts)


# the plan facts ------------------------------------------------------------------------


def owl_body(**fixed) -> dict:
    return {
        "case": {
            "basic_info": {"date_of_birth": ["1964-03-15"]},
            "fixed_income": {
                "social_security_ages": [62],
                "social_security_pia_amounts": [2500],
            }
            | fixed,
        }
    }


def test_plan_facts_read_an_owl_case():
    assert interim.plan_facts("owl-case-1", owl_body()) == FACTS_62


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
    "bridge": lifetime(),
    "no-pre-tax": plan(tax_deferred_balance=0.0),
}


def test_the_library_is_the_six_rules_in_order():
    library = interim_weaknesses()
    assert library.version == INTERIM_LIBRARY_VERSION == "interim-0.1"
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
        }
        if m.weakness_id in line:
            assert m.present is line[m.weakness_id], m
        elif m.present:  # ss_bridge: the claim and the claimant's horizon also decide it
            assert m.value >= t.br_delay_age - t.br_claim_age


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
    "br_claim_age": 61.0,
    "br_horizon_age": 60,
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
                assert set(before) == set(WeaknessMeasure.model_fields)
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
    rates, taxable income, RMDs after the first year, penalties and funded years. What no
    strategy changes stays: the years and ages, Social Security, the brackets, the first
    year's RMD, and its pre-tax money (its closing balance plus what left it)."""
    out = []
    for i, r in enumerate(rows):
        money = lambda: rng.choice([0.0, rng.uniform(0, 200_000)])  # noqa: E731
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


# on Owl -------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def owl():
    pytest.importorskip("owlplanner")
    from analyst_agent.engines.owl import clock

    with clock.pinned(Settings().planning_day):
        yield


def test_the_facts_schema_is_the_owl_engines(owl):
    from analyst_agent.engines.owl.case import OWL_SCHEMA

    assert interim.OWL_SCHEMA == OWL_SCHEMA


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
        "ss_bridge": ((False, 3.0), (False, 3.0), "absent"),
    }
    text = response.text
    assert "Income valley: resolved. It improved from 3 years to 0 years, 3 years better." in text
    assert (
        "RMD tax pressure: resolved. It improved from 34.8 points to 7.5 points, "
        "27.3 points better." in text
    )


# Three benchmark records through the seams, pinned to weakness_table.json: an income
# valley a strategy resolves with RMD pressure that remains; a short plan with a
# shortfall risk that remains; a bridge to Social Security no strategy changes.
RECORDS = {
    "IV-1_r3": {
        "income_valley": ((True, 8.0), (False, 0.0)),
        "bracket_usage": ((False, 0.0), (False, 0.0)),
        "rmd_pressure": ((True, 0.22), (True, 0.1)),
        "early_access": (None, None),
        "ss_bridge": ((False, 0.0), (False, 0.0)),
    },
    "SR-1_r0": {
        "income_valley": ((True, 3.0), (False, 0.0)),
        "bracket_usage": ((False, 0.0), (False, 0.0)),
        "rmd_pressure": ((True, 0.188), (False, 0.065)),
        "early_access": (None, None),
        "ss_bridge": ((False, 1.5), (False, 1.5)),
    },
    "BR-7_r0": {
        "income_valley": ((True, 3.0), (False, 0.0)),
        "bracket_usage": ((False, 0.0), (False, 0.0)),
        "rmd_pressure": ((True, 0.12), (True, 0.102)),
        "early_access": (None, None),
        "ss_bridge": ((True, 5.75), (True, 5.75)),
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
        got = tuple(None if wid not in f else (f[wid].present, f[wid].value) for f in found)
        assert got == expected, wid
