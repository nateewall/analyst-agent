"""Rough signature tests for the 11 record claims and the ride-along tests.

Each test reads one median-path projection (and, where a test needs it, the Monte Carlo
success probability or a simple fix run on the same record). Thresholds follow the
Benchmark record tab of Part 3; "in X% of paths" conditions are read off the median path,
which is the main simplification against the real mccheck.
"""

from __future__ import annotations

from . import rules as R
from .project import Options, project, success_probability
from .sampler import Screen

FIELDS_READ = {
    "income_valley": [
        "retirement_year",
        "ss_age",
        "birth_year",
        "balance_pre",
        "balance_taxable",
        "expenses",
        "health_expenses",
        "filing_status",
        "state",
    ],
    "catch_up_gap": [
        "birth_year",
        "retirement_year",
        "salary",
        "spouse_salary_share",
        "contribution_pre",
        "contribution_roth",
        "contributions_taxable",
    ],
    "bracket_usage": [
        "balance_pre",
        "balance_roth",
        "balance_taxable",
        "expenses",
        "health_expenses",
        "ss_income",
        "ss_age",
        "birth_year",
        "filing_status",
        "state",
    ],
    "capacity_room": [
        "birth_year",
        "retirement_year",
        "salary",
        "spouse_salary_share",
        "contribution_pre",
        "contribution_roth",
        "contributions_taxable",
    ],
    "capacity_overflow": [
        "salary",
        "spouse_salary_share",
        "birth_year",
        "retirement_year",
        "contribution_pre",
        "contribution_roth",
        "contributions_taxable",
        "match_percent",
        "profit_share_percent",
    ],
    "shortfall_risk": [
        "balance_pre",
        "balance_roth",
        "balance_taxable",
        "balance_hsa",
        "contribution_pre",
        "contribution_roth",
        "contribution_hsa",
        "contributions_taxable",
        "expenses",
        "health_expenses",
        "ss_income",
        "ss_age",
        "planning_year",
        "target_asset_mix",
    ],
    "rmd_pressure": [
        "birth_year",
        "balance_pre",
        "contribution_pre",
        "match_percent",
        "profit_share_percent",
        "retirement_year",
        "ss_income",
        "expenses",
        "inherited_ira_balance",
        "filing_status",
    ],
    "roth_phaseout": [
        "salary",
        "contribution_pre",
        "contribution_roth",
        "contribution_hsa",
        "filing_status",
        "retirement_year",
        "backdoor_roth_available",
    ],
    "inherited_10yr": [
        "inherited_ira_balance",
        "original_owner_birth_year",
        "original_owner_deceased_year",
        "birth_year",
        "salary",
        "retirement_year",
        "filing_status",
    ],
    "early_access": [
        "retirement_year",
        "birth_year",
        "balance_taxable",
        "balance_roth",
        "balance_pre",
        "expenses",
        "health_expenses",
    ],
    "income_floor_gap": [
        "ss_income",
        "ss_age",
        "expenses",
        "health_expenses",
        "balance_pre",
        "balance_taxable",
        "balance_roth",
        "planning_year",
        "annuity_ok",
    ],
    "median_shortfall": [
        "salary",
        "retirement_year",
        "birth_year",
        "ss_income",
        "ss_age",
        "expenses",
        "health_expenses",
        "balance_pre",
        "balance_roth",
        "balance_taxable",
        "balance_hsa",
        "contribution_pre",
        "contributions_taxable",
        "planning_year",
    ],
    "low_savings_rate": [
        "salary",
        "retirement_year",
        "contribution_pre",
        "contribution_roth",
        "contribution_hsa",
        "contributions_taxable",
        "match_percent",
        "profit_share_percent",
    ],
    "elevated_spending": ["retirement_year", "expenses", "health_expenses", "salary", "ss_income"],
    "low_balance": [
        "retirement_year",
        "birth_year",
        "salary",
        "balance_pre",
        "balance_roth",
        "balance_taxable",
        "balance_hsa",
    ],
    "underfunded_bridge": [
        "retirement_year",
        "ss_age",
        "birth_year",
        "balance_pre",
        "balance_roth",
        "balance_taxable",
        "expenses",
        "health_expenses",
    ],
    "underfunded_early_retirement": [
        "retirement_year",
        "birth_year",
        "balance_taxable",
        "balance_hsa",
        "balance_pre",
        "expenses",
        "health_expenses",
    ],
    "ss_bridge": [
        "ss_age",
        "ss_income",
        "birth_year",
        "retirement_year",
        "balance_taxable",
        "balance_pre",
        "expenses",
        "health_expenses",
        "planning_year",
    ],
}
CLAIM_TESTS = list(FIELDS_READ)
RIDE_ALONG = ["tax_torpedo", "irmaa_cross", "niit", "hsa_gap", "earnings_test"]


class Ctx:
    """One drawn record, its median projection and lazily computed extras."""

    def __init__(self, values: dict, hidden: dict):
        self.raw = values
        self.missing = {k for k, v in values.items() if v is None and ("_" + k) in hidden}
        self.rec = {k: (hidden["_" + k] if k in self.missing else v) for k, v in values.items()}
        self.st = "mfj" if self.rec["filing_status"] == "married" else "single"
        self.res = project(self.rec)
        self.screen = Screen(self.rec, {}, set())
        self._success = None

    @property
    def success(self):
        if self._success is None:
            self._success = success_probability(self.res)
        return self._success

    def rows(self, retired_only=False):
        return [r for r in self.res.rows if not (retired_only and r["working"])]

    def row(self, y):
        for r in self.res.rows:
            if r["year"] == y:
                return r
        return None

    def top(self, rate):
        for upper, r in R.BRACKETS[self.st]:
            if r == rate:
                return upper
        raise KeyError(rate)


def _gain(base, alt, pct):
    scale = max(abs(base), 1.0)
    return (alt - base) / scale >= pct


def income_valley(c: Ctx):
    rec = c.rec
    first_claim = min(
        c.screen.claim_year(),
        int(rec["spouse_birth_year"] + rec["ss_age"]) if rec.get("spouse_birth_year") else 9999,
    )
    rmd_start = c.screen.rmd_start_year()
    room_top = c.top(0.12) - 40000
    valley = [
        r for r in c.rows(True) if r["year"] < min(first_claim, rmd_start) and r["ti"] <= room_top
    ]
    rmd_rows = [r for r in c.res.rows if r["rmd"] > 0][:3]
    if len(valley) < 3 or not rmd_rows:
        return False, f"{len(valley)} valley years"
    jump = sum(r["emr"] for r in rmd_rows) / len(rmd_rows) - sum(r["emr"] for r in valley) / len(
        valley
    )
    return jump >= 0.10, f"{len(valley)} valley years, RMD-year jump {jump:.2f}"


def catch_up_gap(c: Ctx):
    if c.rec["retirement_year"] < 2026:
        return False, "retired"
    gap = c.screen.catch_up_room()
    return gap >= 5000 and c.rec["contributions_taxable"] >= gap, f"gap {gap:.0f}"


def bracket_usage(c: Ctx):
    hits, boundary = 0, None
    for r in c.rows(True):
        if r["pre_d"] <= 0:
            continue
        for rate in (0.12, 0.24):
            b = c.top(rate)
            excess = r["ti"] - b
            if excess >= 5000 and r["ti"] - r["pre_d"] < b:
                other = r["start"]["roth"] + r["start"]["taxable"]
                if other >= excess:
                    hits += 1
                    boundary = boundary or b
    if hits < 2:
        return False, f"{hits} crossing years"
    fix = project(c.rec, Options(cap_pretax_at=boundary - 1000))
    return _gain(
        c.res.objective, fix.objective, 0.005
    ), f"{hits} crossing years, fix {fix.objective - c.res.objective:+.0f}"


def capacity_room(c: Ctx):
    if c.rec["retirement_year"] < 2026:
        return False, "retired"
    room = c.screen.base_room()
    if room < 5000 or c.rec["contributions_taxable"] < room:
        return False, f"room {room:.0f}"
    # the fix fills the room with whichever deferral type does better
    pre = project(c.rec, Options(extra_pretax_deferral=room))
    roth = project(c.rec, Options(extra_roth_deferral=room))
    best = max(pre.objective, roth.objective)
    kind = "pre-tax" if pre.objective >= roth.objective else "Roth"
    gained = _gain(c.res.objective, best, 0.005)
    return gained, f"room {room:.0f}, {kind} fix {best - c.res.objective:+.0f}"


def capacity_overflow(c: Ctx):
    rec, s = c.rec, c.screen
    if rec["retirement_year"] < 2026:
        return False, "retired"
    at_limit = (
        rec["contribution_pre"] >= s.pretax_limit(2026) - 500
        and rec["contribution_pre"] + rec["contribution_roth"]
        >= s.household_deferral_limit(2026) - 500
    )
    no_roth = rec["contribution_roth"] <= s.required_roth_catch_up(2026) + 500
    switch_tax = c.row(2026)["emr"] * rec["contribution_pre"]
    years = rec["retirement_year"] - 2025
    if not (at_limit and no_roth and rec["contributions_taxable"] >= switch_tax and years >= 5):
        return False, f"at_limit={at_limit} no_roth={no_roth} years={years}"
    fix = project(rec, Options(switch_to_roth=True))
    return _gain(
        c.res.objective, fix.objective, 0.01
    ), f"fix {fix.objective - c.res.objective:+.0f}"


def shortfall_risk(c: Ctx):
    return c.success < 0.75, f"success {c.success:.2f}"


def rmd_pressure(c: Ctx):
    rmd_rows = [r for r in c.res.rows if r["rmd"] > 0][:3]
    if not rmd_rows:
        return False, "no RMD years"
    today = c.row(2026)["emr"]
    jump = sum(r["emr"] for r in rmd_rows) / len(rmd_rows) - today
    in_24 = any(r["ti"] > c.top(0.22) for r in rmd_rows)
    tier = any(r["magi"] > R.IRMAA_TIERS[c.st][0] for r in rmd_rows)
    return jump >= 0.10 or in_24 or tier, f"jump {jump:.2f} 24%={in_24} irmaa={tier}"


def roth_phaseout(c: Ctx):
    if c.rec["retirement_year"] < 2026:
        return False, "retired"
    magi = c.row(2026)["magi"]
    start = R.ROTH_PHASEOUT[c.st][0]
    return magi >= start - 10000, f"MAGI {magi:.0f}"


def inherited_10yr(c: Ctx):
    rec = c.rec
    if not rec.get("inherited_ira_balance") or rec.get("original_owner_deceased_year") is None:
        return False, "no inherited IRA"
    if rec["original_owner_deceased_year"] < 2020 or c.screen.eligible_beneficiary():
        return False, "stretch rules"
    fix = project(rec, Options(inherited_even=True))
    ratio = c.res.lifetime_tax / max(fix.lifetime_tax, 1)
    return ratio >= 1.05, f"lifetime tax +{(ratio - 1) * 100:.1f}%"


def early_access(c: Ctx):
    rec = c.rec
    if rec["retirement_year"] + 1 - rec["birth_year"] >= 59.5:
        return False, "retires after 59.5"
    bad = [r for r in c.rows(True) if r["age"] < 59.5 and (r["penalty"] > 0 or r["unmet"] > 0)]
    return bool(bad), f"{len(bad)} short years before 59.5"


def ss_bridge(c: Ctx):
    rec = c.rec
    if rec["ss_age"] > 65:
        return False, "claims after 65"
    fix = project(rec, Options(claim_age=70.0))
    fix_success = success_probability(fix)
    ok = fix.objective > c.res.objective and fix_success >= c.success - 0.005
    return (
        ok,
        f"fix {fix.objective - c.res.objective:+.0f}, success {c.success:.2f}->{fix_success:.2f}",
    )


FLOOR_LINE = 0.50  # guaranteed income under half of spending
FLOOR_TARGET = 0.60  # the fix tops guaranteed income up to this share
MAX_PREMIUM_SHARE = 0.25  # of investable assets at purchase


def floor_fix(c: Ctx):
    """Delay Social Security to 70 if claiming earlier, then (if annuities are allowed) buy an
    inflation-adjusted annuity that lifts guaranteed income to 60% of spending, with at most a
    quarter of investable assets. Returns the fix projection, or None if there is nothing to do."""
    from . import annuity as A

    rec = c.rec
    spend = rec["expenses"] + rec["health_expenses"]
    claim = max(rec["ss_age"], 70.0)
    ss70 = (
        rec["ss_income"]
        * R.claim_factor(claim, rec["birth_year"])
        / R.claim_factor(rec["ss_age"], rec["birth_year"])
    )
    year = c.screen.first_retired_year()
    income = 0.0
    if rec.get("annuity_ok", True):
        start = c.row(year)["start"]
        investable = start["pre"] + start["taxable"] + start["roth"]
        a1 = year - rec["birth_year"]
        a2 = year - rec["spouse_birth_year"] if rec.get("spouse_birth_year") else None
        cap = MAX_PREMIUM_SHARE * investable * A.payout_rate(a1, a2)
        income = max(0.0, min(FLOOR_TARGET * spend - ss70, cap))
    if claim == rec["ss_age"] and income <= 0:
        return None
    return project(rec, Options(claim_age=claim, annuity_income=income, annuity_year=year))


def income_floor_gap(c: Ctx):
    rec = c.rec
    coverage = rec["ss_income"] / (rec["expenses"] + rec["health_expenses"])
    if coverage >= FLOOR_LINE:
        return False, f"coverage {coverage:.0%}"
    if c.success >= 0.85:
        return False, f"coverage {coverage:.0%}, success {c.success:.2f} on target"
    fix = floor_fix(c)
    if fix is None:
        return False, "no fix available"
    after = success_probability(fix)
    return after >= c.success + 0.05, (
        f"coverage {coverage:.0%}, success {c.success:.2f}->{after:.2f}, "
        f"premium {fix.annuity_premium:,.0f}"
    )


# ---------------------------------------------------------------- shortfall drivers
SAVINGS_LINE = 0.15  # total saving, employer money included, as a share of salary
SPENDING_LINE = 0.80  # Fidelity standard replacement target
SAVINGS_NEED_LINE = 0.45  # share of income savings must replace at the standard target
BALANCE_LINE = 0.75  # share of the age multiple (1x at 30 ... 10x at 67)
FIX_SHARE = 0.5  # a fix "works" when it at least halves the median-path shortfall


def depletion_year(res, planning_year):
    for r in res.rows:
        if r["unmet"] > 1 and r["year"] < planning_year:
            return r["year"]
    return None


def _fix_works(c: Ctx, *fixes):
    base = c.res.shortfall
    best = min(f.shortfall for f in fixes)
    return best <= FIX_SHARE * base, best


def median_shortfall(c: Ctx):
    y = depletion_year(c.res, c.rec["planning_year"])
    if y is None:
        return False, "lasts to the planning year"
    return True, f"runs out in {y} (age {y - c.rec['birth_year']})"


def _shortfall_gate(c: Ctx):
    y = depletion_year(c.res, c.rec["planning_year"])
    return y, (f"runs out at {y - c.rec['birth_year']}" if y else "no median shortfall")


# The five cause tests diagnose households still working in 2026 (retirement_year is the
# last year with wages); a retiree's spending against a last salary is shortfall_risk's job.
def _retired(c: Ctx):
    return c.rec["retirement_year"] < 2026


def low_savings_rate(c: Ctx):
    rec = c.rec
    if _retired(c):
        return False, "retired"
    rate = c.screen.savings_rate()
    if rate >= SAVINGS_LINE:
        return False, f"saving {rate:.0%}"
    y, why = _shortfall_gate(c)
    if y is None:
        return False, f"saving {rate:.0%}, {why}"
    fix = project(rec, Options(extra_taxable_saving=(SAVINGS_LINE - rate) * rec["salary"]))
    ok, left = _fix_works(c, fix)
    return ok, f"saving {rate:.0%}, {why}, fix leaves {left:,.0f} of {c.res.shortfall:,.0f}"


def elevated_spending(c: Ctx):
    rec = c.rec
    if _retired(c):
        return False, "retired"
    ratio, need = c.screen.spending_ratio(), c.screen.savings_need_ratio()
    if ratio <= SPENDING_LINE or need <= SAVINGS_NEED_LINE:
        return False, f"spending {ratio:.0%} of salary, savings must cover {need:.0%}"
    y, why = _shortfall_gate(c)
    if y is None:
        return False, f"spending {ratio:.0%}, {why}"
    spend = rec["expenses"] + rec["health_expenses"]
    target = min(
        spend,
        SPENDING_LINE * rec["salary"],
        rec["ss_income"] + SAVINGS_NEED_LINE * rec["salary"],
    )
    fix = project(rec, Options(spend_override=target))
    ok, left = _fix_works(c, fix)
    return ok, f"spending {ratio:.0%}, {why}, fix leaves {left:,.0f} of {c.res.shortfall:,.0f}"


def low_balance(c: Ctx):
    rec = c.rec
    if _retired(c):
        return False, "retired"
    ratio = c.screen.balance_ratio()
    if ratio >= BALANCE_LINE:
        return False, f"balance {ratio:.0%} of the age multiple"
    y, why = _shortfall_gate(c)
    if y is None:
        return False, f"balance {ratio:.0%}, {why}"
    fixes = [
        project(rec, Options(extra_taxable_saving=0.05 * rec["salary"])),
        project(rec, Options(retire_later=2)),
    ]
    ok, left = _fix_works(c, *fixes)
    return ok, f"balance {ratio:.0%}, {why}, fix leaves {left:,.0f} of {c.res.shortfall:,.0f}"


def underfunded_bridge(c: Ctx):
    rec, s = c.rec, c.screen
    if _retired(c):
        return False, "retired"
    bridge = s.bridge_years()
    if bridge < 3:
        return False, f"{bridge} bridge years"
    y, why = _shortfall_gate(c)
    if y is None:
        return False, f"{bridge} bridge years, {why}"
    if y > s.claim_year() + 5:
        return False, f"{bridge} bridge years, but runs out well after claiming ({y})"
    first_age = s.first_retired_year() - rec["birth_year"]
    fixes = [
        project(rec, Options(retire_later=min(bridge, 3))),
        project(rec, Options(claim_age=float(max(62, first_age)))),
    ]
    ok, left = _fix_works(c, *fixes)
    return ok, f"{bridge} bridge years, {why}, fix leaves {left:,.0f} of {c.res.shortfall:,.0f}"


def underfunded_early_retirement(c: Ctx):
    rec, s = c.rec, c.screen
    if _retired(c):
        return False, "retired"
    ret_age = s.retirement_age()
    first_age = s.first_retired_year() - rec["birth_year"]
    if ret_age >= 55 or first_age >= 59.5:
        return False, f"separates at {ret_age}"
    penalised = [r for r in c.rows(True) if r["age"] < 59.5 and r["penalty"] > 0]
    if not penalised:
        return False, f"separates at {ret_age}, no penalized years"
    y, why = _shortfall_gate(c)
    if y is None:
        return False, f"{len(penalised)} penalized years, {why}"
    fix = project(rec, Options(retire_later=55 - ret_age))
    ok, left = _fix_works(c, fix)
    return ok, (
        f"{len(penalised)} penalized years, {why}, fix leaves {left:,.0f} of {c.res.shortfall:,.0f}"
    )


def tax_torpedo(c: Ctx):
    n = sum(
        1 for r in c.res.rows if r["ss"] > 0 and r["bracket"] > 0 and r["emr"] >= 1.5 * r["bracket"]
    )
    return n >= 3, f"{n} torpedo years"


def irmaa_cross(c: Ctx):
    """A lumpy event (MAGI up $10,000+ on the year, such as RMDs starting or a gain)
    crosses a tier by less than $5,000. Gradual drift over a tier is not counted."""
    prev = None
    for r in c.res.rows:
        if r["age"] >= 63 and prev is not None and r["magi"] - prev >= 10000:
            for t in R.IRMAA_TIERS[c.st]:
                if 0 < r["magi"] - t < 5000:
                    return True, f"{r['year']} crosses {t} by {r['magi'] - t:.0f}"
        prev = r["magi"]
    return False, ""


def niit(c: Ctx):
    n = sum(1 for r in c.res.rows if r["niit"] > 0 and r["gains"] > 0)
    return n > 0, f"{n} years"


def hsa_gap(c: Ctx):
    rec = c.rec
    if (
        rec["retirement_year"] < 2026
        or not rec["contribution_hsa"]
        or 2026 - rec["birth_year"] >= 65
    ):
        return False, ""
    gap = c.screen.hsa_limit() - rec["contribution_hsa"]
    return gap >= 1000, f"gap {gap:.0f}"


def earnings_test(c: Ctx):
    n = sum(1 for r in c.res.rows if r["withheld"] > 0)
    return n > 0, f"{n} years withheld"


TESTS = {name: globals()[name] for name in CLAIM_TESTS + RIDE_ALONG}


def run_all(c: Ctx) -> dict:
    out = {}
    for name, fn in TESTS.items():
        if name in FIELDS_READ and any(f in c.missing for f in FIELDS_READ[name]):
            out[name] = ("needs_data", "missing " + ",".join(sorted(c.missing)))
            continue
        fired, detail = fn(c)
        out[name] = (bool(fired), detail)
    return out
