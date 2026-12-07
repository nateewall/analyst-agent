## H. On Owl's own mean path (52 cases x 2 plans). Source: topup/checks/out/meanpath_v0_v6_v7.json.

Summary. Source: tables/H_mean_path_summary.csv.

| variant | plan | rows | funded | heirs_err_pct_median | heirs_err_pct_min | heirs_err_pct_max | heirs_within_1pct | heirs_rows_compared | heirs_rule_sum | heirs_owl_sum |
|---|---|---|---|---|---|---|---|---|---|---|
| V0 | all | 104 | 104 | +0.017 | -0.315 | +0.533 | 100 | 100 | 72,849,205 | 72,841,818 |
| V0 | optimized | 52 | 52 | +0.017 | -0.255 | +0.533 | 50 | 50 | 37,651,753 | 37,637,337 |
| V0 | base | 52 | 52 | +0.017 | -0.315 | +0.299 | 50 | 50 | 35,197,452 | 35,204,481 |
| V6 | all | 104 | 104 | +0.017 | -0.545 | +0.533 | 100 | 100 | 72,835,279 | 72,841,818 |
| V6 | optimized | 52 | 52 | +0.017 | -0.545 | +0.533 | 50 | 50 | 37,644,660 | 37,637,337 |
| V6 | base | 52 | 52 | +0.017 | -0.499 | +0.299 | 50 | 50 | 35,190,619 | 35,204,481 |
| V7 | all | 104 | 104 | +0.017 | -0.545 | +0.533 | 100 | 100 | 72,835,529 | 72,841,818 |
| V7 | optimized | 52 | 52 | +0.017 | -0.545 | +0.533 | 50 | 50 | 37,644,785 | 37,637,337 |
| V7 | base | 52 | 52 | +0.017 | -0.499 | +0.299 | 50 | 50 | 35,190,744 | 35,204,481 |

Top-up events on the mean path, summed over the 104 rows. Source: tables/H_mean_path_events.csv.

| measure | V0 | V6 | V7 |
|---|---|---|---|
| rows | 104.00 | 104.00 | 104.00 |
| topup_any_rows | 68.00 | 68.00 | 68.00 |
| topup_pretax_rows | 33.00 | 0.00 | 2.00 |
| topup_roth_rows | 26.00 | 32.00 | 32.00 |
| topup_hsa_rows | 0.00 | 30.00 | 30.00 |
| roth_while_pretax_left_rows | 0.00 | 32.00 | 32.00 |
| topup_pretax_over_cap_rows | 33.00 | 0.00 | 0.00 |
| topup_pretax_in_room_rows | 28.00 | 0.00 | 2.00 |
| income_cap_binding_rows | 79.00 | 79.00 | 79.00 |
| cap_cut_then_topup_pretax_rows | 33.00 | 0.00 | 0.00 |
| topup_raised_income_over_cap_rows | 33.00 | 0.00 | 0.00 |
| topup_any_py | 801.00 | 714.00 | 714.00 |
| topup_pretax_py | 220.00 | 0.00 | 2.00 |
| topup_roth_py | 26.00 | 86.00 | 86.00 |
| topup_hsa_py | 0.00 | 79.00 | 77.00 |
| roth_while_pretax_left_py | 0.00 | 86.00 | 86.00 |
| topup_pretax_over_cap_py | 68.00 | 0.00 | 0.00 |
| topup_pretax_in_room_py | 160.00 | 0.00 | 2.00 |
| income_cap_binding_py | 717.00 | 929.00 | 929.00 |
| cap_cut_then_topup_pretax_py | 60.00 | 0.00 | 0.00 |
| topup_raised_income_over_cap_py | 72.00 | 0.00 | 0.00 |
| topup_any_usd | 349,709.21 | 424,467.75 | 423,597.82 |
| topup_pretax_usd | 290,704.06 | 0.00 | 3,062.16 |
| topup_roth_usd | 26,345.31 | 208,911.91 | 206,420.98 |
| topup_hsa_usd | 0.00 | 175,760.41 | 174,319.24 |
| roth_while_pretax_left_usd | 0.00 | 208,911.91 | 206,420.98 |
| topup_pretax_over_cap_usd | 258,030.55 | 0.00 | 0.00 |
| topup_pretax_in_room_usd | 32,672.01 | 0.00 | 3,062.16 |
| income_cap_binding_usd | 252,934.90 | 782,596.45 | 776,578.98 |
| cap_cut_then_topup_pretax_usd | 219,188.52 | 0.00 | 0.00 |
| topup_raised_income_over_cap_usd | 279,034.73 | 0.00 | 0.00 |

Rows whose heirs differ from V0's: V6 33, V7 33. Largest drop per variant. Source: tables/H_mean_path_changed_rows.csv.

| variant | case | plan | funds_v0 | funds_V6 | heirs_v0 | heirs_V6 | heirs_owl | funds_V7 | heirs_V7 | heirs_minus_v0 |
|---|---|---|---|---|---|---|---|---|---|---|
| V6 | BU-3_r1 | optimized | True | True | 555,088.37 | 553,476.36 | 556,508.42 | - | - | -1,612.01 |
| V7 | BU-3_r1 | optimized | True | - | 555,088.37 | - | 556,508.42 | True | 553,476.36 | -1,612.01 |

V0's rows match rerun/meanpath_v0.json: True.
