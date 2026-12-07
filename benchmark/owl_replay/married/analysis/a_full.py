"""(full married grid) A. What ran: specs, records and feasibility by spec and arm (owl_failed with Owl's maxSpending
probe as a share of the need), Owl's convergence on the ok plans, the cells and truth counts, the plan shape of every
M1 record, the known mapping gaps (option B Social Security residual against the record, the doubled pre-65 Medicare
gap, survivor Social Security, the state income tax check), the Roth retainer, and the plans the preparation checks
flagged.

Full scope only (MARRIED_ANALYSIS_SCOPE=full). Reads married/cases/manifest.json, married/map/married_draws.json, the
cached setups (read only, no solve: checks/mcommon.rs and analysis/a_plans.blob), the preparation checks' outputs in
checks/out (full_*.json; read only), raw/run_counts_full.json and raw/run_counts_tier2.json, and data_full/.
Writes tables_full/A_*.csv, A_*.json and A.md.
"""

import json
import os
import sys

import numpy as np
import pandas as pd

from common import FULL, MARRIED, PLANS, RAW, RECORDS, SCEN, arm_cases, load, md, save, save_json, spec_of, write_md

assert FULL, "a_full.py is the full-scope section A (set MARRIED_ANALYSIS_SCOPE=full)"
sys.path.insert(0, os.path.join(MARRIED, "checks"))
import a_plans  # noqa: E402  (plan_rows over common.RECORDS: every ok M1 record)

CHECKS = os.path.join(MARRIED, "checks", "out")
ARMS = ("M1", "single", "S2", "S2-60", "S1", "xmax167")


def _checks():
    """The married checks' modules (mcommon, e2_converter, mapping_offsets). Their import chain reaches the vcases
    module, which reads another folder's module also named 'common'; this analysis's common is set aside while they
    load and put back after, so both keep their own meaning."""
    mine = sys.modules.pop("common")
    try:
        import e2_converter
        import mapping_offsets
        import mcommon
    finally:
        sys.modules["common"] = mine
    return mcommon, e2_converter, mapping_offsets



def jload(path):
    with open(path) as f:
        return json.load(f)


def manifest_rows():
    m = jload(os.path.join(MARRIED, "cases", "manifest.json"))
    draws = {r["id"]: r for r in jload(os.path.join(MARRIED, "map", "married_draws.json"))["records"]}
    rows = []
    for e in m["cases"]:
        rid = e["record_id"]
        d = draws.get(rid, {}).get("derived", {})
        r = {"case": e["id"], "record": rid, "spec": e["source"], "arm": e["arm"], "status": e["status"],
             "grid_step": e.get("grid_step", "pilot"), "spec_claim": e.get("spec_claim"), "persona": e.get("persona"),
             "funded_ratio": d.get("funded_ratio"), "state": e["record"]["state"], "error": e.get("error")}
        p = e.get("max_spending_probe")
        if p:
            r["probe_share_of_need"] = p.get("share_of_need")
            r["probe_first_year_spending_today"] = p.get("first_year_spending_today")
        err = (e.get("error") or "").lower()
        r["fail_reason"] = None if e["status"] == "ok" else (
            "loop did not settle" if "settle" in err else ("infeasible" if "infeasible" in err else err[:60]))
        owl = e.get("owl") or {}
        for w in PLANS:
            o = owl.get(w) or {}
            r[f"{w}_convergence"] = o.get("convergence")
            r[f"{w}_gap_pct"] = None if o.get("gap") is None else 100 * o["gap"]
            r[f"{w}_conversion_years"] = o.get("n_conversion_years")
            r[f"{w}_cap_years"] = o.get("conversion_cap_years")
            r[f"{w}_total_conversions_nominal"] = o.get("total_conversions_nominal")
        r["optimized_minus_base_pct"] = owl.get("optimized_minus_base_pct")
        r["optimized_below_base_beyond_gap"] = owl.get("optimized_below_base_beyond_gap")
        rows.append(r)
    return pd.DataFrame(rows)


def feasibility(M):
    """Per spec and arm: cases, ok, owl_failed, the failed probes' share of the need, and the reasons."""
    rows = []
    for (spec, arm), g in M.groupby(["spec", "arm"]):
        f = g[g.status != "ok"]
        rows.append({"spec": spec, "arm": arm, "cases": len(g), "ok": int((g.status == "ok").sum()),
                     "owl_failed": int((g.status == "owl_failed").sum()),
                     "other_status": int((~g.status.isin(["ok", "owl_failed"])).sum()),
                     "failed_draws": " ".join(c.split("@")[0].rsplit("_", 1)[1] for c in f.case),
                     "probe_share_min": f.probe_share_of_need.min() if len(f) else np.nan,
                     "probe_share_max": f.probe_share_of_need.max() if len(f) else np.nan,
                     "fail_infeasible": int((f.fail_reason == "infeasible").sum()),
                     "fail_loop_not_settled": int((f.fail_reason == "loop did not settle").sum()),
                     "funded_ratio_min": g.funded_ratio.min(), "funded_ratio_max": g.funded_ratio.max(),
                     "spec_claim": g.spec_claim.iloc[0], "grid_step": ",".join(sorted(g.grid_step.unique()))})
    F = pd.DataFrame(rows)
    order = {s: i for i, s in enumerate(("IV-1", "BU-4", "IV-2", "IV-3", "IV-5", "IV-7", "BR-7", "SR-2", "SR-3",
                                         "SR-1", "SR-5", "SR-7"))}
    F["o"] = F.spec.map(order)
    F["a"] = F.arm.map({a: i for i, a in enumerate(ARMS)})
    return F.sort_values(["o", "a"]).drop(columns=["o", "a"])


def ss_residual(ids):
    """Option B Social Security against the record's stream (record split (1 - s, s), each spouse from their own claim
    year), per M1 record, today's dollars: lifetime %, gap years (one spouse paid, the other not yet), largest year."""
    mc, e2, _ = _checks()

    es = mc.entries()
    rows = []
    for rid in ids:
        em = es[rid]
        a = mc.rs(rid).plan_arrays["optimized"]
        N = int(a["N_n"])
        years = a["year_n"][:N]
        gam = a["gamma_n"][:N]
        zm = a["zeta_in"][:, :N]
        rec = e2.record_stream(em["record"], years)
        diff = zm.sum(0) - rec
        paid = zm > 0.5
        gap = paid[0] ^ paid[1]
        m = em["mapping"]
        rows.append({"record": rid, "spec": spec_of(rid), "s_record": m["spouse_salary_share"], "s_owl": m["ss_s_owl"],
                     "s_star": m["ss_s_star"], "n_gap_years": int(gap.sum()),
                     "married_minus_record_lifetime_today": float(diff.sum()),
                     "married_minus_record_lifetime_pct": float(100 * diff.sum() / rec.sum()) if rec.sum() else np.nan,
                     "largest_year_short_today": float(-diff.min()) if len(diff) else 0.0,
                     "record_ss_lifetime_today": float(rec.sum()),
                     "_gamma_check": float(gam[0])})
    return pd.DataFrame(rows).drop(columns="_gamma_check")


def t6_offsets(ids):
    """The pilot's mapping offsets (checks/mapping_offsets.offsets) for every record with an ok single version."""
    mc, _, mo = _checks()

    es = mc.entries()
    rows = []
    for rid in ids:
        r = mo.offsets(rid, es)
        rows.append({"record": rid, "spec": spec_of(rid), "s_record": r["s_record"], "s_owl": r["s_owl"],
                     "s_star": r["s_star"], "ss_record_today": r["ss_record_today"],
                     "n_gap_years": r["ss"]["n_gap_years"],
                     "ss_single_minus_married_gap_today": r["ss"]["single_minus_married_in_gap_years_today"],
                     "ss_married_minus_record_lifetime_pct": r["ss"]["married_minus_record_lifetime_pct"],
                     "pre65_years": r["pre65"]["n_years"], "pre65_offset_total_today": r["pre65"]["offset_total_today"],
                     "planned_outflow_single_minus_married_today":
                         r["planned_outflow_single_minus_married"]["total_today"],
                     "single_position_minus_married_total_today": r["single_position_minus_married_total_today"],
                     "netSpending_single_minus_married": r["netSpending_single_minus_married"]})
    return pd.DataFrame(rows)


def survivor_ss(ids):
    mc, _, mo = _checks()

    es = mc.entries()
    rows = []
    for cid in ids:
        r = mo.survivor(cid, es[cid])
        rows.append({"case": cid, "record": cid.split("@")[0], "spec": spec_of(cid), "arm": cid.split("@")[1], **r})
    return pd.DataFrame(rows)


def main():
    M = manifest_rows()
    save(M.drop(columns=["error"]), "A_cases")
    F = feasibility(M)
    save(F, "A_feasibility_by_spec")
    # convergence of the ok plans (both plans) per arm
    ok = M[M.status == "ok"]
    conv = []
    for arm, g in ok.groupby("arm"):
        for w in PLANS:
            vc = g[f"{w}_convergence"].fillna("n/a").str.split(" \\(").str[0].value_counts().to_dict()
            conv.append({"arm": arm, "plan": w, "plans": len(g), **{f"conv_{k}": v for k, v in vc.items()},
                         "gap_pct_max": g[f"{w}_gap_pct"].max()})
    save(pd.DataFrame(conv), "A_convergence")
    maxit = [f"{r.case} {w}" for r in ok.itertuples() for w in PLANS
             if str(getattr(r, f"{w}_convergence")).startswith("max")]
    below = ok[ok.optimized_below_base_beyond_gap == True][["case", "optimized_minus_base_pct"]]  # noqa: E712

    # cells and truth counts (data_full) and the run counts files
    c = load("cells", columns=["set", "set_raw", "case", "bank", "variant", "status", "date_pin", "rules_rev"])
    cc = c.groupby(["set", "set_raw", "bank", "status"]).size().rename("cells").reset_index()
    save(cc, "A_cell_counts")
    t = load("truth_cells", columns=["source", "set", "set_raw", "case", "cfg", "status", "date_pin"])
    tc = t.groupby(["source", "set", "set_raw", "cfg", "status"]).size().rename("cells").reset_index()
    save(tc, "A_truth_counts")
    rc = jload(os.path.join(RAW, "run_counts_full.json"))
    t2 = jload(os.path.join(RAW, "run_counts_tier2.json"))
    pins = {"replay_date_pin": c[c.status == "ok"].date_pin.value_counts(dropna=False).to_dict(),
            "replay_rules_rev": c[c.status == "ok"].rules_rev.value_counts(dropna=False).to_dict(),
            "truth_date_pin_married": t[t.source == "married"].date_pin.value_counts(dropna=False).to_dict()}
    # (final) Tier 2 cells (raw/replay/<couple>[@rev], raw/truth/<couple>), which the index above does not hold
    import glob
    from collections import Counter
    couples = [k for k in jload(os.path.join(MARRIED, "map", "vcases_couples.json")) if k != "pension_couple"]
    t2_rep, t2_tru = Counter(), Counter()
    for cpl in couples:
        for root, ctr, ids in (("replay", t2_rep, (cpl, cpl + "@rev")), ("truth", t2_tru, (cpl,))):
            for cid in ids:
                for fp in glob.glob(os.path.join(RAW, root, cid, "*.json")):
                    with open(fp) as f:
                        d = json.load(f)
                    if d.get("status") == "ok":
                        ctr[(d.get("date_pin"), d.get("rules_rev") if root == "replay" else None)] += 1
    pins["tier2_replay_ok_by_date_pin_rules_rev"] = {f"{a} {b}": n for (a, b), n in sorted(t2_rep.items())}
    pins["tier2_truth_ok_by_date_pin"] = {str(a): n for (a, _), n in sorted(t2_tru.items())}
    pins["all_ok_replay_cells"] = int(sum(pins["replay_date_pin"].values()) + sum(t2_rep.values()))
    pins["all_married_truth_cells"] = int(sum(pins["truth_date_pin_married"].values()) + sum(t2_tru.values()))

    # plan shape of every M1 record (setup cache, no solve)
    P, Y = a_plans.plan_rows()
    P["spec"] = P.record.map(spec_of)
    save(P, "A_plan_shape")
    save(Y, "A_plan_years")
    opt = P[P.plan == "optimized"]
    shape = opt.groupby("spec", sort=False).agg(
        records=("record", "size"), funded_ratio_min=("funded_ratio", "min"), funded_ratio_max=("funded_ratio", "max"),
        conv_years_median=("conv_years", "median"), conv_years_at_cap_median=("conv_years_at_cap", "median"),
        conv_total_real_median=("conv_total_real", "median"), conv_total_real_max=("conv_total_real", "max"),
        conv_valley_share_median=("conv_valley_share_pct", "median"),
        valley_years_median=("valley_years", "median"),
        roth_floor_max_real_max=("roth_floor_max_real", "max"),
        roth_floor_share_of_roth_max=("roth_floor_max_share_of_roth", "max"),
        pre65_gap_vs_record_min=("pre65_gap_vs_record_today", "min"),
        pre65_gap_vs_record_max=("pre65_gap_vs_record_today", "max"),
        pre65_married_increment_max=("pre65_married_minus_single_today", "max"),
        plan_years_min=("plan_years", "min"), plan_years_max=("plan_years", "max")).reset_index()
    save(shape, "A_plan_shape_by_spec")

    # option B Social Security against the record, every ok M1 record
    SS = ss_residual(list(RECORDS))
    save(SS, "A_ss_option_b_residual")
    ssb = SS.groupby("spec", sort=False).agg(
        records=("record", "size"), gap_years_max=("n_gap_years", "max"),
        records_with_gap_years=("n_gap_years", lambda s: int((s > 0).sum())),
        lifetime_pct_min=("married_minus_record_lifetime_pct", "min"),
        lifetime_pct_median=("married_minus_record_lifetime_pct", "median"),
        lifetime_pct_max=("married_minus_record_lifetime_pct", "max"),
        largest_year_short_max=("largest_year_short_today", "max")).reset_index()
    save(ssb, "A_ss_option_b_by_spec")
    # the T6 offsets, every record with an ok single version
    sv = [c.split("@")[0] for c in arm_cases("single")]
    OFF = t6_offsets(sv)
    save(OFF, "A_mapping_offsets")
    # survivor Social Security under S2 and S1 against the record's larger share
    SURV = survivor_ss(arm_cases("S2") + arm_cases("S1"))
    save(SURV, "A_survivor_ss")
    survb = SURV.groupby(["arm", "spec"], sort=False).agg(
        cases=("case", "size"), owl_minus_record_pct_min=("owl_minus_record_pct", "min"),
        owl_minus_record_pct_median=("owl_minus_record_pct", "median"),
        owl_minus_record_pct_max=("owl_minus_record_pct", "max"),
        n_d_min=("n_d", "min"), n_d_max=("n_d", "max"), survivor_years_min=("survivor_years", "min"),
        survivor_years_max=("survivor_years", "max")).reset_index()
    save(survb, "A_survivor_ss_by_spec")

    # the state income tax check and the gate review (preparation step, read only)
    st = jload(os.path.join(CHECKS, "full_state_tax.json"))
    gr = jload(os.path.join(CHECKS, "full_gate_review.json"))
    e10 = jload(os.path.join(CHECKS, "full_e10_truth.json"))

    # the replay's Roth retainer counter (V0, V6, V7, VM5 and the rest), mc100, 10 scenarios
    cl = load("cells")
    cl = cl[(cl.status == "ok") & (cl.bank == "mc100") & cl.scenario.isin(SCEN)]
    rr = []
    for (st_, v, p), g in cl.groupby(["set", "variant", "plan"]):
        if st_ not in ("m1", "single_version", "side_e1", "side_vm", "s2"):
            continue
        rr.append({"set": st_, "variant": v, "plan": p, "cells": len(g), "paths": int(g.paths_total.sum()),
                   "path_years": int(g.py_total.sum()), "breach_py": int(g.ev_roth_retainer_breach_py.sum()),
                   "breach_paths": int(g.ev_roth_retainer_breach_paths.sum()),
                   "breach_usd_real": float(g.ev_roth_retainer_breach_usd.sum()),
                   "need_years": float((g.target * g.py_total).sum())})
    rr = pd.DataFrame(rr)
    rr["breach_pct_py"] = 100 * rr.breach_py / rr.path_years
    rr["breach_pct_paths"] = 100 * rr.breach_paths / rr.paths
    rr["breach_usd_pct_need"] = 100 * rr.breach_usd_real / rr.need_years
    save(rr, "A_retainer_breach")
    m1 = cl[(cl.set == "m1") & cl.variant.isin(["V0", "V6", "V7", "VM5"])]
    rs = m1.groupby(["spec", "variant"], sort=False).agg(
        paths=("paths_total", "sum"), path_years=("py_total", "sum"), breach_py=("ev_roth_retainer_breach_py", "sum"),
        breach_paths=("ev_roth_retainer_breach_paths", "sum"),
        breach_usd=("ev_roth_retainer_breach_usd", "sum")).reset_index()
    rs["breach_pct_paths"] = 100 * rs.breach_paths / rs.paths
    save(rs, "A_retainer_by_spec")

    summ = {
        "records_by_arm": {a: {"ok": int(((M.arm == a) & (M.status == "ok")).sum()),
                               "owl_failed": int(((M.arm == a) & (M.status == "owl_failed")).sum())} for a in ARMS},
        "m1_ok_records": len(RECORDS),
        "m1_ok_by_spec": {s: int(n) for s, n in M[(M.arm == "M1") & (M.status == "ok")].groupby("spec").size().items()},
        "max_iteration_plans": maxit,
        "gap_pct_max_ok_plans": float(np.nanmax(ok[[f"{w}_gap_pct" for w in PLANS]].to_numpy(float))),
        "optimized_below_base_beyond_gap": below.to_dict("records"),
        "run_counts_full_totals": rc.get("totals"), "run_counts_tier2": {k: t2[k] for k in t2 if k in
                                                                         ("totals", "counts", "complete", "errors")},
        "pins": pins,
        "state_tax_check": st["summary"],
        "gate_review": {"verdict": gr["verdict"], "E3_failing": gr["gates"]["E3"]["failing"],
                        "E4_failing": gr["gates"]["E4"]["failing"], "E4_failing_convergence":
                            gr["gates"]["E4"]["failing_convergence"],
                        "E7": {k: v for k, v in gr["gates"].get("E7", {}).items() if k in ("ok", "by_kind", "failing",
                                                                                         "pass", "cells")}},
        "e10_section_a": {k: e10[k] for k in e10 if k in ("ok", "summary", "pass")},
        "e10_sections": {"A_pass": e10["A_mean_path_f03"]["pass"],
                         "B": ({k: e10["B_truth_per_person"][k] for k in ("scope", "gates", "cells", "pass_cells",
                                                                          "pass")}
                               | {"by_set": {k: f"{v['pass_cells']}/{v['cells']}"
                                             for k, v in e10["B_truth_per_person"]["sets"].items()}})
                         if "sets" in e10.get("B_truth_per_person", {}) else "not run"},
        "flagged_plans_pending_owner": ["SR-2_r3@S2 base", "SR-2_r3@S2-60 base", "BU-4_r0@single optimized",
                                        "BU-4_r1@single optimized", "BU-4_r1@single base",
                                        "BU-4_r2@single optimized"],
    }
    save_json(summ, "A_summary")

    out = ["## A. What ran (full married grid, pooled with the IV-1 pilot)", "",
           "Feasibility by spec and arm (tables_full/A_feasibility_by_spec.csv):", "",
           md(F[["spec", "arm", "cases", "ok", "owl_failed", "failed_draws", "probe_share_min", "probe_share_max",
                 "fail_infeasible", "fail_loop_not_settled", "funded_ratio_min", "funded_ratio_max"]],
              floatfmt={"probe_share_min": "{:.3f}", "probe_share_max": "{:.3f}"}), "",
           "Convergence (tables_full/A_convergence.csv):", "", md(pd.DataFrame(conv)), "",
           "Cells (tables_full/A_cell_counts.csv):", "", md(cc), "",
           "Truth cells (tables_full/A_truth_counts.csv):", "", md(tc), "",
           "Plan shape by spec, optimized plans (tables_full/A_plan_shape_by_spec.csv):", "", md(shape), "",
           "Option B Social Security against the record (tables_full/A_ss_option_b_by_spec.csv):", "", md(ssb), "",
           "Survivor Social Security against the record (tables_full/A_survivor_ss_by_spec.csv):", "", md(survb), "",
           "Roth retainer, replay counter (tables_full/A_retainer_breach.csv):", "",
           md(rr[rr.variant.isin(["V0", "V6", "V7", "VM5"])]), "",
           f"Summary (tables_full/A_summary.json): {json.dumps(summ, default=str)[:4000]}"]
    write_md("A", "\n".join(out))


if __name__ == "__main__":
    main()
