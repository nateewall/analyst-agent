"""Every rule against Owl's ground truth, per case x plan x bank, plus the mean-path check.

usage: evaluate.py <case,case,...> [rules]     (needs out/truth_<bank>_<case>.npz from truth.py)
Output: out/eval_<case>.json
"""

import json
import sys
import time

from cases import OUT, Setup, np, rule_params_for
import rules

BANKS = ("mc100", "s2002x200")
FIG = ("probability_of_success", "shortfall_severity", "sustainable_spending", "median_net_to_heirs",
       "healthcare_risk", "early_retirement_risk", "inflation_risk")


def agreement(rule_ok, owl_ok):
    return {"both": int(np.sum(rule_ok & owl_ok)), "rule_only": int(np.sum(rule_ok & ~owl_ok)),
            "owl_only": int(np.sum(~rule_ok & owl_ok)), "neither": int(np.sum(~rule_ok & ~owl_ok))}


def mean_path(s, R, which, rule, meta):
    """On Owl's own mean-rate path: spending, heirs and conversions against Owl's solution."""
    _, plan = s.plan(which)
    N = R.P.N
    mean = s.mean_rates()
    r = rules.replay(R, mean, rule, detail=True)
    # sustainable spending on the mean path: 16-step bisection in [0, 2 x need]
    lo, hi = np.zeros(1), np.full(1, 2 * s.target)
    for _ in range(16):
        mid = 0.5 * (lo + hi)
        ok = rules.replay(R, mean, rule, need_real=mid)["success"]
        lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
    x_rule, x_owl = r["x_n"][0], plan.x_in[0, :N]
    w_rule = r["w_n"][0]
    w_owl = plan.w_ijn[0, :, :N]
    owl_g = meta[which]["mean_path_owl_maxSpending"]
    return {
        "success_at_need": bool(r["success"][0]),
        "heirs_rule": round(float(r["bequest_real"][0])),
        "heirs_owl_plan": round(float(plan.bequest)),
        "heirs_err_pct_vs_plan": round(100 * (float(r["bequest_real"][0]) / float(plan.bequest) - 1), 2),
        "sustainable_rule": round(float(lo[0])),
        "maxSpending_owl_same_pins": None if owl_g is None else round(owl_g),
        "sustainable_err_pct_vs_owl": None if owl_g is None else round(100 * (float(lo[0]) / owl_g - 1), 2),
        "conv_total_rule": round(float(x_rule.sum())),
        "conv_total_owl": round(float(x_owl.sum())),
        "conv_max_abs_year_err": round(float(np.max(np.abs(x_rule - x_owl)))),
        "withdrawals_max_abs_year_err": round(float(np.max(np.abs(w_rule[:3] - w_owl[:3])))),
    }


def run_case(case, rule_list):
    s = Setup(case)
    import os
    path = f"{OUT}/eval_{case}.json"
    res = json.load(open(path)) if os.path.exists(path) else {"case": case, "target": s.target, "rules": []}
    done = set(res["rules"])
    rule_list = [r for r in rule_list if r not in done]  # merge: only rules not yet evaluated
    res["rules"] = res["rules"] + rule_list
    Rs = {w: rule_params_for(s, w) for w in ("optimized", "base")}
    for bank in BANKS:
        truth = np.load(f"{OUT}/truth_{bank}_{case}.npz")
        meta = json.load(open(f"{OUT}/truth_{bank}_{case}.json"))
        rates = s.rates(bank)
        k = rules.stress_sets(rates)[0]
        bank_res = res.get(bank) or {"owl": {w: meta[w]["figures"] for w in ("optimized", "base")}}
        if bank == "mc100":
            res["owl_mean_path"] = {w: {kk: meta[w][kk] for kk in ("mean_path_owl_maxSpending",
                                                                    "mean_path_owl_maxBequest_at_need",
                                                                    "deterministic_plan_bequest")}
                                    for w in ("optimized", "base")}
        for rule in rule_list:
            rr = {}
            for which in ("optimized", "base"):
                R = Rs[which]
                t = time.perf_counter()
                fig, pp = rules.figures(R, rates, rule, per_path=True)
                wall = time.perf_counter() - t
                owl_ok = truth[f"{which}_success"]
                owl_g = truth[f"{which}_spending"]
                owl_h = truth[f"{which}_heirs"]
                both = pp["success"] & owl_ok
                hratio = pp["heirs"][both] / np.maximum(owl_h[both], 1.0)
                bf = ~pp["success"] & ~owl_ok
                gerr = pp["spending"][bf] / np.maximum(owl_g[bf], 1.0) - 1
                stress = {}
                for kind in ("healthcare", "early", "inflation"):
                    o = truth[f"{which}_stress_{kind}"] >= s.target * (1 - 1e-6)
                    stress[kind] = agreement(pp[f"stress_{kind}"], o)
                rr[which] = {
                    "figures": fig,
                    "wall_s": round(wall, 3),
                    "agreement": agreement(pp["success"], owl_ok),
                    "heirs_ratio_on_both_funded": {q: round(float(np.quantile(hratio, q)), 3)
                                                   for q in (0.1, 0.5, 0.9)} if both.any() else None,
                    "spending_err_on_both_failing_pct": {q: round(100 * float(np.quantile(gerr, q)), 2)
                                                         for q in (0.1, 0.5, 0.9)} if bf.any() else None,
                    "stress_agreement": stress,
                    "first_fail_years_rule_only_failures": sorted(int(v) for v in pp["first_fail"][~pp["success"] & owl_ok]),
                    # where the disagreements sit: the rule's sustainable spending over the need
                    "owl_only_rule_margin_pct": sorted(round(100 * float(v / s.target - 1), 2)
                                                       for v in pp["spending"][~pp["success"] & owl_ok]),
                    "rule_only_owl_margin_pct": sorted(round(100 * float(v / s.target - 1), 2)
                                                       for v in owl_g[pp["success"] & ~owl_ok]),
                    # a band re-solve: rule-failing paths within m% of the need, and the Owl-only paths it catches
                    "band": {f"{m}%": [int(np.sum(~pp["success"] & (pp["spending"] >= s.target * (1 - m / 100)))),
                                       int(np.sum(~pp["success"] & owl_ok & (pp["spending"] >= s.target * (1 - m / 100))))]
                             for m in (1, 2, 3, 5)},
                }
            rr["gain_rule"] = rr["optimized"]["figures"]["probability_of_success"] - rr["base"]["figures"]["probability_of_success"]
            rr["gain_owl"] = (bank_res["owl"]["optimized"]["probability_of_success"]
                              - bank_res["owl"]["base"]["probability_of_success"])
            bank_res[rule] = rr
            print(case, bank, rule, "opt", round(rr["optimized"]["figures"]["probability_of_success"], 3),
                  rr["optimized"]["agreement"], "base", round(rr["base"]["figures"]["probability_of_success"], 3),
                  rr["base"]["agreement"], f"{rr['optimized']['wall_s']}s", flush=True)
        bank_res["stress_paths"] = int(k)
        res[bank] = bank_res
    res.setdefault("mean_path", {})
    meta = json.load(open(f"{OUT}/truth_mc100_{case}.json"))
    for rule in rule_list:
        res["mean_path"][rule] = {w: mean_path(s, Rs[w], w, rule, meta) for w in ("optimized", "base")}
    with open(f"{OUT}/eval_{case}.json", "w") as f:
        json.dump(res, f, indent=1, default=float)


if __name__ == "__main__":
    rule_list = sys.argv[2].split(",") if len(sys.argv) > 2 else list(rules.RULES)
    for c in sys.argv[1].split(","):
        run_case(c, rule_list)
