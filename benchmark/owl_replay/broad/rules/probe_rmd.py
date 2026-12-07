"""How often does the RMD alone exceed R7's income cap, and how often does the final year
(after the shortfall fallback) end above the cap? Counts path-years on mc100, both plans."""
import sys, numpy as np
import rules
from cases import Setup, rule_params_for
S = {}
def O_of(Y, w, x):
    T, magi, parts = Y.taxes(w, x, 0.0)
    return magi - parts[6]
def logged_R7(Y, s):
    R, n, b = Y.R, Y.n, Y.b
    x = np.minimum(R.fx[n] * b[:, 1], R.xmax)
    w = R.fw[:, n][None, :] * b
    rmd = np.minimum(Y.P.rho[n] * b[:, 1], b[:, 1])
    w[:, 1] = np.minimum(np.maximum(w[:, 1], rmd), b[:, 1] - x)
    tgt = R.O_plan[n] * s
    P1 = Y.pretax_to_target(w, tgt, rmd, b[:, 1])
    over = np.maximum(0.0, w[:, 1] + x - np.maximum(P1, rmd))
    cut = np.minimum(over, x); x = x - cut
    w[:, 1] = w[:, 1] - np.minimum(over - cut, np.maximum(0.0, w[:, 1] - rmd))
    # checks after step 2
    wr = w.copy(); wr[:, 1] = rmd
    O_rmd = O_of(Y, wr, np.zeros_like(x))
    O2 = O_of(Y, w, x)
    caseA = (O_rmd > tgt + 1) & (rmd > 1)
    S["py"] += len(x); S["rmd_years"] += int((rmd > 1).sum())
    S["caseA"] += int(caseA.sum())
    S["caseA_excess"].extend(((O_rmd - tgt) / tgt)[caseA].tolist())
    S["viol2"] += int(((O2 > np.maximum(tgt, O_rmd) + 1)).sum())
    S["rmd_cut"] += int((w[:, 1] < rmd - 1e-6).sum())
    S["xpos_caseA"] += int((caseA & (x > 1e-6)).sum())
    wf, xf = rules._fallback_rule(Y, x, w)
    Of = O_of(Y, wf, xf)
    S["above_after_fallback"] += int((Of > np.maximum(tgt, O_rmd) + 1).sum())
    return wf, xf
for c in sys.argv[1].split(","):
    s = Setup(c)
    for wname in ("optimized", "base"):
        for k, v in dict(py=0, rmd_years=0, caseA=0, caseA_excess=[], viol2=0, rmd_cut=0, xpos_caseA=0, above_after_fallback=0).items():
            S[k] = v
        rules.RULE_FN["R7"] = logged_R7
        R = rule_params_for(s, wname)
        rules.figures(R, s.rates("mc100"), "R7", per_path=True)
        ex = S["caseA_excess"]
        print(f"{c:17s} {wname:9s} path-years {S['py']:6d} | RMD years {S['rmd_years']:5d} | RMD alone over cap {S['caseA']:5d}"
              f" (median excess {100*np.median(ex) if ex else 0:.1f}% of cap, max {100*max(ex) if ex else 0:.1f}%)"
              f" | step-2 violations {S['viol2']} | RMD cut {S['rmd_cut']} | conv>0 when RMD over {S['xpos_caseA']}"
              f" | above cap after fallback {S['above_after_fallback']}")
