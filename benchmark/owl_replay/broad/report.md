# Shares with guardrails: the broad run

All file paths in this report are relative to `replay_scope/broad/` in the scratch folder. The analysis scripts are in `analysis/`. Their tables are in `analysis/tables/` (CSV, plus a `.md` copy of each section). `analysis/run_all.sh` rebuilds every table from `raw/` in under a minute (estimate), without running any replay or any Owl solve.

This version follows a verification pass. The rule was corrected in two places, and the whole replay grid was run again (rule revision 2026-12-06b). Every number below comes from the new run. The old outputs are kept in `archive/2026-12-06_before_fixes/`. The section "What was checked" lists what changed.

## Summary

### What was run

The rule takes Owl's one plan, solved at average market rates, and replays it on many market paths. It never re-plans. Each year, on each path:

1. **Shares.** It applies the plan's conversion share and withdrawal shares to the path's start-of-year balances.
2. **RMD floor.** The pre-tax withdrawal is at least the RMD. A conversion never takes the room the RMD needs.
3. **Income cap.** Ordinary income may not exceed the plan's, in the path's prices. The cap is read at the start of the year, at the plan's expected yields. It cuts the conversion first, then the pre-tax withdrawal, never below the RMD.
4. **Top-up.** If cash after the year's actual tax falls short of the need, it draws from taxable, then pre-tax, then HSA, then Roth. This is the owner's chosen order, with Roth last.
5. **Surplus.** Any cash beyond the need goes to the taxable account.
6. **HSA cap.** HSA money pays only medical costs.

A conversion is also capped at the plan's own yearly conversion limit.

The run covered 52 single-person households: 40 persona records (8 draws each of BU-1, BU-2, BU-3, BU-5 and IV-4) and 12 earlier test cases (`cases/manifest.json`). Each household was replayed with two plans: the optimized plan and a plan with no conversions. 11 scenarios ran. Two of them are the same test, so 10 count (`analysis/tables/E.md`). Each cell had 100 paths, plus 1,000 paths for the rule alone. That is 104,000 path runs on 100 paths and 1,040,000 on 1,000 paths (`analysis/tables/S_totals.csv`).

Owl, re-solved on every path with full knowledge of that path's future, was used only as a yardstick. It tells whether a path fails because of the markets or because of the rule.

### How often the rule fails

- On the 100-path set, the rule cannot fund the need on 33.50% of paths. Owl, with hindsight, cannot fund 31.97% of the same paths. On 1,000 paths the rule fails on 32.25% (`analysis/tables/S_totals.csv`).
- These households were built to be tight. Even Owl fails about a quarter of them in the base scenario: 25.13% on the optimized plan and 25.52% on the base plan (`analysis/tables/A_scenario_all.csv`).
- Per scenario, the rule fails 1.13 to 2.13 points more often than Owl, on average over the cases. Resampled history is the exception, at 0.27 to 0.29 points. The worst single cell is 11 points (same file).

### Why it fails

95% of the rule's failing paths are market failures: Owl fails them too (33,076 of 34,843). 449 (1.3%) are ties within 0.1% of the need. 1,318 are rule failures: Owl funds the path and the rule does not. That is 3.78% of the rule's failures and 1.27% of all paths (`analysis/tables/S_totals.csv`).

The 0.1% band is narrow. Owl's own answer is accurate only to a few tenths of a percent (section B). With a band of 0.31%, the rule failures fall to 742 (0.71% of paths). With 0.64%, they fall to 172 (`analysis/tables/B_tie_band_sensitivity.csv`).

The rule failures are near misses at the very end of the plan:

- **Small.** The rule's spending is a median 0.57% below the need. Owl's is a median 0.61% above it. The largest gaps are 2.19% and 2.64% (`analysis/tables/B_rule_failure_summary.csv`).
- **Late.** 90.4% of them first fail in the plan's last year, and all of them within the last three years. Market failures start a median 6 years before the end (`analysis/tables/B2_timing_by_class.csv`).
- **Nothing held back.** At failure, taxable and pre-tax are already empty on 99.5% of them. No taxable, pre-tax or Roth money is left after the failing year (`analysis/tables/B_empty_accounts_at_failure.csv`, `analysis/tables/B_failure_balances_by_class.csv`).
- **Not the income cap, the HSA rules or the conversions.** Removing the income cap, swapping the HSA and Roth order, or removing the HSA cap rescues at most 0.2% of them. Removing conversions rescues 1.3% on the optimized plan. 99.1% are rescued by none of these (`analysis/tables/B_rule_failure_summary.csv`).
- **The top-up order is the main lever.** A side check moved pre-tax to the end of the top-up (taxable, HSA, Roth, pre-tax). It funds 1,120 of the 1,318 rule failures (85.0%) and 186 of the 449 ties. It fails 39 paths the rule funds (36 in the earlier test cases, 3 in IV-4). On the rule failures, the rule pays a median 0.17 years of spending more lifetime tax than the side check (`analysis/tables/Z_topup_order.csv`, `analysis/tables/Z_checks.csv`). This is evidence about the owner's chosen order. It is not a change to it, and the side check has no Owl comparison of its own.
- **Fixed dollars help some, hurt others.** Replacing the shares with the plan's fixed real-dollar amounts, and dropping the income cap with them (V5), rescues 35.7% of the rule failures. But V5 fails 197 paths the rule funds (`analysis/tables/B_rule_failure_summary.csv`, `analysis/tables/D_path_flips_vs_v0.csv`).

My interpretation (not directly checked): the rule's own failures come mostly from tax timing in the top-up on poor paths. Drawing pre-tax money late in life raises the tax bill just when money runs short. The rest is what Owl gains from knowing the future. Owl's per-path tax was not recorded, so this cannot be checked directly.

The reverse almost never happens. The rule funds 4 paths that Owl fails by more than 0.1%, and Owl misses those by at most 0.31% (`analysis/tables/B_rule_funds_owl_fails.csv`).

### Which guardrails fire, and how often

Counts are for 100 paths, both plans and 10 scenarios: 3,066,000 path-years on 104,000 paths (`analysis/tables/S_totals.csv`). Ranges run over the two plans and both path sets (`analysis/tables/C_events_all.csv`).

- **Shortfall top-up.** By far the busiest guardrail. It fires in 53% to 61% of path-years and on 99% of paths. Much of it is small. In year 0 every path starts from the plan's own balances, and the year-0 top-up has a median of $518, against $13,235 in later years (optimized plan, base scenario; `analysis/tables/Z_event_sizes_base.csv`). For the BU households, about half the top-up dollars come from Roth and 39% to 47% from pre-tax (`analysis/tables/C_topup_mix.csv`).
- **Income cap.** It cuts pre-tax money in 28% to 34% of path-years, on 72% to 77% of paths. On paths that both versions fund, it saves a median 0.09 years of spending in lifetime tax. It changes the outcome of 67 of 104,000 paths: 55 fail without it and 12 are funded without it (`analysis/tables/B2_lifetime_tax_vs_ablations.csv`, `analysis/tables/D_path_flips_vs_v0.csv`).
- **RMD above the income cap.** The RMD alone exceeds the cap in 16% to 18% of path-years, from age 73. This happens mostly on paths that did well. On 1,000 paths, 4.7% of the paths where it fires fail, against 52.0% where it does not (`analysis/tables/C_cooccurrence_1000.csv`).
- **RMD floor.** It raised a withdrawal in one path-year of all the rule's cells, by $0.52 (`analysis/tables/Z_checks.csv`).
- **Conversion cap.** It is $100,000 a year, or $50,000 for two test cases. It binds in 1.3% to 1.6% of the optimized plan's path-years. All but 204 of the 19,740 binding path-years (100 paths) are in IV-4 (`analysis/tables/C_events_all.csv`, `analysis/tables/Z_checks.csv`).
- **HSA cap.** It clips the HSA share in 0.7% to 1.0% of path-years and blocks top-up dollars in 0.2%. It moves 0.10% and 0.01% of the lifetime need. It changes no path's outcome, and neither does the HSA-before-Roth order (`analysis/tables/C_events_all.csv`, `analysis/tables/D_path_flips_vs_v0.csv`).
- **Surplus deposit.** It fires in 32% to 40% of path-years (`analysis/tables/C_events_all.csv`). No variant switches it off, so its effect is untested.

### Is the approach sound?

For single people, mostly yes, as a way to carry Owl's conversions and withdrawals across scenarios:

- **It reproduces the plan.** On Owl's own average path, the rule funds the need in all 104 plan runs. Heirs are within -0.32% to +0.53% of Owl's, and total conversions within $529 (`rerun/meanpath_v0.json`, `analysis/tables/E_mean_path.csv`).
- **Its failures track the markets.** Its own failures are small and late.
- **It is numerically clean.** No NaN, no negative balance, and no money left unused in a failing year (`analysis/tables/E_numeric_checks.csv`).
- **It keeps most of the optimized plan's edge.** For IV-4, the households that convert most, the optimized plan leaves 21.0% more to heirs than the base plan under the rule, against 22.9% under Owl with hindsight (`analysis/tables/G_edge_group.csv`).
- **The conversions are worth carrying.** Dropping them costs 0.48 points of success and 7.07% of median heirs (`analysis/tables/D_all_vs_V0.csv`).

The price is a steady gap to Owl's hindsight answer. Against Owl, the rule has 1.53 points lower success, 10th-percentile spending lower by 0.76% of the need, and 7.53% lower median heirs (`analysis/tables/D_all_vs_Owl.csv`, row V0). For the BU households that heirs gap is 0.42 to 0.54 years of spending (`analysis/tables/X_heirs_years.csv`).

### Known gaps

- Couples are not covered. 12 of the 18 in-scope specs (96 records) are married and were not built (`cases/manifest.json`).
- The shortfall-risk persona SR-4 has no case. Owl cannot fund any of its 8 records at average rates.
- One test case uses ACA premiums, which the replay refuses. The longer-life scenario was not run.
- HSA balances are small ($478 to $17,365; `cases/convert_report.md`), so the HSA guardrails are only lightly tested.
- Conversions are tested mainly by the 8 IV-4 records and the 12 earlier test cases. The BU plans convert little.
- The health scenarios raise only Medicare premiums and the HSA cap, not the rest of the medical bill (section E).
- The pre-tax-last order was run only as a side check. The surplus deposit was never switched off.
- Owl's per-path tax was not saved. The three stress-risk figures rest on 25 paths per cell, so one path moves them by 4 points.

## What was checked

Seventeen findings from the verifiers were re-checked against the code and the raw data. All of them held as descriptions. One proposed fix was rejected. The old outputs are in `archive/2026-12-06_before_fixes/`: the old rule code in `rules/`, the old analysis code and tables in `analysis/`, and the old replay cells in `raw/replay/`.

**Code fixed, then the whole replay grid re-run** (8,528 cells, 0 errors, 54.4 minutes; `raw/phase6_rerun_fix.out`). Every cell now records `rules_rev` 2026-12-06b. The Owl truth was not re-run, because it does not depend on the rule.

- **The income cap read the year's realised yield.** That is not start-of-year information. It now reads the plan's expected yield, and in year 0 the plan's own capital-gain rate (`rules/rules.py`, `Year.start_of_year_view`). The top-up still pays the year's actual bill. Year-0 cap events in the base scenario fell to 0 on the optimized plan (`analysis/tables/Z_year0_events_base.csv`).
- **V5's fixed conversion could take the RMD's room.** It no longer can. V5's unmet RMD fell from 3,790 path-years to 0. The conversion was cut for this in 3,602 path-years, all in V5 (`archive/2026-12-06_before_fixes/analysis/tables/E_numeric_by_variant.csv`, `analysis/tables/Z_checks.csv`).

**Analysis fixed:**

- Gap counts per scenario counted floating-point noise: a gap of exactly 2 points could count as more than 2. Gaps are now rounded before a strict comparison, and a "2 points or more" column was added (`analysis/a_failure_rates.py`).
- Conversions on rule failures were pooled over both plans. They are now split by plan (`analysis/tables/B_rule_failure_by_group_detail.csv`).
- Owl's bequest decisions on 125 funded paths are NaN, because the bequest solve failed there. They were summed as 0. They are now counted as missing (`analysis/extract.py`).

**New checks:** the pre-tax-last side check (`rerun/topup_order_check.py`); the band sensitivity; the mean-path check with the rule itself, not an earlier prototype (`rerun/meanpath_v0.py`); exact counts for statements made in words, year-0 event sizes and the health-scenario shares (`analysis/z_final_checks.py`, `rerun/event_sizes.py`, `rerun/health_shares.py`).

**Text only:** V5 changes two things at once; the RMD floor did fire once; the HSA share clip fired on 2 failing paths, not 0; the conversion cap differs by case; the HSA comparison is now made within the groups that hold an HSA; the health scenarios shock Medicare only; the Owl pins are stated in Terms.

**Rejected:** changing the year-0 capital-gain rate used to settle the tax. The replay keeps Owl's convention, which uses the path's last-year stock return in year 0 (`plan.py` `_effective_cap_gain_coef`). The Owl yardstick uses the same convention, so changing only the rule would break the comparison. It moves only the year-0 tax, and the income cap no longer reads it.

**What moved in the numbers** (old tables in `archive/2026-12-06_before_fixes/analysis/tables/`):

- Failing paths: 34,837 to 34,843. The 6 more are counted as ties (443 to 449). Rule failures stayed at 1,318 and market failures at 33,076.
- Income cap, 100 paths: 32.47% to 31.09% of path-years on the optimized plan, and 30.37% to 28.15% on the base plan.
- "Cap cut, then top-up drew pre-tax back": 1.75% to 1.37% of path-years on the optimized plan.
- V1 path flips: 11 / 60 to 12 / 55. V5 path flips: 578 / 201 to 580 / 197.
- V0 against Owl: success -1.53 points as before; median heirs -7.46% to -7.53%.

## Terms

- **Rule, V0.** Shares with guardrails, as above. All guardrail counts are from V0's main replay. Rule revision 2026-12-06b (`rules/replay_report.md`, "Changes after verification").
- **Variants.** Each changes one part of V0, except V5 (`rules/replay_report.md`, `rules/rules.py` `VARIANTS`):
  - V1: no income cap.
  - V2: Roth before HSA in the top-up.
  - V3: no HSA cap.
  - V4: no conversions. Optimized plan only.
  - V5: the plan's fixed real-dollar amounts instead of shares, and no income cap. It changes two things at once.
  - V6 (side check only, not in the main grid): pre-tax last in the top-up (taxable, HSA, Roth, pre-tax). Main replay only, so it has success, lifetime tax and heirs, but none of the seven figures and no Owl comparison (`rerun/topup_order_check.py`).
- **Owl yardstick.** Owl re-solved on each path with that path's whole future known (`raw/truth/*owl-F03.json`, `rules/truth_cell.py`). Two pins apply. On the optimized plan, the first year's conversion is pinned at the plan's value on every path; later years are free. On the base plan, conversions are pinned at zero in every year, as the base plan defines them. It uses the "F03" speed settings. Section E checks these settings against Owl as committed, on the base scenario only.
- **Year-0 tax convention.** In year 0, the tax on taxable withdrawals uses the path's last-year stock return. This is Owl's own convention, and both the rule and the yardstick use it.
- **Need.** The case's yearly spending target in today's dollars.
- **Fail.** The rule fails a path when, in some year, it pays less than the need x (1 - 0.00002) (`rules/rules.py` `Settings`). Owl fails a path when its best constant spending is below the need.
- **Classes of failure** (band 0.1% of the need; section B shows wider bands).
  - Market failure: the rule fails, and Owl also fails by more than 0.1% of the need.
  - Tie: the rule fails, and either Owl is within 0.1% of the need or the rule is within 0.1% below it.
  - Rule failure: the rule fails by more than 0.1%, and Owl funds the path by more than 0.1%.
- **Spec groups.** BU-1, BU-2, BU-3, BU-5 and IV-4, with 8 records each. "vcases" is the 12 earlier single-person test cases.
- **Scenarios** and their short names in the tables:

  | Short name | Scenario |
  |---|---|
  | base | base |
  | early | stress_early |
  | infl+2 | stress_inflation |
  | health | stress_healthcare |
  | lowret | lower_returns |
  | hiinfl | higher_inflation |
  | hivol | higher_volatility |
  | history | resampled_history |
  | SS cut | social_security_cut |
  | tax | tax_cuts_expire_early |

  faster_healthcare_costs is left out of every aggregate. It gives the same results as stress_healthcare on every path (`analysis/tables/E.md`).
- **Path sets.** "100 paths" is the `mc100` bank. "1,000 paths" is `s1001x1000`. The first 100 paths of the 1,000-path set are the mc100 paths: per-path success and first failing year match on all 114,400 rule paths (`analysis/tables/X_bank_overlap.csv`).

## A. Failure rates

Owl truth exists for the 100-path set only, so the 1,000-path column is the rule alone. Group means are over the cases of the group. Per-case rates are in `analysis/tables/A_case_rates.csv`. Group x scenario rates are in `analysis/tables/A_group_scenario.csv`.

### Optimized plan

Each cell is the failure %: rule on 100 paths / Owl on the same 100 paths / rule on 1,000 paths. Source: `analysis/tables/A_group_scenario.csv`.

| scenario | BU-1 | BU-2 | BU-3 | BU-5 | IV-4 | vcases |
|---|---|---|---|---|---|---|
| base | 32.1 / 29.6 / 31.4 | 29.6 / 27.6 / 28.8 | 19.1 / 16.8 / 18.9 | 34.9 / 31.6 / 33.7 | 0.8 / 0.5 / 1.7 | 39.2 / 38.2 / 38.0 |
| early | 54.6 / 51.3 / 52.1 | 50.4 / 47.6 / 48.9 | 38.4 / 36.1 / 36.9 | 61.1 / 59.2 / 57.1 | 3.4 / 3.2 / 4.9 | 61.9 / 60.8 / 58.1 |
| infl+2 | 63.4 / 60.9 / 59.9 | 57.0 / 55.6 / 55.8 | 43.2 / 41.5 / 41.0 | 64.4 / 62.1 / 59.3 | 4.1 / 4.0 / 6.2 | 65.8 / 64.4 / 62.9 |
| health | 33.6 / 31.1 / 33.0 | 31.8 / 29.8 / 30.4 | 20.6 / 18.8 / 20.2 | 36.6 / 33.5 / 35.3 | 1.0 / 1.0 / 2.2 | 42.9 / 41.1 / 41.4 |
| lowret | 42.1 / 39.6 / 40.8 | 40.6 / 39.6 / 38.6 | 27.9 / 26.4 / 26.4 | 45.4 / 42.8 / 43.4 | 1.3 / 1.3 / 2.8 | 50.4 / 48.8 / 47.1 |
| hiinfl | 46.2 / 44.1 / 44.9 | 43.9 / 42.4 / 42.0 | 29.8 / 28.1 / 29.0 | 49.3 / 46.6 / 46.4 | 1.8 / 1.6 / 3.3 | 54.1 / 52.9 / 50.8 |
| hivol | 40.0 / 38.2 / 39.0 | 39.9 / 38.4 / 37.3 | 29.8 / 28.1 / 28.1 | 43.9 / 42.4 / 42.2 | 2.6 / 2.5 / 4.9 | 47.9 / 46.2 / 45.0 |
| history | 2.5 / 1.9 / 3.0 | 2.0 / 2.0 / 2.7 | 1.1 / 1.0 / 1.4 | 4.5 / 4.1 / 4.8 | 0.0 / 0.0 / 0.0 | 5.6 / 5.1 / 6.6 |
| SS cut | 46.2 / 43.9 / 44.3 | 40.8 / 39.8 / 38.9 | 28.1 / 26.1 / 26.5 | 48.5 / 45.8 / 45.7 | 7.5 / 6.9 / 10.5 | 59.0 / 56.7 / 54.3 |
| tax | 33.5 / 30.2 / 32.6 | 30.6 / 28.1 / 29.7 | 20.2 / 17.1 / 19.6 | 35.8 / 32.5 / 34.8 | 0.8 / 0.8 / 1.9 | 41.2 / 40.0 / 39.5 |

The base plan's table is in `analysis/tables/A.md`. No group mean differs from the optimized plan's by more than 2.2 points (`analysis/tables/A_group_scenario.csv`).

### All 52 cases, per scenario

Gap = rule minus Owl, in points, per cell. "> 2" and "> 5" are strict. Source: `analysis/tables/A_scenario_all.csv`.

| plan | scenario | rule fail % (100) | Owl fail % | rule fail % (1,000) | mean gap | worst gap | cells gap > 2 | cells gap >= 2 | cells gap > 5 | cells rule better |
|---|---|---|---|---|---|---|---|---|---|---|
| optimized | base | 26.96 | 25.13 | 26.39 | 1.83 | 7 | 15 | 29 | 3 | 1 |
| optimized | early | 46.27 | 44.42 | 44.16 | 1.85 | 6 | 16 | 27 | 2 | 0 |
| optimized | infl+2 | 50.90 | 49.35 | 48.70 | 1.56 | 6 | 9 | 28 | 1 | 0 |
| optimized | health | 28.92 | 27.04 | 28.18 | 1.88 | 9 | 17 | 28 | 2 | 0 |
| optimized | lowret | 35.83 | 34.27 | 34.26 | 1.56 | 5 | 14 | 23 | 0 | 0 |
| optimized | hiinfl | 38.77 | 37.27 | 37.17 | 1.50 | 5 | 16 | 22 | 0 | 1 |
| optimized | hivol | 35.08 | 33.67 | 33.70 | 1.40 | 6 | 8 | 20 | 1 | 0 |
| optimized | history | 2.85 | 2.56 | 3.34 | 0.29 | 3 | 1 | 2 | 0 | 0 |
| optimized | SS cut | 39.94 | 38.06 | 38.05 | 1.88 | 6 | 15 | 24 | 2 | 0 |
| optimized | tax | 28.10 | 25.96 | 27.38 | 2.13 | 9 | 20 | 30 | 2 | 1 |
| base | base | 27.25 | 25.52 | 26.62 | 1.73 | 7 | 15 | 26 | 3 | 1 |
| base | early | 46.40 | 44.63 | 44.37 | 1.77 | 6 | 19 | 25 | 3 | 0 |
| base | infl+2 | 51.37 | 49.90 | 49.11 | 1.46 | 4 | 11 | 27 | 0 | 2 |
| base | health | 29.46 | 27.58 | 28.46 | 1.88 | 9 | 16 | 26 | 2 | 0 |
| base | lowret | 36.21 | 34.71 | 34.51 | 1.50 | 6 | 12 | 23 | 1 | 1 |
| base | hiinfl | 39.13 | 37.73 | 37.52 | 1.40 | 5 | 14 | 21 | 0 | 0 |
| base | hivol | 35.27 | 34.13 | 33.87 | 1.13 | 6 | 6 | 18 | 1 | 0 |
| base | history | 2.98 | 2.71 | 3.43 | 0.27 | 3 | 1 | 2 | 0 | 0 |
| base | SS cut | 40.21 | 38.60 | 38.29 | 1.62 | 6 | 14 | 20 | 2 | 0 |
| base | tax | 28.15 | 26.13 | 27.51 | 2.02 | 11 | 18 | 27 | 2 | 1 |

### What the tables show

- **Same gap everywhere.** The gap to Owl is about the same in every scenario and on both plans: scenarios move the rule and Owl together. Resampled history has few failures of any kind.
- **Groups.** IV-4 almost never fails. BU and vcases are tight by design. Across their cells, BU-5 and BU-1 have the largest mean gap (2.37 and 2.36 points) and IV-4 the smallest (0.08) (`analysis/tables/A_case_rates.csv`, column `gap_pp`, faster_healthcare_costs excluded).
- **Worst cells.** BU-5_r6, with gaps up to 11 points, and BU-5_r0, with 7 points (`analysis/tables/A_case_rates.csv`). BU-5_r6 is a widowed New York retiree with $922k pre-tax, $601k Roth, $3k taxable and a $92k need (`cases/manifest.json`). Its rule failures cluster in the healthcare (18) and tax-expiry (18) scenarios, then base (11) (`analysis/tables/B_rule_failures.csv`). BU-5_r0 has the most rule failures of any case: 34 per plan (`analysis/tables/B_class_by_case.csv`).
- **100 vs 1,000 paths.** The 1,000-path failure rates are within 5.05 points of the 100-path rates in every group cell, and lower in 75% of them (`analysis/tables/A_group_scenario.csv`).
- **Owl settings.** Owl as committed ("today") and Owl F03 give the same mean failure on the base scenario: 24.02% and 24.03% over the 94 cells that have both (`analysis/tables/A.md`).

## B. Why the rule fails

Every rule-failing path on 100 paths was compared with Owl on the same path (`analysis/b_why.py`, `analysis/b2_timing_tax.py`).

### Classes per scenario

Source: `analysis/tables/B_class_by_scenario.csv`.

| plan | scenario | paths | rule fails | market | tie | rule | rule funds, Owl fails | same, Owl within 0.1% |
|---|---|---|---|---|---|---|---|---|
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

### Classes per spec group

10 scenarios pooled. Source: `analysis/tables/B_class_by_group.csv`. Per case: `analysis/tables/B_class_by_case.csv`.

| plan | group | paths | rule fails | market | tie | rule | rule failures, % of paths | rule failures, % of the rule's failures |
|---|---|---|---|---|---|---|---|---|
| optimized | BU-1 | 8000 | 3155 | 2954 | 47 | 154 | 1.93 | 4.9 |
| optimized | BU-2 | 8000 | 2932 | 2793 | 37 | 102 | 1.27 | 3.5 |
| optimized | BU-3 | 8000 | 2066 | 1911 | 32 | 123 | 1.54 | 6.0 |
| optimized | BU-5 | 8000 | 3394 | 3187 | 42 | 165 | 2.06 | 4.9 |
| optimized | IV-4 | 8000 | 185 | 167 | 11 | 7 | 0.09 | 3.8 |
| optimized | vcases | 12000 | 5616 | 5427 | 52 | 137 | 1.14 | 2.4 |
| base | BU-1 | 8000 | 3156 | 2955 | 51 | 150 | 1.88 | 4.8 |
| base | BU-2 | 8000 | 2933 | 2794 | 36 | 103 | 1.29 | 3.5 |
| base | BU-3 | 8000 | 2080 | 1911 | 29 | 140 | 1.75 | 6.7 |
| base | BU-5 | 8000 | 3396 | 3187 | 46 | 163 | 2.04 | 4.8 |
| base | IV-4 | 8000 | 194 | 190 | 4 | 0 | 0.00 | 0.0 |
| base | vcases | 12000 | 5736 | 5600 | 62 | 74 | 0.62 | 1.3 |

Per case, the highest rule-failure share is 3.4% of paths (BU-5_r0, both plans). Four cases have no rule failure at all: IV-4_r0, IV-4_r1, IV-4_r7 and demo_CA (`analysis/tables/B_class_by_case.csv`).

### How wide the band should be

Owl's answer is not exact to 0.1% of the need:

- The rule funds 4 paths that Owl fails by more than 0.1%. Owl misses those by up to 0.31% (`analysis/tables/Z_checks.csv`).
- The pre-tax-last side check funds 17 paths that Owl fails, all in the earlier test cases. Owl misses those by 0.10% to 0.98%, median 0.24% (`analysis/tables/Z_checks.csv`).
- Owl F03 and Owl as committed differ by up to 0.638% of the need on one path. That check covers the base scenario only: 94 of the 1,144 truth cells (`raw/checks/f03_flips.json`).

So the 0.1% band is narrower than the yardstick's own error. The table shows the classes with wider bands. Source: `analysis/tables/B_tie_band_sensitivity.csv`.

| band | market | tie | rule | rule, % of paths | rule, % of failures |
|---|---|---|---|---|---|
| 0.1% | 33076 | 449 | 1318 | 1.27 | 3.78 |
| 0.2% | 32898 | 918 | 1027 | 0.99 | 2.95 |
| 0.31% | 32710 | 1391 | 742 | 0.71 | 2.13 |
| 0.64% | 32197 | 2474 | 172 | 0.17 | 0.49 |

On the 1,318 rule failures at the 0.1% band, Owl funds the path by at most 0.2% on 136 of them, at most 0.31% on 279 and at most 0.64% on 691 (`analysis/tables/B_rule_failure_owl_margin_bins.csv`). The rest of this section uses the 0.1% band.

### How big the rule failures are, and what rescues them

Shortfalls and margins are in % of the need. V1 to V5 give the share of these paths that the variant funds. The V4 share counts optimized-plan paths only. Source: `analysis/tables/B_rule_failure_summary.csv`. Per path: `analysis/tables/B_rule_failures.csv`.

| set | paths | rule short, median | rule short, p90 | rule short, max | Owl over, median | Owl over, max | V1 | V2 | V3 | V4 (opt.) | V5 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all rule failures | 1318 | 0.57 | 1.24 | 2.19 | 0.61 | 2.64 | 0.2% | 0.0% | 0.0% | 1.3% | 35.7% |
| plan optimized | 688 | 0.56 | 1.20 | 2.15 | 0.62 | 2.64 | 0.3% | 0.0% | 0.0% | 1.3% | 35.2% |
| plan base | 630 | 0.58 | 1.27 | 2.19 | 0.60 | 2.63 | 0.2% | 0.0% | 0.0% | - | 36.3% |
| BU-1 | 304 | 0.52 | 1.03 | 1.40 | 0.61 | 1.67 | 0.0% | 0.0% | 0.0% | 0.0% | 47.0% |
| BU-2 | 205 | 0.51 | 1.02 | 1.60 | 0.47 | 1.34 | 0.0% | 0.0% | 0.0% | 0.0% | 36.1% |
| BU-3 | 263 | 0.73 | 1.37 | 1.67 | 0.78 | 2.28 | 0.0% | 0.0% | 0.0% | 0.0% | 44.5% |
| BU-5 | 328 | 0.72 | 1.48 | 2.19 | 0.74 | 2.64 | 0.3% | 0.0% | 0.0% | 0.0% | 39.6% |
| IV-4 | 7 | 0.47 | 0.91 | 1.02 | 0.21 | 0.50 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| vcases | 211 | 0.41 | 1.00 | 1.75 | 0.51 | 2.30 | 0.9% | 0.0% | 0.0% | 6.6% | 3.3% |

- By scenario, the median shortfall runs from 0.42% (history) to 0.69% (tax). The V5 rescue share runs from 11.3% (SS cut) to 50.0% (lowret) (same file).
- 99.1% of rule failures are rescued by none of V1 to V4 (same file). So the income cap, the HSA order, the HSA cap and the conversions do not cause them. The top-up order and the surplus deposit are not among V1 to V4. The next part tests the order.

### The top-up order

V6 is V0 with pre-tax moved to the end of the top-up: taxable, HSA, Roth, pre-tax. It ran as a side check on 100 paths, every case, both plans and the 10 scenarios. In that run, V0's success matched the main grid on all 104,000 paths. "Tax" is the lifetime tax V0 pays minus V6's, in years of the need, median (for "paths V0 funds", over the paths both fund). Sources: `analysis/tables/Z_topup_order.csv`, `raw/checks/topup_order_check.json`.

| set | paths | V6 funds | share | tax, V0 minus V6 |
|---|---|---|---|---|
| rule failures | 1318 | 1120 | 85.0% | +0.17 |
| ties | 449 | 186 | 41.4% | +0.11 |
| market failures | 33076 | 17 | 0.05% | +0.17 |
| paths V0 funds | 69157 | 69118 | 99.94% | 0.00 |
| rule failures, BU-1 | 304 | 290 | 95.4% | +0.17 |
| rule failures, BU-2 | 205 | 166 | 81.0% | +0.07 |
| rule failures, BU-3 | 263 | 225 | 85.6% | +0.27 |
| rule failures, BU-5 | 328 | 303 | 92.4% | +0.20 |
| rule failures, IV-4 | 7 | 6 | 85.7% | +0.42 |
| rule failures, vcases | 211 | 130 | 61.6% | +0.07 |

- In all, V6 funds 1,323 paths V0 fails and fails 39 paths V0 funds (`raw/checks/topup_order_check.json`). The 39 are 36 vcases paths and 3 IV-4 paths (`analysis/tables/Z_checks.csv`).
- Per cell, V6's success is 1.23 points higher on average (from -2 to +9). Median heirs are 7.25% higher on average over the 725 cells where both fund at least 55% of paths. IV-4 is the exception, at -0.26% (`analysis/tables/Z_topup_order_cells.csv`).
- On rule failures, the extra tax V0 pays (a median 0.17 years) is about the size of their median lifetime shortfall (0.16 years; see "Lifetime tax" below).

So the pre-tax-before-Roth order in the top-up is what turns most of these near misses into failures. V6 has none of the seven figures and no Owl comparison, so it is evidence, not a tested replacement. The owner's order is unchanged in V0.

### When they fail, how deep, and what is left

Sources: `analysis/tables/B2_timing_by_class.csv`, `analysis/tables/B_first_fail_age_by_class.csv`, `analysis/tables/B_failure_balances_by_class.csv`, `analysis/tables/B_empty_accounts_at_failure.csv`.

| class | paths | first fails in the plan's last year | within the last 3 years | first-failure age, median (p10-p90) | worst-year spending, median share of need | Roth at start of failing year, median |
|---|---|---|---|---|---|---|
| market | 33076 | 3.35% | 20.96% | 88 (81-93) | 0.46 | $17,317 |
| rule | 1318 | 90.36% | 100% | 95 (92-95) | 0.80 | $29,030 |
| tie | 449 | 84.41% | 100% | 95 (91-95) | 0.81 | $23,840 |

- **Empty accounts.** At the start of the first failing year, taxable and pre-tax are both empty on 99.5% of rule failures and 97.9% of market failures. Nearly all the others have only taxable empty (`analysis/tables/B_empty_accounts_at_failure.csv`).
- **Nothing left over.** After the failing year, no failing path in any class has taxable, pre-tax or Roth money left. The top-up used everything (`analysis/tables/B_failure_balances_by_class.csv`).
- **Stranded HSA, rule (V0).** The HSA is empty at the start of the first failing year on every failing path but one. No HSA money is stranded at failure (`analysis/tables/E_numeric_by_variant.csv`, all 11 scenarios).
- **Stranded HSA, V2 (Roth before HSA).** 23,120 failing paths still hold HSA money at that point. 1,559 strand some of it behind the cap, with a median of $1,835 (same file). So the HSA-before-Roth order keeps HSA money from being stranded, though it changes no path's outcome (section D).

### Conversions on rule failures

Optimized plan only. The base plan converts nothing. Owl's numbers are its bequest-solve decisions at the need on the same path, put into real dollars with each path's own price level (`analysis/extract.py`). Where Owl's bequest solve failed, its decisions are missing; the last column compares like with like. Source: `analysis/tables/B_rule_failure_by_group_detail.csv`.

| group | rule failures | rule converts, % of paths | rule's lifetime conversions, median | Owl valid paths | Owl missing | Owl's, median (valid paths) | rule's, median (same valid paths) |
|---|---|---|---|---|---|---|---|
| BU-1 | 154 | 68.2 | $19.1k | 154 | 0 | $28.1k | $19.1k |
| BU-2 | 102 | 77.5 | $17.6k | 101 | 1 | $24.1k | $17.6k |
| BU-3 | 123 | 100.0 | $42.3k | 123 | 0 | $45.7k | $42.3k |
| BU-5 | 165 | 79.4 | $10.1k | 160 | 5 | $9.5k | $10.0k |
| IV-4 | 7 | 100.0 | $478.9k | 2 | 5 | $327.9k | $490.8k |
| vcases | 137 | 100.0 | $158.9k | 111 | 26 | $176.0k | $149.5k |

- For BU, the rule converts about as much as Owl, or less. Removing conversions (V4) rescues none of the BU rule failures (`analysis/tables/B_rule_failure_summary.csv`).
- For IV-4, Owl's decisions exist on only 2 of the 7 paths, so there is no comparison. V4 rescues none of the 7.
- For vcases, Owl converts more than the rule on the paths it covers. V4 rescues 9 of the 137 (6.6%).

### Lifetime tax

This compares the replay's lifetime tax per path with each variant's on the same path, in years of the need, median. A positive number means the rule pays more. Owl's per-path tax was not recorded, so there is no direct tax comparison with Owl. Source: `analysis/tables/B2_lifetime_tax_vs_ablations.csv`.

| set | paths | rule minus V1 | rule minus V4 | rule minus V5 |
|---|---|---|---|---|
| rule failures that V5 rescues | 471 | +0.000 | -0.001 | +0.150 |
| rule failures that V5 also fails | 847 | +0.000 | -0.004 | +0.071 |
| paths the rule and V5 both fund | 68960 | -0.090 | -0.105 | +0.061 |
| paths the rule and V1 both fund | 69102 | -0.089 | -0.105 | +0.061 |
| paths the rule and V4 both fund (optimized plan) | 34381 | -0.062 | -0.104 | +0.080 |

- On funded paths, the income cap and the conversions each save about 0.1 years of spending in tax.
- Fixed real dollars (V5) pay about 0.06 years less tax than shares on paths both fund.
- A rule failure's lifetime shortfall is its yearly shortfall times the plan's length. The median is 0.16 years of the need, over a median plan of 28 years. It is 0.094 years on the paths V5 rescues and 0.22 years on the paths V5 also fails (`analysis/tables/Z_checks.csv`).
- So where V5 rescues, its tax saving (0.150) exceeds the shortfall (0.094). Where V5 also fails, its saving (0.071) falls short of the shortfall (0.22). Tax timing explains part of the rule failures, and the top-up order a larger part (interpretation, from this table and the side check above).

### Guardrails on failing and funded paths

Share of paths (%) where each guardrail fired at least once over the plan, on 100 paths. The vcases hold no HSA and are a larger share of market failures than of rule failures. So the right-hand columns repeat the comparison within the groups that hold an HSA (BU and IV-4). Sources: `analysis/tables/B_events_by_class.csv`, `analysis/tables/B_events_by_class_hsa_groups.csv`.

| guardrail | all: funded | market | rule | tie | HSA groups: funded | market | rule | tie |
|---|---|---|---|---|---|---|---|---|
| income cap cut pre-tax outflow | 85.8 | 47.2 | 60.9 | 58.1 | 84.6 | 44.9 | 60.2 | 57.3 |
| income cap cut the conversion | 24.9 | 11.8 | 15.5 | 14.7 | 21.3 | 6.3 | 11.3 | 10.1 |
| cap cut, then top-up drew pre-tax back | 19.8 | 11.2 | 18.2 | 19.2 | 20.4 | 13.0 | 19.0 | 20.9 |
| RMD alone above the income cap | 55.1 | 5.0 | 6.4 | 12.2 | 54.8 | 5.1 | 6.8 | 12.8 |
| conversion share above the conversion cap | 5.1 | 0.1 | 0.2 | 0.4 | 6.2 | 0.1 | 0.2 | 0.6 |
| top-up from pre-tax | 68.1 | 100.0 | 99.8 | 100.0 | 71.2 | 100.0 | 100.0 | 100.0 |
| top-up from HSA | 25.4 | 65.9 | 82.1 | 71.3 | 31.0 | 98.8 | 97.7 | 95.5 |
| top-up from Roth | 40.0 | 99.9 | 99.5 | 98.9 | 42.7 | 100.0 | 100.0 | 100.0 |
| HSA cap clipped the share | 20.3 | 0.0 | 0.0 | 0.0 | 24.9 | 0.0 | 0.0 | 0.0 |
| HSA cap blocked top-up dollars | 6.3 | 3.4 | 9.7 | 9.6 | 7.7 | 5.1 | 11.6 | 12.8 |
| plan draws pre-tax, path's is empty | 37.5 | 99.9 | 99.5 | 98.4 | 40.4 | 100.0 | 100.0 | 100.0 |
| paths | - | - | - | - | 56,509 | 22,049 | 1,107 | 335 |

- Within the HSA groups, rule failures and market failures draw on the HSA in the top-up equally often (97.7% and 98.8%). The difference in the left-hand columns comes from the group mix.
- Rule failures show more blocked HSA top-up dollars (11.6% against 5.1%). But removing the HSA cap rescues none of them.
- Rule failures show more "cap cut, then pre-tax drawn back" (19.0% against 13.0%). Removing the cap rescues 0.2% of them. Drawing pre-tax last (V6) rescues 85%.
- The HSA share clip shows as 0.0 on failing paths. Exactly, it fired on 2 of 34,843 failing paths (`analysis/tables/Z_checks.csv`).

### The reverse: paths the rule funds and Owl fails

There are 4 such paths, plus 5 more where Owl is within 0.1%. Owl misses the need on the 4 by 0.13% to 0.31% (`analysis/tables/B_rule_funds_owl_fails.csv`). They are within the yardstick's own error.

## C. Guardrail invocations

The counts come from the rule's main replay in every ok cell (`raw/replay/<case>/*__V0.json`, `counters.main`). "% py" is the share of path-years where the guardrail fired. "% paths" is the share of paths where it fired at least once. Dollars are real.

### All cases, 10 scenarios

Each plan and path-set column is % py / % paths. "$ per event-year" and "$ % of need" are for the optimized plan on 100 paths. "$ % of need" is the event's dollars as a share of the lifetime need of all paths. Source: `analysis/tables/C_events_all.csv`.

| guardrail | opt 100 | base 100 | opt 1,000 | base 1,000 | 100 paths, both plans: path-years / paths | $ per event-year | $ % of need |
|---|---|---|---|---|---|---|---|
| income cap cut pre-tax outflow | 31.09 / 71.9 | 28.15 / 74.2 | 33.98 / 74.4 | 30.36 / 76.6 | 908,083 / 75,982 | 42,447 | 19.34 |
| of which: conversion cut | 9.47 / 41.2 | 0.00 / 0.0 | 10.60 / 42.6 | 0.00 / 0.0 | 145,239 / 21,412 | 16,351 | 2.27 |
| of which: pre-tax withdrawal cut | 24.81 / 60.9 | 28.15 / 74.2 | 26.97 / 64.4 | 30.36 / 76.6 | 811,783 / 70,247 | 46,951 | 17.07 |
| RMD alone above the income cap | 16.00 / 36.1 | 16.74 / 40.6 | 17.49 / 39.8 | 18.26 / 43.8 | 501,994 / 39,894 | 33,693 | 7.90 |
| RMD floor raised the pre-tax withdrawal | 0.00 / 0.0 | 0.00 / 0.0 | 0.00 / 0.0 | 0.00 / 0.0 | 0 / 0 | - | 0.00 |
| conversion share above the plan's conversion cap | 1.29 / 6.9 | 0.00 / 0.0 | 1.56 / 7.6 | 0.00 / 0.0 | 19,740 / 3,563 | 46,194 | 0.87 |
| HSA cap clipped the HSA share | 0.74 / 12.6 | 0.90 / 14.5 | 0.84 / 14.1 | 1.00 / 15.9 | 25,203 / 14,045 | 9,016 | 0.10 |
| HSA cap blocked top-up dollars | 0.20 / 5.3 | 0.21 / 5.5 | 0.19 / 5.0 | 0.19 / 5.1 | 6,179 / 5,648 | 2,797 | 0.01 |
| shortfall top-up (any account) | 60.86 / 99.2 | 54.60 / 99.1 | 58.13 / 99.1 | 52.65 / 99.1 | 1,770,033 / 103,125 | 17,683 | 15.77 |
| top-up from taxable | 13.03 / 86.1 | 20.30 / 95.2 | 13.48 / 88.1 | 20.34 / 95.2 | 511,049 / 94,245 | 3,730 | 0.71 |
| top-up from pre-tax | 34.03 / 87.4 | 24.64 / 70.2 | 32.42 / 86.4 | 23.69 / 70.2 | 899,275 / 81,958 | 15,507 | 7.73 |
| top-up from HSA | 1.71 / 39.0 | 1.73 / 39.3 | 1.63 / 37.4 | 1.66 / 37.9 | 52,775 / 40,731 | 3,647 | 0.09 |
| top-up from Roth | 18.37 / 65.2 | 13.62 / 54.9 | 16.81 / 62.0 | 12.53 / 52.7 | 490,409 / 62,451 | 26,876 | 7.24 |
| need not met after top-up (a failing year) | 7.95 / 33.4 | 8.06 / 33.6 | 8.13 / 32.1 | 8.23 / 32.4 | 245,518 / 34,843 | 35,819 | 4.17 |
| cap cut, then top-up drew pre-tax back | 1.37 / 16.0 | 1.27 / 18.1 | 1.49 / 17.0 | 1.38 / 19.2 | 40,463 / 17,770 | 2,076 | 0.04 |
| surplus deposited to taxable | 32.20 / 85.9 | 38.32 / 90.7 | 34.69 / 88.2 | 40.07 / 92.3 | 1,081,040 / 91,843 | 18,830 | 8.89 |
| plan's taxable is 0, path holds money | 32.43 / 75.5 | 19.58 / 45.4 | 34.86 / 79.1 | 20.84 / 47.5 | 797,300 / 62,819 | 158,550 (balance) | - |
| plan's HSA is 0, path holds money | 1.34 / 3.3 | 0.22 / 2.5 | 1.47 / 3.7 | 0.24 / 2.8 | 23,871 / 3,016 | 8,311 (balance) | - |
| plan draws taxable, path's is empty | 1.85 / 12.9 | 3.62 / 35.6 | 1.70 / 12.1 | 3.45 / 34.6 | 83,900 / 25,222 | 6,671 | 0.18 |
| plan draws pre-tax, path's is empty | 23.26 / 63.5 | 18.92 / 53.2 | 22.01 / 60.3 | 18.09 / 51.0 | 646,574 / 60,706 | 27,054 | 9.22 |
| plan draws Roth, path's is empty | 5.81 / 27.9 | 5.08 / 23.9 | 5.90 / 26.7 | 5.18 / 22.9 | 167,044 / 26,928 | 17,111 | 1.46 |
| plan draws HSA, path's is empty | 2.42 / 38.4 | 2.51 / 38.9 | 2.31 / 36.8 | 2.42 / 37.4 | 75,656 / 40,205 | 4,996 | 0.18 |
| plan converts, path's pre-tax is empty | 2.48 / 8.9 | 0.00 / 0.0 | 2.40 / 8.1 | 0.00 / 0.0 | 38,032 / 4,614 | 8,272 | 0.30 |

- **Rounded to zero.** The RMD floor row is zero after rounding. Exactly, it fired in one path-year on 1,000 paths: $0.52, IV-4_r7, optimized plan, resampled history (`analysis/tables/Z_checks.csv`).
- **Never fired.** A pre-tax share plus conversion above the balance; the plan's pre-tax or Roth at 0 while the path holds money; an undefined share draining an account; a pre-tax withdrawal below the RMD (`analysis/tables/C.md`).
- **Balances, not flows.** The "plan's ... is 0" dollars are the path's balance in those years, not money moved.
- **100 vs 1,000 paths.** The 1,000-path shares are within 2.9 points (path-years) and 3.6 points (paths) of the 100-path shares for every guardrail (`analysis/tables/C_events_all.csv`).

### Year 0

Every path starts year 0 from the plan's own balances and price level, and the shares and the need are the plan's. So a year-0 event can only come from that year's returns, through the year's tax. Base scenario, 100 paths, all 52 cases: 5,200 path-years in year 0 per plan. Sources: `analysis/tables/Z_year0_events_base.csv`, `analysis/tables/Z_event_sizes_base.csv`.

| event | plan | year 0: path-years | year 0: median $ | year 0: under $1,000 | later years: median $ |
|---|---|---|---|---|---|
| top-up (any) | optimized | 2,780 | 518 | 67.3% | 13,235 |
| top-up (any) | base | 2,256 | 294 | 84.2% | 14,521 |
| top-up from pre-tax | optimized | 1,616 | 296 | 79.1% | 12,274 |
| top-up from pre-tax | base | 409 | 125 | 92.4% | 16,064 |
| income cap binds | optimized | 0 | - | - | 14,623 |
| income cap binds | base | 100 | 17.31 | 100% | 12,385 |
| surplus deposit | optimized | 2,398 | 107 | 93.3% | 6,224 |
| surplus deposit | base | 2,839 | 783 | 51.6% | 7,355 |

- The year-0 top-up is the year's tax settling above the plan's. It is small, but it inflates the top-up's path-year count.
- The base plan's 100 year-0 cap events are all BU-5_r0, all $17.31. They come from a small mismatch between the rule's income figure and the plan's in that year.

### Base scenario, by spec group

Each cell is % path-years / % paths, optimized plan, 100 paths. "Fail year" is a year where the need is not met after the top-up. Source: `analysis/tables/C_events_base_group_plan.csv`. The base plan is in `analysis/tables/C.md`.

| group | income cap binds | cap cut conversion | RMD above cap | conversion cap | HSA cap, share | HSA cap, top-up | top-up any | top-up pre-tax | top-up HSA | top-up Roth | cap cut then pre-tax back | fail year |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BU-1 | 36.4 / 75 | 0.6 / 14 | 14.2 / 30 | 0.0 / 0 | 1.3 / 20 | 0.6 / 15 | 62.8 / 99 | 36.2 / 92 | 3.1 / 62 | 19.8 / 65 | 1.3 / 20 | 6.0 / 32 |
| BU-2 | 23.2 / 72 | 0.0 / 0 | 20.7 / 53 | 0.0 / 0 | 1.1 / 19 | 0.4 / 10 | 60.4 / 98 | 35.3 / 90 | 2.7 / 58 | 18.1 / 62 | 0.3 / 7 | 5.5 / 30 |
| BU-3 | 27.5 / 73 | 8.2 / 68 | 22.1 / 48 | 0.0 / 0 | 1.0 / 15 | 0.3 / 9 | 63.7 / 100 | 33.9 / 90 | 2.9 / 58 | 19.6 / 61 | 0.4 / 6 | 3.3 / 19 |
| BU-5 | 35.4 / 75 | 1.5 / 17 | 15.2 / 30 | 0.0 / 0 | 0.6 / 14 | 0.2 / 6 | 60.7 / 98 | 34.4 / 91 | 2.5 / 58 | 20.7 / 64 | 1.2 / 17 | 7.3 / 35 |
| IV-4 | 37.0 / 76 | 31.4 / 75 | 13.0 / 32 | 5.2 / 43 | 0.9 / 17 | 0.0 / 0 | 53.0 / 100 | 27.6 / 70 | 0.0 / 0 | 11.2 / 47 | 0.3 / 9 | 0.1 / 1 |
| vcases | 34.1 / 74 | 11.4 / 67 | 9.9 / 28 | 0.0 / 0 | 0.0 / 0 | 0.0 / 0 | 61.5 / 100 | 35.3 / 80 | 0.0 / 0 | 14.0 / 64 | 1.6 / 12 | 10.6 / 39 |

The vcases hold no HSA. Their conversion cap binds rarely: 8 path-years in the base scenario and 204 over the 10 scenarios, 138 of them in resampled history. By case: demo_ns42 161, demo_CA 42, late_claim_62_70 1 (`analysis/tables/Z_checks.csv`, `analysis/tables/Z_xmax_vcases.csv`).

### By scenario, all groups

Each cell is % path-years / % paths, optimized plan, 100 paths. Source: `analysis/tables/C_events_scenario_plan.csv`. The base plan is in `analysis/tables/C.md`.

| scenario | income cap binds | cap cut conversion | RMD above cap | conversion cap | HSA cap, share | HSA cap, top-up | top-up any | top-up pre-tax | top-up HSA | top-up Roth | cap cut then pre-tax back | fail year |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| base | 32.6 / 74 | 10.0 / 42 | 15.2 / 36 | 1.0 / 7 | 0.7 / 13 | 0.2 / 6 | 60.2 / 99 | 33.7 / 85 | 1.6 / 36 | 16.7 / 61 | 0.9 / 12 | 5.7 / 27 |
| early | 18.1 / 59 | 5.7 / 34 | 7.1 / 20 | 0.5 / 4 | 0.4 / 7 | 0.2 / 5 | 67.5 / 100 | 38.0 / 93 | 2.1 / 49 | 23.5 / 80 | 0.4 / 8 | 12.6 / 46 |
| infl+2 | 19.7 / 63 | 6.2 / 36 | 7.9 / 24 | 0.8 / 6 | 0.3 / 5 | 0.2 / 5 | 69.8 / 100 | 39.4 / 94 | 2.1 / 50 | 23.4 / 83 | 1.7 / 17 | 12.7 / 51 |
| health | 32.0 / 74 | 9.8 / 42 | 15.0 / 36 | 1.0 / 7 | 0.3 / 5 | 0.1 / 2 | 62.9 / 99 | 35.1 / 87 | 1.6 / 37 | 17.6 / 64 | 1.6 / 18 | 6.2 / 29 |
| lowret | 25.9 / 69 | 8.1 / 40 | 11.4 / 29 | 0.7 / 6 | 0.5 / 9 | 0.2 / 7 | 64.4 / 99 | 36.4 / 88 | 1.9 / 43 | 19.5 / 72 | 0.7 / 11 | 8.1 / 36 |
| hiinfl | 25.1 / 68 | 7.8 / 39 | 11.1 / 29 | 0.8 / 6 | 0.5 / 8 | 0.2 / 6 | 66.8 / 100 | 37.8 / 91 | 2.0 / 46 | 20.8 / 76 | 1.3 / 15 | 8.9 / 39 |
| hivol | 30.7 / 73 | 9.5 / 42 | 15.5 / 37 | 1.1 / 7 | 0.7 / 13 | 0.2 / 5 | 58.6 / 99 | 31.6 / 86 | 1.7 / 39 | 17.9 / 64 | 0.8 / 11 | 9.1 / 35 |
| history | 69.6 / 94 | 19.8 / 54 | 50.8 / 85 | 5.3 / 14 | 2.7 / 42 | 0.1 / 2 | 26.6 / 97 | 13.6 / 68 | 0.4 / 7 | 3.5 / 12 | 1.1 / 14 | 0.6 / 3 |
| SS cut | 26.1 / 72 | 8.1 / 42 | 11.7 / 30 | 0.9 / 6 | 0.6 / 11 | 0.4 / 10 | 68.9 / 99 | 37.9 / 91 | 2.1 / 45 | 23.1 / 78 | 2.4 / 20 | 9.4 / 40 |
| tax | 31.0 / 73 | 9.7 / 42 | 14.4 / 34 | 0.9 / 6 | 0.7 / 13 | 0.2 / 6 | 63.0 / 100 | 36.7 / 90 | 1.7 / 38 | 17.6 / 63 | 2.8 / 35 | 6.1 / 28 |

The pattern is simple:

- On good paths the path's pre-tax balance grows past the plan's. Then the income cap, the RMD-above-cap case and the HSA share clip fire. Resampled history is the extreme case.
- On poor paths the shares give too little. Then the top-up fires, and the plan's draws meet empty accounts. Early losses, extra inflation and the Social Security cut are the extreme cases.

The full group x scenario x plan grid for every guardrail is in `analysis/tables/C_events_group_scenario_plan.csv`. Group-by-scenario grids for ten guardrails and both plans are in `analysis/tables/C2.md` (one CSV each: `analysis/tables/C2_<event>_<plan>.csv`).

### Highlights

**RMD above the income cap.** Here the cap cannot hold: the required withdrawal alone puts income over the line. The rule pays the RMD and lets income exceed the cap.

- It fires in 16% to 18% of path-years (`analysis/tables/C_events_all.csv`).
- In the base scenario it starts at age 73 (75 for IV-4). Its path-years sit at a median age of 82.3 to 85.2 (`analysis/tables/C_rmd_over_cap_ages_base.csv`).
- In the base scenario it covers 9.9% (vcases) to 22.1% (BU-3) of path-years by group. In resampled history it covers 40.8% to 59.9% (`analysis/tables/C2_rmd_over_cap_optimized.csv`).
- It marks good paths. On 1,000 paths, 4.7% of paths where it fired fail, against 52.0% where it did not (`analysis/tables/C_cooccurrence_1000.csv`).
- Income above the cap averages $33,693 per path-year where it fires (optimized plan, 100 paths; `analysis/tables/C_events_all.csv`). It is a tax cost on rich paths, not a funding risk.

**HSA cap.**

- For the groups that hold an HSA, the share clip fires in 0.6% to 1.3% of path-years in the base scenario and 2.1% to 4.8% in resampled history (`analysis/tables/C2_hsa_cap_shares_optimized.csv`).
- The top-up block fires in at most 1.0% of path-years in any group, scenario and plan (`analysis/tables/C2_hsa_cap_topup_optimized.csv`, `analysis/tables/C2_hsa_cap_topup_base.csv`).
- The share clip almost never fires on a failing path: 2 of 34,843 on 100 paths and 19 of 335,403 on 1,000 paths (`analysis/tables/Z_checks.csv`).
- It moves $9,920 to $11,186 per path-year where it fires. The top-up block moves $2,507 to $3,291 (`analysis/tables/C_hsa_by_group.csv`). Together that is 0.11% of the lifetime need (`analysis/tables/C_events_all.csv`).
- Removing the cap (V3) leaves every path's outcome unchanged (`analysis/tables/D_path_flips_vs_v0.csv`).

**Top-up account mix.** Share of top-up dollars from each account, 100 paths, 10 scenarios pooled. Source: `analysis/tables/C_topup_mix.csv`.

| group | plan | top-up $ as % of lifetime need | taxable | pre-tax | HSA | Roth |
|---|---|---|---|---|---|---|
| BU-1 | optimized | 15.8 | 1.7 | 46.3 | 0.9 | 51.0 |
| BU-2 | optimized | 16.7 | 3.0 | 45.0 | 0.8 | 51.2 |
| BU-3 | optimized | 18.7 | 4.8 | 39.6 | 1.0 | 54.6 |
| BU-5 | optimized | 16.4 | 1.9 | 47.0 | 0.6 | 50.5 |
| IV-4 | optimized | 11.8 | 14.9 | 57.5 | 0.0 | 27.6 |
| vcases | optimized | 15.4 | 5.3 | 61.6 | 0.0 | 33.1 |
| IV-4 | base | 5.2 | 93.5 | 5.3 | 0.2 | 1.0 |
| vcases | base | 13.8 | 18.2 | 66.4 | 0.0 | 15.3 |

- The BU households have little taxable money, so their top-up comes from pre-tax and Roth. Their base-plan rows are within 2.2 points of the optimized rows (same file).
- IV-4's optimized plan uses up its taxable account early: the plan's own taxable balance is 0 in 7 to 28 of its years, against none for the base plan (`plan_info.plan_empty_years` in the IV-4 replay cells, extracted to `analysis/data/cells.parquet`). So its top-up leans on pre-tax and Roth. Its base plan tops up almost only from taxable.

**Which guardrails go with failure.** On 1,000 paths, all but 35 of the 335,403 failing paths drew pre-tax money in the top-up, and all but 585 drew Roth (`analysis/tables/Z_checks.csv`). On 99.7% the plan wanted pre-tax money from an empty account (`analysis/tables/C_cooccurrence_1000.csv`). These are signs of money running out, not causes. The income cap, the RMD-above-cap case, the conversion cap and the HSA share clip are all more common on funded paths (same file).

**The cap undone.** In 1.3% to 1.5% of path-years (16% to 19% of paths), the income cap cut pre-tax money and the top-up drew pre-tax money back in the same year. The amount is small: $2,076 per path-year on the optimized plan (`analysis/tables/C_events_all.csv`).

## D. Ablations: what each guardrail is worth

Units:

- success, shortfall severity and the stress risks: percentage points
- 10th-percentile spending ("p10"): % of the need
- median heirs: % of the reference, only on cells where both sides fund at least 55% of paths (below that the median path leaves 0)

Each cell is mean / mean absolute / worst, over all cells: 100 paths, both plans, 10 scenarios.

### Against the rule (variant minus V0)

Source: `analysis/tables/D_all_vs_V0.csv`.

| variant | success | p10 spend | median heirs | shortfall sev. | health risk | early risk | infl. risk |
|---|---|---|---|---|---|---|---|
| V1 no income cap | -0.04 / 0.06 / -2.0 | -0.01 / 0.01 / -0.2 | -0.58 / 0.88 / -15.5 | +0.00 / 0.02 / -0.6 | +0.02 / 0.12 / -4.0 | -0.01 / 0.10 / -4.0 | -0.03 / 0.10 / +4.0 |
| V2 Roth before HSA | +0.00 / 0.00 / +0.0 | -0.00 / 0.00 / -0.6 | -0.01 / 0.01 / -1.5 | +0.00 / 0.00 / +0.0 | +0.00 / 0.00 / +0.0 | +0.00 / 0.00 / +0.0 | +0.00 / 0.00 / +0.0 |
| V3 no HSA cap | +0.00 / 0.00 / +0.0 | +0.00 / 0.00 / +0.0 | +0.01 / 0.01 / +0.4 | +0.00 / 0.00 / +0.0 | +0.00 / 0.00 / +0.0 | +0.00 / 0.00 / +0.0 | +0.00 / 0.00 / +0.0 |
| V4 no conversions | -0.48 / 0.55 / -8.0 | -0.38 / 0.42 / -5.5 | -7.07 / 7.19 / -70.2 | +0.06 / 0.20 / +3.1 | +0.01 / 0.78 / +12.0 | -0.15 / 0.77 / -12.0 | +0.14 / 0.98 / +16.0 |
| V5 fixed dollars, no cap | +0.37 / 0.73 / -7.0 | -0.75 / 0.84 / -2.5 | +3.22 / 5.25 / +202.0 | +0.61 / 0.70 / +3.3 | +0.08 / 1.17 / +12.0 | -0.04 / 1.48 / -12.0 | +0.30 / 1.12 / +12.0 |

### Against Owl (variant minus Owl F03)

Source: `analysis/tables/D_all_vs_Owl.csv`.

| variant | success | p10 spend | median heirs | shortfall sev. | health risk | early risk | infl. risk |
|---|---|---|---|---|---|---|---|
| V0 rule | -1.53 / 1.55 / -11.0 | -0.76 / 0.79 / -2.4 | -7.53 / 7.79 / -74.2 | +0.32 / 0.60 / -5.4 | +0.00 / 1.53 / +16.0 | +0.42 / 2.30 / +16.0 | -0.17 / 1.87 / -12.0 |
| V1 | -1.57 / 1.59 / -11.0 | -0.77 / 0.80 / -2.4 | -8.08 / 8.33 / -74.2 | +0.32 / 0.60 / -5.4 | +0.02 / 1.54 / +16.0 | +0.39 / 2.31 / +16.0 | -0.21 / 1.87 / -12.0 |
| V2 | -1.53 / 1.55 / -11.0 | -0.76 / 0.80 / -2.4 | -7.54 / 7.80 / -74.2 | +0.32 / 0.60 / -5.4 | +0.00 / 1.53 / +16.0 | +0.42 / 2.30 / +16.0 | -0.17 / 1.87 / -12.0 |
| V3 | -1.53 / 1.55 / -11.0 | -0.76 / 0.79 / -2.4 | -7.52 / 7.78 / -74.2 | +0.32 / 0.60 / -5.4 | +0.00 / 1.53 / +16.0 | +0.42 / 2.30 / +16.0 | -0.17 / 1.87 / -12.0 |
| V4 | -2.07 / 2.07 / -12.0 | -1.19 / 1.19 / -6.0 | -14.68 / 14.68 / -74.3 | +0.41 / 0.71 / -5.3 | +0.08 / 1.90 / +16.0 | +0.47 / 2.76 / +20.0 | +0.12 / 2.67 / +16.0 |
| V5 | -1.17 / 1.17 / -11.0 | -1.51 / 1.51 / -3.4 | -5.85 / 5.95 / -66.6 | +0.88 / 1.03 / -4.4 | +0.08 / 1.64 / +16.0 | +0.34 / 1.84 / +20.0 | +0.03 / 1.68 / +12.0 |

### Paths that change outcome against the rule

100 paths, 10 scenarios. Source: `analysis/tables/D_path_flips_vs_v0.csv`. V6 is in section B.

| variant | paths | funds where the rule fails | fails where the rule funds |
|---|---|---|---|
| V1 | 104,000 | 12 | 55 |
| V2 | 104,000 | 0 | 0 |
| V3 | 104,000 | 0 | 0 |
| V4 (optimized only) | 52,000 | 19 | 271 |
| V5 | 104,000 | 580 | 197 |

### Reading

- **Income cap (V1).** A small, steady gain. Without it, success drops 0.04 points and median heirs 0.58%. Lifetime tax on paths both fund rises by a median 0.09 years of spending (`analysis/tables/B2_lifetime_tax_vs_ablations.csv`). It matters most for vcases and BU-5 heirs, which fall 1.55% and 1.19% without it (`analysis/tables/D_group_vs_V0.csv`).
- **HSA order (V2) and HSA cap (V3).** Average effect at most 0.01 points or 0.01% on any figure. The HSA balances here are small. The order still decides what is left in the HSA on failing paths (section B).
- **Conversions (V4).** The largest effect. Without them:
  - IV-4 loses 0.54 points of success, 1.78% of the need in p10 and 20.70% of median heirs.
  - vcases lose 1.67 points, 0.45% and 14.05%.
  - BU barely changes (`analysis/tables/D_group_vs_V0.csv`).

  So the rule does carry the value of Owl's conversions into the scenarios. V4 costs 0.19 (history) to 0.98 (infl+2) points of success, depending on the scenario (`analysis/tables/D_scenario_vs_V0.csv`).
- **Fixed real dollars with no income cap (V5).** A trade-off, not a gain. It changes two things, so the table cannot say which one does what. It funds 580 paths the rule fails and fails 197 the rule funds, for +0.37 points of success. But its p10 is 0.75% of the need lower, and its failing paths fall further short (+0.61 points of shortfall severity). Against Owl it is further off than the rule on p10 and on severity.
- **1,000 paths, base scenario.** The same picture (`analysis/tables/D_1000_base_vs_v0.csv`):
  - V1: -0.03 points of success.
  - V4: -0.45 points and -6.51% heirs.
  - V5: +0.40 points of success, -0.80% of the need in p10, +0.80 points of shortfall severity.

All seven figures by group and by scenario, against V0 and against Owl, are in `analysis/tables/D_group_vs_V0.csv`, `D_scenario_vs_V0.csv`, `D_group_vs_Owl.csv` and `D_scenario_vs_Owl.csv`.

### Does the rule keep the optimized plan's edge?

Optimized plan minus base plan, mean over cases and the 10 scenarios, 100 paths. On Owl's side, the optimized plan has its first-year conversion pinned and is free after that, while the base plan's conversions are pinned at zero every year (Terms). Source: `analysis/tables/G_edge_group.csv`. By scenario: `analysis/tables/G_edge_group_scenario.csv`.

| group | success, rule / Owl (points) | p10, rule / Owl (% of need) | median heirs, rule / Owl (%) |
|---|---|---|---|
| BU-1 | +0.01 / +0.00 | +0.01 / +0.02 | +0.31 / +0.28 |
| BU-2 | +0.01 / +0.04 | +0.02 / +0.02 | +0.31 / +0.36 |
| BU-3 | +0.18 / +0.01 | +0.07 / -0.00 | +1.46 / +0.64 |
| BU-5 | +0.03 / +0.01 | +0.00 / +0.01 | +0.74 / +0.12 |
| IV-4 | +0.11 / +0.23 | +0.82 / +1.08 | +21.01 / +22.94 |
| vcases | +1.00 / +1.51 | +0.26 / +0.52 | +12.90 / +19.32 |

- For IV-4 the rule keeps the heir advantage in every scenario: +17.4% to +23.5% under the rule, against +20.7% to +26.2% under Owl (`analysis/tables/G_edge_group_scenario.csv`).
- For vcases it keeps about two thirds of the heir advantage on average.

## E. Approach-level failures and numerical checks

Source: `analysis/tables/E.md` and the CSVs it names.

### Cases that did not run

From `analysis/tables/E_case_status.csv` and `cases/manifest.json`:

- **Owl cannot solve the plan at the need (9 cases).** All 8 SR-4 records: Owl can fund only 38.65% to 85.03% of the need at average rates. Also demo_ns64, at 93.06%.
- **The replay refuses the plan (1 case).** demo_aca12, because of its ACA premium.
- **Left out (1 case).** working_bypass, a working household.
- **Married (96 records).** The 12 married specs were not built, 8 draws each: BR-7, BU-4, IV-1, IV-2, IV-3, IV-5, IV-7, SR-1, SR-2, SR-3, SR-5 and SR-7.
- **Scenario not run.** longer_life adds years the plan has no decisions for (`rules/replay_report.md`).

So 52 of the 63 listed cases ran. Of the 18 in-scope retiree specs, 5 have runnable cases.

### Mean-path reproduction

The rule itself (V0, revision 2026-12-06b) was replayed on Owl's own average path (`rerun/meanpath_v0.py`, `rerun/meanpath_v0.json`; summary in `analysis/tables/E.md`):

- It funds the need in all 104 plan runs. The lowest year's spending is 0.9999963 of the need.
- Heirs are within -0.32% to +0.53% of Owl's, on the 100 runs where Owl leaves a bequest. Total conversions differ by at most $529.
- The income cap still fires on that path in 79 runs, a median $317 over the whole plan. The largest is $19,316 (demo_maxspend, optimized plan). The top-up fires in 68 runs, a median $73; the largest is $21,138.
- In the BU-3 runs the cap cuts up to $15,336 over a few years and the top-up draws it back from pre-tax. Their heirs end up to 0.26% below Owl's (`rerun/meanpath_v0.json`).

These firings mean the rule's ordinary-income figure differs a little from the plan's in some years. The cause was not traced. It does not stop the rule from funding the need on that path.

### Numerical checks on 7,904 replay cells

From `analysis/tables/E_numeric_checks.csv` and `analysis/tables/E_numeric_by_variant.csv`:

- No NaN in any figure or any per-path spending. No negative value in any per-path money field. This holds on both the 100-path and 1,000-path sets.
- In every cell, the number of failing paths equals the number of paths with a failing year.
- No failing path has taxable, pre-tax or Roth money left after its first failing year. The top-up never stopped short. Its convergence is not logged separately, and this check is the evidence that it worked.
- No p10 sits at the search's upper end (twice the need).
- No plan year draws from an empty account, and no plan year has a share above 1. The pre-tax share plus conversion never exceeded the balance. No undefined share drained an account.
- The RMD floor fired once in all rule (V0) cells ($0.52), and no variant leaves the RMD unmet. Only V5 needs the floor, in 1,054,738 path-years. V5's conversion was cut for the RMD's room in 3,602 path-years (`analysis/tables/Z_checks.csv`).

### The Owl yardstick

From `analysis/tables/E_owl_checks.csv`:

- All 1,144 F03 cells and 94 today cells are ok.
- No path needed Owl's fallback or walk-back. Every loop ended monotonic or oscillatory. No spending decision is NaN.
- On 125 F03 paths that Owl funds, Owl's bequest solve failed (13 more in the today cells; `analysis/data/truth_cells.parquet`, column `bequest_infeasible_on_funded`). Their heirs count as 0 in Owl's figures. That makes Owl's median heirs slightly low, so the true heirs gap may be slightly larger than shown (estimate). Their bequest decisions are NaN and are treated as missing in section B.

### F03 against today

On the base scenario, 3 of 9,400 path-plans flip, and 2 of 7,050 stress paths. The largest per-path spending gap is 0.638% of the need (`raw/checks/f03_flips.json`). Classifying the rule's failing paths against Owl as committed changes 3 of them, from market to tie. No rule failure changes class (`analysis/tables/E_class_F03_vs_today.csv`). This check covers the base scenario only.

### Same test counted once

faster_healthcare_costs and stress_healthcare give identical rule outcomes and identical Owl outcomes on all 10,400 paths (`analysis/tables/E.md`).

### What the health scenarios test

Owl's healthcare stress raises Medicare premiums (the base premium plus IRMAA) and the HSA cap. The rest of each record's health bill sits in the need and grows with general inflation, in the replay and in Owl. For the 40 persona records, the base Medicare premium is 27.1% to 39.0% of the health bill. The rest of the bill is 5.2% to 10.5% of the need (`raw/checks/health_shares.json`, `analysis/tables/Z_checks.csv`). So the health scenarios understate a full medical-cost shock, and the HSA cap grows faster than the spending it is meant to pay.

## F. The rule against Owl on the seven figures

Each cell is rule minus Owl: mean / mean absolute / worst, over cells. Units are as in section D. On the three stress scenarios, Owl reports only success, p10 and heirs. Sources: `analysis/tables/F_all.csv`, `analysis/tables/F_by_group.csv`, `analysis/tables/F_by_scenario.csv`. Per cell: `analysis/tables/F_v0_minus_owl_by_cell.csv`.

| plan | success | p10 spend | median heirs | shortfall sev. | health risk | early risk | infl. risk |
|---|---|---|---|---|---|---|---|
| optimized | -1.59 / 1.60 / -9.0 | -0.81 / 0.83 / -2.4 | -8.09 / 8.33 / -66.9 | +0.33 / 0.63 / -5.4 | -0.04 / 1.56 / +12.0 | +0.47 / 2.43 / +16.0 | -0.14 / 1.95 / -12.0 |
| base | -1.48 / 1.50 / -11.0 | -0.71 / 0.75 / -2.4 | -6.96 / 7.24 / -74.2 | +0.30 / 0.56 / -5.4 | +0.04 / 1.49 / +16.0 | +0.36 / 2.16 / +12.0 | -0.20 / 1.80 / -12.0 |

### By group, optimized plan

The base plan is in `analysis/tables/F.md`.

| group | success | p10 spend | median heirs | shortfall sev. |
|---|---|---|---|---|
| BU-1 | -2.35 / 2.35 / -6.0 | -0.85 / 0.85 / -1.5 | -12.50 / 12.50 / -35.2 | +0.31 / 0.52 / -3.5 |
| BU-2 | -1.56 / 1.56 / -6.0 | -0.86 / 0.86 / -1.5 | -9.56 / 9.56 / -57.7 | +0.36 / 0.79 / -5.4 |
| BU-3 | -1.82 / 1.82 / -5.0 | -1.23 / 1.23 / -2.3 | -5.84 / 5.84 / -25.6 | +0.34 / 0.75 / -2.8 |
| BU-5 | -2.36 / 2.36 / -9.0 | -0.99 / 0.99 / -2.0 | -14.73 / 14.73 / -66.9 | +0.56 / 0.90 / -2.3 |
| IV-4 | -0.14 / 0.14 / -2.0 | -0.27 / 0.43 / -1.6 | -2.00 / 2.15 / -9.7 | +0.02 / 0.24 / -4.2 |
| vcases | -1.39 / 1.44 / -6.0 | -0.69 / 0.70 / -2.4 | -9.02 / 10.43 / -50.6 | +0.39 / 0.60 / -3.0 |

### Reading

- **Success, p10 and severity.** Success and p10 are always a little lower than Owl's, and shortfall severity a little higher. By scenario, the mean success gap runs from -0.27 points (history, base plan) to -2.13 points (tax, optimized plan) (`analysis/tables/F_by_scenario.csv`).
- **Heirs.** The BU heir gaps of 6% to 15% look large in percent. In years of spending they are 0.42 to 0.54 years, because BU median heirs are only 2.8 to 6.9 years of spending (`analysis/tables/X_heirs_years.csv`). Owl's per-path heirs are its best bequest with the path's future known. No rule that decides each year from what is known at its start can be expected to match them.
- **Stress risks.** These are noisy. Each rests on 25 paths, so one path is 4 points. Their mean gaps are under 0.5 points, but single cells move by up to 16 points.

## What this run cannot say

- **Couples.** None were run.
- **Shortfall-risk households (SR-4).** There is no case.
- **HSA-heavy households.** The largest HSA here is $17,365. The two HSA test cases were not in this grid.
- **Conversion-heavy households beyond IV-4 and the earlier test cases.** The BU optimized plans convert little (`cases/convert_report.md`).
- **Lifetime tax against Owl's on the same path.** Owl's tax was not saved.
- **A full medical-cost shock.** The health scenarios inflate only Medicare premiums and the HSA cap (section E).
- **Whether pre-tax last is better overall.** V6 was a side check: success, tax and heirs on 100 paths, with no seven figures and no Owl comparison.
- **What the surplus deposit is worth.** No variant switches it off.
- **The F03 settings outside the base scenario.** Their check against Owl as committed covers the base scenario only.
- **The full need before 65.** Before 65 the persona cases' need is short by the base Medicare premium. For IV-4 that is 4.1% to 4.9% of the need for 4 or 5 years (`cases/convert_report.md`).
- **Plans that start in another year.** The cases are tied to 2026 (`cases/load.py`).

## Files

**Data extraction.** `analysis/extract.py` reads `raw/` once and writes `analysis/data/*.parquet`, under the CPU lock.

**Analysis scripts:**

| Script | Section |
|---|---|
| `analysis/a_failure_rates.py` | A |
| `analysis/b_why.py`, `analysis/b2_timing_tax.py` | B |
| `analysis/c_guardrails.py`, `analysis/c2_pivots.py` | C |
| `analysis/df_figures.py` | D, F and the edge table |
| `analysis/e_approach.py` | E |
| `analysis/s_totals.py` | summary totals |
| `analysis/x_checks.py` | bank overlap and heirs in years |
| `analysis/z_final_checks.py` | exact counts, year 0, the top-up order side check, health shares |

**Shared code and running.** `analysis/common.py` holds the shared constants and helpers. `analysis/run_all.sh` runs everything in order; its last run log is `analysis/run_all.log`.

**Tables.** `analysis/tables/` holds every table cited above as CSV, and each section as `.md`.

**Re-run and side checks** (`rerun/`; each pins the date to 2026-12-06, the setup cache key, and runs under the CPU lock where it does real work):

- `rerun/rerun_replay.py`: the full replay grid after the fixes. Log: `raw/phase6_rerun_fix.out`.
- `rerun/test_fix.py`: a quick test of the two fixes against the archived cells.
- `rerun/meanpath_v0.py`: the rule on Owl's own average path. Output: `rerun/meanpath_v0.json`.
- `rerun/topup_order_check.py`: V6, pre-tax last. Output: `raw/checks/topup_order_paths.parquet`, `raw/checks/topup_order_check.json`.
- `rerun/event_sizes.py`: year-0 against later event sizes. Output: `raw/checks/event_sizes_base.json`.
- `rerun/health_shares.py`: what the health scenarios shock. Output: `raw/checks/health_shares.json`.
- `rerun/report_tables.py`: prints the tables of this report from `analysis/tables/`.

**Inputs, read only:**

- `raw/index.json`
- `raw/replay/`
- `raw/truth/`
- `raw/checks/`
- `cases/manifest.json`
- `cases/convert_report.md`
- `rules/replay_report.md`

**Before the fixes.** `archive/2026-12-06_before_fixes/` holds the old rule code, analysis code, tables, data, run log and replay cells.

**What was not done.**

- No Owl solve was made in this pass. The Owl truth does not depend on the rule, so it was not re-run. The mc100 market paths were regenerated, without any solve, only to put Owl's nominal decisions into real dollars (`analysis/extract.py`, `gamma_for`).
- No path-level re-solve logic was built or tested.
- The integrate worktree is untouched (`git status` empty).
