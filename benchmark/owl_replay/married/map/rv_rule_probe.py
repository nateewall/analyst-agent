"""Reviewer probe (read-only): does a Tier 1 household replay (design.md B.1) give back Owl's married plan on
its own mean path, for M1 (no death) and S2 (p1 dies at 85, $1 pre-tax token on p2, chi 100)?
Two Owl solves (core.solve, not settle), then rules.replay_v V0 on the plan's own rates. Nothing under
broad/ or integrate/ is written (no bytecode). Holds perf/cpu.lock (non-blocking; aborts when held).
Writes rv_rule_probe.json next to this file.
"""
import copy
import fcntl
import json
import os
import sys
import time
from datetime import date

SCR = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
os.environ.setdefault("ANALYST_AGENT_ENGINES", "owl")
sys.path.insert(0, HERE)
sys.path.insert(0, f"{SCR}/replay_scope/broad/rules")

import numpy as np  # noqa: E402

import probe_plan  # noqa: E402
import replay_base as rb  # noqa: E402
import rules  # noqa: E402
from analyst_agent.contracts import PlanDocument  # noqa: E402
from analyst_agent.engines.owl.case import OwlCase  # noqa: E402
from analyst_agent.engines.owl.core import OwlCore  # noqa: E402
from owlplanner import tax_federal as tx  # noqa: E402
from owlplanner import tax_state  # noqa: E402

LOCK = f"{SCR}/perf/cpu.lock"


def holder_of(p):
    N = int(p.N_n)
    tot = p.b_ijn[:, :, :N].sum(axis=1)
    return np.where(tot[0] > 10.0, 0, 1), tot


def params_married(p, need_real, holder):
    """design.md B.1, written out: household sums, holder rows."""
    N = int(p.N_n)
    for name in ("omega_in", "netinv_in", "piBar_in", "spiaBar_in", "Lambda_in", "qcd_in"):
        assert not np.any(getattr(p, name)), name
    ones = np.ones(N + 1)
    sigma_unit, theta, delta = tx.taxParams(p.yobs_tax, p.i_d, p.n_d, N, ones, np.full(N, np.inf), p.yOBBBA)
    count, thr = tx.seniorBonusSchedule(p.yobs_tax, p.i_d, p.n_d, N)
    status = tx.filingStatusIndex_n(p.N_i, p.n_d, N)
    states = p._states_n()
    has_state = any(states)
    nn = np.arange(N)
    if has_state:
        s1 = tax_state.st_schedule(states, p.N_i, p.n_d, N, ones, p.yobs, mobs=p.mobs, i_d=p.i_d)
        s2 = tax_state.st_schedule(states, p.N_i, p.n_d, N, 2 * ones, p.yobs, mobs=p.mobs, i_d=p.i_d)

        def ab(key):
            a, b = np.asarray(s1[key], float), np.asarray(s2[key], float)
            fin = np.isfinite(a) & np.isfinite(b)
            return a, np.where(fin, np.nan_to_num(b - a), 0.0)

        st_delta_a, st_delta_b = ab("DeltaBar_tn")
        st_sigma_a, st_sigma_b = ab("sigmaBar_n")
        st_credit_a, st_credit_b = ab("credit_n")
        ra, rb_ = ab("re_cap_in")
        st_re_a, st_re_b = ra[holder, nn][None, :], rb_[holder, nn][None, :]
        st_theta = s1["theta_tn"]
        st_tax_ss, st_conv = s1["tax_ss_n"], s1["conv_n"]
        st_fed_sd, st_bonus = s1["fed_sd_n"], s1["senior_bonus_n"]
    else:
        z = np.zeros((1, N))
        st_theta = st_delta_a = st_delta_b = z
        st_sigma_a = st_sigma_b = st_credit_a = st_credit_b = np.zeros(N)
        st_re_a = st_re_b = np.zeros((1, N))
        st_tax_ss = np.ones(N, bool)
        st_conv = np.full(N, "exemption", dtype=object)
        st_fed_sd = st_bonus = np.zeros(N, bool)
    thisyear = date.today().year
    months = tx.medicareMonths(p.yobs, p.horizons, N, p.mobs, p.tobs, thisyear)
    include_d = p.solverOptions.get("includeMedicarePartD", True)
    rmd_on = np.array([[(p.beta_ij[i, 1] > 0) and (n < p.horizons[i]) for n in range(N)] for i in range(p.N_i)])
    alpha = np.stack([p.alpha_ijkn[holder[n], :, :, n] for n in range(N)], axis=-1)
    rho = np.array([p.rho_in[holder[n], n] * rmd_on[holder[n], n] for n in range(N)])
    return rb.Params(
        N=N, alpha=alpha, mu=float(p.mu), xnet=float(p.xnet), nu=float(p.nu), n595=int(p.n595[holder[0]]),
        rho=rho, zeta=p.zeta_in[:, :N].sum(0), xi=p.xi_n[:N].copy(), sigma_unit=sigma_unit,
        bonus_count=count.astype(float), bonus_thr=thr, theta=theta, delta_unit=delta,
        cg_unit=tx.capGainRates[status].astype(float), niit_thr=tx.niitThreshold[status].astype(float),
        ss_lo=tx.ssTaxabilityLo[status], ss_hi=tx.ssTaxabilityHi[status],
        st_theta=st_theta, st_delta_a=st_delta_a, st_delta_b=st_delta_b, st_sigma_a=st_sigma_a,
        st_sigma_b=st_sigma_b, st_credit_a=st_credit_a, st_credit_b=st_credit_b, st_re_a=st_re_a, st_re_b=st_re_b,
        st_tax_ss=np.asarray(st_tax_ss, bool), st_conv=np.asarray(st_conv), st_fed_sd=np.asarray(st_fed_sd, bool),
        st_bonus=np.asarray(st_bonus, bool), has_state=has_state,
        med_frac=months.sum(0) / 12.0, med_excess=p._medical_n(ones)[:N],
        med_status=np.array([tx.irmaaStatus(p.horizons, n) for n in range(N)]),
        fees_b=tx.partB_irmaa_fees,
        fees_d=tx.partD_irmaa_fees if include_d else np.zeros_like(tx.partD_irmaa_fees),
        nfrozen=tx.IRMAA_TOP_TIER_INDEXED_FROM - 1 - thisyear,
        x_plan=p.x_in[:, :N].sum(0), w_plan=p.w_ijn[:, :, :N].sum(0), gamma_plan=p.gamma_n.copy(),
        need_real=float(need_real), b0=p.beta_ij.sum(0).astype(float),
        other_inc=p.other_inc_in[:, :N].sum(0).astype(float),
        other_med_k=float(getattr(p, "other_medical_k", 0.0) or 0.0),
        med_rate=float(getattr(p, "medical_excess", 0.0) or 0.0), yob=int(p.yobs[0]),
    ), rmd_on


def rule_params_married(p, need_real, xmax, holder):
    P, rmd_on = params_married(p, need_real, holder)
    N = P.N
    b = p.b_ijn.sum(0).astype(float)
    x, w = P.x_plan, P.w_plan

    def share(num, den):
        return np.where(den > 1.0, num / np.maximum(den, 1.0), np.where(num > 1.0, 1.0, 0.0))

    tot = w.sum(axis=0)
    return rules.RuleParams(
        P=P, b_plan=b, d_plan=p.d_in.sum(0)[:N].astype(float), O_plan=(p.G_n[:N] + p.e_n[:N]).astype(float),
        xmax=float(xmax) if np.any(x > 1.0) else 0.0, fx=np.clip(share(x, b[1, :N]), 0, 1),
        fw=np.clip(share(w, b[:, :N]), 0, 1),
        mix=np.where(tot[None, :] > 1.0, w / np.maximum(tot, 1.0)[None, :], 0.0),
        tau_exp=p.tau_kn[:, :N].T.astype(float).copy()), rmd_on


def compare(p, R, need):
    N = R.P.N
    rates = p.tau_kn[:, :N].T[None, :, :].copy()
    out = rules.replay_v(R, rates, rules.VARIANTS["V0"], rules.PRIMARY, detail=True)
    xr, wr = out["x_n"][0], out["w_n"][0]
    xp, wp = R.P.x_plan, R.P.w_plan
    dx = np.abs(xr - xp)
    dw = np.abs(wr - wp)
    spend = out["spend_real"][0]
    needs = need * R.P.xi / R.P.xi[0]
    yr = int(np.argmax(dw.max(axis=0)))
    return {
        "funded_every_year": bool(out["success"][0]),
        "min_spend_over_need": float(np.min(spend / needs)),
        "x_max_abs_err": round(float(dx.max()), 2), "x_err_year": int(np.argmax(dx)),
        "x_total_replay": round(float(xr.sum()), 2), "x_total_plan": round(float(xp.sum()), 2),
        "w_max_abs_err_by_acct": [round(float(v), 2) for v in dw.max(axis=1)],
        "w_worst_year": yr,
        "heirs_replay_real": round(float(out["bequest_real"][0]), 2), "heirs_owl_real": round(float(p.bequest), 2),
        "heirs_diff_pct": round(100 * (float(out["bequest_real"][0]) / float(p.bequest) - 1), 4),
        "deposit_total_replay": round(float(out["d_n"][0].sum()), 2),
        "deposit_total_plan": round(float(R.d_plan.sum()), 2),
    }


def bracket_edges(p):
    """For plan years with an interior conversion: distance of G_n to the nearest federal bracket edge."""
    N = int(p.N_n)
    res = []
    for n in range(N):
        x = float(p.x_in[:, n].sum())
        if 1.0 < x < 100_000 - 1.0:
            edges = np.cumsum(p.DeltaBar_tn[:, n])
            d = edges - float(p.G_n[n])
            k = int(np.argmin(np.abs(d)))
            res.append({"n": n, "x": round(x, 2), "G": round(float(p.G_n[n]), 4),
                        "nearest_edge": round(float(edges[k]), 4), "G_minus_edge": round(float(-d[k]), 6)})
    return res


def main():
    lockf = open(LOCK)
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("cpu.lock held: not solving")
        return
    t0 = time.perf_counter()
    recs = probe_plan.probe_ss.draw("IV-1")
    rec = recs[3]
    end, b1, b2 = int(rec["planning_year"]), int(rec["birth_year"]), int(rec["spouse_birth_year"])
    out = {"record": "IV-1_r3"}
    arms = {}
    doc, _, _ = probe_plan.married_doc(rec, "IV-1_r3")
    arms["M1"] = doc
    docS, _, _ = probe_plan.married_doc(rec, "IV-1_r3_S2", le=[85, end - b2], eta=0.0, survivor_pct=100)
    body = copy.deepcopy(docS.body)
    td = body["case"]["savings_assets"]["tax_deferred_savings_balances"]
    body["case"]["savings_assets"]["tax_deferred_savings_balances"] = [td[0], 0.001]
    arms["S2"] = PlanDocument(plan_id="IV-1_r3_S2", schema_version=docS.schema_version, body=body)
    for name, d in arms.items():
        core = OwlCore(OwlCase.from_document(d), "rv-probe")
        need = core.target()
        t = time.perf_counter()
        solved = core.solve(core.build_base())
        p = solved.plan
        N = int(p.N_n)
        holder, tot = holder_of(p)
        R, rmd_on = rule_params_married(p, need, 100_000.0, holder)
        a = {"solve_s": round(time.perf_counter() - t, 2), "status": p.caseStatus,
             "convergence": str(getattr(p, "convergenceType", "")),
             "N": N, "n_d": int(p.n_d), "i_d": int(p.i_d), "i_s": int(p.i_s), "horizons": [int(h) for h in p.horizons],
             "holder_switch_years": [int(n) for n in range(1, N) if holder[n] != holder[n - 1]],
             "p2_total_max_before_nd": round(float(tot[1, : min(int(p.n_d), N)].max()), 4),
             "p2_w_max_before_nd": round(float(p.w_ijn[1, :, : min(int(p.n_d), N)].max()), 4),
             "p2_x_max_before_nd": round(float(p.x_in[1, : min(int(p.n_d), N)].max()), 4),
             "p2_d_max_before_nd": round(float(p.d_in[1, : min(int(p.n_d), N)].max()), 4),
             "p1_total_max_from_nd": round(float(tot[0, int(p.n_d):].max()), 4) if int(p.n_d) < N else None,
             "rmd_on_p2_any": bool(rmd_on[1].any()),
             "x_last3_before_nd": [round(float(v), 2) for v in p.x_in.sum(0)[max(0, int(p.n_d) - 3): int(p.n_d)]],
             "need": need, "g0": float(p.g_n[0]), "xi_last": float(p.xi_n[N - 1]),
             "mean_path": compare(p, R, need),
             "interior_conversion_years_G_vs_edge": bracket_edges(p)}
        if name == "S2":
            nd = int(p.n_d)
            a["survivor_rmd_plan"] = [round(float(p.w_ijn[1, 1, n]), 2) for n in range(nd, min(nd + 3, N))]
            a["survivor_rho_x_b"] = [round(float(p.rho_in[1, n] * p.b_ijn[1, 1, n]), 2) for n in range(nd, min(nd + 3, N))]
        arms[name] = a
        print(name, json.dumps(a, default=float)[:3000], flush=True)
    out["arms"] = arms
    out["wall_s"] = round(time.perf_counter() - t0, 1)
    with open(os.path.join(HERE, "rv_rule_probe.json"), "w") as f:
        json.dump(out, f, indent=1, default=float)


if __name__ == "__main__":
    main()
