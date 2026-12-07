## C. The paths V7 breaks (V7 fails, V0 funds), with V6's for contrast

Source: tables/C_breaks.csv (one row per path), tables/C_breaks_summary.csv.

| breaker | paths | base plan | vcases | IV-4 | BU | cases | class rule / tie / market | other variant funds | shortfall median % | shortfall max % | worst-year share median | worst-year share min | fail in last year | years before end max | first fail age median | tax minus V0, median yrs | tax minus V0, min yrs | V0 min ratio median |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V6 | 39 | 27 | 36 | 3 | 0 | 9 | 21 / 18 / 0 | 24 | 0.265 | 0.815 | 0.893 | 0.486 | 35 | 2 | 92.000 | 0.468 | 0.069 | 1.000 |
| V7 | 16 | 15 | 16 | 0 | 0 | 7 | 4 / 12 / 0 | 1 | 0.074 | 0.383 | 0.956 | 0.553 | 15 | 1 | 92.000 | 0.289 | 0.011 | 1.000 |

Counters on the break paths (number of paths where each fired at least once; median path-years). Source: tables/C_breaks_counters.csv.

| breaker | event | paths_V0 | paths_breaker | years_V0_median | years_breaker_median |
|---|---|---|---|---|---|
| V6 | topup_roth | 30 | 39 | 7.0 | 5.0 |
| V6 | roth_while_pretax_left | 0 | 39 | 0.0 | 5.0 |
| V6 | topup_pretax_in_room | 39 | 32 | 20.0 | 13.0 |
| V6 | topup_pretax_over_cap | 39 | 31 | 6.0 | 4.0 |
| V6 | topup_raised_income_over_cap | 39 | 31 | 6.0 | 4.0 |
| V6 | rmd_over_cap | 3 | 10 | 0.0 | 0.0 |
| V6 | income_cap_binding | 19 | 26 | 0.0 | 1.0 |
| V6 | cap_cut_then_topup_pretax | 3 | 13 | 0.0 | 0.0 |
| V6 | deposit | 29 | 28 | 1.0 | 1.0 |
| V7 | topup_roth | 12 | 16 | 6.5 | 6.5 |
| V7 | roth_while_pretax_left | 0 | 16 | 0.0 | 6.0 |
| V7 | topup_pretax_in_room | 16 | 16 | 20.0 | 22.5 |
| V7 | topup_pretax_over_cap | 16 | 9 | 5.5 | 1.0 |
| V7 | topup_raised_income_over_cap | 16 | 9 | 5.5 | 1.0 |
| V7 | rmd_over_cap | 2 | 3 | 0.0 | 0.0 |
| V7 | income_cap_binding | 9 | 10 | 1.0 | 1.0 |
| V7 | cap_cut_then_topup_pretax | 1 | 3 | 0.0 | 0.0 |
| V7 | deposit | 13 | 12 | 1.0 | 1.5 |

V7's break paths. Source: tables/C_breaks.csv.

| case | plan | scenario | path | class_vs_owl | owl_margin_pct | breaker_shortfall_pct | breaker_min_ratio | first_fail_age | years_before_end | other_variant_funds | tax_minus_V0_yrs | roth_empty_year_V0 | roth_empty_year_V7 | pretax_at_fail_start_V7 | tax_diff_before_fail_yrs | tax_diff_from_fail_yrs | income_over_cap_V0_yrs | income_over_cap_V7_yrs | years_L0_with_topup_V7 | years_with_topup_V7 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| demo | base | base | 26 | tie | 0.836 | 0.008 | 0.996 | 92.000 | 0.000 | 1.000 | 0.175 | -1 | -1.000 | 0.000 | 0.175 | 0.000 | 1.346 | 0.000 | 6.000 | 34.000 |
| demo | base | resampled_history | 38 | rule | 0.585 | 0.383 | 0.553 | 91.000 | 1.000 | 0.000 | 1.030 | -1 | 34.000 | 0.000 | 1.030 | 0.000 | 2.352 | 0.000 | 3.000 | 34.000 |
| demo | base | stress_inflation | 43 | tie | -0.024 | 0.194 | 0.929 | 92.000 | 0.000 | 0.000 | 0.011 | -1 | -1.000 | 0.000 | 0.011 | 0.000 | 2.287 | 0.004 | 13.000 | 33.000 |
| demo_maxspend | base | resampled_history | 58 | rule | 0.374 | 0.118 | 0.789 | 92.000 | 0.000 | 0.000 | 1.771 | -1 | 15.000 | 25607.882 | 1.807 | -0.036 | 2.631 | 5.370 | 14.000 | 34.000 |
| demo_ns42 | base | stress_early | 0 | tie | 1.026 | 0.066 | 0.966 | 92.000 | 0.000 | 0.000 | 0.532 | -1 | 10.000 | 15127.712 | 0.454 | 0.079 | 2.134 | 0.369 | 1.000 | 35.000 |
| demo_ns42 | base | stress_early | 56 | tie | 0.954 | 0.000 | 1.000 | 92.000 | 0.000 | 0.000 | 0.194 | -1 | -1.000 | 9382.544 | 0.154 | 0.040 | 2.320 | 0.014 | 1.000 | 34.000 |
| demo_ns42 | base | stress_healthcare | 34 | tie | 1.433 | 0.064 | 0.972 | 92.000 | 0.000 | 0.000 | 1.167 | -1 | 9.000 | 20212.409 | 1.029 | 0.138 | 2.821 | 0.968 | 0.000 | 33.000 |
| demo_ns46 | base | base | 54 | rule | 0.596 | 0.245 | 0.898 | 92.000 | 0.000 | 0.000 | 0.322 | -1 | -1.000 | 0.000 | 0.322 | 0.000 | 2.527 | 0.000 | 1.000 | 29.000 |
| demo_ns46 | base | higher_volatility | 99 | tie | 0.731 | 0.049 | 0.984 | 92.000 | 0.000 | 0.000 | 0.047 | -1 | -1.000 | 0.000 | 0.047 | 0.000 | 2.007 | 0.013 | 3.000 | 34.000 |
| demo_ns46 | base | resampled_history | 47 | tie | 0.595 | 0.012 | 0.990 | 92.000 | 0.000 | 0.000 | 1.154 | -1 | 11.000 | 23443.123 | 1.009 | 0.145 | 2.923 | 0.018 | 1.000 | 35.000 |
| demo_ns58 | optimized | base | 42 | tie | -0.049 | 0.168 | 0.791 | 92.000 | 0.000 | 0.000 | 0.284 | -1 | -1.000 | 0.000 | 0.284 | 0.000 | 0.725 | 0.050 | 7.000 | 34.000 |
| late_claim_62_70 | base | base | 81 | tie | 0.051 | 0.246 | 0.869 | 90.000 | 0.000 | 0.000 | 0.443 | -1 | 7.000 | 13058.824 | 0.389 | 0.054 | 2.374 | 1.718 | 0.000 | 21.000 |
| late_claim_62_70 | base | lower_returns | 40 | rule | 0.260 | 0.194 | 0.924 | 90.000 | 0.000 | 0.000 | 0.294 | -1 | 8.000 | 16635.220 | 0.219 | 0.075 | 2.327 | 1.573 | 0.000 | 20.000 |
| torpedo_maxspend | base | lower_returns | 41 | tie | 0.164 | 0.081 | 0.945 | 92.000 | 0.000 | 0.000 | 0.218 | -1 | 16.000 | 33039.078 | 0.190 | 0.029 | 0.997 | 0.879 | 0.000 | 15.000 |
| torpedo_maxspend | base | resampled_history | 96 | tie | 0.251 | 0.038 | 0.985 | 92.000 | 0.000 | 0.000 | 0.175 | -1 | 13.000 | 38258.355 | 0.137 | 0.039 | 1.865 | 1.889 | 9.000 | 19.000 |
| torpedo_maxspend | base | stress_healthcare | 4 | tie | 0.027 | 0.008 | 0.998 | 92.000 | 0.000 | 0.000 | 0.022 | -1 | -1.000 | 37837.542 | -0.007 | 0.029 | 0.591 | 0.499 | 4.000 | 14.000 |
