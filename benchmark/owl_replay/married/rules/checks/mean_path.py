"""Check (b): on Owl's own mean path, V0 (primary settings) reproduces Owl's plan: conversions to the
dollar, heirs within 0.6%, the need funded in every year. Cases: the 7 original cases and the two
HSA cases (demo_hsa_early: retired at 58, HSA cap = other medical expenses until Medicare;
demo_hsa_medicare: 67, on Medicare). Both plans.

Also, per HSA case: the replay's HSA cap in every year against Owl's own (plan.medicare_n +
plan.other_medical_n, the right-hand side of _add_hsa_medical_cap), Owl's HSA withdrawals against
that cap, and the guardrail counters on the mean path (a rule that reproduces the plan should fire
no guardrail there).

usage: mean_path.py [case,case,...] [output.json]       Output: checks/out/mean_path.json (default)
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from cases import CASES, Setup, np, rule_params_for  # noqa: E402
import rules  # noqa: E402

V0 = rules.VARIANTS["V0"]
DEFAULT = CASES + ["demo_hsa_early", "demo_hsa_medicare"]


def run(case):
    s = Setup(case)
    mean = s.mean_rates()
    out = {"target": s.target}
    for w in ("optimized", "base"):
        R = rule_params_for(s, w)
        _, plan = s.plan(w)
        N = R.P.N
        r = rules.replay_v(R, mean, V0, rules.PRIMARY, detail=True)
        C = rules.Counters(1, N)
        rules.replay_v(R, mean, V0, rules.PRIMARY, C=C)
        ev = {k: v["path_years"] for k, v in C.summary(V0)["events"].items() if v["path_years"]}
        x_rule, x_owl = r["x_n"][0], plan.x_in[0, :N]
        w_rule, w_owl = r["w_n"][0], plan.w_ijn[0, :, :N]
        heirs_rule, heirs_owl = float(r["bequest_real"][0]), float(plan.bequest)
        row = {
            "success_at_need": bool(r["success"][0]),
            "min_spend_ratio": float(r["min_ratio"][0]),
            "conv_total_rule": round(float(x_rule.sum()), 2),
            "conv_total_owl": round(float(x_owl.sum()), 2),
            "conv_max_abs_year_err": round(float(np.max(np.abs(x_rule - x_owl))), 4),
            "withdrawal_max_abs_year_err": {a: round(float(np.max(np.abs(w_rule[j] - w_owl[j]))), 2)
                                            for j, a in enumerate(rules.ACCT)},
            "heirs_rule": round(heirs_rule, 2),
            "heirs_owl_plan": round(heirs_owl, 2),
            "heirs_err_pct": round(100 * (heirs_rule / heirs_owl - 1), 3),
            "events_on_mean_path": ev,
        }
        if R.P.b0[3] > 0:
            owl_cap = (np.asarray(plan.medicare_n)[:N] + np.asarray(plan.other_medical_n)[:N]).astype(float)
            rep_cap = r["hsa_room_n"][0]
            valid = np.isfinite(rep_cap)
            hsa_owl = w_owl[3]
            row["hsa"] = {
                "other_medical_k": R.P.other_med_k,
                "medicare_years": int(np.sum(R.P.med_frac > 0)),
                "cap_years_compared": int(valid.sum()),
                "cap_max_abs_diff_vs_owl": round(float(np.max(np.abs(rep_cap[valid] - owl_cap[valid]))), 6),
                "cap_year0_owl": round(float(owl_cap[0]), 2),
                "cap_year0_replay": round(float(rep_cap[0]), 2),
                "owl_hsa_withdrawals_total": round(float(hsa_owl.sum()), 2),
                "owl_years_at_cap": int(np.sum(hsa_owl >= owl_cap - 1.0) - np.sum((hsa_owl <= 1.0) & (owl_cap <= 1.0))),
                "owl_years_drawing_hsa": int(np.sum(hsa_owl > 1.0)),
                "owl_max_over_cap": round(float(np.max(hsa_owl - owl_cap)), 4),
                "replay_hsa_max_abs_year_err": round(float(np.max(np.abs(w_rule[3] - hsa_owl))), 4),
                "cap_by_year_owl": [round(float(v), 2) for v in owl_cap],
                "cap_by_year_replay": [None if not np.isfinite(v) else round(float(v), 2) for v in rep_cap],
                "owl_hsa_by_year": [round(float(v), 2) for v in hsa_owl],
            }
        out[w] = row
        print(case, w, {k: v for k, v in row.items() if k not in ("hsa",)},
              {k: v for k, v in row.get("hsa", {}).items() if not k.endswith("by_year")}, flush=True)
    return out


if __name__ == "__main__":
    cases = sys.argv[1].split(",") if len(sys.argv) > 1 else DEFAULT
    path = f"{HERE}/out/" + (sys.argv[2] if len(sys.argv) > 2 else "mean_path.json")
    res = json.load(open(path)) if os.path.exists(path) else {}
    for c in cases:
        res[c] = run(c)
    rows = [(c, w, res[c][w]) for c in res for w in ("optimized", "base") if w in res[c]]
    res["SUMMARY"] = {
        "cells": len(rows),
        "all_success_at_need": all(r["success_at_need"] for _, _, r in rows),
        "conv_max_abs_year_err_worst": max(r["conv_max_abs_year_err"] for _, _, r in rows),
        "heirs_err_pct_worst_abs": max(abs(r["heirs_err_pct"]) for _, _, r in rows),
        "hsa_cap_max_abs_diff_worst": max([r["hsa"]["cap_max_abs_diff_vs_owl"] for _, _, r in rows if "hsa" in r] or [None]),
    }
    json.dump(res, open(path, "w"), indent=1)
    print(res["SUMMARY"])
