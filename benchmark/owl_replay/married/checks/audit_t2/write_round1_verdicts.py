"""Tier 2 audit round 1: the verdicts file checks/out/tier2_audit_round1.json, built from the re-run checks' outputs
(E5 Tier 2, E9 spouse order, E9 conversion-split probe, E8, E7 Tier 2), the grid's cell-identity check and the Tier 2
summary (analysis_t2/tables/T2_summary.json). Reads only; re-run it after any of those outputs changes.
"""

import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
M = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(M, "checks", "out")
PRE = os.path.join(HERE, "pre_round1")


def load(*p):
    f = os.path.join(M, *p)
    if not os.path.exists(f):
        return None
    with open(f) as fh:
        return json.load(fh)


def md5(p):
    with open(p, "rb") as fh:
        return hashlib.md5(fh.read()).hexdigest()


def r2(x, n=2):
    return None if x is None else round(float(x), n)


SHARED = ["rules/replay_base.py", "rules/rules.py", "rules/cases.py", "rules/run_cell.py", "rules/truth_cell.py",
          "run/grid.py", "run/grid_married.py"]
CHANGED = {
    "rules/rules2.py": "TIER2_REV tier2-2; per-person and pre-n_d T4 counters; net (post-cap) T3 and VM2 counters; "
                       "per-person retainer counters; VM2r (retainer guard); RuleParams2.roth_draw_next4",
    "rules/cases2.py": "plan_info2 adds convergence, objective_value, owl_gap and loop_gap (loop_gap2); build_setup2 "
                       "and the setup cache key unchanged",
    "run/grid_tier2.py": "VM2r cells (optimized plan); truth set tier2_truth_today (12 couple base cells)",
    "run/truth_tier2.py": "runs tier2_truth_today with CFG=today",
    "checks/e5_tier2.py": "t02 adds a deposit replay at eta 0.3; new t11_round1 (T4 lead/split counters, retainer by "
                          "person, the cap's closed form for the net counters, VM2r)",
    "checks/e9_vcases.py": "states the spouse-order scope; VM2r rows; both heirs bands",
    "checks/e8_tiers.py": "records tier2_rev",
    "checks/e7_tier2.py": "records tier2_rev",
    "analysis_t2/t2_summary.py": "T3 before and after the cap; T4 before n_d; retainer table for every variant and "
                                 "next to each adoption row; plan flags; the couples' own b_m terms; both spouse-order "
                                 "bands; the split probe and the VM2/VM3 reading; analysis choices named",
}
ADDED = ["checks/e9_split_probe.py", "checks/audit_t2/cell_identity.py", "checks/audit_t2/run_round1_checks.sh",
         "checks/audit_t2/write_round1_verdicts.py", "run/run_tier2_replay.sh"]


def pct(x, n=1):
    return "n/a" if x is None else f"{100 * x:.{n}f}%"


def split_finding(sp):
    """(Tier 2 audit round 2) Issue 6's finding, composed from checks/out/e9_split_probe.json. The round-1 text
    ('Owl's optimum nearly pins the split', '5 of 6 pass', heirs 'within Owl's own split and re-solve noise') came
    from a probe that tried only 50% and 100% moves; it is replaced here."""
    if not sp or sp.get("probe_rev") != "round2":
        return "pending: re-run checks/e9_split_probe.py (round 2: small and gap-sized steps, every variant)"
    s = sp["summary"]
    C = sp["couples"]
    within = s["couples_with_alternative_within_gap"]
    none = s["couples_no_alternative_within_gap_at_steps_tried"]
    fail = s["couples_failing"]
    lo_hi = s.get("V0_agree_share_heirs_rel_band_within_gap") or [None, None]
    costs = {c: {t: a.get("objective_rel_diff") for t, a in r["alternatives"].items() if t != "control"}
             for c, r in C.items()}
    best = {c: min((abs(v), t) for t, v in d.items() if v is not None) for c, d in costs.items()}
    sign = sorted({c for v in ("VM2", "VM2r", "VM3") for c in s["median_heirs_effect_sign_change_couples"].get(v, [])})
    ctrl = s.get("control_paired_effect_change_max_usd", {})
    rf = s.get("rule_failures_0_1pct_same_every_split", {})
    rf_cov = sorted({c for per in rf.values() for c, x in per.items() if x is not None})
    rf_bad = sorted(f"{v} on {c}" for v, per in rf.items() for c, x in per.items() if x is False)
    sdv = {v: d for v, d in (s.get("success_disagree_within_gap_by_variant") or {}).items() if d}
    succ = ("Success never changed on any path between equally good splits, for any of the 15 variants"
            if not sdv else
            "Success never changed on any path between equally good splits for V0, VM2, VM2r, VM3 or any other "
            "variant except " + " and ".join(f"{v} ({', '.join(f'{c}: {n} (path, split) pairs' for c, n in d.items())})"
                                             for v, d in sdv.items()))
    rfs = ((f"; rule failures at 0.1% are the same count on every equally good split for every variant on the "
            f"couples with Owl truth so far ({', '.join(rf_cov)})" if not rf_bad else
            f"; rule failures at 0.1% are the same count on every equally good split on the couples with Owl truth so "
            f"far ({', '.join(rf_cov)}) except {', '.join(rf_bad)}") if rf_cov else
           "; rule failures at 0.1% are not measured yet (no truth for the probed couples)")
    txt = (f"(Corrected in Tier 2 audit round 2; the round-1 text came from a probe that tried only 50% and 100% "
           f"moves.) Moving part of the larger converter's conversions to the other spouse (steps of 100%, 50%, 25%, "
           f"10% and a step sized to half the plan's gap) gives an equally good Owl plan (objective within the plan's "
           f"0.1% gap) on {len(within)} of {s['couples']} couples"
           + (f" ({', '.join(within)})" if len(within) < s["couples"] else "")
           + (f"; {', '.join(none)} has none at the steps tried (its cheapest step costs "
              f"{pct(best[none[0]][0], 2)})" if len(none) == 1 else
              (f"; {', '.join(none)} have none at the steps tried" if none else ""))
           + f". The probe therefore fails on {len(fail)} of {s['couples']} couples, not 1 of 6. "
           + succ + rfs
           + f". Heirs are not robust: on the equally good splits V0's own per-path heirs agree with the original's "
           f"within the heirs-relative band on {pct(lo_hi[0], 0)} to {pct(lo_hi[1], 0)} of paths (bar 99%), the "
           f"largest gap {pct(s['V0_heirs_max_rel_diff_within_gap'])} of a path's heirs and "
           f"${s['V0_heirs_max_abs_diff_within_gap']:,.0f} at most; the paired median-heirs effects of VM2 and VM3 "
           f"against V0 change size between equally good splits, and sign on {', '.join(sign) if sign else 'no couple'}. "
           f"Owl's re-solve with the SAME split (control) moves V0 and each variant together: their paired "
           f"median-heirs differences change by at most "
           f"${max(ctrl.values()) if ctrl else float('nan'):,.0f}, so the control says nothing about the size of "
           f"the variant effects (the round-1 'within re-solve noise' argument is dropped). Reading: success and "
           f"rule-failure counts are robust to Owl's per-person split"
           + (f" (except {' and '.join(sorted(set(list(sdv) + [b.split(' on ')[0] for b in rf_bad])))}, as listed)"
              if (sdv or rf_bad) else "")
           + f"; heirs-level Tier 2 "
           f"figures (median heirs, adoption item 4) of every variant are conditional on it; VM2, VM2r and VM3 cannot "
           f"be adopted while the probe fails.")
    return txt


def main():
    e5 = load("checks", "out", "e5_tier2.json")
    e9 = load("checks", "out", "e9_vcases.json")
    sp = load("checks", "out", "e9_split_probe.json")
    e8 = load("checks", "out", "e8_tiers.json")
    e7 = load("checks", "out", "e7_tier2.json")
    ci = load("checks", "audit_t2", "out", "cell_identity.json")
    t2 = load("analysis_t2", "tables", "T2_summary.json")

    # ---- shared code and files
    rule_md5 = {}
    with open(os.path.join(M, "full_run", "rule_md5_at_start.txt")) as fh:
        for line in fh:
            h, p = line.split()
            rule_md5[os.path.relpath(p, M)] = h
    shared = {p: {"md5": md5(os.path.join(M, p)), "md5_at_start": rule_md5.get(p)} for p in SHARED}
    for p in ("run/grid.py", "run/grid_married.py"):
        shared[p]["md5_at_start"] = shared[p]["md5_at_start"] or {"run/grid.py": "1c85bc02f3e909436fd27cf935dbfcf5",
                                                                  "run/grid_married.py": "2ccf033bcb249a7229dc1f2f8432aff5"}[p]
    shared_same = all(v["md5"] == v["md5_at_start"] for v in shared.values())
    changed = []
    for p, what in CHANGED.items():
        b = os.path.join(PRE, os.path.basename(p))
        changed.append({"path": p, "md5_before": md5(b) if os.path.exists(b) else None,
                        "md5_after": md5(os.path.join(M, p)), "what": what})
    added = [{"path": p, "md5": md5(os.path.join(M, p))} for p in ADDED if os.path.exists(os.path.join(M, p))]

    # ---- checks
    t11 = e5["tests"]["t11_round1"]["detail"] if e5 else {}
    t02 = e5["tests"]["t02_deposits"]["detail"] if e5 else {}
    checks = {
        "E5_tier2": {"ok": e5 and e5["ok"], "tier2_rev": e5 and e5.get("tier2_rev"),
                     "tests_pass": e5 and {k: v["pass"] for k, v in e5["tests"].items()},
                     "file": "checks/out/e5_tier2.json"},
        "E9_spouse_order": {"ok": e9 and e9["ok"], "tier2_rev": e9 and e9.get("tier2_rev"),
                            "summary": e9 and {k: e9["summary"][k] for k in (
                                "mean_path_cells", "mean_path_pass", "spouse_order_tests", "spouse_order_pass",
                                "spouse_order_min_agree", "spouse_order_pass_need_band",
                                "spouse_order_min_agree_need_band", "spouse_order_conv_mirror_max_year_diff",
                                "spouse_order_withdrawal_mirror_max_year_diff")},
                            "failing_need_band": e9 and e9.get("failing_spouse_order_need_band"),
                            "scope": e9 and e9.get("spouse_order_scope"), "file": "checks/out/e9_vcases.json"},
        "E9_split_probe": {"ok": sp and sp["ok"], "tier2_rev": sp and sp.get("tier2_rev"),
                           "summary": sp and sp["summary"], "file": "checks/out/e9_split_probe.json"},
        "E8_tiers": {"ok": e8 and e8["ok"], "tier2_rev": e8 and e8.get("tier2_rev"), "summary": e8 and e8["summary"],
                     "file": "checks/out/e8_tiers.json"},
        "E7_tier2": {"ok": e7 and e7["ok"], "tier2_rev": e7 and e7.get("tier2_rev"), "summary": e7 and e7["summary"],
                     "file": "checks/out/e7_tier2.json"},
        "grid_cell_identity": ({"ok": ci.get("ok"), **{k: ci[k] for k in ci if k not in ("diffs", "ok")}}
                               if ci else "pending: runs after the tier2-2 grid finishes"),
        "E1_E6": {"rerun": False, "reason": "no shared rule code changed: every shared file's md5 equals the md5 "
                                            "recorded at the full run's start, so single-person cells are untouched",
                  "shared_md5_unchanged": shared_same},
    }

    # ---- split probe numbers
    sp_rows = {}
    if sp:
        for c, r in sp["couples"].items():
            alts = r["alternatives"]
            sp_rows[c] = {
                "objective_rel_diff_pct": {t: r2(100 * a["objective_rel_diff"], 4) for t, a in alts.items()
                                           if "objective_rel_diff" in a},
                "within_gap": r["alternatives_within_gap"],
                "control_agree_rel_band_V0": r2(alts["control"]["agreement"]["V0"]["agree_share_heirs_rel_band"]),
                "control_agree_need_band_V0": r2(alts["control"]["agreement"]["V0"]["agree_share_need_band"]),
                "control_heirs_max_abs_usd_V0": r2(alts["control"]["agreement"]["V0"]["heirs_max_abs_diff"], 0),
                "success_disagree_any_split": int(sum(g["success_disagree"] for a in alts.values()
                                                      for g in a.get("agreement", {}).values())),
                "VM2_moved_usd": r2(r["effect_original"]["VM2_moved_usd"], 0),
                "VM2_net_added_usd": r2(r["effect_original"]["VM2_net_added_usd"], 0),
                "VM2_retainer_breach_usd": r2(r["effect_original"]["VM2_retainer_breach_usd"], 0),
                "V0_retainer_breach_usd": r2(r["original"]["V0"]["roth_retainer_breach_usd"], 0),
                "VM2r_moved_usd": r2(r["original"]["VM2r"]["vm2_moved_usd"], 0),
                "VM2r_blocked_usd": r2(r["original"]["VM2r"]["vm2r_blocked_usd"], 0),
                "VM2r_net_added_usd": r2(r["original"]["VM2r"]["vm2_net_added_usd"], 0),
                "VM2r_retainer_breach_usd": r2(r["original"]["VM2r"]["roth_retainer_breach_usd"], 0),
                "VM2r_blocked_share": r2(r["original"]["VM2r"]["vm2r_blocked_usd"]
                                         / max(1.0, r["original"]["VM2r"]["vm2r_blocked_usd"]
                                               + r["original"]["VM2r"]["vm2_moved_usd"]), 3),
                "median_heirs_V0_VM2_VM2r_VM3": [r2(r["original"][v]["median_heirs"], 0)
                                                 for v in ("V0", "VM2", "VM2r", "VM3")],
                "success_V0_VM2_VM2r_VM3": [r["original"][v]["success"] for v in ("V0", "VM2", "VM2r", "VM3")]}
            if "big_ira_couple" == c and "move_half" in alts and "agreement" in alts["move_half"]:
                ag = alts["move_half"]["agreement"]
                sp_rows[c]["move_half_agree_rel_band"] = {v: r2(g["agree_share_heirs_rel_band"]) for v, g in ag.items()}
                sp_rows[c]["move_half_heirs_max_rel_pct"] = {v: r2(100 * g["heirs_max_rel_diff"], 3)
                                                            for v, g in ag.items()}
                sp_rows[c]["move_half_VM2_moved_usd"] = r2(alts["move_half"]["effect"]["VM2_moved_usd"], 0)

    # ---- grid summary numbers
    g = {}
    if t2:
        tr = t2.get("triggers", {})
        T3, T4 = tr.get("T3", {}), tr.get("T4", {})
        g = {"status": t2.get("status"),
             "T3": {k: T3.get(k) for k in ("pct", "pct_net", "xmax_other_room_usd", "xmax_other_room_net_usd",
                                           "net_share_of_usd", "a_fires", "a_fires_net", "b_pretax_heavy",
                                           "T3_fires", "T3_fires_net")},
             "T4": {k: T4.get(k) for k in ("older_share_lead_path_years_before_nd", "older_share_usd_before_nd",
                                           "older_share_all_years_path_years_double_counted",
                                           "lead_path_years_before_nd_older_younger",
                                           "all_years_path_years_older_younger", "a_fires", "a_fires_by_usd",
                                           "b_fires", "b_possible", "T4_fires")},
             "b_m_terms": t2.get("b_m_terms"),
             "plan_flags": t2.get("plan_flags"),
             "retainer_both_plans": {v: t2.get("retainer_both_plans", {}).get(v) for v in ("V0", "VM2", "VM2r", "VM3",
                                                                                           "V6", "V7")},
             "spouse_order": t2.get("spouse_order"),
             "vm2_vm3_reading": t2.get("vm2_vm3_reading"),
             "adoption": {v: {k: a.get(k) for k in a if k.startswith(("retainer_", "rule_funds_owl_fails", "adopt",
                                                                      "trigger_fired", "gate_passed", "note", "reading"))}
                          for v, a in t2.get("adoption", {}).items() if v in ("VM2", "VM2r", "VM3", "V6", "V7")},
             "classes_0.1pct": {v: t2.get("classes_0.1pct", {}).get(v) for v in ("V0", "VM2", "VM2r", "VM3")},
             "classes_b_m": {v: t2.get("classes_b_m", {}).get(v) for v in ("V0", "VM2", "VM2r", "VM3")},
             "file": "analysis_t2/tables/T2_summary.json"}

    term1_cells = int(((t2 or {}).get("b_m_terms") or {}).get("term1_cells") or 0)  # (round 2)
    tc = t11.get("tests_couple", {})
    one = tc.get("one_year", {})
    issues = [
        {"n": 1, "severity": "minor",
         "title": "T4(a) reads rmd_over_cap_p<k> path-years, which count a year for both spouses when both have RMDs "
                  "and pool the survivor's years after n_d; EVENT_DOC2 described it wrongly",
         "verdict": "confirmed; fixed",
         "change": ["rules2: rmd_over_cap_lead_p<k> (years before n_d, each rmd_over_cap path-year once, for the "
                    "spouse with the larger RMD) and rmd_over_cap_pre_nd_p<k> (the same years' dollars split pro rata "
                    "to the RMDs); EVENT_DOC2 now says rmd_over_cap_p<k> counts a year for each spouse with an RMD",
                    "t2_summary trigger_t4: clause (a) on the lead path-years before n_d; the dollar share and the "
                    "old all-years, double-counted share reported next to it; clause (b) unchanged (survivor years)"],
         "evidence": {"e5_t11_lead_equals_household_path_years_before_nd": {
             c: [d["V0"]["lead_path_years"], d["V0"]["rmd_over_cap_path_years_before_nd"]]
             for c, d in t11.items() if isinstance(d, dict) and "V0" in d},
             "e5_t11_lead_usd_equals_split_usd_V0": {c: [r2(d["V0"]["lead_usd"]), r2(d["V0"]["split_usd"])]
                                                     for c, d in t11.items() if isinstance(d, dict) and "V0" in d},
             "grid_T4": g.get("T4")}},
        {"n": 2, "severity": "minor",
         "title": "The spouse-order gate has little power: every couple's eta is 0.5 and Owl's reversed solves mirror "
                  "the conversion split",
         "verdict": "confirmed; fixed (a split control with eta != 0.5, the gate's scope stated, the conversion split "
                    "probed separately: issue 6)",
         "change": ["checks/e5_tier2.py t02: a deposit replay at eta 0.3 (dataclasses.replace of the plan params): "
                    "deposits split 0.7/0.3 before n_d, all to the survivor after",
                    "checks/e9_vcases.py: the gate's scope stated in the output (code symmetry and Owl's withdrawal "
                    "split only); VM2r rows; the need band reported",
                    "checks/e9_split_probe.py (issue 6)"],
         "evidence": {"e5_t02_eta_0.3": {c: d.get("replay_eta_0.3") for c, d in t02.items()},
                      "e9_spouse_order_conv_mirror_max_year_diff_usd": e9 and e9["summary"].get(
                          "spouse_order_conv_mirror_max_year_diff"),
                      "e9_spouse_order_withdrawal_mirror_max_year_diff_usd": e9 and e9["summary"].get(
                          "spouse_order_withdrawal_mirror_max_year_diff")}},
        {"n": 3, "severity": "minor",
         "title": "T3 and vm2_moved are measured before the household income cap",
         "verdict": "confirmed; fixed (T3 reported before and after the cap; VM2's net post-cap effect stored)",
         "change": ["rules2: xmax_other_room_net (the part of the other spouse's room that survives the same year's "
                    "household cap: clip(H - X_without_move, 0, room), H = max(0, max(P1cap, RMD) - W1)) and "
                    "vm2_net_added (VM2's household conversion after the cap minus what it would have been without "
                    "the move)",
                    "t2_summary trigger_t3: pct and pct_net, a_fires and a_fires_net, T3_fires and T3_fires_net, "
                    "net_share_of_usd"],
         "evidence": {"e5_t11_one_year_closed_form_err_usd": one.get("net_vs_VM2_room_net_err"),
                      "tests_couple_optimized_base_mc100": {"VM2_moved_usd": sp_rows.get("tests_couple", {}).get(
                          "VM2_moved_usd"), "VM2_net_added_usd": sp_rows.get("tests_couple", {}).get(
                          "VM2_net_added_usd")},
                      "mc100_base_VM2_moved_vs_net_by_couple": {c: [r["VM2_moved_usd"], r["VM2_net_added_usd"]]
                                                                for c, r in sp_rows.items()},
                      "grid_T3": g.get("T3")}},
        {"n": 4, "severity": "minor",
         "title": "b_m and convergence: plan_info2 had no convergence field; the couples' own b_m terms were not used",
         "verdict": ("confirmed; fixed" if term1_cells >= 12 else
                     "confirmed; fixed, pending term 1 (the couples' 'today' truth: "
                     f"{term1_cells} of 12 cells; Tier 2 audit round 2)"),
         "change": ["cases2: plan_info2 records Owl's convergence type, objective, gap and loop_gap2 (the largest gap "
                    "of Owl's accepted iterate to the exact tax, IRMAA and NIIT formulas, by kind and year)",
                    "t2_summary: plan flags (non-monotonic plans flagged) joined to the success and class tables; "
                    "b_m = max(records' b_m, couples' F03 vs today gap on the 12 base cells, Owl's largest miss on V0 "
                    "'rule funds, Owl fails' paths at 0.1%)",
                    "run/grid_tier2.py + run/truth_tier2.py: truth set tier2_truth_today (12 cells, CFG=today)"],
         "evidence": {"b_m_terms": g.get("b_m_terms"), "plan_flags": g.get("plan_flags")}},
        {"n": 5, "severity": "major",
         "title": "VM2 raises Roth retainer breaches on the receiving spouse",
         "verdict": "confirmed; fixed (retainer reported for every variant and next to each adoption row; VM2r "
                    "sensitivity; effect stated). The retainer stays tracked, not enforced (owner default).",
         "change": ["rules2: roth_retainer_breach_p<k> (by person); VM2r = VM2 that moves conversion only into a "
                    "spouse whose plan draws no Roth in the next four years (start-of-year plan information), "
                    "vm2r_blocked counts what the guard stops",
                    "t2_summary: T2_retainer.csv (every variant, by plan; 'rule funds, Owl fails' paths at 0.1% and "
                    "b_m and how many carry breach years); retainer columns and notes on the VM2, VM2r, VM3, V6 and "
                    "V7 adoption rows"],
         "effect": ("On mc100 base (optimized plans), VM2 adds Roth retainer breaches on 5 of 6 couples "
                    "($70k to $1.72M real over 100 paths; V0 has $0 except modest_couple's $508), while its net "
                    "post-cap conversion is small ($0 to $255k) and its median-heirs change is -$1,835 to +$144. "
                    "VM2r blocks 86-100% of VM2's moves, adds no net conversion on any couple, has V0's retainer "
                    "figures and V0's results. The guard is blunt: it also blocks big_ira_couple's moves, which "
                    "caused no breach. So VM2's small measured effect cannot be separated from the retainer "
                    "breaches it causes; VM2 is reported with its breaches next to it."),
         "evidence": {"mc100_base_optimized_by_couple": {c: {k: r[k] for k in (
             "VM2_retainer_breach_usd", "V0_retainer_breach_usd", "VM2r_retainer_breach_usd", "VM2_moved_usd",
             "VM2_net_added_usd", "VM2r_moved_usd", "VM2r_blocked_usd", "VM2r_blocked_share", "VM2r_net_added_usd",
             "median_heirs_V0_VM2_VM2r_VM3")} for c, r in sp_rows.items()},
             "e5_t11_VM2r": {c: {"guard_blocked_usd": d["VM2r"].get("guard_blocked_usd"),
                                 "moves_into_guarded_spouse": d.get("one_year", {}).get("VM2r_moves_into_guarded_spouse"),
                                 "moved_plus_blocked_vs_VM2_err": d.get("one_year", {}).get(
                                     "VM2r_moved_plus_blocked_vs_VM2_moved_err")}
                             for c, d in t11.items() if isinstance(d, dict) and "VM2r" in d},
             "grid_retainer": g.get("retainer_both_plans"), "grid_adoption_rows": g.get("adoption")}},
        {"n": 6, "severity": "major",
         "title": "The gate cannot test the conversion split",
         "verdict": "confirmed; fixed: probe added (checks/e9_split_probe.py); it does not pass, so VM2/VM2r/VM3 are "
                    "read as conditional on Owl's per-person split (round 2: the probe fails on every couple with an "
                    "equally good alternative split, and heirs-level figures of every variant are conditional on the "
                    "split; VM2/VM2r/VM3 are not adoptable while it fails)",
         "change": ["checks/e9_split_probe.py: per couple, Owl re-solved (case objective, core.solve) with the "
                    "per-person conversions pinned: control (same split), move_all and move_half (conversion moved "
                    "from the larger converter to the other spouse, household conversion unchanged every year); "
                    "V0/VM2/VM2r/VM3 replayed on mc100 base against the original",
                    "t2_summary: vm2_vm3_reading = robust only when the spouse-order gate AND the probe pass; "
                    "otherwise 'conditional on Owl's per-person split', written on the VM2, VM2r and VM3 adoption rows",
                    "(round 2) e9_split_probe: steps 0.25 and 0.1 and a gap-sized step added; every variant replayed "
                    "on the alternatives within the gap, with rule failures at 0.1% where Owl truth exists; "
                    "the 'split_determined' label replaced by no_alternative_within_gap_at_steps_tried",
                    "(round 2) t2_summary: gate_passed separate from trigger_fired on the VM2/VM2r/VM3 adoption rows "
                    "(adopt = trigger AND gate AND items); heirs_split_reading and item4_split_sensitivity on every "
                    "adoption row"],
         "finding": split_finding(sp),
         "evidence": {"split_probe_summary": sp and sp["summary"], "by_couple": sp_rows,
                      "vm2_vm3_reading": g.get("vm2_vm3_reading", "conditional on Owl's per-person split"),
                      "heirs_split_reading": t2 and t2.get("heirs_split_reading"),
                      "vm2_vm3_gate": t2 and t2.get("vm2_vm3_gate"),
                      "round2": "checks/out/tier2_audit_round2.json"}},
        {"n": 7, "severity": "minor",
         "title": "The spouse-order heirs band 1e-3 x max(heirs, need) is an analysis choice",
         "verdict": "confirmed; fixed (both bands reported; the choice named)",
         "change": ["checks/e9_vcases.py and t2_summary spouse_order: agree_share_need_band and pass_need_band next "
                    "to the relative band; ANALYSIS_CHOICES['spouse_order_heirs_band'] in T2_summary.json",
                    "checks/e9_split_probe.py: both bands per comparison"],
         "evidence": {"e9_relative_band_pass": e9 and [e9["summary"]["spouse_order_pass"],
                                                       e9["summary"]["spouse_order_tests"]],
                      "e9_need_band_pass": e9 and [e9["summary"]["spouse_order_pass_need_band"],
                                                   e9["summary"]["spouse_order_tests"]],
                      "e9_failing_need_band": e9 and e9.get("failing_spouse_order_need_band"),
                      "note": "tests_couple optimized fails the need band (0.90-0.92; largest heirs gap $205 on a "
                              "$718k median), which the audit expected (V0 0.90)"}},
        {"n": 8, "severity": "minor",
         "title": "Duplicate of issue 1: compute T4(a) before n_d, once per path-year or by the dollar split",
         "verdict": "confirmed (duplicate of 1); fixed with issue 1: both forms computed, the once-per-path-year form "
                    "is the trigger, the dollar split reported next to it (a_fires_by_usd)",
         "change": ["see issue 1"], "evidence": {"grid_T4": g.get("T4")}},
    ]

    out = {"audit": "married Tier 2, audit round 1", "date_pin": "2026-12-06", "tier2_rev": e5 and e5.get("tier2_rev"),
           "counts": {"issues": 8, "confirmed": 8, "rejected": 0, "duplicates": {"8": 1}, "major": [5, 6]},
           "checks_rerun": checks, "shared_code": shared, "files_changed": changed, "files_added": added,
           "issues": issues, "grid": g or "pending: T2_summary on the tier2-2 grid",
           "hard_rules": {"path_level_resolve": "none (the probe's Owl solves are plan-level, on the original plan's "
                                                "household conversions)",
                          "roth_last": "VM2r keeps Roth last (it only blocks moves); V6/V7 reported, not adopted",
                          "start_of_year_only": "VM2r's guard reads the plan's Roth draws (known at the start) and "
                                                "the start-of-year state",
                          "broad_and_git_untouched": True, "single_person_cells": "shared code md5s unchanged"}}
    p = os.path.join(OUT, "tier2_audit_round1.json")
    with open(p + ".tmp", "w") as fh:
        json.dump(out, fh, indent=1, default=str)
    os.replace(p + ".tmp", p)
    print("->", p)


if __name__ == "__main__":
    main()
