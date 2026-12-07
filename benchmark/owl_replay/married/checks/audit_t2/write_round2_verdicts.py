"""Tier 2 audit round 2: the verdicts file checks/out/tier2_audit_round2.json, built from the re-run split probe
(checks/out/e9_split_probe.json, round 2), the auditor's small-move probe (round2/small_move_probe.json), the round-1
probe output kept in pre_round2/, the Tier 2 summary (analysis_t2/tables/T2_summary.json and T2_adoption.csv), the
truth files and the truth drivers' log. Reads only; re-run it after any of those changes.
"""

import csv
import glob
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
M = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(M, "checks", "out")
PRE = os.path.join(HERE, "pre_round2")
sys.path.insert(0, os.path.join(M, "run"))
import grid_tier2 as gt  # noqa: E402  (no Owl import)

COUPLES = gt.TIER2_CASES
SCEN10 = gt.SCEN10


def load(*p):
    f = os.path.join(*p) if os.path.isabs(p[0]) else os.path.join(M, *p)
    if not os.path.exists(f):
        return None
    with open(f) as fh:
        return json.load(fh)


def md5(p):
    with open(os.path.join(M, p), "rb") as fh:
        return hashlib.md5(fh.read()).hexdigest()


def r(x, n=2):
    return None if x is None else round(float(x), n)


SHARED = ["rules/replay_base.py", "rules/rules.py", "rules/cases.py", "rules/run_cell.py", "rules/truth_cell.py",
          "run/grid.py", "run/grid_married.py"]
TIER2_CODE = ["rules/rules2.py", "rules/cases2.py", "run/grid_tier2.py", "run/replay_tier2.py"]
CHANGED = {
    "checks/e9_split_probe.py": "steps 0.25 and 0.1 and a gap-sized step (and a tenth of it when outside the gap); "
                                "every Tier 2 variant replayed on the original and on each alternative within the gap, "
                                "with sustainable spending on failing paths and rule failures at 0.1% against the "
                                "couple's optimized base F03 truth; paired effects of every variant by split; "
                                "the 'split_determined' label replaced by no_alternative_within_gap_at_steps_tried; "
                                "control's paired-effect change reported; replays in a fork pool of 4 under the lock; "
                                "solves and replays saved to e9_split_probe_raw.pkl (--from-raw redoes the comparisons "
                                "without the lock)",
    "analysis_t2/t2_summary.py": "adoption: trigger_fired is the trigger alone, gate_passed separate on VM2/VM2r/VM3 "
                                 "(adopt = trigger AND gate AND items; adopt_blocked_by_gate); retainer and 'rule "
                                 "funds, Owl fails' next to each adoption row on the variant's own cells and the "
                                 "adoption frame's paths for both the variant and V0 (retainer_matched); "
                                 "heirs_split_reading, vm2_vm3_gate and item4_split_sensitivity; two analysis choices "
                                 "named (vm2_vm3_gate, split_probe_heirs)",
    "run/truth_tier2.py": "the CPU lock held across cells for up to --lock-batch seconds (truth_phase.LockBatch, default "
                          "300 here); each cell's file re-checked once the lock is held",
    "checks/audit_t2/write_round1_verdicts.py": "issue 6's finding composed from the round-2 probe output (the round-1 "
                                                "claims replaced, the re-solve-noise argument dropped); verdict and "
                                                "change list extended; gate_passed and heirs_split_reading in the "
                                                "evidence; issue 4's verdict reads 'fixed, pending term 1' until the "
                                                "12 couple 'today' cells exist",
    "design.md": "Tier 2 audit round 1 'Results' bullet rewritten; Tier 2 audit round 2 section added",
}
ADDED = ["run/run_tier2_truth.sh", "checks/audit_t2/round2_fix/run_probe.sh",
         "checks/audit_t2/round2_fix/dev_probe_harness.py", "checks/audit_t2/write_round2_verdicts.py",
         "checks/out/e9_split_probe_raw.pkl"]


def truth_status():
    out = {}
    for cfg, scen in (("F03", SCEN10), ("today", ("base",))):
        found = [(c, p, s) for c in COUPLES for p in ("optimized", "base") for s in scen
                 if os.path.exists(os.path.join(M, "raw", "truth", c, f"{p}__{s}__mc100__owl-{cfg}.json"))]
        out[cfg] = {"found": len(found), "expected": len(COUPLES) * 2 * len(scen)}
    tmp = glob.glob(os.path.join(M, "raw", "truth", "*", "*.tmp*"))
    out["tmp_files_left"] = len([t for t in tmp if os.path.basename(os.path.dirname(t)) in COUPLES])
    return out


def lock_log():
    """The truth processes' lock waits and cells from raw/tier2_grid.out: before (per-cell lock) and after the
    restart with lock batches (12:05:46)."""
    f = os.path.join(M, "raw", "tier2_grid.out")
    if not os.path.exists(f):
        return None
    pid_f03_old, rows = "8924", []
    restart = None
    new_pids = set()
    with open(f) as fh:
        for line in fh:
            if "start tier2 truth F03 (lock batches" in line:
                restart = line[:19]
            m = re.match(r"(\S+ \S+) \[(\d+)\] (.*)", line.rstrip())
            if not m:
                continue
            ts, pid, msg = m.groups()
            if "tier2 truth CFG=" in msg and restart and ts >= restart:
                new_pids.add(pid)
            rows.append((ts, pid, msg))

    def stats(pids, since=None):
        waits = [float(re.search(r"waited (\d+)s", msg).group(1)) for ts, p, msg in rows
                 if p in pids and "lock: waited" in msg and (since is None or ts >= since)]
        cells = [ts for ts, p, msg in rows if p in pids and re.search(r"tier2 truth (F03|today) .*: ok", msg)
                 and (since is None or ts >= since)]
        return {"lock_waits_logged": len(waits), "lock_wait_s_total": sum(waits),
                "lock_wait_s_max": max(waits) if waits else 0, "cells_done": len(cells),
                "first_cell": cells[0] if cells else None, "last_cell": cells[-1] if cells else None}

    return {"per_cell_lock_F03_pid_8924": stats({pid_f03_old}), "restart_at": restart,
            "lock_batch_300s_since_restart": stats(new_pids, restart), "pids_since_restart": sorted(new_pids)}


def adoption_rows():
    f = os.path.join(M, "analysis_t2", "tables", "T2_adoption.csv")
    if not os.path.exists(f):
        return None
    keep = ("variant", "band", "trigger_fired", "gate_passed", "adopt", "adopt_blocked_by_gate", "retainer_cells",
            "retainer_plans", "retainer_breach_paths_var", "retainer_breach_paths_V0", "retainer_breach_usd_var",
            "retainer_breach_usd_V0", "rule_funds_paths", "rule_funds_owl_fails_0.1%_var",
            "rule_funds_owl_fails_0.1%_V0")
    with open(f) as fh:
        return [{k: row.get(k) for k in keep if k in row} for row in csv.DictReader(fh)
                if row["variant"] in ("VM2", "VM2r", "VM3", "VM4")]


def main():
    sp = load("checks", "out", "e9_split_probe.json")
    sp1 = load(os.path.join(PRE, "e9_split_probe_round1.json"))
    smp = load("checks", "audit_t2", "round2", "small_move_probe.json")
    t2 = load("analysis_t2", "tables", "T2_summary.json")
    tp = load("checks", "audit_t2", "round2", "tables_partial", "T2_summary.json")
    round2 = bool(sp and sp.get("probe_rev") == "round2")
    S = sp["summary"] if round2 else {}
    C = sp["couples"] if round2 else {}

    # ---- issue 1: the probe's alternatives, by couple
    by_couple = {}
    for c, row in C.items():
        alts = row["alternatives"]
        by_couple[c] = {
            "steps": {t: {"frac": r(a.get("frac"), 5), "objective_rel_diff_pct": r(100 * a["objective_rel_diff"], 4)
                          if "objective_rel_diff" in a else None, "within_gap": a.get("within_gap"),
                          "V0_agree_rel_band": r((a.get("agreement") or {}).get("V0", {}).get(
                              "agree_share_heirs_rel_band")),
                          "V0_heirs_max_rel_pct": r(100 * (a.get("agreement") or {}).get("V0", {}).get(
                              "heirs_max_rel_diff", float("nan")), 2) if a.get("agreement") else None,
                          "V0_heirs_max_abs_usd": r((a.get("agreement") or {}).get("V0", {}).get("heirs_max_abs_diff"),
                                                    0),
                          "success_disagree_all_variants": (sum(g["success_disagree"] for g in a["agreement"].values())
                                                            if a.get("agreement") else None),
                          "pass": a.get("pass")}
                      for t, a in alts.items()},
            "alternatives_within_gap": row["alternatives_within_gap"], "pass": row["pass"],
            "gap_sized_step": row.get("gap_sized_step"),
            "VM2_VM3_minus_V0_median_heirs_by_split": {
                v: dict(zip(row["effect_by_split"][v]["splits"],
                            [r(x, 0) for x in row["effect_by_split"][v]["minus_V0_median_heirs"]]))
                for v in ("VM2", "VM2r", "VM3")},
            "rule_failures_0_1pct_by_split": {
                v: row["effect_by_split"][v]["rule_failures_0_1pct"] for v in ("VM1", "VM4", "VM5", "VS1", "VM2",
                                                                                 "VM3")},
            "V0_rule_failures_0_1pct_original": row["effects_all_original"]["V0"].get("rule_failures_0_1pct"),
            "truth_optimized_base_f03": row.get("truth_optimized_base_f03")}
    other_vars = ("V1", "V2", "V3", "V4", "V5", "V6", "V7", "VM1", "VM4", "VM5", "VS1")
    other_effects = {}
    for v in other_vars:
        rng = [C[c]["effect_by_split"][v]["minus_V0_median_heirs_range"] for c in C
               if C[c]["effect_by_split"][v]["minus_V0_median_heirs_range"] is not None]
        i4 = [C[c]["effect_by_split"][v]["item4_pct_range"] for c in C
              if C[c]["effect_by_split"][v]["item4_pct_range"] is not None]
        other_effects[v] = {"median_heirs_effect_range_max_usd": r(max(rng), 0) if rng else None,
                            "item4_pct_range_max": r(max(i4), 3) if i4 else None,
                            "sign_change_couples": S.get("median_heirs_effect_sign_change_couples", {}).get(v),
                            "agree_min_within_gap": r(S.get("agree_share_heirs_rel_band_min_within_gap", {}).get(v))}

    hr = (t2 or {}).get("heirs_split_reading") or {}
    gate = (t2 or {}).get("vm2_vm3_gate") or {}
    A = (t2 or {}).get("adoption", {})
    ts = truth_status()
    bm = (t2 or {}).get("b_m_terms") or {}
    term1 = bm.get("term1_cells", 0)

    issues = [
        {"n": 1, "severity": "major",
         "title": "The split probe's 'split determined' label came from the step sizes tried (50% and 100%), not from "
                  "Owl's optimum; with smaller moves it fails on 5 of 6 couples, not 1 of 6",
         "verdict": ("confirmed; fixed" if round2 else "confirmed; fix pending the probe re-run"),
         "verified": ["checks/e9_split_probe.py (round 1) tried only move_all and move_half; its cost was roughly "
                      "linear (modest_couple 0.20%/0.43%, age_gap_couple 0.15%/0.29%, big_ira_couple 0.07%/0.14% for "
                      "half/all), so smaller steps had to land inside the 0.1% gap",
                      "the auditor's re-run (round2/small_move_probe.json) and this round's probe agree"],
         "change": ["checks/e9_split_probe.py: steps 1, 0.5, 0.25, 0.1 and a gap-sized step (half the gap, linear in "
                    "the smallest step's cost; a tenth of it when still outside); every Tier 2 variant replayed on "
                    "the alternatives within the gap; the probe reported as failing on every couple with an "
                    "alternative within the gap whose replays disagree; 'no_alternative_within_gap_at_steps_tried' "
                    "replaces the 'split_determined' label",
                    "issue 6's finding rewritten (write_round1_verdicts.py -> tier2_audit_round1.json; design.md)",
                    "fix 4 (both parts): the 'conditional on Owl's split' caveat now covers heirs-level Tier 2 figures "
                    "of every variant (T2_summary heirs_split_reading; item4_split_sensitivity on every adoption "
                    "row), and V1-V7, VM1, VM4, VM5, VS1 (and VM2, VM2r, VM3) were replayed on every alternative "
                    "within the gap to measure it"],
         "result": ({"probe_ok": sp["ok"], "pass": f"{S['pass']} of {S['couples']}",
                     "couples_failing": S["couples_failing"],
                     "couples_with_alternative_within_gap": S["couples_with_alternative_within_gap"],
                     "couples_no_alternative_within_gap_at_steps_tried":
                         S["couples_no_alternative_within_gap_at_steps_tried"],
                     "alternatives_within_gap": S["alternatives_tested"],
                     "success_disagree_within_gap_all_variants": S["success_disagree_within_gap_all_variants"],
                     "V0_agree_share_heirs_rel_band_within_gap": S["V0_agree_share_heirs_rel_band_within_gap"],
                     "V0_heirs_max_rel_diff_within_gap_pct": r(100 * S["V0_heirs_max_rel_diff_within_gap"], 2)
                     if S.get("V0_heirs_max_rel_diff_within_gap") is not None else None,
                     "V0_heirs_max_abs_diff_within_gap_usd": r(S.get("V0_heirs_max_abs_diff_within_gap"), 0),
                     "median_heirs_effect_sign_change_couples": {v: S["median_heirs_effect_sign_change_couples"][v]
                                                                 for v in ("VM2", "VM2r", "VM3")},
                     "rule_failures_0_1pct_same_every_split": S["rule_failures_0_1pct_same_every_split"],
                     "couples_with_truth_for_rule_failures": S.get("couples_with_truth"),
                     "other_variants_split_dependence": other_effects,
                     "heirs_split_reading": hr.get("reading"),
                     "finding": "see tier2_audit_round1.json issue 6 'finding' (composed from this probe output)"}
                    if round2 else "pending"),
         "evidence": {"by_couple": by_couple,
                      "auditor_small_move_probe": smp and {
                          c: {f: {"obj_pct": r(100 * a["objective_rel_diff"], 4), "within": a["within_gap"],
                                  "V0_agree": r(a["agreement"]["V0"]["agree_share_heirs_rel_band"])}
                              for f, a in row["alternatives"].items() if "agreement" in a}
                          for c, row in smp["couples"].items()},
                      "round1_probe_summary": sp1 and sp1["summary"],
                      "files": ["checks/out/e9_split_probe.json", "checks/out/e9_split_probe_raw.pkl",
                                "checks/audit_t2/round2/small_move_probe.json",
                                "checks/audit_t2/pre_round2/e9_split_probe_round1.json"]}},
        {"n": 2, "severity": "minor",
         "title": "The control re-solve cannot size the variant effects: it moves V0 and the variant together",
         "verdict": "confirmed; fixed (the 'within re-solve noise' argument dropped)",
         "verified": ["round-1 probe output: median heirs of VM2/VM3 minus V0 on the original and on the control are "
                      "equal to within $6 on every couple, while V0's own median heirs move by up to $43 (control) "
                      "and V0's per-path agreement is 0.74 (modest_couple)"],
         "change": ["tier2_audit_round1.json issue 6 finding and design.md: paired effects are stable under Owl's "
                    "re-solve but depend on the per-person split; the 'conditional' reading rests on the split "
                    "alternatives only",
                    "e9_split_probe summary: control_paired_effect_change_max_usd (the largest change of a paired "
                    "median-heirs effect between the original and the control)"],
         "evidence": {"round1_control_vs_original_paired_median_heirs": sp1 and {
             c: {v: [r(row["original"][v]["median_heirs"] - row["original"]["V0"]["median_heirs"], 0),
                     r(row["alternatives"]["control"]["replay"][v]["median_heirs"]
                       - row["alternatives"]["control"]["replay"]["V0"]["median_heirs"], 0)]
                 for v in ("VM2", "VM3")} for c, row in sp1["couples"].items()},
             "round2_control_paired_effect_change_max_usd": S.get("control_paired_effect_change_max_usd"),
             "round2_control_agreement_min_V0": S.get("control_agreement_min_V0")}},
        {"n": 3, "severity": "minor",
         "title": "The gate was folded into the trigger: VM3's trigger_fired read False while T4 fired",
         "verdict": "confirmed; fixed",
         "verified": ["t2_summary.py (before): tr['VM3'] = T4_fires and gate, passed to ga.adoption as trigger, so "
                      "trigger_fired held the gate; the auditor's partial run shows T4_fires true and "
                      "adoption.VM3.trigger_fired false"],
         "change": ["t2_summary.py: trigger_fired is the trigger alone; VM2, VM2r and VM3 rows carry gate_passed and "
                    "adopt_blocked_by_gate; adopt = trigger AND gate AND items 2-6 (ga.adoption's adopt AND gate); "
                    "T2_summary.json vm2_vm3_gate states that VM2/VM2r/VM3 cannot be adopted while the split probe "
                    "fails; ANALYSIS_CHOICES['vm2_vm3_gate']"],
         "evidence": {"auditor_partial_run": tp and {"T4_fires": tp["triggers"]["T4"]["T4_fires"],
                                                     "VM3_trigger_fired": tp["adoption"]["VM3"]["trigger_fired"]},
                      "after": t2 and {"T3_fires": t2["triggers"]["T3"]["T3_fires"],
                                       "T4_fires": t2["triggers"]["T4"]["T4_fires"],
                                       **{v: {k: A.get(v, {}).get(k) for k in ("trigger_fired", "gate_passed",
                                                                               "adopt", "adopt_blocked_by_gate")}
                                          for v in ("VM2", "VM2r", "VM3")}},
                      "vm2_vm3_gate": gate}},
        {"n": 4, "severity": "minor",
         "title": "The adoption rows' V0 retainer comparator covered both plans while VM2, VM2r and VM4 ran on the "
                  "optimized plan only",
         "verdict": "confirmed; fixed",
         "verified": ["t2_summary.py (before): rt = RT[RT.plan == 'both'] for the variant and for V0; the auditor's "
                      "partial run shows V0 on 43 cells (22 optimized, 21 base) next to VM2 on 19 optimized cells"],
         "change": ["t2_summary.py retainer_matched: for each adoption row, the variant's and V0's retainer figures on "
                    "the variant's own (couple, plan, scenario) cells (mc100, the 10 scenarios), and 'rule funds, Owl "
                    "fails' at 0.1% for both on the adoption frame's paths; retainer_cells, retainer_plans and "
                    "rule_funds_paths stated on the row"],
         "evidence": {"adoption_rows": adoption_rows()}},
        {"n": 5, "severity": "minor",
         "title": "The couples' truth was starved by the per-cell lock; b_m term 1 was not measured",
         "verdict": ("confirmed; fixed" if term1 >= 12 else "confirmed; fixed, pending term 1 (the couples' 'today' "
                                                            "cells)" if term1 == 0 else
                     f"confirmed; fixed, term 1 partial ({term1} of 12 'today' cells)"),
         "verified": ["raw/tier2_grid.out: per-cell lock waits of up to 883 s (327-883 s once the replay held the lock in chunks) for 7-13 s cells; F03 at 28/120 when the "
                      "starved process was stopped"],
         "change": ["run/truth_tier2.py: truth_phase.LockBatch, --lock-batch (default 300 s); the output file "
                    "re-checked once the lock is held",
                    "the starved F03 process (pid 8924) stopped while it waited for the lock (no cell open); "
                    "run/run_tier2_truth.sh started (F03 then 'today', lock batches of 300 s, resumable, capped at "
                    "6,900 s); the replay driver's own 'today' step picked up the new default",
                    "then t2_summary.py and write_round1_verdicts.py re-run"],
         "evidence": {"truth_files": ts, "lock_log": lock_log(), "b_m_terms": bm,
                      "t2_status": t2 and t2.get("status")}},
    ]

    shared = {p: md5(p) for p in SHARED}
    r1 = load("checks", "out", "tier2_audit_round1.json") or {}
    r1_shared = {p: v.get("md5") for p, v in (r1.get("shared_code") or {}).items()}
    r1_changed = {f["path"]: f["md5_after"] for f in r1.get("files_changed", [])}
    tier2_code = {p: {"md5": md5(p), "md5_round1": r1_changed.get(p)} for p in TIER2_CODE}
    checks = {
        "E9_split_probe": {"rerun": True, "ok": sp and sp["ok"], "probe_rev": sp and sp.get("probe_rev"),
                           "tier2_rev": sp and sp.get("tier2_rev"), "date_pin": sp and sp.get("date_pin"),
                           "file": "checks/out/e9_split_probe.json"},
        "E5_tier2_E8_E7_E9_spouse_order": {
            "rerun": False,
            "reason": "no rule code changed in round 2: rules2.py and cases2.py have the md5s recorded in round 1 and "
                      "are older than these checks' outputs (E5 11:17, E9 11:23, E8 11:48, E7 12:02; rules2 11:08, "
                      "cases2 11:08); the round-2 changes are a check (the split probe), the analysis script, the "
                      "truth driver's locking and the verdict writers",
            "outputs": {k: {"ok": (load("checks", "out", f) or {}).get("ok"),
                            "tier2_rev": (load("checks", "out", f) or {}).get("tier2_rev")}
                        for k, f in (("E5_tier2", "e5_tier2.json"), ("E8", "e8_tiers.json"), ("E7_tier2",
                                                                                              "e7_tier2.json"),
                                     ("E9_spouse_order", "e9_vcases.json"))},
            "tier2_code_md5": tier2_code},
        "E1_E6": {"rerun": False, "reason": "no shared code changed (md5s equal to round 1's record)",
                  "shared_md5_equal_round1": all(shared[p] == r1_shared.get(p) for p in SHARED)},
    }
    changed = [{"path": p, "md5_before": md5(os.path.relpath(os.path.join(PRE, os.path.basename(p)), M))
                if os.path.exists(os.path.join(PRE, os.path.basename(p))) else None, "md5_after": md5(p), "what": w}
               for p, w in CHANGED.items()]
    added = [{"path": p, "md5": md5(p)} for p in ADDED if os.path.exists(os.path.join(M, p))]
    out = {"audit": "married Tier 2, audit round 2", "date_pin": "2026-12-06", "tier2_rev": sp and sp.get("tier2_rev"),
           "counts": {"issues": 5, "confirmed": 5, "rejected": 0, "major": [1], "minor": [2, 3, 4, 5]},
           "issues": issues, "checks_rerun": checks, "shared_code_md5": shared, "files_changed": changed,
           "files_added": added,
           "readings": {"heirs_split_reading": hr, "vm2_vm3_gate": gate,
                        "vm2_vm3_reading": (t2 or {}).get("vm2_vm3_reading")},
           "hard_rules": {"path_level_resolve": "none: the probe's Owl solves are plan-level (the deterministic plan "
                                                "re-solved with per-person conversions pinned); the truth cells are "
                                                "the yardstick only",
                          "roth_last": "no adoptable variant changed; V6/V7 reported, not adopted",
                          "start_of_year_only": "no rule changed",
                          "broad_and_git_untouched": True,
                          "finished_cells": "no replay or pilot cell changed; truth cells only added",
                          "single_person_cells": "shared code md5s unchanged; E1/E6 not needed",
                          "lock_and_date_pin": "every Owl solve and replay batch of this round under perf/cpu.lock; "
                                               "date pinned to 2026-12-06"}}
    p = os.path.join(OUT, "tier2_audit_round2.json")
    with open(p + ".tmp", "w") as fh:
        json.dump(out, fh, indent=1, default=str)
    os.replace(p + ".tmp", p)
    print("->", p)


if __name__ == "__main__":
    main()
