"""Placeholder pricing for an inflation-adjusted immediate annuity (approx).

Payout rate = load / (sum of survival-weighted, real-discounted payments), with
unisex Gompertz mortality. The real mccheck needs a published pricing table with a
source; these settings only aim to land near quoted market levels: about 5% a year
real for a single 65-year-old, and about 4.3% for a 65/62 joint-and-survivor contract.
"""

from __future__ import annotations

import math

MODAL_AGE = 88.0  # Gompertz mode (approx unisex)
DISPERSION = 9.5  # Gompertz dispersion
REAL_RATE = 0.012  # real pricing rate (approx TIPS yield less expenses)
LOAD = 0.97  # insurer load on the fair payout
MAX_AGE = 120


def survival(age: float, years: float) -> float:
    """Probability of living from age to age + years under Gompertz mortality."""
    a = math.exp((age - MODAL_AGE) / DISPERSION)
    return math.exp(-a * (math.exp(years / DISPERSION) - 1))


def payout_rate(age: float, spouse_age: float | None = None) -> float:
    """Yearly real income per dollar of premium, paid from the purchase year."""
    factor = 0.0
    for t in range(int(MAX_AGE - min(age, spouse_age or age)) + 1):
        s1 = survival(age, t)
        s = s1 if spouse_age is None else 1 - (1 - s1) * (1 - survival(spouse_age, t))
        factor += s / (1 + REAL_RATE) ** t
    return LOAD / factor
