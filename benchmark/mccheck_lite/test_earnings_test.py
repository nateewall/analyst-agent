"""Hand-worked checks for the earnings test and its credit at full retirement age. Run with:
python3 -m pytest benchmark/mccheck_lite/test_earnings_test.py -q

Every household is born 1964 (a married spouse 1965), so full retirement age is 67. The
earnings test withholds $1 for every $2 of wages over $24,480 in each year before the year a
person turns 67; from that year the benefit is recomputed as if claimed one month later for
each month withheld, never later than FRA.
"""

import pytest

from benchmark.mccheck_lite import rules as R
from benchmark.mccheck_lite.project import project

# Single, 62 in 2026, claims at 62 (claim_factor 0.70, so the benefit at FRA would be 30,000),
# works through 2030 (age 66) on $100k: (100,000 - 24,480) / 2 = 37,760 is over the whole
# 21,000 benefit, so every check from 2026 to 2030 is withheld.
WORKER = dict(
    retirement_year=2030,
    planning_year=2059,
    birth_year=1964,
    spouse_birth_year=None,
    ss_age=62.0,
    state="TX",
    filing_status="single",
    target_asset_mix=5,
    salary=100000,
    salary_inflation_adjusted=True,
    spouse_salary_share=0,
    ss_income=21000,
    expenses=50000,
    health_expenses=8000,
    balance_pre=600000,
    basis_balance=0,
    contribution_pre=10000,
    balance_roth=50000,
    contribution_roth=0,
    backdoor_roth_available=True,
    annuity_ok=True,
    profit_share_percent=0,
    match_percent=0.04,
    balance_hsa=0,
    contribution_hsa=0,
    balance_taxable=100000,
    contributions_taxable=0,
    inherited_ira_balance=0,
    original_owner_birth_year=None,
    original_owner_deceased_year=None,
)


def rows(rec):
    return {r["year"]: r for r in project(rec).rows}


def test_months_withheld_counts_whole_checks():
    # a 20,000 benefit is 1,666.67 a month
    assert R.months_withheld(0.0, 20000) == 0
    assert R.months_withheld(5000, 20000) == 3  # exactly three checks
    assert R.months_withheld(5000.01, 20000) == 4  # a cent more stops a fourth
    assert R.months_withheld(11 * 20000 / 12, 20000) == 11  # 11.000000000000002 before rounding
    assert R.months_withheld(20000, 20000) == 12


def test_fully_withheld_worker_is_paid_as_if_claimed_at_fra():
    r = rows(WORKER)
    for y in range(2026, 2031):  # ages 62-66: every check withheld, 60 months in all
        assert r[y]["withheld"] == pytest.approx(21000)
        assert r[y]["ss"] == pytest.approx(0)
    # 62 + 60 months = 67 = FRA: 21,000 * claim_factor(67) / claim_factor(62) = 21,000 / 0.70
    for y in (2031, 2040, 2059):
        assert r[y]["withheld"] == 0
        assert r[y]["ss"] == pytest.approx(30000)


def test_the_credit_reaches_the_monte_carlo_needs():
    res = project(WORKER)
    k = 2031 - 2026
    row = res.rows[k]
    assert not row["working"] and row["ss"] == pytest.approx(30000)
    assert row["irmaa_tier"] == 0 and row["annuity"] == 0
    # the success probability replays these needs: spending plus tax less the credited benefit
    assert res.needs[k] == pytest.approx(50000 + 8000 + row["tax"] - 30000)


def test_partial_withholding_credits_only_the_months_withheld():
    # Wages of 32,480 are 8,000 over the limit: 4,000 withheld a year, ceil(4,000 / 1,750) =
    # 3 checks, in 2026 and 2027 (retires after 2027): 6 months, so the claim counts as 62.5.
    rec = {**WORKER, "salary": 32480, "retirement_year": 2027, "contribution_pre": 0}
    r = rows(rec)
    for y in (2026, 2027):
        assert r[y]["withheld"] == pytest.approx(4000)
        assert r[y]["ss"] == pytest.approx(17000)
    for y in (2028, 2029, 2030):  # retired before FRA: paid at the age-62 benefit
        assert r[y]["withheld"] == 0 and r[y]["ss"] == pytest.approx(21000)
    # claim_factor(62.5): 54 months early, 36 at 5/9% and 18 at 5/12% = 1 - 0.20 - 0.075 = 0.725
    assert R.claim_factor(62.5, 1964) == pytest.approx(0.725)
    assert r[2031]["ss"] == pytest.approx(21000 * 0.725 / 0.70)  # 21,750


def test_married_credit_follows_the_withheld_spouse_only():
    # Household salary 100k, spouse share 0.2: the primary earns 80,000 (27,760 over the test's
    # half) and the spouse 20,000, under the limit. The 21,000 household benefit splits 16,800
    # primary (claims 2026) and 4,200 spouse (born 1965, claims 2027). Work ends after 2027.
    rec = {
        **WORKER,
        "filing_status": "married",
        "spouse_birth_year": 1965,
        "spouse_salary_share": 0.2,
        "retirement_year": 2027,
    }
    r = rows(rec)
    assert r[2026]["withheld"] == pytest.approx(16800) and r[2026]["ss"] == pytest.approx(0)
    assert r[2027]["withheld"] == pytest.approx(16800) and r[2027]["ss"] == pytest.approx(4200)
    assert r[2028]["withheld"] == 0 and r[2028]["ss"] == pytest.approx(21000)
    # The primary's 24 withheld months count the claim as 64: claim_factor 0.80, so 16,800 *
    # 0.80 / 0.70 = 19,200 from the primary's FRA year (2031); the spouse's 4,200 never changes,
    # including after the spouse reaches FRA in 2032.
    assert R.claim_factor(64, 1964) == pytest.approx(0.80)
    assert r[2030]["ss"] == pytest.approx(21000)
    assert r[2031]["ss"] == pytest.approx(19200 + 4200)
    assert r[2032]["ss"] == pytest.approx(19200 + 4200)


@pytest.mark.parametrize(
    "change",
    [
        {"salary": 24000, "contribution_pre": 0},  # claims at 62 while working, under the limit
        {"ss_age": 67.0},  # works to 66, claims at 67: nothing before FRA
        {"ss_age": 67.0, "retirement_year": 2033},  # works past FRA on a claim at FRA
    ],
)
def test_a_household_never_withheld_is_paid_its_benefit_exactly(change):
    rec = {**WORKER, **change}
    res = project(rec)
    claim_year = int(rec["birth_year"] + rec["ss_age"])
    for row in res.rows:
        assert row["withheld"] == 0
        assert row["ss"] == (rec["ss_income"] if row["year"] >= claim_year else 0.0)


def test_the_credit_stops_at_fra():
    # A claim at 62.5 is fully withheld for five calendar years (ages 62-66), 60 months, one
    # more than the 54 to FRA: the credit pays the FRA benefit, 21,000 / 0.725, and no more.
    rec = {**WORKER, "ss_age": 62.5}
    r = rows(rec)
    assert sum(r[y]["withheld"] for y in range(2026, 2031)) == pytest.approx(5 * 21000)
    assert R.credited_claim_age(62.5, 60, 1964) == 67.0
    assert r[2031]["ss"] == pytest.approx(21000 / 0.725)


def test_credited_factor_never_passes_the_fra_factor_or_falls():
    for birth in (1954, 1955, 1957, 1959, 1960, 1964):
        fra = R.fra(birth)
        for claim in [62 + q / 4 for q in range(33)]:  # 62 to 70 by quarters
            for months in range(0, 100):
                age = R.credited_claim_age(claim, months, birth)
                f = R.claim_factor(age, birth)
                assert f >= R.claim_factor(claim, birth)
                if claim <= fra:
                    assert f <= R.claim_factor(fra, birth) == pytest.approx(1.0)
                else:  # no reduction to remove from a claim after FRA
                    assert age == claim
