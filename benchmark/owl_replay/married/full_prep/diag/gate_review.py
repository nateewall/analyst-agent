"""(full grid) Gather the preparation checks' results and the diagnosis of every failing gate into
checks/out/full_gate_review.json. Reads the full_*.json outputs and the diagnostics; no solve."""
import json
import sys
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married/checks")
import mcommon as mc  # noqa: E402

J = lambda n: json.load(open(f"{mc.OUT}/{n}.json"))  # noqa: E731
fe, e2, e3, e4, st, e10, e7, e7r = (J(n) for n in ("full_feasibility", "full_e2_converter", "full_e3_meanpath",
                                                    "full_e4_data", "full_state_tax", "full_e10_truth",
                                                    "full_e7_owl_pinned", "full_e7_relaxed_diag"))
bonus = json.load(open(f"{mc.MARRIED}/full_prep/diag/bonus_scan.json"))
conv = {r["id"] + " " + w: r["plans"][w]["convergence"] for r in fe["rows"] if r["status"] == "ok" for w in r["plans"]}
e4_fail = [f"{r['case']} {r['plan']}" for r in e4["rows"] if not r.get("pass", True)]
out = {
    "check": "full grid: gate review of the preparation checks", "date_pin": mc.DATE_PIN,
    "verdict": "strict gates fail on E3 (2 cells), E4 (4 plans) and E7 (15 cells); every failure is on Owl's side "
               "(its accepted loop iterate is off its own exact formulas) or in E7's harness tolerances (a 0.1% "
               "bequest floor and cent-exact pins); none points at the replay",
    "gates": {
        "feasibility": {"ok": fe["ok"], "totals_by_arm": fe["totals_by_arm"], "crashed": fe["crashed"],
                        "stamp_bad": fe["stamp"]["cache_key_or_code_rev_not_current"]},
        "E2": {"pass": e2["pass"], "solved_plans": e2["C_solved_plans"]["plans_checked"]},
        "E4": {"pass": e4["pass"], "pass_by_arm": e4["pass_by_arm"], "failing": e4_fail,
               "failing_convergence": {k: conv.get(k) for k in e4_fail},
               "state_income_tax": e4["state_income_tax"],
               "mechanism": "Medicare only (the state item passes 512/512). (a) Owl's stored M_n is not the IRMAA "
                            "tier of its own MAGI two years back (MAGI $18k-$71k from the nearest threshold; the "
                            "replay's formula gives the same premium as the tier at Owl's MAGI): Owl's loop residual. "
                            "(b) On the mean path the replay's MAGI is $29k-$41k higher, following Owl's taxable-SS "
                            "(Psi) residuals of up to $42,812 in these plans (iteration-limit plans); under owl_loop "
                            "E3 passes on all four. Owl's Medicare is never substituted (it is reported)."},
        "state_tax_mean_path": {"ok": st["ok"], "plans": st["summary"]["plans_with_state_tax"],
                                "plans_with_owl_state_tax": e4["state_income_tax"]["plans_with_owl_state_tax"],
                                "owl_loop_max_abs_year_diff": st["summary"]["owl_loop_max_abs_year_diff_all"],
                                "owl_loop_lifetime_diff_pct_range": st["summary"]["owl_loop_lifetime_diff_pct_range"],
                                "plain_max_abs_year_diff": st["summary"]["plain_max_abs_year_diff_all"],
                                "fidelity_max_abs": st["summary"]["fidelity_max_abs_all"],
                                "note": "every ok plan has a state row; Owl's state tax is non-zero on 72 plans (IV-5: "
                                        "NY, MN, CA, NJ, OR); SR-5 has no ok setup, so no SR-5 plan is checked"},
        "E3": {"ok": e3["ok"], "by_arm": {k: f"{v['pass']}/{v['cells']}" for k, v in e3["by_arm"].items()},
               "failing": e3["failing"], "failing_convergence": {k: conv.get(k) for k in e3["failing"]},
               "mechanism": "the senior bonus, which owl_loop does not substitute. In year 1 the deduction Owl's LP "
                            "used (e_n) is $427.34 off the exact deduction at Owl's own accepted MAGI (the bonus "
                            "phases out above $150,000 joint MAGI): S2 base e_n 48,494.00 against 48,066.66 at MAGI "
                            "153,561 (federal +$94.01 = 427.34 x 22%; year 2 +$1.86 = 8.45 x 22%); S2-60 base e_n "
                            "48,066.66 against 48,494.00 at MAGI 127,361 (-$51.28 = 427.34 x 12%; year 2 -$4.88 = "
                            "40.72 x 12%). Compounded to n_d these give the n_d balance errors -0.0247% and "
                            "+0.0144% (bar 0.01%); every other bar is met on both cells.",
               "senior_bonus_residual_scan": {"plans": bonus["plans"], "plans_with_e_n_residual_over_1usd":
                                              bonus["with_residual"],
                                              "largest": sorted(({"plan": f"{r['case']} {r['plan']}",
                                                                  "max_abs": r["max_abs"]} for r in bonus["rows"]),
                                                                key=lambda x: -x["max_abs"])[:4]},
               "psi_trace": {k: e3["psi_trace"][k] for k in ("cells_with_loop_residual", "residual_years_by_kind")}},
        "E10_section_A": {"pass": e10["A_mean_path_f03"]["pass"], "plans": e10["A_mean_path_f03"]["plans"],
                          "funded": e10["A_mean_path_f03"]["funded"],
                          "min_spending_minus_need": e10["A_mean_path_f03"]["min_spending_minus_need"],
                          "heirs_minus_plan_pct_min_max": e10["A_mean_path_f03"]["heirs_minus_plan_pct_min_max"],
                          "section_B": ({"pass": e10["B_truth_per_person"]["pass"],
                                         "cells": e10["B_truth_per_person"]["cells"],
                                         "pass_cells": e10["B_truth_per_person"]["pass_cells"],
                                         "scope": e10["B_truth_per_person"]["scope"],
                                         "gates": e10["B_truth_per_person"]["gates"],
                                         "by_set": {k: f"{v['pass_cells']}/{v['cells']}" for k, v in
                                                    e10["B_truth_per_person"]["sets"].items()},
                                         "worst": {k: v["worst"] for k, v in e10["B_truth_per_person"]["sets"].items()}}
                                        if "sets" in e10.get("B_truth_per_person", {}) else
                                        "not run: it needs the full grid's truth cells")},
        "E7": {"ok": e7["ok"], "cells": e7["summary"]["cells"], "pass": e7["summary"]["pass"],
               "pass_by_spec_arm": e7.get("pass_by_spec_arm"), "failing": e7["failing"],
               "mechanism": {"M1 base, 3 cells (IV-2_r1, IV-3_r6, BR-7_r4)": "the 99.9% bequest floor: these plans "
                             "leave $2.4M-$2.6M to heirs, and Owl moves the 0.1% floor slack into spending (+$46.73 to "
                             "+$60.71 a year, heirs exactly at the floor). At a 99.999% floor: +$0.47 to +$0.61.",
                             "S2, 12 cells": "infeasible with exact pins: one of V0's one-holder withdrawals sits "
                             "cents off a hard bound of Owl's per-person LP (a last-year draw equal to the balance, or "
                             "a holder's RMD next to the spouse's $1 pre-tax token). With every pin widened to +-$0.05: "
                             "all 12 solve, first-year spending within +$0.06 to +$11.30 of the need at the 99.9% "
                             "floor and +$0.01 to +$0.21 at 99.999%."},
               "relaxed_diagnostic_within_bar": e7r["within_bar_by_setting"],
               "relaxed_diagnostic_g0_minus_need_range_floor_99999_width_005": [
                   min(r["solves"]["floor 0.99999 width 0.05"]["owl_g0_minus_need"] for r in e7r["rows"]),
                   max(r["solves"]["floor 0.99999 width 0.05"]["owl_g0_minus_need"] for r in e7r["rows"])]},
    },
    "options_for_the_owner": [
        "accept: keep every plan, flag the 6 E3/E4 plans (Owl loop exits: 3 at the iteration limit, 2 in a 3-cycle, 1 oscillatory) as Owl loop residual, and "
        "re-state E7's tolerances (floor 99.999%, pins +-$0.05) for the record, E7 as run stays recorded",
        "drop: remove the E3/E4 plans (SR-2_r3@S2 base, SR-2_r3@S2-60 base, BU-4_r0/r1/r2@single) from the replay "
        "sets; this does not affect E7, which is a harness tolerance",
    ],
}
print(json.dumps({k: (v.get("ok", v.get("pass")) if isinstance(v, dict) else v) for k, v in out["gates"].items()}),
      "->", mc.jdump(out, "full_gate_review.json"))
