"""Which paths must Owl re-solve so the replay's figures match Owl's? (The user's "full re-solve at
the margins" question.) No new Owl solves: Owl's per-path answers are already in out/truth_*.npz,
so substituting them on a chosen set of paths gives exactly what a hybrid would report.

Sets, chosen from the rule's own replay (no Owl answer is used to pick them):
  band   rule-failing paths whose sustainable spending is within 2% below the need
  tails  the bottom 12% by the rule's sustainable spending (10% plus the two ranks the p10
         interpolation reads) and the top 10% by the rule's heirs
  both   band U tails
Stress: the same 2% band on each shocked replay (the rule's shocked spending by a 10-step
bisection on the shocked failures), Owl's shocked answer substituted there.

usage: hybrid.py <case,case,...> [rules]      Output: out/hybrid_<case>.json
"""

import json
import sys

from cases import OUT, Setup, np, rule_params_for
import rules

BANKS = ("mc100", "s2002x200")
BAND = 0.02


def figs(target, success, spending, heirs):
    fail = ~success
    short = np.clip((target - spending) / target, 0.0, 1.0)
    return {"success": float(success.mean()),
            "p10": float(np.quantile(spending, 0.10)),
            "heirs_med": float(np.median(np.where(success, heirs, 0.0))),
            "heirs_p90": float(np.quantile(np.where(success, heirs, 0.0), 0.90)),
            "shortfall": float(np.median(short[fail])) if fail.any() else 0.0}


def bisect_fail(R, rates, rule, ok, target, iters=10):
    sp = np.full(len(rates), target)
    idx = np.flatnonzero(~ok)
    if len(idx):
        lo, hi = np.zeros(len(idx)), np.full(len(idx), target)
        for _ in range(iters):
            mid = 0.5 * (lo + hi)
            r = rules.replay(R, rates[idx], rule, need_real=mid)["success"]
            lo, hi = np.where(r, mid, lo), np.where(r, hi, mid)
        sp[idx] = lo
    return sp


def run_case(case, rule_list):
    s = Setup(case)
    T = s.target
    out = {"case": case, "target": T}
    for bank in BANKS:
        truth = np.load(f"{OUT}/truth_{bank}_{case}.npz")
        rates = s.rates(bank)
        n = len(rates)
        k, subset, early, infl = rules.stress_sets(rates)
        out[bank] = {}
        for rule in rule_list:
            out[bank][rule] = {}
            for which in ("optimized", "base"):
                R = rule_params_for(s, which)
                _, pp = rules.figures(R, rates, rule, per_path=True)
                o_ok, o_g, o_h = truth[f"{which}_success"], truth[f"{which}_spending"], truth[f"{which}_heirs"]
                owl = figs(T, o_ok, o_g, o_h)
                band = ~pp["success"] & (pp["spending"] >= T * (1 - BAND))
                nb = int(np.ceil(0.10 * n)) + 2
                bottom = np.zeros(n, bool)
                bottom[np.argsort(pp["spending"], kind="stable")[:nb]] = True
                top = np.zeros(n, bool)
                top[np.argsort(-pp["heirs"], kind="stable")[: int(np.ceil(0.10 * n))]] = True
                sets = {"none": np.zeros(n, bool), "band": band, "tails": bottom | top, "both": band | bottom | top}
                res = {"owl": owl}
                for name, m in sets.items():
                    ok = np.where(m, o_ok, pp["success"])
                    g = np.where(m, o_g, pp["spending"])
                    h = np.where(m, o_h, pp["heirs"])
                    f = figs(T, ok, g, h)
                    res[name] = {"resolved": int(m.sum()),
                                 "success_err_pts": round(100 * (f["success"] - owl["success"]), 2),
                                 "p10_err_pct": round(100 * (f["p10"] / owl["p10"] - 1), 2),
                                 "heirs_med_err_pct": round(100 * (f["heirs_med"] / max(owl["heirs_med"], 1.0) - 1), 2),
                                 "heirs_p90_err_pct": round(100 * (f["heirs_p90"] / max(owl["heirs_p90"], 1.0) - 1), 2),
                                 "shortfall_err_pts": round(100 * (f["shortfall"] - owl["shortfall"]), 2)}
                # stress with a band on each shocked replay
                main_ok = np.where(band, o_ok, pp["success"])[:k]
                owl_base = float(o_ok[:k].mean())
                st = {}
                for kind, RR, rr in (("healthcare", rules.with_medical_shock(R, rules.HEALTHCARE_SHOCK), subset),
                                     ("early", R, early), ("inflation", R, infl)):
                    ok_r = pp[f"stress_{kind}"]
                    sp = bisect_fail(RR, rr, rule, ok_r, T)
                    sb = ~ok_r & (sp >= T * (1 - BAND))
                    o_s = truth[f"{which}_stress_{kind}"] >= T * (1 - 1e-6)
                    hyb = np.where(sb, o_s, ok_r)
                    owl_risk = owl_base - float(o_s.mean())
                    st[kind] = {"rule_err_pts": round(100 * ((float(pp["success"][:k].mean()) - float(ok_r.mean())) - owl_risk), 1),
                                "band_resolved": int(sb.sum()),
                                "hybrid_err_pts": round(100 * ((float(main_ok.mean()) - float(hyb.mean())) - owl_risk), 1)}
                res["stress"] = st
                res["stress_paths"] = int(k)
                out[bank][rule][which] = res
                print(case, bank, rule, which, {nm: (res[nm]["resolved"], res[nm]["success_err_pts"], res[nm]["p10_err_pct"])
                                                 for nm in sets}, st, flush=True)
    with open(f"{OUT}/hybrid_{case}.json", "w") as fh:
        json.dump(out, fh, indent=1)


if __name__ == "__main__":
    rl = sys.argv[2].split(",") if len(sys.argv) > 2 else ["R7", "R1", "R0"]
    for c in sys.argv[1].split(","):
        run_case(c, rl)
