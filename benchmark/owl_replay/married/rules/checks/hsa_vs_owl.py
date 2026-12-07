"""The HSA cap on market paths, against Owl's per-path truth (an evaluation, not a check that must
pass). For the two HSA cases, mc100, base scenario, both plans: V0 (HSA cap, HSA before Roth),
V2 (HSA cap, Roth before HSA) and V3 (no HSA cap) against Owl (truth_cell.py output, Owl as
committed). Per variant: path agreement with Owl (both funded / rule only / Owl only / neither),
ties, success and p10 against Owl, and the HSA counters. A rule that ignored Owl's cap (V3) would
fund paths with HSA money Owl may not spend.
Needs out/truth/<case>/<plan>__base__mc100__owl-today.json.   Output: checks/out/hsa_vs_owl.json
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import cases  # noqa: E402
import rules  # noqa: E402
from cases import np  # noqa: E402

res = {}
for case in ("demo_hsa_early", "demo_hsa_medicare"):
    rs = cases.load_run_setup(case)
    rates, R, _ = cases.scenario_inputs(rs, "base", "mc100")
    res[case] = {}
    for w in ("optimized", "base"):
        truth = json.load(open(f"{ROOT}/out/truth/{case}/{w}__base__mc100__owl-today.json"))
        owl_ok = np.array(truth["per_path"]["success"], bool)
        owl_g = np.array(truth["per_path"]["spending"])
        row = {"owl": {k: truth["figures"][k] for k in ("probability_of_success", "sustainable_spending",
                                                         "median_net_to_heirs", "healthcare_risk")}}
        for v in ("V0", "V2", "V3"):
            fig, extra, pp, cnt = rules.figures_v(R[w], rates, rules.VARIANTS[v], rules.PRIMARY, per_path=True,
                                                  counters=True)
            ok = pp["success"]
            ev = cnt["main"]["events"]
            rule_fail_owl_ok = ~ok & owl_ok
            row[v] = {
                "success": fig["probability_of_success"],
                "success_minus_owl_pts": round(100 * (fig["probability_of_success"] - truth["figures"]["probability_of_success"]), 2),
                "p10_err_pct": round(100 * (fig["sustainable_spending"] / truth["figures"]["sustainable_spending"] - 1), 3),
                "median_heirs_err_pct": None if not truth["figures"]["median_net_to_heirs"] else
                round(100 * (fig["median_net_to_heirs"] / truth["figures"]["median_net_to_heirs"] - 1), 2),
                "agreement": {"both": int(np.sum(ok & owl_ok)), "rule_only": int(np.sum(ok & ~owl_ok)),
                              "owl_only": int(np.sum(rule_fail_owl_ok)), "neither": int(np.sum(~ok & ~owl_ok))},
                "owl_only_rule_margin_pct": sorted(round(100 * float(g / rs.target - 1), 3)
                                                   for g in pp["spending"][rule_fail_owl_ok]),
                "rule_only_owl_margin_pct": sorted(round(100 * float(g / rs.target - 1), 4)
                                                   for g in owl_g[ok & ~owl_ok]),
                "ties": extra["ties"],
                "hsa_events": {k: {kk: ev[k][kk] for kk in ("path_years", "paths", "usd_real")}
                               for k in ("hsa_cap_shares", "hsa_cap_topup", "topup_hsa", "topup_roth", "plan_edge_hsa")},
                "stranded_hsa_on_failing_paths_median": None if ok.all() else
                round(float(np.nanmedian(pp["fail_bal_left"][~ok, 3])), 2),
            }
            print(case, w, v, {k: row[v][k] for k in ("success", "success_minus_owl_pts", "p10_err_pct", "agreement",
                                                      "ties")}, flush=True)
        res[case][w] = row
json.dump(res, open(f"{HERE}/out/hsa_vs_owl.json", "w"), indent=1)
