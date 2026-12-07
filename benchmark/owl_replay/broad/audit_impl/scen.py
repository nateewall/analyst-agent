import os, sys, json
S="/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
os.environ["ANALYST_AGENT_ENGINES"]="owl"
sys.path.insert(0, f"{S}/replay_scope/broad/rules")
import numpy as np
import cases, rules
cid = sys.argv[1]
rs = cases.load_run_setup(cid)
base_rates, Rb, _ = cases.scenario_inputs(rs, "base", "mc100")
for sc in cases.SCENARIOS:
    rates, R, notes = cases.scenario_inputs(rs, sc, "mc100")
    P0, P1 = Rb["optimized"].P, R["optimized"].P
    diffs = [f.name for f in __import__("dataclasses").fields(P0) if not np.array_equal(np.asarray(getattr(P0, f.name), dtype=object), np.asarray(getattr(P1, f.name), dtype=object))]
    same_rates = np.array_equal(rates, base_rates)
    mr = rates.mean(axis=(0, 1))
    print(f"{sc:24s} same paths as base: {same_rates}; mean rates {np.round(mr,4)}; P fields changed: {diffs}; notes: {json.dumps(notes)[:200]}")
    if sc == "social_security_cut":
        yr = 2026 + np.arange(P0.N)
        print("   zeta base:", np.round(P0.zeta[6:10]), " scen:", np.round(P1.zeta[6:10]), " years", yr[6:10], " ratio", np.round(P1.zeta[6:10] / np.where(P0.zeta[6:10] > 0, P0.zeta[6:10], 1), 4))
    if sc == "tax_cuts_expire_early":
        print("   sigma_unit base:", np.round(P0.sigma_unit[:5]), " scen:", np.round(P1.sigma_unit[:5]))
        print("   theta col2 base:", np.round(P0.theta[:, 2], 3), " scen:", np.round(P1.theta[:, 2], 3))
        print("   bonus_count base:", P0.bonus_count[:5], "scen:", P1.bonus_count[:5], " st_fed_sd", P0.st_fed_sd[:3])
