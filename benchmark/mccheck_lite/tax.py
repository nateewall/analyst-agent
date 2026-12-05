"""Federal and flat state tax for one year, in 2026 dollars."""

from __future__ import annotations

from dataclasses import dataclass

from . import rules as R


@dataclass
class TaxResult:
    total: float
    federal: float
    state: float
    taxable_income: float
    agi: float
    magi: float
    taxable_ss: float
    provisional: float
    bracket_rate: float
    niit: float
    deductions: float


def taxable_social_security(other_income: float, ss: float, status: str, deflator: float) -> tuple:
    """Publication 915 worksheet. Thresholds are not indexed, so they shrink in real terms."""
    if ss <= 0:
        return 0.0, other_income
    base, upper = (t * deflator for t in R.SS_THRESHOLDS[status])
    provisional = other_income + 0.5 * ss
    if provisional <= base:
        return 0.0, provisional
    if provisional <= upper:
        return min(0.5 * ss, 0.5 * (provisional - base)), provisional
    amount = 0.85 * (provisional - upper) + min(0.5 * ss, 0.5 * (upper - base))
    return min(0.85 * ss, amount), provisional


def ordinary_tax(ti: float, status: str) -> tuple[float, float]:
    tax, lower, rate = 0.0, 0.0, 0.10
    for upper, rate in R.BRACKETS[status]:
        if ti <= upper:
            return tax + (ti - lower) * rate, rate
        tax += (upper - lower) * rate
        lower = upper
    return tax, rate


def compute(
    year: int,
    status: str,
    ordinary: float,
    qualified: float,
    ss: float,
    n65: int,
    state: str,
    nii: float = 0.0,
) -> TaxResult:
    """ordinary: wages after pre-tax deferrals, pre-tax withdrawals, RMDs, interest.
    qualified: qualified dividends and long-term gains. nii: net investment income."""
    deflator = (1 + R.INFLATION) ** -(year - 2026)
    tss, provisional = taxable_social_security(ordinary + qualified, ss, status, deflator)
    agi = ordinary + qualified + tss
    magi = agi
    ded = R.STANDARD_DEDUCTION[status] + R.ADDITIONAL_65[status] * n65
    if R.SENIOR_YEARS[0] <= year <= R.SENIOR_YEARS[1] and n65:
        senior = R.SENIOR_DEDUCTION * n65 * deflator
        senior -= 0.06 * max(0.0, magi - R.SENIOR_PHASEOUT[status] * deflator)
        ded += max(0.0, senior)
    ti = max(0.0, agi - ded)
    ord_ti = max(0.0, ti - qualified)
    q_ti = ti - ord_ti
    ord_tax, rate = ordinary_tax(ord_ti, status)
    zero_top, fifteen_top = R.LTCG[status]
    in_zero = max(0.0, min(q_ti, zero_top - ord_ti))
    in_fifteen = max(0.0, min(q_ti - in_zero, fifteen_top - max(ord_ti, zero_top)))
    in_twenty = max(0.0, q_ti - in_zero - in_fifteen)
    cg_tax = 0.15 * in_fifteen + 0.20 * in_twenty
    niit = R.NIIT_RATE * max(0.0, min(nii, magi - R.NIIT[status] * deflator))
    federal = ord_tax + cg_tax + niit
    state_tax = R.STATE_RATE.get(state, 0.05) * max(0.0, ordinary + qualified)
    _, bracket = ordinary_tax(ord_ti + 1, status)
    return TaxResult(
        federal + state_tax, federal, state_tax, ti, agi, magi, tss, provisional, bracket, niit, ded
    )


def marginal(year, status, ordinary, qualified, ss, n65, state, nii=0.0, step=1000.0) -> float:
    """Effective marginal rate on the next $1,000 of ordinary income (emr_tax)."""
    a = compute(year, status, ordinary, qualified, ss, n65, state, nii).total
    b = compute(year, status, ordinary + step, qualified, ss, n65, state, nii).total
    return (b - a) / step
