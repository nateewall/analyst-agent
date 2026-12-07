"""Independent re-aggregation of the rules agent's saved outputs (eval_*.json, hybrid_*.json, truth_*.npz).
Checks: (1) truth npz per-path arrays reproduce the json figures the way core.simulate defines them;
(2) the summary table rows; (3) gain table; (4) hybrid summary; (5) timing table; (6) Owl per-path cost."""
import json, numpy as np, os
D = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules/out"
CASES = ["demo","widow72_FL","modest_single","torpedo_single","late_claim_62_70","other_inc_single","demo_ns58"]
BANKS = ["mc100","s2002x200"]; PLANS=["optimized","base"]
# (1) truth consistency
worst = 0.0
for c in CASES:
    for b in BANKS:
        t = np.load(f"{D}/truth_{b}_{c}.npz"); m = json.load(open(f"{D}/truth_{b}_{c}.json")); T = m["target"]
        for w in PLANS:
            g, ok, h = t[f"{w}_spending"], t[f"{w}_success"], t[f"{w}_heirs"]
            assert np.array_equal(ok, g >= T*(1-1e-6))
            k = len(g)//4 if len(g)//4 >= 10 else 10
            fail = ~ok
            f = {"probability_of_success": ok.mean(),
                 "shortfall_severity": np.median(np.clip((T-g[fail])/T,0,1)) if fail.any() else 0.0,
                 "sustainable_spending": np.quantile(g,0.1), "median_net_to_heirs": np.median(h),
                 "healthcare_risk": ok[:k].mean() - (t[f"{w}_stress_healthcare"] >= T*(1-1e-6)).mean(),
                 "early_retirement_risk": ok[:k].mean() - (t[f"{w}_stress_early"] >= T*(1-1e-6)).mean(),
                 "inflation_risk": ok[:k].mean() - (t[f"{w}_stress_inflation"] >= T*(1-1e-6)).mean()}
            for kk, v in f.items():
                d = abs(v - m[w]["figures"][kk]) / max(1.0, abs(m[w]["figures"][kk]))
                worst = max(worst, d)
                if d > 1e-9: print("TRUTH MISMATCH", c, b, w, kk, v, m[w]["figures"][kk])
print("truth npz vs json figures: worst rel diff", worst)
# Owl per-path cost
pp = []
for c in CASES:
    for b in BANKS:
        m = json.load(open(f"{D}/truth_{b}_{c}.json"))
        for w in PLANS:
            bw, bs = m[w]["batch_wall_s"], m[w]["batch_sizes"]
            pp.append(bw[0]/bs[0])
print("Owl maxSpending batch wall per path: min %.3f max %.3f median %.3f" % (min(pp), max(pp), np.median(pp)))
# (2) summary
ev = {c: json.load(open(f"{D}/eval_{c}.json")) for c in CASES}
print("rule | succ mean signed, mean abs, max abs | owl_only/rule_only | gain mean abs, max abs | p10 mean, worst | heirs med, min, max | shortfall mean | stress mean abs, max abs")
for r in ev["demo"]["rules"]:
    se=[];ge=[];p10=[];hh=[];sf=[];st=[];oo=ro=0
    for c in CASES:
        for b in BANKS:
            for w in PLANS:
                f = ev[c][b][r][w]["figures"]; o = ev[c][b]["owl"][w]
                se.append(100*(f["probability_of_success"]-o["probability_of_success"]))
                p10.append(100*(f["sustainable_spending"]/o["sustainable_spending"]-1))
                if o["median_net_to_heirs"] >= 20000: hh.append(100*(f["median_net_to_heirs"]/o["median_net_to_heirs"]-1))
                sf.append(100*(f["shortfall_severity"]-o["shortfall_severity"]))
                st += [100*(f[k]-o[k]) for k in ("healthcare_risk","early_retirement_risk","inflation_risk")]
                oo += ev[c][b][r][w]["agreement"]["owl_only"]; ro += ev[c][b][r][w]["agreement"]["rule_only"]
            go = ev[c][b]["owl"]["optimized"]["probability_of_success"]-ev[c][b]["owl"]["base"]["probability_of_success"]
            gr = ev[c][b][r]["optimized"]["figures"]["probability_of_success"]-ev[c][b][r]["base"]["figures"]["probability_of_success"]
            ge.append(100*(gr-go))
    se,ge,p10,hh,sf,st = map(np.array,(se,ge,p10,hh,sf,st))
    print(f"{r} | {se.mean():+.2f}, {np.abs(se).mean():.2f}, {np.abs(se).max():.1f} | {oo}/{ro} | {np.abs(ge).mean():.2f}, {np.abs(ge).max():.1f} | {p10.mean():+.2f}, {p10.min():+.2f} | {np.median(hh):+.1f}, {hh.min():+.1f}, {hh.max():+.1f} (n={len(hh)}) | {sf.mean():+.2f} | {np.abs(st).mean():.2f}, {np.abs(st).max():.0f}")
# (4) hybrid
H = {c: json.load(open(f"{D}/hybrid_{c}.json")) for c in CASES}
for r in ("R0","R1","R7"):
    for s in ("none","band","tails","both"):
        rs=[];se=[];p10=[];hm=[];sh=[]
        for c in CASES:
            for b in BANKS:
                n = 100 if b=="mc100" else 200
                for w in PLANS:
                    d = H[c][b][r][w][s]
                    rs.append(100*d["resolved"]/n); se.append(d["success_err_pts"]); p10.append(d["p10_err_pct"]); sh.append(d["shortfall_err_pts"])
                    if H[c][b][r][w]["owl"]["heirs_med"] >= 20000: hm.append(d["heirs_med_err_pct"])
        print(f"hybrid {r} {s}: resolved/100 mean {np.mean(rs):.1f} max {np.max(rs):.0f}; succ mean abs {np.mean(np.abs(se)):.2f} max {np.max(np.abs(se)):.1f}; p10 mean {np.mean(p10):+.2f} worst {min(p10):+.2f}; heirs med {np.median(hm):+.1f}; shortfall mean {np.mean(sh):+.2f}")
    for kind in ("healthcare","early","inflation"):
        e0=[];e1=[];nr=[]
        for c in CASES:
            for b in BANKS:
                for w in PLANS:
                    d = H[c][b][r][w]["stress"][kind]; e0.append(d["rule_err_pts"]); e1.append(d["hybrid_err_pts"]); nr.append(d["band_resolved"])
        print(f"  stress {kind}: rule mean abs {np.mean(np.abs(e0)):.2f} max {np.max(np.abs(e0)):.0f}; hybrid mean abs {np.mean(np.abs(e1)):.2f} max {np.max(np.abs(e1)):.0f}; resolved mean {np.mean(nr):.1f} max {max(nr)}")
# gain with band
for c in CASES:
    for b in BANKS:
        row=[]
        for r in ("R0","R1","R7"):
            o, ba = H[c][b][r]["optimized"], H[c][b][r]["base"]
            gO = 100*(o["owl"]["success"]-ba["owl"]["success"])
            row.append((r, round(gO + o["none"]["success_err_pts"]-ba["none"]["success_err_pts"],1), round(gO + o["band"]["success_err_pts"]-ba["band"]["success_err_pts"],1)))
        print("gain", c, b, round(gO,1), row)
t = json.load(open(f"{D}/timing_demo.json"))
for r in ("R0","R1","R7"):
    print("timing", r, {k: (v["all7_median_s"], v["success_only_s"]) for k, v in t[r].items() if isinstance(v, dict)})
