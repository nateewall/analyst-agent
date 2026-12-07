"""A. Feasibility and the mapping: which IV-1 records solve, the plan shape (conversions, the income valley, Social
Security, Medicare and RMD timing for both spouses), the known mapping gaps (option B Social Security residual,
the doubled pre-65 Medicare gap), and the Roth retainer.

Reads married/cases/manifest.json, married/map/married_draws.json (the record's derived fields), the cached
setups' plan arrays (married/rules/out/setup_cache/<case>.pkl, read only: unpickled, no Owl solve), the
married checks' outputs (checks/out/setup_facts.json, mapping_offsets.csv, e11_retainer.json) and
analysis/data/cells.parquet. Writes tables/A_*.csv and A.md.
"""

import json
import os
import pickle
import sys

import numpy as np
import pandas as pd

from common import MARRIED, PLANS, RECORDS, load, md, save, save_json, write_md

sys.path.insert(0, os.path.join(MARRIED, "rules"))  # to unpickle the cached RuleParams
os.environ.setdefault("ANALYST_AGENT_ENGINES", "owl")
CACHE = os.path.join(MARRIED, "rules", "out", "setup_cache")
CHECKS = os.path.join(MARRIED, "checks", "out")
ARMS = ("M1", "single", "S2", "S2-60", "S1", "xmax167")


def arm_case(r, a):
    return r if a == "M1" else f"{r}@{a}"


def manifest():
    with open(os.path.join(MARRIED, "cases", "manifest.json")) as f:
        m = json.load(f)
    return {c["id"]: c for c in m["cases"]}, m


def draws():
    with open(os.path.join(MARRIED, "map", "married_draws.json")) as f:
        d = json.load(f)
    return {r["id"]: r for r in d["records"]}


def blob(case):
    with open(os.path.join(CACHE, f"{case}.pkl"), "rb") as f:
        return pickle.load(f)


def first(mask):
    idx = np.flatnonzero(mask)
    return int(idx[0]) if len(idx) else None


def roth_floor(pa):
    """Owl's Roth retainer floor F_n on the plan's own rates: the last four years' conversions of the holder,
    grown at the plan's Roth return (design B.5; Owl's roth_maturation row). Returns F (N,) in nominal $ for
    person 0 (the holder under M1) and the plan's Roth balance after the year's Roth withdrawal."""
    x = pa["x_in"][0]
    N = len(x)
    alpha = pa["alpha_ijkn"][0, 2]  # (K, N) allocation of p1's Roth
    tau = pa["tau_kn"]  # (K, N) the plan's rates
    r = (alpha[:, :N] * tau[:, :N]).sum(0)
    F = np.zeros(N)
    for n in range(N):
        s = 0.0
        for dn in range(1, 5):
            m = n - dn
            if m < 0:
                continue
            s += x[m] * np.prod(1 + r[m:n])
        F[n] = s
    bR = pa["b_ijn"][0, 2, :N] - pa["w_ijn"][0, 2, :N]
    return F, bR


def plan_rows():
    M, _ = manifest()
    D = draws()
    rows = []
    year_rows = []
    for r in RECORDS:
        e = M[r]
        d = D[r]["derived"]
        rec = e["record"]
        b = blob(r)
        for p in PLANS:
            pa = b["plan_arrays"][p]
            N = int(pa["N_n"])
            g = pa["gamma_n"][:N]
            x = pa["x_in"][:, :N].sum(0)
            z = pa["zeta_in"][:, :N]
            ss1, ss2 = first(z[0] > 0), first(z[1] > 0)
            ss_any = first(z.sum(0) > 0)
            rmd_on = [(pa["beta_ij"][i, 1] > 0) for i in range(2)]
            rmd1 = first(pa["rho_in"][0, :N] > 0) if rmd_on[0] else None
            rmd2_if = first(pa["rho_in"][1, :N] > 0)
            mm = pa["medicare_months_in"]
            med1, med2 = first(mm[0, :N] > 0), first(mm[1, :N] > 0)
            # (final report) the pre-65 gap (design A.5): the plan funds B0 less for each person-year before
            # Medicare (netSpending subtracts 2 B0; Owl adds each premium from that person's 65th-birthday month).
            # Against the record: both people's pre-65 years. The single version subtracts one B0, so its own gap is
            # p1's pre-65 years; married minus single is p2's (the T6 offset, checks/mapping_offsets.csv).
            B0 = float(e["mapping"]["medicare_base_annual"])
            pre65_p = (1.0 - mm[:, :N] / 12.0).sum(1)
            G_real = pa["G_n"][:N] / g
            valley = np.arange(N) < (ss_any if ss_any is not None else N)
            tax_b = pa["b_ijn"][:, 0, :N].sum(0)
            tax_empty = first(tax_b <= 1.0)
            xmax = float(pa["maxRothConversion"]) * 1000 if pa["maxRothConversion"] else np.nan
            x_real = x / g
            F, bR = roth_floor(pa)
            floor_ratio = np.where(bR > 1, F / np.maximum(bR, 1), np.nan)
            ages = 2026 - np.asarray(pa["yobs"])
            row = {
                "record": r, "plan": p, "state": rec["state"], "funded_ratio": d["funded_ratio"],
                "ages_2026": f"{ages[0]}/{ages[1]}", "s_record": e["mapping"]["spouse_salary_share"],
                "s_owl": e["mapping"]["ss_s_owl"], "s_star": e["mapping"]["ss_s_star"],
                "need_real": e["setup"]["target"], "ss_record": rec["ss_income"],
                "convergence": pa["convergence"], "gap_pct": 100 * pa["gap"],
                "objective": pa["objective_value"],
                "plan_years": N,
                "ss_first_year_p1": None if ss1 is None else 2026 + ss1,
                "ss_first_year_p2": None if ss2 is None else 2026 + ss2,
                "record_claim_years": f"{d['ss_claim_year_p1']}/{d['ss_claim_year_p2']}",
                "years_p1_claimed_p2_not": d["years_p1_claimed_p2_not"],
                "medicare_first_year_p1": None if med1 is None else 2026 + med1,
                "medicare_first_year_p2": None if med2 is None else 2026 + med2,
                "pre65_years_p1_p2": f"{d['pre65_years_p1']}/{d['pre65_years_p2']}",
                "pre65_gap_vs_record_today": B0 * float(pre65_p.sum()),
                "pre65_gap_single_version_today": B0 * float(pre65_p[0]),
                "pre65_married_minus_single_today": B0 * float(pre65_p[1]),
                "rmd_first_year_p1": None if rmd1 is None else 2026 + rmd1,
                "rmd_first_year_p2_if_pretax": None if rmd2_if is None else 2026 + rmd2_if,
                "p2_holds_pretax": bool(rmd_on[1]),
                "valley_years": int(valley.sum()),
                "record_valley_years": round(d["valley_years"], 2),
                "record_taxable_exhausted_year": d["taxable_exhausted_year"],
                "plan_taxable_empty_year": None if tax_empty is None else 2026 + tax_empty,
                "conv_years": int((x > 1).sum()),
                "conv_years_at_cap": int((x >= xmax - 1).sum()) if np.isfinite(xmax) else 0,
                "conv_total_real": float(x_real.sum()),
                "conv_in_valley_real": float(x_real[valley].sum()),
                "conv_valley_share_pct": 100 * float(x_real[valley].sum() / x_real.sum()) if x_real.sum() > 0
                else np.nan,
                "conv_last_year": None if (x > 1).sum() == 0 else 2026 + int(np.flatnonzero(x > 1)[-1]),
                "G_valley_mean_real": float(G_real[valley].mean()) if valley.any() else np.nan,
                "G_after_mean_real": float(G_real[~valley].mean()) if (~valley).any() else np.nan,
                "bequest_real": pa["bequest"],
                "roth_floor_max_real": float((F / g).max()),
                "roth_floor_years_positive": int((F > 1).sum()),
                "roth_floor_max_share_of_roth": float(np.nanmax(floor_ratio)) if np.isfinite(floor_ratio).any()
                else np.nan,
            }
            rows.append(row)
            for n in range(N):
                year_rows.append({"record": r, "plan": p, "n": n, "year": 2026 + n, "age_p1": int(ages[0] + n),
                                  "age_p2": int(ages[1] + n), "gamma": g[n], "conv_real": x_real[n],
                                  "G_real": G_real[n], "ss_p1_real": z[0, n] / g[n], "ss_p2_real": z[1, n] / g[n],
                                  "rho_p1": pa["rho_in"][0, n] if rmd_on[0] else 0.0,
                                  "medicare_real": pa["M_n"][n] / g[n],
                                  "taxable_real": tax_b[n] / g[n],
                                  "pretax_real": pa["b_ijn"][:, 1, n].sum() / g[n],
                                  "roth_real": pa["b_ijn"][:, 2, n].sum() / g[n],
                                  "roth_floor_real": F[n] / g[n],
                                  "irmaa_status": int(pa["irmaa_status_n"][n]),
                                  "filing_status": int(pa["filing_status_n"][n])})
    return pd.DataFrame(rows), pd.DataFrame(year_rows)


def arm_status():
    M, m = manifest()
    with open(os.path.join(CHECKS, "setup_facts.json")) as f:
        sf = json.load(f)
    facts = pd.DataFrame(sf["rows"])
    rows = []
    for a in ARMS:
        for r in RECORDS:
            c = arm_case(r, a)
            e = M[c]
            for p in PLANS:
                f_ = facts[(facts.case == c) & (facts.plan == p)]
                f_ = f_.iloc[0] if len(f_) else None
                rows.append({"arm": a, "case": c, "plan": p, "status": e["status"],
                             "convergence": None if f_ is None else f_.convergence,
                             "gap_pct": None if f_ is None else f_.gap_pct,
                             "conversion_year0": None if f_ is None else f_.conversion_year0,
                             "conversion_total_nominal": None if f_ is None else f_.conversion_total_nominal,
                             "conversion_years": None if f_ is None else f_.conversion_years,
                             "years_at_cap": None if f_ is None else f_.years_at_cap,
                             "survivor_years": None if f_ is None else f_.survivor_years,
                             "optimized_minus_base_pct": e["owl"].get("optimized_minus_base_pct")})
    return pd.DataFrame(rows), m["counts"]


def main():
    P, Y = plan_rows()
    save(P, "A_plan_shape")
    save(Y, "A_plan_years")
    S, counts = arm_status()
    save(S, "A_arm_status")
    off = pd.read_csv(os.path.join(CHECKS, "mapping_offsets.csv"))
    save(off, "A_mapping_offsets")
    with open(os.path.join(CHECKS, "e11_retainer.json")) as f:
        e11 = json.load(f)
    er = []
    for k, v in e11["cells"].items():
        case, plan = k.rsplit(" ", 1)
        er.append({"case": case, "plan": plan, "arm": v["arm"], "floor_years_positive": v["floor_years_positive"],
                   "owl_rows_binding": v["owl_rows_binding"], "owl_slack_min": v["owl_slack_min"],
                   "mean_path_breach_path_years": v["mean_path_breach_path_years"]})
    er = pd.DataFrame(er)
    save(er, "A_e11_retainer_cells")

    # the replay's Roth retainer counter: V0, V6, V7, VM5 on M1 mc100, 10 scenarios, and the single side grid
    c = load("cells")
    c = c[(c.status == "ok") & (c.bank == "mc100") & (c.scenario != "faster_healthcare_costs")]
    rr = []
    for (st, v, p), g in c.groupby(["set", "variant", "plan"]):
        if st not in ("m1", "single_version", "side_e1", "side_vm", "s2"):
            continue
        rr.append({"set": st, "variant": v, "plan": p, "cells": len(g), "paths": int(g.paths_total.sum()),
                   "path_years": int(g.py_total.sum()), "breach_py": int(g.ev_roth_retainer_breach_py.sum()),
                   "breach_paths": int(g.ev_roth_retainer_breach_paths.sum()),
                   "breach_usd_real": float(g.ev_roth_retainer_breach_usd.sum()),
                   "need_years": float((g.target * g.py_total).sum())})
    rr = pd.DataFrame(rr)
    rr["breach_pct_py"] = 100 * rr.breach_py / rr.path_years
    rr["breach_pct_paths"] = 100 * rr.breach_paths / rr.paths
    rr["breach_usd_pct_need"] = 100 * rr.breach_usd_real / rr.need_years
    save(rr, "A_retainer_breach")

    # plan facts carried in the replay cells (head_n, bracket edges, IRMAA tiers), M1 and single versions
    pf = c[(c.variant == "V0") & (c.scenario == "base") & c.set.isin(["m1", "single_version"])][
        ["set", "case", "plan", "plan_years_head_ge_5k", "plan_years_at_bracket_edge", "plan_years_irmaa_tier_pos",
         "horizon"]].sort_values(["set", "case", "plan"])
    save(pf, "A_plan_facts_from_cells")

    out = ["## A. Feasibility and the mapping", ""]
    # the manifest's counts now cover the whole married grid: count this section's own records (as the pilot had it)
    counts = {a: {k: int(v) for k, v in S[S.arm == a].drop_duplicates("case").status.value_counts().items()}
              for a in ARMS}
    out += [f"Setups by arm (manifest counts): {json.dumps(counts)}", ""]
    st = S.groupby(["arm", "plan"]).agg(cases=("case", "count"), ok=("status", lambda s: int((s == "ok").sum())),
                                        gap_max=("gap_pct", "max")).reset_index()
    out += ["Status by arm and plan (tables/A_arm_status.csv):", "", md(st), ""]
    show = P[["record", "plan", "state", "funded_ratio", "ages_2026", "s_record", "s_owl", "ss_first_year_p1",
              "ss_first_year_p2", "medicare_first_year_p1", "medicare_first_year_p2", "rmd_first_year_p1",
              "rmd_first_year_p2_if_pretax", "valley_years", "plan_taxable_empty_year",
              "record_taxable_exhausted_year", "conv_years", "conv_years_at_cap", "conv_total_real",
              "conv_valley_share_pct", "G_valley_mean_real", "G_after_mean_real", "roth_floor_max_real",
              "roth_floor_max_share_of_roth", "pre65_years_p1_p2", "pre65_gap_vs_record_today",
              "pre65_married_minus_single_today", "convergence", "gap_pct"]]
    out += ["Plan shape per record (tables/A_plan_shape.csv; years are calendar years, real $ in 2026 dollars):",
            "", md(show, floatfmt={"funded_ratio": "{:.2f}", "s_record": "{:.3f}", "s_owl": "{:.3f}",
                                   "conv_total_real": "{:,.0f}", "G_valley_mean_real": "{:,.0f}",
                                   "G_after_mean_real": "{:,.0f}", "roth_floor_max_real": "{:,.0f}",
                                   "roth_floor_max_share_of_roth": "{:.2f}", "conv_valley_share_pct": "{:.1f}",
                                   "pre65_gap_vs_record_today": "{:,.0f}",
                                   "pre65_married_minus_single_today": "{:,.0f}",
                                   "gap_pct": "{:.2f}"}), ""]
    out += ["Mapping offsets (checks/out/mapping_offsets.csv, copied to tables/A_mapping_offsets.csv):", "",
            md(off), ""]
    out += ["Replay Roth-retainer counter (tables/A_retainer_breach.csv):", "",
            md(rr[rr.variant.isin(["V0", "V6", "V7", "VM5"])], floatfmt={"breach_usd_real": "{:,.0f}",
                                                                          "need_years": "{:,.0f}",
                                                                          "breach_pct_py": "{:.3f}",
                                                                          "breach_pct_paths": "{:.2f}",
                                                                          "breach_usd_pct_need": "{:.4f}"}), ""]
    e11s = er.groupby("arm").agg(cells=("case", "count"), with_floor=("floor_years_positive", lambda s: int((s > 0).sum())),
                                 binding=("owl_rows_binding", lambda s: int((s > 0).sum())),
                                 mean_path_breach=("mean_path_breach_path_years", "sum")).reset_index()
    out += ["Owl's Roth floor on the plans (checks/out/e11_retainer.json):", "", md(e11s), ""]
    write_md("A", "\n".join(out))
    summ = {
        "records_ok_M1": int((S[(S.arm == "M1")].status == "ok").sum()) // 2,
        "arms_ok": {a: int((S[S.arm == a].status == "ok").sum()) // 2 for a in ARMS},
        "gap_pct_max_by_arm": S.groupby("arm").gap_pct.max().to_dict(),
        "max_iteration_plans": S[S.convergence == "max iteration"][["case", "plan", "gap_pct"]].to_dict("records"),
    }
    save_json(summ, "A_summary")


if __name__ == "__main__":
    main()
