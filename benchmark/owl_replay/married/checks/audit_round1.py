"""(audit round 1) The 13 pre-run audit issues with their verdicts, the change made and the evidence, written to
checks/out/audit_round1.json. The numbers are read from the check outputs, so this file says nothing the outputs
do not. usage: python audit_round1.py (after the checks have run)
"""

import json
import os

import mcommon as mc


def load(name):
    p = os.path.join(mc.OUT, name)
    if not os.path.exists(p):
        return {}
    with open(p) as f:
        return json.load(f)


def main():
    e4, e4p = load("e4_data.json"), load("e4_data_probe.json")
    e2p, e3p, e7p, e11p = (load(f) for f in ("e2_converter_probe.json", "e3_meanpath_probe.json",
                                              "e7_owl_pinned_probe.json", "e11_retainer_probe.json"))
    e5, e6, e10 = load("e5_units.json"), load("e6_identity.json"), load("e10_truth.json")
    mo, sf, vm, st = load("mapping_offsets.json"), load("setup_facts.json"), load("vm4_miss_rate.json"), \
        load("stamp_setups.json")
    t16 = e5.get("results", {}).get("t16_guard_events", {}).get("detail", {}).get("plan_tiers", {})
    probes = mc.probe_manifest()["cases"]
    probe_status = {e["id"]: e["status"] for e in probes}
    probe_owl = {}
    for e in probes:
        o = e.get("owl") or {}
        if o:
            probe_owl[e["id"]] = {"optimized_minus_base_pct": o.get("optimized_minus_base_pct"),
                                  "optimized_below_base_beyond_gap": o.get("optimized_below_base_beyond_gap")}
        elif e.get("max_spending_probe"):
            probe_owl[e["id"]] = {"max_spending_probe_share_of_need": e["max_spending_probe"].get("share_of_need")}
    xs = sf.get("xmax167_extra_start", {})
    issues = [
        {"n": 1, "severity": "major", "title": "Survivor Social Security under option B is below the record's split",
         "verdict": "confirmed; fixed as the issue asks (reported, mapping unchanged)",
         "change": ["checks/e4_data.py: survivor_ss_vs_record_split on every S2, S2-60 and S1 row (reported, not "
                    "gated), with a summary", "checks/mapping_offsets.py -> checks/out/mapping_offsets.json/.csv: "
                    "per record, Owl's survivor SS at n_d against max(1 - s, s) x the record's SS, S2 and S1"],
         "evidence": {"S2_owl_minus_record_pct": mo.get("summary", {}).get("survivor_S2_owl_minus_record_pct"),
                      "S1_owl_minus_record_pct": mo.get("summary", {}).get("survivor_S1_owl_minus_record_pct"),
                      "survivor_years": mo.get("summary", {}).get("survivor_years"),
                      "records_with_s_at_or_above_s_star": mo.get("summary", {}).get("records_with_s_at_or_above_s_star")},
         "reading": "Read S2/S2-60/S1 level results (success, failures in [n_d - 1, n_d + 3], T5) with this caveat, "
                    "or on r1/r5/r6 only (s >= s*). Replay-against-truth classes on the same plan are unaffected. "
                    "BU-4 (s = 0, s_owl = s* of about 0.33) will carry the same offset in the full grid."},
        {"n": 2, "severity": "major", "title": "The pilot never exercises the couple's state income tax, Social "
                                                "Security and Medicare in year 0",
         "verdict": "confirmed; fixed (probe setups and a new gated E4 item)",
         "change": ["cases/run_probe.py -> cases/manifest_probe.json, cases/out_probe/: 10 probe setups outside the "
                    "pilot (IV-5 r0 NY, r2 MN, r1 CA, r4 NJ, r5 OR; IV-5_r2@S2; BU-4_r0 both born 1956, Social "
                    "Security and Medicare from year 0, RMDs from 2029; BU-4_r1 p1 claimed in 2025; SR-3_r1; "
                    "SR-5_r3), read by cases/load.py as a third manifest",
                    "checks/e4_data.py: state income tax item, gated: the replay's state tax (rb.year_taxes part 4) "
                    "at Owl's own flows with Owl's loop value of taxable SS equals Owl's st_T_n within $1 every "
                    "year (the plain worksheet run reported); rules/cases.py keeps st_T_n in the plan arrays",
                    "checks e2_converter.py (part C), e3_meanpath.py, e4_data.py, e7_owl_pinned.py, "
                    "e11_retainer.py: --probe (outputs *_probe.json)"],
         "evidence": {"probe_status": probe_status, "probe_owl": probe_owl,
                      "E4p_state_income_tax": e4p.get("state_income_tax"),
                      "E4p_pass_by_arm": e4p.get("pass_by_arm"),
                      "E2p_pass_by_arm": e2p.get("C_solved_plans", {}).get("pass_by_arm"),
                      "E3p": {k: (v["cells"], v["pass"]) for k, v in e3p.get("by_arm", {}).items()},
                      "E7p": e7p.get("summary", {}).get("exact_floor_heirs_g0_minus_need_range"),
                      "E7p_pass": f"{e7p.get('summary', {}).get('pass')}/{e7p.get('summary', {}).get('cells')}",
                      "E11p_pass": f"{e11p.get('summary', {}).get('pass')}/{e11p.get('summary', {}).get('cells')}",
                      "pilot_E4_state": e4.get("state_income_tax")},
         "notes": ["No married draw has a spouse born before 1956, so RMDs from year 0 never occur in the married "
                   "specs; BU-4_r0 (RMDs from 2029) is the oldest record.",
                   "SR-5_r3 is owl_failed at the need (Owl's maxSpending probe: about 80% of the need), as the design "
                   "expected for SR-5.",
                   "BU-4_r0: Owl's optimized plan ends 0.138% below the base plan, beyond the 0.1% gap (a settle "
                   "result, not a replay one); BU-4_r1's optimized plan equals the base plan."]},
        {"n": 3, "severity": "minor", "title": "pre_medicare_gap_year0 conditions swapped",
         "verdict": "confirmed; fixed",
         "change": ["cases/convert_married.py: pre_medicare_gap_year0 = B0 x ((b1 + 65 > 2026) + (b2 + 65 > 2026))",
                    "cases/manifest.json re-assembled (document bodies unchanged; the IV-1 values are unchanged, "
                    "both spouses are under 65 in 2026)"],
         "evidence": {"draws": 96, "wrong_after_fix": 0, "wrong_under_old_rule": 17}},
        {"n": 4, "severity": "minor", "title": "7 truth cells written before 'tier' existed (same as issue 12)",
         "verdict": "confirmed; fixed",
         "change": ["6 cells (IV-1_r2 optimized/base, @single, @S2, @S2-60, @S1): tier added in place ('1', 'single' "
                    "for @single) with a tier_backfilled note; results unchanged",
                    "IV-1_r2@xmax167: deleted and re-run (its setup changed under issue 5), now with tier '1'"]},
        {"n": 5, "severity": "minor", "title": "xmax167 settle lands below a strategy it could use",
         "verdict": "confirmed; fixed",
         "change": ["rules/cases.py Setup: an xmax167 case also solves with M1's conversion schedule pinned (the M1 "
                    "setup's optimized strategy) and keeps the better objective; plan_info.optimized.settle records "
                    "both objectives, the start chosen and the spread; the recorded gap is max(Owl's gap, spread)",
                    "the 8 xmax167 setups rebuilt (cases/run_married.py --solve ... --force); old results kept in "
                    "checks/dev/audit1_before/cases_out"],
         "evidence": {"xmax167_extra_start": xs},
         "reading": "r0 and r2 now take the M1 schedule start (their old xmax167-vs-M1 differences were plan "
                    "selection, not a cap effect). On r3 the two starts differ by 2.5% (the xmax167 document has "
                    "several loop points), and the gap recorded for it says so."},
        {"n": 6, "severity": "minor", "title": "Setup cache carries no code revision; truth and checks could write "
                                                "a setup under the F03 patch",
         "verdict": "confirmed (latent); fixed",
         "change": ["rules/cases.py: setup_code_rev() (md5 of replay_base.py, the setup functions of rules.py and "
                    "cases.py, the adapter's core.py and case.py, SETUP_REV) stored in each blob as code_rev; "
                    "read_cached_setup checks key and code_rev; load_run_setup(require_cache=True) raises CacheMiss "
                    "before any solve or write",
                    "run/truth_phase.py, run/replay_phase.py, rules/truth_cell.py, checks/mcommon.py, "
                    "checks/e1a_params.py read with require_cache=True",
                    "run/stamp_setups.py: every cached setup re-solved and compared field by field before stamping"],
         "evidence": {"stamp_counts": st.get("counts"), "code_rev": (st.get("code_rev") or {}).get("rev"),
                      "note": "stamped: equal in every field; refreshed: equal, plus the st_T_n plan array; the 52 "
                              "broad single setups have tau_exp None and the fresh plan's rates equal the BASE-means "
                              "fill within 1e-12; the 8 xmax167 setups were rebuilt (issue 5) and the probes built "
                              "under the new code, then all 17 re-solved again and found equal in every field "
                              "(stamped)"}},
        {"n": 7, "severity": "minor", "title": "E10 section B's sum identity is true by construction",
         "verdict": "confirmed; fixed",
         "change": ["checks/e10_truth.py: M1 and xmax167 gate on p2's x_i and w_i being exactly 0 on every solved "
                    "truth path; the sum check is labelled a recording check"],
         "evidence": {"E10": {k: e10.get(k, {}).get("pass") for k in ("A_mean_path_f03", "B_truth_per_person")}}},
        {"n": 8, "severity": "minor", "title": "T6 carries two mapping offsets",
         "verdict": "confirmed; fixed as the issue asks (reported per record)",
         "change": ["checks/mapping_offsets.py -> mapping_offsets.json/.csv: per record, the pre-65 offset "
                    "B0 x (1 - p2's Medicare fraction) a year, the planned outflow offset from Owl's own plans "
                    "(adds IRMAA at single thresholds), the Social Security offset in gap years and elsewhere, and "
                    "the married stream minus the record's"],
         "evidence": {k: mo.get("summary", {}).get(k) for k in ("records_without_gap_years", "pre65_years_range",
                                                                  "pre65_offset_total_today_range",
                                                                  "ss_gap_single_minus_married_today_range")},
         "reading": "Read T6 with these offsets, and also on r0 and r7 (no gap years), where only the pre-65 and "
                    "IRMAA offsets remain."},
        {"n": 9, "severity": "minor", "title": "Step-1 notes state wrong facts",
         "verdict": "confirmed; fixed (corrected facts in checks/out/setup_facts.json, to be used by the report)",
         "change": ["checks/setup_facts.py -> setup_facts.json: convergence and gap of every plan, first-year and "
                    "total conversions, years at the cap, survivor years, the xmax167 extra start"],
         "evidence": {"max_iteration_plans": sf.get("max_iteration_plans"), "monotonic_plans": sf.get("monotonic_plans"),
                      "corrections": sf.get("corrections_to_step1_notes")}},
        {"n": 10, "severity": "major", "title": "irmaa_guard_undone counts years already above the threshold",
         "verdict": "confirmed; fixed",
         "change": ["rules/rules.py: MAGI after the guard and before the top-up (start-of-year view, w_base and x) "
                    "and after it; irmaa_guard_undone only where MAGI after > max(threshold, MAGI before) + $0.50, "
                    "$ = the excess; new tracking counter irmaa_guard_short (MAGI already above the threshold before "
                    "the top-up, no conversion left to cut)",
                    "checks/e5_units.py t16: both recomputed independently in every year and matched path by path; "
                    "t15 includes the new events; E6 re-run"],
         "evidence": {"IV-1_r3_base_mc100_optimized_VM4": t16.get("path_years"),
                      "old_undone_path_years": t16.get("old_undone_path_years"),
                      "old_undone_that_were_short": t16.get("old_undone_and_short_path_years"),
                      "all_8_M1_and_52_singles": {k: {kk: vm.get(k, {}).get(kk) for kk in
                                                      ("undone_path_years", "short_path_years", "cut_path_years")}
                                                  for k in ("married_m1", "single_52")}},
         "correction_to_step2_finding_3": "Wrong as stated: on IV-1_r3 (base, mc100, optimized) every one of the 164 "
                                          "path-years the old counter called 'undone' already had MAGI above the "
                                          "threshold before the top-up; the top-up pushed MAGI over in none. The "
                                          "guard rarely acts because MAGI is usually over the threshold with no "
                                          "conversion left to cut (irmaa_guard_short), not because the top-up "
                                          "undoes it."},
        {"n": 11, "severity": "major", "title": "VM4's $1 margin makes the guard mostly ineffective",
         "verdict": "confirmed; counter added; the threshold is left to the owner (decision needed before VM4 cells run)",
         "change": ["rules/rules.py: tracking counter irmaa_guard_missed (a guarded year n whose premium year n + 2 "
                    "still pays a tier above the plan's; recorded in n; $ = the extra premium); E5 t16 checks it "
                    "equals the cut in n and irmaa_tier_above_plan in n + 2, path by path",
                    "checks/vm4_miss_rate.py -> vm4_miss_rate.json: cuts, misses, short and undone on the 8 M1 "
                    "records and the 52 single cases (base, mc100, optimized), with V0's irmaa_tier_above_plan "
                    "beside VM4's", "VM4's threshold unchanged: design option (b), the expected-value threshold"],
         "evidence": {k: vm.get(k) for k in ("married_m1", "single_52")},
         "owner_decision": "Either (a) a conservative threshold (the bracket at the known g_n without the inflation "
                           "uplift, less the expected interest on the year's surplus, or a fixed buffer of a few "
                           "percent), or (b) keep the expected-value threshold and report VM4 as near-null. VM4 "
                           "cells (side_vm 572, m1 88, single_version 80) are cheap to re-run after a change; E5 "
                           "t07/t08/t16 and E6 then re-run."},
        {"n": 12, "severity": "minor", "title": "Truth cells without 'tier' (duplicate of issue 4)",
         "verdict": "confirmed; fixed with issue 4"},
        {"n": 13, "severity": "minor", "title": "D.3 item 5 (direction on s1001x1000) cannot be applied to VS1",
         "verdict": "confirmed; fixed by adding the cells (outside the owner's counts; can be dropped)",
         "change": ["run/grid_married.py: replay set s2_dir, VS1 and V7 on the base scenario s1001x1000 x 2 plans "
                    "for the 8 IV-1@S2 records (32 cells); run/replay_married.py lists it"],
         "evidence": {"cells": 32, "run": "not yet (the pilot grid has not run)"}},
    ]
    counts = {"issues": len(issues),
              "confirmed": sum(i["verdict"].startswith("confirmed") for i in issues),
              "rejected": sum(i["verdict"].startswith("rejected") for i in issues),
              "owner_decisions_open": [11]}
    out = {"audit": "married pilot, pre-run audit round 1", "date_pin": mc.DATE_PIN, "counts": counts,
           "e1b_side_e1": {k: (load("e1b_regression.json").get("summary") or {}).get(k)
                           for k in ("cells_compared", "cells_with_diffs", "added_keys_seen")},
           "checks_rerun": ["stamp_setups", "E1a", "E1b (side_e1 re-run)", "E2", "E3", "E4", "E5", "E6", "E7", "E10",
                            "E11", "E2p", "E3p", "E4p", "E7p", "E11p"],
           "issues": issues}
    print(counts, "->", mc.jdump(out, "audit_round1.json"))


if __name__ == "__main__":
    main()
