"""Quick test of the 2026-12-06 rule fixes against the archived cells (no Owl solve).
usage: test_fix.py case [scenario]"""
import json, os, sys
S = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
B = f"{S}/replay_scope/broad"
os.environ["ANALYST_AGENT_ENGINES"] = "owl"
sys.path.insert(0, f"{B}/rules")
import numpy as np
import cases, rules, run_cell
OLD = f"{B}/archive/2026-12-06_before_fixes/raw/replay"
if not os.path.isdir(OLD):
    OLD = f"{B}/raw/replay"
cid = sys.argv[1]
sc = sys.argv[2] if len(sys.argv) > 2 else "base"
rs = cases.load_run_setup(cid)
inputs = cases.scenario_inputs(rs, sc, "mc100")
for plan in ("optimized", "base"):
    for v in ("V0", "V1", "V5"):
        new = run_cell.cell(rs, plan, sc, "mc100", v, rules.PRIMARY, True, inputs)
        old = json.load(open(f"{OLD}/{cid}/{plan}__{sc}__mc100__{v}.json"))
        so, sn = np.array(old["per_path"]["success"]), np.array(new["per_path"]["success"])
        ho, hn = np.array(old["per_path"]["heirs"]), np.array(new["per_path"]["heirs"])
        eo, en = old["counters"]["main"]["events"], new["counters"]["main"]["events"]
        def k(e, n): return (e[n]["path_years"], e[n]["by_year"][0]) if n in e else None
        print(f"{cid} {plan:9s} {v}: success {so.mean():.2f}->{sn.mean():.2f} flips {int((so != sn).sum())} "
              f"heirs maxabs {np.max(np.abs(ho - hn)):.2f} | cap(py,yr0) {k(eo,'income_cap_binding')}->{k(en,'income_cap_binding')} "
              f"rmd_over_cap {k(eo,'rmd_over_cap')}->{k(en,'rmd_over_cap')} topup {k(eo,'topup_any')}->{k(en,'topup_any')} "
              f"rmd_unmet {k(eo,'rmd_unmet')}->{k(en,'rmd_unmet')} rmd_room_cut {k(en,'rmd_room_conv_cut')} "
              f"figs p10 {old['figures']['sustainable_spending']:.0f}->{new['figures']['sustainable_spending']:.0f}")
