## Z. Exact counts behind statements in words

Source: tables/Z_checks.csv.

| check | value | source |
|---|---|---|
| V0 RMD floor raised a withdrawal: path-years (mc100) | 0 | cells |
| V0 RMD floor raised a withdrawal: dollars (mc100) | 0.00 | cells |
| V0 RMD floor cells (mc100) | none | cells |
| V0 RMD left unmet: path-years (mc100) | 0 | cells |
| V0 RMD floor raised a withdrawal: path-years (s1001x1000) | 1 | cells |
| V0 RMD floor raised a withdrawal: dollars (s1001x1000) | 0.52 | cells |
| V0 RMD floor cells (s1001x1000) | IV-4_r7 optimized resampled_history | cells |
| V0 RMD left unmet: path-years (s1001x1000) | 0 | cells |
| V1 RMD left unmet: path-years (both banks) | 0 | cells |
| V1 conversion cut for the RMD's room: path-years (both banks) | 0 | cells |
| V2 RMD left unmet: path-years (both banks) | 0 | cells |
| V2 conversion cut for the RMD's room: path-years (both banks) | 0 | cells |
| V3 RMD left unmet: path-years (both banks) | 0 | cells |
| V3 conversion cut for the RMD's room: path-years (both banks) | 0 | cells |
| V4 RMD left unmet: path-years (both banks) | 0 | cells |
| V4 conversion cut for the RMD's room: path-years (both banks) | 0 | cells |
| V5 RMD left unmet: path-years (both banks) | 0 | cells |
| V5 conversion cut for the RMD's room: path-years (both banks) | 3602 | cells |
| V0 conversion cut for the RMD's room: path-years (both banks) | 0 | cells |
| mc100 V0 failing paths | 34843 | b_paths_v0 |
| mc100 V0 failing paths where the HSA share clip fired | 2 | b_paths_v0 |
| 1,000-path V0 failing paths | 335403 | paths_1000 |
| 1,000-path V0 failing paths where the HSA share clip fired | 19 | paths_1000 |
| 1,000-path V0 failing paths with no pre-tax top-up | 35 | paths_1000 |
| 1,000-path V0 failing paths with no Roth top-up | 585 | paths_1000 |
| cases with conversion cap $50,000 | 2: modest_single, other_inc_single | cells.xmax |
| cases with conversion cap $100,000 | 50: the rest | cells.xmax |
| vcases: conversion-cap path-years, optimized plan, mc100, base scenario | 8 | cells |
| vcases: conversion-cap path-years, optimized plan, mc100, 10 scenarios | 204 | cells |
| vcases: conversion-cap path-years, optimized plan, mc100, resampled history | 138 | cells |
| rule failures: median horizon (years) | 28.00 | b_paths_v0 + cells |
| rule failures: median lifetime shortfall, years of the need (shortfall x horizon) | 0.16 | b_paths_v0 + cells |
| rule failures, V5 funds them: median lifetime shortfall, years of the need | 0.09 | b_paths_v0 + cells |
| rule failures, V5 also fails: median lifetime shortfall, years of the need | 0.22 | b_paths_v0 + cells |
| paths the rule funds and Owl fails by more than 0.1% | 4 | b_paths_v0 |
|   Owl's largest miss on them (% of the need) | 0.31 | b_paths_v0 |
| paths the rule funds and Owl fails within 0.1% | 5 | b_paths_v0 |
| top-up order side check: paths | 104000 | topup_order_paths |
| top-up order side check: V0 success in the side run equals the grid's on every path | True | topup_order_paths + b_paths_v0 |
| top-up order side check: market failures V6 funds, by group | vcases 17 | topup_order_paths + b_paths_v0 |
|   Owl's miss on them, % of the need (min / median / max) | 0.10 / 0.24 / 0.98 | topup_order_paths + b_paths_v0 |
| top-up order side check: paths V0 funds and V6 fails, by group | IV-4 3; vcases 36 | topup_order_paths + b_paths_v0 |
| persona records: base Medicare premium as % of the record's health bill (min / max) | 27.1 / 39.0 | health_shares |
| persona records: other medical spending (health bill - Medicare) as % of the need (min / max) | 5.2 / 10.5 | health_shares |

Conversion-cap path-years for the vcases, optimized plan, 100 paths. Source: tables/Z_xmax_vcases.csv.

| case | base | higher_inflation | higher_volatility | lower_returns | resampled_history | social_security_cut | stress_early | stress_healthcare | stress_inflation | tax_cuts_expire_early | all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| demo_CA | 0.00 | 0.00 | 0.00 | 0.00 | 42.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 42.00 |
| demo_ns42 | 8.00 | 8.00 | 13.00 | 4.00 | 96.00 | 8.00 | 0.00 | 8.00 | 8.00 | 8.00 | 161.00 |
| late_claim_62_70 | 0.00 | 0.00 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 1.00 |

Side check, pre-tax last in the top-up (V6: taxable, HSA, Roth, pre-tax), 100 paths, 10 scenarios: the share of each set V6 funds, and the lifetime tax V0 pays minus V6's (years of the need). Source: tables/Z_topup_order.csv.

| set | paths | pretax_last_funds | pct | tax_V0_minus_V6_years_median |
|---|---|---|---|---|
| rule failures | 1318 | 1120 | 84.98 | 0.17 |
| tie failures | 449 | 186 | 41.43 | 0.11 |
| market failures | 33076 | 17 | 0.05 | 0.17 |
| paths V0 funds | 69157 | 69118 | 99.94 | 0.00 |
| rule failures, BU-1 | 304 | 290 | 95.39 | 0.17 |
| rule failures, BU-2 | 205 | 166 | 80.98 | 0.07 |
| rule failures, BU-3 | 263 | 225 | 85.55 | 0.27 |
| rule failures, BU-5 | 328 | 303 | 92.38 | 0.20 |
| rule failures, IV-4 | 7 | 6 | 85.71 | 0.42 |
| rule failures, vcases | 211 | 130 | 61.61 | 0.07 |

Per cell, V6 minus V0: success (points) and median heirs (%, cells where both fund at least 55% of paths). Source: tables/Z_topup_order_cells.csv.

| set | cells | success_pp_mean | success_pp_max | success_pp_min | heirs_pct_mean | heirs_pct_min | heirs_pct_max | heirs_cells |
|---|---|---|---|---|---|---|---|---|
| all cells | 1040 | 1.23 | 9.00 | -2.00 | 7.25 | -28.06 | 271.15 | 725 |
| BU-1 | 160 | 2.12 | 6.00 | 0.00 | 12.36 | -0.06 | 46.40 | 103 |
| BU-2 | 160 | 1.19 | 4.00 | 0.00 | 9.24 | -0.32 | 117.55 | 116 |
| BU-3 | 160 | 1.54 | 6.00 | 0.00 | 4.67 | -0.44 | 38.62 | 152 |
| BU-5 | 160 | 2.16 | 9.00 | 0.00 | 19.58 | -0.11 | 271.15 | 88 |
| IV-4 | 160 | 0.04 | 1.00 | -1.00 | -0.26 | -3.80 | 6.53 | 160 |
| vcases | 240 | 0.65 | 6.00 | -2.00 | 4.87 | -28.06 | 66.99 | 106 |
| base | 520 | 1.13 | 9.00 | -2.00 | 6.79 | -28.06 | 271.15 | 360 |
| optimized | 520 | 1.34 | 8.00 | -2.00 | 7.70 | -3.80 | 194.98 | 365 |

Year-0 events, base scenario, 100 paths, all 52 cases. Source: tables/Z_year0_events_base.csv.

| event | plan | year0_path_years | path_years_in_year0 |
|---|---|---|---|
| income_cap_binding | optimized | 0 | 5200 |
| income_cap_binding | base | 100 | 5200 |
| income_cap_conv_cut | optimized | 0 | 5200 |
| income_cap_conv_cut | base | 0 | 5200 |
| rmd_over_cap | optimized | 0 | 5200 |
| rmd_over_cap | base | 0 | 5200 |
| topup_any | optimized | 2780 | 5200 |
| topup_any | base | 2256 | 5200 |
| deposit | optimized | 2398 | 5200 |
| deposit | base | 2839 | 5200 |

Event sizes (real dollars per path-year), base scenario, 100 paths, V0: year 0 against later years. Source: tables/Z_event_sizes_base.csv.

| plan | event | years | path_years | under_100_pct | under_1000_pct | median_usd | p90_usd |
|---|---|---|---|---|---|---|---|
| base | cap_cut_then_topup_pretax | later | 1394 | 12.55 | 52.08 | 916.05 | 5438.43 |
| base | cap_cut_then_topup_pretax | year0 | 52 | 100.00 | 100.00 | 17.31 | 17.31 |
| base | deposit | later | 60853 | 1.35 | 11.19 | 7355.18 | 33738.77 |
| base | deposit | year0 | 2839 | 31.77 | 51.57 | 783.25 | 9259.78 |
| base | hsa_cap_shares | later | 1423 | 1.62 | 17.99 | 3939.35 | 15620.78 |
| base | hsa_cap_topup | later | 347 | 2.31 | 27.67 | 2135.51 | 6842.59 |
| base | income_cap_binding | later | 44808 | 0.59 | 7.04 | 12384.82 | 68921.87 |
| base | income_cap_binding | year0 | 100 | 100.00 | 100.00 | 17.31 | 17.31 |
| base | rmd_over_cap | later | 24868 | 0.39 | 3.77 | 16914.09 | 50412.79 |
| base | topup_any | later | 79561 | 1.11 | 7.34 | 14521.21 | 38381.15 |
| base | topup_any | year0 | 2256 | 26.02 | 84.18 | 294.11 | 1626.81 |
| base | topup_pretax | later | 36664 | 0.57 | 3.40 | 16063.85 | 34756.87 |
| base | topup_pretax | year0 | 409 | 44.99 | 92.42 | 125.48 | 740.89 |
| base | topup_roth | later | 19575 | 0.10 | 0.91 | 33510.43 | 43037.66 |
| optimized | cap_cut_then_topup_pretax | later | 1392 | 13.94 | 53.30 | 916.05 | 4611.19 |
| optimized | deposit | later | 51072 | 1.80 | 13.09 | 6224.14 | 33689.50 |
| optimized | deposit | year0 | 2398 | 47.62 | 93.33 | 106.88 | 717.77 |
| optimized | hsa_cap_shares | later | 1145 | 2.10 | 19.21 | 3648.03 | 14174.34 |
| optimized | hsa_cap_topup | later | 348 | 2.59 | 27.87 | 2028.52 | 6297.80 |
| optimized | income_cap_binding | later | 49998 | 0.76 | 6.04 | 14623.42 | 67800.81 |
| optimized | income_cap_conv_cut | later | 15286 | 1.37 | 7.80 | 8820.29 | 38002.77 |
| optimized | rmd_over_cap | later | 23311 | 0.34 | 3.51 | 18537.95 | 51898.71 |
| optimized | topup_any | later | 89450 | 1.21 | 7.12 | 13234.80 | 37413.98 |
| optimized | topup_any | year0 | 2780 | 19.96 | 67.30 | 518.39 | 2470.26 |
| optimized | topup_pretax | later | 50025 | 0.60 | 4.39 | 12273.93 | 31009.21 |
| optimized | topup_pretax | year0 | 1616 | 27.66 | 79.08 | 295.86 | 1908.38 |
| optimized | topup_roth | later | 25594 | 0.10 | 0.95 | 28478.16 | 42104.61 |
