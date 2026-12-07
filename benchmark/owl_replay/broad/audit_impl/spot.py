import os, sys, json, pickle
S="/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
os.environ["ANALYST_AGENT_ENGINES"]="owl"
sys.path.insert(0, f"{S}/replay_scope/broad/rules")
import numpy as np
import rules, replay_base as rb
m=json.load(open(f"{S}/replay_scope/broad/cases/manifest.json"))
E={e["id"]:e for e in m["cases"]}
ids=sys.argv[1:]
for cid in ids:
    e=E[cid]; r=e["record"]
    blob=pickle.load(open(f"{S}/replay_scope/broad/rules/out/setup_cache/{cid}.pkl","rb"))
    P=blob["R"]["base"].P
    print("=====",cid, r["filing_status"], r["state"], "born",r["birth_year"],"plan_yr",r["planning_year"],"ss_age",round(r["ss_age"],3))
    print(" N",P.N," yob",P.yob, "last plan year", 2026+P.N-1)
    print(" b0", np.round(P.b0), " rec", [round(r[k]) for k in ("balance_taxable","balance_pre","balance_roth","balance_hsa")])
    print(" alpha acct0 classes yr0", np.round(P.alpha[0,:,0],3), " hsa", np.round(P.alpha[3,:,0],3), "mix", r["target_asset_mix"])
    print(" zeta first 6", np.round(P.zeta[:6],1), " ss_income", round(r["ss_income"],1))
    print(" need_real", round(P.need_real,2), " exp+health", round(r["expenses"]+r["health_expenses"],2), "diff", round(r["expenses"]+r["health_expenses"]-P.need_real,2))
    print(" other_med_k", round(P.other_med_k,2), " health", round(r["health_expenses"],2), "med_rate", P.med_rate)
    print(" med_frac first 8", P.med_frac[:8], " fees_b0", P.fees_b[0], "fees_d0", P.fees_d[0])
    print(" rho first 10", np.round(P.rho[:10],4))
    print(" xi", np.unique(np.round(P.xi,6))[:5], " n595", P.n595, "nu", P.nu, "has_state", P.has_state)
    print(" target(blob)", blob["target"], " xmax", blob["xmax"])
