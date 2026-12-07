import os, sys, json
S="/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
os.environ["ANALYST_AGENT_ENGINES"]="owl"
sys.path.insert(0, f"{S}/replay_scope/broad/rules")
import numpy as np
import cases, rules, replay_base as rb
from owlplanner import tax_federal as tx

cid, plan, scen = sys.argv[1], sys.argv[2], sys.argv[3]
rs = cases.load_run_setup(cid)
rates, R, notes = cases.scenario_inputs(rs, scen, "mc100")
Rp = R[plan]; P = Rp.P
V = rules.VARIANTS["V0"]

class RecC(rules.Counters):
    def __init__(self, Pn, N):
        super().__init__(Pn, N); self.masks = {}; self.usd = {}
    def add(self, name, n, mask, usd_real=None):
        m = np.asarray(mask, bool)
        self.masks[(name, n)] = m.copy()
        if usd_real is not None:
            self.usd[(name, n)] = np.where(m, usd_real, 0.0)
        super().add(name, n, mask, usd_real)

# capture info per year
INFO = {}
orig = rules.rule_variant
def rv(Y, s, V, track=False):
    w, x, info = orig(Y, s, V, track)
    INFO[Y.n] = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in (info or {}).items()}
    INFO[Y.n]["magi2"] = Y.magi2.copy(); INFO[Y.n]["fak"] = Y.fak.copy(); INFO[Y.n]["cgr"] = Y.cgr.copy()
    INFO[Y.n]["need"] = Y.need.copy(); INFO[Y.n]["s"] = s.copy()
    return w, x, info
rules.rule_variant = rv
C = RecC(len(rates), P.N)
out = rules.replay_v(Rp, rates, V, rules.PRIMARY, detail=True, C=C)
rules.rule_variant = orig
# compare with no counters run
out2 = rules.replay_v(Rp, rates, V, rules.PRIMARY, detail=True, C=None)
print("identical success/bequest with/without counters:", np.array_equal(out["success"], out2["success"]), np.array_equal(out["bequest_real"], out2["bequest_real"]))

def taxes(p, n, w0, w1, x, d):
    I = INFO[n]; g = out["gamma"][p:p+1, n]
    return rb.year_taxes(P, n, g, out["gamma"][p:p+1], None, I["fak"][p:p+1], I["cgr"][p:p+1],
                         out["bal_n"][p:p+1, 0, n], np.array([w0]), np.array([w1]), np.array([x]), np.array([d]), I["magi2"][p:p+1])

def O_at(p, n, w0, p1):
    T, magi, parts = taxes(p, n, w0, p1, 0.0, 0.0)
    return float(magi[0] - parts[6][0])

def find(name, extra=lambda p, n: True):
    for n in range(P.N):
        m = C.masks.get((name, n))
        if m is None: continue
        for p in np.flatnonzero(m):
            if extra(p, n): return p, n
    return None

def show(p, n):
    I = INFO[n]
    b = out["bal_n"][p, :, n]; g = out["gamma"][p, n]; s = I["s"][p]
    print(f"  path {p} year {n} age {rs.year0+n-P.yob} g={g:.4f} s={s:.4f} b={np.round(b)}")
    print(f"  fx={Rp.fx[n]:.5f} fw={np.round(Rp.fw[:,n],5)} xmax={Rp.xmax} rho={P.rho[n]:.4f} OBar={Rp.O_plan[n]:.1f} target={Rp.O_plan[n]*s:.1f}")
    print(f"  final w={np.round(out['w_n'][p,:,n],2)} x={out['x_n'][p,n]:.2f} d={out['d_n'][p,n]:.2f} O_final={out['O_n'][p,n]:.2f} med={out['med_n'][p,n]:.2f}")
    print("  events:", sorted(k for (k, nn), m in C.masks.items() if nn == n and m[p]))
    return I, b, g, s

# (1) cap binding with a conversion cut
r = find("income_cap_conv_cut")
print("\n(1) income cap cut the conversion:", r)
if r:
    p, n = r; I, b, g, s = show(p, n)
    x_sh = min(Rp.fx[n]*b[1], Rp.xmax); w_sh = Rp.fw[:, n]*b
    target = Rp.O_plan[n]*s
    O_sh = O_at(p, n, w_sh[0], w_sh[1] + x_sh)
    rmd = P.rho[n]*b[1]
    lo, hi = max(rmd, 0.0), w_sh[1] + x_sh
    for _ in range(200):
        mid = 0.5*(lo+hi)
        if O_at(p, n, w_sh[0], mid) < target: lo = mid
        else: hi = mid
    P1 = lo
    cut_total = w_sh[1] + x_sh - max(P1, rmd)
    exp_x = max(0.0, x_sh - cut_total); exp_wcut = max(0.0, cut_total - x_sh)
    print(f"  hand: x_share={x_sh:.2f} w1_share={w_sh[1]:.2f} O(shares)={O_sh:.2f} > target {target:.2f}; P1={P1:.2f}; cut={min(cut_total,x_sh):.2f} wcut={exp_wcut:.2f}")
    print(f"  replay: cut={I['cut'][p]:.2f} wcut={I['wcut'][p]:.2f}; counter conv_cut usd_real={C.usd[('income_cap_conv_cut',n)][p]:.2f} (x real {I['cut'][p]/g:.2f}) binding usd={C.usd[('income_cap_binding',n)][p]:.2f}")

# (2) RMD alone above the cap
r = find("rmd_over_cap")
print("\n(2) RMD alone above the cap:", r)
if r:
    p, n = r; I, b, g, s = show(p, n)
    w_sh = Rp.fw[:, n]*b; rmd = P.rho[n]*b[1]; target = Rp.O_plan[n]*s
    O_rmd = O_at(p, n, w_sh[0], rmd)
    print(f"  hand: rmd={rmd:.2f} O(at RMD, no conversion)={O_rmd:.2f} target={target:.2f} excess={O_rmd-target:.2f} real {(O_rmd-target)/g:.2f}")
    print(f"  replay: f0={I['f0'][p]:.2f}; counter usd_real={C.usd[('rmd_over_cap',n)][p]:.2f}; final w1={out['w_n'][p,1,n]:.2f} x={out['x_n'][p,n]:.2f}")

# (3) HSA top-up
r = find("topup_hsa")
print("\n(3) top-up from HSA:", r)
if r:
    p, n = r; I, b, g, s = show(p, n)
    # hand Medicare premium
    magi2 = I["magi2"][p]
    if P.med_frac[n] > 0:
        st = P.med_status[n]; br = tx.irmaaBrackets[st]
        lower = br[1:-1]*g
        tier = int(np.sum(magi2 > lower))
        fees = P.fees_b + P.fees_d
        med = P.med_frac[n]*g*P.med_excess[n]*(P.fees_b[0] + float(np.sum((P.fees_b[1:]+P.fees_d[1:])[:tier])))
    else:
        med = 0.0; tier = None
    cap = med + P.other_med_k*g*(1+P.med_rate)**n
    w3_sh = Rp.fw[3, n]*b[3]
    w3 = out["w_n"][p, 3, n]
    print(f"  hand: magi2={magi2:.0f} tier={tier} med={med:.2f} (replay {out['med_n'][p,n]:.2f}) cap={cap:.2f} (replay {out['hsa_room_n'][p,n]:.2f}); HSA share={w3_sh:.2f} final w3={w3:.2f} take={w3-min(w3_sh,cap):.2f}")
    print(f"  replay take={I['take'][p,3]:.2f}; counter topup_hsa usd_real={C.usd[('topup_hsa',n)][p]:.2f} (= take/g {I['take'][p,3]/g:.2f})")
    need = I["need"][p]; T, magi, parts = taxes(p, n, out['w_n'][p,0,n], out['w_n'][p,1,n], out['x_n'][p,n], out['d_n'][p,n])
    cash = P.zeta[n]*g + P.other_inc[n] + out['w_n'][p,:,n].sum() - T[0]
    print(f"  cash check: cash={cash:.2f} need={need:.2f} d={out['d_n'][p,n]:.2f} cash-d-need={cash-out['d_n'][p,n]-need:.3f}")

# (4) HSA cap blocked top-up
r = find("hsa_cap_topup")
print("\n(4) HSA cap blocked top-up:", r)
if r:
    p, n = r; I, b, g, s = show(p, n)
    print(f"  cap={I['cap3'][p]:.2f} w3={out['w_n'][p,3,n]:.2f} room3_extra={I['room3_extra'][p]:.2f} roth take={I['take'][p,2]:.2f} counter usd={C.usd[('hsa_cap_topup',n)][p]*g:.2f} nominal")
summ = C.summary(V)["events"]
print("\nTotals:", {k: (v["path_years"], v["paths"]) for k, v in summ.items() if v["path_years"]})
