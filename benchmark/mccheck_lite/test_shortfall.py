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


def test_options_move_the_projection():
    rec = {**BASE, "planning_year": 2086}
    base = project(rec, Options())
    assert project(rec, Options(extra_taxable_saving=10000)).shortfall <= base.shortfall
    assert project(rec, Options(spend_override=50000)).shortfall <= base.shortfall
    later = project(rec, Options(retire_later=2))
    assert min(r["year"] for r in later.rows if not r["working"]) == 2061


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
