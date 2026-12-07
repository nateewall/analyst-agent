## E. Married against single, paired (T6)

b_m = 0.4402% (tables/B_bm.json). Pooled, 8 records x 10 scenarios x 2 plans x 100 paths (tables/E_t6_by_record.csv):

| side | plan | paths | fail_pct | owl_fail_pct | rf_0.1% | rf_0.1%_per100 | rf_bm | rf_bm_per100 | rfof | median_heirs_gap_pct |
|---|---|---|---|---|---|---|---|---|---|---|
| married | base | 8000 | 23.24 | 23.04 | 8 | 0.10 | 0 | 0.00 | 5 | -0.56 |
| married | optimized | 8000 | 21.96 | 21.31 | 41 | 0.51 | 9 | 0.11 | 3 | -3.04 |
| single version | base | 8000 | 29.60 | 28.41 | 71 | 0.89 | 18 | 0.23 | 2 | -0.79 |
| single version | optimized | 8000 | 25.98 | 24.95 | 72 | 0.90 | 23 | 0.29 | 8 | -4.02 |
| married | both | 16000 | 22.60 | 22.18 | 49 | 0.31 | 9 | 0.06 | 8 | -1.57 |
| single version | both | 16000 | 27.79 | 26.68 | 143 | 0.89 | 41 | 0.26 | 10 | -1.58 |

Married minus single, per 100 paths, record-cluster bootstrap 95% CI (tables/E_t6_diff_ci.csv):

| plan | measure | married_per100 | single_per100 | diff_per100 | lo | hi | married_count | single_count | records_married_higher | records_married_lower |
|---|---|---|---|---|---|---|---|---|---|---|
| both | rf_0.1% | 0.31 | 0.89 | -0.59 | -0.84 | -0.33 | 49 | 143 | 0 | 7 |
| both | rf_bm | 0.06 | 0.26 | -0.20 | -0.34 | -0.07 | 9 | 41 | 1 | 7 |
| both | fail | 22.60 | 27.79 | -5.19 | -7.44 | -2.78 | 3616 | 4446 | 1 | 7 |
| both | owl_fail | 22.18 | 26.68 | -4.51 | -6.59 | -2.39 | 3548 | 4269 | 0 | 8 |
| optimized | rf_0.1% | 0.51 | 0.90 | -0.39 | -0.79 | -0.03 | 41 | 72 | 3 | 4 |
| optimized | rf_bm | 0.11 | 0.29 | -0.17 | -0.44 | 0.01 | 9 | 23 | 2 | 5 |
| optimized | fail | 21.96 | 25.98 | -4.01 | -6.15 | -1.91 | 1757 | 2078 | 1 | 6 |
| optimized | owl_fail | 21.31 | 24.95 | -3.64 | -5.53 | -1.86 | 1705 | 1996 | 0 | 8 |
| base | rf_0.1% | 0.10 | 0.89 | -0.79 | -1.24 | -0.38 | 8 | 71 | 1 | 7 |
| base | rf_bm | 0.00 | 0.23 | -0.23 | -0.34 | -0.10 | 0 | 18 | 0 | 6 |
| base | fail | 23.24 | 29.60 | -6.36 | -8.86 | -3.52 | 1859 | 2368 | 0 | 8 |
| base | owl_fail | 23.04 | 28.41 | -5.38 | -7.76 | -2.80 | 1843 | 2273 | 0 | 6 |

Heirs gap to Owl (median over paths both fund), married minus single: +0.01 [-0.38, +0.63] points; by plan {"optimized": [0.973, 0.322, 1.458], "base": [0.227, -0.175, 0.591]}

T6 (tables/E_t6.json): {"band_b_m": 0.004401617089869743, "rule_fail_diff_per100_0.1%": [-0.5875, -0.8375, -0.33125], "rule_fail_diff_per100_b_m": [-0.2, -0.34375, -0.075], "married_rule_fail_0.1%": 49, "single_rule_fail_0.1%": 143, "married_rule_fail_b_m": 9, "single_rule_fail_b_m": 41, "heirs_gap_diff_pp_both_plans": [0.0051832430617126946, -0.3846755405820554, 0.6310702699399384], "heirs_gap_diff_pp_by_plan": {"optimized": [0.9733916972369245, 0.32209641525580146, 1.4579466278609639], "base": [0.22698733725933784, -0.17501707310192544, 0.5907591330138189]}, "median_heirs_gap_married_pct": -1.571291189095081, "median_heirs_gap_single_pct": -1.5764744321567936, "fires_rule_failure_ci_above_0": false, "fires_heirs_gap_worse_than_2pp": false, "T6_fires": false, "rule": "T6 fires if the record-cluster CI of (married - single) rule failures per 100 paths lies above 0, or the married heirs gap to Owl is more than 2 points worse than the single one"}

Per record (tables/E_t6_married_minus_single.csv):

| record | funded_ratio | rf_0.1%|married | rf_0.1%|single version | rf_bm|married | rf_bm|single version | fail_per100_diff | owl_fail_per100_diff | heirs_gap_diff_pp | median_heirs_married_vs_single_pct | n_gap_years | pre65_years | ss_married_minus_record_lifetime_pct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| IV-1_r0 | 0.59 | 22.00 | 28.00 | 7.00 | 8.00 | -9.55 | -9.10 | -0.96 | 97.18 | 0 | 3 | -0.29 |
| IV-1_r1 | 0.17 | 2.00 | 6.00 | 1.00 | 3.00 | 0.05 | -0.05 | -0.01 | 10.04 | 3 | 8 | -0.32 |
| IV-1_r2 | 0.69 | 8.00 | 19.00 | 0.00 | 4.00 | -8.70 | -7.80 | 1.29 | - | 1 | 5 | -0.48 |
| IV-1_r3 | 0.04 | 1.00 | 1.00 | 1.00 | 0.00 | -0.05 | -0.05 | -0.23 | 17.22 | 1 | 4 | -1.13 |
| IV-1_r4 | 0.52 | 7.00 | 25.00 | 0.00 | 12.00 | -7.10 | -6.25 | 0.79 | 57.44 | 4 | 7 | -4.04 |
| IV-1_r5 | 0.56 | 3.00 | 24.00 | 0.00 | 8.00 | -6.25 | -4.75 | 2.18 | 1234.55 | 3 | 7 | -0.33 |
| IV-1_r6 | 0.43 | 2.00 | 17.00 | 0.00 | 2.00 | -3.50 | -3.20 | -0.76 | 21.18 | 2 | 7 | -0.32 |
| IV-1_r7 | 0.36 | 4.00 | 23.00 | 0.00 | 4.00 | -6.40 | -4.85 | 0.24 | 35.30 | 0 | 3 | -0.32 |

Same path (tables/E_t6_same_path.csv):

| measure | both | married_only | single_only |
|---|---|---|---|
| rf_0.1% | 0 | 49 | 143 |
| rf_bm | 0 | 9 | 41 |
| fail | 3604 | 12 | 842 |
| owl_fail | 3542 | 6 | 727 |

Context, unpaired: IV-1 against IV-4 (tables/E_iv1_vs_iv4.csv):

| side | plan | paths | fail_pct | owl_fail_pct | rf_0.1% | rf_0.1%_per100 | rf_bm | rf_bm_per100 | rfof | median_heirs_gap_pct | funded_ratio_range |
|---|---|---|---|---|---|---|---|---|---|---|---|
| IV-1 married (M1) | base | 8000 | 23.24 | 23.04 | 8 | 0.10 | 0 | 0.00 | 5 | -0.56 | 0.04-0.69 |
| IV-1 married (M1) | optimized | 8000 | 21.96 | 21.31 | 41 | 0.51 | 9 | 0.11 | 3 | -3.04 | 0.04-0.69 |
| IV-1 single version | base | 8000 | 29.60 | 28.41 | 71 | 0.89 | 18 | 0.23 | 2 | -0.79 | 0.04-0.69 |
| IV-1 single version | optimized | 8000 | 25.98 | 24.95 | 72 | 0.90 | 23 | 0.29 | 8 | -4.02 | 0.04-0.69 |
| IV-4 single (broad) | base | 8000 | 2.42 | 2.40 | 0 | 0.00 | 0 | 0.00 | 1 | -0.38 | 0.00-0.34 |
| IV-4 single (broad) | optimized | 8000 | 2.31 | 2.17 | 7 | 0.09 | 1 | 0.01 | 0 | -1.48 | 0.00-0.34 |
| IV-1 married (M1) | both | 16000 | 22.60 | 22.18 | 49 | 0.31 | 9 | 0.06 | 8 | -1.57 | 0.04-0.69 |
| IV-1 single version | both | 16000 | 27.79 | 26.68 | 143 | 0.89 | 41 | 0.26 | 10 | -1.58 | 0.04-0.69 |
| IV-4 single (broad) | both | 16000 | 2.37 | 2.29 | 7 | 0.04 | 1 | 0.01 | 1 | -0.84 | 0.00-0.34 |
