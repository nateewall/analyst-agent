# The cap-aware top-up (V7) against today's order, pre-tax last and Owl

Run on 2026-12-07 with the date pinned to 2026-12-06. File paths are relative to `broad/topup/` unless they start with `broad/`. `analysis/run_all.sh` rebuilds every table from the raw cells.

## Summary

Some years, the planned withdrawals do not cover the spending need. The rule then tops up from the accounts in a fixed order. Today's order (V0) is taxable, then pre-tax, then HSA, then Roth. Roth comes last, as the owner prefers. But taking pre-tax money first can push the year's taxable income above the level the plan itself chose for that year.

V7 changes one thing. It takes pre-tax money only up to the plan's income level for the year. Then it takes HSA, then Roth. It goes back to pre-tax above that level only when HSA and Roth are used up. In a year with enough room under the plan's level, V7 does exactly what V0 does.

V6, the comparison, puts pre-tax last in every year. Owl is the planner that sees each market path in advance. No real rule can match it, so it serves as the yardstick.

The test covers 52 households, each with a base plan and an optimized plan, under 10 market scenarios. Each combination has 100 market paths with Owl's answer, 104,000 paths in all. A second set of 1,000 paths per combination, 1,040,000 paths in all, checks the rules alone.

- **How often V7 fails.** V7 cannot fund the need on 32.71% of paths. V0 fails on 33.50%, V6 on 32.27% and Owl on 31.97% (`analysis/tables/A_pooled.csv`).
  - V7 ends 0.75 points behind Owl, against 1.53 points for V0. So V7 closes about half of V0's gap. V6 leaves 0.30 points.
  - The 1,000-path set gives the same order: 32.25% for V0, 31.11% for V6 and 31.52% for V7 (same file).
- **What the gain is made of.** V7 funds 836 paths that V0 fails, and fails 16 that V0 funds (`analysis/tables/B_flips_by_group.csv`).
  - The rescues are late misses. On 823 of the 836, V0 was short only in the last year. In that year V0 still paid a median 88.4% of the need (`analysis/tables/R_flip_profile.csv`).
  - The breaks are the same kind. 15 of the 16 are short only in the last year, where V7 pays a median 95.6% of the need. The worst one pays 55.3% (same file).
  - On the 1,000-path set, V7 rescues 7,692 paths and breaks 147 (`analysis/tables/G_1000_flips.csv`).
- **Failures the rule itself causes.** On 1,318 paths, V0 falls short while Owl, facing the same markets, funds the need (`analysis/tables/B_class_bands.csv`).
  - V7 funds 696 of them and V6 funds 1,120 (`analysis/tables/B_v0_rule_failures_fate.csv`).
  - Counting its own failures, V7 has 525 rule failures, 518 of them carried over from V0. V6 has 140 (`analysis/tables/B_class_bands.csv`, `analysis/tables/B_transitions.csv`).
  - Owl's own answer can be off by up to about 0.64% of the need (`broad/report.md`). At that wider band V0 has 172 rule failures. V7 funds 69 of them and V6 funds 166 (`analysis/tables/R_band_fate.csv`).
- **The cost to "Roth last".** V7 keeps Roth behind pre-tax money only up to the plan's income level. Above that level, Roth comes first. This happens often (`analysis/tables/R_roth_ahead_shares.csv`):
  - in 40% of the years with a top-up, and in 70% of the years in which the top-up takes any Roth;
  - V7's top-up takes Roth in 32.50% of path-years, twice V0's 16.00%.
  - By dollars the cost is smaller. 40% of V7's Roth top-up dollars come while pre-tax money is left. They add up to 2.78% of the lifetime need (`analysis/tables/D_share_of_roth_topup.csv`, `analysis/tables/D_all.csv`).
  - For V6: 63% of top-up years, 98% of Roth top-up years, 98% of Roth top-up dollars and 7.28% of the lifetime need. For V0 all of these are zero by design.
- **Income above the plan's level.** V0 tops up with pre-tax money above the plan's income level in 20.38% of path-years. V7 does so in 0.63%, V6 in 2.93% (`analysis/tables/E_cap_all.csv`).
- **Tax and heirs.** On paths both fund, V7's mean lifetime tax is slightly below V0's and V6's is slightly above (`analysis/tables/F_paths_tax_heirs_vs_v0.csv`). On paths all three fund, heirs get a mean of 0.068 to 0.069 years of spending more under V7 than under V0 (`analysis/tables/D_end_balances_all_fund.csv`).

**Recommendation.** The choice turns on what "Roth last" means to the owner.
- If it means "Roth after pre-tax money up to the plan's own income level", make V7 the default. It gets 64% of V6's success gain (0.79 of 1.23 points) for 38% of V6's cost to Roth last in dollars (2.78% against 7.28% of the need). It nearly ends pre-tax income above the plan's level.
- If it means "never touch Roth while pre-tax money is left", keep V0. V7 breaks that in 40% of its top-up years. Keeping V0 costs 0.79 points of success, mostly on paths that fall a little short in the last year.
- V6 is not recommended in either case. It puts Roth ahead even of pre-tax money that fits under the plan's level.

## Terms

- **Need.** The yearly real spending the plan must fund.
- **Fail.** In some year, spending is below the need by more than 0.002% (spending < need x (1 - 2e-5)).
- **Path-year.** One year on one market path.
- **Top-up year.** A path-year in which the top-up draws anything.
- **Years of the need.** Real dollars divided by the yearly need.
- **Lifetime need.** The need times the years, summed over paths.
- **The plan's income level (the income cap).** The ordinary income the plan has for that year. The rule already cuts conversions and pre-tax withdrawals that would go above it.
- **Room under the cap (L).** The pre-tax money that still fits under the cap after that cut, read from what is known at the start of the year.
- **V0.** Top-up order: taxable, pre-tax, HSA, Roth.
- **V6.** Top-up order: taxable, HSA, Roth, pre-tax.
- **V7.** Five steps: taxable; pre-tax up to L; HSA (capped as in V0); Roth; pre-tax above L. When L covers all the pre-tax the top-up could use, V7 is the same as V0.
- **Roth drawn while pre-tax was left** (`roth_while_pretax_left`). The top-up drew Roth while the pre-tax account still held money the top-up could have used. This is the cost to Roth last. It is zero under V0 by construction.
- **Sustainable-spending gap.** How far the highest constant spending the path could have funded falls below the need. This is the "spending" figure in the cell files, as in `broad/report.md`. It is much smaller than the shortfall in the worst single year.
- **Worst-year spending.** The lowest spending in any year, as a share of the need.
- **Taxable gone.** The plan draws from taxable that year, but the path's taxable account is empty.
- **Classes against Owl, at a band b:**
  - *Market*: Owl's spending is also below need x (1 - b).
  - *Rule*: the rule's spending is below need x (1 - b), and Owl's is above need x (1 + b).
  - *Tie*: any other failing path.
  - The main band is 0.1%. Owl's own error reaches about 0.64%, so the wider bands are also shown.
- **Groups.**
  - BU-1, BU-2, BU-3, BU-5 and IV-4 have 8 households each (`analysis/tables/B_flips_by_group.csv`).
  - The "vcases" are 12 special test households: demo, demo_CA, demo_maxspend, demo_ns42, demo_ns46, demo_ns58, late_claim_62_70, modest_single, other_inc_single, torpedo_maxspend, torpedo_single and widow72_FL (`analysis/tables/D_heirs_rate_by_case.csv`).

## What was run and checked

- **The grid.** V0, V6 and V7 ran for 52 households x 2 plans x 11 scenarios x 2 path sets.
  - Every variant and path set has 1,144 cells, all "ok" (`checks/out/run_counts.json`).
  - The run resumed once. Its last pass finished 6,613 cells with 0 errors in 68.4 minutes (same file).
  - 52 of the 63 households in the manifest ran. The other 11 are left out, as in the broad run (same file).
- **Which code made the cells.** Every V0, V6 and V7 cell still carries the label rules_rev "2026-12-06b". That label is a constant in `broad/rules/run_cell.py` and was not changed for this run, so it does not identify the code. The file record does (`checks/out/provenance.json`):
  - the current `broad/rules/rules.py` has sha256 bbffcf61… and was last saved at 00:23:38 UTC;
  - all 6,864 V0, V6 and V7 cells were written after that, between 00:44:31 and 01:56:30 UTC;
  - no partial cell files are left.
  - Seven stored cells, rerun with the current code, match exactly (`audit/out/a1_rerun_cells.json`).
- **V0 is unchanged.** All 2,288 V0 cells match the cells archived before the change, value for value and type for type. This covers the figures, the per-path arrays and the counters. The only additions are the four new counters (`checks/out/v0_full_regression.json`).
  - The comparer's self-test caught every change planted in it, down to the last bit of a single number (same file).
- **V6 and V7 match the earlier checks.**
  - V6 matches the earlier side check on all 104,000 paths. Success, first failing year, lifetime tax, heirs and lowest spending ratio all have 0 mismatches.
  - V7 matches the build check (`checks/out/v6_vs_side_check.json`).
- **The top-up can stop a dollar or so short in a failing year.** Under V6 and V7, the shared step that sizes the top-up can leave up to $1.52 of room unused in a year that fails anyway. In no year could that change pass or fail: the year's gap is at least 11 times the cash that room could add. V0 has no such years. This covers both path sets and every replay (`audit/out/a6_grid_fill_mc100.json`, `audit/out/a6_grid_fill_s1001x1000.json`).
- **The year-by-year reruns match the grid.** Sections C and C2 replay paths again to read each year's numbers, and they reproduce the grid exactly.
  - 40 paths: `analysis/data/detail_check.json`.
  - 312,000 path rows, with 0 success mismatches and a largest tax difference of $0.00: `analysis/data/attrib_check.json`.
- **The rebuild is clean and repeatable.** `analysis/run_all.sh` now deletes `analysis/data/` and `analysis/tables/` first and writes everything again from raw. The final clean rebuild gave back all 72 earlier table files byte for byte, plus the review tables `analysis/tables/R_*` (`analysis/run_all.log`; checksums in `analysis/dev/tables_md5_after_rerun.txt` and `analysis/dev/tables_md5_final.txt`).
- **The two path sets agree.** The first 100 paths of the 1,000-path set are the 100-path set. Success and first failing year agree on all 104,000 of them for each variant (`analysis/tables/G_bank_overlap.csv`).
- **No broken numbers.** No spending value is missing and no money value is negative. On failing paths, at most $0.45 is left in any account (`analysis/tables/E_numeric_checks.csv`).
- **No new Owl runs.** Owl's answers come from the stored truth cells. The scenario faster_healthcare_costs is left out of every total. It appears only in the numeric checks.

## A. Failure rates

Failure % on the 100-path set unless stated. Source: `analysis/tables/A_pooled.csv`.

| plan | V0 | V6 | V7 | Owl | V0 / V6 / V7, 1,000 paths | gap to Owl, points: V0 / V6 / V7 |
|---|---|---|---|---|---|---|
| base | 33.64 | 32.51 | 32.88 | 32.17 | 32.37 / 31.32 / 31.65 | +1.48 / +0.35 / +0.71 |
| optimized | 33.36 | 32.02 | 32.55 | 31.77 | 32.13 / 30.89 / 31.39 | +1.59 / +0.25 / +0.78 |
| both | 33.50 | 32.27 | 32.71 | 31.97 | 32.25 / 31.11 / 31.52 | +1.53 / +0.30 / +0.75 |

- **By group** (`analysis/tables/A_group_plan.csv`).
  - V7 lowers failure in the four BU groups by 0.67 to 1.61 points.
  - It changes IV-4 by 0.00 points on the base plan and -0.01 points on the optimized plan.
  - It helps the vcases less: -0.06 points on the base plan and -0.38 points on the optimized plan.
- **By scenario** (`analysis/tables/A_scenario_plan.csv`). V7 fails less than V0 in all 20 scenario-plan rows. The change runs from -0.04 points (history, base plan) to -1.06 points (inflation +2, optimized plan).
- **By cell** (`analysis/tables/A_cells_vs_v0.csv`). Of 1,040 cells, V7 fails less than V0 in 453, the same in 572 and more in 15. All 15 worse cells are vcases, and none is more than 2 points worse. V6 is worse than V0 in 28 cells.
- **Cells more than 2 points behind Owl** (`analysis/tables/A_group_plan.csv`).
  - Base plan: V0 126, V6 16, V7 40.
  - Optimized plan: V0 131, V6 7, V7 45.

## B. Classes against Owl

V0's count of 1,318 rule failures is confirmed. It matches `broad/report.md`.

Source: `analysis/tables/B_class_bands.csv`.

| variant | failing paths | market (0.1%) | tie (0.1%) | rule at 0.1% | rule at 0.2% | rule at 0.31% | rule at 0.64% |
|---|---|---|---|---|---|---|---|
| V0 | 34,843 | 33,076 | 449 | 1,318 | 1,027 | 742 | 172 |
| V6 | 33,559 | 33,059 | 360 | 140 | 59 | 26 | 8 |
| V7 | 34,023 | 33,076 | 422 | 525 | 297 | 155 | 24 |

**What happens to V0's rule failures.** Each band uses its own set of paths. Sources: `analysis/tables/B_v0_rule_failures_fate.csv` and, for the last column, `analysis/tables/R_band_fate.csv`.

| band | V0 rule failures | V7 funds | V6 funds | both fund | only V7 | only V6 | neither | under V7: still rule / now tie |
|---|---|---|---|---|---|---|---|---|
| 0.1% | 1,318 | 696 (52.8%) | 1,120 (85.0%) | 688 | 8 | 432 | 190 | 518 / 104 |
| 0.2% | 1,027 | 555 (54.0%) | 928 (90.4%) | 549 | 6 | 379 | 93 | 291 / 181 |
| 0.31% | 742 | 398 (53.6%) | 694 (93.5%) | 396 | 2 | 298 | 46 | 152 / 192 |
| 0.64% | 172 | 69 (40.1%) | 166 (96.5%) | 69 | 0 | 97 | 6 | 23 / 80 |

- **At the widest band, V7 funds a smaller share.** V7 funds 52.8% of V0's rule failures at 0.1% but 40.1% at 0.64%. V6 goes the other way, from 85.0% to 96.5%.
  - At 0.64%, V7's count falls from 172 to 24. But only 69 of the 172 are funded. 80 still fail, by less than the band, and 23 stay rule failures. V7's 24th rule failure was a V0 tie (`analysis/tables/R_band_fate.csv`).
- **The paths V7 rescues are mostly near misses.** Of the 836 paths V0 fails and V7 funds, V0 missed by more than 0.64% of the need on 145. For V6 it is 477 of 1,323 (`analysis/tables/R_band_fate.csv`). The median V0 sustainable-spending gap on V7's rescues is 0.33% of the need (`analysis/tables/R_flip_profile.csv`).
- **Where V7's 525 rule failures come from** (`analysis/tables/B_transitions.csv`). 518 were already V0 rule failures, 3 were V0 ties and 4 were paths V0 funds.
- **Breaks.** V7 fails 16 paths that V0 funds; V6 fails 39 (`analysis/tables/B_flips_by_group.csv`). Section C looks at them.
- **What V7's remaining rule failures look like** (`analysis/tables/B_rule_failure_profiles.csv`). They are small and late, like V0's.
  - The path's sustainable-spending gap is a median 0.33% of the need, and at most 1.86%. Owl's spending is a median 0.35% above the need.
  - 93.90% fall short first in the last year, and all of them within the last 3 years. The median first short year is at age 95.
  - At the start of that year, the Roth account holds a median $31,373. Taxable and pre-tax are both empty on 507 of the 525 paths (`analysis/tables/B_empty_accounts_at_failure.csv`).
- **Where they are** (`analysis/tables/B_rule_failure_profiles.csv`). vcases 151, BU-5 133, BU-2 93, BU-3 83, BU-1 59 and IV-4 6. V6 funds 336 of the 525.
- **Which of V0's rule failures V7 fixes** (`analysis/tables/B_what_sets_apart.csv`). V7 fixes the nearer misses.
  - On the 696 it funds, V0's sustainable-spending gap is a median 0.388% of the need and Owl's spending is 0.851% above it.
  - On the 622 it does not fund, the figures are 0.896% and 0.367%.
  - vcases make up 7.3% of the first set and 25.7% of the second.
- **Why V6 fixes more.** On the 432 paths V6 funds and V7 does not, both pay less lifetime tax than V0: a median 0.194 years of the need less under V6 and 0.117 years less under V7. Path by path, the median of V7's tax minus V6's is 0.056 years (`analysis/tables/B_what_sets_apart.csv`).
  - A likely reason: V6 also draws Roth ahead of pre-tax money that fits under the cap, which keeps pre-tax money for later years. V7 does not, because of Roth last. This was not tested directly.
- **The case with the most rule failures barely moves.** BU-5_r0 has 68 V0 rule failures over its two plans. V7 funds 10 of them and V6 funds 55 (`analysis/tables/B_flips_by_case.csv`). Source for the rest: `analysis/tables/R_bu5r0.csv`.
  - V7 does act on the 58 it leaves. It draws a median 0.84 years of the need from Roth while pre-tax money is left.
  - But V0's misses there are deeper: a median sustainable-spending gap of 1.29%, against 0.35% on the 10 it fixes. Owl's margin is thinner: 0.62% against 1.51%.
  - V7 cuts lifetime tax on the 58 by a median 0.108 years of the need. V6 cuts it by 0.215 years.

## C. The paths V7 breaks

Source: `analysis/tables/C_breaks_summary.csv` and `analysis/tables/C_breaks.csv`, with worst-year spending from `analysis/tables/R_flip_profile.csv`.

| | V7 | V6 |
|---|---|---|
| paths V0 funds and the variant fails | 16 | 39 |
| on the base plan | 15 | 27 |
| vcases | 16 | 36 |
| households | 7 | 9 |
| class against Owl: rule / tie / market | 4 / 12 / 0 | 21 / 18 / 0 |
| the other variant funds | 1 | 24 |
| sustainable-spending gap, median / largest, % of need | 0.074 / 0.383 | 0.265 / 0.815 |
| worst-year spending, median / lowest, % of need | 95.6 / 55.3 | 89.3 / 48.6 |
| only short in the last year | 15 | 35 |
| lifetime tax minus V0, median / smallest, years of the need | 0.289 / 0.011 | 0.468 / 0.069 |

- **The rescues look the same.** Of V7's 836 rescues, 823 were short only in the last year under V0. There, V0's worst-year spending was a median 88.4% of the need (`analysis/tables/R_flip_profile.csv`). So V7 trades 16 small late misses for 836 late misses that were mostly larger.
- **Who.**
  - By household (`analysis/tables/C_breaks_by_case.csv`): demo 3, demo_ns42 3, demo_ns46 3, torpedo_maxspend 3, late_claim_62_70 2, demo_maxspend 1, and demo_ns58 1 (optimized plan).
  - By scenario (`analysis/tables/C_breaks_by_scenario.csv`): base 4, resampled history 4, lower returns 2, early stress 2, healthcare stress 2, higher volatility 1, inflation stress 1.
- **The worst one.** demo, base plan, resampled history, path 38. In its worst year it spends 55.3% of the need (`analysis/tables/C_breaks.csv`).
  - The next worst spends 78.9% (demo_maxspend, path 58). The other 14 spend 79.1% or more in their worst year.
- **V7 pays more tax on every break path.** The smallest increase is 0.011 years of the need (`analysis/tables/C_breaks_summary.csv`).

**Where the extra tax comes from.** Source: `analysis/tables/C3_break_phases_summary.csv`, summed over the 16 paths. Each year of each path falls into one of three groups.

1. **Years with the taxable account gone.** The base plan expects to spend taxable money in some years, so its income level for those years is low. On these paths, the markets have already emptied the taxable account. V0 fills the gap with pre-tax money above the plan's level. V7 keeps to the level and uses Roth instead. Over 61 such years on 14 paths, V7 draws $936,392 less pre-tax and $707,093 more Roth than V0. It pays $229,299 less tax.
2. **Years with V0's pre-tax gone.** V7 now holds more pre-tax money, and that money has grown. In 67 later years on 12 paths, V0's pre-tax account is empty and V7's is not. V0 lives on Roth with almost no taxable income. V7 draws its pre-tax money at the plan's income level, and pays $380,111 more tax.
3. **All other years.** In the remaining 384 years, on all 16 paths, V7 also draws more pre-tax ($691,255) and less Roth ($515,978) than V0. It pays $245,035 more tax there, more on 13 of the 16 paths.

Over the whole life, V7 pays $395,848 more tax than V0 on these 16 paths, and more on every one of them. Groups 2 and 3 carry most of it. V7 takes $1,197,902 more out of pre-tax and $894,832 less out of Roth in total. At the end its Roth runs out first. The shortfall across all 16 paths is $76,812.

**One path, year by year:** demo, base plan, resampled history, path 38. Source: `analysis/tables/C3_example.csv`.

- **Ages 64 to 70: the taxable account is gone.**
  - The plan's income level is $21,180 to $48,575. V0's income is $49,261 to $65,245.
  - V7 keeps to the level. It draws $32,395, $32,483 and $18,033 from Roth at ages 64, 65 and 66.
  - At 64, V7 pays $1,575 in tax against V0's $10,426.
- **From age 80.**
  - V0's pre-tax is down to $6,867 at 80 and empty from 81. V0's tax is then $2,435 a year.
  - V7 still holds $210,232 of pre-tax at 80. It draws about $32,000 a year, with income of $57,036 to $58,832. It pays $11,121 to $11,512 a year in tax through age 88.
- **Ages 91 and 92.**
  - At 91, V7's Roth holds $21,057, and V7 spends $49,823 against a need of $52,000.
  - At 92, V7 has nothing left in Roth and spends $28,765. V0 still holds $27,364 of Roth at 92.
- **Over the whole life,** V7 pays 1.030 years of the need more tax than V0 (`analysis/tables/C_breaks.csv`).

**Taxable-gone years matter on these paths** (`analysis/tables/C2_attrib_by_outcome.csv`, `analysis/tables/C2_attrib_by_v7_outcome.csv`).

- On the 16 break paths, 11.91% of path-years are taxable-gone years. On the paths V7 funds, the share is 1.87%.
- On the break paths, 77.10% of the dollars V7 draws from Roth while pre-tax was left fall in taxable-gone years. On the paths V7 funds, the share is 9.96%.
- Taxable-gone years cluster in the vcases on the base plan, at 10.53% of their path-years. The next highest is IV-4 on the optimized plan, at 8.24% under V7 (`analysis/tables/C2_attrib_by_group.csv`).

**V6 breaks more paths, by the same route but on a larger scale** (`analysis/tables/C3_break_phases_summary.csv`). Over its 39 break paths:
- it pays $429,027 less tax in taxable-gone years;
- it pays $1,337,909 more in the years after V0's pre-tax is gone, and $438,298 more in all other years;
- in total, it pays $1,347,180 more than V0.

## D. The cost to Roth last

**How often Roth comes ahead of pre-tax.** 100-path set, both plans, 10 scenarios. Sources: `analysis/tables/R_roth_ahead_shares.csv` and `analysis/tables/D_all.csv`.

| variant | top-up takes Roth, % of path-years | Roth while pre-tax left, % of path-years | ... % of top-up years | ... % of Roth top-up years | ... % of Roth top-up dollars | ... % of lifetime need |
|---|---|---|---|---|---|---|
| V0 | 16.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| V7 | 32.50 | 22.81 | 39.70 | 70.19 | 40.32 | 2.78 |
| V6 | 36.33 | 35.64 | 62.79 | 98.11 | 97.95 | 7.28 |

- **V7 keeps Roth last by dollars more than by years.** Its top-up takes Roth in twice as many path-years as V0's. In 70% of those years, pre-tax money is still left. Yet its Roth top-ups add up to about the same as V0's: $14.43 billion against $14.11 billion (`analysis/tables/D_share_of_roth_topup.csv`).
- **These are ordinary years.** V7 first uses all the room under the cap and then turns to Roth, so it only ever puts Roth ahead of pre-tax money above the plan's level. Only 7.5% of these years have no room at all. Only 6.9% of them, and 9.6% of their dollars, are taxable-gone years (`analysis/tables/C2_attrib_all.csv`).
- **The 1,000-path set agrees.** V7 draws Roth with pre-tax left in 39.72% of top-up years and 71.37% of Roth top-up years (`analysis/tables/R_roth_ahead_shares.csv`).

**The same measure per path and per dollar.** Source: `analysis/tables/D_all.csv`.

| variant | path set | % of path-years | % of paths | $ per year it happens | % of lifetime need |
|---|---|---|---|---|---|
| V0 | 100 paths | 0.00 | 0.00 | - | 0.00 |
| V7 | 100 paths | 22.81 | 68.08 | 8,317 | 2.78 |
| V6 | 100 paths | 35.64 | 72.21 | 13,943 | 7.28 |
| V7 | 1,000 paths | 21.91 | 67.21 | 8,329 | 2.67 |
| V6 | 1,000 paths | 33.71 | 71.81 | 13,802 | 6.82 |

- **By plan** (`analysis/tables/D_all.csv`).
  - V7: 2.86% of the lifetime need on the base plan and 2.70% on the optimized plan.
  - V6: 6.63% and 7.93%.
- **By group** (`analysis/tables/D_by_group.csv`, `analysis/tables/R_roth_ahead_shares.csv`).
  - In the BU groups, V7 costs 2.62% to 5.23% of the lifetime need, and V6 costs 8.43% to 10.26%.
  - In the BU groups, V7 draws Roth with pre-tax left in 47% to 54% of top-up years and 69% to 76% of Roth top-up years (both plans).
  - In the vcases, V7 costs 1.95% on the base plan and 1.96% on the optimized plan.
  - IV-4 costs 0.00% on the base plan and 1.01% on the optimized plan.
- **By scenario** (`analysis/tables/D_by_scenario.csv`). V7's cost is highest under inflation +2 and the Social Security cut, at 4.03% to 4.40%. It is lowest under the history scenario: 0.63% on the base plan and 0.56% on the optimized plan.
- **By age** (`analysis/tables/D_age_profile.csv`).
  - V7 draws Roth with pre-tax left most often at ages 75 to 79 (37.47% of path-years) and 80 to 84 (34.72%). The share is 8.67% under 65 and 7.80% at 90 or over.
  - At ages 75 to 79, V7's top-up takes Roth in 39.41% of path-years. V0's does so in 6.06%.
  - V0's pre-tax top-ups above the cap peak at the same ages: 36.25% of path-years at 75 to 79.
- **Balances at the end, on paths all three fund** (`analysis/tables/D_end_balances_all_fund.csv`). Means are in years of the need. The heirs' tax rate on pre-tax and HSA money is 30% for every household (`analysis/tables/D_heirs_rate_by_case.csv`). "Higher" and "lower" count paths where V7's heirs differ from V0's by more than $1.

| plan | paths | Roth share of all end-balance dollars, %: V0 / V7 / V6 | end pre-tax: V0 / V7 / V6 | end Roth: V0 / V7 / V6 | heirs' tax: V0 / V7 / V6 | heirs: V0 / V7 / V6 | V7 heirs higher / lower than V0, paths |
|---|---|---|---|---|---|---|---|
| base | 34,477 | 44.69 / 44.28 / 43.50 | 3.313 / 3.445 / 3.608 | 8.216 / 8.163 / 8.037 | 1.009 / 1.046 / 1.094 | 18.977 / 19.045 / 19.050 | 14,308 / 3,976 |
| optimized | 34,640 | 64.14 / 63.68 / 62.43 | 2.747 / 2.852 / 3.077 | 13.720 / 13.678 / 13.438 | 0.832 / 0.862 / 0.928 | 20.286 / 20.355 / 20.332 | 18,816 / 7,692 |

- The Roth share above is total Roth dollars over total end-balance dollars. The mean of each path's own share is higher and moves the same way: 60.05 / 57.98 / 54.62 on the base plan and 80.59 / 79.45 / 76.98 on the optimized plan (`analysis/tables/R_roth_share_end.csv`).
- V7 leaves heirs slightly more pre-tax money and slightly less Roth. Their mean amount after tax is still higher than under V0.
- Heirs get more under V7 on about 3.6 times as many paths as they get less on the base plan, and about 2.4 times on the optimized plan.
- There are two material exceptions (same file):
  - the vcases on the base plan, where V7's heirs get a mean 0.045 years less (less on 1,445 paths, more on 956);
  - IV-4 on the optimized plan, where they get a mean 0.022 years less (less on 2,928 paths, more on 2,329).
  - IV-4 on the base plan is also lower, but only just: a mean of -0.0001 years, less on 30 paths and more on 11.
- With a strict sign test instead of the $1 margin, the counts move a little: 14,361 / 4,018 on the base plan and 19,008 / 7,814 on the optimized plan (`analysis/tables/R_strict_counts.csv`).
- **The heirs' tax rate.** The plans and paths stay as they are; only the heirs' rate changes. The overall heirs gain for V7 holds up to a rate of about 84% on the base plan and about 100% on the optimized plan (`analysis/tables/R_heirs_rate.csv`).
  - In every BU group it holds at any rate.
  - The vcases on the base plan turn positive only below about 15.5%.
  - The vcases on the optimized plan turn negative above about 40%.
  - IV-4 on the optimized plan turns positive only below about 8%.

## E. The income cap under each top-up

100-path set, 10 scenarios. Each entry is the % of path-years, then the dollars as a % of the lifetime need. Source: `analysis/tables/E_cap_all.csv`.

| event | V0 | V6 | V7 |
|---|---|---|---|
| pre-tax top-up within the cap's room | 27.47 / 4.662 | 4.77 / 0.975 | 32.28 / 5.352 |
| pre-tax top-up above the cap's room | 20.38 / 2.576 | 2.93 / 0.691 | 0.63 / 0.100 |
| income after the top-up above the cap | 21.29 / 3.893 | 4.00 / 0.872 | 1.72 / 0.140 |
| cap cut, then a pre-tax top-up in the same year | 1.32 / 0.040 | 0.13 / 0.013 | 0.05 / 0.004 |
| the income cap binds (path-years only) | 29.62 | 34.55 | 31.22 |

- **The 1,000-path set agrees.** V0 draws pre-tax above the cap in 19.75% of path-years, V7 in 0.61% and V6 in 2.72% (`analysis/tables/E_cap_all.csv`).
- **Where V7 still goes above the cap** (`analysis/tables/E_cap_by_group.csv`).
  - It happens almost only in the vcases: 4.47% of path-years on the base plan and 0.79% on the optimized plan. The BU groups are at 0.07% or less.
  - 26.02% of V7's years above the cap are taxable-gone years (`analysis/tables/C2_attrib_all.csv`).
- **Why V7's income can end above the cap.** It does so in 52,816 path-years, with a mean excess of $5,529 a year (`analysis/tables/E_cap_all.csv`). A check run at build time splits each of those years by cause (`checks/out/c2_income_excess.json`):
  - pre-tax above the cap: 19,292 path-years, $285.9 million of excess income in all;
  - the taxable top-up, which raises the taxable part of Social Security: 33,524 path-years, $6.2 million in all;
  - anything else: 0 path-years.
  - So the taxable route is common but tiny in dollars. The definition of V7 was kept as given.
- **Where the top-up money comes from** (`analysis/tables/E_topup_mix.csv`). All groups, as a share of top-up dollars.

| plan | variant | top-up, % of lifetime need | taxable % | pre-tax % | HSA % | Roth % |
|---|---|---|---|---|---|---|
| base | V0 | 14.7 | 10.7 | 46.0 | 0.6 | 42.7 |
| base | V7 | 13.0 | 12.2 | 37.7 | 0.9 | 49.3 |
| base | V6 | 10.3 | 15.3 | 18.1 | 1.2 | 65.4 |
| optimized | V0 | 15.8 | 4.5 | 49.0 | 0.6 | 45.9 |
| optimized | V7 | 14.3 | 5.1 | 42.2 | 0.9 | 51.8 |
| optimized | V6 | 10.4 | 7.1 | 14.0 | 1.4 | 77.5 |

The top-up is smaller under V7 and V6. That fits less of it going to tax.

## F. The seven figures

Each entry gives three numbers over cells: the mean, the mean absolute difference, and the largest single-cell difference. Where the largest difference is +12 in one cell and -12 in another, the entry shows ±12. Units:
- points for success, shortfall severity and the stress risks;
- % of the need for p10 spending;
- % for median heirs, counted only in cells where both sides fund at least 55% of paths.

**Against V0.** Source: `analysis/tables/F_all_vs_V0.csv`; extremes from `analysis/tables/R_figure_extremes.csv`.

| variant | success | p10 spending | median heirs | shortfall severity | health risk | early risk | inflation risk |
|---|---|---|---|---|---|---|---|
| V7 | +0.79 / 0.82 / +8.0 | +0.23 / 0.24 / +2.3 | +5.16 / 5.49 / +247.0 | +0.02 / 0.26 / +4.2 | +0.17 / 1.14 / +12.0 | -0.09 / 1.52 / ±12 | +0.17 / 1.21 / ±12 |
| V6 | +1.23 / 1.29 / +9.0 | +0.54 / 0.58 / +2.4 | +7.25 / 7.67 / +271.2 | -0.20 / 0.47 / +5.8 | +0.15 / 1.61 / ±12 | -0.18 / 2.07 / -16.0 | +0.40 / 1.65 / -16.0 |

**Against Owl.** Source: `analysis/tables/F_all_vs_Owl.csv`. Owl reports no shortfall severity on the three stress scenarios, so that column covers 728 cells, not 1,040 (`analysis/tables/R_figure_extremes.csv`).

| variant | success | p10 spending | median heirs | shortfall severity |
|---|---|---|---|---|
| V0 | -1.53 / 1.55 / -11.0 | -0.76 / 0.79 / -2.4 | -7.53 / 7.79 / -74.2 | +0.32 / 0.60 / -5.4 |
| V7 | -0.75 / 0.76 / -7.0 | -0.53 / 0.57 / -2.4 | -4.12 / 4.40 / -44.5 | +0.33 / 0.50 / -4.2 |
| V6 | -0.30 / 0.36 / -6.0 | -0.21 / 0.29 / -2.0 | -2.41 / 3.06 / +110.6 | +0.10 / 0.27 / -2.9 |

- **Success and p10 spending.** V7 improves both against V0, but by less than V6 (`analysis/tables/F_all_vs_V0.csv`): success +0.79 points against +1.23; p10 spending +0.23% of the need against +0.54%.
- **Median heirs: the mean overstates the gain.** A few cells near the 55% floor drive it. There the median path sits near failure, so median heirs are small and a small change is a large percentage (`analysis/tables/R_heirs_floor.csv`).
  - The median over cells is +0.97% for V7 and +1.61% for V6, against means of +5.16% and +7.25%.
  - Six V7 cells move by more than 50%, the largest by +247%. None does once both sides must fund at least 60% of paths.
  - With stricter floors, V7's mean falls to +2.48% (60%, 602 cells), +1.67% (65%, 508 cells) and +0.95% (70%, 437 cells). V6's falls to +3.54%, +2.18% and +1.24%.
  - The BU-5 figure of +13.97% below has the same skew. Its median over cells is +6.43%, and its mean at the 70% floor is +1.98%.
- **Shortfall severity.** V7 does not improve it: +0.02 points against V0 on the 100-path set and +0.122 on the 1,000-path set (`analysis/tables/F_1000_vs_v0.csv`). V6 improves it: -0.20 and -0.065. The cause is which paths still fail. V7's failures did not get worse (`analysis/tables/R_severity.csv`):
  - on the 34,007 paths both V0 and V7 fail, V7's shortfall is smaller on 21,584 and larger on 2,793, a mean of 0.194 points smaller;
  - per cell, V7's rescues remove V0's smallest misses, which raises the median of what is left by 0.229 points; on the same paths V7 is 0.207 points better; the net is +0.021.
- **The stress risks.** V7's mean changes are under 0.2 points, but single cells swing by up to 12 points (`analysis/tables/F_all_vs_V0.csv`). Each risk rests on 25 paths, so one path is 4 points (`broad/report.md`). Treat them as noise.
- **By group** (`analysis/tables/F_group_vs_V0.csv`). V7 against V0, as success / p10 spending / median heirs, means over cells:
  - BU-1 +1.59 / +0.25 / +9.63
  - BU-2 +0.67 / +0.20 / +7.11
  - BU-3 +1.16 / +0.67 / +4.45
  - BU-5 +1.37 / +0.23 / +13.97
  - IV-4 +0.01 / +0.11 / +0.03
  - vcases +0.22 / +0.03 / +0.20

**The value of the optimized plan.** Optimized minus base, as a mean over households and scenarios (`analysis/tables/F_edge_group.csv`).

| group | success, points: V0 / V7 / V6 / Owl | p10, % need: V0 / V7 / V6 / Owl | median heirs, %: V0 / V7 / V6 / Owl |
|---|---|---|---|
| IV-4 | +0.11 / +0.13 / +0.19 / +0.23 | +0.82 / +0.99 / +0.97 / +1.08 | +21.01 / +21.08 / +20.36 / +22.94 |
| vcases | +1.00 / +1.32 / +1.95 / +1.51 | +0.26 / +0.34 / +0.63 / +0.52 | +12.90 / +18.70 / +20.82 / +19.32 |

- **In the vcases, V7 does not close V0's gap to Owl on heirs.** The mean suggests it does (18.70% against Owl's 19.32%), but four cells make most of that (`analysis/tables/R_edge_vcases_top.csv`, `analysis/tables/R_edge_heirs.csv`):
  - demo and late_claim_62_70, each in the base and tax-cuts-expire-early scenarios. The base plan funds only 55% to 59% of paths there.
  - In all four, V7's base-plan median heirs are lower than V0's, which raises the optimized-minus-base edge. Together they add 4.74 of the 5.79 points between V7's and V0's means.
  - By median over cells, the vcases edge is 8.20% for V0, 8.80% for V7, 13.45% for V6 and 14.46% for Owl.
  - With both plans funding at least 70% of paths, the means are 7.94%, 8.22%, 10.11% and 14.02%.
- In the BU groups, every rule and Owl put the plan's success value within 0.2 points (`analysis/tables/F_edge_group.csv`).

**Tax and heirs per path, against V0, in years of the need** (`analysis/tables/F_paths_tax_heirs_vs_v0.csv`).

- **The 69,141 paths V0 and V7 both fund.**
  - V7's lifetime tax changes by a median of 0.000 and a mean of -0.013. It is lower on 24,930 paths and higher on 20,107, counting differences above 0.000001 years of the need. With a strict sign test, the counts are 24,961 and 20,226 (`analysis/tables/R_strict_counts.csv`).
  - Heirs change by a mean of +0.068 years. The 10th percentile is -0.006 years and the 90th is +0.272 years.
- **The 69,118 paths V0 and V6 both fund.** V6's lifetime tax changes by a mean of +0.023 years. It is higher on 26,164 paths and lower on 20,930.
- **The 696 V0 rule failures V7 funds.** V7 pays a median 0.171 years less tax, and heirs get a median 0.108 years more.
- **V0's 33,076 market failures.** V7 pays a median 0.138 years less tax.

## G. The 1,000-path check

Rules only, with no Owl answer. Source: `analysis/tables/G_1000_flips.csv`.

| | V0 | V6 | V7 |
|---|---|---|---|
| failure %, 1,040,000 paths | 32.25 | 31.11 | 31.52 |
| paths funded that V0 fails | - | 12,186 | 7,692 |
| paths failed that V0 funds | - | 313 | 147 |

- V7 fails less than V0 in all 20 scenario-plan rows (same file).
- V7's breaks sit mostly on the base plan: 4 to 21 per scenario, against 1 to 6 on the optimized plan (same file).
- Against V6, V7 funds 294 paths that V6 fails and fails 4,622 paths that V6 funds (same file).
- **The figures on 1,000 paths** (`analysis/tables/F_1000_vs_v0.csv`), mean over cells against V0:

| variant | success, points | p10, % of need | median heirs, % | shortfall severity, points |
|---|---|---|---|---|
| V7 | +0.725 | +0.179 | +3.883 | +0.122 |
| V6 | +1.142 | +0.490 | +5.011 | -0.065 |

## H. Owl's own mean path

Each household and plan is run once on Owl's mean path, 104 rows in all. Source: `analysis/tables/H_mean_path_summary.csv`.

- All 104 rows are funded under V0, V6 and V7.
- Total heirs: V0 $72,849,205, V7 $72,835,529, V6 $72,835,279, Owl $72,841,818. Each rule's heirs are within 1% of Owl's on all 100 rows compared.
- V6 and V7 change heirs against V0 on the same 33 rows. The largest drop is the same for both: BU-3_r1, optimized plan, -$1,612.01 (`analysis/tables/H_mean_path_changed_rows.csv`).
- V7 and V6 differ on two of those rows: BU-3_r4 on both plans. There V7 leaves about $125 more to heirs than V6 ($124.58 base, $125.21 optimized). These two rows account for the whole $250 gap between the two totals (`analysis/tables/R_meanpath_v7_vs_v6.csv`).
  - In year 25 of BU-3_r4 the top-up has room left under the cap: L is $5,108 on the base plan and $6,765 on the optimized plan. V7 draws pre-tax there; V6 draws HSA (`audit/out/a7_meanpath_bu3r4.json`).
- **Apart from that, V7 behaves like V6 on the mean path** (`analysis/tables/H_mean_path_events.csv`).
  - V7 draws Roth with pre-tax left in 86 path-years, $206,421 in all.
  - It draws pre-tax within the cap's room in only 2 path-years (the BU-3_r4 years above), $3,062 in all.
  - V0 instead draws pre-tax above the cap in 68 path-years, $258,031 in all.
  - So on this smooth path, the cap leaves almost no room in the years that need a top-up.

## I. Recommendation

The owner wants Roth last. V7 is not Roth last in the strict sense. So the choice depends on what Roth last means to the owner.

**If "Roth last" can mean "Roth after pre-tax money up to the plan's own income level", make V7 the default.**
- It takes pre-tax money first, up to the income level the plan chose for that year. It puts Roth ahead only of pre-tax money above that level, which V0 would take at more tax than the plan intended.
- Success rises by 0.79 points, which is 64% of V6's 1.23 points (`analysis/tables/A_pooled.csv`). The 1,000-path set confirms it: +0.725 points, with 7,692 rescues against 147 breaks (`analysis/tables/F_1000_vs_v0.csv`, `analysis/tables/G_1000_flips.csv`).
- Pre-tax income above the plan's level falls from 20.38% to 0.63% of path-years (`analysis/tables/E_cap_all.csv`).
- Mean lifetime tax falls slightly on paths both fund, and heirs get slightly more (`analysis/tables/F_paths_tax_heirs_vs_v0.csv`, `analysis/tables/D_end_balances_all_fund.csv`).
- Its cost to Roth last in dollars is 2.78% of the lifetime need, 38% of V6's 7.28% (`analysis/tables/D_all.csv`).

**What the owner gives up with V7.**
- Roth comes before pre-tax money in 40% of top-up years and in 70% of the years the top-up takes Roth. The top-up takes Roth twice as often as under V0 (`analysis/tables/R_roth_ahead_shares.csv`).
- The total Roth taken by top-ups barely changes ($14.43 billion against $14.11 billion), but it is taken earlier, most often at ages 75 to 84 (`analysis/tables/D_share_of_roth_topup.csv`, `analysis/tables/D_age_profile.csv`).
- The Roth share of end-balance dollars falls slightly: from 44.69% to 44.28% on the base plan and from 64.14% to 63.68% on the optimized plan (`analysis/tables/D_end_balances_all_fund.csv`).
- The gain is mostly on near misses. 823 of the 836 rescued paths were short only in the last year. On 691 of them, V0's sustainable-spending gap was at most 0.64% of the need, no more than Owl's own error (`analysis/tables/R_flip_profile.csv`, `analysis/tables/R_band_fate.csv`). They still fail under the rule's own test, and in that last year V0 paid a median 88.4% of the need.

**If "Roth last" means "never touch Roth while pre-tax money is left", keep V0.** The cost, from the same tables:
- 0.79 points of success (`analysis/tables/A_pooled.csv`);
- more rule failures: 1,318 against V7's 525 at the 0.1% band, and 172 against 24 at the 0.64% band (`analysis/tables/B_class_bands.csv`);
- pre-tax income above the plan's level in 20.38% of path-years (`analysis/tables/E_cap_all.csv`).

**V6 is not recommended while Roth last matters in either sense.**
- It does best on failures: 0.44 points more success than V7 and 140 rule failures (`analysis/tables/A_pooled.csv`, `analysis/tables/B_class_bands.csv`).
- But it puts Roth ahead of pre-tax money in 98% of the years its top-up takes Roth, including pre-tax money that fits under the plan's level (`analysis/tables/R_roth_ahead_shares.csv`).
- On paths both fund, it raises mean lifetime tax by 0.023 years of the need, where V7 lowers it by 0.013 (`analysis/tables/F_paths_tax_heirs_vs_v0.csv`).
- Heirs are about equal to V7's. On the base plan V6 ends with 0.13 years less Roth and 0.16 years more pre-tax than V7 (`analysis/tables/D_end_balances_all_fund.csv`).

**One change is worth testing next.** V7's breaks sit largely in taxable-gone years. In those years the plan set a low income level because it expected to spend taxable money (`analysis/tables/C3_break_phases_summary.csv`, `analysis/tables/C2_attrib_by_outcome.csv`).
- A variant with fixed per-year arithmetic could add the plan's missing taxable draw to the room L in those years. V7 would then act like V0 there.
- It needs no re-solve.
- It would mainly help the breaks: 77.10% of the Roth-ahead dollars on break paths fall in taxable-gone years. It would barely change the cost to Roth last overall, since only 6.9% of V7's Roth-ahead years and 9.6% of those dollars are taxable-gone years (`analysis/tables/C2_attrib_by_outcome.csv`, `analysis/tables/C2_attrib_all.csv`).
- It was not tested here, so its effect on V7's rescues is unknown.

## J. What this cannot say

- **Couples.** None were run, as in the broad run (`broad/report.md`).
- **Households outside the grid.** 11 of the 63 households in the manifest did not run (`checks/out/run_counts.json`). The HSA-heavy and conversion-heavy gaps listed in `broad/report.md` still apply.
- **Faster healthcare costs.** This scenario is left out of every total.
- **Tax against Owl.** Owl's lifetime tax per path was not saved, so tax is compared between the rules only.
- **Classes on the 1,000-path set.** That set has no Owl answer, so it gives only failure counts and flips.
- **Why V6 fixes more of V0's rule failures than V7.** Section B gives a likely reason. It was not tested directly.
- **The stress risks.** They rest on 25 paths each, so they cannot separate the variants.
- **The heirs' tax rate.** It is a flat 30% here. Section D shows where each result would flip at other rates, with the plans held fixed. A different rate could also change the optimized plans themselves, which was not tested.
- **The change suggested in section I.** It was not run.
- **The room L itself.** V7 reads it from what is known at the start of the year. The year's actual income can differ, and that difference is not measured on its own.

## What was checked

Three reviewers checked the work before this final version. One read the rule code and the run, and reran parts of it (`audit/`). One recomputed every number in the report from the raw cells with separate scripts. One looked for conclusions the data do not support. Each of their findings was then re-checked against the code and the data, and the new numbers were put into tables (`analysis/r_review.py`, `analysis/tables/R_*`).

**Confirmed without change.** The V7 code matches its definition. V0 is unchanged on all 2,288 cells. V6 matches the side check on all 104,000 paths. No step looks ahead. The new counters are right. Every figure, count and rate in sections A to H was reproduced from raw. The findings below were about wording, framing and missing context.

**Applied.**
1. Mean path (section H). V6 and V7 are not identical there: on BU-3_r4 they differ by about $125, because the cap leaves room in year 25.
2. Which code made the cells. The label in the cells does not say. The report now cites the code's checksum and the file times (`checks/out/provenance.json`).
3. The fill that stops a dollar short. The bound is now given for both path sets and every replay: at most $1.52, and no pass or fail can change.
4. "So V7 pays 0.056 years more than V6." The difference of two medians is not the median of the differences. Reworded as the median of the path-by-path difference.
5. "Three to four times as many paths." It is 3.6 times on the base plan and 2.4 on the optimized plan.
6. IV-4 on the base plan is a third, negligible heirs exception. Added.
7. The path counts now say what margin they use, with strict counts beside them.
8. Owl's shortfall severity covers 728 cells. Tied extremes are shown as ±12.
9. The 525 rule failures are V7's own count. The summary now says 518 of them were already V0's.
10. The Roth share of the end balance is a share of dollars. Labelled, with the mean of path shares beside it.
11. The rebuild is now clean by construction.
12. Roth last is now measured against top-up years (40%) and Roth top-up years (70%), not only all path-years. The summary, section D and the recommendation were rewritten around this.
13. The median-heirs gain is driven by cells near the 55% floor. Medians and stricter floors were added.
14. The claim that V7 nearly closes the vcases heirs edge to Owl was withdrawn. Four low-success cells drive the mean.
15. The cause of V7's income above the cap had been measured at build time. It is now reported, and the item left section J.
16. At the 0.64% band, V7 funds 69 of V0's 172 rule failures, and 80 more only fall below the band. The recommendation now says so.
17. The rescues are as late as the breaks. "Shortfall" is now named the sustainable-spending gap, with worst-year spending beside it.
18. The break mechanism now includes the "all other years" part, $245,035 of the $395,848.
19. BU-5_r0: a guess about why V7 barely helps was replaced with measured numbers.
20. V7 against V6 on tax, heirs and end balances was added to the recommendation.
21. The reading of shortfall severity was tested and holds. It left section J.
22. The heirs' tax rate: the rates at which each result flips were measured.

**Applied with a correction.**
- At the 0.64% band, a reviewer counted 79 V0 rule failures that V7 turns into ties. The count is 80. 23 stay rule failures, and V7's 24th comes from a V0 tie (`analysis/tables/R_band_fate.csv`).
- A reviewer said only the vcases base-plan heirs result depends on the heirs' rate. Two more do: IV-4 on the optimized plan, and the vcases on the optimized plan (`analysis/tables/R_heirs_rate.csv`).
- A reviewer gave 2,929 paths with lower heirs for IV-4 on the optimized plan. The table, which uses the $1 margin, has 2,928.

**Not applied.**
- Changing the shared fill step so it also tests the top of its range. No pass or fail can change. The change would alter V6 and V7 cells by cents and force a rerun of 4,576 cells. Left for a later revision. If it is made, V0 must be checked bit for bit again.
- Changing the rules_rev label now. A new label on cells that were already written would not help. It should be changed before the next run. For this run the code is recorded by checksum instead.

**Re-runs.** No rule code changed, so no replay cell was re-run, and the V0 and V6 checks did not need repeating. Owl was not run. The analysis was rebuilt once from raw, with the new review script. The 72 earlier tables came back byte for byte the same, and the year-by-year reruns inside the rebuild matched the grid again (`analysis/run_all.log`, `analysis/dev/tables_md5_final.txt`, `analysis/data/detail_check.json`, `analysis/data/attrib_check.json`).

**What moved.** No figure, count or rate in the earlier tables changed. What changed is how they are read:
- V7 keeps Roth last by dollars much more than by years.
- The recommendation now depends on what the owner means by Roth last.
- The median-heirs gains and the vcases heirs edge are smaller than the means suggested.
- At Owl's own error band, V7 funds 40% of V0's rule failures, not most of them.
- Most of V7's gain is on paths that fall a little short in the last year.

## Files

All analysis scripts are in `analysis/`. `analysis/run_all.sh` runs them in order from a clean start, and its last log is `analysis/run_all.log`. The tables are in `analysis/tables/`: CSV files, plus one `.md` per section.

| Script | What it writes |
|---|---|
| `analysis/extract.py` | `analysis/data/*.parquet` from `broad/raw/` (V0, V6 and V7 cells, Owl truth cells), under the CPU lock |
| `analysis/a_fail.py` | section A tables and the 1,000-path check (G) |
| `analysis/b_classes.py` | section B tables and `analysis/data/b_paths.parquet` |
| `analysis/c_detail.py` | year-by-year rerun of the break paths: `analysis/data/detail_years.parquet` and `detail_check.json`, under the CPU lock |
| `analysis/c_attrib.py` | per-path counts split by taxable-gone years, for every cell: `analysis/data/attrib_paths.parquet` and `attrib_check.json`, under the CPU lock |
| `analysis/c_breaks.py` | section C tables |
| `analysis/c3_break_phases.py` | where the extra tax on the break paths comes from, and the example path (C3) |
| `analysis/c2_attrib_tables.py` | the taxable-gone shares (C2) |
| `analysis/d_roth_last.py` | section D tables |
| `analysis/e_cap.py` | section E tables |
| `analysis/f_figures.py` | section F tables |
| `analysis/h_meanpath.py` | section H tables, from `checks/out/meanpath_v0_v6_v7.json` |
| `analysis/s_summary.py` | summary totals in `analysis/tables/S_totals.csv` |
| `analysis/r_review.py` | the review tables `analysis/tables/R_*.csv` and `R.md` |
| `analysis/tu_common.py` | shared constants and helpers |

- The run and gate checks are in `checks/`, with their outputs in `checks/out/`.
- `finalize/provenance.py` writes `checks/out/provenance.json`. `finalize/compare_tables.sh` compares the rebuilt tables with the stored checksums and writes `analysis/dev/tables_md5_final.txt`.
- The code reviewer's scripts and outputs are in `audit/` and `audit/out/`.
- The grid runner is `run_topup.py`, and its log is `run_topup.log`.
- `analysis/dev/` holds scratch helpers, the checksum files and the outputs set aside before the final rebuild (`analysis/dev/before_final/`). It is not part of the rebuild.