"""2026 rules for the light checker, in 2026 dollars.

Figures marked (approx) are rough stand-ins; the real mccheck takes every value from
rules/2026.yaml with a source. Inflation-indexed thresholds stay constant in real terms;
the non-indexed ones (Social Security taxation, NIIT, the senior deduction) shrink by
inflation each year.
"""

import math

INFLATION = 0.025

# Ordinary brackets, IRS Rev. Proc. 2025-32: (upper bound of taxable income, rate).
BRACKETS = {
    "mfj": [
        (24800, 0.10),
        (100800, 0.12),
        (211400, 0.22),
        (403550, 0.24),
        (512450, 0.32),
        (768700, 0.35),
        (float("inf"), 0.37),
    ],
    "single": [
        (12400, 0.10),
        (50400, 0.12),
        (105700, 0.22),
        (201775, 0.24),
        (256225, 0.32),
        (640600, 0.35),
        (float("inf"), 0.37),
    ],
}
STANDARD_DEDUCTION = {"mfj": 32200, "single": 16100}
ADDITIONAL_65 = {"mfj": 1650, "single": 2050}  # per person aged 65+
SENIOR_DEDUCTION = 6000  # per person 65+, 2025 to 2028, not indexed
SENIOR_PHASEOUT = {"mfj": 150000, "single": 75000}
SENIOR_YEARS = (2025, 2028)
LTCG = {  # top of the 0% and 15% zones, taxable income
    "mfj": (98900, 613700),
    "single": (49450, 545500),
}
SS_THRESHOLDS = {"mfj": (32000, 44000), "single": (25000, 34000)}  # not indexed
NIIT = {"mfj": 250000, "single": 200000}  # not indexed
NIIT_RATE = 0.038

# IRMAA tiers by MAGI two years back (approx above the first tier), and a yearly
# Part B plus Part D surcharge per person at each tier (approx).
IRMAA_TIERS = {
    "mfj": [218000, 274000, 342000, 410000, 750000],
    "single": [109000, 137000, 171000, 205000, 500000],
}
IRMAA_SURCHARGE = [0, 1100, 2800, 4500, 6200, 6800]

DEFERRAL = 24500
CATCH_UP_50 = 8000
CATCH_UP_60_63 = 11250
ROTH_CATCH_UP_WAGES = 150000
HSA = {"mfj": 8750, "single": 4400}
HSA_CATCH_UP = 1000
ROTH_PHASEOUT = {"mfj": (242000, 252000), "single": (153000, 168000)}
EARNINGS_TEST = 24480  # (verify)

# Flat effective state rates on AGI excluding Social Security (approx).
STATE_RATE = {
    "TX": 0,
    "FL": 0,
    "NV": 0,
    "WA": 0,
    "TN": 0,
    "CA": 0.06,
    "NY": 0.055,
    "NJ": 0.05,
    "OR": 0.08,
    "MN": 0.065,
}

# Placeholder market set bench-2026a: nominal arithmetic mean, volatility, income yield.
MARKET = {
    "us_equity": (0.070, 0.160, 0.015),
    "intl_equity": (0.075, 0.180, 0.025),
    "bonds": (0.045, 0.060, 0.040),
}
CORR_US_INTL = 0.80
CORR_EQ_BONDS = 0.10
INFLATION_VOL = 0.010

# IRS Uniform Lifetime Table (factor by age).
ULT = {
    72: 27.4,
    73: 26.5,
    74: 25.5,
    75: 24.6,
    76: 23.7,
    77: 22.9,
    78: 22.0,
    79: 21.1,
    80: 20.2,
    81: 19.4,
    82: 18.5,
    83: 17.7,
    84: 16.8,
    85: 16.0,
    86: 15.2,
    87: 14.4,
    88: 13.7,
    89: 12.9,
    90: 12.2,
    91: 11.5,
    92: 10.8,
    93: 10.1,
    94: 9.5,
    95: 8.9,
    96: 8.4,
    97: 7.8,
    98: 7.3,
    99: 6.8,
    100: 6.4,
}

# IRS Single Life Table, sampled (approx in between).
SLT = {
    20: 64.0,
    30: 54.3,
    40: 44.7,
    45: 40.0,
    50: 35.3,
    55: 30.8,
    60: 26.3,
    65: 22.0,
    70: 17.9,
    75: 14.1,
    80: 10.7,
    85: 7.9,
    90: 5.6,
    95: 4.0,
    100: 2.9,
}


def ult(age: int) -> float:
    return ULT.get(age, ULT[100] if age > 100 else ULT[72])


def slt(age: float) -> float:
    keys = sorted(SLT)
    if age <= keys[0]:
        return SLT[keys[0]]
    for lo, hi in zip(keys, keys[1:], strict=False):
        if lo <= age <= hi:
            return SLT[lo] + (SLT[hi] - SLT[lo]) * (age - lo) / (hi - lo)
    return SLT[keys[-1]]


def rmd_start_age(birth_year: int) -> int:
    if birth_year >= 1960:
        return 75
    if birth_year >= 1951:
        return 73
    if birth_year >= 1949:
        return 72
    return 71  # 70.5, rounded for yearly steps


def fra(birth_year: int) -> float:
    if birth_year <= 1954:
        return 66.0
    if birth_year >= 1960:
        return 67.0
    return 66.0 + (birth_year - 1954) * 2 / 12


def claim_factor(claim_age: float, birth_year: int) -> float:
    months = round((claim_age - fra(birth_year)) * 12)
    if months >= 0:
        return 1 + min(months, round((70 - fra(birth_year)) * 12)) * (2 / 3) / 100
    early = -months
    first = min(early, 36)
    rest = max(0, early - 36)
    return 1 - first * (5 / 9) / 100 - rest * (5 / 12) / 100


def months_withheld(withheld: float, benefit: float) -> int:
    """Monthly checks the earnings test stops in a year. SSA withholds whole checks, so
    ``withheld`` dollars of a yearly ``benefit`` stop ceil(withheld / monthly benefit), at most 12
    (rounded first, so float noise on an exact number of checks does not add one)."""
    if withheld <= 0:
        return 0
    return min(12, math.ceil(round(withheld / (benefit / 12), 9)))


def credited_claim_age(claim_age: float, months: int, birth_year: int) -> float:
    """The claiming age SSA pays from full retirement age after the earnings test withheld
    ``months`` of benefits: each withheld month counts as a month of later claiming, never past
    FRA (the adjustment of the reduction factor). A claim at or after FRA is unchanged."""
    return max(claim_age, min(claim_age + months / 12, fra(birth_year)))


def catch_up(age: int) -> int:
    if 60 <= age <= 63:
        return CATCH_UP_60_63
    if age >= 50:
        return CATCH_UP_50
    return 0
