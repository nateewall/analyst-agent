## G. Triggers and the adoption rule (full married grid)

Triggers (tables_full/G_triggers.json):

- T1 married: {"a_headroom_cut_path_years": 356625.0, "a_paths_x_head_years": 1694000.0, "a_pct": 21.05224321133412, "a_pct_by_plan": {"base": 14.6468, "optimized": 26.141313559322032}, "a_fires": true, "paths_with_cut": 62714, "paths": 140000, "b_rule_fail_pct_cut_0.1%": 0.14031954587492426, "b_rule_fail_pct_other_0.1%": 0.6974096214062055, "b_diff_pp_0.1%": [-0.5570900755312812, -0.7016535816067975, -0.4193898170006889], "b_ci_excludes_0_above_0.1%": false, "b_rule_fail_pct_cut_b_m": 0.011161782058232612, "b_rule_fail_pct_other_b_m": 0.10351163211965944, "b_diff_pp_b_m": [-0.09234985006142683, -0.13542806496359278, -0.05388427273990524], "b_ci_excludes_0_above_b_m": false, "b_heirs_gap_cut_pct": -2.998578334053481, "b_heirs_gap_other_pct": -2.400755152962042, "b_heirs_gap_cut_minus_other_pp": -0.5978231810914392, "b_fires": false, "T1_fires": false}
- T1 single versions: {"a_headroom_cut_path_years": 123853.0, "a_paths_x_head_years": 947000.0, "a_pct": 13.07845828933474, "a_pct_by_plan": {"base": 3.5711798839458413, "optimized": 24.509302325581395}, "a_fires": true, "paths_with_cut": 23282, "paths": 64000, "b_rule_fail_pct_cut_0.1%": 0.5068293101967185, "b_rule_fail_pct_other_0.1%": 1.0363966796011592, "b_diff_pp_0.1%": [-0.5295673694044407, -0.7219988392168839, -0.3484030773057506], "b_ci_excludes_0_above_0.1%": false, "b_rule_fail_pct_cut_b_m": 0.15462589124645648, "b_rule_fail_pct_other_b_m": 0.30453362149417945, "b_diff_pp_b_m": [-0.149907730247723, -0.2681580783107504, -0.04590986055066748], "b_ci_excludes_0_above_b_m": false, "b_heirs_gap_cut_pct": -3.9922358255358006, "b_heirs_gap_other_pct": -1.2903673316406405, "b_heirs_gap_cut_minus_other_pp": -2.70186849389516, "b_fires": true, "T1_fires": true}
- T1 single 52: {"a_headroom_cut_path_years": 188870.0, "a_paths_x_head_years": 999000.0, "a_pct": 18.905905905905907, "a_pct_by_plan": {"base": 14.562677484787018, "optimized": 23.137549407114623}, "a_fires": true, "paths_with_cut": 45866, "paths": 104000, "b_rule_fail_pct_cut_0.1%": 0.893908341691013, "b_rule_fail_pct_other_0.1%": 1.561908693707641, "b_diff_pp_0.1%": [-0.668000352016628, -1.0449455408488697, -0.3065950026435816], "b_ci_excludes_0_above_0.1%": false, "b_rule_fail_pct_cut_b_m": 0.32049884445994853, "b_rule_fail_pct_other_b_m": 0.5229297829153335, "b_diff_pp_b_m": [-0.20243093845538498, -0.39276364167234923, -0.01564724266960216], "b_ci_excludes_0_above_b_m": false, "b_heirs_gap_cut_pct": -3.536298741311772, "b_heirs_gap_other_pct": -3.2317074346418395, "b_heirs_gap_cut_minus_other_pp": -0.3045913066699324, "b_fires": false, "T1_fires": false}
- T2 married: {"optimized": {"paths": 70000, "paths_with_tier_above_pct": 11.657142857142858, "usd_years_of_need_per_path": 0.05152206614124507, "path_years": 60343, "usd_total": 382912006.45000005, "fires": true}, "both": {"paths": 140000, "paths_with_tier_above_pct": 16.099285714285713, "usd_years_of_need_per_path": 0.07334971591040962, "path_years": 169335, "usd_total": 1075854089.53, "fires": true}, "T2_fires": true}
- T2 single versions: {"optimized": {"paths": 32000, "paths_with_tier_above_pct": 89.134375, "usd_years_of_need_per_path": 0.15766796227976573, "path_years": 198065, "usd_total": 560120486.1899999, "fires": true}, "both": {"paths": 64000, "paths_with_tier_above_pct": 81.47031249999999, "usd_years_of_need_per_path": 0.15357249348752844, "path_years": 396214, "usd_total": 1087445188.0, "fires": true}, "T2_fires": true}
- T2 single 52: {"optimized": {"paths": 52000, "paths_with_tier_above_pct": 13.892307692307693, "usd_years_of_need_per_path": 0.03759000435160936, "path_years": 42372, "usd_total": 125394228.52, "fires": true}, "both": {"paths": 104000, "paths_with_tier_above_pct": 15.4, "usd_years_of_need_per_path": 0.04817096503774406, "path_years": 102515, "usd_total": 308915687.59, "fires": true}, "T2_fires": true}
- T5: fires=False; T6: fires=False

By spec (tables_full/G_triggers_by_spec.csv):

| spec | T1_a_pct | T1_a_fires | T1_b_diff_pp_0.1% | T1_b_lo_0.1% | T1_b_hi_0.1% | T1_b_heirs_cut_minus_other_pp | T1_b_fires | T1_fires | T2_paths_with_tier_above_pct_opt | T2_usd_years_per_path_opt | T2_fires |
|---|---|---|---|---|---|---|---|---|---|---|---|
| IV-1 | 25.41 | True | -0.30 | -0.68 | -0.06 | -0.64 | False | False | 14.07 | 0.07 | True |
| BU-4 | 19.89 | True | -0.29 | -0.53 | -0.03 | -0.16 | False | False | 10.67 | 0.02 | True |
| IV-2 | 14.62 | True | -0.69 | -1.11 | -0.29 | 0.52 | False | False | 14.50 | 0.06 | True |
| IV-3 | 13.03 | True | -0.81 | -1.33 | -0.30 | -0.29 | False | False | 16.31 | 0.07 | True |
| IV-5 | 22.73 | True | -0.49 | -0.68 | -0.29 | -1.10 | True | True | 13.53 | 0.06 | True |
| IV-7 | 19.31 | True | -0.23 | -0.64 | 0.09 | -1.43 | True | True | 14.74 | 0.08 | True |
| BR-7 | 24.21 | True | -1.27 | -1.59 | -0.98 | 2.16 | False | False | 9.32 | 0.06 | True |
| SR-2 | 20.72 | True | -0.28 | -0.46 | -0.09 | 2.37 | False | False | 5.20 | 0.02 | True |
| SR-3 | 23.68 | True | -0.43 | -0.64 | -0.23 | 6.37 | False | False | 4.95 | 0.02 | False |

Adoption (tables_full/G_adoption.csv, G_adoption.json):

- **married:VM1** (140000 paths): 0.1%: V0 627 -> 625, r=3, k=1, p=0.625, reduction 0.3%, change/100 -0.001 [-0.004, +0.001], item 2 fails; b_m: V0 87 -> 87, r=0, k=0, p=1, reduction 0.0%, change/100 +0.000 [+0.000, +0.000], item 2 fails; trigger fired: False; cells >2 pts worse: 0 (worst +1.00); heirs median change +0.029%; direction (1,000 paths): 26.64% -> 26.63% ok=True; roth_while_pretax_left path-years 0; adopt: {'0.1%': False, 'b_m': False}
- **married:VM4** (70000 paths): 0.1%: V0 426 -> 426, r=0, k=0, p=1, reduction 0.0%, change/100 +0.000 [+0.000, +0.000], item 2 fails; b_m: V0 67 -> 67, r=0, k=0, p=1, reduction 0.0%, change/100 +0.000 [+0.000, +0.000], item 2 fails; trigger fired: True; cells >2 pts worse: 0 (worst +0.00); heirs median change +0.000%; direction (1,000 paths): 26.09% -> 26.09% ok=True; roth_while_pretax_left path-years 0; adopt: {'0.1%': False, 'b_m': False}
- **married:VM5** (140000 paths): 0.1%: V0 627 -> 615, r=26, k=14, p=0.0807, reduction 1.9%, change/100 -0.009 [-0.019, +0.001], item 2 fails; b_m: V0 87 -> 83, r=4, k=0, p=0.125, reduction 4.6%, change/100 -0.003 [-0.006, +0.000], item 2 fails; trigger fired: None; cells >2 pts worse: 0 (worst +1.00); heirs median change +0.016%; direction (1,000 paths): 26.64% -> 26.63% ok=True; roth_while_pretax_left path-years 0; adopt: {'0.1%': False, 'b_m': False}
- **married:V6** (140000 paths): 0.1%: V0 627 -> 342, r=327, k=42, p=7.83e-56, reduction 45.5%, change/100 -0.204 [-0.254, -0.155], item 2 ok; b_m: V0 87 -> 33, r=66, k=12, p=3.49e-10, reduction 62.1%, change/100 -0.039 [-0.061, -0.019], item 2 ok; trigger fired: None; cells >2 pts worse: 0 (worst +2.00); heirs median change -0.137%; direction (1,000 paths): 26.64% -> 26.36% ok=True; roth_while_pretax_left path-years 1002772; adopt: {'0.1%': False, 'b_m': False}
- **married:V7** (140000 paths): 0.1%: V0 627 -> 450, r=192, k=15, p=2.63e-40, reduction 28.2%, change/100 -0.126 [-0.164, -0.090], item 2 ok; b_m: V0 87 -> 55, r=32, k=0, p=4.66e-10, reduction 36.8%, change/100 -0.023 [-0.037, -0.011], item 2 ok; trigger fired: None; cells >2 pts worse: 0 (worst +2.00); heirs median change +0.023%; direction (1,000 paths): 26.64% -> 26.48% ok=True; roth_while_pretax_left path-years 600946; adopt: {'0.1%': False, 'b_m': False}
- **single_version:VM1** (64000 paths): 0.1%: V0 540 -> 538, r=5, k=3, p=0.727, reduction 0.4%, change/100 -0.003 [-0.013, +0.006], item 2 fails; b_m: V0 160 -> 157, r=3, k=0, p=0.25, reduction 1.9%, change/100 -0.005 [-0.014, +0.000], item 2 fails; trigger fired: None; cells >2 pts worse: 0 (worst +1.00); heirs median change -0.098%; direction (1,000 paths): nan% -> nan% ok=None; roth_while_pretax_left path-years 0; adopt: {'0.1%': False, 'b_m': False}
- **single_version:VM4** (32000 paths): 0.1%: V0 358 -> 360, r=1, k=3, p=0.625, reduction -0.6%, change/100 +0.006 [+0.000, +0.016], item 2 fails; b_m: V0 116 -> 116, r=1, k=1, p=1, reduction 0.0%, change/100 +0.000 [-0.009, +0.009], item 2 fails; trigger fired: None; cells >2 pts worse: 0 (worst +1.00); heirs median change -0.028%; direction (1,000 paths): nan% -> nan% ok=None; roth_while_pretax_left path-years 0; adopt: {'0.1%': False, 'b_m': False}
- **single_version:VM5** (64000 paths): 0.1%: V0 540 -> 528, r=20, k=8, p=0.0357, reduction 2.2%, change/100 -0.019 [-0.037, -0.002], item 2 fails; b_m: V0 160 -> 147, r=17, k=4, p=0.0072, reduction 8.1%, change/100 -0.020 [-0.037, -0.006], item 2 fails; trigger fired: None; cells >2 pts worse: 0 (worst +1.00); heirs median change +0.027%; direction (1,000 paths): nan% -> nan% ok=None; roth_while_pretax_left path-years 0; adopt: {'0.1%': False, 'b_m': False}
- **single_version:V6** (64000 paths): 0.1%: V0 540 -> 342, r=259, k=61, p=3.46e-30, reduction 36.7%, change/100 -0.309 [-0.425, -0.195], item 2 ok; b_m: V0 160 -> 80, r=110, k=30, p=6.25e-12, reduction 50.0%, change/100 -0.125 [-0.191, -0.062], item 2 ok; trigger fired: None; cells >2 pts worse: 0 (worst +2.00); heirs median change +0.257%; direction (1,000 paths): nan% -> nan% ok=None; roth_while_pretax_left path-years 485380; adopt: {'0.1%': False, 'b_m': False}
- **single_version:V7** (64000 paths): 0.1%: V0 540 -> 409, r=167, k=36, p=2.3e-21, reduction 24.3%, change/100 -0.205 [-0.309, -0.103], item 2 fails; b_m: V0 160 -> 98, r=77, k=15, p=3.26e-11, reduction 38.8%, change/100 -0.097 [-0.150, -0.045], item 2 ok; trigger fired: None; cells >2 pts worse: 2 (worst +3.00); heirs median change +0.132%; direction (1,000 paths): nan% -> nan% ok=None; roth_while_pretax_left path-years 283078; adopt: {'0.1%': False, 'b_m': False}
- **single52:VM1** (104000 paths): 0.1%: V0 1318 -> 1312, r=11, k=5, p=0.21, reduction 0.5%, change/100 -0.006 [-0.019, +0.008], item 2 fails; b_m: V0 451 -> 448, r=5, k=2, p=0.453, reduction 0.7%, change/100 -0.003 [-0.010, +0.003], item 2 fails; trigger fired: False; cells >2 pts worse: 0 (worst +1.00); heirs median change -0.126%; direction (1,000 paths): 26.50% -> 26.51% ok=False; roth_while_pretax_left path-years 0; adopt: {'0.1%': False, 'b_m': False}
- **single52:VM4** (52000 paths): 0.1%: V0 688 -> 688, r=0, k=0, p=1, reduction 0.0%, change/100 +0.000 [+0.000, +0.000], item 2 fails; b_m: V0 230 -> 230, r=0, k=0, p=1, reduction 0.0%, change/100 +0.000 [+0.000, +0.000], item 2 fails; trigger fired: True; cells >2 pts worse: 0 (worst +0.00); heirs median change +0.000%; direction (1,000 paths): 26.39% -> 26.39% ok=True; roth_while_pretax_left path-years 0; adopt: {'0.1%': False, 'b_m': False}
- **single52:VM5** (104000 paths): 0.1%: V0 1318 -> 1278, r=41, k=1, p=1.96e-11, reduction 3.0%, change/100 -0.038 [-0.062, -0.019], item 2 fails; b_m: V0 451 -> 424, r=30, k=3, p=1.4e-06, reduction 6.0%, change/100 -0.026 [-0.053, -0.006], item 2 fails; trigger fired: None; cells >2 pts worse: 0 (worst +0.00); heirs median change +0.058%; direction (1,000 paths): 26.50% -> 26.48% ok=True; roth_while_pretax_left path-years 0; adopt: {'0.1%': False, 'b_m': False}
- **S2 (IV-1, BU-4; 10 scen):VS1** (32000 paths): 0.1%: V0 51 -> 51, r=0, k=0, p=1, reduction 0.0%, change/100 +0.000 [+0.000, +0.000], item 2 fails; b_m: V0 2 -> 2, r=0, k=0, p=1, reduction 0.0%, change/100 +0.000 [+0.000, +0.000], item 2 fails; trigger fired: False; cells >2 pts worse: 0 (worst +0.00); heirs median change -0.019%; direction (1,000 paths): 36.12% -> 36.12% ok=True; roth_while_pretax_left path-years 0; adopt: {'0.1%': False, 'b_m': False}
- **S2 (all; base):VS1** (12000 paths): 0.1%: V0 40 -> 40, r=0, k=0, p=1, reduction 0.0%, change/100 +0.000 [+0.000, +0.000], item 2 fails; b_m: V0 0 -> 0, r=0, k=0, p=1, reduction n/a, change/100 +0.000 [+0.000, +0.000], item 2 fails; trigger fired: False; cells >2 pts worse: 0 (worst +0.00); heirs median change +0.001%; direction (1,000 paths): 36.12% -> 36.12% ok=True; roth_while_pretax_left path-years 0; adopt: {'0.1%': False, 'b_m': False}
- **S2 (IV-1, BU-4; 10 scen):V7** (32000 paths): 0.1%: V0 51 -> 28, r=26, k=3, p=1.52e-05, reduction 45.1%, change/100 -0.072 [-0.112, -0.034], item 2 ok; b_m: V0 2 -> 1, r=1, k=0, p=1, reduction 50.0%, change/100 -0.003 [-0.009, +0.000], item 2 fails; trigger fired: None; cells >2 pts worse: 0 (worst +0.00); heirs median change +0.175%; direction (1,000 paths): 36.12% -> 35.89% ok=True; roth_while_pretax_left path-years 157724; adopt: {'0.1%': False, 'b_m': False}
- **S2-60 (all; base):VS1** (14000 paths): 0.1%: V0 55 -> 55, r=0, k=0, p=1, reduction 0.0%, change/100 +0.000 [+0.000, +0.000], item 2 fails; b_m: V0 6 -> 6, r=0, k=0, p=1, reduction 0.0%, change/100 +0.000 [+0.000, +0.000], item 2 fails; trigger fired: False; cells >2 pts worse: 0 (worst +0.00); heirs median change +0.060%; direction (1,000 paths): nan% -> nan% ok=None; roth_while_pretax_left path-years 0; adopt: {'0.1%': False, 'b_m': False}
- **S1 (all; base):VS1** (12800 paths): 0.1%: V0 61 -> 61, r=0, k=0, p=1, reduction 0.0%, change/100 +0.000 [+0.000, +0.000], item 2 fails; b_m: V0 3 -> 3, r=0, k=0, p=1, reduction 0.0%, change/100 +0.000 [+0.000, +0.000], item 2 fails; trigger fired: False; cells >2 pts worse: 0 (worst +0.00); heirs median change +0.058%; direction (1,000 paths): nan% -> nan% ok=None; roth_while_pretax_left path-years 0; adopt: {'0.1%': False, 'b_m': False}

By spec, married (tables_full/G_adoption_by_spec.csv):

| spec | variant | band | paths | V0_rule_failures | var_rule_failures | r | k | p | reduction_pct | change_per100 | ci_lo | ci_hi | item2_ok | cells_worse_gt2 | heirs_median_change_pct | item5_direction_ok | item6_roth_last_ok | adopt |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| IV-1 | VM1 | 0.1% | 16000 | 49 | 49 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.11 | True | True | False |
| IV-1 | VM1 | b_m | 16000 | 9 | 9 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.11 | True | True | False |
| IV-1 | VM4 | 0.1% | 8000 | 41 | 41 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| IV-1 | VM4 | b_m | 8000 | 9 | 9 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| IV-1 | VM5 | 0.1% | 16000 | 49 | 50 | 2 | 3 | 1.00 | -2.04 | 0.01 | -0.01 | 0.03 | False | 0 | 0.00 | False | True | False |
| IV-1 | VM5 | b_m | 16000 | 9 | 9 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | False | True | False |
| IV-1 | V6 | 0.1% | 16000 | 49 | 28 | 28 | 7 | 0.00 | 42.86 | -0.13 | -0.29 | -0.01 | True | 0 | -0.14 | True | False | False |
| IV-1 | V6 | b_m | 16000 | 9 | 3 | 7 | 1 | 0.07 | 66.67 | -0.04 | -0.11 | 0.01 | False | 0 | -0.14 | True | False | False |
| IV-1 | V7 | 0.1% | 16000 | 49 | 42 | 13 | 6 | 0.17 | 14.29 | -0.04 | -0.12 | 0.03 | False | 0 | -0.01 | True | False | False |
| IV-1 | V7 | b_m | 16000 | 9 | 5 | 4 | 0 | 0.12 | 44.44 | -0.03 | -0.06 | 0.00 | False | 0 | -0.01 | True | False | False |
| BU-4 | VM1 | 0.1% | 16000 | 55 | 55 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | -0.16 | True | True | False |
| BU-4 | VM1 | b_m | 16000 | 0 | 0 | 0 | 0 | 1.00 | - | 0.00 | 0.00 | 0.00 | False | 0 | -0.16 | True | True | False |
| BU-4 | VM4 | 0.1% | 8000 | 26 | 26 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| BU-4 | VM4 | b_m | 8000 | 0 | 0 | 0 | 0 | 1.00 | - | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| BU-4 | VM5 | 0.1% | 16000 | 55 | 61 | 0 | 6 | 0.03 | -10.91 | 0.04 | 0.01 | 0.07 | False | 0 | 0.00 | True | True | False |
| BU-4 | VM5 | b_m | 16000 | 0 | 0 | 0 | 0 | 1.00 | - | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| BU-4 | V6 | 0.1% | 16000 | 55 | 5 | 52 | 2 | 0.00 | 90.91 | -0.31 | -0.41 | -0.20 | True | 0 | -0.57 | True | False | False |
| BU-4 | V6 | b_m | 16000 | 0 | 0 | 0 | 0 | 1.00 | - | 0.00 | 0.00 | 0.00 | False | 0 | -0.57 | True | False | False |
| BU-4 | V7 | 0.1% | 16000 | 55 | 14 | 43 | 2 | 0.00 | 74.55 | -0.26 | -0.39 | -0.13 | True | 0 | 0.02 | True | False | False |
| BU-4 | V7 | b_m | 16000 | 0 | 0 | 0 | 0 | 1.00 | - | 0.00 | 0.00 | 0.00 | False | 0 | 0.02 | True | False | False |
| IV-2 | VM1 | 0.1% | 16000 | 85 | 85 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.11 | True | True | False |
| IV-2 | VM1 | b_m | 16000 | 17 | 17 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.11 | True | True | False |
| IV-2 | VM4 | 0.1% | 8000 | 64 | 64 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| IV-2 | VM4 | b_m | 8000 | 15 | 15 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| IV-2 | VM5 | 0.1% | 16000 | 85 | 84 | 2 | 1 | 1.00 | 1.18 | -0.01 | -0.04 | 0.02 | False | 0 | 0.01 | True | True | False |
| IV-2 | VM5 | b_m | 16000 | 17 | 16 | 1 | 0 | 1.00 | 5.88 | -0.01 | -0.02 | 0.00 | False | 0 | 0.01 | True | True | False |
| IV-2 | V6 | 0.1% | 16000 | 85 | 36 | 51 | 2 | 0.00 | 57.65 | -0.31 | -0.44 | -0.19 | True | 0 | 0.08 | True | False | False |
| IV-2 | V6 | b_m | 16000 | 17 | 1 | 16 | 0 | 0.00 | 94.12 | -0.10 | -0.16 | -0.05 | True | 0 | 0.08 | True | False | False |
| IV-2 | V7 | 0.1% | 16000 | 85 | 66 | 19 | 0 | 0.00 | 22.35 | -0.12 | -0.22 | -0.03 | False | 0 | 0.10 | True | False | False |
| IV-2 | V7 | b_m | 16000 | 17 | 9 | 8 | 0 | 0.01 | 47.06 | -0.05 | -0.11 | -0.01 | True | 0 | 0.10 | True | False | False |
| IV-3 | VM1 | 0.1% | 16000 | 103 | 103 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.10 | True | True | False |
| IV-3 | VM1 | b_m | 16000 | 21 | 21 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.10 | True | True | False |
| IV-3 | VM4 | 0.1% | 8000 | 43 | 43 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| IV-3 | VM4 | b_m | 8000 | 6 | 6 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| IV-3 | VM5 | 0.1% | 16000 | 103 | 98 | 5 | 0 | 0.06 | 4.85 | -0.03 | -0.07 | 0.00 | False | 0 | 0.04 | True | True | False |
| IV-3 | VM5 | b_m | 16000 | 21 | 20 | 1 | 0 | 1.00 | 4.76 | -0.01 | -0.02 | 0.00 | False | 0 | 0.04 | True | True | False |
| IV-3 | V6 | 0.1% | 16000 | 103 | 85 | 20 | 2 | 0.00 | 17.48 | -0.11 | -0.17 | -0.06 | False | 0 | 0.01 | True | False | False |
| IV-3 | V6 | b_m | 16000 | 21 | 16 | 7 | 2 | 0.18 | 23.81 | -0.03 | -0.09 | 0.03 | False | 0 | 0.01 | True | False | False |
| IV-3 | V7 | 0.1% | 16000 | 103 | 78 | 25 | 0 | 0.00 | 24.27 | -0.16 | -0.30 | -0.04 | False | 0 | 0.08 | True | False | False |
| IV-3 | V7 | b_m | 16000 | 21 | 16 | 5 | 0 | 0.06 | 23.81 | -0.03 | -0.08 | 0.00 | False | 0 | 0.08 | True | False | False |
| IV-5 | VM1 | 0.1% | 16000 | 44 | 44 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | -0.25 | True | True | False |
| IV-5 | VM1 | b_m | 16000 | 6 | 6 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | -0.25 | True | True | False |
| IV-5 | VM4 | 0.1% | 8000 | 38 | 38 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| IV-5 | VM4 | b_m | 8000 | 6 | 6 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| IV-5 | VM5 | 0.1% | 16000 | 44 | 44 | 1 | 1 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| IV-5 | VM5 | b_m | 16000 | 6 | 6 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| IV-5 | V6 | 0.1% | 16000 | 44 | 19 | 32 | 7 | 0.00 | 56.82 | -0.16 | -0.29 | -0.03 | True | 0 | -0.54 | True | False | False |
| IV-5 | V6 | b_m | 16000 | 6 | 1 | 6 | 1 | 0.12 | 83.33 | -0.03 | -0.07 | -0.01 | False | 0 | -0.54 | True | False | False |
| IV-5 | V7 | 0.1% | 16000 | 44 | 41 | 8 | 5 | 0.58 | 6.82 | -0.02 | -0.07 | 0.04 | False | 0 | -0.41 | True | False | False |
| IV-5 | V7 | b_m | 16000 | 6 | 4 | 2 | 0 | 0.50 | 33.33 | -0.01 | -0.04 | 0.00 | False | 0 | -0.41 | True | False | False |
| IV-7 | VM1 | 0.1% | 16000 | 59 | 60 | 0 | 1 | 1.00 | -1.69 | 0.01 | 0.00 | 0.02 | False | 0 | 0.07 | True | True | False |
| IV-7 | VM1 | b_m | 16000 | 5 | 5 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.07 | True | True | False |
| IV-7 | VM4 | 0.1% | 8000 | 38 | 38 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| IV-7 | VM4 | b_m | 8000 | 4 | 4 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| IV-7 | VM5 | 0.1% | 16000 | 59 | 57 | 2 | 0 | 0.50 | 3.39 | -0.01 | -0.04 | 0.00 | False | 0 | -0.02 | True | True | False |
| IV-7 | VM5 | b_m | 16000 | 5 | 5 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | -0.02 | True | True | False |
| IV-7 | V6 | 0.1% | 16000 | 59 | 46 | 21 | 8 | 0.02 | 22.03 | -0.08 | -0.23 | 0.04 | False | 0 | -0.31 | True | False | False |
| IV-7 | V6 | b_m | 16000 | 5 | 3 | 3 | 1 | 0.62 | 40.00 | -0.01 | -0.04 | 0.01 | False | 0 | -0.31 | True | False | False |
| IV-7 | V7 | 0.1% | 16000 | 59 | 48 | 12 | 1 | 0.00 | 18.64 | -0.07 | -0.16 | 0.01 | False | 0 | -0.01 | True | False | False |
| IV-7 | V7 | b_m | 16000 | 5 | 3 | 2 | 0 | 0.50 | 40.00 | -0.01 | -0.03 | 0.00 | False | 0 | -0.01 | True | False | False |
| BR-7 | VM1 | 0.1% | 16000 | 132 | 132 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.09 | True | True | False |
| BR-7 | VM1 | b_m | 16000 | 26 | 26 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.09 | True | True | False |
| BR-7 | VM4 | 0.1% | 8000 | 108 | 108 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| BR-7 | VM4 | b_m | 8000 | 26 | 26 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| BR-7 | VM5 | 0.1% | 16000 | 132 | 130 | 3 | 1 | 0.62 | 1.52 | -0.01 | -0.04 | 0.01 | False | 0 | 0.01 | True | True | False |
| BR-7 | VM5 | b_m | 16000 | 26 | 24 | 2 | 0 | 0.50 | 7.69 | -0.01 | -0.04 | 0.00 | False | 0 | 0.01 | True | True | False |
| BR-7 | V6 | 0.1% | 16000 | 132 | 54 | 80 | 2 | 0.00 | 59.09 | -0.49 | -0.63 | -0.34 | True | 0 | 0.34 | True | False | False |
| BR-7 | V6 | b_m | 16000 | 26 | 1 | 26 | 1 | 0.00 | 96.15 | -0.16 | -0.26 | -0.05 | True | 0 | 0.34 | True | False | False |
| BR-7 | V7 | 0.1% | 16000 | 132 | 113 | 19 | 0 | 0.00 | 14.39 | -0.12 | -0.24 | 0.00 | False | 0 | 0.24 | True | False | False |
| BR-7 | V7 | b_m | 16000 | 26 | 17 | 9 | 0 | 0.00 | 34.62 | -0.06 | -0.13 | -0.01 | True | 0 | 0.24 | True | False | False |
| SR-2 | VM1 | 0.1% | 12000 | 44 | 43 | 1 | 0 | 1.00 | 2.27 | -0.01 | -0.03 | 0.00 | False | 0 | 3.02 | True | True | False |
| SR-2 | VM1 | b_m | 12000 | 1 | 1 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 3.02 | True | True | False |
| SR-2 | VM4 | 0.1% | 6000 | 28 | 28 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| SR-2 | VM4 | b_m | 6000 | 1 | 1 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| SR-2 | VM5 | 0.1% | 12000 | 44 | 38 | 7 | 1 | 0.07 | 13.64 | -0.05 | -0.09 | -0.02 | False | 0 | 0.06 | True | True | False |
| SR-2 | VM5 | b_m | 12000 | 1 | 1 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.06 | True | True | False |
| SR-2 | V6 | 0.1% | 12000 | 44 | 26 | 23 | 5 | 0.00 | 40.91 | -0.15 | -0.28 | -0.01 | True | 0 | -0.40 | True | False | False |
| SR-2 | V6 | b_m | 12000 | 1 | 3 | 1 | 3 | 0.62 | -200.00 | 0.02 | -0.02 | 0.06 | False | 0 | -0.40 | True | False | False |
| SR-2 | V7 | 0.1% | 12000 | 44 | 21 | 24 | 1 | 0.00 | 52.27 | -0.19 | -0.29 | -0.10 | True | 0 | 0.06 | True | False | False |
| SR-2 | V7 | b_m | 12000 | 1 | 0 | 1 | 0 | 1.00 | 100.00 | -0.01 | -0.03 | 0.00 | False | 0 | 0.06 | True | False | False |
| SR-3 | VM1 | 0.1% | 16000 | 56 | 54 | 2 | 0 | 0.50 | 3.57 | -0.01 | -0.03 | 0.00 | False | 0 | 2.73 | True | True | False |
| SR-3 | VM1 | b_m | 16000 | 2 | 2 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 2.73 | True | True | False |
| SR-3 | VM4 | 0.1% | 8000 | 40 | 40 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| SR-3 | VM4 | b_m | 8000 | 0 | 0 | 0 | 0 | 1.00 | - | 0.00 | 0.00 | 0.00 | False | 0 | 0.00 | True | True | False |
| SR-3 | VM5 | 0.1% | 16000 | 56 | 53 | 4 | 1 | 0.38 | 5.36 | -0.02 | -0.04 | 0.00 | False | 0 | -0.04 | True | True | False |
| SR-3 | VM5 | b_m | 16000 | 2 | 2 | 0 | 0 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | 0 | -0.04 | True | True | False |
| SR-3 | V6 | 0.1% | 16000 | 56 | 43 | 20 | 7 | 0.02 | 23.21 | -0.08 | -0.15 | -0.03 | False | 0 | -1.00 | True | False | False |
| SR-3 | V6 | b_m | 16000 | 2 | 5 | 0 | 3 | 0.25 | -150.00 | 0.02 | 0.01 | 0.04 | False | 0 | -1.00 | True | False | False |
| SR-3 | V7 | 0.1% | 16000 | 56 | 27 | 29 | 0 | 0.00 | 51.79 | -0.18 | -0.27 | -0.11 | True | 0 | -0.21 | True | False | False |
| SR-3 | V7 | b_m | 16000 | 2 | 1 | 1 | 0 | 1.00 | 50.00 | -0.01 | -0.02 | 0.00 | False | 0 | -0.21 | True | False | False |

VS1 effect on S2 (tables_full/G_vs1_effect.json): {'S2 (IV-1, BU-4: 10 scenarios; other records: base scenario)': {'paths': 40800, 'paths_success_differ': 1, 'paths_heirs_differ_gt_1usd': 2538, 'both_fund_paths': 24646, 'both_fund_paths_heirs_equal': 21989, 'change_of_median_heirs_pct_both_fund': -0.02777252387904383, 'per_path_median_change_pct_both_fund': 0.0, 'per_path_median_change_pct_both_fund_heirs_differ': 0.005622187158516034, 'change_of_median_heirs_pct_all_paths': 0.0}, 'S2-60 (all records; base scenario)': {'paths': 14000, 'paths_success_differ': 0, 'paths_heirs_differ_gt_1usd': 1534, 'both_fund_paths': 11866, 'both_fund_paths_heirs_equal': 10267, 'change_of_median_heirs_pct_both_fund': 0.06020702200468797, 'per_path_median_change_pct_both_fund': 0.0, 'per_path_median_change_pct_both_fund_heirs_differ': 0.031422529031033264, 'change_of_median_heirs_pct_all_paths': -0.018391056344235768}, 'S1 (all records; base scenario)': {'paths': 12800, 'paths_success_differ': 0, 'paths_heirs_differ_gt_1usd': 1105, 'both_fund_paths': 8962, 'both_fund_paths_heirs_equal': 7831, 'change_of_median_heirs_pct_both_fund': 0.05847819574920088, 'per_path_median_change_pct_both_fund': 0.0, 'per_path_median_change_pct_both_fund_heirs_differ': 0.01729686211888737, 'change_of_median_heirs_pct_all_paths': 0.011764531492630681}, 'note': "change_of_median_heirs is the median of VS1's heirs over the median of V0's; per_path_median_change is the median of each path's VS1 heirs over its V0 heirs"}

Where VM4's guard acts (tables_full/G_vm4_mechanism.csv; year-level overlap from checks/out/vm4_overlap.json):

| set | cases | paths | above_plan_py_V0 | above_plan_py_VM4 | cut_py | missed_py | short_py | undone_py | paths_with_cut | undone_py_on_paths_without_cut | year_level_undone_and_cut_py | year_level_short_and_cut_py | year_level_undone_with_conversion_py | year_level_check_matches_grid | miss_rate_pct | cut_pct_of_above_plan_V0 | undone_in_cut_years_pct_of_undone |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| married M1 (70) | 70 | 70000 | 60343 | 60321 | 429 | 329 | 48933 | 531 | 364 | 522 | 0.00 | 126.00 | 320.00 | True | 76.69 | 0.71 | 0.00 |
| married BU-4 | 8 | 8000 | 5090 | 5090 | 0 | 0 | 3990 | 0 | 0 | 0 | - | - | - | None | - | 0.00 | - |
| married, other specs | 62 | 62000 | 55253 | 55231 | 429 | 329 | 44943 | 531 | 364 | 522 | - | - | - | None | 76.69 | 0.78 | - |
| single versions (32) | 32 | 32000 | 198065 | 196121 | 17132 | 10255 | 107521 | 50081 | 9566 | 39151 | 953.00 | 886.00 | 20893.00 | True | 59.86 | 8.65 | 1.90 |
| single versions BU-4 | 4 | 4000 | 22035 | 22035 | 0 | 0 | 12221 | 9561 | 0 | 9561 | - | - | - | None | - | 0.00 | - |
| single 52 (broad) | 52 | 52000 | 42372 | 42294 | 375 | 205 | 32988 | 727 | 320 | 715 | 12.00 | 7.00 | 668.00 | True | 54.67 | 0.89 | 1.65 |

Married or general (tables_full/G_married_or_general.csv):

| variant | band | records | married_change_per100 | single_version_change_per100 | married_minus_single_per100 | lo | hi | ci_excludes_0 | verdict |
|---|---|---|---|---|---|---|---|---|---|
| VM1 | 0.1% | 32 | 0.00 | -0.00 | 0.00 | -0.00 | 0.01 | False | general (judge on the 52 singles) |
| VM1 | b_m | 32 | 0.00 | -0.00 | 0.00 | 0.00 | 0.01 | False | general (judge on the 52 singles) |
| VM4 | 0.1% | 32 | 0.00 | 0.01 | -0.01 | -0.02 | 0.00 | False | general (judge on the 52 singles) |
| VM4 | b_m | 32 | 0.00 | 0.00 | 0.00 | -0.01 | 0.01 | False | general (judge on the 52 singles) |
| VM5 | 0.1% | 32 | -0.00 | -0.02 | 0.02 | -0.00 | 0.03 | False | general (judge on the 52 singles) |
| VM5 | b_m | 32 | -0.00 | -0.02 | 0.02 | 0.00 | 0.03 | False | general (judge on the 52 singles) |
| V6 | 0.1% | 32 | -0.20 | -0.31 | 0.11 | 0.03 | 0.21 | True | general (married effect smaller; judge on the 52 singles) |
| V6 | b_m | 32 | -0.05 | -0.12 | 0.07 | 0.02 | 0.13 | True | general (married effect smaller; judge on the 52 singles) |
| V7 | 0.1% | 32 | -0.10 | -0.20 | 0.11 | 0.04 | 0.18 | True | general (married effect smaller; judge on the 52 singles) |
| V7 | b_m | 32 | -0.03 | -0.10 | 0.06 | 0.02 | 0.11 | True | general (married effect smaller; judge on the 52 singles) |

V6, V7 and VM5 against V0: the cost of Roth last (tables_full/G_roth_last_cost.csv):

| set | spec | variant | paths | fail_pct_V0 | fail_pct_var | fail_pct_owl | share_of_V0_gap_to_owl_closed_pct | fail_per100_saved | rule_V0_0.1% | rule_var_0.1% | roth_last_cost_per100_0.1% | rule_reduction_pct_0.1% | rule_V0_b_m | rule_var_b_m | roth_last_cost_per100_b_m | rule_reduction_pct_b_m | roth_while_pretax_left_paths_pct | roth_while_pretax_left_path_years | roth_while_pretax_left_usd_per_path_years_need | heirs_median_change_pct | heirs_per_path_median_change_years | scenarios_1000 | fail1000_pct_V0 | fail1000_pct_var | fail1000_per100_saved |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| married M1 (70) | all | V6 | 140000 | 32.49 | 32.19 | 31.82 | 45.42 | 0.30 | 627 | 342 | 0.20 | 45.45 | 87 | 33 | 0.04 | 62.07 | 59.65 | 1002772 | 1.26 | -0.14 | 0.00 | 10.00 | 32.50 | 32.22 | 0.27 |
| married M1 (70) | all | V7 | 140000 | 32.49 | 32.32 | 31.82 | 25.91 | 0.17 | 627 | 450 | 0.13 | 28.23 | 87 | 55 | 0.02 | 36.78 | 50.33 | 600946 | 0.46 | 0.02 | 0.00 | 10.00 | 32.50 | 32.34 | 0.16 |
| married M1 (70) | all | VM5 | 140000 | 32.49 | 32.47 | 31.82 | 3.30 | 0.02 | 627 | 615 | 0.01 | 1.91 | 87 | 83 | 0.00 | 4.60 | 0.00 | 0 | 0.00 | 0.02 | 0.00 | 1.00 | 26.64 | 26.63 | 0.02 |
| single versions (32) | all | V6 | 64000 | 30.07 | 29.71 | 28.99 | 33.24 | 0.36 | 540 | 342 | 0.31 | 36.67 | 160 | 80 | 0.12 | 50.00 | 60.64 | 485380 | 1.25 | 0.26 | 0.00 | - | - | - | - |
| single versions (32) | all | V7 | 64000 | 30.07 | 29.85 | 28.99 | 20.09 | 0.22 | 540 | 409 | 0.20 | 24.26 | 160 | 98 | 0.10 | 38.75 | 51.71 | 283078 | 0.54 | 0.13 | 0.00 | - | - | - | - |
| single versions (32) | all | VM5 | 64000 | 30.07 | 30.05 | 28.99 | 1.73 | 0.02 | 540 | 528 | 0.02 | 2.22 | 160 | 147 | 0.02 | 8.12 | 0.00 | 0 | 0.00 | 0.03 | 0.00 | - | - | - | - |
| married M1 | IV-1 | V6 | 16000 | 22.60 | 22.39 | 22.18 | 50.00 | 0.21 | 49 | 28 | 0.13 | 42.86 | 9 | 3 | 0.04 | 66.67 | 48.89 | 101532 | 1.10 | -0.14 | 0.00 | 10.00 | 22.78 | 22.62 | 0.15 |
| married M1 | IV-1 | V7 | 16000 | 22.60 | 22.53 | 22.18 | 17.65 | 0.07 | 49 | 42 | 0.04 | 14.29 | 9 | 5 | 0.03 | 44.44 | 37.99 | 52256 | 0.44 | -0.01 | 0.00 | 10.00 | 22.78 | 22.70 | 0.07 |
| married M1 | IV-1 | VM5 | 16000 | 22.60 | 22.58 | 22.18 | 4.41 | 0.02 | 49 | 50 | -0.01 | -2.04 | 9 | 9 | 0.00 | 0.00 | 0.00 | 0 | 0.00 | 0.00 | 0.00 | 1.00 | 16.88 | 16.89 | -0.01 |
| married M1 | BU-4 | V6 | 16000 | 45.37 | 44.76 | 44.69 | 88.99 | 0.61 | 55 | 5 | 0.31 | 90.91 | 0 | 0 | 0.00 | - | 81.78 | 198683 | 2.37 | -0.57 | 0.00 | 10.00 | 43.10 | 42.55 | 0.55 |
| married M1 | BU-4 | V7 | 16000 | 45.37 | 44.94 | 44.69 | 63.30 | 0.43 | 55 | 14 | 0.26 | 74.55 | 0 | 0 | 0.00 | - | 78.47 | 140908 | 0.85 | 0.02 | 0.00 | 10.00 | 43.10 | 42.74 | 0.35 |
| married M1 | BU-4 | VM5 | 16000 | 45.37 | 45.37 | 44.69 | 0.00 | 0.00 | 55 | 61 | -0.04 | -10.91 | 0 | 0 | 0.00 | - | 0.00 | 0 | 0.00 | 0.00 | 0.00 | 1.00 | 36.69 | 36.69 | 0.00 |
| married M1 | IV-2 | V6 | 16000 | 18.71 | 18.33 | 17.94 | 48.78 | 0.38 | 85 | 36 | 0.31 | 57.65 | 17 | 1 | 0.10 | 94.12 | 46.08 | 91916 | 1.17 | 0.08 | 0.00 | 10.00 | 21.58 | 21.25 | 0.32 |
| married M1 | IV-2 | V7 | 16000 | 18.71 | 18.56 | 17.94 | 19.51 | 0.15 | 85 | 66 | 0.12 | 22.35 | 17 | 9 | 0.05 | 47.06 | 31.89 | 42676 | 0.30 | 0.10 | 0.00 | 10.00 | 21.58 | 21.46 | 0.12 |
| married M1 | IV-2 | VM5 | 16000 | 18.71 | 18.68 | 17.94 | 4.07 | 0.03 | 85 | 84 | 0.01 | 1.18 | 17 | 16 | 0.01 | 5.88 | 0.00 | 0 | 0.00 | 0.01 | 0.00 | 1.00 | 16.29 | 16.29 | 0.01 |
| married M1 | IV-3 | V6 | 16000 | 20.72 | 20.57 | 19.86 | 16.79 | 0.14 | 103 | 85 | 0.11 | 17.48 | 21 | 16 | 0.03 | 23.81 | 44.72 | 76646 | 1.04 | 0.01 | 0.00 | 10.00 | 22.32 | 22.16 | 0.16 |
| married M1 | IV-3 | V7 | 16000 | 20.72 | 20.54 | 19.86 | 21.17 | 0.18 | 103 | 78 | 0.16 | 24.27 | 21 | 16 | 0.03 | 23.81 | 32.47 | 44079 | 0.29 | 0.08 | 0.00 | 10.00 | 22.32 | 22.19 | 0.13 |
| married M1 | IV-3 | VM5 | 16000 | 20.72 | 20.71 | 19.86 | 1.46 | 0.01 | 103 | 98 | 0.03 | 4.85 | 21 | 20 | 0.01 | 4.76 | 0.00 | 0 | 0.00 | 0.04 | 0.00 | 1.00 | 17.27 | 17.26 | 0.01 |
| married M1 | IV-5 | V6 | 16000 | 19.93 | 19.64 | 19.54 | 74.19 | 0.29 | 44 | 19 | 0.16 | 56.82 | 6 | 1 | 0.03 | 83.33 | 55.84 | 119529 | 1.17 | -0.54 | 0.00 | 10.00 | 21.16 | 20.88 | 0.28 |
| married M1 | IV-5 | V7 | 16000 | 19.93 | 19.92 | 19.54 | 3.23 | 0.01 | 44 | 41 | 0.02 | 6.82 | 6 | 4 | 0.01 | 33.33 | 47.74 | 47613 | 0.39 | -0.41 | 0.00 | 10.00 | 21.16 | 21.15 | 0.02 |
| married M1 | IV-5 | VM5 | 16000 | 19.93 | 19.91 | 19.54 | 6.45 | 0.02 | 44 | 44 | 0.00 | 0.00 | 6 | 6 | 0.00 | 0.00 | 0.00 | 0 | 0.00 | 0.00 | 0.00 | 1.00 | 14.55 | 14.55 | 0.00 |
| married M1 | IV-7 | V6 | 16000 | 20.69 | 20.60 | 20.16 | 17.65 | 0.09 | 59 | 46 | 0.08 | 22.03 | 5 | 3 | 0.01 | 40.00 | 50.44 | 112872 | 1.26 | -0.31 | 0.00 | 10.00 | 21.93 | 21.85 | 0.08 |
| married M1 | IV-7 | V7 | 16000 | 20.69 | 20.62 | 20.16 | 12.94 | 0.07 | 59 | 48 | 0.07 | 18.64 | 5 | 3 | 0.01 | 40.00 | 42.09 | 57295 | 0.45 | -0.01 | 0.00 | 10.00 | 21.93 | 21.88 | 0.05 |
| married M1 | IV-7 | VM5 | 16000 | 20.69 | 20.69 | 20.16 | 0.00 | 0.00 | 59 | 57 | 0.01 | 3.39 | 5 | 5 | 0.00 | 0.00 | 0.00 | 0 | 0.00 | -0.02 | 0.00 | 1.00 | 16.09 | 16.07 | 0.02 |
| married M1 | BR-7 | V6 | 16000 | 29.05 | 28.51 | 27.84 | 45.08 | 0.54 | 132 | 54 | 0.49 | 59.09 | 26 | 1 | 0.16 | 96.15 | 56.64 | 130902 | 1.27 | 0.34 | 0.00 | 10.00 | 28.98 | 28.52 | 0.46 |
| married M1 | BR-7 | V7 | 16000 | 29.05 | 28.88 | 27.84 | 13.99 | 0.17 | 132 | 113 | 0.12 | 14.39 | 26 | 17 | 0.06 | 34.62 | 41.96 | 62018 | 0.28 | 0.24 | 0.00 | 10.00 | 28.98 | 28.84 | 0.15 |
| married M1 | BR-7 | VM5 | 16000 | 29.05 | 29.01 | 27.84 | 3.63 | 0.04 | 132 | 130 | 0.01 | 1.52 | 26 | 24 | 0.01 | 7.69 | 0.00 | 0 | 0.00 | 0.01 | 0.00 | 1.00 | 22.05 | 22.04 | 0.01 |
| married M1 | SR-2 | V6 | 12000 | 64.42 | 64.14 | 63.89 | 52.38 | 0.28 | 44 | 26 | 0.15 | 40.91 | 1 | 3 | -0.02 | -200.00 | 79.83 | 72915 | 1.02 | -0.40 | 0.00 | 10.00 | 60.91 | 60.62 | 0.29 |
| married M1 | SR-2 | V7 | 12000 | 64.42 | 64.13 | 63.89 | 53.97 | 0.28 | 44 | 21 | 0.19 | 52.27 | 1 | 0 | 0.01 | 100.00 | 74.86 | 63520 | 0.63 | 0.06 | 0.00 | 10.00 | 60.91 | 60.58 | 0.33 |
| married M1 | SR-2 | VM5 | 12000 | 64.42 | 64.38 | 63.89 | 7.94 | 0.04 | 44 | 38 | 0.05 | 13.64 | 1 | 1 | 0.00 | 0.00 | 0.00 | 0 | 0.00 | 0.06 | 0.00 | 1.00 | 56.29 | 56.17 | 0.12 |
| married M1 | SR-3 | V6 | 16000 | 58.93 | 58.73 | 58.31 | 31.63 | 0.19 | 56 | 43 | 0.08 | 23.21 | 2 | 5 | -0.02 | -150.00 | 77.68 | 97777 | 0.84 | -1.00 | 0.00 | 10.00 | 56.81 | 56.66 | 0.15 |
| married M1 | SR-3 | V7 | 16000 | 58.93 | 58.71 | 58.31 | 35.71 | 0.22 | 56 | 27 | 0.18 | 51.79 | 2 | 1 | 0.01 | 50.00 | 71.64 | 90581 | 0.54 | -0.21 | 0.00 | 10.00 | 56.81 | 56.56 | 0.25 |
| married M1 | SR-3 | VM5 | 16000 | 58.93 | 58.89 | 58.31 | 5.10 | 0.03 | 56 | 53 | 0.02 | 5.36 | 2 | 2 | 0.00 | 0.00 | 0.00 | 0 | 0.00 | -0.04 | 0.00 | 1.00 | 51.09 | 51.07 | 0.03 |
