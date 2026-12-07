"""Tier 2 results on the vcases couples (grid_married sets tier2, tier2_rev, tier2_truth_f03).

Reads raw/replay/<couple>/ and raw/truth/<couple>/ directly (the Tier 2 cells; nothing else) and the married
analysis helpers read only (analysis/common.py: classes, bands, b_m; analysis/g_adoption.py: the adoption rule
and triggers T1, T2). Conventions as the married analysis: mc100, the 10 scenarios (faster_healthcare_costs left
out), classes against Owl F03 at 0.1%, 0.2%, 0.31%, 0.64% and b_m; the cluster for bootstraps is the couple
(6 clusters, so the intervals are wide).

Sections (tables/T2_*.csv and T2_summary.json):
  success      success rate and median heirs per couple, plan and variant (base scenario mc100, the 10 scenarios
               pooled, s1001x1000 base);
  classes      market / tie / rule per variant and band, pooled, by plan and by couple;
  triggers     T1 (VM1), T2 (VM4), T3 (VM2), T4 (VM3) and T5 (VS1) computed on V0 (design D.1);
  adoption     the adoption rule (design D.3) for VM1, VM4, VM5, VS1, VM2, VM3; V6 and V7 reported only (Roth
               ahead of some pre-tax);
  events       Tier 2 counters on V0 per couple (per person and household);
  spouse_order the grid's reversed cells (tier2_rev) against the couples' own cells, path by path.
(Tier 2 audit round 1)
  b_m          the couples' own b_m terms (Owl F03 against "today" on the 12 couple base cells, tier2_truth_today; the
               largest Owl miss on V0's "rule funds, Owl fails" paths at 0.1% in the Tier 2 cells), used as the larger
               of them and the records' b_m;
  plan_flags   Owl's loop convergence and its largest gap to the exact formulas per couple plan (cases2.loop_gap2,
               in every cell's plan_info); plans whose loop did not settle ('oscillatory') are flagged in the tables;
  retainer     roth_retainer_breach (path-years, paths, real $, by person) and "rule funds, Owl fails" at 0.1% with
               the breach paths, for every variant, also next to each adoption row;
  T3           on the pre-cap event (design) and after the same year's income cap (xmax_other_room_net);
  T4           clause (a) on rmd_over_cap path-years before n_d counted once (the spouse with the larger RMD), with
               the dollar split of those years and the old all-years measure (double-counted) side by side;
  gate         the spouse-order test covers code symmetry and Owl's withdrawal split only; the conversion split is
               probed by checks/e9_split_probe.py; VM2/VM2r/VM3 are read as robust to Owl's split only where both pass,
               otherwise as conditional on Owl's split.
(Tier 2 audit round 2)
  adoption     trigger_fired is the trigger alone; VM2, VM2r and VM3 rows carry gate_passed (the spouse-order gate AND
               the conversion-split probe) and adopt = trigger AND gate AND items 2-6: they cannot be adopted while the
               split probe fails. The retainer and "rule funds, Owl fails" columns next to each adoption row compare
               the variant with V0 on the SAME cells (the variant's (couple, plan, scenario) cells, mc100) and the
               same paths (the adoption frame).
  split        the split probe (round 2: steps 1, 0.5, 0.25, 0.1 and a gap-sized step; every variant on the
               alternatives within the gap): success and rule-failure figures are read as robust to Owl's per-person
               split; heirs-level figures (median heirs, adoption item 4) of EVERY Tier 2 variant are read as
               conditional on it (heirs_split_reading, item4_split_sensitivity on each adoption row).
Analysis choices stated in T2_summary.json "analysis_choices".
usage: t2_summary.py [--replay-root DIR --tables DIR]   (a test run on other cells, e.g. raw/replay_tier2-1)
"""

import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
MARRIED = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(MARRIED, "analysis"))
sys.path.insert(0, os.path.join(MARRIED, "run"))
import grid  # noqa: E402
import grid_married as gm  # noqa: E402
import grid_tier2 as gt  # noqa: E402
from common import (ACCT, BANDS, binom_two_sided, bm, classify, cluster_boot_fast, rule_fail,  # noqa: E402,F401
                    rule_funds_owl_fails)
import g_adoption as ga  # noqa: E402

TABLES = os.path.join(HERE, "tables")
REPLAY_ROOT = None  # --replay-root: read the replay cells from <DIR>/<case>/ (a test run)
if "--tables" in sys.argv:
    TABLES = sys.argv[sys.argv.index("--tables") + 1]
if "--replay-root" in sys.argv:
    REPLAY_ROOT = sys.argv[sys.argv.index("--replay-root") + 1]
os.makedirs(TABLES, exist_ok=True)
COUPLES = gt.TIER2_CASES
SCEN = list(gt.SCEN10)
VARS = ("V0", "V1", "V2", "V3", "V4", "V5", "V6", "V7", "VM1", "VM4", "VM5", "VS1", "VM2", "VM2r", "VM3")
PP_EVENTS = ("roth_while_pretax_left", "roth_retainer_breach", "income_cap_cut_headroom", "irmaa_tier_above_plan",
             "rmd_over_cap", "xmax_other_room", "roth_early_blocked", "roth_retainer_breach_p1",
             "roth_retainer_breach_p2", "xmax_other_room_net")
TIE = 0.001
ANALYSIS_CHOICES = {
    "T5_2x": "T5 clause b fires when rmd_over_cap per path-year after n_d is above twice the rate before (and clause a "
             "at twice the per-year rate in the window): the 2x threshold is an analysis choice (design D.1).",
    "spouse_order_heirs_band": "the spouse-order gate counts a path as agreeing when heirs differ by at most 1e-3 x "
                              "max(heirs, need), an analysis choice; the design's tie band (D.2, E8) is 1e-3 x need, "
                              "reported next to it (T2_spouse_order.csv agree_share_need_band).",
    "T4_a": "T4 clause (a) is computed on rmd_over_cap path-years before n_d (both spouses alive), each counted once "
            "for the spouse with the larger RMD that year (rmd_over_cap_lead_p<k>); the dollar split of those years "
            "(rmd_over_cap_pre_nd_p<k>) and the all-years per-person path-years (counted for both spouses when both "
            "have RMDs) are reported next to it; clause (b) covers the survivor years.",
    "T3_pre_and_post_cap": "T3 is defined (design D.1) on the pre-cap event xmax_other_room; the share of it that "
                           "survives the same year's household income cap (xmax_other_room_net) is reported next to "
                           "it: VM2 can only add conversion where the household cap has room.",
    "b_m": "b_m for the couples is the larger of the records' b_m (tables/B_bm.json) and the couples' own two terms "
           "(F03 against 'today' on the couple base cells; Owl's largest miss on V0 'rule funds, Owl fails' paths at "
           "0.1%).",
    "vm2_vm3_gate": "(round 2) VM2, VM2r and VM3 are adoptable only when the spouse-order gate (design E9) and the "
                    "conversion-split probe (checks/e9_split_probe.py) both pass; while the probe fails they cannot be "
                    "adopted, whatever their trigger and items 2-6 say (gate_passed on their adoption rows).",
    "split_probe_heirs": "(round 2) heirs-level Tier 2 figures are read as conditional on Owl's per-person conversion "
                         "split when the split probe finds equally good splits (within the plan's 0.1% gap) on which "
                         "V0's own per-path heirs differ by more than the heirs-relative band on more than 1% of paths.",
    "loop_flag": "a couple plan is flagged when Owl's loop did not end 'monotonic' (convergence oscillatory): its "
                 "accepted iterate can sit off Owl's own exact tax formulas (loop_gap, nominal $).",
}


def save(df, name):
    p = os.path.join(TABLES, name + ".csv")
    df.to_csv(p, index=False)
    return p


def _j(x):
    if isinstance(x, dict):
        return {str(k): _j(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_j(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        return None if not np.isfinite(x) else float(x)
    if isinstance(x, float) and not np.isfinite(x):
        return None
    if isinstance(x, np.bool_):
        return bool(x)
    return x


# ------------------------------------------------------------------ load


def load_cells():
    cells, paths = [], []
    for c in gm.replay_cells("tier2") + gm.replay_cells("tier2_rev"):
        f = grid.replay_path(*c)
        if REPLAY_ROOT:
            f = os.path.join(REPLAY_ROOT, c[0], os.path.basename(f))
        if not os.path.exists(f):
            continue
        with open(f) as fh:
            d = json.load(fh)
        row = {k: d.get(k) for k in ("case", "plan", "scenario", "bank", "variant", "status", "target", "horizon",
                                     "n_d", "i_d", "i_s", "survivor_years", "ties", "n_paths", "wall_s")}
        if d.get("status") != "ok":
            cells.append(row)
            continue
        row.update({f"fig_{k}": v for k, v in d["figures"].items()})
        row["older"] = (d.get("age_order_oldest_first") or [0])[0]
        row["plan_years_head_ge_5k"] = d["plan_info"].get("plan_years_head_ge_5k")
        pi = d["plan_info"]
        row["convergence"] = pi.get("convergence")
        lg = pi.get("loop_gap") or {}
        row["loop_gap_worst_usd"] = lg.get("worst_abs_usd")
        row["loop_gap_worst_kind"] = lg.get("worst_kind")
        row["loop_gap_worst_year"] = lg.get("worst_year")
        row["tier2_rev"] = d.get("tier2_rev")
        ev = d["counters"]["main"]["events"]
        row["paths_total"] = d["counters"]["main"]["paths_total"]
        for k, e in ev.items():
            row[f"ev_{k}_py"] = e["path_years"]
            row[f"ev_{k}_paths"] = e["paths"]
            row[f"ev_{k}_usd"] = e["usd_real"]
            if k in ("rmd_over_cap", "rmd_over_cap_p1", "rmd_over_cap_p2"):
                row[f"by_{k}"] = e["by_year"]
        cells.append(row)
        pp = d["per_path"]
        n = len(pp["success"])
        P = {"case": [d["case"]] * n, "plan": [d["plan"]] * n, "scenario": [d["scenario"]] * n,
             "bank": [d["bank"]] * n, "variant": [d["variant"]] * n, "path": np.arange(n),
             "success": np.array(pp["success"], np.int8), "spending": np.array(pp["spending"], float),
             "heirs": np.array(pp["heirs"], float), "first_fail_year": np.array(pp["first_fail_year"], int),
             "target": [d["target"]] * n}
        for e in PP_EVENTS:
            pe = pp.get("events", {}).get(e)
            if pe is not None:
                P[f"pp_{e}_years"] = np.array(pe["years"], float)
                P[f"pp_{e}_usd"] = np.array(pe["usd_real"], float)
        fs = pp.get("fail_bal_start")
        if fs is not None:
            for a in ACCT:
                P[f"fail_start_{a}"] = np.array(fs[a], float) if isinstance(fs, dict) else np.nan
        paths.append(pd.DataFrame(P))
    return pd.DataFrame(cells), pd.concat(paths, ignore_index=True) if paths else pd.DataFrame()


def load_truth():
    out = []
    for c, p, sc, cfg in gm.truth_cells("tier2_truth_f03"):
        f = grid.truth_path(c, p, sc, grid.BANK_SMALL, cfg)
        if not os.path.exists(f):
            continue
        with open(f) as fh:
            t = json.load(fh)
        if t.get("status") != "ok":
            continue
        pp = t["per_path"]
        n = len(pp["success"])
        out.append(pd.DataFrame({"case": c, "plan": p, "scenario": sc, "path": np.arange(n),
                                 "owl_success": np.array(pp["success"], np.int8),
                                 "owl_spending": np.array(pp["spending"], float),
                                 "owl_heirs": np.array(pp["heirs"], float)}))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def load_truth_today():
    """(Tier 2 audit round 1) Owl "today" truth on the couple base cells (tier2_truth_today)."""
    out = []
    for c, p, sc, cfg in gm.truth_cells("tier2_truth_today"):
        f = grid.truth_path(c, p, sc, grid.BANK_SMALL, cfg)
        if not os.path.exists(f):
            continue
        with open(f) as fh:
            t = json.load(fh)
        if t.get("status") != "ok":
            continue
        pp = t["per_path"]
        n = len(pp["success"])
        out.append(pd.DataFrame({"case": c, "plan": p, "path": np.arange(n),
                                 "today_success": np.array(pp["success"], np.int8),
                                 "today_spending": np.array(pp["spending"], float)}))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def wide(P, cases, variants, bank, scen, plans=("optimized", "base"), cols=None):
    cols = cols or [c for c in P.columns if c not in ("case", "plan", "scenario", "bank", "variant", "path", "target")]
    X = P[P.case.isin(cases) & (P.bank == bank) & P.scenario.isin(scen) & P.plan.isin(plans) & P.variant.isin(variants)]
    w = X.pivot_table(index=["case", "plan", "scenario", "path"], columns="variant", values=cols, aggfunc="first")
    w.columns = [f"{v}_{c}" for c, v in w.columns]
    w = w.reset_index()
    t = X[["case", "plan", "scenario", "path", "target"]].drop_duplicates(["case", "plan", "scenario", "path"])
    return w.merge(t, on=["case", "plan", "scenario", "path"], how="left")


# ------------------------------------------------------------------ sections


def success_table(C, P):
    rows = []
    ok = C[C.status == "ok"]
    for (case, plan, v), g in ok[ok.case.isin(COUPLES)].groupby(["case", "plan", "variant"]):
        r = {"case": case, "plan": plan, "variant": v}
        b = g[(g.scenario == "base") & (g.bank == grid.BANK_SMALL)]
        r["success_base_mc100"] = float(b.fig_probability_of_success.iloc[0]) if len(b) else np.nan
        r["median_heirs_base_mc100"] = float(b.fig_median_net_to_heirs.iloc[0]) if len(b) else np.nan
        s = g[g.scenario.isin(SCEN) & (g.bank == grid.BANK_SMALL)]
        r["success_10scen_mean"] = float(s.fig_probability_of_success.mean()) if len(s) else np.nan
        r["scenarios"] = int(len(s))
        big = g[(g.scenario == "base") & (g.bank == grid.BANK_BIG)]
        r["success_base_s1001x1000"] = float(big.fig_probability_of_success.iloc[0]) if len(big) else np.nan
        rows.append(r)
    return pd.DataFrame(rows)


def classes(W, variants, bands, by=()):
    rows = []
    for v in variants:
        if f"{v}_success" not in W:
            continue
        X = W[W[f"{v}_success"].notna() & W.owl_spending.notna()]
        for b in bands:
            cls = classify(X, f"{v}_spending", f"{v}_success", b)
            d = pd.DataFrame({"cls": cls})
            for k in by:
                d[k] = X[k].to_numpy()
            groups = d.groupby(list(by)) if by else [((), d)]
            for key, g in groups:
                key = key if isinstance(key, tuple) else (key,)
                r = dict(zip(by, key, strict=True))
                r.update(variant=v, band=f"{100 * b:g}%", band_value=b, paths=len(g), fails=int((g.cls != "").sum()),
                         market=int((g.cls == "market").sum()), tie=int((g.cls == "tie").sum()),
                         rule=int((g.cls == "rule").sum()))
                r["rule_per_100"] = 100 * r["rule"] / r["paths"] if r["paths"] else np.nan
                rows.append(r)
    return pd.DataFrame(rows)


def trigger_t3(C, W, b_m):
    """T3 on V0, optimized plan: xmax_other_room path-years over path-years > 10% (design D.1: the event before the
    year's income cap), together with a pre-tax-heavy estate (pre-tax over half of the balances at the first failing
    year, median) on the rule-failure paths. (Tier 2 audit round 1) The same on xmax_other_room_net, the part that
    survives the same year's household income cap, side by side: VM2 can only add conversion where the cap has room."""
    c = C[(C.status == "ok") & (C.variant == "V0") & (C.plan == "optimized") & (C.bank == grid.BANK_SMALL)
          & C.scenario.isin(SCEN) & C.case.isin(COUPLES)]
    den = float((c.paths_total * c.horizon).sum())
    res = {"path_years": den}
    for tag, col in (("", "xmax_other_room"), ("_net", "xmax_other_room_net")):
        if f"ev_{col}_py" not in c:
            res[f"pct{tag}"] = None
            continue
        num = float(c[f"ev_{col}_py"].sum())
        res[f"{col}_path_years"] = num
        res[f"{col}_usd"] = float(c[f"ev_{col}_usd"].sum())
        res[f"pct{tag}"] = 100 * num / den if den else None
        res[f"pct{tag}_by_couple"] = {k: 100 * g[f"ev_{col}_py"].sum() / (g.paths_total * g.horizon).sum()
                                      for k, g in c.groupby("case")}
        res[f"usd{tag}_by_couple"] = {k: float(g[f"ev_{col}_usd"].sum()) for k, g in c.groupby("case")}
    res["a_fires"] = bool(den and (res.get("pct") or 0) > 10)
    res["a_fires_net"] = bool(den and (res.get("pct_net") or 0) > 10)
    if res.get("xmax_other_room_usd"):
        res["net_share_of_usd"] = res.get("xmax_other_room_net_usd", 0.0) / res["xmax_other_room_usd"]
    X = W[W.plan == "optimized"]
    for bl, b in (("0.1%", 0.001), ("b_m", b_m)):
        rf = rule_fail(X, "V0_spending", "V0_success", b)
        cols = [f"V0_fail_start_{a}" for a in ACCT]
        if rf.sum() and all(col in X for col in cols):
            F = X.loc[rf, cols].to_numpy(float)
            share = F[:, 1] / np.maximum(F.sum(1), 1.0)
            res[f"pretax_share_median_rule_fail_{bl}"] = float(np.median(share))
            res[f"rule_fail_paths_{bl}"] = int(rf.sum())
        else:
            res[f"pretax_share_median_rule_fail_{bl}"] = None
            res[f"rule_fail_paths_{bl}"] = int(rf.sum())
    heavy = any((res.get(f"pretax_share_median_rule_fail_{bl}") or 0) > 0.5 for bl in ("0.1%", "b_m"))
    res["b_pretax_heavy"] = bool(heavy)
    res["T3_fires"] = bool(res["a_fires"] and heavy)
    res["T3_fires_net"] = bool(res["a_fires_net"] and heavy)
    return res


def trigger_t4(C):
    """T4 on V0. Clause (a): the older spouse's share of the rmd_over_cap path-years > 75%. (Tier 2 audit round 1)
    Computed on the years before n_d (both spouses alive), each rmd_over_cap path-year counted once, for the spouse
    with the larger RMD (rmd_over_cap_lead_p<k>); the dollar split of those years (rmd_over_cap_pre_nd_p<k>) and
    the old all-years per-person path-years (counted for both spouses in a year both have RMDs, and pooling the
    survivor's years after n_d) are reported side by side. Clause (b): the survivor's rmd_over_cap after n_d on
    more than 10% of paths (by_year gives path-years per year: the worst year after n_d is a lower bound on the paths
    hit, the sum after n_d over paths an upper bound)."""
    c = C[(C.status == "ok") & (C.variant == "V0") & (C.bank == grid.BANK_SMALL) & C.scenario.isin(SCEN)
          & C.case.isin(COUPLES)]
    tot = {"lead": [0.0, 0.0], "usd": [0.0, 0.0], "all_years_py": [0.0, 0.0]}  # [older, younger]
    lo_max = hi_max = 0.0
    per = {}
    for _, r in c.iterrows():
        o = int(r.older)
        y = 1 - o
        vals = {"lead": (r.get(f"ev_rmd_over_cap_lead_p{o + 1}_py"), r.get(f"ev_rmd_over_cap_lead_p{y + 1}_py")),
                "usd": (r.get(f"ev_rmd_over_cap_pre_nd_p{o + 1}_usd"), r.get(f"ev_rmd_over_cap_pre_nd_p{y + 1}_usd")),
                "all_years_py": (r[f"ev_rmd_over_cap_p{o + 1}_py"], r[f"ev_rmd_over_cap_p{y + 1}_py"])}
        e = per.setdefault(r.case, {"older": "p%d" % (o + 1), "lead": [0.0, 0.0], "usd": [0.0, 0.0],
                                    "all_years_py": [0.0, 0.0], "after_nd_lower_max": 0.0, "after_nd_upper_max": 0.0})
        for k, (vo, vy) in vals.items():
            vo = 0.0 if vo is None or pd.isna(vo) else float(vo)
            vy = 0.0 if vy is None or pd.isna(vy) else float(vy)
            tot[k][0] += vo
            tot[k][1] += vy
            e[k][0] += vo
            e[k][1] += vy
        by = np.asarray(r.by_rmd_over_cap)
        nd = int(r.n_d)
        after = by[nd:] if nd < len(by) else np.zeros(1)
        lo = float(after.max()) / r.paths_total if len(after) else 0.0
        hi = min(1.0, float(after.sum()) / r.paths_total)
        lo_max, hi_max = max(lo_max, lo), max(hi_max, hi)
        e["after_nd_lower_max"] = max(e["after_nd_lower_max"], lo)
        e["after_nd_upper_max"] = max(e["after_nd_upper_max"], hi)

    def share(v):
        return v[0] / (v[0] + v[1]) if (v[0] + v[1]) > 0 else None

    for e in per.values():
        for k in ("lead", "usd", "all_years_py"):
            e[f"older_share_{k}"] = share(e[k])
    sh = {k: share(v) for k, v in tot.items()}
    a = bool(sh["lead"] is not None and sh["lead"] > 0.75)
    return {"definition": ANALYSIS_CHOICES["T4_a"],
            "older_share_lead_path_years_before_nd": sh["lead"], "older_share_usd_before_nd": sh["usd"],
            "older_share_all_years_path_years_double_counted": sh["all_years_py"],
            "lead_path_years_before_nd_older_younger": tot["lead"], "usd_before_nd_older_younger": tot["usd"],
            "all_years_path_years_older_younger": tot["all_years_py"],
            "a_fires": a, "a_fires_by_usd": bool(sh["usd"] is not None and sh["usd"] > 0.75),
            "survivor_after_nd_paths_share_lower_bound_worst_cell": lo_max,
            "survivor_after_nd_paths_share_upper_bound_worst_cell": hi_max,
            "b_fires": bool(lo_max > 0.10), "b_possible": bool(hi_max > 0.10), "by_couple": per,
            "T4_fires": bool(a or lo_max > 0.10)}


def trigger_t5(C, W, b_m):
    """T5 on V0: rule failures (0.1% and b_m) whose first failing year is in [n_d - 1, n_d + 3], per year, against
    the other years (fires above 2x); or rmd_over_cap per year after n_d above twice the rate before."""
    meta = C[(C.status == "ok") & (C.variant == "V0")].drop_duplicates(["case", "plan"]).set_index(["case", "plan"])
    res = {}
    for bl, b in (("0.1%", 0.001), ("b_m", b_m)):
        rf = rule_fail(W, "V0_spending", "V0_success", b)
        X = W[rf]
        n_in = n_out = y_in = y_out = 0
        for (case, plan), g in W.groupby(["case", "plan"]):
            nd, N = int(meta.loc[(case, plan), "n_d"]), int(meta.loc[(case, plan), "horizon"])
            lo, hi = max(0, nd - 1), min(N - 1, nd + 3)
            yi = hi - lo + 1
            paths = len(g)
            y_in += yi * paths
            y_out += (N - yi) * paths
            f = X[(X.case == case) & (X.plan == plan)].V0_first_fail_year
            n_in += int(((f >= lo) & (f <= hi)).sum())
            n_out += int(((f < lo) | (f > hi)).sum())
        r_in = n_in / y_in if y_in else 0.0
        r_out = n_out / y_out if y_out else 0.0
        res[bl] = {"rule_fail_first_in_window": n_in, "rule_fail_first_outside": n_out,
                   "rate_in_per_path_year": r_in, "rate_out_per_path_year": r_out,
                   "ratio": (r_in / r_out) if r_out else (np.inf if r_in else None),
                   "fires": bool((r_out and r_in / r_out > 2) or (not r_out and r_in > 0))}
    c = C[(C.status == "ok") & (C.variant == "V0") & (C.bank == grid.BANK_SMALL) & C.scenario.isin(SCEN)
          & C.case.isin(COUPLES)]
    bef = aft = yb = ya = 0
    for _, r in c.iterrows():
        by = np.asarray(r.by_rmd_over_cap, float)
        nd = int(r.n_d)
        bef += by[:nd].sum()
        aft += by[nd:].sum()
        yb += nd * r.paths_total
        ya += max(0, len(by) - nd) * r.paths_total
    rb_, ra = (bef / yb if yb else 0.0), (aft / ya if ya else 0.0)
    res["rmd_over_cap_rate_before_nd"], res["rmd_over_cap_rate_after_nd"] = rb_, ra
    res["rmd_jump"] = bool(ra > 2 * rb_ and ra > 0)
    res["T5_fires"] = bool(res["0.1%"]["fires"] or res["b_m"]["fires"] or res["rmd_jump"])
    return res


def events_table(C):
    c = C[(C.status == "ok") & (C.variant == "V0") & (C.bank == grid.BANK_SMALL) & C.scenario.isin(SCEN)
          & C.case.isin(COUPLES)]
    names = ("death_transfer", "deceased_share_after_death", "survivor_rmd_unmodeled", "roth_early_blocked",
             "roth_early_blocked_binding", "roth_retainer_breach", "roth_while_pretax_left", "income_cap_binding",
             "income_cap_cut_p1", "income_cap_cut_p2", "xmax_p1", "xmax_p2", "xmax_other_room", "rmd_over_cap",
             "rmd_over_cap_p1", "rmd_over_cap_p2", "rmd_floor_p1", "rmd_floor_p2", "topup_pretax_p1",
             "topup_pretax_p2", "topup_roth", "hsa_cap_joint", "irmaa_tier_above_plan", "income_cap_cut_headroom",
             "rmd_over_cap_lead_p1", "rmd_over_cap_lead_p2", "rmd_over_cap_pre_nd_p1", "rmd_over_cap_pre_nd_p2",
             "xmax_other_room_net", "roth_retainer_breach_p1", "roth_retainer_breach_p2")
    rows = []
    for (case, plan), g in c.groupby(["case", "plan"]):
        r = {"case": case, "plan": plan, "cells": len(g), "paths": int(g.paths_total.sum()),
             "path_years": int((g.paths_total * g.horizon).sum())}
        for k in names:
            if f"ev_{k}_py" in g:
                r[f"{k}_py"] = int(g[f"ev_{k}_py"].sum())
                r[f"{k}_usd"] = float(g[f"ev_{k}_usd"].sum())
        rows.append(r)
    return pd.DataFrame(rows)


def retainer_table(C, Wt, b_m):
    """(Tier 2 audit round 1) The Roth retainer for EVERY variant (design G.1.10, owner default: tracked and reported,
    not enforced): roth_retainer_breach path-years, paths and real $ (household and by person; mc100, the 10
    scenarios, by plan and pooled), and the "rule funds, Owl fails" paths at 0.1% and b_m with how many of them carry
    breach years (design D.2)."""
    c = C[(C.status == "ok") & (C.bank == grid.BANK_SMALL) & C.scenario.isin(SCEN) & C.case.isin(COUPLES)]
    rows = []
    for plan in ("both", "optimized", "base"):
        for v in VARS:
            g = c[(c.variant == v) & ((c.plan == plan) if plan != "both" else True)]
            if not len(g):
                continue
            r = {"variant": v, "plan": plan, "cells": int(len(g)), "paths": int(g.paths_total.sum())}
            for k in ("roth_retainer_breach", "roth_retainer_breach_p1", "roth_retainer_breach_p2"):
                if f"ev_{k}_py" in g:
                    r[f"{k}_py"] = int(g[f"ev_{k}_py"].sum())
                    r[f"{k}_paths"] = int(g[f"ev_{k}_paths"].sum())
                    r[f"{k}_usd"] = float(g[f"ev_{k}_usd"].sum())
            if len(Wt) and f"{v}_success" in Wt:
                X = Wt[Wt[f"{v}_success"].notna() & ((Wt.plan == plan) if plan != "both" else True)]
                br = X.get(f"{v}_pp_roth_retainer_breach_years")
                for bl, b in (("0.1%", TIE), ("b_m", b_m)):
                    rf = rule_funds_owl_fails(X, f"{v}_success", b)
                    r[f"rule_funds_owl_fails_{bl}"] = int(rf.sum())
                    r[f"rule_funds_owl_fails_{bl}_with_breach"] = (int((rf & (br.fillna(0).to_numpy() > 0)).sum())
                                                                   if br is not None else None)
            rows.append(r)
    return pd.DataFrame(rows)


def retainer_matched(C, X, v):
    """(Tier 2 audit round 2) The Roth retainer of variant v and of V0 on the SAME cells: the (couple, plan, scenario)
    cells, mc100 and the 10 scenarios, where v ran (VM2, VM2r and VM4 ran on the optimized plan only, so V0 is taken
    there too); and "rule funds, Owl fails" at 0.1% for both on the same paths, the adoption frame X (paths with truth
    where both ran)."""
    c = C[(C.status == "ok") & (C.bank == grid.BANK_SMALL) & C.scenario.isin(SCEN) & C.case.isin(COUPLES)]
    keys = c[c.variant == v][["case", "plan", "scenario"]].drop_duplicates()
    X = X[X[f"{v}_success"].notna() & X["V0_success"].notna()]
    out = {"retainer_cells": int(len(keys)), "retainer_plans": sorted(keys.plan.unique().tolist()),
           "rule_funds_paths": int(len(X))}
    for who, key in ((v, "var"), ("V0", "V0")):
        g = c[c.variant == who].merge(keys, on=["case", "plan", "scenario"], how="inner")
        out[f"retainer_cells_{key}"] = int(len(g))
        for k, col in (("py", "ev_roth_retainer_breach_py"), ("paths", "ev_roth_retainer_breach_paths"),
                       ("usd", "ev_roth_retainer_breach_usd")):
            out[f"retainer_breach_{k}_{key}"] = (float(g[col].sum()) if k == "usd" else int(g[col].sum())) \
                if col in g else None
        if f"{who}_success" in X:
            rf = rule_funds_owl_fails(X, f"{who}_success", TIE)
            br = X.get(f"{who}_pp_roth_retainer_breach_years")
            out[f"rule_funds_owl_fails_0.1%_{key}"] = int(rf.sum())
            out[f"rule_funds_owl_fails_0.1%_with_breach_{key}"] = (int((rf & (br.fillna(0).to_numpy() > 0)).sum())
                                                                   if br is not None else None)
    return out


def plan_flags(C):
    """(Tier 2 audit round 1) Owl's loop per couple plan, from the cells' plan_info: convergence, the largest gap of
    Owl's accepted iterate to the exact formulas (cases2.loop_gap2, nominal $), flagged when not 'monotonic'."""
    c = C[(C.status == "ok") & C.case.isin(COUPLES)].drop_duplicates(["case", "plan"])
    cols = ["case", "plan", "convergence", "loop_gap_worst_usd", "loop_gap_worst_kind", "loop_gap_worst_year"]
    F = c[[k for k in cols if k in c]].copy()
    if "convergence" in F:
        F["loop_flag"] = F.convergence.astype(object).fillna("") != "monotonic"
    return F.sort_values(["case", "plan"]).reset_index(drop=True)


def couple_bm(Wt, T_today, b_rec):
    """(Tier 2 audit round 1) b_m's two terms on the couples and the band used: max(records' b_m, term 1, term 2)."""
    out = {"records_b_m": b_rec}
    if len(T_today):
        F = Wt[Wt.scenario == "base"][["case", "plan", "path", "owl_spending", "owl_success", "target"]].drop_duplicates(
            ["case", "plan", "path"])
        J = F.merge(T_today, on=["case", "plan", "path"], how="inner")
        J["gap"] = (J.owl_spending - J.today_spending).abs() / J.target
        out["term1_f03_vs_today_max_gap"] = float(J.gap.max()) if len(J) else None
        out["term1_cells"] = int(J[["case", "plan"]].drop_duplicates().shape[0])
        out["term1_flips"] = int((J.owl_success != J.today_success).sum()) if "owl_success" in J else None
        if len(J):
            w = J.loc[J.gap.idxmax()]
            out["term1_where"] = {"case": w.case, "plan": w.plan, "path": int(w.path)}
    else:
        out["term1_f03_vs_today_max_gap"] = None
        out["term1_cells"] = 0
    if len(Wt):
        m = Wt.owl_spending / Wt.target - 1
        rf = (Wt.V0_success == 1) & (m < -TIE)
        out["term2_v0_rule_funds_owl_fails_paths"] = int(rf.sum())
        out["term2_v0_max_owl_miss"] = float(-m[rf].min()) if rf.any() else 0.0
    terms = [b_rec] + [out.get(k) for k in ("term1_f03_vs_today_max_gap", "term2_v0_max_owl_miss")]
    out["b_m"] = float(max(t for t in terms if t is not None))
    out["rule"] = ANALYSIS_CHOICES["b_m"]
    return out


def spouse_order(P):
    rows = []
    for case in COUPLES:
        rc = case + gt.REV
        for plan, v in (("optimized", "V0"), ("base", "V0"), ("optimized", "VM3"), ("base", "VM3"),
                        ("optimized", "VM2")):
            a = P[(P.case == case) & (P.plan == plan) & (P.scenario == "base") & (P.bank == grid.BANK_SMALL)
                  & (P.variant == v)].sort_values("path")
            b = P[(P.case == rc) & (P.plan == plan) & (P.scenario == "base") & (P.bank == grid.BANK_SMALL)
                  & (P.variant == v)].sort_values("path")
            if not len(a) or len(a) != len(b):
                rows.append({"case": case, "plan": plan, "variant": v, "status": "missing"})
                continue
            need = float(a.target.iloc[0])
            sa, sb = a.success.to_numpy(), b.success.to_numpy()
            ha, hb = a.heirs.to_numpy(), b.heirs.to_numpy()
            tol = 1e-3 * np.maximum(np.maximum(np.abs(ha), np.abs(hb)), need)
            agree = (sa == sb) & (np.abs(ha - hb) <= tol)
            agree_need = (sa == sb) & (np.abs(ha - hb) <= 1e-3 * need)
            sp = np.abs(a.spending.to_numpy() - b.spending.to_numpy()) <= 1e-3 * need
            rows.append({"case": case, "plan": plan, "variant": v, "status": "ok", "paths": len(a),
                         "agree_share": float(agree.mean()), "agree_share_need_band": float(agree_need.mean()),
                         "pass_need_band": bool(agree_need.mean() >= 0.99),
                         "heirs_max_abs": float(np.max(np.abs(ha - hb))),
                         "spending_within_tie_share": float(sp.mean()),
                         "success_case": float(sa.mean()), "success_rev": float(sb.mean()),
                         "heirs_max_rel": float(np.max(np.abs(ha - hb) / np.maximum(np.maximum(np.abs(ha), np.abs(hb)), need))),
                         "pass": bool(agree.mean() >= 0.99)})
    return pd.DataFrame(rows)


def big_wide(P, variants):
    X = P[P.case.isin(COUPLES) & (P.bank == grid.BANK_BIG) & (P.scenario == "base") & P.variant.isin(variants)]
    w = X.pivot_table(index=["case", "plan", "scenario", "path"], columns="variant",
                      values=["success", "pp_roth_while_pretax_left_years"], aggfunc="first")
    w.columns = [f"{v}_{c}" for c, v in w.columns]
    return w.reset_index()


def split_probe():
    """(Tier 2 audit round 1) checks/out/e9_split_probe.json: Owl plans with a different per-person split of the same
    household conversions, replayed against the original."""
    f = os.path.join(MARRIED, "checks", "out", "e9_split_probe.json")
    if not os.path.exists(f):
        return None
    with open(f) as fh:
        d = json.load(fh)
    rows = {}
    for c, r in d["couples"].items():
        rows[c] = {"alternatives_within_gap": r["alternatives_within_gap"],
                   "no_alternative_within_gap_at_steps_tried": r.get("no_alternative_within_gap_at_steps_tried"),
                   "pass": r["pass"], "pass_need_band": r["pass_need_band"],
                   "agreement": {t: {v: a["agreement"][v]["agree_share_heirs_rel_band"] for v in a["agreement"]}
                                 for t, a in r["alternatives"].items() if "agreement" in a},
                   "objective_rel_diff": {t: a.get("objective_rel_diff") for t, a in r["alternatives"].items()},
                   "effect_original": r["effect_original"],
                   "effect_alternatives": {t: a.get("effect") for t, a in r["alternatives"].items() if "effect" in a},
                   "frac": {t: a.get("frac") for t, a in r["alternatives"].items()},
                   "effect_by_split": r.get("effect_by_split")}
    return {"ok": d["ok"], "tier2_rev": d.get("tier2_rev"), "probe_rev": d.get("probe_rev"), "summary": d["summary"],
            "couples": rows}


def item4_split_sensitivity(sp, v):
    """(round 2) The split probe's evidence for adoption item 4 of variant v: per couple (mc100 base, optimized plan),
    the median-heirs change against V0 on paths both fund (item 4's measure) on the original plan and on every
    alternative within the gap."""
    if not sp or v == "V0":
        return None
    per = {c: r["effect_by_split"][v] for c, r in sp["couples"].items() if r.get("effect_by_split")
           and v in r["effect_by_split"]}
    if not per:
        return {"status": "the split probe output has no per-variant effects (round-1 probe)"}
    rng = [e["item4_pct_range"] for e in per.values() if e.get("item4_pct_range") is not None]
    return {"scope": "split probe, mc100 base, optimized plans, per couple: item 4's median-heirs change (%) on the "
                     "original plan and on each alternative within the gap",
            "item4_pct_by_couple": {c: e["item4_pct"] for c, e in per.items()},
            "max_range_pct": max(rng) if rng else None,
            "couples_below_minus_0_5_on_some_split": sorted(c for c, e in per.items()
                                                            if e["item4_below_minus_0_5_on_some_split"]),
            "couples_below_minus_0_5_on_every_split": sorted(c for c, e in per.items()
                                                             if e["item4_below_minus_0_5_on_every_split"]),
            "couples_median_heirs_effect_sign_change": sorted(c for c, e in per.items()
                                                              if e["minus_V0_median_heirs_sign_change"]),
            "success_effect_same_every_split": all(e["success_effect_same_every_split"] for e in per.values()
                                                   if e["success_effect_same_every_split"] is not None),
            "couples_compared_across_splits": sorted(c for c, e in per.items() if len(e.get("splits", [])) > 1),
            "rule_failures_same_every_split": {c: e.get("rule_failures_same_every_split") for c, e in per.items()}}


def heirs_split_reading(sp):
    """(round 2) How far heirs-level figures depend on Owl's per-person split, from the probe's alternatives within
    the gap (every variant), and the reading that follows."""
    if not sp:
        return {"reading": "pending: no split probe output"}
    s = sp["summary"]
    v0a = s.get("V0_agree_share_heirs_rel_band_within_gap")
    out = {"couples_with_alternative_within_gap": s.get("couples_with_alternative_within_gap"),
           "couples_no_alternative_within_gap_at_steps_tried": s.get("couples_no_alternative_within_gap_at_steps_tried"),
           "success_disagree_within_gap_all_variants": s.get("success_disagree_within_gap_all_variants"),
           "V0_agree_share_heirs_rel_band_within_gap": v0a,
           "V0_heirs_max_rel_diff_within_gap": s.get("V0_heirs_max_rel_diff_within_gap"),
           "V0_heirs_max_abs_diff_within_gap": s.get("V0_heirs_max_abs_diff_within_gap"),
           "median_heirs_effect_sign_change_couples": s.get("median_heirs_effect_sign_change_couples"),
           "rule_failures_0_1pct_same_every_split": s.get("rule_failures_0_1pct_same_every_split")}
    if v0a is None:
        out["heirs_depend_on_split"] = None
        out["reading"] = ("not measured: the split probe output has no alternative within the gap with the round-2 "
                          "fields; re-run checks/e9_split_probe.py")
        return out
    dep = bool(v0a[0] < 0.99)
    rf = s.get("rule_failures_0_1pct_same_every_split") or {}
    rf_vals = [x for per in rf.values() for x in per.values() if x is not None]
    rf_cov = sorted({c for per in rf.values() for c, x in per.items() if x is not None})
    out["heirs_depend_on_split"] = dep
    out["rule_failures_measured_on_couples"] = rf_cov
    sdv = {v: d for v, d in (s.get("success_disagree_within_gap_by_variant") or {}).items() if d}
    out["success_disagree_within_gap_by_variant"] = sdv
    rf_bad = sorted(f"{v} ({c})" for v, per in rf.items() for c, x in per.items() if x is False)
    out["rule_failures_change_on"] = rf_bad
    out["reading"] = (("success: unchanged on every path between equally good splits for V0 and every variant"
                       if not sdv else
                       "success: unchanged on every path between equally good splits for V0 and every variant except "
                       + "; ".join(f"{v} ({', '.join(f'{c}: {n} (path, split) pairs' for c, n in d.items())})"
                                   for v, d in sdv.items()))
                      + (f"; rule failures at 0.1%: the same count on every equally good split for every variant "
                         f"on the couples with truth ({', '.join(rf_cov)})" if rf_vals and all(rf_vals) else
                         (f"; rule failures at 0.1%: the same count on every equally good split on the couples with "
                          f"truth ({', '.join(rf_cov)}) except {', '.join(rf_bad)}" if rf_vals
                          else "; rule failures at 0.1%: not measured (no truth for the probed couples yet)"))
                      + ("; heirs-level figures (median heirs, adoption item 4) of every Tier 2 variant: conditional "
                         "on Owl's per-person split" if dep else
                         "; heirs-level figures: agree within the band at every alternative tried"))
    return out


def split_control_fact():
    """(audit round 3) The split probe's control: Owl re-solved at the SAME split (checks/audit_t2/round3/
    control_baseline.json, from the probe's stored output; no solve). The control already moves V0's heirs on some
    couples, so part of the alternatives' disagreement is re-solve noise, not the split."""
    p = os.path.join(MARRIED, "checks", "audit_t2", "round3", "control_baseline.json")
    if not os.path.exists(p):
        return {"control_fact": "not available (checks/audit_t2/round3/control_baseline.json missing)"}
    with open(p) as f:
        cb = json.load(f)
    ctl = {c: {"agree_share_heirs_rel_band": e["control_vs_original"]["V0"]["agree_share_heirs_rel_band"],
               "heirs_max_abs_diff_usd": e["control_vs_original"]["V0"]["heirs_max_abs_diff"],
               "objective_rel_diff": e["control_objective_rel_diff"]} for c, e in cb.items()}
    alt = [a["V0_vs_control"]["agree_share_heirs_rel_band"] for e in cb.values() for a in e["alternatives"].values()]
    moved = sorted(c for c, x in ctl.items() if x["agree_share_heirs_rel_band"] < 0.99)
    return {"control_V0_vs_original": ctl, "control_agreement_min_V0": min(x["agree_share_heirs_rel_band"]
                                                                          for x in ctl.values()),
            "alternatives_vs_control_agree_range": [min(alt), max(alt)] if alt else None,
            "control_fact": (f"the control re-solve at the same split already moves V0's heirs on {', '.join(moved)} "
                             + "; ".join(f"{c}: agreement {ctl[c]['agree_share_heirs_rel_band']:.2f}, up to "
                                         f"${ctl[c]['heirs_max_abs_diff_usd']:,.0f}" for c in moved)
                             + (f"; against the control the alternatives within the gap agree on "
                                f"{min(alt):.2f}-{max(alt):.2f} of paths" if alt else "")
                             + "; part of the heirs-level disagreement between splits is the re-solve itself")}


def main():
    b_rec = bm()
    C, P = load_cells()
    T = load_truth()
    Ttd = load_truth_today()
    expect_rep = len(gm.replay_cells("tier2")) + len(gm.replay_cells("tier2_rev"))
    expect_tr = len(gm.truth_cells("tier2_truth_f03"))
    status = {"replay_cells_found": int(len(C)), "replay_cells_expected": expect_rep,
              "replay_status": C.status.value_counts().to_dict() if len(C) else {},
              "tier2_rev": C.tier2_rev.value_counts().to_dict() if "tier2_rev" in C else {},
              "truth_cells_found": int(T[["case", "plan", "scenario"]].drop_duplicates().shape[0]) if len(T) else 0,
              "truth_cells_expected": expect_tr,
              "truth_today_cells_found": int(Ttd[["case", "plan"]].drop_duplicates().shape[0]) if len(Ttd) else 0,
              "truth_today_cells_expected": len(gm.truth_cells("tier2_truth_today"))}
    out = {"status": status, "analysis_choices": ANALYSIS_CHOICES}
    print(status, flush=True)
    save(C.drop(columns=[c for c in C.columns if c.startswith("by_")]), "T2_cells")
    F = plan_flags(C)
    save(F, "T2_plan_flags")
    out["plan_flags"] = F.to_dict(orient="records")
    flags = {(r.case, r.plan): bool(r.loop_flag) for r in F.itertuples()} if "loop_flag" in F else {}
    S = success_table(C, P)
    S["loop_flag"] = [flags.get((r.case, r.plan)) for r in S.itertuples()]
    save(S, "T2_success")
    W = wide(P, COUPLES, VARS, grid.BANK_SMALL, SCEN)
    if len(T):
        W = W.merge(T, on=["case", "plan", "scenario", "path"], how="left")
        Wt = W[W.owl_spending.notna()].copy()
    else:
        Wt = W.iloc[0:0].copy()
    out["paths_with_truth"] = int(len(Wt))
    B = couple_bm(Wt, Ttd, b_rec)
    b_m = B["b_m"]
    out["b_m"] = b_m
    out["b_m_terms"] = B
    bands = tuple(sorted(set(BANDS) | {b_m}))
    out["bands"] = list(bands)
    # the Roth retainer, every variant
    RT = retainer_table(C, Wt, b_m)
    if not len(RT):
        RT = pd.DataFrame({"variant": [], "plan": []})
    save(RT, "T2_retainer")
    out["retainer_both_plans"] = {r["variant"]: {k: r[k] for k in r if k not in ("variant", "plan")}
                                  for r in RT[RT.plan == "both"].to_dict(orient="records")}
    # spouse-order gate (code symmetry and the withdrawal split) and the conversion-split probe
    SO = spouse_order(P)
    save(SO, "T2_spouse_order")
    so_ok = bool(len(SO) and (SO.status == "ok").all() and SO["pass"].all())
    so_need = (bool(len(SO) and (SO.status == "ok").all() and SO["pass_need_band"].fillna(False).astype(bool).all())
               if "pass_need_band" in SO else None)
    e9 = os.path.join(MARRIED, "checks", "out", "e9_vcases.json")
    e9_ok = e9_need = None
    if os.path.exists(e9):
        with open(e9) as f:
            e9s = json.load(f)["summary"]
        e9_ok = bool(e9s["spouse_order_pass"] == e9s["spouse_order_tests"])
        if "spouse_order_pass_need_band" in e9s:
            e9_need = bool(e9s["spouse_order_pass_need_band"] == e9s["spouse_order_tests"])
    sp = split_probe()
    sym = bool(so_ok and e9_ok)
    robust = bool(sym and sp is not None and sp["ok"])
    out["spouse_order"] = {
        "scope": "code symmetry and Owl's withdrawal split only (the reversed plans mirror the conversion split)",
        "grid_cells_pass": so_ok, "grid_cells_pass_need_band": so_need, "e9_pass": e9_ok, "e9_pass_need_band": e9_need,
        "min_agree_share": float(SO.agree_share.min()) if len(SO) and "agree_share" in SO else None,
        "min_agree_share_need_band": (float(SO.agree_share_need_band.min()) if len(SO) and "agree_share_need_band" in SO
                                      else None),
        "rows_failing_need_band": (SO[(SO.status == "ok") & ~SO.pass_need_band.fillna(False).astype(bool)][["case", "plan", "variant",
                                                                                   "agree_share_need_band",
                                                                                   "heirs_max_abs"]]
                                   .to_dict(orient="records") if "pass_need_band" in SO else None),
        "code_symmetry_gate": sym}
    out["split_probe"] = sp
    out["vm2_vm3_reading"] = ("robust to Owl's per-person split (spouse-order gate and conversion-split probe pass)"
                              if robust else "conditional on Owl's per-person split")
    gate = robust
    out["vm2_vm3_gate"] = {"spouse_order_gate": sym, "split_probe_pass": bool(sp is not None and sp["ok"]),
                           "gate_passed": gate,
                           "statement": ("VM2, VM2r and VM3 can be adopted only if the spouse-order gate and the "
                                         "conversion-split probe both pass" + ("" if gate else
                                                                               "; the split probe fails, so they "
                                                                               "cannot be adopted now"))}
    out["heirs_split_reading"] = heirs_split_reading(sp)
    out["heirs_split_reading"].update(split_control_fact())
    if len(Wt):
        K = pd.concat([classes(Wt, VARS, bands).assign(plan="both", case="all"),
                       classes(Wt, VARS, bands, by=("plan",)).assign(case="all"),
                       classes(Wt, VARS, bands, by=("case", "plan"))], ignore_index=True)
        K["loop_flag"] = [flags.get((r.case, r.plan)) if r.case != "all" else None for r in K.itertuples()]
        save(K, "T2_classes")
        k0 = K[(K.case == "all") & (K.plan == "both")]
        out["classes_0.1pct"] = {r.variant: {"paths": r.paths, "fails": r.fails, "market": r.market, "tie": r.tie,
                                             "rule": r.rule, "rule_per_100": r.rule_per_100}
                                 for r in k0[k0.band_value == 0.001].itertuples()}
        out["classes_b_m"] = {r.variant: {"rule": r.rule, "rule_per_100": r.rule_per_100}
                              for r in k0[np.isclose(k0.band_value, b_m)].itertuples()}
        kf = K[(K.case != "all") & (K.band_value == 0.001) & (K.variant == "V0")]
        out["v0_rule_failures_0.1pct_by_loop_flag"] = {str(k): int(g.rule.sum()) for k, g in kf.groupby("loop_flag")}
        # triggers
        cv0 = C[(C.status == "ok") & (C.variant == "V0") & (C.bank == grid.BANK_SMALL) & C.scenario.isin(SCEN)
                & C.case.isin(COUPLES)].copy()
        trig = {"T1": ga.trigger_t1(Wt, cv0, "case", b_m), "T2": ga.trigger_t2(Wt, cv0),
                "T3": trigger_t3(C, Wt, b_m), "T4": trigger_t4(C), "T5": trigger_t5(C, Wt, b_m)}
        out["triggers"] = trig
        bands2 = (("0.1%", 0.001), ("b_m", b_m))
        big = big_wide(P, VARS)
        # (round 2) the trigger alone; the VM2/VM2r/VM3 gate is a separate field and enters adopt on its own
        tr = {"VM1": trig["T1"]["T1_fires"], "VM4": trig["T2"]["T2_fires"], "VM5": None,
              "VS1": trig["T5"]["T5_fires"], "VM2": bool(trig["T3"]["T3_fires"]),
              "VM2r": bool(trig["T3"]["T3_fires"]), "VM3": bool(trig["T4"]["T4_fires"]),
              "V6": None, "V7": None}
        A, rows = {}, []
        for v in ("VM1", "VM4", "VM5", "VS1", "VM2", "VM2r", "VM3", "V6", "V7"):
            X = Wt[Wt[f"{v}_success"].notna()] if f"{v}_success" in Wt else None
            if X is None or not len(X):
                continue
            bg = big[big[f"{v}_success"].notna()] if f"{v}_success" in big else None
            a = ga.adoption(X, v, bands2, "case", big=bg, trigger=tr[v], label="vcases couples (Tier 2)")
            if v in ("VM2", "VM2r", "VM3"):  # (round 2) gate separate from the trigger; adopt needs both
                a["gate_passed"] = gate
                # (audit round 3) blocked by the gate only where everything else passes: the trigger fired and
                # items 2-6 pass at that band (ga.adoption's adopt before the gate), and the gate fails
                a["adopt_blocked_by_gate"] = {bl: bool(ok and not gate) for bl, ok in a["adopt"].items()}
                a["adopt"] = {bl: bool(ok and gate) for bl, ok in a["adopt"].items()}
            # (round 2) the retainer next to every adoption row: the variant and V0 on the SAME cells and paths
            a.update(retainer_matched(C, X, v))
            a["item4_split_sensitivity"] = item4_split_sensitivity(sp, v)
            if v in ("V6", "V7"):
                a["note"] = "reported, not adopted: puts Roth ahead of some pre-tax"
                a["adopt"] = {k: False for k in a["adopt"]}
            if v in ("VM2", "VM2r", "VM3"):
                a["reading"] = out["vm2_vm3_reading"]
            if v == "VM2":
                a["note"] = ("VM2's measured effect includes Roth retainer breaches: the moved conversions are drawn by "
                             "the receiving spouse's planned Roth shares inside Owl's four-year retainer (see "
                             "retainer_breach_*); VM2r is the sensitivity without that. VM2 can only add conversion "
                             "where the household income cap has room (T3 xmax_other_room_net).")
            if v == "VM2r":
                a["note"] = ("VM2 moving conversion only into a spouse with no planned Roth draw in the next four "
                             "years; same trigger as VM2 (T3)")
            A[v] = a
            fl = ga.flat(a)
            if isinstance(a.get("adopt_blocked_by_gate"), dict):  # (audit round 3) one value per band row
                for r in fl:
                    r["adopt_blocked_by_gate"] = a["adopt_blocked_by_gate"][r["band"]]
            rows += fl
        save(pd.DataFrame(rows), "T2_adoption")
        out["adoption"] = A
    E = events_table(C)
    save(E, "T2_events_v0")
    out["events_v0_totals"] = {c: (int(E[c].sum()) if c.endswith("_py") else float(E[c].sum()))
                               for c in E.columns if c.endswith("_py") or c.endswith("_usd")}
    out["success"] = S.to_dict(orient="records")
    p = os.path.join(TABLES, "T2_summary.json")
    with open(p + ".tmp", "w") as f:
        json.dump(_j(out), f, indent=1, default=str)
    os.replace(p + ".tmp", p)
    print("->", p)


if __name__ == "__main__":
    main()
