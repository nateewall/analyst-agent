"""Run rules_hsa's own R7 (read only: imported from replay_scope/rules_hsa, nothing written there;
run with PYTHONDONTWRITEBYTECODE=1) on the 7 original cases, mc100, both plans, and save its
figures and per-path arrays for checks/regress_r7.py.
Output: checks/out/rules_hsa_r7_<case>.npz and rules_hsa_r7_figures.json
"""
import json
import os
import sys

RH = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules_hsa"
OUTD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
sys.path.insert(0, RH)
from cases import CASES, Setup, np, rule_params_for  # noqa: E402  rules_hsa's
import rules  # noqa: E402  rules_hsa's

assert os.path.dirname(rules.__file__) == RH, rules.__file__
figs = {}
for case in CASES:
    s = Setup(case)
    rates = s.rates("mc100")
    arrays = {}
    for w in ("optimized", "base"):
        R = rule_params_for(s, w)
        fig, pp = rules.figures(R, rates, "R7", per_path=True)
        figs[f"{case}/{w}"] = fig
        for k, v in pp.items():
            arrays[f"{w}_{k}"] = v
    np.savez(os.path.join(OUTD, f"rules_hsa_r7_{case}.npz"), **arrays)
    print(case, {w: figs[f"{case}/{w}"]["probability_of_success"] for w in ("optimized", "base")}, flush=True)
json.dump(figs, open(os.path.join(OUTD, "rules_hsa_r7_figures.json"), "w"), indent=1)
