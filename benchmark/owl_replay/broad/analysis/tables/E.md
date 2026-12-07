## E. Approach-level failures and numerical checks

Case statuses (cases/manifest.json): 52 ok of 63. Married specs left out: 12 specs x 8 draws = 96 records. Source: tables/E_case_status.csv.

| case | source | status | owl_max_share_of_need |
|---|---|---|---|
| SR-4_r0 | SR-4 | owl_failed | 0.6095 |
| SR-4_r1 | SR-4 | owl_failed | 0.7782 |
| SR-4_r2 | SR-4 | owl_failed | 0.5887 |
| SR-4_r3 | SR-4 | owl_failed | 0.5677 |
| SR-4_r4 | SR-4 | owl_failed | 0.7019 |
| SR-4_r5 | SR-4 | owl_failed | 0.8503 |
| SR-4_r6 | SR-4 | owl_failed | 0.3865 |
| SR-4_r7 | SR-4 | owl_failed | 0.6105 |
| demo_ns64 | vcases | owl_failed | 0.9306 |
| demo_aca12 | vcases | unsupported | - |
| working_bypass | vcases | excluded | - |

Mean path (rerun/meanpath_v0.json: the rule V0, rules_rev 2026-12-06b, replayed on Owl's own mean-rate path): 104 of 104 plan runs fund the need (lowest year's spending 0.9999963 of the need). Heirs against Owl's plan, on the 100 runs where Owl leaves a bequest: -0.32% to +0.53%. Largest total-conversion difference: $529. Runs where the income cap fires: 79 (median $317 cut over the plan, largest $19,316); runs where the top-up fires: 68 (median $73 over the plan, largest $21,138). Source: tables/E_mean_path.csv.

Numerical checks on the replay outputs (all variants and both banks together). Source: tables/E_numeric_checks.csv.

| check | value |
|---|---|
| ok replay cells | 7904 |
| NaN in any of the seven figures | 0 |
| cells where failing paths != paths with a failing year (topup_exhausted) | 0 |
| path-years with the RMD floor raising the share (rmd_floor) | 1054739 |
| path-years with pre-tax withdrawal below the RMD (rmd_unmet) | 0 |
| path-years with pre-tax share + conversion above balance | 0 |
| path-years where an undefined share drained an account (plan_edge_drain) | 0 |
| plan years where the plan withdraws from an empty account | 0 |
| plan years with a share above 1 | 0 |
| cells whose p10 spending sits at the bisection's upper end (2 x need) | 0 |
| ties (failing paths within 0.1% of the need), all ok cells | 3298 |
| mc100: paths rows | 629200 |
| mc100: NaN in spending | 0 |
| mc100: negative values in any per-path money field | 0 |
| mc100: failing paths with taxable, pre-tax or Roth money left after the first failing year | 0 |
| mc100: failing paths with HSA money left after the first failing year | 1559 |
| mc100: failing paths with HSA money at the start of the first failing year | 23311 |
| mc100: paths where success and first failing year disagree | 0 |
| s1001x1000: paths rows | 1612000 |
| s1001x1000: NaN in spending | 0 |
| s1001x1000: negative values in any per-path money field | 0 |
| s1001x1000: failing paths with taxable, pre-tax or Roth money left after the first failing year | 0 |
| s1001x1000: failing paths with HSA money left after the first failing year | 1130 |
| s1001x1000: failing paths with HSA money at the start of the first failing year | 17073 |
| s1001x1000: paths where success and first failing year disagree | 0 |

Split by variant: failing paths and HSA money at failure (mc100), RMD floor and RMD-unmet path-years and ties (all ok cells, both banks). Source: tables/E_numeric_by_variant.csv.

| variant | failing_paths | hsa_money_at_start_of_failing_year | hsa_money_left_after_it | median_left_if_any | ev_rmd_floor_py | ev_rmd_unmet_py | ties |
|---|---|---|---|---|---|---|---|
| V0 | 37879 | 1 | 0 | - | 1.00 | 0.00 | 1810.00 |
| V1 | 37928 | 0 | 0 | - | 0.00 | 0.00 | 342.00 |
| V2 | 37879 | 23120 | 1559 | 1,835 | 0.00 | 0.00 | 321.00 |
| V3 | 37879 | 1 | 0 | - | 0.00 | 0.00 | 323.00 |
| V4 | 19137 | 0 | 0 | - | 0.00 | 0.00 | 157.00 |
| V5 | 37444 | 189 | 0 | - | 1054738.00 | 0.00 | 345.00 |

Owl yardstick health. Source: tables/E_owl_checks.csv.

| check | value |
|---|---|
| Owl truth cells ok (F03 / today) | 1144 / 94 |
| funded paths where Owl's bequest solve failed | 138 |
| paths with Owl fallback / walk-back (F03 spending batch) | 0 / 0 |
| loop end states seen (F03 spending batch) | monotonic, oscillatory |
| paths with NaN in Owl's recorded decisions | 0 |
| NaN in Owl per-path spending | 0 |

F03 against today, base scenario (raw/checks/f03_flips.json): 3 of 9400 path-plans flip, and 2 of 7050 stress paths; the largest per-path spending gap is 0.638% of the need. Classification of the rule's failing paths on the 94 cells that have both (rows F03, columns today). Source: tables/E_class_F03_vs_today.csv.

| cls | market | rule | tie |
|---|---|---|---|
| market | 2239 | 0 | 3 |
| rule | 0 | 157 | 0 |
| tie | 0 | 0 | 42 |

faster_healthcare_costs against stress_healthcare (mc100): rule success identical on 10400 of 10400 paths, largest spending difference $0.00; Owl success identical on 10400 of 10400 paths. So the two count once.
