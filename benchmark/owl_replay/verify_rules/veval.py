"""Rules R0/R1/R7 (the code under test, rules.py) against Owl truth, with the verifier's own hybrid
(band / tails substitution) code. usage: veval.py <case> <bank> <rules|verify> [R0,R1,R7]
truth 'rules' = the rules agent's saved npz (and its eval json is compared figure by figure);
truth 'verify' = this verifier's own core.simulate runs."""
import json, sys, time
from vsetup import OUT, RULES_OUT, VSetup, np, rparams
import rules

case, bank, src = sys.argv[1], sys.argv[2], sys.argv[3]
RL = sys.argv[4].split(",") if len(sys.argv) > 4 else ["R0", "R1", "R7"]
D = RULES_OUT if src == "rules" else OUT
truth = np.load(f"{D}/truth_{bank}_{case}.npz")
theirs = json.load(open(f"{RULES_OUT}/eval_{case}.json")) if src == "rules" else None
s = VSetup(case); T = s.target
rates = s.rates(bank); n = len(rates)
k = min(n, max(10, n // 4))
OK = lambda g: g >= T * (1 - 1e-6)

def figs(ok, g, h):
    fail = ~ok
    return {"success": float(ok.mean()), "p10": float(np.quantile(g, 0.1)),
            "heirs_med": float(np.median(np.where(ok, h, 0.0))),
            "shortfall": float(np.median(np.clip((T - g[fail]) / T, 0, 1))) if fail.any() else 0.0}

def bis_fail(R, rr, rule, ok, iters=10):
    sp = np.full(len(rr), T); idx = np.flatnonzero(~ok)
    if len(idx):
        lo, hi = np.zeros(len(idx)), np.full(len(idx), T)
        for _ in range(iters):
            mid = 0.5 * (lo + hi)
            r = rules.replay(R, rr[idx], rule, need_real=mid)["success"]
            lo, hi = np.where(r, mid, lo), np.where(r, hi, mid)
        sp[idx] = lo
    return sp

out = {"case": case, "bank": bank, "target": T, "n": n, "owl": {}, "rules": {}}
for which in ("optimized", "base"):
    o_ok, o_g, o_h = truth[f"{which}_success"], truth[f"{which}_spending"], truth[f"{which}_heirs"]
    out["owl"][which] = figs(o_ok, o_g, o_h)
    out["owl"][which]["stress"] = {kd: float(o_ok[:k].mean() - OK(truth[f"{which}_stress_{kd}"]).mean()) for kd in ("healthcare", "early", "inflation")}
for rule in RL:
    out["rules"][rule] = {}
    for which in ("optimized", "base"):
        R = rparams(s, which)
        t = time.perf_counter()
        fig, pp = rules.figures(R, rates, rule, per_path=True)
        wall = time.perf_counter() - t
        o_ok, o_g, o_h = truth[f"{which}_success"], truth[f"{which}_spending"], truth[f"{which}_heirs"]
        ok, g, h = pp["success"], pp["spending"], pp["heirs"]
        d = {"wall_s": round(wall, 3), "figures": fig,
             "owl_only": int(np.sum(~ok & o_ok)), "rule_only": int(np.sum(ok & ~o_ok)),
             "owl_only_rule_margin_pct": sorted(round(100 * (v / T - 1), 2) for v in g[~ok & o_ok]),
             "rule_only_owl_margin_pct": sorted(round(100 * (v / T - 1), 3) for v in o_g[ok & ~o_ok])}
        if theirs is not None:
            tf = theirs[bank][rule][which]["figures"]
            d["max_abs_diff_vs_their_eval"] = max(abs(fig[kk] - tf[kk]) for kk in tf)
            d["agreement_matches_theirs"] = (theirs[bank][rule][which]["agreement"]["owl_only"] == d["owl_only"]
                                             and theirs[bank][rule][which]["agreement"]["rule_only"] == d["rule_only"])
        hyb = {}
        for m in (0.01, 0.02, 0.03, 0.05):
            band = ~ok & (g >= T * (1 - m))
            hok = np.where(band, o_ok, ok)
            hyb[f"band{int(m*100)}"] = {"resolved": int(band.sum()), "success_err_pts": round(100 * (hok.mean() - o_ok.mean()), 2),
                                        "missed_owl_only": int(np.sum(~hok & o_ok)), "rule_only_left": int(np.sum(hok & ~o_ok))}
        # tails: bottom ceil(10%)+2 by rule spending, top ceil(10%) by rule heirs (their definition), my code
        nb = int(np.ceil(0.1 * n)) + 2
        bot = np.zeros(n, bool); bot[np.argsort(g, kind="stable")[:nb]] = True
        top = np.zeros(n, bool); top[np.argsort(-h, kind="stable")[:int(np.ceil(0.1 * n))]] = True
        band2 = ~ok & (g >= T * 0.98)
        for name, msk in (("none", np.zeros(n, bool)), ("band2", band2), ("tails", bot | top), ("band2+tails", band2 | bot | top)):
            f = figs(np.where(msk, o_ok, ok), np.where(msk, o_g, g), np.where(msk, o_h, h))
            fo = out["owl"][which]
            hyb.setdefault(name, {}).update({"resolved": int(msk.sum()), "p10_err_pct": round(100 * (f["p10"] / fo["p10"] - 1), 2),
                                             "heirs_med_err_pct": round(100 * (f["heirs_med"] / max(fo["heirs_med"], 1) - 1), 2),
                                             "shortfall_err_pts": round(100 * (f["shortfall"] - fo["shortfall"]), 2),
                                             "success_hyb": float(np.where(msk, o_ok, ok).mean())})
        # stress: rule alone and rule + 2% band on each shocked replay
        kk, subset, early, infl = rules.stress_sets(rates)
        base_h = np.where(band2, o_ok, ok)[:k]
        st = {}
        for kind, RR, rr in (("healthcare", rules.with_medical_shock(R, rules.HEALTHCARE_SHOCK), subset), ("early", R, early), ("inflation", R, infl)):
            ok_r = pp[f"stress_{kind}"]
            sp = bis_fail(RR, rr, rule, ok_r)
            sb = ~ok_r & (sp >= T * 0.98)
            o_s = OK(truth[f"{which}_stress_{kind}"])
            owl_risk = out["owl"][which]["stress"][kind]
            st[kind] = {"rule_err_pts": round(100 * ((ok[:k].mean() - ok_r.mean()) - owl_risk), 1),
                        "hyb_err_pts": round(100 * ((base_h.mean() - np.where(sb, o_s, ok_r).mean()) - owl_risk), 1),
                        "resolved": int(sb.sum()), "missed_owl_only": int(np.sum(~np.where(sb, o_s, ok_r) & o_s)),
                        "rule_only": int(np.sum(np.where(sb, o_s, ok_r) & ~o_s))}
        d["hybrid"], d["stress"] = hyb, st
        out["rules"][rule][which] = d
    o, b_ = out["rules"][rule]["optimized"], out["rules"][rule]["base"]
    gO = 100 * (out["owl"]["optimized"]["success"] - out["owl"]["base"]["success"])
    out["rules"][rule]["gain"] = {"owl": round(gO, 2),
                                  "rule": round(100 * (o["figures"]["probability_of_success"] - b_["figures"]["probability_of_success"]), 2),
                                  "rule+band2": round(gO + o["hybrid"]["band2"]["success_err_pts"] - b_["hybrid"]["band2"]["success_err_pts"], 2)}
    print(case, bank, rule, "gain", out["rules"][rule]["gain"],
          {w: (round(out["rules"][rule][w]["figures"]["probability_of_success"], 3), out["rules"][rule][w]["owl_only"], out["rules"][rule][w]["rule_only"],
               out["rules"][rule][w]["hybrid"]["band2"]["missed_owl_only"], out["rules"][rule][w].get("max_abs_diff_vs_their_eval")) for w in ("optimized", "base")}, flush=True)
json.dump(out, open(f"{OUT}/veval_{src}_{bank}_{case}.json", "w"), indent=1, default=float)
