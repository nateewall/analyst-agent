## G. 1,000-path check (s1001x1000, rule only, 10 scenarios)

Failure % per variant and the paths that change outcome against V0. Source: tables/G_1000_flips.csv.

| plan | scenario | paths | V0_fail_pct | V6_fail_pct | V7_fail_pct | V7_funds_V0_fails | V7_fails_V0_funds | V6_funds_V0_fails | V6_fails_V0_funds | V7_funds_V6_fails | V7_fails_V6_funds |
|---|---|---|---|---|---|---|---|---|---|---|---|
| base | base | 52000 | 26.62 | 25.54 | 25.88 | 394 | 12 | 579 | 18 | 12 | 191 |
| base | early | 52000 | 44.37 | 42.94 | 43.50 | 466 | 11 | 763 | 20 | 15 | 303 |
| base | infl+2 | 52000 | 49.11 | 48.18 | 48.38 | 402 | 21 | 508 | 23 | 12 | 116 |
| base | health | 52000 | 28.46 | 27.32 | 27.69 | 411 | 13 | 611 | 20 | 20 | 213 |
| base | lowret | 52000 | 34.51 | 33.33 | 33.68 | 440 | 9 | 630 | 19 | 17 | 197 |
| base | hiinfl | 52000 | 37.52 | 36.40 | 36.71 | 435 | 15 | 599 | 16 | 15 | 178 |
| base | hivol | 52000 | 33.87 | 32.86 | 33.19 | 362 | 10 | 545 | 19 | 16 | 190 |
| base | history | 52000 | 3.43 | 3.23 | 3.28 | 90 | 9 | 119 | 15 | 7 | 30 |
| base | SS cut | 52000 | 38.29 | 37.17 | 37.52 | 403 | 4 | 592 | 9 | 8 | 192 |
| base | tax | 52000 | 27.51 | 26.26 | 26.71 | 428 | 12 | 672 | 21 | 17 | 252 |
| optimized | base | 52000 | 26.39 | 25.12 | 25.64 | 398 | 6 | 684 | 22 | 22 | 292 |
| optimized | early | 52000 | 44.16 | 42.49 | 43.25 | 473 | 2 | 881 | 14 | 15 | 411 |
| optimized | infl+2 | 52000 | 48.70 | 47.59 | 47.87 | 436 | 2 | 597 | 18 | 28 | 173 |
| optimized | health | 52000 | 28.18 | 26.81 | 27.37 | 426 | 6 | 725 | 14 | 15 | 306 |
| optimized | lowret | 52000 | 34.26 | 32.91 | 33.46 | 420 | 5 | 713 | 13 | 15 | 300 |
| optimized | hiinfl | 52000 | 37.17 | 35.89 | 36.36 | 426 | 5 | 682 | 16 | 17 | 262 |
| optimized | hivol | 52000 | 33.70 | 32.53 | 33.02 | 355 | 2 | 630 | 19 | 20 | 278 |
| optimized | history | 52000 | 3.34 | 3.12 | 3.18 | 83 | 1 | 120 | 10 | 11 | 39 |
| optimized | SS cut | 52000 | 38.05 | 36.67 | 37.23 | 428 | 1 | 724 | 5 | 9 | 301 |
| optimized | tax | 52000 | 27.38 | 25.82 | 26.58 | 416 | 1 | 812 | 2 | 3 | 398 |
| both | all 10 | 1040000 | 32.25 | 31.11 | 31.52 | 7692 | 147 | 12186 | 313 | 294 | 4622 |

The first 100 paths of the 1,000-path set are the 100-path set: per-path success and first failing year agree on these counts of paths. Source: tables/G_bank_overlap.csv.

| variant | paths | success_equal | first_fail_equal |
|---|---|---|---|
| V0 | 104000 | 104000 | 104000 |
| V6 | 104000 | 104000 | 104000 |
| V7 | 104000 | 104000 | 104000 |
