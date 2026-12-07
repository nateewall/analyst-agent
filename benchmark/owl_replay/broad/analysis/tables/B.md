## B. Why the rule fails (mc100, 52 cases x 2 plans x 10 distinct scenarios)

Rule-failing paths: 34843 of 104000 path-plan-scenarios. Market: 33076, rule: 1318, tie: 449. Rule funds a path Owl fails: 4 (plus 5 within 0.1%). Source: tables/B_class_by_scenario.csv.

| plan | scenario | paths | v0_fail | market | tie | rule | rev | rev_tie |
|---|---|---|---|---|---|---|---|---|
| base | base | 5200 | 1417 | 1316 | 22 | 79 | 0 | 1 |
| base | early | 5200 | 2413 | 2312 | 25 | 76 | 0 | 0 |
| base | infl+2 | 5200 | 2671 | 2587 | 26 | 58 | 1 | 1 |
| base | health | 5200 | 1532 | 1426 | 21 | 85 | 0 | 0 |
| base | lowret | 5200 | 1883 | 1796 | 25 | 62 | 1 | 0 |
| base | hiinfl | 5200 | 2035 | 1950 | 24 | 61 | 0 | 0 |
| base | hivol | 5200 | 1834 | 1769 | 19 | 46 | 0 | 0 |
| base | history | 5200 | 155 | 140 | 7 | 8 | 0 | 0 |
| base | SS cut | 5200 | 2091 | 1996 | 28 | 67 | 0 | 0 |
| base | tax | 5200 | 1464 | 1345 | 31 | 88 | 0 | 1 |
| optimized | base | 5200 | 1402 | 1300 | 21 | 81 | 0 | 1 |
| optimized | early | 5200 | 2406 | 2301 | 25 | 80 | 0 | 0 |
| optimized | infl+2 | 5200 | 2647 | 2560 | 26 | 61 | 0 | 0 |
| optimized | health | 5200 | 1504 | 1398 | 20 | 86 | 0 | 0 |
| optimized | lowret | 5200 | 1863 | 1773 | 22 | 68 | 0 | 0 |
| optimized | hiinfl | 5200 | 2016 | 1923 | 29 | 64 | 0 | 1 |
| optimized | hivol | 5200 | 1824 | 1748 | 17 | 59 | 0 | 0 |
| optimized | history | 5200 | 148 | 131 | 8 | 9 | 0 | 0 |
| optimized | SS cut | 5200 | 2077 | 1968 | 25 | 84 | 0 | 0 |
| optimized | tax | 5200 | 1461 | 1337 | 28 | 96 | 2 | 0 |

By spec group (all 10 scenarios pooled). Source: tables/B_class_by_group.csv.

| plan | group | paths | v0_fail | market | tie | rule | rule_funds_owl_fails | rule_pct_of_paths | rule_pct_of_failures |
|---|---|---|---|---|---|---|---|---|---|
| base | BU-1 | 8000 | 3156 | 2955 | 51 | 150 | 0.00 | 1.88 | 4.8 |
| base | BU-2 | 8000 | 2933 | 2794 | 36 | 103 | 0.00 | 1.29 | 3.5 |
| base | BU-3 | 8000 | 2080 | 1911 | 29 | 140 | 0.00 | 1.75 | 6.7 |
| base | BU-5 | 8000 | 3396 | 3187 | 46 | 163 | 0.00 | 2.04 | 4.8 |
| base | IV-4 | 8000 | 194 | 190 | 4 | 0 | 2.00 | 0.00 | 0.0 |
| base | vcases | 12000 | 5736 | 5600 | 62 | 74 | 3.00 | 0.62 | 1.3 |
| optimized | BU-1 | 8000 | 3155 | 2954 | 47 | 154 | 0.00 | 1.93 | 4.9 |
| optimized | BU-2 | 8000 | 2932 | 2793 | 37 | 102 | 0.00 | 1.27 | 3.5 |
| optimized | BU-3 | 8000 | 2066 | 1911 | 32 | 123 | 0.00 | 1.54 | 6.0 |
| optimized | BU-5 | 8000 | 3394 | 3187 | 42 | 165 | 0.00 | 2.06 | 4.9 |
| optimized | IV-4 | 8000 | 185 | 167 | 11 | 7 | 0.00 | 0.09 | 3.8 |
| optimized | vcases | 12000 | 5616 | 5427 | 52 | 137 | 4.00 | 1.14 | 2.4 |

Rule failures: margins (% of the need) and the share each ablation funds. Source: tables/B_rule_failure_summary.csv.

| set | paths | rule_margin_median_pct | rule_margin_p90_pct | rule_margin_max_pct | owl_margin_median_pct | owl_margin_p90_pct | owl_margin_max_pct |
|---|---|---|---|---|---|---|---|
| all rule failures | 1318 | 0.57 | 1.24 | 2.19 | 0.61 | 1.29 | 2.64 |
| plan optimized | 688 | 0.56 | 1.20 | 2.15 | 0.62 | 1.29 | 2.64 |
| plan base | 630 | 0.58 | 1.27 | 2.19 | 0.60 | 1.31 | 2.63 |
| BU-1 | 304 | 0.52 | 1.03 | 1.40 | 0.61 | 1.06 | 1.67 |
| BU-2 | 205 | 0.51 | 1.02 | 1.60 | 0.47 | 0.82 | 1.34 |
| BU-3 | 263 | 0.73 | 1.37 | 1.67 | 0.78 | 1.54 | 2.28 |
| BU-5 | 328 | 0.72 | 1.48 | 2.19 | 0.74 | 1.53 | 2.64 |
| IV-4 | 7 | 0.47 | 0.91 | 1.02 | 0.21 | 0.50 | 0.50 |
| vcases | 211 | 0.41 | 1.00 | 1.75 | 0.51 | 1.11 | 2.30 |
| base | 160 | 0.57 | 1.32 | 1.97 | 0.67 | 1.34 | 1.89 |
| early | 156 | 0.61 | 1.22 | 1.63 | 0.61 | 1.32 | 1.66 |
| infl+2 | 119 | 0.43 | 0.88 | 1.38 | 0.49 | 1.14 | 1.78 |
| health | 171 | 0.63 | 1.36 | 1.84 | 0.47 | 1.10 | 2.37 |
| lowret | 130 | 0.54 | 1.20 | 1.67 | 0.66 | 1.48 | 1.82 |
| hiinfl | 125 | 0.52 | 1.02 | 1.51 | 0.54 | 1.00 | 1.31 |
| hivol | 105 | 0.56 | 1.12 | 1.66 | 0.74 | 1.30 | 2.28 |
| history | 17 | 0.42 | 1.24 | 1.72 | 0.83 | 1.29 | 1.60 |
| SS cut | 151 | 0.62 | 1.30 | 2.00 | 0.62 | 1.44 | 2.30 |
| tax | 184 | 0.69 | 1.38 | 2.19 | 0.77 | 1.40 | 2.64 |

| set | paths | fixed_by_V1_pct | fixed_by_V2_pct | fixed_by_V3_pct | fixed_by_V4_pct | fixed_by_V5_pct | fixed_by_none_V1_V4_pct | fixed_only_by_V1_pct |
|---|---|---|---|---|---|---|---|---|
| all rule failures | 1318 | 0.2 | 0.0 | 0.0 | 1.3 | 35.7 | 99.1 | 0.2 |
| plan optimized | 688 | 0.3 | 0.0 | 0.0 | 1.3 | 35.2 | 98.4 | 0.3 |
| plan base | 630 | 0.2 | 0.0 | 0.0 | - | 36.3 | 99.8 | 0.2 |
| BU-1 | 304 | 0.0 | 0.0 | 0.0 | 0.0 | 47.0 | 100.0 | 0.0 |
| BU-2 | 205 | 0.0 | 0.0 | 0.0 | 0.0 | 36.1 | 100.0 | 0.0 |
| BU-3 | 263 | 0.0 | 0.0 | 0.0 | 0.0 | 44.5 | 100.0 | 0.0 |
| BU-5 | 328 | 0.3 | 0.0 | 0.0 | 0.0 | 39.6 | 99.7 | 0.3 |
| IV-4 | 7 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 | 0.0 |
| vcases | 211 | 0.9 | 0.0 | 0.0 | 6.6 | 3.3 | 94.8 | 0.9 |
| base | 160 | 0.0 | 0.0 | 0.0 | 1.2 | 49.4 | 99.4 | 0.0 |
| early | 156 | 0.0 | 0.0 | 0.0 | 0.0 | 41.7 | 100.0 | 0.0 |
| infl+2 | 119 | 0.8 | 0.0 | 0.0 | 1.6 | 36.1 | 98.3 | 0.8 |
| health | 171 | 0.0 | 0.0 | 0.0 | 1.2 | 30.4 | 99.4 | 0.0 |
| lowret | 130 | 0.0 | 0.0 | 0.0 | 1.5 | 50.0 | 99.2 | 0.0 |
| hiinfl | 125 | 0.0 | 0.0 | 0.0 | 1.6 | 30.4 | 99.2 | 0.0 |
| hivol | 105 | 1.0 | 0.0 | 0.0 | 0.0 | 37.1 | 99.0 | 1.0 |
| history | 17 | 0.0 | 0.0 | 0.0 | 0.0 | 41.2 | 100.0 | 0.0 |
| SS cut | 151 | 0.7 | 0.0 | 0.0 | 1.2 | 11.3 | 98.7 | 0.7 |
| tax | 184 | 0.0 | 0.0 | 0.0 | 3.1 | 35.9 | 98.4 | 0.0 |

First failure age by class. Source: tables/B_first_fail_age_by_class.csv.

| cls | count | 10% | 50% | 90% | min | max |
|---|---|---|---|---|---|---|
| market | 33076.00 | 81.00 | 88.00 | 93.00 | 66.00 | 95.00 |
| rule | 1318.00 | 92.00 | 95.00 | 95.00 | 89.00 | 95.00 |
| tie | 449.00 | 91.00 | 95.00 | 95.00 | 89.00 | 95.00 |

Accounts empty at the start of the first failing year (taxable, pre-tax, Roth; HSA shown below). Source: tables/B_empty_accounts_at_failure.csv.

| cls | pattern | paths | share |
|---|---|---|---|
| market | taxable+pretax | 32393 | 0.979 |
| market | taxable | 682 | 0.021 |
| market | none | 1 | 0.000 |
| rule | taxable+pretax | 1312 | 0.995 |
| rule | taxable | 4 | 0.003 |
| rule | none | 2 | 0.002 |
| tie | taxable+pretax | 442 | 0.984 |
| tie | taxable | 6 | 0.013 |
| tie | none | 1 | 0.002 |

Balances at failure (real dollars). Source: tables/B_failure_balances_by_class.csv.

| cls | paths | hsa_held_at_fail_start_pct | stranded_hsa_pct | stranded_hsa_median_if_any | stranded_hsa_max | roth_left_start_median | pretax_left_start_median | taxable_left_start_median | left_after_taxable_max | left_after_pretax_max | left_after_roth_max |
|---|---|---|---|---|---|---|---|---|---|---|---|
| market | 33076 | 0.0 | 0.0 | - | 0.0 | 17317.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| rule | 1318 | 0.0 | 0.0 | - | 0.0 | 29030.1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| tie | 449 | 0.0 | 0.0 | - | 0.0 | 23839.6 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

Rule failures by group: stranded HSA and conversions against Owl's on the same path (Owl's maxBequest decisions at the need; real dollars). Source: tables/B_rule_failure_by_group_detail.csv.

| group | plan | paths | stranded_pct | stranded_median | stranded_ge_gap_pct | age_median | v0_converts_pct | v0_conv_median | owl_valid_paths | owl_missing_paths | owl_conv_median | conv_minus_owl_median | v0_conv_median_owl_valid |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BU-1 | base | 150 | 0.0 | - | 0.0 | 95.0 | 0.0 | 0.0 | 149 | 1 | 0.0 | 0.0 | 0.0 |
| BU-1 | optimized | 154 | 0.0 | - | 0.0 | 95.0 | 68.2 | 19098.4 | 154 | 0 | 28087.2 | 0.0 | 19098.4 |
| BU-2 | base | 103 | 0.0 | - | 0.0 | 95.0 | 0.0 | 0.0 | 102 | 1 | 0.0 | 0.0 | 0.0 |
| BU-2 | optimized | 102 | 0.0 | - | 0.0 | 95.0 | 77.5 | 17564.5 | 101 | 1 | 24123.0 | 0.0 | 17564.5 |
| BU-3 | base | 140 | 0.0 | - | 0.0 | 95.0 | 0.0 | 0.0 | 140 | 0 | 0.0 | 0.0 | 0.0 |
| BU-3 | optimized | 123 | 0.0 | - | 0.0 | 95.0 | 100.0 | 42261.4 | 123 | 0 | 45727.3 | -6202.6 | 42261.4 |
| BU-5 | base | 163 | 0.0 | - | 0.0 | 95.0 | 0.0 | 0.0 | 158 | 5 | 0.0 | 0.0 | 0.0 |
| BU-5 | optimized | 165 | 0.0 | - | 0.0 | 95.0 | 79.4 | 10103.1 | 160 | 5 | 9452.2 | 0.0 | 9998.1 |
| IV-4 | optimized | 7 | 0.0 | - | 0.0 | 95.0 | 100.0 | 478923.2 | 2 | 5 | 327905.3 | 162893.1 | 490798.5 |
| vcases | base | 74 | 0.0 | - | 0.0 | 92.0 | 0.0 | 0.0 | 67 | 7 | 0.0 | 0.0 | 0.0 |
| vcases | optimized | 137 | 0.0 | - | 0.0 | 92.0 | 100.0 | 158887.6 | 111 | 26 | 175983.9 | -14537.5 | 149523.8 |

Share of paths (%) where each guardrail fired at least once over the plan, by class. Source: tables/B_events_by_class.csv.

| index | funded | market | rule | tie |
|---|---|---|---|---|
| income_cap_binding | 85.80 | 47.20 | 60.90 | 58.10 |
| income_cap_conv_cut | 24.90 | 11.80 | 15.50 | 14.70 |
| cap_cut_then_topup_pretax | 19.80 | 11.20 | 18.20 | 19.20 |
| rmd_floor | 0.00 | 0.00 | 0.00 | 0.00 |
| rmd_over_cap | 55.10 | 5.00 | 6.40 | 12.20 |
| xmax | 5.10 | 0.10 | 0.20 | 0.40 |
| topup_pretax | 68.10 | 100.00 | 99.80 | 100.00 |
| topup_hsa | 25.40 | 65.90 | 82.10 | 71.30 |
| topup_roth | 40.00 | 99.90 | 99.50 | 98.90 |
| hsa_cap_shares | 20.30 | 0.00 | 0.00 | 0.00 |
| hsa_cap_topup | 6.30 | 3.40 | 9.70 | 9.60 |
| plan_edge_pretax | 0.00 | 0.00 | 0.00 | 0.00 |
| plan_edge_hsa | 4.40 | 0.00 | 0.00 | 0.00 |
| share_on_empty_pretax | 37.50 | 99.90 | 99.50 | 98.40 |
