"""Checks for the shortfall-driver screen functions and projection options. Run with:
python3 -m pytest benchmark/mccheck_lite/test_shortfall.py -q
"""

import pytest

from benchmark.mccheck_lite import signatures
from benchmark.mccheck_lite.project import Options, project
from benchmark.mccheck_lite.sampler import Screen

BASE = dict(
    retirement_year=2058,
    planning_year=2086,
    birth_year=1991,
    spouse_birth_year=None,
    ss_age=67.0,
    state="TX",
    filing_status="single",
    target_asset_mix=5,
    salary=100000,
    salary_inflation_adjusted=True,
    spouse_salary_share=0,
    ss_income=34000,
    expenses=60000,
    health_expenses=9000,
    balance_pre=150000,
    basis_balance=0,
    contribution_pre=6000,
    balance_roth=20000,
    contribution_roth=0,
    backdoor_roth_available=True,
    annuity_ok=True,
    profit_share_percent=0,
    match_percent=0.04,
    balance_hsa=0,
    contribution_hsa=0,
    balance_taxable=30000,
    contributions_taxable=0,
    inherited_ira_balance=0,
    original_owner_birth_year=None,
    original_owner_deceased_year=None,
)


def screen(**kv):
    return Screen({**BASE, **kv}, {}, set())


def test_multiple_target_points_and_lines():
    s = screen()
    assert s.multiple_target(30) == pytest.approx(1.0)
    assert s.multiple_target(35) == pytest.approx(2.0)
    assert s.multiple_target(50) == pytest.approx(6.0)
    assert s.multiple_target(67) == pytest.approx(10.0)
    assert s.multiple_target(72) == pytest.approx(10.0)


def test_savings_rate_counts_employer_money():
    # 6,000 deferral + 4% match on 100,000 = 10%
    assert screen().savings_rate() == pytest.approx(0.10)
    assert screen(retirement_year=2025).savings_rate() == 0.0


def test_balance_ratio_against_age_multiple():
    # 35 in 2026: 2x target; 200,000 saved on 100,000 salary is 2x
    assert screen().balance_ratio() == pytest.approx(1.0)


def test_spending_ratios():
    s = screen()
    assert s.spending_ratio() == pytest.approx(0.69)
    assert s.savings_need_ratio() == pytest.approx(0.35)


# A household that runs short on the median path: spending of $95k against a $100k salary.
SHORT = {**BASE, "expenses": 95000}


def test_short_record_runs_out_before_the_planning_year():
    res = project(SHORT)
    year = signatures.depletion_year(res, SHORT["planning_year"])
    assert res.shortfall > 0 and year is not None and year < SHORT["planning_year"]
    fired, why = signatures.median_shortfall(signatures.Ctx(SHORT, {}))
    assert fired and str(year) in why
    assert signatures.median_shortfall(signatures.Ctx(BASE, {})) == (
        False,
        "lasts to the planning year",
    )


def test_options_move_the_projection():
    base = project(SHORT)
    assert base.shortfall > 0
    assert project(SHORT, Options(extra_taxable_saving=10000)).shortfall < base.shortfall
    assert project(SHORT, Options(spend_override=60000)).shortfall < base.shortfall
    later = project(SHORT, Options(retire_later=2))
    assert min(r["year"] for r in later.rows if not r["working"]) == 2061
    assert later.shortfall < base.shortfall


def test_fix_works_applies_the_halving_line():
    c = signatures.Ctx(SHORT, {})
    assert c.res.shortfall > 0

    class Fix:
        def __init__(self, shortfall):
            self.shortfall = shortfall

    half = c.res.shortfall * signatures.FIX_SHARE
    assert signatures._fix_works(c, Fix(half))[0]
    assert not signatures._fix_works(c, Fix(half * 1.01))[0]
    assert signatures._fix_works(c, Fix(half * 1.5), Fix(half))[0]  # the best fix counts


# One household per cause test, built by hand so that its own test fires.
LS_REC = {
    **BASE,
    "contribution_pre": 1000,
    "match_percent": 0.0,
    "balance_pre": 200000,
    "balance_roth": 0,
    "balance_taxable": 0,
    "expenses": 58000,
    "ss_income": 30000,
}
LB_REC = {
    **BASE,
    "birth_year": 1976,
    "retirement_year": 2040,
    "planning_year": 2071,
    "balance_pre": 150000,
    "balance_roth": 0,
    "balance_taxable": 20000,
    "contribution_pre": 14000,
    "ss_income": 34000,
}
UB_REC = {
    **BASE,
    "birth_year": 1971,
    "retirement_year": 2029,
    "planning_year": 2066,
    "ss_age": 70.0,
    "balance_pre": 600000,
    "balance_taxable": 100000,
    "balance_roth": 0,
    "contribution_pre": 20000,
    "expenses": 70000,
    "ss_income": 52000,
}
UE_REC = {
    **BASE,
    "birth_year": 1974,
    "retirement_year": 2026,
    "planning_year": 2069,
    "balance_pre": 1000000,
    "balance_taxable": 20000,
    "balance_roth": 0,
    "contribution_pre": 20000,
    "expenses": 50000,
    "ss_income": 40000,
}
CAUSES = [
    ("low_savings_rate", LS_REC),
    ("elevated_spending", SHORT),
    ("low_balance", LB_REC),
    ("underfunded_bridge", UB_REC),
    ("underfunded_early_retirement", UE_REC),
]


@pytest.mark.parametrize("test, rec", CAUSES)
def test_each_cause_test_fires_on_its_household(test, rec):
    c = signatures.Ctx(rec, {})
    fired, why = signatures.TESTS[test](c)
    assert fired, why
    assert "fix leaves" in why


@pytest.mark.parametrize("test, rec", CAUSES)
def test_each_cause_test_needs_the_shortfall(test, rec):
    # the same household with far more money, so nothing runs short, is not a hit
    rich = {**rec, "balance_pre": rec["balance_pre"] * 6, "balance_taxable": 2_000_000}
    c = signatures.Ctx(rich, {})
    assert signatures.median_shortfall(c)[0] is False
    assert signatures.TESTS[test](c)[0] is False


def test_a_hidden_field_the_projection_reads_is_needs_data():
    hidden = {"_contribution_pre": LB_REC["contribution_pre"]}
    c = signatures.Ctx({**LB_REC, "contribution_pre": None}, hidden)
    out = signatures.run_all(c)
    for test in ("median_shortfall", "low_balance", "low_savings_rate"):
        assert out[test][0] == "needs_data", test


def test_screen_reads_bridge_and_retirement_ages():
    s = Screen(UB_REC, {}, set())
    assert s.retirement_age() == 58
    assert s.bridge_years() >= 3


def test_median_depletion_year_on_the_screen():
    # runs out before the planning year, or planning_year + 1 when it never does
    assert Screen(SHORT, {}, set()).median_depletion_year() < SHORT["planning_year"]
    assert Screen(BASE, {}, set()).median_depletion_year() == BASE["planning_year"] + 1


def test_cause_tests_skip_retired_households():
    rec = {**BASE, "retirement_year": 2024}
    c = signatures.Ctx(rec, {})
    for t in (
        "low_savings_rate",
        "elevated_spending",
        "low_balance",
        "underfunded_bridge",
        "underfunded_early_retirement",
    ):
        assert signatures.TESTS[t](c) == (False, "retired")
