"""Draw records from a range spec: the range language, the screen functions in the
skill's SKILL.md, and constraint redraws."""

from __future__ import annotations

import math
from functools import cached_property

import numpy as np

from . import rules as R
from . import tax

YEAR_FIELDS = {
    "retirement_year",
    "planning_year",
    "birth_year",
    "spouse_birth_year",
    "original_owner_birth_year",
    "original_owner_deceased_year",
}
G = 0.026  # screen real growth


class Pending(Exception):
    """A name is not drawn yet."""


class Screen:
    """The screen functions, bound to one record. Field reads raise Pending until drawn."""

    def __init__(self, values: dict, helpers: dict, pending: set):
        self.v, self.h, self.pending = values, helpers, pending

    # ------------------------------------------------------------ access
    def f(self, name):
        if name in self.pending:
            raise Pending(name)
        val = self.v.get(name)
        if val is None and ("_" + name) in self.h:  # P8: the hidden value stands in
            return self.h["_" + name]
        return val

    def married(self):
        return self.f("filing_status") == "married"

    def status(self):
        return "mfj" if self.married() else "single"

    # ------------------------------------------------------------ people and limits
    def age(self, y):
        return y - self.f("birth_year")

    def spouse_age(self, y):
        b = self.f("spouse_birth_year")
        return None if b is None else y - b

    def person_age(self, p, y):
        return self.age(y) if p == "p1" else self.spouse_age(y)

    def fra(self):
        return R.fra(self.f("birth_year"))

    def claim_year(self):
        return math.floor(self.f("birth_year") + self.f("ss_age"))

    def claim_factor(self, a):
        return R.claim_factor(a, self.f("birth_year"))

    def implied_household_pia(self):
        return self.f("ss_income") / 12 / self.claim_factor(self.f("ss_age"))

    def catch_up_amount(self, a):
        return R.catch_up(int(a))

    def deferral_limit(self, a):
        return R.DEFERRAL + R.catch_up(int(a))

    def earner_salary(self, p):
        s = self.f("spouse_salary_share") or 0
        sal = self.f("salary") or 0
        if not self.married():
            return sal if p == "p1" else 0
        return sal * (1 - s) if p == "p1" else sal * s

    def earners(self):
        return [p for p in ("p1", "p2") if self.earner_salary(p) > 0]

    def household_deferral_limit(self, y):
        return sum(
            min(self.deferral_limit(self.person_age(p, y)), self.earner_salary(p))
            for p in self.earners()
        )

    def roth_catch_up_required(self, p):
        a = self.person_age(p, 2026)
        return a is not None and a >= 50 and self.earner_salary(p) > R.ROTH_CATCH_UP_WAGES

    def pretax_limit(self, y):
        tot = 0.0
        for p in self.earners():
            cu = 0 if self.roth_catch_up_required(p) else R.catch_up(self.person_age(p, y))
            tot += min(self.earner_salary(p), R.DEFERRAL + cu)
        return tot

    def required_roth_catch_up(self, y):
        tot = 0.0
        for p in self.earners():
            if self.roth_catch_up_required(p):
                tot += min(
                    R.catch_up(self.person_age(p, y)), max(0.0, self.earner_salary(p) - R.DEFERRAL)
                )
        return tot

    def earner_deferrals(self):
        total = (self.f("contribution_pre") or 0) + (self.f("contribution_roth") or 0)
        lims = {
            p: min(self.deferral_limit(self.person_age(p, 2026)), self.earner_salary(p))
            for p in self.earners()
        }
        s = sum(lims.values()) or 1
        return {p: total * lim / s for p, lim in lims.items()}

    def base_room(self):
        d = self.earner_deferrals()
        return max([max(0.0, R.DEFERRAL - v) for v in d.values()] or [0.0])

    def catch_up_room(self):
        d = self.earner_deferrals()
        rooms = [
            max(0.0, self.deferral_limit(self.person_age(p, 2026)) - max(R.DEFERRAL, v))
            for p, v in d.items()
            if self.person_age(p, 2026) >= 50
        ]
        return max(rooms or [0.0])

    def hsa_limit(self):
        base = R.HSA["mfj"] if self.married() else R.HSA["single"]
        n55 = sum(
            1
            for p in ("p1", "p2")
            if (self.person_age(p, 2026) or 0) >= 55 and (p == "p1" or self.married())
        )
        return base + R.HSA_CATCH_UP * n55

    def age_59_5_year(self):
        return self.f("birth_year") + 59

    def first_retired_year(self):
        return max(2026, self.f("retirement_year") + 1)

    def runway_years(self):
        return self.f("balance_taxable") / (self.f("expenses") + self.f("health_expenses"))

    def need(self, y):
        ss = self.f("ss_income") if y >= self.claim_year() else 0
        return self.f("expenses") + self.f("health_expenses") - ss

    def rmd_start_year(self):
        b = self.f("birth_year")
        return b + R.rmd_start_age(b)

    def sustainable_rate(self, n):
        return G / (1 - (1 + G) ** -n)

    # ------------------------------------------------------------ inherited IRA
    def owner_rmd_age(self):
        b = self.f("original_owner_birth_year")
        if b < 1949:
            return 70.5
        if b <= 1950:
            return 72
        if b <= 1959:
            return 73
        return 75

    def owner_rmds_begun(self):
        return (
            self.f("original_owner_deceased_year")
            >= self.f("original_owner_birth_year") + math.ceil(self.owner_rmd_age()) + 1
        )

    def eligible_beneficiary(self):
        return self.f("birth_year") - self.f("original_owner_birth_year") <= 10

    def ten_year_deadline(self):
        return self.f("original_owner_deceased_year") + 10

    # ------------------------------------------------------------ screen projection
    def _all_drawn(self):
        if self.pending:
            raise Pending(next(iter(self.pending)))

    @cached_property
    def proj(self):
        self._all_drawn()
        f = self.f
        end = f("planning_year")
        pre, roth, taxable, hsa = (
            f("balance_pre"),
            f("balance_roth"),
            f("balance_taxable"),
            f("balance_hsa"),
        )
        inh = f("inherited_ira_balance") or 0
        has_owner = (
            f("original_owner_birth_year") is not None
            and f("original_owner_deceased_year") is not None
        )
        sal = f("salary")
        rows = {}
        for y in range(2026, end + 1):
            start = dict(pre=pre, roth=roth, taxable=taxable, hsa=hsa, inh=inh)
            working = y <= f("retirement_year")
            # inherited distribution
            inh_d = 0.0
            if inh > 0 and has_owner:
                if not self.eligible_beneficiary() and y >= self.ten_year_deadline():
                    inh_d = inh
                elif self.owner_rmds_begun() or self.eligible_beneficiary():
                    inh_d = inh / max(1.0, 84 - self.age(y))
            inh -= inh_d
            yield_ = 0.02 * taxable
            rmd = pre / R.ult(self.age(y)) if y >= self.rmd_start_year() else 0.0
            pre -= rmd
            gains = pre_d = 0.0
            wages_net = 0.0
            unmet = 0.0
            if working:
                pre += (
                    f("contribution_pre") + (f("match_percent") + f("profit_share_percent")) * sal
                )
                roth += f("contribution_roth")
                taxable += f("contributions_taxable")
                if self.age(y) < 65:
                    hsa += f("contribution_hsa")
                wages_net = (
                    sal - f("contribution_pre") - (f("contribution_hsa") if self.age(y) < 65 else 0)
                )
            else:
                rem = max(0.0, self.need(y) - rmd - inh_d)
                d = min(taxable, rem)
                taxable -= d
                gains = 0.30 * d
                rem -= d
                if rem > 0:
                    pre_d = min(pre, 1.15 * rem)
                    pre -= pre_d
                    rem -= pre_d / 1.15
                if rem > 0:
                    d = min(roth, rem)
                    roth -= d
                    rem -= d
                if rem > 0:
                    d = min(hsa, rem)
                    hsa -= d
                    rem -= d
                unmet = max(0.0, rem)
            ss = f("ss_income") if y >= self.claim_year() else 0.0
            other = wages_net + pre_d + rmd + inh_d + yield_ + gains
            tss, prov = tax.taxable_social_security(other, ss, self.status(), 1.0)
            agi = other + tss
            n65 = sum(
                1
                for p in ("p1", "p2")
                if (self.person_age(p, y) or 0) >= 65 and (p == "p1" or self.married())
            )
            st = self.status()
            ded = R.STANDARD_DEDUCTION[st] + R.ADDITIONAL_65[st] * n65
            if 2025 <= y <= 2028 and n65:
                ded += max(
                    0.0, R.SENIOR_DEDUCTION * n65 - 0.06 * max(0.0, agi - R.SENIOR_PHASEOUT[st])
                )
            rows[y] = dict(
                start=start,
                ti=max(0.0, agi - ded),
                agi=agi,
                ded=ded,
                tss=tss,
                prov=prov,
                inh_d=inh_d,
                rmd=rmd,
                unmet=unmet,
            )
            pre, roth, taxable, hsa, inh = (x * (1 + G) for x in (pre, roth, taxable, hsa, inh))
        return rows

    def _row(self, y):
        rows = self.proj
        return rows[min(max(y, 2026), max(rows))]

    def est_taxable_income(self, y):
        return self._row(y)["ti"]

    def est_magi(self, y):
        return self._row(y)["agi"]

    def deductions(self, y):
        return self._row(y)["ded"]

    def provisional_income(self, y):
        return self._row(y)["prov"]

    def taxable_ss(self, y):
        return self._row(y)["tss"]

    def inherited_rmd(self, y):
        return self._row(y)["inh_d"]

    def marginal_bracket(self, y):
        _, rate = tax.ordinary_tax(self.est_taxable_income(y), self.status())
        return rate

    def switch_tax(self):
        return self.marginal_bracket(2026) * self.f("contribution_pre")

    def _exhausted(self, acct):
        for y, r in self.proj.items():
            if r["start"][acct] <= 1:
                return y
        return self.f("planning_year") + 1

    def taxable_exhausted_year(self):
        return self._exhausted("taxable")

    def pretax_exhausted_year(self):
        return self._exhausted("pre")

    def roth_exhausted_year(self):
        return self._exhausted("roth")

    def projected_pre(self, y):
        return self._row(y)["start"]["pre"]

    def investable(self, y):
        s = self._row(y)["start"]
        return 0.85 * s["pre"] + s["taxable"] + s["roth"] + s["hsa"]

    def bridge_cost(self):
        return self.f("ss_income") * max(0, self.claim_year() - self.first_retired_year())

    def withdrawal_rate(self):
        need = max(0.0, self.f("expenses") + self.f("health_expenses") - self.f("ss_income"))
        base = self.investable(self.first_retired_year()) - self.bridge_cost()
        return need / base if base > 0 else 9.99

    def funded_ratio(self):
        n = self.f("planning_year") - self.first_retired_year() + 1
        return self.withdrawal_rate() / self.sustainable_rate(max(n, 1))

    def rmd_year_magi(self):
        y = self.rmd_start_year()
        s = self._row(y)["start"]
        return s["pre"] / R.ult(self.age(y)) + 0.85 * self.f("ss_income") + 0.02 * s["taxable"]

    def valley_years(self):
        start = self.first_retired_year()
        end = min(self.claim_year(), self.rmd_start_year())
        return max(0, min(end - start, self.runway_years()))

    def magi_2026(self):
        if self.f("retirement_year") >= 2026:
            return (
                self.f("salary")
                - self.f("contribution_pre")
                - self.f("contribution_hsa")
                + 0.02 * self.f("balance_taxable")
                + self.inherited_rmd(2026)
            )
        return self.est_magi(2026)

    def guaranteed_coverage(self):
        return self.f("ss_income") / (self.f("expenses") + self.f("health_expenses"))

    def annuity_payout_rate(self, y):
        from . import annuity as A

        sp = self.spouse_age(y) if self.married() else None
        return A.payout_rate(self.age(y), sp)

    # ------------------------------------------------------------ shortfall drivers
    def savings_rate(self):
        """All yearly saving, employer money included, as a share of salary (0 if retired)."""
        if self.f("retirement_year") < 2026 or not self.f("salary"):
            return 0.0
        sal = self.f("salary")
        employee = (
            self.f("contribution_pre")
            + self.f("contribution_roth")
            + self.f("contribution_hsa")
            + self.f("contributions_taxable")
        )
        employer = (self.f("match_percent") + self.f("profit_share_percent")) * sal
        return (employee + employer) / sal

    def multiple_target(self, a):
        """Savings-to-salary guideline: 1x at 30, 3x at 40, 6x at 50, 8x at 60, 10x at 67."""
        pts = [(22, 0.0), (30, 1.0), (40, 3.0), (50, 6.0), (60, 8.0), (67, 10.0)]
        if a <= pts[0][0]:
            return 0.0
        for (a0, m0), (a1, m1) in zip(pts, pts[1:], strict=False):
            if a <= a1:
                return m0 + (m1 - m0) * (a - a0) / (a1 - a0)
        return 10.0

    def salary_multiple(self):
        sal = self.f("salary") or 1.0
        bal = (
            self.f("balance_pre")
            + self.f("balance_roth")
            + self.f("balance_taxable")
            + self.f("balance_hsa")
        )
        return bal / sal

    def balance_ratio(self):
        """salary_multiple() against the guideline for age in 2026."""
        target = self.multiple_target(self.age(2026))
        return self.salary_multiple() / target if target else 9.99

    def spending_ratio(self):
        return (self.f("expenses") + self.f("health_expenses")) / (self.f("salary") or 1.0)

    def savings_need_ratio(self):
        need = self.f("expenses") + self.f("health_expenses") - self.f("ss_income")
        return need / (self.f("salary") or 1.0)

    def bridge_years(self):
        return max(0, self.claim_year() - self.first_retired_year())

    def retirement_age(self):
        return self.f("retirement_year") - self.f("birth_year")

    def median_depletion_year(self):
        """First year the screen projection cannot meet spending (planning_year + 1 if none)."""
        for y, r in self.proj.items():
            if r["unmet"] > 1:
                return y
        return self.f("planning_year") + 1

    def penalty_free_years(self):
        s = self._row(self.first_retired_year())["start"]
        h = self.f("health_expenses")
        return (s["taxable"] + min(s["hsa"], h)) / (self.f("expenses") + h)


SCREEN_NAMES = [
    n
    for n in dir(Screen)
    if not n.startswith("_")
    and n not in ("f", "married", "status", "person_age", "earners", "earner_deferrals", "proj")
]
SAFE = {
    "min": min,
    "max": max,
    "abs": abs,
    "round": round,
    "floor": math.floor,
    "ceil": math.ceil,
    "p1": "p1",
    "p2": "p2",
    "True": True,
    "False": False,
    "None": None,
    "true": True,
    "false": False,
}


class Namespace(dict):
    def __init__(self, screen: Screen, values: dict, helpers: dict, pending: set):
        super().__init__()
        self.s, self.values, self.helpers, self.pending = screen, values, helpers, pending

    def __missing__(self, key):
        if key in SAFE:
            return SAFE[key]
        if key in SCREEN_NAMES:
            return getattr(self.s, key)
        if key in self.pending:
            raise Pending(key)
        if key in self.helpers:
            return self.helpers[key]
        if key in self.values:
            return self.values[key]
        raise NameError(key)


def _draw_leaf(leaf, rng, ns):
    if "fixed" in leaf:
        return leaf["fixed"]
    if "uniform" in leaf:
        lo, hi = leaf["uniform"]
        return float(rng.uniform(lo, hi))
    if "uniform_int" in leaf:
        lo, hi = leaf["uniform_int"]
        return int(rng.integers(lo, hi + 1))
    if "choice" in leaf:
        opts = leaf["choice"]
        i = rng.choice(len(opts), p=leaf.get("weights"))
        return opts[int(i)]
    if "from" in leaf:
        base = ns[leaf["from"]]
        if "times" in leaf:
            return base * float(rng.uniform(*leaf["times"]))
        return base + float(rng.uniform(*leaf["plus"]))
    if "expr" in leaf:
        return eval(leaf["expr"], {"__builtins__": {}}, ns)  # noqa: S307 - our own spec files
    if "missing" in leaf:
        return None
    raise ValueError(f"unknown leaf {leaf}")


def draw_once(params: dict, rng) -> tuple[dict, dict, Screen]:
    fields, helpers = params["fields"], params.get("helpers") or {}
    values: dict = {}
    hvals: dict = {}
    pending = set(fields) | set(helpers)
    screen = Screen(values, hvals, pending)
    ns = Namespace(screen, values, hvals, pending)
    order = list(helpers) + list(fields)
    while pending:
        progress = False
        for name in order:
            if name not in pending:
                continue
            leaf = helpers.get(name) if name in helpers else fields[name]
            try:
                val = _draw_leaf(leaf, rng, ns)
            except Pending:
                continue
            if name in YEAR_FIELDS and val is not None:
                val = int(round(val))
            (hvals if name in helpers else values)[name] = val
            pending.discard(name)
            progress = True
        if not progress:
            raise RuntimeError(f"cannot resolve {sorted(pending)} (cycle or bad reference)")
    return values, hvals, screen


def check_constraints(params, values, hvals, screen) -> list[str]:
    ns = Namespace(screen, values, hvals, set())
    failed = []
    for c in params.get("constraints") or []:
        if not eval(c, {"__builtins__": {}}, ns):  # noqa: S307
            failed.append(c)
    return failed


def sample(params: dict, n: int, seed: int, max_attempts: int = 4000):
    """Draw up to n records that meet every constraint. Returns (records, attempts, failures)
    where failures counts how often each constraint caused a redraw."""
    rng = np.random.default_rng(seed)
    out, attempts, failures = [], 0, {}
    while len(out) < n and attempts < max_attempts:
        attempts += 1
        values, hvals, screen = draw_once(params, rng)
        failed = check_constraints(params, values, hvals, screen)
        for c in failed:
            failures[c] = failures.get(c, 0) + 1
        if not failed:
            out.append((values, hvals))
    return out, attempts, failures
