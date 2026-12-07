MARRIED PILOT ANALYSIS: IV-1 r0-r7

Where things are:
- The tables named below are in /tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married/analysis/tables/.
- The scripts are one folder up: extract.py, a_plans.py, b_fail.py, c_classes.py, d_guardrails.py, e_paired.py, f_survivor.py, g_adoption.py, s_summary.py and common.py.
- run_all.sh rebuilds data/ and tables/ from raw in about 67 seconds. Its last run is in run_all.log.
- The check added in this round is /tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married/checks/vm4_overlap.py. It writes checks/out/vm4_overlap.json.

What the run covers:
- 8 records under mapping M1, both plans (optimized and base), 100 paths × 10 scenarios. faster_healthcare_costs is left out, as in the broad run.
- The 1,000-path set.
- The 8 single versions (<record>@single).
- The 52 broad single cases, re-run as the "side grid".
- The survivor arms: S2 in full, and S2-60, S1 and xmax167 on the base scenario.

Definitions:
- The rule is V0 (rules_rev 2026-12-06b). The yardstick is Owl F03.
- At band b, a rule failure is a path where the rule's spending is below need × (1 − b) and Owl's is above need × (1 + b).

What did not happen:
- No Owl solve or optimizer call was made in the analysis or in the new check.
- broad/ was only read. Its file listing (size and mtime) hashes the same before and after this round.
- Both git repos are clean.

A. FEASIBILITY AND THE MAPPING

Which setups solve:
- All 48 setups solve: 8 records × 6 arms (M1, single, S2, S2-60, S1, xmax167) (A_arm_status.csv, A_summary.json).
- Owl's gap is at most 0.10% on M1 and the single versions, and at most 0.22% on S2, S2-60 and S1.
- Four optimized plans stopped at the iteration limit: IV-1_r1@S2 and IV-1_r6@S2 (0.10%), IV-1_r5@xmax167 (0.26%) and IV-1_r6@xmax167 (0.10%).
- No xmax167 optimized plan converged cleanly. Six ended oscillatory and two at the iteration limit. Gaps are 0.10% to 0.54%, except IV-1_r3 at 2.50% (the recorded gap is the larger of Owl's gap and the spread between two starting schedules).

Plan shape (A_plan_shape.csv, A_plan_years.csv):
- Funded ratios run from 0.04 (r3) to 0.69 (r2).
- Optimized plans convert in year 0 at the $100k household cap.
  - Conversion years: 8-10, except r1 (31) and r3 (32).
  - Years at the cap: 7-9, except r3 (21).
  - Total conversions: $681k to $1.89M real.
  - Share in the "valley" years before the first Social Security payment: 88-100%, except r3 (38.6%).
- Base plans convert nothing.
- Valley years: 7-10.
- First Social Security payment: p1 2033-2036, p2 2033-2039.
- Medicare starts 2029-2031 for p1 and 2029-2034 for p2.
- p1's RMDs start 2039-2041. Under M1, p2 holds no pre-tax.
- The optimized plans empty taxable in 2034-2036; r3's plan never empties it.

Known gaps:
- **Option B Social Security residual**, where s_owl = max(s, s*) (A_mapping_offsets.csv):
  - Lifetime married Social Security is 0.29% to 4.04% below the record's (r4 is the largest).
  - r1, r5 and r6 have s ≥ s*, so only the common −0.32% remains.
  - The single-version offset in the years when p1 has claimed and p2 has not is a separate quantity, used for T6. It is reported in E.
- **The doubled pre-65 Medicare gap**, accepted as a known gap (A_plan_shape.csv, new columns pre65_*):
  - The plan funds B0 ($2,434.80) less for each person-year before Medicare: 2·B0 ($4,870) in year 0.
  - Against the record this covers both people's pre-65 years (p1 3-5, p2 3-8): $14,609 (r0, r7) to $31,652 (r1) in today's dollars.
  - The single convention subtracts one B0 and has p1's part only. The married increment, p2's pre-65 years (the T6 offset), is $7,304 to $19,478.
- **Survivor Social Security** under S2 and S1, against the record's split:
  - −29.08% (r0), −25.25% (r4), −22.95% (r3), −5.57% (r2), −1.08% (r7);
  - about 0 for r1, r5 and r6.

The Roth retainer:
- Owl's floor F_n (checks/out/e11_retainer.json; A_e11_retainer_cells.csv):
  - It is positive on 48 of 96 plan cells, all of them optimized.
  - Owl's row binds only on S2 and S2-60 optimized (16 cells).
  - Mean-path breaches: 0.
  - The floor peaks at $405k-$409k real, which is 0.72-0.96 of the plan's Roth balance.
- Replay counter, 100 paths, 10 scenarios (A_retainer_breach.csv). All breaches are on the optimized plan; base plans have 0.

| Set / variant | Path-years | Paths | Real dollars |
|---|---|---|---|
| M1 V0 | 126 (0.045% of optimized path-years; 0.023% of all M1 path-years) | 69 | $2.50M |
| M1 VM5 | 125 | 69 | $2.55M |
| M1 V7 | 308 | 119 | $7.16M |
| M1 V6 | 2,456 | 624 | $134.2M |
| S2 V0 | 133 | 76 | $2.51M |
| Single versions V0 | 118 | 57 | $2.48M |
| Single 52 V0 | 161 | 156 | $107,684 |

- No V0 rule failure carries a breach.
- No V0 "rule funds, Owl fails" path carries a breach.
- Under V0, V7 and VM5, every breach path is one that both the rule and Owl fail.
- Under V6, 44 breach paths are funded by the rule, and 1 is a "rule funds, Owl fails" path.

B. FAILURE RATES (B_m1_pooled.csv, B_m1_scenario_wide.csv, B_m1_cells_v0.csv, B_cell_gap.json)

M1 V0 against Owl F03, 16,000 paths:

| Plan | V0 failure % | Owl failure % | Gap (points) | V0 on 1,000 paths, 10 scenarios |
|---|---|---|---|---|
| Both | 22.60 | 22.18 | +0.43 | 22.78 |
| Optimized | 21.96 | 21.31 | +0.65 | 22.22 |
| Base | 23.24 | 23.04 | +0.20 | 23.33 |

For comparison:
- The single side grid: 33.50% against 31.97% (+1.53 points, the same as broad/report.md).
- The single versions: 27.79% against 26.68%.

Variants, both plans, 100 paths:
- V1 22.62%, V2 22.62%, V3 22.60%, V5 22.81%, V6 22.39%, V7 22.52%, VM1 22.60%, VM5 22.58%.
- V4 and VM4 run on the optimized plan only: V4 24.35%, VM4 21.96%, against V0 optimized 21.96%.
- 1,000 paths:
  - 10 scenarios: V6 22.62%, V7 22.70%.
  - Base scenario only: V0 16.88%, VM1 16.88%, VM5 16.89%, V4 18.31% (optimized).

By scenario:
- V0 ranges from 1.6-1.9% (resampled history) to 33.4-35.9% (early stress, inflation +2, Social Security cut).
- The largest pooled gap to Owl is optimized with the Social Security cut: 34.00% against 31.88%.

Cells (160 = record × plan × scenario):
- Mean gap +0.43 points.
- Worst cell +4.0 points: IV-1_r7 optimized, Social Security cut, 24 against 20 of 100 paths.
- In 8 cells the rule fails more than 2 points more often than Owl; in 11 cells it fails less often.
- By record (B_m1_record_v0.csv), failure runs from 0.2% (r3) to 49.4% (r2, base plan).

Owl F03 against Owl "today", 16 married base-scenario cells (B_today_vs_f03.csv, B_today_flips_married.csv):
- Failure: F03 15.875% against today 15.75% on the base plan; 15.0% each on the optimized plan.
- One path flips: IV-1_r4 base path 95. F03 fails it ($126,210.56 against a need of $126,218.50) and today funds it ($126,234.47), a 0.019% gap.
- Largest gap: 0.283% on the base plan and 0.440% on the optimized plan.
- The single reference reproduces the broad 0.638% over 94 cells.

Married band b_m (B_bm.json):
- b_m = 0.4402%.
- Term 1 sets it: IV-1_r3 optimized path 90, where F03 gives $146,734.29 and today $147,163.84, against a need of $97,589.13.
- Term 2 is 0.329%: the largest Owl miss on V0's 8 "rule funds, Owl fails" paths.
- On married cells b_m is conservative. It comes from a path 50% above the need. On the 72 married paths where F03 is within 2% of the need, the largest F03-today gap is 0.106%.
- That claim covers the married cells only. The single versions have no "today" truth, and one V0 single-version path where the rule funds shows Owl 1.17% below the need (IV-1_r5@single). That is above b_m and above the broad band of 0.64%. So the b_m comparisons with the single versions (in E and in the married-or-general test) are approximate.

C. CLASSES (C_class_bands.csv, C_power.json, C_m1_v0_by_record.csv, C_m1_v0_by_scenario.csv)

M1 V0, both plans, 16,000 paths, 3,616 failures:

| Band | Rule failures | Per 100 paths |
|---|---|---|
| 0.1% | 49 | 0.306 |
| 0.2% | 32 | 0.200 |
| 0.31% | 16 | 0.100 |
| b_m (0.44%) | 9 | 0.056 |
| 0.64% | 2 | 0.013 |

- Ties grow from 56 to 227 across the bands, and market failures fall from 3,511 to 3,387.
- At 0.1%, 41 of the 49 rule failures are on the optimized plan.
- At b_m all 9 are on the optimized plan: r0 7, r1 1, r3 1.
- At 0.1% by record (optimized / base): r0 18/4, r4 7/0, r2 6/2, r7 4/0, r5 3/0, r1 1/1, r6 1/1, r3 1/0.
- By scenario, the largest count is optimized with the Social Security cut: 13 at 0.1% and 3 at b_m.

For comparison:
- Single versions V0: 143 / 103 / 72 / 41 / 13 across the same bands (0.894 per 100 at 0.1%).
- Single side grid V0: 1,318 / 1,027 / 742 / 451 / 172 (1.267 per 100 at 0.1%), the same as the broad run.

Where and how short (C_m1_v0_rule_failure_summary.csv, C_m1_v0_timing_by_class.csv):
- 85.7% of rule failures fail only in the last plan year, and 100% within the last 3 years.
- Median first failing age: 95 for p1, 94 for p2.
- The rule's spending falls short of the need by a median 0.36% (p90 0.70%, max 1.50%). Owl is over the need by a median 0.37% (max 1.61%).
- In the failing year, the path pays a median 84.8% of that year's need (lowest 40.9%).
- At the failure, taxable and pre-tax are both empty on 95.9% of these paths. The median Roth at the start of that year is $25,873.
- Market failures, by contrast, start a median 9 years before the end.
- Share of V0's rule failures that each variant funds: V6 38.8%, V5 14.3%, V7 14.3%. V1-V4, VM1, VM4 and VM5 fund none.

"Rule funds, Owl fails" at 0.1% (C_rule_funds_owl_fails.csv):

| Variant | Paths | Detail |
|---|---|---|
| V0 | 8 | r1, r2, r4, r5; Owl miss at most 0.33%; 0 at b_m; 0 with a retainer breach |
| V6 | 9 | 1 with a breach; 8 with Roth drawn while pre-tax remains |
| V7 | 7 | 2 with Roth drawn while pre-tax remains |
| VM4 | 3 | — |
| Single versions V0 | 10 | Owl miss up to 1.17%; 1 at b_m |
| Single side grid V0 | 4 | — |

D. GUARDRAILS (D_event_table.csv, D_events_all.csv, D_topup_mix.csv, D_married_minus_single.csv)

The event list and labels are those of broad/report.md section C, followed by the top-up and married counters. Figures are V0, % of path-years, 100 paths, 10 scenarios. Each entry reads couples / single versions / single 52, with the optimized plan first and the base plan after the slash.

- Income cap cut pre-tax outflow: 33.27/32.72 / 32.77/19.90 / 31.09/28.15.
- Conversion share above the plan's conversion cap: 12.67 / 11.20 / 1.29 (optimized).
  - This follows from the IV-1 record type, where the $100k cap binds, not from marriage.
- RMD alone above the income cap: 14.75/15.00 / 14.21/16.89 / 16.00/16.74. Every such year is p1's.
- Top-up, any account: 62.42/47.04 / 64.09/46.91 / 60.86/54.60.
- Top-up by account, couples against single versions:

| Top-up from | Couples (opt/base) | Single versions (opt/base) |
|---|---|---|
| Pre-tax | 19.54/6.09 | 22.05/16.11 |
| Roth | 22.97/1.87 | 21.93/2.53 |
| Taxable | 23.14/40.41 | 23.12/30.31 |

  - Single 52: pre-tax 34.03/24.64, Roth 18.37/13.62, taxable 13.03/20.30.
- Pre-tax top-up above the cap's room: 12.41/2.09 for couples against 22.44/18.32 for the single 52.
  - Both plans: 7.25% for couples against 20.38% for singles, the figure the design quoted.
- Failing year (need not met after the top-up): 6.59/6.97 / 7.83/9.24 / 7.95/8.06.
- IRMAA tier above the plan's: 3.20/6.01 (14.1% and 24.9% of paths) / 17.35/15.64 / 2.76/3.92.
- Cap cut in a year with at least $5k of bracket headroom: 13.80/1.10 / 9.36/0.43 / 7.64/4.68.
- Retainer breach: 0.05/0.00 for couples.
- Never fire under V0 on M1, the single versions or the single 52: the RMD floor, RMD unmet, pre-tax share short, plan's pre-tax or Roth at 0, and drain. Two of these do fire in the survivor arms (see F).

Share of top-up dollars (taxable / pre-tax / HSA / Roth):

| Set and plan | Mix | Top-up as % of lifetime need |
|---|---|---|
| Couples, optimized | 18.9 / 40.6 / 1.1 / 39.5 | 15.85% |
| Couples, base | 72.4 / 21.9 / 1.0 / 4.6 | — |
| Single 52, optimized | 4.5 / 49.0 / 0.6 / 45.9 | 15.77% |

Married minus single versions, both plans, in points of path-years:
- Income cap cut +6.66 (all of it on the base plan).
- Top-up from taxable +5.06; top-up from pre-tax −6.26.
- IRMAA tier above the plan's −11.89.
- Failing year −1.75.

E. MARRIED AGAINST SINGLE, PAIRED (T6) (E_t6.json, E_t6_diff_ci.csv, E_t6_by_record.csv, E_t6_married_minus_single.csv, E_t6_same_path.csv)

Same 16,000 paths, V0. All intervals are record-cluster bootstrap 95% CIs over 8 records.

| Measure | Married | Single version | Married − single, per 100 paths |
|---|---|---|---|
| Rule failures at 0.1% | 49 | 143 | −0.59 [−0.84, −0.33] |
| Rule failures at b_m | 9 | 41 | −0.20 [−0.34, −0.07] |
| All failures | 22.60% | 27.79% | −5.19 [−7.44, −2.78] |
| Owl failures | 22.18% | 26.68% | −4.51 |

By plan:

| Plan | Couples, 0.1% | Singles, 0.1% | Married − single, 0.1% | Couples, b_m | Singles, b_m | Married − single, b_m |
|---|---|---|---|---|---|---|
| Base | 8 | 71 | −0.79 [−1.24, −0.38] | 0 | 18 | — |
| Optimized | 41 | 72 | −0.39 [−0.79, −0.03] | 9 | 23 | −0.18 [−0.44, +0.01] |

- Two-thirds of the pooled difference comes from the base plan.
- On the optimized plan, couples have more rule failures than singles on 3 records (r1 1 against 0, r3 1 against 0, r7 4 against 3) and fewer on 4. The b_m CI there includes 0. So couples are clearly not worse on the base plan, and the optimized plan is mixed.
- Median heirs gap to Owl on paths both fund: −1.57% married against −1.58% single.
  - Difference: +0.01 points [−0.38, +0.63].
  - Optimized: +0.97 [+0.32, +1.46]. Base: +0.23 [−0.18, +0.59].
- T6 does not fire: the CI is below 0, and the heirs gap is not worse.
- No path is a rule failure under both the married and the single version (E_t6_same_path.csv).

Reading:
- The single version carries the mapping offsets:
  - Its need is $2,434.80 a year higher (one premium subtracted, not two). That adds $7,304-$19,478 over p2's pre-65 years.
  - It files single.
  - All its Social Security is on p1. In the years when p1 has claimed and p2 has not, single-version Social Security exceeds married by up to $120,782 in today's dollars (r1). r0 and r7 have no such years (A_mapping_offsets.csv).
- Owl itself fails 4.5 points fewer married paths. T6 shows only that couples are not worse.
- Context, unpaired (E_iv1_vs_iv4.csv): IV-4 (single, funded ratio 0.00-0.34) fails 2.37% against Owl's 2.29%, with 7 rule failures at 0.1% (0.04 per 100) and 1 at b_m.

F. SURVIVOR ARMS (F_fail_rates.csv, F_s2_by_scenario.csv, F_s2_1000.csv, F_classes.csv, F_first_fail_vs_nd.csv, F_s2_fail_ages.csv, F_rmd_over_cap_rel_year.csv, F_rmd_over_cap_jump.csv, F_counters.csv, F_edge_events.csv, F_arm_vs_m1_base.csv, F_t5.json)

S2 V0 against Owl:
- 33.84% against 33.51% (+0.34 points): base plan 35.27% against 35.15%, optimized 32.41% against 31.86%.
- The worst scenario gap is +1.62 points (optimized, Social Security cut).
- 1,000 paths, base scenario: V0 26.94%, V7 26.91%, VS1 26.94%.

Each arm against M1 on the same base-scenario paths, V0 (heirs as medians over all paths, failed paths included; then on paths both fund):

| Arm | Failure % | M1 failure % | Median heirs, all paths (arm / M1) | Median heirs, both fund (arm / M1) |
|---|---|---|---|---|
| S2 | 26.00 | 15.69 | $679,760 / $1,001,392 | $1,133,572 / $1,475,413 (1,184 paths) |
| S2-60 | 11.44 | 15.69 | $1,159,045 / $1,001,392 | $1,411,919 / $1,255,932 |
| S1 | 23.81 | 15.69 | $760,618 / $1,001,392 | $1,159,167 / $1,417,490 |
| xmax167 (optimized) | 15.00 | 15.25 | $1,144,162 / $1,130,655 | $1,368,230 / $1,349,144 (678 paths) |

- 165 paths fail under S2 that M1 funds, and none the other way.
- S2-60 funds 70 paths that M1 fails.
- Under S2 the need stays the same after the death (chi 100%), while the household loses one Social Security benefit.

Classes, V0:

| Arm | Rule failures 0.1% | Rule failures b_m | Other |
|---|---|---|---|
| S2 | 34 (0.21 per 100) | 2 | 5,415 failures, 5,332 market; 7 "rule funds, Owl fails", none with a breach |
| S2-60 | 7 | 1 | — |
| S1 | 1 | 0 | — |
| xmax167 | 1 | 0 | — |

Timing against n_d (the first survivor year):
- Every S2 rule failure starts in the last plan year, n_d + 9, at age 95. None falls in [n_d − 1, n_d + 3].
- S2 has 1,675 failures (all classes) starting in [n_d − 1, n_d + 3]. M1, with no death, has 972 in the same plan years. So about 700 are added by the death, about 13% of S2's 5,415 failures. That is the lost benefit, and Owl shares it.
- The per-year ratio of failures in the window to failures outside it is 2.66 for S2 against 2.19 for M1.

rmd_over_cap, share of paths:
- S2: 22.20% in the 4 years before n_d and 28.89% in the 4 years from n_d (×1.30).
- M1 in the same years: 25.01% to 25.42% (×1.02).
- S2 minus M1 after n_d: +3.47 points (base plan +6.72 with a ratio of ×1.47 against M1's ×1.01; optimized +0.22).
- After n_d, every such year is p2's: the survivor holds the inherited pre-tax.

T5 does not fire:
- Clause a (from the design) does not fire: 0 S2 rule failures fall in the window.
- Clause b ("rmd_over_cap jumps after n_d") was applied with a threshold I chose: the share after n_d more than twice the share before.
  - On that reading it does not fire. The pooled ratio is ×1.30, and the largest, on the base plan, is ×1.47.
  - A looser reading could fire on the base plan. That would not change the VS1 verdict, because VS1 changes no path's success.

Counters (F_counters.csv, F_edge_events.csv):
- death_transfer: 14,375 of 16,000 S2 V0 paths. The other 1,625 paths failed before n_d.
- survivor_rmd_unmodeled: 0 everywhere, so the $1 token works.
- roth_while_pretax_left: 0 for V0 and VS1.
- Two edge events that never fire under V0 on M1 or the singles do fire here.
  - The RMD floor and "plan's pre-tax is 0, path holds money" fire on IV-1_r1@S2 optimized, the S2 plan that hit the iteration limit. They come only in its last two plan years (n = 34, 35).
  - That is 649 path-years under V0 and VS1 and 831 under V7, 0.23% of S2 optimized path-years. On its 1,000-path cell it is 836 under V0.
  - The RMD floor alone also fires on IV-1_r1@S2-60 base (1 path-year, n = 34) and on IV-1_r4@S2 base in the 1,000-path set (2 path-years, n = 16).
  - RMD unmet stays at 0.

VS1 on S2 (G_vs1_effect.json, G_adoption.csv):
- It changes no path's success.
- Heirs change by more than $1 on 1,266 of 16,000 paths.
- The median heirs change is +0.09% over all paths and 0.000% on the 10,585 paths both fund.
- Rule failures: 34 to 34 at 0.1% and 2 to 2 at b_m. S2-60: 7 to 7. S1: 1 to 1.

G. TRIGGERS AND ADOPTION (G_triggers.json, G_adoption.csv, G_adoption.json, G_married_or_general.csv, G_roth_last_cost.csv, G_vm4_mechanism.csv, S_key_numbers.json)

Triggers:
- **T1 (VM1) does not fire on couples.**
  - Clause (a) is met: headroom cuts cover 41,425 path-years, 25.4% of paths × plan-years with at least $5k of headroom (optimized 31.5%, base 7.4%).
  - Clause (b) is not met:
    - Paths with a headroom cut have fewer rule failures, not more: 0.13% against 0.44%, a difference of −0.30 points [−0.68, −0.06]. At b_m: −0.07 [−0.18, −0.01].
    - Their heirs gap is −1.85% against −1.20%, a difference of −0.64 points, which is not past −1.
  - T1 fires on the single versions, through the heirs clause alone (−2.76 points). It does not fire on the single 52.
- **T2 (VM4) fires, but on every set**, so it is not a married signal:
  - Optimized paths with an IRMAA tier above the plan's: couples 14.1% (0.067 years of the need per path), single versions 90.6% (0.168), single 52 13.9% (0.038).
  - The design's reason, that couples pay two premiums, is not borne out. Couples cross less often than the same records filed single (−11.89 points of path-years).
- **T3 and T4** apply to Tier 2 only and cannot be evaluated here. Under M1, every rmd_over_cap path-year before a death is p1's.
- **T5 and T6** do not fire.

Adoption, at both 0.1% and b_m:

1. **VM1 on couples fails items 1 and 2.**
   - Rule failures: 49 to 49 and 9 to 9 (r = k = 0).
   - VM1 does act. On the optimized plan, headroom-cut path-years drop from 38,371 to 18,947 and RMD-above-cap path-years from 40,995 to 29,446. Heirs rise 0.11%.
   - But not one rule failure changes.
2. **VM4 on couples (optimized plan) fails item 2.**
   - Rule failures: 41 to 41 and 9 to 9 (r = k = 0). IRMAA-above-plan path-years: 8,904 to 8,898.
   - Where the guard acts (G_vm4_mechanism.csv; checks/out/vm4_overlap.json):

   | Count (path-years, couples) | Value |
   |---|---|
   | Guard cut a conversion | 164 (1.8% of V0's 8,904 IRMAA-above-plan path-years) |
   | Short: income above the threshold before the top-up, no conversion left to cut | 7,391 |
   | Top-up pushed income back over the threshold ("undone") | 125, all in years with no guard cut |
   | Undone years that were also cut years | 0 |
   | IRMAA-above-plan path-years on paths where the guard never cut | 7,129 of VM4's 8,898 |
   | Cut years whose premium two years on still pays a higher tier | 133 of 164 (81%) |

   - Of the 133 cut years that still pay a higher tier, up to 26 are years where the guard cut the whole conversion and income stayed over. The rest are the margin and forecast misses of audit issue 11.
   - So the top-up does not undo VM4. In most crossing years there is nothing for VM4 to cut. That is driven by RMDs, the shares' pre-tax withdrawals and Social Security. The design (D.5) expected most crossings to come from the top-up; that is not what happened.
   - Singles look the same:
     - Single versions: 5,507 cuts against 48,228 above-plan path-years; 27,037 short; 240 of the 10,561 undone years are cut years; 63% of cuts missed.
     - Single 52: 375 cuts against 42,372; 32,988 short.
   - The VM4 threshold is still the owner's decision (audit issue 11). A threshold change can only reach years that still have a conversion to cut, never the "short" years.
3. **VM5 on couples fails items 2 and 5.**
   - Rule failures: 49 to 50 (r = 2, k = 3) and 9 to 9.
   - Direction on 1,000 paths: 16.875% to 16.888%, worse by two paths (2,700 to 2,702 of 16,000).
4. **VS1 on S2 fails items 1 and 2:** 34 to 34 and 2 to 2.

Married or general (married change minus single-version change, per 100 paths):

| Variant | Band | Married − single [CI] |
|---|---|---|
| VM1 | 0.1% | +0.006 [0.000, +0.019] |
| VM4 | b_m | −0.013 [−0.038, 0.000] |
| VM5 | 0.1% | −0.006 [−0.025, +0.013] |
| V6 | 0.1% | −0.013 [−0.119, +0.100] |
| V7 | 0.1% | +0.006 [−0.106, +0.106] |

- Every CI includes 0, so any change would be a general one, judged on the single 52.
- The single-version side uses b_m too, so the b_m rows carry the caveat in B.

General, on the single 52:
- VM1 fails: its trigger does not fire; 1,318 to 1,312 rule failures (r = 11, k = 5, p = 0.21, −0.5%); direction 26.50% to 26.51%.
- VM4 changes nothing: 688 to 688.
- VM5 fails only the 25% bar:
  - 0.1%: 1,318 to 1,278 (r = 41, k = 1, p = 2e-11), −3.0%, CI −0.038 [−0.062, −0.019].
  - b_m: 451 to 424 (r = 30, k = 3, p = 1.4e-6), −6.0%.
  - Cells, heirs (+0.06%), direction (26.50% to 26.48%) and Roth last all pass.

V6 and V7 on couples:
- **V6** at 0.1% passes items 2-5:
  - 49 to 28 rule failures (r = 28, k = 7, p = 0.0005), −42.9%, CI −0.131 [−0.294, −0.006].
  - Worst cell exactly +2.00 points; heirs −0.14%; direction 16.875% to 16.788%.
  - It fails item 6: it draws Roth while pre-tax remains on 48.9% of paths (101,532 path-years).
  - At b_m it also fails item 2: 9 to 3 (r = 7, k = 1, p = 0.070).
- **V7** fails item 2 at both bands, and fails item 6:
  - 0.1%: 49 to 42 (r = 13, k = 6, p = 0.17, −14.3%).
  - b_m: 9 to 5 (r = 4, k = 0, p = 0.125).
  - Roth while pre-tax remains: 38.0% of paths.
  - On S2, V7 goes from 34 to 26 (r = 11, k = 3, p = 0.057).

The cost of keeping Roth last, for couples (G_roth_last_cost.csv):

| Against | Rule failures removed, 0.1% | At b_m | Failure rate saved, 100 paths | Failure rate saved, 1,000 paths | Share of V0's 0.43-point gap to Owl closed |
|---|---|---|---|---|---|
| V6 | 21 (43%; 0.13 per 100) | 6 (0.04 per 100) | 0.21 points | 0.15 points (22.78% to 22.62%) | 50% |
| V7 | 7 (14%, not significant; 0.04 per 100) | 4 (0.03 per 100) | 0.075 points | 0.07 points | 18% |

- In absolute terms the cost is small because couples' rule-failure base is low. In relative terms the cost against V6 is not small.
- V6 draws a mean 1.10 years of the need per path from Roth while pre-tax remains; V7 draws 0.44 years.
- For singles of other record types the cost was much larger: V7 took the single 52 from 1,318 to 525 rule failures (broad/topup/report.md).
- On the IV-1 single versions, V7 is only −5.6% (143 to 135) and V6 −13.3%. So V7's large gain for singles depends on the record type and does not carry over to IV-1-type households, married or single.
- VM5 (the cap-aware split, Roth last) takes couples from 49 to 50 and the single 52 from 1,318 to 1,278. So V7's gain comes from putting Roth ahead of pre-tax above the cap, not from the split itself.

H. REFINEMENT DECISION

No variant meets the adoption rule for IV-1 couples under M1 (every account on p1). Keep V0 for that case. This is not yet a finding about married retirees in general (see I).

Evidence for and against each candidate:

- **VM1**
  - For: T1(a) is met (25.4%). VM1 halves headroom cuts and lowers RMD-above-cap years.
  - Against: T1(b) is not met: the paths it would help fail less, not more. It changes 0 of 49 married rule failures, 1 of 143 on the single versions, and a net 6 of 1,318 on the single 52.
- **VM4**
  - For: T2 fires, and IRMAA crossings cost couples 0.067 years of the need per path.
  - Against:
    - T2 fires equally on singles, and the single versions cross far more, so it is not a married signal.
    - VM4 changes 0 rule failures and 6 of 8,904 above-plan path-years. It cuts in only 164 of them, and in 7,391 there is no conversion left to cut.
    - The top-up undid none of its cuts.
  - Any threshold the owner picks can act only where a conversion remains.
- **VM5**
  - For: it is the only candidate with a significant paired gain anywhere (the single 52), and it keeps Roth last.
  - Against: the gain is 3-6%, well under 25%. On couples it is flat or one path worse (two paths on the 1,000-path set). It is not specific to couples.
- **VS1**
  - For: rmd_over_cap steps up after the death (+3.47 points against M1; +6.72 on the base plan).
  - Against: T5 does not fire. No S2 rule failure starts near the death. VS1 changes no path's success, and heirs do not change on paths both fund.
- **V6 and V7**
  - Reported, not adopted (owner default).
  - For couples, Roth last costs 0.13 rule failures per 100 paths against V6 (43% of V0's rule failures, half its gap to Owl) and 0.04 against V7 (14%, not significant).

What the full married grid must confirm:
- That couples keep a low rule-failure rate on records that load the income cap and the IRMAA tiers harder:
  - BU-4, with early RMDs and its 2027 MAGI near the joint tier-1 edge;
  - the other likely-feasible specs (IV-2, IV-3, IV-5, IV-7, BR-7).
- T1(b) on plans with interior bracket years.
- T2 and VM4 once the VM4 threshold is decided, with vm4_overlap.py run on the new records.
- T5 on BU-4's survivor arms (n_d 16-19), with the owner's reading of clause b.
- T6 by plan and the married-or-general test with 16 or more record clusters.
- VM5's small general gain.

Statistical power (C_power.json, S_key_numbers.json):
- There are 49 V0 rule failures at 0.1% and 9 at b_m.
- To pass item 2, a variant must remove at least 13 (at 0.1%) or 6 (at b_m) with none added. That is a reduction of at least 25% at 0.1% and about 67% at b_m.
- On S2 (34 at 0.1%, 2 at b_m), no variant can pass at b_m.
- The design expected 300-550 rule failures from IV-1 plus BU-4 (design.md D.4); IV-1 alone gave 49.
- Rule failures are concentrated: r0 optimized holds 18 of 49 at 0.1% and 7 of 9 at b_m. So the b_m test is mostly a test on one record-plan, and the 8-record CIs are wide.
- What the pilot can and cannot rule out:
  - VM1, VM4 and VS1 move none of the rule failures, which is not a power problem.
  - It cannot rule out small effects.

I. WHAT THIS CANNOT SAY, AND OPEN ITEMS

Limits of the pilot:
- Only one spec (IV-1, 8 draws), all under M1 with every dollar on p1. So:
  - there are no split accounts, no second RMD stream and no per-spouse conversion cap;
  - VM2, VM3, T3 and T4 are untested;
  - Tier 2 and the vcases couples were not run, by the owner's override.
- IV-1 does not exercise state income tax, or Social Security and Medicare in year 0 (audit issue 2). Probe setups exist outside the pilot.
- The option B Social Security residual and the pre-65 Medicare gap ($14.6k-$31.7k against the record) change failure levels and the T6 comparison. They do not change replay-against-Owl classes on the same plan.
- The survivor arms are modelling choices: death at 85, chi 100% or 60%, the need unchanged. Survivor Social Security differs from the record's split by up to −29%.
- b_m rests on one path far above the need. The "today" truth covers only the 16 married base cells. The single versions have no "today" truth.
- The 1,000-path set has no truth, so it can only check direction.
- The xmax167 plans are approximate. None converged cleanly: r3 has a 2.50% gap, and r5 and r6 stopped at the iteration limit. The S2 plan IV-1_r1@S2 also stopped there and is the one where the plan-edge events fire.
- Heirs: the adoption items, T1, T6 and the both-fund columns use medians on paths both fund. The F arm table also gives all-path medians, labelled as such. No heirs-tax split was done for couples.

Open items for the full married grid:
- BU-4 and the other specs under M1 (12 in all), with F03 and "today" truth.
- Their single versions.
- S2, S2-60 and S1 on BU-4.
- Tier 2 (rules2.py) on the vcases couples, with checks E8 and E9 (the spouse-order test), and T3 and T4.
- The owner's decision on the VM4 threshold, and on the reading of T5 clause b.
- Re-running run_all.sh on the pooled data.

WHAT WAS CHECKED

Build gates (checks/out/build_checks.json, ok = true, date pin 2026-12-06):

| Check | What it showed |
|---|---|
| E1a | params_from_plan and rule_params of the married copy equal the broad module's on 52 cases × 2 plans; fresh solves equal the cache |
| E1b | 1,924 side_e1 cells through the married copy equal the stored broad cells exactly |
| E2 | Converter on 96 draws |
| E3 | Mean-path bars on 96 plans |
| E4 | Data checks, including the survivor arms |
| E5 | Unit tests for Tier 1, the variants and the counters |
| E6 | Counters on/off and flags-off identity, 40 cells |
| E7 | Owl pinned to V0's mean-path decisions lands at the need |
| E10 | F03 funds every plan's mean path; p2's decisions are 0 under M1 |
| E11 | Roth floor equals Owl's roth_maturation row |
| Stamp | Setup stamping |
| Probes | E2p, E3p, E4p (state tax within $1 a year in CA, MN, NJ, NY, OR), E7p, E11p |

- Hard rules: broad sources unchanged; both git repos clean.

Audit round 1, before the run (checks/out/audit_round1.json):
- 13 issues, all confirmed, none rejected.
- 12 were fixed. Issue 11 (the VM4 threshold) is left to the owner.
- Every check was re-run afterwards.
- An independent re-audit (checks/dev/reaudit1) re-ran E5 (pass, including t16, the guard events) and E6 (40 of 40 cells pass).

Analysis build:
- run_all.sh deletes and rebuilds data/ and tables/ from raw (67 seconds; log in run_all.log). extract.py runs under flock on perf/cpu.lock.
- Two earlier full runs gave the same results.
- In this round, 60 of the 67 CSV and JSON tables are byte-identical to the verifiers' independent rebuild (checks/dev/vrerun/atables). The other 7 are the files I changed or added (listed below).
- The verifiers re-ran 44 replay cells (plus one correctly skipped: V4 on a base plan) and 10 truth cells from scratch: 0 differences (checks/dev/vrerun).

Clean state at the end of this round:
- The broad/ listing hash is the same before and after (c6e44c5b…), and no file under broad/ is newer than the new check.
- /home/user/analyst-agent and scratchpad/integrate: git status empty.
- No report .md written. No model names in the scripts, the new check or the tables.

Re-runs in this round:
- checks/vm4_overlap.py, a new check. It replays VM4's main replay, with no optimizer and the setups read from the cache, on 680 cells: 80 married M1, 80 single-version and 520 single-52 (optimized, mc100, 10 scenarios). It holds the CPU lock, with the date pinned. A tracking wrapper around _record counts cut, undone, short and their overlap per path-year.
- In all three sets, cut, undone, short, missed and IRMAA-above-plan equal the grid's own cell counters exactly.
- Code changes, all tracking or reporting only, with no change to rules.py or any replay:
  - a_plans.py: pre-65 gap columns.
  - f_survivor.py: both-fund heirs in F_arm_vs_m1_base.csv; edge-event columns in F_counters.csv; new F_edge_events.csv.
  - g_adoption.py: new G_vm4_mechanism.csv; both-fund heirs in G_vs1_effect.json; Owl failure, share of the gap closed and reduction % in G_roth_last_cost.csv.
- Then a full run_all.sh rebuild.

Verifier findings (20) and verdicts:

| # | Verifier | Finding | Verdict | Change |
|---|---|---|---|---|
| 1 | implementation, major | VM4 "undone" (125) is not a subset of the 164 cuts | Confirmed in code (rules.py counts undone without a cut) and by my own instrumented re-run: 0 overlap | G item 2 and H rewritten; G_vm4_mechanism.csv and checks/out/vm4_overlap.json added; "76%" dropped |
| 2 | implementation, minor | VM5 1,000-path direction is two paths, not one | Confirmed (2,700 to 2,702) | Fixed |
| 3 | numbers, major | Same as 1, with path-level evidence (121 of 125 undone on paths with no cut) | Confirmed | Applied with 1 |
| 4 | numbers, minor | $7,304-$19,478 is p2's pre-65 years only | Confirmed (B0·(1−f2) in mapping_offsets.py) | A gives $14.6k-$31.7k against the record; the old range is labelled as the married increment |
| 5 | numbers, minor | VM5 two paths | Duplicate of 2 | Applied |
| 6 | numbers, minor | Roth-last 1,000-path costs overstated by rounding | Confirmed (0.154 and 0.073) | Now 0.15 and 0.07 |
| 7 | numbers, minor | IV-1_r6@xmax167 also stopped at the iteration limit | Confirmed | Added in A and I |
| 8 | numbers, minor | F heirs and VS1 +0.09% are all-path medians | Confirmed | Both-fund medians added; VS1 is 0.000% on paths both fund; I narrowed |
| 9 | numbers, minor | 0.045% is the optimized-path-year share | Confirmed | 0.023% of all M1 path-years added |
| 10 | numbers, minor | RMD floor and plan pre-tax at 0 fire under S2 | Confirmed, and a little wider than stated (also 1 path-year on r1@S2-60 base, and 2 on r4@S2 base in the 1,000-path set) | D scoped to V0 on M1 and the singles; F reports it; F_edge_events.csv added |
| 11 | numbers, minor | F03/today order reversed | Confirmed | Fixed |
| 12 | interpretation, major | VM4's reason is wrong; D.5's expectation not borne out | Confirmed in substance. Two parts adjusted. "83% of above-plan years" compares counts dated two years apart (income year against premium year), so both counts are shown side by side instead of as a share. "The 133 missed are the margin issue" holds for at most 107 of them, because up to 26 are cut years that stayed short | Applied |
| 13 | interpretation, minor | Headline overreaches the evidence | Confirmed | Verdict scoped to IV-1 couples under M1; b_m power and the r0 concentration stated |
| 14 | interpretation, minor | "Small" Roth-last price hides V6's 43% and half the gap | Confirmed (V6 closes 50.0% of the 0.425-point gap; V7 17.6%) | Relative figures added; "small" kept only for the absolute numbers |
| 15 | interpretation, minor | Pre-65 | Duplicate of 4 | Applied |
| 16 | interpretation, minor | $120,782 is a T6 offset, not option B | Confirmed | Moved to E |
| 17 | interpretation, minor | T6 advantage comes almost entirely from the base plan | Confirmed in part. The base plan gives two-thirds of the pooled difference. The optimized plan is still lower for couples at 0.1% (CI just excludes 0), but 3 records are higher and the b_m CI includes 0 | By-plan table added in E |
| 18 | interpretation, minor | The post-death failure window is mostly also in M1; T5 clause b's 2× is an analysis choice | Confirmed (972 of 1,675 also in M1) | Excess of about 700 reported; clause b's threshold named as my choice, with the ×1.47 base-plan ratio |
| 19 | interpretation, minor | "Conservative b_m" was checked only on married cells | Confirmed (single-version Owl miss of 1.17%; no "today" truth for single versions) | Claim limited; single-version b_m comparisons marked approximate |
| 20 | interpretation, minor | T2's "two premiums" reason is contradicted by the paired data | Confirmed (single versions 90.6% against couples 14.1%) | T2 described as firing on every set |

No finding was rejected outright. Findings 12 and 17 were accepted in part, with the corrections stated above.