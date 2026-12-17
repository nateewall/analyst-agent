# ruff: noqa: B023 - the per-year helpers close over that year's variables and run in the same year
"""Year-by-year projection of one drawn record under its current strategy, in 2026
dollars at median returns, plus a small Monte Carlo for the success probability.

This is a rough stand-in for mccheck's simulator (Build Playbook Part 4): one path at
median returns, real dollars, federal tax with the stacked effects that matter for the
claims, and a flat state rate. Options let the signature tests run each simple fix on
the same record.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from . import annuity as A
from . import rules as R
from . import tax

HEIRS_RATE = 0.24


@dataclass
class Options:
    cap_pretax_at: float | None = None  # cap pre-tax draws so taxable income stays under this
    extra_pretax_deferral: float = 0.0  # move this much of taxable saving into pre-tax (2026 $)
    extra_roth_deferral: float = 0.0  # move this much of taxable saving into Roth deferrals
    switch_to_roth: bool = False  # pre-tax deferrals go Roth; extra tax comes out of taxable saving
    claim_age: float | None = None  # override ss_age
    inherited_even: bool = False  # spread the inherited IRA evenly to the deadline
    annuity_income: float = 0.0  # real income bought with an immediate annuity
    annuity_year: int | None = None  # purchase year (paid from pre-tax first, then taxable)
    extra_taxable_saving: float = 0.0  # new saving a year while working, added to taxable
    retire_later: int = 0  # work this many more years
    spend_override: float | None = None  # total retirement spending (expenses + health)


@dataclass
class Result:
    years: list
    rows: list = field(default_factory=list)
    objective: float = 0.0
    lifetime_tax: float = 0.0
    shortfall: float = 0.0
    needs: list = field(default_factory=list)  # net withdrawals needed each year
    start_total: float = 0.0
    sigma: float = 0.1
    median_return: float = 0.03
    annuity_premium: float = 0.0
    # balances after the last plan year's growth: pre, roth, taxable, hsa, inherited
    end_balances: dict = field(default_factory=dict)


def mix_stats(mix: int) -> tuple[float, float, float, float]:
    """Real median return, log-sigma, equity yield and bond yield for target_asset_mix."""
    e = (mix + 1) / 10
    us, intl, bd = R.MARKET["us_equity"], R.MARKET["intl_equity"], R.MARKET["bonds"]
    w = np.array([0.8 * e, 0.2 * e, 1 - e])
    m = np.array([us[0], intl[0], bd[0]])
    s = np.array([us[1], intl[1], bd[1]])
    c = np.array(
        [
            [1, R.CORR_US_INTL, R.CORR_EQ_BONDS],
            [R.CORR_US_INTL, 1, R.CORR_EQ_BONDS],
            [R.CORR_EQ_BONDS, R.CORR_EQ_BONDS, 1],
        ]
    )
    mean = float(w @ m)
    var = float(w @ (np.outer(s, s) * c) @ w)
    median_nominal = (1 + mean) / math.sqrt(1 + var / (1 + mean) ** 2) - 1
    real_median = (1 + median_nominal) / (1 + R.INFLATION) - 1
    log_sigma = math.sqrt(math.log(1 + var / (1 + mean) ** 2) + R.INFLATION_VOL**2)
    eq_yield = 0.8 * us[2] + 0.2 * intl[2]
    return real_median, log_sigma, e * eq_yield, (1 - e) * bd[2]


def project(rec: dict, opt: Options | None = None) -> Result:
    opt = opt or Options()
    g = rec.get
    married = g("filing_status") == "married"
    st = "mfj" if married else "single"
    b1 = g("birth_year")
    b2 = g("spouse_birth_year") if married else None
    end = g("planning_year")
    ret_year = g("retirement_year") + opt.retire_later
    share = g("spouse_salary_share") or 0.0
    r_med, sigma, q_yield_rate, o_yield_rate = mix_stats(g("target_asset_mix"))
    state = g("state")

    pre, roth, hsa = g("balance_pre"), g("balance_roth"), g("balance_hsa")
    taxable = g("balance_taxable")
    basis = 0.70 * taxable
    inh = g("inherited_ira_balance") or 0.0
    owner_b, death = g("original_owner_birth_year"), g("original_owner_deceased_year")

    claim_age = opt.claim_age if opt.claim_age is not None else g("ss_age")
    ss_base = g("ss_income") * R.claim_factor(claim_age, b1) / R.claim_factor(g("ss_age"), b1)
    ss_split = {
        "p1": 1 - share if married and share > 0 else 1.0,
        "p2": share if married and share > 0 else 0.0,
    }
    claim_year = {"p1": math.floor(b1 + claim_age), "p2": math.floor((b2 or b1) + claim_age)}
    born = {"p1": b1, "p2": b2}
    months_held = {"p1": 0, "p2": 0}  # benefit months the earnings test has withheld so far

    def age(p, y):
        return None if born[p] is None else y - born[p]

    people = ["p1", "p2"] if married else ["p1"]
    # Years claimed before 2026, while still working and under FRA, withheld benefits too, and
    # they count toward the credit at FRA: the same test on 2026 wages and the record's own
    # retirement year (a fix cannot change the past).
    wages_2026 = {
        "p1": g("salary") * (1 - share) if married else g("salary"),
        "p2": g("salary") * share if married else 0.0,
    }
    for p in people:
        ben = ss_base * ss_split[p]
        for y in range(claim_year[p], min(2026, g("retirement_year") + 1)):
            if wages_2026[p] > R.EARNINGS_TEST and age(p, y) < R.fra(born[p]):
                w = min(ben, (wages_2026[p] - R.EARNINGS_TEST) / 2)
                months_held[p] += R.months_withheld(w, ben)
    rule55 = ret_year - b1 >= 55
    eligible = owner_b is not None and b1 - owner_b <= 10
    deadline = death + 10 if death is not None else None
    if owner_b is not None:
        oa = 70.5 if owner_b < 1949 else 72 if owner_b <= 1950 else 73 if owner_b <= 1959 else 75
        begun = death >= owner_b + math.ceil(oa) + 1
    else:
        begun = False
    slt_start = R.slt(death + 1 - b1) if death is not None else 50.0

    res = Result(years=list(range(2026, end + 1)), sigma=sigma, median_return=r_med)
    res.start_total = pre + roth + hsa + taxable + inh
    magi_hist: dict[int, float] = {}
    unmet_total = 0.0
    ann_income = 0.0  # real annuity income once bought
    ann_taxable_share = 1.0  # qualified (pre-tax) money is fully taxable; nonqualified about half
    res.annuity_premium = 0.0

    for y in res.years:
        k = y - 2026
        working = y <= ret_year
        a1 = age("p1", y)
        n65 = sum(1 for p in people if age(p, y) >= 65)
        start = dict(pre=pre, roth=roth, hsa=hsa, taxable=taxable, inh=inh)

        # --- wages and contributions
        sal = g("salary") * (1.0 if g("salary_inflation_adjusted") else (1 + R.INFLATION) ** -k)
        wages = {"p1": sal * (1 - share) if married else sal, "p2": sal * share if married else 0.0}
        c_pre = c_roth = c_hsa = c_tax = employer = 0.0
        if working:
            lims = {}
            for p in people:
                if wages[p] <= 0:
                    continue
                a = age(p, y)
                rcr = age(p, 2026) >= 50 and wages[p] > R.ROTH_CATCH_UP_WAGES
                lims[p] = (
                    min(wages[p], R.DEFERRAL + (0 if rcr else R.catch_up(a))),
                    min(wages[p], R.DEFERRAL + R.catch_up(a)),
                )
            pre_cap = sum(v[0] for v in lims.values())
            all_cap = sum(v[1] for v in lims.values())
            c_pre = min(g("contribution_pre") + opt.extra_pretax_deferral, pre_cap)
            c_roth = min(
                g("contribution_roth") + opt.extra_roth_deferral, max(0.0, all_cap - c_pre)
            )
            c_tax = max(
                0.0,
                g("contributions_taxable") - opt.extra_pretax_deferral - opt.extra_roth_deferral,
            )
            c_tax += opt.extra_taxable_saving
            if opt.switch_to_roth:
                c_roth, c_pre = min(c_roth + c_pre, all_cap), 0.0
            employer = (g("match_percent") + g("profit_share_percent")) * sal
            if a1 < 65:
                c_hsa = g("contribution_hsa")

        # --- Social Security, RMD, inherited distribution, yield
        ss = 0.0
        withheld = 0.0
        for p in people:
            if y >= claim_year[p]:
                ben = ss_base * ss_split[p]
                before_fra = age(p, y) < R.fra(born[p])
                if months_held[p] and not before_fra:
                    # From FRA, SSA pays the benefit as if claimed one month later for each
                    # month withheld, so withheld benefits come back as a higher benefit.
                    credited = R.credited_claim_age(claim_age, months_held[p], born[p])
                    ben *= R.claim_factor(credited, born[p]) / R.claim_factor(claim_age, born[p])
                if wages[p] > R.EARNINGS_TEST and working and before_fra:
                    w = min(ben, (wages[p] - R.EARNINGS_TEST) / 2)
                    withheld += w
                    months_held[p] += R.months_withheld(w, ben)
                    ben -= w
                ss += ben
        rmd = pre / R.ult(a1) if a1 >= R.rmd_start_age(b1) and pre > 0 else 0.0
        inh_d = 0.0
        if inh > 0 and death is not None:
            if not eligible and y >= deadline:
                inh_d = inh
            elif opt.inherited_even and not eligible:
                inh_d = inh / (deadline - y + 1)
            elif begun or eligible:
                inh_d = inh / max(1.0, slt_start - (y - death - 1))
            inh_d = min(inh, inh_d)
        premium_paid = 0.0
        if opt.annuity_income and y == opt.annuity_year:
            rate = A.payout_rate(a1, age("p2", y) if married else None)
            premium = opt.annuity_income / rate
            from_pre = min(pre, premium)
            from_tax = min(taxable, premium - from_pre)
            premium_paid = from_pre + from_tax
            pre -= from_pre
            if taxable > 0:
                basis -= basis * from_tax / taxable
            taxable -= from_tax
            ann_income = premium_paid * rate
            ann_taxable_share = (from_pre + 0.5 * from_tax) / premium_paid if premium_paid else 1.0
            res.annuity_premium = premium_paid
        ann_tax = ann_income * ann_taxable_share
        q_yield = taxable * q_yield_rate
        o_yield = taxable * o_yield_rate

        # --- IRMAA surcharge from MAGI two years back
        irmaa_cost = 0.0
        look = magi_hist.get(y - 2)
        if look is None:
            look = (g("salary") - g("contribution_pre")) if y - 2 <= ret_year else 0.0
        tier = sum(1 for t in R.IRMAA_TIERS[st] if look > t)
        irmaa_cost = R.IRMAA_SURCHARGE[tier] * n65

        base_spend = (
            opt.spend_override
            if opt.spend_override is not None
            else g("expenses") + g("health_expenses")
        )
        spend = 0.0 if working else base_spend + irmaa_cost
        cash_in = ss + ann_income + rmd + inh_d + q_yield + o_yield

        # --- withdrawals with a tax fixed point
        def run(tax_guess, cap_room=None):
            v = dict(
                tax_d=0.0,
                pre_d=0.0,
                roth_d=0.0,
                hsa_d=0.0,
                gains=0.0,
                penalty=0.0,
                unmet=0.0,
                hsa_q=0.0,
            )
            if working:
                return v
            gap = spend + tax_guess - cash_in
            if gap <= 0:
                return v
            d = min(taxable, gap)  # taxable first
            v["tax_d"] = d
            v["gains"] = d * max(0.0, 1 - basis / taxable) if taxable > 0 else 0.0
            gap -= d
            pre_room = max(0.0, pre - rmd)
            first_pre = min(pre_room, gap) if cap_room is None else min(pre_room, gap, cap_room)
            v["pre_d"] = first_pre
            gap -= first_pre
            if gap > 0 and roth > 0:  # then Roth
                d = min(roth, gap)
                v["roth_d"] = d
                gap -= d
            if gap > 0 and pre_room - v["pre_d"] > 0:  # capped pre-tax resumes if Roth runs out
                d = min(pre_room - v["pre_d"], gap)
                v["pre_d"] += d
                gap -= d
            if gap > 0 and hsa > 0:  # HSA last
                d = min(hsa, gap)
                v["hsa_d"] = d
                v["hsa_q"] = min(d, g("health_expenses"))
                gap -= d
            v["unmet"] = max(0.0, gap)
            pen = 0.0
            if a1 < 59.5:
                if not rule55:
                    pen += 0.10 * (v["pre_d"] + rmd)
                pen += 0.10 * v["roth_d"]
            if a1 < 65:
                pen += 0.20 * (v["hsa_d"] - v["hsa_q"])
            v["penalty"] = pen
            return v

        def taxes(v):
            wage_inc = (sum(wages.values()) - c_pre - c_hsa) if working else 0.0
            ordinary = (
                wage_inc + v["pre_d"] + rmd + inh_d + o_yield + ann_tax + (v["hsa_d"] - v["hsa_q"])
            )
            qualified = q_yield + v["gains"]
            t = tax.compute(
                y, st, ordinary, qualified, ss, n65, state, nii=q_yield + o_yield + v["gains"]
            )
            return t, ordinary, qualified

        tax_total = 0.0
        converged = working
        vals = run(0.0)
        for _i in range(40):
            cap_room = None
            if opt.cap_pretax_at is not None and not working:
                t0, _, _ = taxes({**vals, "pre_d": 0.0})
                cap_room = max(0.0, opt.cap_pretax_at - t0.taxable_income)
            vals = run(tax_total, cap_room)
            t, ordinary, qualified = taxes(vals)
            new_total = 0.0 if working else t.total + vals["penalty"]
            if abs(new_total - tax_total) < 1:
                tax_total = new_total
                converged = True
                break
            tax_total = new_total
        if working:
            tax_total = t.total
        t, ordinary, qualified = taxes(vals)
        emr = tax.marginal(
            y, st, ordinary, qualified, ss, n65, state, nii=q_yield + o_yield + vals["gains"]
        )
        magi_hist[y] = t.magi

        # --- move money
        if working:
            pre += c_pre + employer
            roth += c_roth
            hsa += c_hsa
            # A fix that changes deferrals changes this year's tax; the difference comes out of
            # (or goes into) the taxable saving, so both strategies cost the same after tax.
            tax_delta = 0.0
            if opt.switch_to_roth or opt.extra_pretax_deferral:
                base_pre = min(g("contribution_pre"), pre_cap)
                base_t = tax.compute(
                    y,
                    st,
                    sum(wages.values()) - base_pre - c_hsa + o_yield + rmd + inh_d,
                    q_yield,
                    ss,
                    n65,
                    state,
                ).total
                tax_delta = t.total - base_t
            deposit = c_tax - tax_delta
            # Social Security claimed while still working (after any earnings-test withholding)
            # is saved: wages already cover the year's spending.
            taxable += max(0.0, deposit) + q_yield + o_yield + ss
            basis += max(0.0, deposit) + q_yield + o_yield + ss
            need = 0.0
        else:
            if taxable > 0:
                basis -= basis * vals["tax_d"] / taxable
            taxable -= vals["tax_d"]
            pre -= rmd + vals["pre_d"]
            roth -= vals["roth_d"]
            hsa -= vals["hsa_d"]
            surplus = cash_in - spend - tax_total
            if surplus > 0:
                taxable += surplus
                basis += surplus
            need = spend + tax_total - ss - ann_income + premium_paid
        inh -= inh_d
        if working:
            pre -= rmd
            taxable += rmd + inh_d
            basis += rmd + inh_d
        unmet_total += vals["unmet"]
        res.lifetime_tax += tax_total
        res.needs.append(need - (c_pre + c_roth + c_hsa + c_tax + employer if working else 0.0))
        res.rows.append(
            dict(
                year=y,
                age=a1,
                working=working,
                wages=sum(wages.values()),
                ss=ss,
                annuity=ann_income,
                withheld=withheld,
                rmd=rmd,
                inh_d=inh_d,
                pre_d=vals["pre_d"],
                roth_d=vals["roth_d"],
                tax_d=vals["tax_d"],
                hsa_d=vals["hsa_d"],
                gains=vals["gains"],
                ti=t.taxable_income,
                agi=t.agi,
                magi=t.magi,
                tss=t.taxable_ss,
                prov=t.provisional,
                bracket=t.bracket_rate,
                emr=emr,
                niit=t.niit,
                tax=tax_total,
                penalty=vals["penalty"],
                irmaa_tier=tier if n65 else 0,
                unmet=vals["unmet"],
                c_pre=c_pre,
                c_roth=c_roth,
                c_tax=c_tax,
                c_hsa=c_hsa,
                converged=converged,
                start=start,
            )
        )

        # --- growth (real, median), yield already taken out of taxable growth
        pre, roth, hsa, inh = (max(0.0, x) * (1 + r_med) for x in (pre, roth, hsa, inh))
        taxable = max(0.0, taxable) * (1 + r_med - q_yield_rate - o_yield_rate)

    res.end_balances = dict(pre=pre, roth=roth, taxable=taxable, hsa=hsa, inherited=inh)
    res.shortfall = unmet_total
    res.objective = (taxable + roth + hsa + (1 - HEIRS_RATE) * (pre + inh)) - unmet_total
    return res


def success_probability(res: Result, paths: int = 400, seed: int = 11) -> float:
    """Share of market paths on which the portfolio covers every year's net need."""
    rng = np.random.default_rng(seed)
    mu = math.log(1 + res.median_return)
    shocks = rng.normal(mu, res.sigma, size=(paths, len(res.needs)))
    bal = np.full(paths, res.start_total)
    ok = np.ones(paths, dtype=bool)
    for i, need in enumerate(res.needs):
        bal = bal - need
        ok &= bal >= -1
        bal = np.maximum(bal, 0) * np.exp(shocks[:, i])
    return float(ok.mean())
