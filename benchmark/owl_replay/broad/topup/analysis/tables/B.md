## B. Classes against Owl (100 paths, 52 cases x 2 plans x 10 scenarios)

market: Owl also fails by more than the band; rule: Owl funds by more than the band and the rule falls short by more than the band; tie: any other failing path. Source: tables/B_class_bands.csv.

| variant | band | fails | market | tie | rule | rule_pct_of_paths | rule_pct_of_fails | funds_owl_fails_by_more_than_band |
|---|---|---|---|---|---|---|---|---|
| V0 | 0.1% | 34843 | 33076 | 449 | 1318 | 1.27 | 3.78 | 4 |
| V0 | 0.2% | 34843 | 32898 | 918 | 1027 | 0.99 | 2.95 | 1 |
| V0 | 0.31% | 34843 | 32710 | 1391 | 742 | 0.71 | 2.13 | 1 |
| V0 | 0.64% | 34843 | 32197 | 2474 | 172 | 0.17 | 0.49 | 0 |
| V6 | 0.1% | 33559 | 33059 | 360 | 140 | 0.13 | 0.42 | 21 |
| V6 | 0.2% | 33559 | 32887 | 613 | 59 | 0.06 | 0.18 | 12 |
| V6 | 0.31% | 33559 | 32706 | 827 | 26 | 0.03 | 0.08 | 5 |
| V6 | 0.64% | 33559 | 32196 | 1355 | 8 | 0.01 | 0.02 | 1 |
| V7 | 0.1% | 34023 | 33076 | 422 | 525 | 0.50 | 1.54 | 4 |
| V7 | 0.2% | 34023 | 32898 | 828 | 297 | 0.29 | 0.87 | 1 |
| V7 | 0.31% | 34023 | 32710 | 1158 | 155 | 0.15 | 0.46 | 1 |
| V7 | 0.64% | 34023 | 32197 | 1802 | 24 | 0.02 | 0.07 | 0 |

Fate of V0's rule failures (each band's own set). Source: tables/B_v0_rule_failures_fate.csv.

| band | V0_rule_failures | V7_funds | V6_funds | both_fund | only_V7_funds | only_V6_funds | neither_funds | V7_rule_failures | V6_rule_failures | V7_rule_failures_new_vs_V0 | V6_rule_failures_new_vs_V0 | V7_funds_pct | V6_funds_pct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.1% | 1318 | 696 | 1120 | 688 | 8 | 432 | 190 | 525 | 140 | 4 | 21 | 52.8 | 85.0 |
| 0.2% | 1027 | 555 | 928 | 549 | 6 | 379 | 93 | 297 | 59 | 2 | 19 | 54.0 | 90.4 |
| 0.31% | 742 | 398 | 694 | 396 | 2 | 298 | 46 | 155 | 26 | 1 | 9 | 53.6 | 93.5 |
| 0.64% | 172 | 69 | 166 | 69 | 0 | 97 | 6 | 24 | 8 | 0 | 0 | 40.1 | 96.5 |

Class under V0 against class under V7 and V6 (band 0.1%). Source: tables/B_transitions.csv.

| variant | class under V0 | funded | market | tie | rule |
|---|---|---|---|---|---|
| V7 | funded | 69141 | 0 | 12 | 4 |
| V7 | market | 0 | 33076 | 0 | 0 |
| V7 | tie | 140 | 0 | 306 | 3 |
| V7 | rule | 696 | 0 | 104 | 518 |
| V6 | funded | 69118 | 0 | 18 | 21 |
| V6 | market | 17 | 33059 | 0 | 0 |
| V6 | tie | 186 | 0 | 255 | 8 |
| V6 | rule | 1120 | 0 | 87 | 111 |

By group (band 0.1%). Source: tables/B_flips_by_group.csv.

| group | plan | paths | V0_rule | V7_funds_V0_rule | V6_funds_V0_rule | V7_fails_V0_funds | V6_fails_V0_funds | V7_rule | V6_rule | V0_fails | V6_fails | V7_fails |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BU-1 | base | 8000 | 150 | 106 | 144 | 0 | 0 | 28 | 1 | 3156 | 2984 | 3027 |
| BU-2 | base | 8000 | 103 | 43 | 84 | 0 | 0 | 46 | 6 | 2933 | 2838 | 2879 |
| BU-3 | base | 8000 | 140 | 89 | 119 | 0 | 0 | 41 | 14 | 2080 | 1952 | 1982 |
| BU-5 | base | 8000 | 163 | 91 | 150 | 0 | 0 | 65 | 8 | 3396 | 3223 | 3285 |
| IV-4 | base | 8000 | 0 | 0 | 0 | 0 | 1 | 0 | 2 | 194 | 194 | 194 |
| vcases | base | 12000 | 74 | 14 | 25 | 15 | 26 | 60 | 56 | 5736 | 5715 | 5729 |
| all | base | 52000 | 630 | 343 | 522 | 15 | 27 | 240 | 87 | 17495 | 16906 | 17096 |
| BU-1 | optimized | 8000 | 154 | 108 | 146 | 0 | 0 | 31 | 2 | 3155 | 2987 | 3029 |
| BU-2 | optimized | 8000 | 102 | 41 | 82 | 0 | 0 | 47 | 7 | 2932 | 2837 | 2878 |
| BU-3 | optimized | 8000 | 123 | 75 | 106 | 0 | 0 | 42 | 9 | 2066 | 1948 | 1979 |
| BU-5 | optimized | 8000 | 165 | 92 | 153 | 0 | 0 | 68 | 8 | 3394 | 3221 | 3286 |
| IV-4 | optimized | 8000 | 7 | 0 | 6 | 0 | 2 | 6 | 2 | 185 | 179 | 184 |
| vcases | optimized | 12000 | 137 | 37 | 105 | 1 | 10 | 91 | 25 | 5616 | 5481 | 5571 |
| all | optimized | 52000 | 688 | 353 | 598 | 1 | 12 | 285 | 53 | 17348 | 16653 | 16927 |

By scenario (band 0.1%). Source: tables/B_flips_by_scenario.csv.

| scenario | plan | paths | V0_rule | V7_funds_V0_rule | V6_funds_V0_rule | V7_fails_V0_funds | V6_fails_V0_funds | V7_rule | V6_rule | V0_fails | V6_fails | V7_fails |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| base | base | 5200 | 79 | 51 | 70 | 3 | 3 | 24 | 7 | 1417 | 1343 | 1363 |
| early | base | 5200 | 76 | 37 | 63 | 2 | 2 | 31 | 13 | 2413 | 2340 | 2368 |
| infl+2 | base | 5200 | 58 | 39 | 48 | 1 | 3 | 14 | 6 | 2671 | 2612 | 2622 |
| health | base | 5200 | 85 | 40 | 68 | 2 | 2 | 35 | 12 | 1532 | 1460 | 1489 |
| lowret | base | 5200 | 62 | 38 | 54 | 2 | 4 | 22 | 9 | 1883 | 1822 | 1838 |
| hiinfl | base | 5200 | 61 | 35 | 48 | 0 | 3 | 24 | 9 | 2035 | 1981 | 1993 |
| hivol | base | 5200 | 46 | 23 | 40 | 1 | 2 | 15 | 6 | 1834 | 1786 | 1808 |
| history | base | 5200 | 8 | 5 | 6 | 4 | 4 | 4 | 4 | 155 | 150 | 153 |
| SS cut | base | 5200 | 67 | 30 | 52 | 0 | 1 | 30 | 13 | 2091 | 2027 | 2048 |
| tax | base | 5200 | 88 | 45 | 73 | 0 | 3 | 41 | 8 | 1464 | 1385 | 1414 |
| base | optimized | 5200 | 81 | 46 | 74 | 1 | 3 | 29 | 5 | 1402 | 1323 | 1350 |
| early | optimized | 5200 | 80 | 40 | 70 | 0 | 1 | 34 | 6 | 2406 | 2322 | 2357 |
| infl+2 | optimized | 5200 | 61 | 43 | 57 | 0 | 2 | 11 | 4 | 2647 | 2576 | 2592 |
| health | optimized | 5200 | 86 | 38 | 69 | 0 | 0 | 42 | 6 | 1504 | 1427 | 1459 |
| lowret | optimized | 5200 | 68 | 37 | 60 | 0 | 0 | 29 | 5 | 1863 | 1790 | 1818 |
| hiinfl | optimized | 5200 | 64 | 39 | 58 | 0 | 1 | 22 | 4 | 2016 | 1950 | 1970 |
| hivol | optimized | 5200 | 59 | 22 | 46 | 0 | 1 | 29 | 9 | 1824 | 1768 | 1797 |
| history | optimized | 5200 | 9 | 6 | 7 | 0 | 2 | 3 | 4 | 148 | 140 | 142 |
| SS cut | optimized | 5200 | 84 | 39 | 74 | 0 | 2 | 38 | 5 | 2077 | 1994 | 2030 |
| tax | optimized | 5200 | 96 | 43 | 83 | 0 | 0 | 48 | 5 | 1461 | 1363 | 1412 |

Rule-failure profiles. Shortfall and Owl margin in % of the need; balances in real dollars. Source: tables/B_rule_failure_profiles.csv.

| set | paths | optimized | shortfall_median_pct | shortfall_p90_pct | shortfall_max_pct | owl_over_median_pct | owl_over_max_pct | first_fail_last_year_pct | first_fail_last_3_years_pct | years_before_end_median | years_before_end_max | first_fail_age_median | first_fail_age_p10 | worst_year_share_median | worst_year_share_min | roth_at_fail_start_median | pretax_at_fail_start_median | hsa_at_fail_start_median | left_after_taxable_max | left_after_pretax_max | left_after_roth_max | stranded_hsa_paths |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V0 rule failures | 1318 | 688 | 0.57 | 1.24 | 2.19 | 0.61 | 2.64 | 90.36 | 100.00 | 0.00 | 2.00 | 95.00 | 92.00 | 0.80 | 0.27 | 29030.10 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0 |
| V6 rule failures | 140 | 53 | 0.25 | 0.92 | 1.52 | 0.27 | 1.74 | 86.43 | 100.00 | 0.00 | 2.00 | 92.00 | 90.00 | 0.91 | 0.49 | 0.00 | 19151.36 | 0.00 | 0.00 | 0.29 | 0.00 | 0 |
| V7 rule failures | 525 | 285 | 0.33 | 0.89 | 1.86 | 0.35 | 2.30 | 93.90 | 100.00 | 0.00 | 2.00 | 95.00 | 92.00 | 0.89 | 0.35 | 31373.37 | 0.00 | 0.00 | 0.00 | 0.20 | 0.00 | 0 |
| V7 rule failures, also V0 rule failures | 518 | 284 | 0.34 | 0.90 | 1.86 | 0.35 | 2.30 | 94.02 | 100.00 | 0.00 | 2.00 | 95.00 | 92.00 | 0.89 | 0.35 | 31638.03 | 0.00 | 0.00 | 0.00 | 0.20 | 0.00 | 0 |
| V7 rule failures, V0 funds | 4 | 0 | 0.22 | 0.34 | 0.38 | 0.48 | 0.60 | 75.00 | 100.00 | 0.00 | 1.00 | 91.50 | 90.30 | 0.84 | 0.55 | 6282.34 | 8317.61 | 0.00 | 0.00 | 0.00 | 0.00 | 0 |
| V7 rule failures, V6 funds | 336 | 203 | 0.30 | 0.83 | 1.86 | 0.47 | 2.30 | 95.54 | 100.00 | 0.00 | 2.00 | 95.00 | 92.00 | 0.91 | 0.35 | 35244.31 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0 |
| V7 rule failures, V6 fails too | 189 | 82 | 0.45 | 0.96 | 1.81 | 0.22 | 1.32 | 91.01 | 100.00 | 0.00 | 2.00 | 95.00 | 91.00 | 0.85 | 0.46 | 24853.64 | 0.00 | 0.00 | 0.00 | 0.20 | 0.00 | 0 |
| V7 market failures | 33076 | 16439 | 11.34 | 25.05 | 48.85 | -10.71 | -0.10 | 5.47 | 23.85 | 5.00 | 26.00 | 89.00 | 81.00 | 0.46 | 0.27 | 14991.94 | 0.00 | 0.00 | 0.00 | 0.40 | 0.07 | 0 |
| V0 market failures | 33076 | 16439 | 11.50 | 25.07 | 48.85 | -10.71 | -0.10 | 3.35 | 20.96 | 6.00 | 26.00 | 88.00 | 81.00 | 0.46 | 0.27 | 17317.02 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0 |

By group: | set | n_BU-1 | n_BU-2 | n_BU-3 | n_BU-5 | n_IV-4 | n_vcases |
|---|---|---|---|---|---|---|
| V0 rule failures | 304 | 205 | 263 | 328 | 7 | 211 |
| V6 rule failures | 3 | 13 | 23 | 16 | 4 | 81 |
| V7 rule failures | 59 | 93 | 83 | 133 | 6 | 151 |
| V7 rule failures, also V0 rule failures | 59 | 93 | 83 | 133 | 6 | 144 |
| V7 rule failures, V0 funds | 0 | 0 | 0 | 0 | 0 | 4 |
| V7 rule failures, V6 funds | 45 | 54 | 48 | 108 | 5 | 76 |
| V7 rule failures, V6 fails too | 14 | 39 | 35 | 25 | 1 | 75 |
| V7 market failures | 5909 | 5587 | 3822 | 6374 | 357 | 11027 |
| V0 market failures | 5909 | 5587 | 3822 | 6374 | 357 | 11027 |

Accounts empty at the start of the first failing year. Source: tables/B_empty_accounts_at_failure.csv.

| set | empty_at_fail_start | paths | share |
|---|---|---|---|
| V0 rule failures | taxable+pretax | 1312 | 0.995 |
| V0 rule failures | taxable | 4 | 0.003 |
| V0 rule failures | none | 2 | 0.002 |
| V6 rule failures | taxable+roth | 83 | 0.593 |
| V6 rule failures | taxable | 54 | 0.386 |
| V6 rule failures | none | 2 | 0.014 |
| V6 rule failures | roth | 1 | 0.007 |
| V7 rule failures | taxable+pretax | 507 | 0.966 |
| V7 rule failures | taxable+roth | 11 | 0.021 |
| V7 rule failures | taxable | 5 | 0.010 |
| V7 rule failures | none | 2 | 0.004 |
| V7 rule failures, also V0 rule failures | taxable+pretax | 503 | 0.971 |
| V7 rule failures, also V0 rule failures | taxable+roth | 8 | 0.015 |
| V7 rule failures, also V0 rule failures | taxable | 5 | 0.010 |
| V7 rule failures, also V0 rule failures | none | 2 | 0.004 |
| V7 rule failures, V0 funds | taxable+pretax | 2 | 0.500 |
| V7 rule failures, V0 funds | taxable+roth | 2 | 0.500 |
| V7 rule failures, V6 funds | taxable+pretax | 334 | 0.994 |
| V7 rule failures, V6 funds | taxable | 2 | 0.006 |
| V7 rule failures, V6 fails too | taxable+pretax | 173 | 0.915 |
| V7 rule failures, V6 fails too | taxable+roth | 11 | 0.058 |
| V7 rule failures, V6 fails too | taxable | 3 | 0.016 |
| V7 rule failures, V6 fails too | none | 2 | 0.011 |
| V7 market failures | taxable+pretax | 27113 | 0.820 |
| V7 market failures | taxable+roth | 4339 | 0.131 |
| V7 market failures | taxable | 1623 | 0.049 |
| V7 market failures | taxable+pretax+roth | 1 | 0.000 |
| V0 market failures | taxable+pretax | 32393 | 0.979 |
| V0 market failures | taxable | 682 | 0.021 |
| V0 market failures | none | 1 | 0.000 |

V0's rule failures split by what V7 and V6 do. Dollar columns are per-path medians in years of the need. Source: tables/B_what_sets_apart.csv.

| measure | V0 rule failures, all | V7 funds | V7 fails | V7 fails, V6 funds | V7 fails, V6 fails | V7 funds, V6 fails |
|---|---|---|---|---|---|---|
| paths | 1318.000 | 696.000 | 622.000 | 432.000 | 190.000 | 8.000 |
| optimized_pct | 52.200 | 50.718 | 53.859 | 58.102 | 44.211 | 75.000 |
| vcases_pct | 16.009 | 7.328 | 25.723 | 19.907 | 38.947 | 87.500 |
| IV-4_pct | 0.531 | 0.000 | 1.125 | 1.389 | 0.526 | 0.000 |
| V0_shortfall_median_pct | 0.570 | 0.388 | 0.896 | 0.880 | 0.931 | 0.318 |
| owl_over_median_pct | 0.614 | 0.851 | 0.367 | 0.470 | 0.216 | 0.422 |
| V0_topup_pretax_over_cap_yrs_need | 1.286 | 1.333 | 1.181 | 1.140 | 1.299 | 1.174 |
| V0_topup_pretax_in_room_yrs_need | 1.997 | 1.883 | 2.112 | 2.131 | 2.016 | 2.591 |
| V0_roth_while_pretax_left_yrs_need | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| V0_topup_roth_yrs_need | 5.104 | 5.036 | 5.257 | 5.440 | 4.580 | 3.219 |
| V0_topup_raised_income_over_cap_yrs_need | 2.035 | 2.135 | 1.817 | 1.774 | 2.006 | 2.172 |
| V6_topup_pretax_over_cap_yrs_need | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.842 |
| V6_topup_pretax_in_room_yrs_need | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.490 |
| V6_roth_while_pretax_left_yrs_need | 4.860 | 4.692 | 5.145 | 5.293 | 4.536 | 2.603 |
| V6_topup_roth_yrs_need | 5.106 | 4.963 | 5.432 | 5.503 | 4.828 | 2.603 |
| V6_topup_raised_income_over_cap_yrs_need | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.389 |
| V7_topup_pretax_over_cap_yrs_need | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| V7_topup_pretax_in_room_yrs_need | 2.616 | 2.504 | 2.747 | 2.767 | 2.726 | 3.012 |
| V7_roth_while_pretax_left_yrs_need | 1.350 | 1.473 | 1.204 | 1.139 | 1.337 | 1.076 |
| V7_topup_roth_yrs_need | 5.098 | 4.939 | 5.343 | 5.466 | 4.596 | 3.172 |
| V7_topup_raised_income_over_cap_yrs_need | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| tax_V0_minus_V7_yrs | 0.142 | 0.171 | 0.108 | 0.117 | 0.081 | 0.066 |
| tax_V0_minus_V6_yrs | 0.172 | 0.179 | 0.161 | 0.194 | 0.065 | -0.165 |
| tax_V7_minus_V6_yrs | 0.016 | -0.002 | 0.035 | 0.056 | -0.002 | -0.219 |
| V0_over_cap_share_of_pretax_topup | 0.373 | 0.408 | 0.334 | 0.332 | 0.341 | 0.286 |
| V7_years_roth_while_pretax_left_median | 13.000 | 14.000 | 12.000 | 12.000 | 12.000 | 10.500 |
