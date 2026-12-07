## A. What ran (full married grid, pooled with the IV-1 pilot)

Feasibility by spec and arm (tables_full/A_feasibility_by_spec.csv):

| spec | arm | cases | ok | owl_failed | failed_draws | probe_share_min | probe_share_max | fail_infeasible | fail_loop_not_settled | funded_ratio_min | funded_ratio_max |
|---|---|---|---|---|---|---|---|---|---|---|---|
| IV-1 | M1 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.04 | 0.69 |
| IV-1 | single | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.04 | 0.69 |
| IV-1 | S2 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.04 | 0.69 |
| IV-1 | S2-60 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.04 | 0.69 |
| IV-1 | S1 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.04 | 0.69 |
| IV-1 | xmax167 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.04 | 0.69 |
| BU-4 | M1 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.67 | 0.74 |
| BU-4 | single | 4 | 4 | 0 |  | - | - | 0 | 0 | 0.71 | 0.74 |
| BU-4 | S2 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.67 | 0.74 |
| BU-4 | S2-60 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.67 | 0.74 |
| BU-4 | S1 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.67 | 0.74 |
| IV-2 | M1 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.27 | 0.65 |
| IV-2 | single | 4 | 4 | 0 |  | - | - | 0 | 0 | 0.27 | 0.65 |
| IV-2 | S2 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.27 | 0.65 |
| IV-2 | S2-60 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.27 | 0.65 |
| IV-2 | S1 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.27 | 0.65 |
| IV-3 | M1 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.24 | 0.69 |
| IV-3 | single | 4 | 4 | 0 |  | - | - | 0 | 0 | 0.28 | 0.66 |
| IV-3 | S2 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.24 | 0.69 |
| IV-3 | S2-60 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.24 | 0.69 |
| IV-3 | S1 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.24 | 0.69 |
| IV-5 | M1 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.24 | 0.65 |
| IV-5 | single | 4 | 4 | 0 |  | - | - | 0 | 0 | 0.24 | 0.50 |
| IV-5 | S2 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.24 | 0.65 |
| IV-5 | S2-60 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.24 | 0.65 |
| IV-5 | S1 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.24 | 0.65 |
| IV-7 | M1 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.05 | 0.72 |
| IV-7 | single | 4 | 4 | 0 |  | - | - | 0 | 0 | 0.28 | 0.72 |
| IV-7 | S2 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.05 | 0.72 |
| IV-7 | S2-60 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.05 | 0.72 |
| IV-7 | S1 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.05 | 0.72 |
| BR-7 | M1 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.31 | 0.70 |
| BR-7 | single | 4 | 4 | 0 |  | - | - | 0 | 0 | 0.31 | 0.64 |
| BR-7 | S2 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.31 | 0.70 |
| BR-7 | S2-60 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.31 | 0.70 |
| BR-7 | S1 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.31 | 0.70 |
| SR-2 | M1 | 8 | 6 | 2 | r0 r4 | 0.999 | 1.005 | 0 | 2 | 0.85 | 0.90 |
| SR-2 | single | 4 | 0 | 4 | r0 r1 r2 r3 | 0.961 | 1.002 | 3 | 1 | 0.88 | 0.89 |
| SR-2 | S2 | 6 | 1 | 5 | r1 r2 r5 r6 r7 | 0.979 | 1.008 | 0 | 5 | 0.85 | 0.90 |
| SR-2 | S2-60 | 6 | 6 | 0 |  | - | - | 0 | 0 | 0.85 | 0.90 |
| SR-2 | S1 | 6 | 2 | 4 | r1 r5 r6 r7 | 0.992 | 1.008 | 0 | 4 | 0.85 | 0.90 |
| SR-3 | M1 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.79 | 0.84 |
| SR-3 | single | 4 | 0 | 4 | r0 r1 r2 r3 | 0.992 | 1.004 | 2 | 2 | 0.79 | 0.84 |
| SR-3 | S2 | 8 | 3 | 5 | r1 r2 r3 r6 r7 | 0.977 | 1.012 | 1 | 4 | 0.79 | 0.84 |
| SR-3 | S2-60 | 8 | 8 | 0 |  | - | - | 0 | 0 | 0.79 | 0.84 |
| SR-3 | S1 | 8 | 6 | 2 | r2 r7 | 0.988 | 1.001 | 1 | 1 | 0.79 | 0.84 |
| SR-1 | M1 | 8 | 0 | 8 | r0 r1 r2 r3 r4 r5 r6 r7 | 0.495 | 0.822 | 8 | 0 | 1.25 | 3.94 |
| SR-1 | single | 4 | 0 | 4 | r0 r1 r2 r3 | 0.520 | 0.801 | 4 | 0 | 1.25 | 3.94 |
| SR-5 | M1 | 8 | 0 | 8 | r0 r1 r2 r3 r4 r5 r6 r7 | 0.456 | 0.797 | 8 | 0 | 1.78 | 5.55 |
| SR-5 | single | 4 | 0 | 4 | r0 r1 r2 r3 | 0.500 | 0.757 | 4 | 0 | 1.78 | 2.52 |
| SR-7 | M1 | 8 | 0 | 8 | r0 r1 r2 r3 r4 r5 r6 r7 | 0.582 | 0.760 | 8 | 0 | 1.59 | 2.43 |
| SR-7 | single | 4 | 0 | 4 | r0 r1 r2 r3 | 0.562 | 0.647 | 4 | 0 | 1.85 | 2.43 |

Convergence (tables_full/A_convergence.csv):

| arm | plan | plans | conv_oscillatory | conv_max iteration | conv_monotonic | gap_pct_max |
|---|---|---|---|---|---|---|
| M1 | optimized | 70 | 63 | 5.00 | 2.00 | 0.47 |
| M1 | base | 70 | 70 | - | - | 0.20 |
| S1 | optimized | 64 | 59 | - | 5.00 | 0.33 |
| S1 | base | 64 | 63 | - | 1.00 | 1.18 |
| S2 | optimized | 60 | 51 | 5.00 | 4.00 | 0.57 |
| S2 | base | 60 | 59 | - | 1.00 | 0.97 |
| S2-60 | optimized | 70 | 65 | 2.00 | 3.00 | 0.28 |
| S2-60 | base | 70 | 70 | - | - | 0.17 |
| single | optimized | 32 | 28 | 3.00 | 1.00 | 0.20 |
| single | base | 32 | 31 | 1.00 | - | 0.17 |
| xmax167 | optimized | 8 | 6 | 2.00 | - | 2.50 |
| xmax167 | base | 8 | 8 | - | - | 0.10 |

Cells (tables_full/A_cell_counts.csv):

| set | set_raw | bank | status | cells |
|---|---|---|---|---|
| m1 | full_m1 | mc100 | ok | 13330 |
| m1 | full_m1 | mc100 | skipped | 682 |
| m1 | full_m1 | s1001x1000 | ok | 4960 |
| m1 | full_m1 | s1001x1000 | skipped | 62 |
| m1 | m1 | mc100 | ok | 1720 |
| m1 | m1 | mc100 | skipped | 88 |
| m1 | m1 | s1001x1000 | ok | 640 |
| m1 | m1 | s1001x1000 | skipped | 8 |
| s1 | full_s1 | mc100 | ok | 336 |
| s1 | s1 | mc100 | ok | 48 |
| s2 | full_s2 | mc100 | ok | 480 |
| s2 | full_s2 | s1001x1000 | ok | 16 |
| s2 | full_s2_base | mc100 | ok | 264 |
| s2 | s2 | mc100 | ok | 480 |
| s2 | s2 | s1001x1000 | ok | 16 |
| s2_60 | full_s2_60 | mc100 | ok | 372 |
| s2_60 | s2_60 | mc100 | ok | 48 |
| s2_dir | full_s2_dir | s1001x1000 | ok | 32 |
| s2_dir | s2_dir | s1001x1000 | ok | 32 |
| side_e1 | side_e1 | mc100 | ok | 1820 |
| side_e1 | side_e1 | s1001x1000 | ok | 104 |
| side_vm | side_vm | mc100 | ok | 2600 |
| side_vm | side_vm | s1001x1000 | ok | 260 |
| single_version | full_single_version | mc100 | ok | 2640 |
| single_version | single_version | mc100 | ok | 880 |
| xmax167 | xmax167 | mc100 | ok | 16 |

Truth cells (tables_full/A_truth_counts.csv):

| source | set | set_raw | cfg | status | cells |
|---|---|---|---|---|---|
| broad | broad_truth | broad_truth | F03 | ok | 1144 |
| broad | broad_truth | broad_truth | today | ok | 94 |
| married | truth_m1_f03 | full_truth_m1_f03 | F03 | ok | 1240 |
| married | truth_m1_f03 | truth_m1_f03 | F03 | ok | 160 |
| married | truth_m1_today | full_truth_m1_today | today | ok | 30 |
| married | truth_m1_today | truth_m1_today | today | ok | 16 |
| married | truth_s1 | full_truth_s1 | F03 | ok | 112 |
| married | truth_s1 | truth_s1 | F03 | ok | 16 |
| married | truth_s2 | full_truth_s2 | F03 | ok | 160 |
| married | truth_s2 | full_truth_s2_base | F03 | ok | 88 |
| married | truth_s2 | truth_s2 | F03 | ok | 160 |
| married | truth_s2_60 | full_truth_s2_60 | F03 | ok | 124 |
| married | truth_s2_60 | truth_s2_60 | F03 | ok | 16 |
| married | truth_single_version | full_truth_single_version | F03 | ok | 480 |
| married | truth_single_version | truth_single_version | F03 | ok | 160 |
| married | truth_xmax167 | truth_xmax167 | F03 | ok | 8 |

Plan shape by spec, optimized plans (tables_full/A_plan_shape_by_spec.csv):

| spec | records | funded_ratio_min | funded_ratio_max | conv_years_median | conv_years_at_cap_median | conv_total_real_median | conv_total_real_max | conv_valley_share_median | valley_years_median | roth_floor_max_real_max | roth_floor_share_of_roth_max | pre65_gap_vs_record_min | pre65_gap_vs_record_max | pre65_married_increment_max | plan_years_min | plan_years_max |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| IV-1 | 8 | 0.04 | 0.69 | 9.50 | 8.00 | 757802.50 | 1887476.29 | 92.41 | 8.50 | 409203.69 | 0.96 | 14608.80 | 31652.40 | 19478.40 | 34 | 36 |
| BU-4 | 8 | 0.67 | 0.74 | 1.00 | 0.00 | 19506.03 | 59153.27 | 0.00 | 0.00 | 64381.86 | 0.04 | 0.00 | 4869.60 | 4869.60 | 26 | 29 |
| IV-2 | 8 | 0.27 | 0.65 | 21.00 | 6.00 | 1091355.60 | 1648685.24 | 21.73 | 2.00 | 409203.69 | 0.92 | 4869.60 | 14608.80 | 12174.00 | 32 | 32 |
| IV-3 | 8 | 0.24 | 0.69 | 15.50 | 7.50 | 968095.50 | 1564577.08 | 10.34 | 1.00 | 409203.69 | 0.97 | 0.00 | 9739.20 | 9739.20 | 31 | 31 |
| IV-5 | 8 | 0.24 | 0.65 | 27.00 | 7.00 | 859540.71 | 1082264.54 | 80.52 | 9.00 | 405234.77 | 0.93 | 14608.80 | 34087.20 | 21913.20 | 34 | 36 |
| IV-7 | 8 | 0.05 | 0.72 | 12.00 | 8.50 | 912569.62 | 1440906.86 | 81.84 | 9.00 | 409203.69 | 0.89 | 17043.60 | 34087.20 | 21913.20 | 34 | 36 |
| BR-7 | 8 | 0.31 | 0.70 | 9.00 | 5.50 | 667884.79 | 1344863.37 | 43.77 | 3.00 | 409203.69 | 0.99 | 19478.40 | 29217.60 | 19478.40 | 35 | 35 |
| SR-2 | 6 | 0.85 | 0.90 | 6.00 | 1.00 | 297344.69 | 343322.68 | 75.36 | 4.00 | 299019.00 | 0.88 | 0.00 | 19478.40 | 14608.80 | 30 | 33 |
| SR-3 | 8 | 0.79 | 0.84 | 6.00 | 1.00 | 324822.48 | 353777.35 | 68.98 | 3.00 | 304014.80 | 0.97 | 0.00 | 9739.20 | 9739.20 | 30 | 33 |

Option B Social Security against the record (tables_full/A_ss_option_b_by_spec.csv):

| spec | records | gap_years_max | records_with_gap_years | lifetime_pct_min | lifetime_pct_median | lifetime_pct_max | largest_year_short_max |
|---|---|---|---|---|---|---|---|
| IV-1 | 8 | 4 | 6 | -4.04 | -0.32 | -0.29 | 26916.79 |
| BU-4 | 8 | 3 | 4 | -4.27 | -0.93 | 0.01 | 26240.16 |
| IV-2 | 8 | 4 | 7 | -5.14 | -1.70 | -0.85 | 41041.30 |
| IV-3 | 8 | 4 | 6 | -4.72 | -2.42 | -1.37 | 51348.26 |
| IV-5 | 8 | 4 | 7 | -2.29 | -0.80 | -0.30 | 19426.29 |
| IV-7 | 8 | 4 | 7 | -3.19 | -1.03 | -0.31 | 23796.60 |
| BR-7 | 8 | 4 | 4 | -3.50 | -1.59 | -1.03 | 42148.11 |
| SR-2 | 6 | 4 | 5 | -4.14 | -2.48 | -0.29 | 36320.50 |
| SR-3 | 8 | 4 | 6 | -6.55 | -2.93 | -2.56 | 53052.22 |

Survivor Social Security against the record (tables_full/A_survivor_ss_by_spec.csv):

| arm | spec | cases | owl_minus_record_pct_min | owl_minus_record_pct_median | owl_minus_record_pct_max | n_d_min | n_d_max | survivor_years_min | survivor_years_max |
|---|---|---|---|---|---|---|---|---|---|
| S2 | IV-1 | 8 | -29.08 | -3.33 | 0.01 | 24 | 26 | 10 | 10 |
| S2 | BU-4 | 8 | -33.34 | -32.83 | -32.61 | 16 | 19 | 10 | 10 |
| S2 | IV-2 | 8 | -31.08 | -0.01 | -0.00 | 22 | 22 | 10 | 10 |
| S2 | IV-3 | 8 | -30.30 | -14.85 | 0.01 | 21 | 21 | 10 | 10 |
| S2 | IV-5 | 8 | -27.62 | -10.89 | 0.02 | 24 | 26 | 10 | 10 |
| S2 | IV-7 | 8 | -25.85 | -15.54 | 0.00 | 24 | 26 | 10 | 10 |
| S2 | BR-7 | 8 | -28.25 | -2.70 | 1.03 | 25 | 25 | 10 | 10 |
| S2 | SR-2 | 1 | -13.90 | -13.90 | -13.90 | 21 | 21 | 10 | 10 |
| S2 | SR-3 | 3 | -25.55 | -20.89 | -11.57 | 20 | 23 | 10 | 10 |
| S1 | IV-1 | 8 | -29.08 | -3.33 | 0.01 | 24 | 29 | 6 | 10 |
| S1 | BU-4 | 8 | -33.34 | -32.83 | -32.61 | 16 | 23 | 6 | 10 |
| S1 | IV-2 | 8 | -31.08 | -0.01 | -0.00 | 22 | 26 | 6 | 10 |
| S1 | IV-3 | 8 | -30.30 | -14.85 | 0.01 | 21 | 25 | 6 | 10 |
| S1 | IV-5 | 8 | -27.62 | -10.89 | 0.02 | 24 | 30 | 6 | 10 |
| S1 | IV-7 | 8 | -25.85 | -15.54 | 0.00 | 25 | 30 | 6 | 10 |
| S1 | BR-7 | 8 | -28.98 | -2.87 | 0.01 | 25 | 29 | 6 | 10 |
| S1 | SR-2 | 2 | -13.90 | -6.94 | 0.02 | 22 | 24 | 9 | 9 |
| S1 | SR-3 | 6 | -26.23 | -20.54 | -0.00 | 22 | 25 | 6 | 10 |

Roth retainer, replay counter (tables_full/A_retainer_breach.csv):

| set | variant | plan | cells | paths | path_years | breach_py | breach_paths | breach_usd_real | need_years | breach_pct_py | breach_pct_paths | breach_usd_pct_need |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| m1 | V0 | base | 700 | 70000 | 2288000 | 0 | 0 | 0.00 | 244722873139.00 | 0.00 | 0.00 | 0.00 |
| m1 | V0 | optimized | 700 | 70000 | 2288000 | 268 | 184 | 3630550.84 | 244722873139.00 | 0.01 | 0.26 | 0.00 |
| m1 | V6 | base | 700 | 70000 | 2288000 | 0 | 0 | 0.00 | 244722873139.00 | 0.00 | 0.00 | 0.00 |
| m1 | V6 | optimized | 700 | 70000 | 2288000 | 25069 | 6246 | 770798711.86 | 244722873139.00 | 1.10 | 8.92 | 0.31 |
| m1 | V7 | base | 700 | 70000 | 2288000 | 0 | 0 | 0.00 | 244722873139.00 | 0.00 | 0.00 | 0.00 |
| m1 | V7 | optimized | 700 | 70000 | 2288000 | 3046 | 1259 | 69393918.17 | 244722873139.00 | 0.13 | 1.80 | 0.03 |
| m1 | VM5 | base | 700 | 70000 | 2288000 | 0 | 0 | 0.00 | 244722873139.00 | 0.00 | 0.00 | 0.00 |
| m1 | VM5 | optimized | 700 | 70000 | 2288000 | 268 | 186 | 3698089.14 | 244722873139.00 | 0.01 | 0.27 | 0.00 |
| s2 | V0 | base | 204 | 20400 | 648500 | 0 | 0 | 0.00 | 80759514885.50 | 0.00 | 0.00 | 0.00 |
| s2 | V0 | optimized | 204 | 20400 | 648500 | 134 | 77 | 2516244.40 | 80759514885.50 | 0.02 | 0.38 | 0.00 |
| s2 | V7 | base | 204 | 20400 | 648500 | 0 | 0 | 0.00 | 80759514885.50 | 0.00 | 0.00 | 0.00 |
| s2 | V7 | optimized | 204 | 20400 | 648500 | 265 | 151 | 4434775.49 | 80759514885.50 | 0.04 | 0.74 | 0.01 |
| side_e1 | V0 | base | 520 | 52000 | 1533000 | 0 | 0 | 0.00 | 104592239091.00 | 0.00 | 0.00 | 0.00 |
| side_e1 | V0 | optimized | 520 | 52000 | 1533000 | 161 | 156 | 107683.52 | 104592239091.00 | 0.01 | 0.30 | 0.00 |
| side_e1 | V6 | base | 52 | 5200 | 153300 | 0 | 0 | 0.00 | 10459223909.10 | 0.00 | 0.00 | 0.00 |
| side_e1 | V6 | optimized | 52 | 5200 | 153300 | 631 | 126 | 3642511.73 | 10459223909.10 | 0.41 | 2.42 | 0.03 |
| side_e1 | V7 | base | 52 | 5200 | 153300 | 0 | 0 | 0.00 | 10459223909.10 | 0.00 | 0.00 | 0.00 |
| side_e1 | V7 | optimized | 52 | 5200 | 153300 | 18 | 18 | 11435.95 | 10459223909.10 | 0.01 | 0.35 | 0.00 |
| side_vm | VM5 | base | 520 | 52000 | 1533000 | 0 | 0 | 0.00 | 104592239091.00 | 0.00 | 0.00 | 0.00 |
| side_vm | VM5 | optimized | 520 | 52000 | 1533000 | 161 | 156 | 107683.52 | 104592239091.00 | 0.01 | 0.30 | 0.00 |
| single_version | V0 | base | 320 | 32000 | 1064000 | 0 | 0 | 0.00 | 119524887025.00 | 0.00 | 0.00 | 0.00 |
| single_version | V0 | optimized | 320 | 32000 | 1064000 | 155 | 78 | 3376477.43 | 119524887025.00 | 0.01 | 0.24 | 0.00 |
| single_version | V6 | base | 320 | 32000 | 1064000 | 0 | 0 | 0.00 | 119524887025.00 | 0.00 | 0.00 | 0.00 |
| single_version | V6 | optimized | 320 | 32000 | 1064000 | 9101 | 2458 | 305048501.14 | 119524887025.00 | 0.86 | 7.68 | 0.26 |
| single_version | V7 | base | 320 | 32000 | 1064000 | 0 | 0 | 0.00 | 119524887025.00 | 0.00 | 0.00 | 0.00 |
| single_version | V7 | optimized | 320 | 32000 | 1064000 | 1215 | 571 | 16371097.97 | 119524887025.00 | 0.11 | 1.78 | 0.01 |
| single_version | VM5 | base | 320 | 32000 | 1064000 | 0 | 0 | 0.00 | 119524887025.00 | 0.00 | 0.00 | 0.00 |
| single_version | VM5 | optimized | 320 | 32000 | 1064000 | 154 | 78 | 3365081.91 | 119524887025.00 | 0.01 | 0.24 | 0.00 |

Summary (tables_full/A_summary.json): {"records_by_arm": {"M1": {"ok": 70, "owl_failed": 26}, "single": {"ok": 32, "owl_failed": 20}, "S2": {"ok": 60, "owl_failed": 10}, "S2-60": {"ok": 70, "owl_failed": 0}, "S1": {"ok": 64, "owl_failed": 6}, "xmax167": {"ok": 8, "owl_failed": 0}}, "m1_ok_records": 70, "m1_ok_by_spec": {"BR-7": 8, "BU-4": 8, "IV-1": 8, "IV-2": 8, "IV-3": 8, "IV-5": 8, "IV-7": 8, "SR-2": 6, "SR-3": 8}, "max_iteration_plans": ["IV-1_r1@S2 optimized", "IV-1_r6@S2 optimized", "IV-1_r5@xmax167 optimized", "IV-1_r6@xmax167 optimized", "IV-2_r0 optimized", "SR-2_r1 optimized", "SR-2_r2 optimized", "SR-2_r3 optimized", "SR-3_r6 optimized", "BU-4_r1@single optimized", "BU-4_r1@single base", "BU-4_r2@single optimized", "BR-7_r1@single optimized", "IV-2_r3@S2 optimized", "SR-2_r3@S2 optimized", "SR-3_r5@S2 optimized", "SR-2_r3@S2-60 optimized", "SR-3_r6@S2-60 optimized"], "gap_pct_max_ok_plans": 2.4974188338576457, "optimized_below_base_beyond_gap": [{"case": "BU-4_r0", "optimized_minus_base_pct": -0.138}, {"case": "BU-4_r0@S2", "optimized_minus_base_pct": -0.554}, {"case": "BU-4_r0@S2-60", "optimized_minus_base_pct": -0.165}], "run_counts_full_totals": {"replay": {"cells": 23174, "finished": 23174, "status": {"ok": 22430, "skipped": 744}}, "truth F03": {"cells": 2204, "finished": 2204, "status": {"ok": 2204}}, "truth today": {"cells": 30, "finished": 30, "status": {"ok": 30}}}, "run_counts_tier2": {"complete": true, "totals": {"replay": {"cells": 2268, "finished": 2268, "status": {"ok": 2196, "skipped": 72}, "cell_s": 8428.2}, "truth F03": {"cells": 120, "finished": 120, "status": {"ok": 120}, "cell_s": 1335.0}, "truth today": {"cells": 12, "finished": 12, "status": {"ok": 12}, "cell_s": 861.7}}, "errors": {"log_error_lines_tier2": [], "tmp_files": [], "stray_files": [], "running_tier2_drivers_pid_files": []}}, "pins": {"replay_date_pin": {"2026-12-06": 31094}, "replay_rules_rev": {"2026-12-06b": 31094}, "truth_date_pin_married": {"2026-12-06": 2770}, "tier2_replay_ok_by_date_pin_rules_rev": {"2026-12-06 2026-12-06b": 2196}, "tier2_truth_ok_by_date_pin": {"2026-12-06": 132}, "all_ok_replay_cells": 33290, "all_married_truth_cells": 2902}, "state_tax_check": {"plans_with_state_tax": 512, "pass": 512, "states": ["CA", "FL", "MN", "NJ", "NV", "NY", "OR", "TN", "TX", "WA"], "pass_by_spec_arm": {"BR-7 M1": "16/16", "BR-7 S1": "16/16", "BR-7 S2": "16/16", "BR-7 S2-60": "16/16", "BR-7 single": "8/8", "BU-4 M1": "16/16", "BU-4 S1": "16/16", "BU-4 S2": "16/16", "BU-4 S2-60": "16/16", "BU-4 single": "8/8", "IV-2 M1": "16/16", "IV-2 S1": "16/16", "IV-2 S2": "16/16", "IV-2 S2-60": "16/16", "IV-2 single": "8/8", "IV-3 M1": "16/16", "IV-3 S1": "16/16", "IV-3 S2": "16/16", "IV-3 S2-60": "16/16", "IV-3 single": "8/8", "IV-5 M1": "16/16", "IV-5 S1": "16/16", "IV-5 S2": "16/16", "IV-5 S2-60": "16/16", "IV-5 single": "8/8", "IV-7 M1": "16/16", "IV-7 S1": "16/16", "IV-7 S2": "16/16", "IV-7 S2-60": "16/16", "IV-7 single": "8/8", "SR-2 M1": "12/12", "SR-2 S1": "4/4", "SR-2 S2": "2/2", "SR-2 S2-60": "12/12", "SR-3 M1": "16/16", "SR-3 S1": "12/12", "SR-3 S2": "6/6", "SR-3 S2-60": "16/16"}, "fidelity_max_abs_all": 0.002762, "owl_loop_lifetime_diff_pct_range": [-9e-05, 0.00079], "owl_loop_max_abs_year_diff_all": 0.267, "plain_lifetime_diff_pct_range": [-0.11972, 0.11427], "plain_max_abs_year_diff_all": 111.5964, "cases_without_state_tax": 0, "their_owl_state_tax_all_zero": true}, "gate_review": {"verdict": "strict gates fail on E3 (2 cells), E4 (4 plans) and E7 (15 cells); every failure is on Owl's side (its accepted loop iterate is off its own exact formulas) or in E7's harness tolerances (a 0.1% bequest floor and cent-exact pins); none points at the replay", "E3_failing": ["SR-2_r3@S2 base", "SR-2_r3@S2-60 base"], "E4_failing": ["BU-4_r0@single optimized", "BU-4_r1@single optimized", "BU-4_r1@single base", "BU-4_r2@single optimized"], "E4_failing_convergence": {"BU-4_r0@single optimized": "oscillatory (cycle length 3)", "BU-4_r1@single optimized": "max iteration", "BU-4_r1@single b
