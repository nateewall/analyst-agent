"""Check (a): with no HSA, rules_hsa's tolerance (1e-3) and 10-step bisection, V0 reproduces
rules_hsa's R7 exactly on the 7 original cases (mc100, both plans): the seven figures equal
(a) the saved rules_hsa/out/eval_<case>.json figures and (b) a live run of rules_hsa's code
(checks/dump_rules_hsa_r7.py), and every per-path array is bit-identical, with counters on and off.
Output: checks/out/regress_r7.json
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from cases import CASES, Setup, np, rule_params_for  # noqa: E402
import rules  # noqa: E402

RH_OUT = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules_hsa/out"
live = json.load(open(f"{HERE}/out/rules_hsa_r7_figures.json"))
V0 = rules.VARIANTS["V0"]
res, all_ok = {}, True
for case in CASES:
    s = Setup(case)
    rates = s.rates("mc100")
    saved = json.load(open(f"{RH_OUT}/eval_{case}.json"))["mc100"]["R7"]
    dump = np.load(f"{HERE}/out/rules_hsa_r7_{case}.npz")
    for w in ("optimized", "base"):
        R = rule_params_for(s, w)
        assert R.P.b0[3] == 0 and R.P.other_med_k == 0 and R.P.med_rate == 0
        row = {}
        for cnt in (False, True):
            fig, extra, pp, _ = rules.figures_v(R, rates, V0, rules.LEGACY, per_path=True, counters=cnt)
            tag = "counters_on" if cnt else "counters_off"
            row[f"{tag}_eq_saved_eval"] = fig == saved[w]["figures"]
            row[f"{tag}_eq_live_rules_hsa"] = fig == live[f"{case}/{w}"]
            same = {}
            for k in ("success", "spending", "heirs", "first_fail", "stress_healthcare", "stress_early",
                      "stress_inflation"):
                same[k] = bool(np.array_equal(pp[k], dump[f"{w}_{k}"]))
            row[f"{tag}_per_path_identical"] = same
            ok = row[f"{tag}_eq_saved_eval"] and row[f"{tag}_eq_live_rules_hsa"] and all(same.values())
            all_ok &= ok
        row["figures"] = fig
        res[f"{case}/{w}"] = row
        print(case, w, {k: v for k, v in row.items() if k != "figures"}, flush=True)
res["ALL_IDENTICAL"] = bool(all_ok)
json.dump(res, open(f"{HERE}/out/regress_r7.json", "w"), indent=1)
print("ALL_IDENTICAL", all_ok)
