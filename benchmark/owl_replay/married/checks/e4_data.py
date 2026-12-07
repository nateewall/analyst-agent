"""Check E4 (married/design.md E): the data pieces params_from_plan reads, on every solved pilot plan.

For each ok case and both plans, from the setup cache (Owl's solved arrays and the cached RuleParams that
the married params_from_plan made of them; no solve):
- Params against Owl, field by field: zeta == zeta_in summed over people (exact), med_frac == Medicare
  months summed / 12, x_plan, w_plan, b0, b_plan, d_plan, other_inc == household sums, xi == xi_n,
  med_status == irmaaStatus, rho == rho_in[h(n), n] x rmd_on, alpha == alpha_ijkn[h(n), :, :, n], the
  holder h(n) (0 every year, or 0 -> 1 at n_d for S2);
- Medicare: (a) rb.medicare at Owl's own MAGI two years back and the plan's price path equals Owl's M_n
  within $1 every year; (b) on the mean path (the plan's own rates), the V0 replay's Medicare premium
  equals Owl's M_n within $1 every year (rules.replay_v, unchanged V0; read only for its premium).
- S2, S2-60: filing single from n_d; IRMAA table single from n_d + 2; xi = chi from n_d; the deceased's SS
  0 from n_d; the survivor's SS = max(own benefit, survivor benefit), with Owl's own pure functions
  (compute_social_security_benefits for the survivor alone, compute_survivor_stream); one person's
  Medicare months from n_d.
- S1: zeta_in[0] unchanged from the M1 plan at and after n_d, zeta_in[1] = 0 from n_d; filing single from
  n_d; IRMAA single from n_d + 2; xi = 1 throughout (chi 100).
- single (the single version): Params equal the single branch (zeta == zeta_in[0], med_frac months / 12).
(audit round 1)
- State income tax (gated): with a state income tax, the replay's state tax (rb.year_taxes, part 4) at Owl's own
  flows (w, x, d, MAGI two years back; e3_meanpath._taxes_at_owl_flows) equals Owl's st_T_n (net of the
  personal credit) within $1 in every year, with Owl's own loop value of taxable Social Security
  (e3_meanpath.owl_loop: Psi_n SS_n, which the state row also subtracts where the state leaves Social Security
  out). The plain run (the worksheet's taxable SS) is reported. Without a state income tax: st_T_n is 0.
  The pilot's 8 records are all in states without an income tax; the probe cases (--probe: IV-5 in NY, MN,
  CA, NJ, OR, also under S2) carry this item.
- Survivor Social Security against the record's split (reported, not gated): under S2, S2-60 and S1, the
  survivor's benefit in Owl at n_d (today's dollars) against max(1 - s, s) x the record's household SS, the
  survivor benefit the record's own split implies. Option B (owner decision) sets Owl's split at
  max(s, s*), so the survivor gets the larger of the two PIAs' benefits, which can sit well below
  max(1 - s, s) SS (checks/out/mapping_offsets.json lists every record).
(full grid) --full: every ok case of the full grid (manifest entries with grid_step "full"); the state item covers
the specs with a state income tax (IV-5, SR-5). Output full_e4_data.json.
usage: e4_data.py [--probe | --full]   (--probe: the probe cases; output e4_data_probe.json)
Output: checks/out/e4_data.json (e4_data_probe.json, full_e4_data.json)
"""

import sys

import mcommon as mc
import numpy as np
import replay_base as rb
import rules
from owlplanner import socialsecurity as socsec

import e3_meanpath as e3  # (audit round 1) Owl's own flows and loop values (no solve)

STATE_BAR = 1.0


def eq(a, b):
    return bool(np.array_equal(np.asarray(a), np.asarray(b)))


def maxabs(a, b):
    return float(np.max(np.abs(np.asarray(a, float) - np.asarray(b, float)))) if np.size(a) else 0.0


def medicare_at_owl_magi(P, a):
    """rb.medicare(P, n, ...) with Owl's MAGI two years back and the plan's own price path."""
    N = P.N
    gp = P.gamma_plan[None, :]
    out = np.zeros(N)
    for n in range(N):
        g = np.array([P.gamma_plan[n]])
        magi2 = np.array([a["MAGI_n"][n - 2] if n >= 2 else 0.0])
        out[n] = float(rb.medicare(P, n, g, gp, magi2)[0])
    return out


def survivor_expected(a):
    """The survivor's SS from n_d with Owl's own functions: max(own benefit alone, survivor benefit)."""
    N, nd, i_s = a["N_n"], a["n_d"], a["i_s"]
    pias, ages = a["ss_pias"].astype(int), a["ss_ages"]
    yobs, mobs, tobs, hz = a["yobs"], a["mobs"], a["tobs"], a["horizons"]
    y0 = int(a["year_n"][0])
    own, _ = socsec.compute_social_security_benefits(pias[[i_s]], ages[[i_s]], yobs[[i_s]], mobs[[i_s]],
                                                     tobs[[i_s]], hz[[i_s]], 1, N, thisyear=y0)
    surv = socsec.compute_survivor_stream(pias, ages, yobs, mobs, tobs, hz, 2, N, thisyear=y0)
    return np.maximum(own[0, nd:], surv.annual[nd:]), own[0, nd:], surv.annual[nd:]


def state_item(r, plan, c):
    """(audit round 1) The replay's state income tax at Owl's own flows against Owl's st_T_n."""
    a = r.plan_arrays[plan]
    P = r.R[plan].P
    N = P.N
    st_owl = np.asarray(a["st_T_n"][:N], float)
    if not P.has_state:
        c["state_tax_zero_no_state_ok"] = bool(np.all(st_owl == 0.0))
        return

    def st_at(fn):
        return np.array([float(np.ravel(e3._taxes_at_owl_flows(r, plan, n, fn)[2][4])[0]) for n in range(N)])

    plain = st_at(e3._ORIG_YEAR_TAXES)
    psi, fix, _ = e3.owl_flows(r, plan)
    with e3.owl_loop(P, psi, fix):
        loop = st_at(rb.year_taxes)
    dp, dl = plain - st_owl, loop - st_owl
    nd = r.plan_arrays[plan]["n_d"]
    c["state"] = {
        "taxes_ss_years": int(np.sum(P.st_tax_ss)), "conversions_excluded_years": int(np.sum(P.st_conv == "excluded")),
        "owl_state_tax_total_nominal": mc.r2(st_owl.sum()), "owl_state_tax_first6": [mc.r2(v) for v in st_owl[:6]],
        "owl_years_with_state_tax": int(np.sum(st_owl > 0.5)),
        "plain_max_abs_year_diff": mc.r2(np.abs(dp).max(), 4),
        "plain_years_over_1": {int(n): mc.r2(dp[n]) for n in np.flatnonzero(np.abs(dp) > STATE_BAR)},
        "owl_loop_max_abs_year_diff": mc.r2(np.abs(dl).max(), 4),
        "owl_loop_years_over_1": {int(n): mc.r2(dl[n]) for n in np.flatnonzero(np.abs(dl) > STATE_BAR)},
        "n_d": int(nd) if nd < N else None,
    }
    c["state_tax_at_owl_flows_ok"] = bool(np.abs(dl).max() <= STATE_BAR)


def survivor_vs_record(e, a, c):
    """(audit round 1) Reported, not gated: Owl's survivor SS at n_d against max(1 - s, s) x the record's SS."""
    m = e["mapping"]
    nd, i_s, N = int(a["n_d"]), int(a["i_s"]), int(a["N_n"])
    s, SS = float(m["spouse_salary_share"]), float(m["ss_annual_record"])
    rec = max(1.0 - s, s) * SS
    z = float(a["zeta_in"][i_s, nd])
    c["survivor_ss_vs_record_split"] = {
        "s_record": mc.r2(s, 4), "s_owl": mc.r2(m["ss_s_owl"], 4), "survivor": "p2" if i_s == 1 else "p1",
        "owl_survivor_ss_at_n_d_today": mc.r2(z), "record_max_share_ss_today": mc.r2(rec),
        "owl_minus_record_today": mc.r2(z - rec), "owl_minus_record_pct": mc.r2(100 * (z / rec - 1), 2) if rec else None,
        "survivor_years": N - nd,
        "note": "reported, not gated (option B, owner decision)"}


def check(cid, e, plan, r, m1):
    a = r.plan_arrays[plan]
    R = r.R[plan]
    P = R.P
    N = P.N
    arm = e["arm"]
    c = {}
    res = {"case": cid, "arm": arm, "plan": plan, "checks": c}
    months = a["medicare_months_in"]
    if a["N_i"] == 1:
        c["zeta_eq"] = eq(P.zeta, a["zeta_in"][0, :N])
        c["med_frac_eq"] = eq(P.med_frac, months[0] / 12.0)
        c["single_params_have_no_married_fields"] = all(getattr(P, k, None) is None for k in ("holder", "b_plan", "I"))
    else:
        nn = np.arange(N)
        h = P.holder
        c["holder"] = {"first": int(h[0]), "switch_years": [int(n) for n in range(1, N) if h[n] != h[n - 1]]}
        exp_h = np.where(nn < a["n_d"], 0, 1) if arm in ("S2", "S2-60") else np.zeros(N, int)
        c["holder_ok"] = eq(h, exp_h)
        c["zeta_eq"] = eq(P.zeta, a["zeta_in"][:, :N].sum(0))
        c["med_frac_eq"] = eq(P.med_frac, months.sum(0) / 12.0)
        c["x_plan_eq"] = eq(P.x_plan, a["x_in"][:, :N].sum(0))
        c["w_plan_eq"] = eq(P.w_plan, a["w_ijn"][:, :, :N].sum(0))
        c["b0_eq"] = eq(P.b0, a["beta_ij"].sum(0))
        c["b_plan_eq"] = eq(P.b_plan, a["b_ijn"].sum(0)) and eq(R.b_plan, a["b_ijn"].sum(0))
        c["d_plan_eq"] = eq(P.d_plan, a["d_in"][:, :N].sum(0)) and eq(R.d_plan, a["d_in"][:, :N].sum(0))
        rmd_on = np.array([[(a["beta_ij"][i, 1] > 0) and (n < int(a["horizons"][i])) for n in range(N)]
                           for i in range(2)])
        c["rmd_on_eq"] = eq(P.rmd_on, rmd_on)
        c["rho_eq"] = eq(P.rho, np.array([a["rho_in"][h[n], n] * float(rmd_on[h[n], n]) for n in range(N)]))
        c["alpha_eq"] = eq(P.alpha, np.stack([a["alpha_ijkn"][h[n], :, :, n] for n in range(N)], axis=-1))
        c["n595_holder0"] = int(P.n595)
        c["meta_eq"] = (P.I == 2 and P.n_d == a["n_d"] and P.i_d == a["i_d"] and P.i_s == a["i_s"]
                        and eq(P.horizons, a["horizons"]))
    c["xi_eq"] = eq(P.xi, a["xi_n"][:N])
    c["med_status_eq"] = eq(P.med_status, a["irmaa_status_n"])
    # Medicare (a) at Owl's own MAGI
    med_a = medicare_at_owl_magi(P, a)
    c["medicare_at_owl_magi_max_abs_diff"] = mc.r2(maxabs(med_a, a["M_n"][:N]), 4)
    c["medicare_owl_first6"] = [mc.r2(v) for v in a["M_n"][:6]]
    c["medicare_a_ok"] = maxabs(med_a, a["M_n"][:N]) <= 1.0
    # Medicare (b) on the mean path, V0 replay
    rates = a["tau_kn"][:, :N].T[None, :, :].copy()
    out = rules.replay_v(R, rates, rules.VARIANTS["V0"], rules.PRIMARY, detail=True)
    med_b = out["med_n"][0]
    d = np.abs(med_b - a["M_n"][:N])
    c["medicare_mean_path_max_abs_diff"] = mc.r2(d.max(), 4)
    c["medicare_mean_path_years_over_1"] = [int(n) for n in np.flatnonzero(d > 1.0)]
    c["medicare_b_ok"] = bool(d.max() <= 1.0)
    c["mean_path_v0_funds_need"] = bool(out["success"][0])  # E3's first bar, read here for context
    state_item(r, plan, c)  # (audit round 1)
    if "state" in c:
        c["state"] = {"record_state": (e.get("record") or {}).get("state"), **c["state"]}
    oks = [k for k in c if k.endswith(("_eq", "_ok"))]
    if a["N_i"] == 2 and a["n_d"] < N:
        nd, i_d, i_s = a["n_d"], a["i_d"], a["i_s"]
        fs, irm, xi = a["filing_status_n"], a["irmaa_status_n"], a["xi_n"][:N]
        c["filing_single_from_n_d_ok"] = bool(np.all(fs[:nd] == 1) and np.all(fs[nd:] == 0))
        c["irmaa_single_from_n_d_plus_2_ok"] = bool(np.all(irm[: nd + 2] == 1) and np.all(irm[nd + 2:] == 0))
        chi = e["mapping"]["surviving_spouse_spending_percent"] / 100.0
        c["xi_chi_from_n_d_ok"] = bool(np.allclose(xi[:nd], 1.0, rtol=0, atol=1e-12)
                                      and np.allclose(xi[nd:], chi, rtol=0, atol=1e-12))
        c["xi_after_n_d"] = mc.r2(xi[nd], 6)
        z = a["zeta_in"][:, :N]
        c["deceased_ss_zero_from_n_d_ok"] = bool(np.all(z[i_d, nd:] == 0.0))
        c["medicare_months_deceased_zero_from_n_d_ok"] = bool(np.all(months[i_d, nd:] == 0.0))
        if arm in ("S2", "S2-60"):
            exp, own, surv = survivor_expected(a)
            c["survivor_ss_minus_max_own_survivor_max_abs"] = mc.r2(maxabs(z[i_s, nd:], exp), 6)
            c["survivor_ss_first_years"] = {"owl": [mc.r2(v) for v in z[i_s, nd: nd + 3]],
                                             "own": [mc.r2(v) for v in own[:3]],
                                             "survivor_benefit": [mc.r2(v) for v in surv[:3]]}
            c["survivor_ss_ok"] = maxabs(z[i_s, nd:], exp) <= 1.0
            c["survivor_steps_up"] = bool(np.all(surv >= own - 1e-9))
            survivor_vs_record(e, a, c)  # (audit round 1) reported
        else:  # S1
            z1 = m1["zeta_in"][:, :N]
            c["s1_p1_ss_unchanged_from_m1_max_abs"] = mc.r2(maxabs(z[0], z1[0]), 6)
            c["s1_p1_ss_unchanged_ok"] = maxabs(z[0], z1[0]) <= 1e-9
            c["s1_p2_ss_zero_from_n_d_ok"] = bool(np.all(z[1, nd:] == 0.0))
            exp, own, surv = survivor_expected(a)
            c["s1_survivor_formula_max_abs"] = mc.r2(maxabs(z[i_s, nd:], exp), 6)
            c["s1_survivor_formula_ok"] = maxabs(z[i_s, nd:], exp) <= 1.0
            c["s1_no_step_up"] = bool(np.all(own >= surv - 1e-9))
            survivor_vs_record(e, a, c)  # (audit round 1) reported
        oks = [k for k in c if k.endswith(("_eq", "_ok"))]
    # the mean-path V0 funding is context (E3), not part of E4's pass
    res["pass"] = all(bool(c[k]) for k in oks)
    res["failed"] = [k for k in oks if not c[k]]
    return res


def main(argv):
    probe, sfx = mc.probe_flag(argv)
    es = mc.entries()
    rows = []
    full = mc.mode_of(argv) == "full"  # (full grid)
    ids = mc.full_ok_ids() if full else (mc.probe_ok_ids() if probe else mc.ok_ids())
    for cid in ids:
        e = es[cid]
        r = mc.rs(cid)
        m1 = mc.rs(e["record_id"]).plan_arrays if e["arm"] not in ("M1", "single") else None
        for plan in ("optimized", "base"):
            rows.append(check(cid, e, plan, r, None if m1 is None else m1[plan]))
    by_arm = {}
    for row in rows:
        by_arm.setdefault(row["arm"], [0, 0])
        by_arm[row["arm"]][0] += 1
        by_arm[row["arm"]][1] += bool(row["pass"])
    med_a = max(r["checks"]["medicare_at_owl_magi_max_abs_diff"] for r in rows)
    med_b = max(r["checks"]["medicare_mean_path_max_abs_diff"] for r in rows)
    funds = sum(r["checks"]["mean_path_v0_funds_need"] for r in rows)
    st = [r for r in rows if "state" in r["checks"]]
    svr = [dict(case=r["case"], plan=r["plan"], **r["checks"]["survivor_ss_vs_record_split"]) for r in rows
           if "survivor_ss_vs_record_split" in r["checks"]]
    state_summary = {
        "plans_with_a_state_row": len(st),
        "plans_with_owl_state_tax": sum(r["checks"]["state"]["owl_years_with_state_tax"] > 0 for r in st),
        "states_with_owl_state_tax": sorted({r["checks"]["state"]["record_state"] for r in st
                                             if r["checks"]["state"]["owl_years_with_state_tax"] > 0}),
        "pass": f"{sum(r['checks']['state_tax_at_owl_flows_ok'] for r in st)}/{len(st)}",
        "owl_loop_max_abs_year_diff_all": max((r["checks"]["state"]["owl_loop_max_abs_year_diff"] for r in st),
                                              default=None),
        "plain_max_abs_year_diff_all": max((r["checks"]["state"]["plain_max_abs_year_diff"] for r in st), default=None),
        "plans_without_a_state_row_st_T_n_zero":
            f"{sum(r['checks'].get('state_tax_zero_no_state_ok', False) for r in rows)}/{len(rows) - len(st)}"}
    surv_summary = None
    if svr:
        opt = [v for v in svr if v["plan"] == "optimized"]
        surv_summary = {"rows": len(svr), "worst_pct": min(v["owl_minus_record_pct"] for v in opt),
                        "below_record_by_more_than_1pct": sorted({v["case"] for v in opt
                                                                  if v["owl_minus_record_pct"] < -1.0}),
                        "note": "reported, not gated: Owl's survivor benefit under option B against max(1 - s, s) "
                                "x the record's SS (checks/out/mapping_offsets.json)"}
    out = {"check": "E4", "date_pin": mc.DATE_PIN, "probe": probe, "full_grid": full, "plans_checked": len(rows),
           "state_income_tax": state_summary, "survivor_ss_vs_record_split": surv_summary,
           "pass_by_arm": {k: f"{v[1]}/{v[0]}" for k, v in by_arm.items()},
           "medicare_at_owl_magi_max_abs_diff_all": med_a, "medicare_mean_path_max_abs_diff_all": med_b,
           "context_mean_path_v0_funds_need": f"{funds}/{len(rows)} plans (E3's first bar, read here only)",
           "pass": all(r["pass"] for r in rows), "rows": rows}
    path = mc.jdump(out, mc.out_name("e4_data", argv))
    print(path, "pass" if out["pass"] else "FAIL", out["pass_by_arm"], "medicare a/b max", med_a, med_b,
          out["context_mean_path_v0_funds_need"], "state", state_summary)
    for r in rows:
        if not r["pass"]:
            print("  FAIL", r["case"], r["plan"], r["failed"])
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
