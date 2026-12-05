"""Hand-worked 2026 tax checks for the light checker. Run with:
python3 -m pytest benchmark/mccheck_lite/test_tax.py -q
"""

import pytest

from benchmark.mccheck_lite import rules as R
from benchmark.mccheck_lite import tax


def test_brackets_mfj_top_of_12():
    # 10% of 24,800 + 12% of 76,000
    t = tax.compute(2026, "mfj", 100800 + 32200, 0, 0, 0, "TX")
    assert t.taxable_income == pytest.approx(100800)
    assert t.federal == pytest.approx(2480 + 9120)
    assert t.bracket_rate == 0.22  # the next dollar


def test_single_standard_deduction_and_65():
    t = tax.compute(2030, "single", 16100 + 2050, 0, 0, 1, "TX")
    assert t.taxable_income == pytest.approx(0)


def test_gains_stack_on_ordinary():
    # 60,000 ordinary taxable, 50,000 gains: 38,900 at 0%, 11,100 at 15%
    t = tax.compute(2029, "mfj", 60000 + 32200, 50000, 0, 0, "TX")
    ord_tax, _ = tax.ordinary_tax(60000, "mfj")
    assert t.federal == pytest.approx(ord_tax + 0.15 * 11100)


def test_social_security_zones():
    # provisional 30,000 under the 32,000 base: none taxable
    assert tax.taxable_social_security(10000, 40000, "mfj", 1.0)[0] == 0
    # provisional 40,000: half of the excess over 32,000
    assert tax.taxable_social_security(20000, 40000, "mfj", 1.0)[0] == pytest.approx(4000)
    # high income: capped at 85%
    assert tax.taxable_social_security(200000, 40000, "mfj", 1.0)[0] == pytest.approx(34000)


def test_senior_deduction_phases_out():
    full = tax.compute(2026, "mfj", 100000, 0, 0, 2, "TX")
    assert full.deductions == pytest.approx(32200 + 3300 + 12000)
    gone = tax.compute(2026, "mfj", 400000, 0, 0, 2, "TX")
    assert gone.deductions == pytest.approx(32200 + 3300)
    after = tax.compute(2029, "mfj", 100000, 0, 0, 2, "TX")
    assert after.deductions == pytest.approx(32200 + 3300)


def test_niit():
    t = tax.compute(2026, "mfj", 240000, 30000, 0, 0, "TX", nii=30000)
    assert t.niit == pytest.approx(0.038 * 20000)


def test_marginal_rate_in_torpedo_band():
    # In 2030 the unindexed thresholds have shrunk to about 29,000 and 39,900, so
    # provisional income of 50,000 is in the 85% phase-in. Taxable income is about
    # 8,500 (10% bracket), and $1,000 more adds $1,850 of taxable income.
    emr = tax.marginal(2030, "mfj", 30000, 0, 40000, 2, "TX")
    assert emr == pytest.approx(0.10 * 1.85, abs=0.005)


def test_claim_factors():
    assert R.claim_factor(62, 1962) == pytest.approx(0.70)
    assert R.claim_factor(67, 1962) == pytest.approx(1.0)
    assert R.claim_factor(70, 1962) == pytest.approx(1.24)


def test_rmd_tables():
    assert R.ult(73) == 26.5 and R.ult(75) == 24.6
    assert R.rmd_start_age(1958) == 73 and R.rmd_start_age(1962) == 75
