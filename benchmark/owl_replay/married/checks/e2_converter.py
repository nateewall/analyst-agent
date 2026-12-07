"""Check E2 (married/design.md E): the converter and the solved plans it makes.

A. All 96 married draws (12 specs x 8) through convert_married under M1, the four other married arms and
   the single version: refusals follow A.6 (none of the 96 trips one).
B. Synthetic records: each A.6 refusal fires with its reason (couples' new refusals, the single refusals
   passed through, a death outside the plan).
C. Every solved pilot plan (both plans, from the setup cache), with the checks that apply to its arm:
   M1, xmax167: p2's b_ijn, w_ijn, x_in, d_in exactly 0; MFJ every year; n_d = N_n; eta 0, phi 1, chi 1;
     g_n[0] equals netSpending; Owl's SS stream (zeta_in summed) equals the option-B stream of
     map/probe_ss.py within $1 a year (same PIAs); once both have claimed it matches the record within
     0.05% of the record's SS a year.
   S1: p2 exactly 0; n_d = p2's horizon; MFJ before n_d, single from n_d; g_n[0]; SS before n_d equal to
     the M1 plan's.
   S2, S2-60: p2 at most $10 before n_d (the token), p1 exactly 0 from n_d, the non-holder's flows at most
     $10, one holder switch at n_d; MFJ before n_d, single from n_d; g_n[0]; SS before n_d equal to M1's.
   single: one person; g_n[0] equals the single netSpending; SS in full years equals 12 PIA x factor
     (the single converter) within $1, reported against the record.
(audit round 1) --probe: part C only, on the probe setups (cases/manifest_probe.json: state income tax,
Social Security and Medicare in year 0, an SR record); a probe Owl cannot solve is listed with its status and
does not fail the check (the probes are outside the pilot). Output e2_converter_probe.json.
(full grid) --full: parts A and B as above (the converter is unchanged) and part C on the full grid's solved plans
(manifest entries with grid_step "full"); a case Owl cannot fund (owl_failed), the converter refuses or the replay
refuses is listed with its status and does not fail the check; a crashed setup does. Output full_e2_converter.json.
usage: e2_converter.py [--probe | --full]
Output: checks/out/e2_converter.json (e2_converter_probe.json, full_e2_converter.json)
"""

import copy
import math
import sys

import mcommon as mc
import numpy as np

import catalog_married as cm
import convert_married as cv

EPS_TOKEN = 10.0


def part_a():
    rows, refused = [], []
    for spec in cm.MARRIED_SPECS:
        for k, rec in enumerate(cm.draw_spec(spec)):
            rid = cm.record_id(spec, k)
            row = {"id": rid}
            for arm in cm.ARM_ORDER:
                a = cm.ARMS[arm]
                try:
                    if a["kind"] == "married":
                        _, m = cv.record_to_doc_married(rec, cm.case_id(rid, arm), **a["flags"])
                    else:
                        _, m = cv.record_to_doc_single_version(rec, cm.case_id(rid, arm))
                    row[arm] = "ok"
                    if arm == "M1":
                        row["s_owl"] = round(m["ss_s_owl"], 4)
                        row["pias"] = m["ss_pia_monthly"]
                        row["net_spending"] = round(m["net_spending"], 2)
                except cv.ConvertRefused as err:
                    row[arm] = f"refused: {err}"
                    refused.append((rid, arm, str(err)))
            rows.append(row)
    return {"records": len(rows), "arms": list(cm.ARM_ORDER), "refused": refused,
            "pass": not refused, "rows": rows}


def part_b():
    base = cm.record_by_id("IV-1_r1")  # spouse 3 years younger
    cases_ = [
        ("married, no spouse_birth_year", {"spouse_birth_year": None}, "inconsistent record: married with no"),
        ("single with a spouse_birth_year", {"filing_status": "single"}, "inconsistent record"),
        ("widowed, no spouse (not married)", {"filing_status": "widowed", "spouse_birth_year": None},
         "not a married record"),
        ("spouse_salary_share null", {"spouse_salary_share": None}, "spouse_salary_share is null"),
        ("spouse_salary_share 1.2", {"spouse_salary_share": 1.2}, "outside [0, 1]"),
        ("spouse_salary_share -0.1", {"spouse_salary_share": -0.1}, "outside [0, 1]"),
        ("spouse_salary_share NaN", {"spouse_salary_share": float("nan")}, "outside [0, 1]"),
        ("data gap (expenses null)", {"expenses": None}, "data gap"),
        ("still working in 2026", {"retirement_year": 2026}, "still working"),
        ("contributions", {"contribution_pre": 1000.0}, "contributions in retirement"),
        ("inherited IRA", {"inherited_ira_balance": 1.0}, "inherited IRA"),
        ("basis in pre-tax", {"basis_balance": 1.0}, "after-tax basis"),
        ("claim age 61", {"ss_age": 61.0}, "claiming age"),
        ("asset mix 1", {"target_asset_mix": 1}, "target_asset_mix"),
        ("unknown state", {"state": "XX"}, "unknown to Owl"),
        ("planning year past", {"planning_year": 2026}, "planning_year"),
        ("negative money", {"balance_pre": -1.0}, "is negative"),
    ]
    out = []
    for label, change, expect in cases_:
        rec = copy.deepcopy(base)
        rec.update(change)
        try:
            cv.record_to_doc_married(rec, "synthetic")
            out.append({"case": label, "refused": False, "pass": False})
        except cv.ConvertRefused as err:
            out.append({"case": label, "refused": True, "reason": str(err), "pass": expect in str(err)})
    # a death outside the plan: p2 (3 years younger) at 95 is after planning_year = p1's 95
    try:
        cv.record_to_doc_married(base, "synthetic", death="p2@95")
        out.append({"case": "death after the plan's end (p2@95)", "refused": False, "pass": False})
    except cv.ConvertRefused as err:
        out.append({"case": "death after the plan's end (p2@95)", "refused": True, "reason": str(err),
                    "pass": "not before planning_year" in str(err)})
    # the single version refuses a record that is not married
    try:
        cv.record_to_doc_single_version({**base, "filing_status": "single", "spouse_birth_year": None}, "x")
        out.append({"case": "single version of a non-married record", "refused": False, "pass": False})
    except cv.ConvertRefused as err:
        out.append({"case": "single version of a non-married record", "refused": True, "reason": str(err),
                    "pass": "not married" in str(err)})
    return {"cases": out, "pass": all(c["pass"] for c in out)}


def record_stream(rec, years):
    """The record's household SS by calendar year (mcc/project.py 91-95), today's dollars."""
    s = float(rec["spouse_salary_share"] or 0.0)
    SS = float(rec["ss_income"])
    p1, p2 = (1 - s, s) if s > 0 else (1.0, 0.0)
    b1, b2 = int(rec["birth_year"]), int(rec["spouse_birth_year"])
    a = float(rec["ss_age"])
    return (np.where(years >= math.floor(b1 + a), p1 * SS, 0.0) + np.where(years >= math.floor(b2 + a), p2 * SS, 0.0))


def owl_full_year(b, age):
    """First calendar year Owl pays 12 months (paid from the month after the snapped claim age; map/probe_ss.py)."""
    return b + int(age + 1 / 12) + (1 if (age + 1 / 12) % 1.0 > 1e-9 else 0)


def check_plan(cid, e, plan, a, target, m1_arrays):
    ps = mc.probe_ss()
    arm = e["arm"]
    m = e["mapping"]
    rec = e["record"]
    N = a["N_n"]
    years = a["year_n"][:N]
    res = {"case": cid, "arm": arm, "plan": plan, "checks": {}}
    c = res["checks"]
    c["g0_minus_netSpending"] = mc.r2(a["g0"] - target, 4)
    c["g0_ok"] = abs(a["g0"] - target) < 0.01
    if arm == "single":
        c["people"] = a["N_i"]
        z = a["zeta_in"][0, :N]
        full = years >= owl_full_year(int(rec["birth_year"]), m["ss_claim_age"])
        c["ss_full_year_minus_12_pia_factor_max"] = mc.r2(np.max(np.abs(z[full] - m["ss_annual_owl"])), 4)
        c["ss_full_year_minus_record"] = mc.r2(m["ss_annual_owl"] - m["ss_annual_record"], 2)
        c["ss_ok"] = bool(np.max(np.abs(z[full] - m["ss_annual_owl"])) <= 1.0)
        res["pass"] = a["N_i"] == 1 and c["g0_ok"] and c["ss_ok"]
        return res
    b, w, x, d = a["b_ijn"], a["w_ijn"], a["x_in"], a["d_in"]
    nd = a["n_d"]
    fs = a["filing_status_n"]
    c["N_i"], c["n_d"], c["i_d"], c["i_s"], c["N_n"] = a["N_i"], nd, a["i_d"], a["i_s"], N
    c["eta"], c["chi"], c["phi_j"] = a["eta"], a["chi"], [float(v) for v in a["phi_j"]]
    c["eta_phi_ok"] = a["eta"] == 0.0 and not a["etaOptimize"] and all(float(v) == 1.0 for v in a["phi_j"])
    c["chi_ok"] = abs(a["chi"] - m["surviving_spouse_spending_percent"] / 100) < 1e-12
    b1, b2 = int(rec["birth_year"]), int(rec["spouse_birth_year"])
    age = m["ss_claim_age"]
    pias = [int(v) for v in a["ss_pias"]]
    c["pias_equal_mapping"] = pias == m["ss_pia_monthly"]
    if arm in ("M1", "xmax167"):
        p2 = {"b_ijn": float(np.max(np.abs(b[1]))), "w_ijn": float(np.max(np.abs(w[1]))),
              "x_in": float(np.max(np.abs(x[1]))), "d_in": float(np.max(np.abs(d[1])))}
        c["p2_max_abs"] = p2
        c["p2_exactly_zero"] = all(v == 0.0 for v in p2.values())
        c["mfj_every_year"] = bool(np.all(fs == 1))
        c["n_d_equals_N"] = nd == N and a["i_s"] == -1
        # option-B stream from map/probe_ss.py (pure Owl function, horizons [N, N])
        zb = ps.owl_stream(pias, [age, age], [b1, b2], N).sum(axis=0)
        z = a["zeta_in"][:, :N].sum(0)
        c["ss_minus_probe_ss_max_abs"] = mc.r2(np.max(np.abs(z - zb)), 6)
        # independent re-derivation of the option-B PIAs with probe_ss's own functions
        _, f1 = ps.factor(b1, age)
        fra2, f2 = ps.factor(b2, age)
        from owlplanner import socialsecurity as socsec

        fsp2 = float(socsec.getSpousalFactor(fra2, age, False))
        s = float(rec["spouse_salary_share"] or 0.0)
        s_b = max(s if s > 0 else 0.0, ps.threshold_share(f1, f2, fsp2))
        SS = float(rec["ss_income"])
        pB = [int(round((1 - s_b) * SS / 12 / f1)), int(math.ceil(s_b * SS / 12 / f2))]
        c["pias_equal_probe_ss_option_b"] = pB == pias
        c["ss_probe_ok"] = bool(np.max(np.abs(z - zb)) <= 1.0) and pB == pias
        rs_ = record_stream(rec, years)
        both = years >= max(owl_full_year(b1, age), owl_full_year(b2, age),
                            math.floor(b1 + float(rec["ss_age"])), math.floor(b2 + float(rec["ss_age"])))
        dev = (z - rs_)[both] / SS * 100
        c["ss_both_claimed_years"] = int(both.sum())
        c["ss_both_claimed_diff_pct_of_ss_min_max"] = [mc.r2(dev.min(), 4), mc.r2(dev.max(), 4)]
        c["ss_record_ok"] = bool(np.all(np.abs(dev) <= 0.05))
        c["ss_lifetime_owl_minus_record_pct"] = mc.r2(100 * (z.sum() - rs_.sum()) / rs_.sum(), 3)
        res["pass"] = all(c[k] for k in ("g0_ok", "eta_phi_ok", "chi_ok", "pias_equal_mapping", "p2_exactly_zero",
                                         "mfj_every_year", "n_d_equals_N", "ss_probe_ok", "ss_record_ok"))
        return res
    # survivor arms
    nn = np.arange(N)
    tot = b[:, :, :N].sum(axis=1)
    c["n_d_expected"] = m["n_d_expected"]
    c["n_d_ok"] = nd == m["n_d_expected"] and nd < N
    c["filing_mfj_then_single"] = bool(np.all(fs[:nd] == 1) and np.all(fs[nd:] == 0))
    z = a["zeta_in"][:, :N]
    z1 = m1_arrays["zeta_in"][:, :N]
    c["ss_before_n_d_minus_m1_max_abs"] = mc.r2(np.max(np.abs(z[:, :nd] - z1[:, :nd])), 6)
    c["ss_before_n_d_ok"] = bool(np.max(np.abs(z[:, :nd] - z1[:, :nd])) <= 1.0)
    if arm == "S1":
        p2 = {"b_ijn": float(np.max(np.abs(b[1]))), "w_ijn": float(np.max(np.abs(w[1]))),
              "x_in": float(np.max(np.abs(x[1]))), "d_in": float(np.max(np.abs(d[1])))}
        c["p2_max_abs"] = p2
        c["p2_exactly_zero"] = all(v == 0.0 for v in p2.values())
        c["i_d_is_p2"] = a["i_d"] == 1 and a["i_s"] == 0
        res["pass"] = all(c[k] for k in ("g0_ok", "eta_phi_ok", "chi_ok", "pias_equal_mapping", "p2_exactly_zero",
                                         "i_d_is_p2", "n_d_ok", "filing_mfj_then_single", "ss_before_n_d_ok"))
        return res
    # S2, S2-60: p1 holds before n_d, p2 (with the $1 token) after
    c["i_d_is_p1"] = a["i_d"] == 0 and a["i_s"] == 1
    c["p2_total_max_before_n_d"] = mc.r2(tot[1, :nd].max(), 4)
    c["p1_total_max_from_n_d"] = mc.r2(tot[0, nd:].max(), 6)
    holder = np.where(nn < nd, 0, 1)
    other = 1 - holder
    flows = {"w": float(np.max(w[other, :, nn])), "x": float(np.max(np.abs(x[other, nn]))),
             "d": float(np.max(np.abs(d[other, nn])))}
    c["non_holder_flow_max"] = flows
    c["token_ok"] = bool(tot[1, :nd].max() <= EPS_TOKEN and tot[0, nd:].max() == 0.0
                         and all(v <= EPS_TOKEN for v in flows.values()))
    c["p2_pretax_start"] = float(a["beta_ij"][1, 1])
    res["pass"] = all(c[k] for k in ("g0_ok", "eta_phi_ok", "chi_ok", "pias_equal_mapping", "i_d_is_p1", "n_d_ok",
                                     "filing_mfj_then_single", "ss_before_n_d_ok", "token_ok"))
    return res


def part_c(probe=False, full=False):
    es = mc.entries()
    if full:  # (full grid)
        src = mc.full_entries_list()
        ids = mc.full_ok_ids()
    else:
        src = [e for e in (mc.probe_manifest()["cases"] if probe else mc.manifest()["cases"])
               if probe or e.get("grid_step", "pilot") == "pilot"]
        ids = mc.probe_ok_ids() if probe else mc.ok_ids()
    rows = []
    for cid in ids:
        e = es[cid]
        r = mc.rs(cid)
        m1 = mc.rs(e["record_id"]).plan_arrays if e["arm"] not in ("M1", "single") else None  # (full grid) single: unused
        for plan in ("optimized", "base"):
            rows.append(check_plan(cid, e, plan, r.plan_arrays[plan], r.target,
                                   None if m1 is None else m1[plan]))
    not_ok = [e["id"] for e in src if e["status"] != "ok"]
    by_arm = {}
    for row in rows:
        by_arm.setdefault(row["arm"], [0, 0])
        by_arm[row["arm"]][0] += 1
        by_arm[row["arm"]][1] += bool(row["pass"])
    return {"plans_checked": len(rows), "cases_not_ok": not_ok,
            "cases_not_ok_status": {e["id"]: e["status"] for e in src if e["status"] != "ok"},
            "pass_by_arm": {k: f"{v[1]}/{v[0]}" for k, v in by_arm.items()},
            "pass": all(r["pass"] for r in rows) and (
                probe or (not any(e["status"] == "crashed" for e in src) if full else not not_ok)), "rows": rows}


def main(argv):
    if "--probe" in argv:
        out = {"check": "E2 (probe, part C)", "date_pin": mc.DATE_PIN, "C_solved_plans": part_c(True)}
        out["pass"] = out["C_solved_plans"]["pass"]
        path = mc.jdump(out, "e2_converter_probe.json")
        print(path, "pass" if out["pass"] else "FAIL", out["C_solved_plans"]["pass_by_arm"],
              out["C_solved_plans"]["cases_not_ok_status"])
        for r in out["C_solved_plans"]["rows"]:
            if not r["pass"]:
                print("  FAIL", r["case"], r["plan"], {k: v for k, v in r["checks"].items() if v is False})
        return 0 if out["pass"] else 1
    full = mc.mode_of(argv) == "full"  # (full grid)
    out = {"check": "E2 (full grid)" if full else "E2", "date_pin": mc.DATE_PIN, "draws": cm.verify_draws()}
    out["A_all_96_draws"] = part_a()
    out["B_refusals"] = part_b()
    out["C_solved_plans"] = part_c(full=full)
    out["pass"] = out["draws"]["match"] and out["A_all_96_draws"]["pass"] and out["B_refusals"]["pass"] and \
        out["C_solved_plans"]["pass"]
    path = mc.jdump(out, mc.out_name("e2_converter", argv))
    print(path, "pass" if out["pass"] else "FAIL", out["C_solved_plans"]["pass_by_arm"],
          "A refused:", len(out["A_all_96_draws"]["refused"]),
          "B:", sum(c["pass"] for c in out["B_refusals"]["cases"]), "/", len(out["B_refusals"]["cases"]))
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
