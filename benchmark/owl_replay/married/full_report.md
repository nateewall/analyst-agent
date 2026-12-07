MARRIED RETIREES, FULL RUN: COMBINED SINGLE AND MARRIED REPORT

All tables cited are under .../married/analysis/tables_full/ unless another folder is named.

**Definitions**
- A path is a "rule failure" at band b when two things hold: V0's sustainable spending misses the need by more than b, and Owl's exceeds it by more than b.
- "Spending" on a path is the highest constant real spending that path can pay in every year.
- The married band is b_m = 0.440162% (B_bm.json): the larger of two terms (design D.2), each the maximum observed in this run.
  - **Term 1, 0.4402%:** the largest gap between Owl's "today" truth and its F03 truth. It sits on one path (IV-1_r3 optimized, path 90) where Owl spends 151% of the need. On the 259 married paths within 2% of the need, the largest gap is only 0.121%.
  - **Term 2, 0.339%:** the largest Owl miss on a path where V0 funds and Owl fails.
- So b_m is conservative: counts at b_m are a lower bound on rule failures that lie beyond truth noise.
- Following pilot note 3, b_m uses the "today" truth where it exists.
- Rates use 100 paths per cell, 10 scenarios and both plans unless a scope says otherwise.

---

## A. What ran

**Specs and records** (A_summary.json, A_feasibility_by_spec.csv, A_cases.csv)

Twelve married specs were set up, 8 draws each, under mapping M1. M1 puts all money on p1, ends both horizons in the planning year with no death, and uses option B Social Security.
- M1: 70 records ok, 26 owl_failed.
- 8 ok records each: IV-1 (the pilot, pooled), BU-4, IV-2, IV-3, IV-5, IV-7, BR-7, SR-3.
- SR-2: 6 ok. On r0 and r4, Owl's loop did not settle. The probes reached 1.005 and 0.999 of the need, so these two are not shown to be infeasible.
- SR-1, SR-5 and SR-7: none feasible. The largest maxSpending share of the need Owl can fund:

  | Spec | M1 | single versions |
  |---|---|---|
  | SR-1 | 0.495-0.822 | 0.520-0.801 |
  | SR-5 | 0.456-0.797 | 0.500-0.757 |
  | SR-7 | 0.582-0.760 | 0.562-0.647 |

**Arms**
- Single versions: 32 ok, 20 owl_failed. No SR-2 or SR-3 single version is ok.
- S2: 60 ok, 10 owl_failed. On SR-2, 5 of 6 failed, all because the loop did not settle. On SR-3, 5 of 8 failed: 4 loop not settled, 1 infeasible.
- S2-60: 70 ok.
- S1: 64 ok, 6 owl_failed (SR-2 4, SR-3 2).
- xmax167: the pilot's 8 IV-1 records. This is not a survivor arm: it is a plan sensitivity with the conversion cap raised to $167k, run on optimized plans and the base scenario only.

**Cell counts** (A_cell_counts.csv, A_truth_counts.csv, A_summary.json)
- Pilot IV-1 cells pooled with the new records: M1 has 15,050 ok 100-path cells (13,330 full + 1,720 pilot) and 770 skipped; there are 5,600 ok 1,000-path cells.
- Full run: 23,174 replay cells (22,430 ok, 744 skipped), 2,204 F03 truth cells and 30 "today" truth cells.
- Tier 2: 2,268 replay cells (2,196 ok, 72 skipped), 120 F03 and 12 "today".

**Pins** (A_summary.json pins)
- All 33,290 ok replay cells carry date_pin 2026-12-06 and rules_rev 2026-12-06b: 31,094 Tier 1 and side grid, plus 2,196 Tier 2.
- All 2,902 married truth cells are date-pinned: 2,770, plus 132 Tier 2.

**Owl convergence** (A_convergence.csv, A_summary.json)
- 18 plans hit the iteration limit, 14 of them in the full run.
- The largest loop gap on an ok plan is 2.50% (xmax167, pilot); otherwise it is 1.18%.
- The optimized plan sits below the base plan by more than the gap on BU-4_r0: -0.138% (M1), -0.554% (S2) and -0.165% (S2-60).

**Gate review** (checks/out/full_gate_review.json)
- Feasibility, E2 (512 plans) and the state-tax item pass.
- E3 fails on SR-2_r3@S2 base and SR-2_r3@S2-60 base. The cause is Owl's senior-bonus residual.
- E4 fails on 4 BU-4 single plans. The cause is Owl's Medicare loop residual on oscillatory or iteration-limit plans.
- E7 passes on 151 of 166 cells. The failures come from the harness tolerances: the 0.1% bequest floor and cent-exact pins.
- E10 section A: Owl F03 funds all 512 plans on the mean path.
- E10 section B (run this step): 2,204 of 2,204 F03 truth cells pass, across every scenario.
  - Under M1, p2's conversions and withdrawals are exactly 0 on every solved path.
  - In S2, S2-60 and S1, the deceased does nothing from n_d on (maximum $0.00).
  - Per-person sums match the household keys.
- Every failure is on Owl's side or in the harness tolerances. 6 plans are flagged for the owner.

**Today against F03** (B_today_vs_f03.csv)
- Married base cells: 23 records × 2 plans.
- Optimized: 0 flips, largest gap 0.44% of need.
- Base: 1 flip, 0.28%.

**Known mapping gaps**
1. **Option B Social Security against the record** (A_ss_option_b_by_spec.csv):
   - median lifetime residual from -0.32% (IV-1) to -2.93% (SR-3);
   - minimum -6.55% (SR-3);
   - at most 4 gap years;
   - largest single-year shortfall $53,052.
2. **Survivor Social Security, Owl minus record** (A_survivor_ss_by_spec.csv, S2). This is not specific to BU-4:

   | Spec | Median | Minimum |
   |---|---|---|
   | BU-4 | -32.8% | -33.3% |
   | SR-3 | -20.9% | -25.6% |
   | IV-7 | -15.5% | -25.9% |
   | IV-3 | -14.9% | -30.3% |
   | IV-5 | -10.9% | -27.6% |
   | IV-1 | -3.3% | -29.1% |
   | BR-7 | -2.7% | -28.3% |
   | IV-2 | 0.0% | -31.1% |

3. **Pre-65 Medicare.** M1 doubles this cost; by owner default it is reported as a known gap. Following pilot note 7, the gap is set against the record and kept apart from T6 (A_plan_shape_by_spec.csv, today's $):

   | Spec | Gap against the record |
   |---|---|
   | IV-1 | 14,609-31,652 |
   | BU-4 | 0-4,870 |
   | IV-2 | 4,870-14,609 |
   | IV-3 | 0-9,739 |
   | IV-5 | 14,609-34,087 |
   | IV-7 | 17,044-34,087 |
   | BR-7 | 19,478-29,218 |
   | SR-2 | 0-19,478 |
   | SR-3 | 0-9,739 |

4. **State tax check** (A_summary.json state_tax_check; checks/out/full_state_tax.json):
   - 512 of 512 plans pass, across 10 states;
   - fidelity maximum $0.0028;
   - Owl's state tax is non-zero on 72 plans, all IV-5;
   - SR-5 has no ok plan, so it is not checked.

**Roth retainer** (tracked, not enforced; A_retainer_breach.csv)

| Set | V0 optimized | V6 optimized | V7 optimized | VM5 optimized |
|---|---|---|---|---|
| M1 | 268 path-years on 184 paths | 25,069 path-years on 6,246 paths (8.92%) | 3,046 path-years on 1,259 paths | 268 path-years |
| single versions | 155 | 9,101 | 1,215 | - |
| single broad run | 161 | - | - | - |

- Base plans have 0 everywhere.
- No V0 rule failure and no V0 "rule funds, Owl fails" path has a breach.
- Tier 2 V0: 590 path-years, $12,422.

---

## B. How often the method fails for couples

**Pooled** (B_m1_pooled.csv)
- V0 fails on 32.49% of paths; Owl on 31.82%. The gap is +0.67 points.
- Optimized: 31.89 against 31.02 (+0.87). Base: 33.09 against 32.62 (+0.47).

**By spec, V0, both plans** (B2_m1_by_spec.csv)

| Spec | V0 fail % | Owl fail % | gap | rule failures at 0.1% (per 100) | at b_m | at 0.64% |
|---|---|---|---|---|---|---|
| IV-1 | 22.60 | 22.18 | +0.43 | 49 (0.31) | 9 | 2 |
| BU-4 | 45.37 | 44.69 | +0.68 | 55 (0.34) | 0 | 0 |
| IV-2 | 18.71 | 17.94 | +0.77 | 85 (0.53) | 17 | 1 |
| IV-3 | 20.72 | 19.86 | +0.86 | 103 (0.64) | 21 | 6 |
| IV-5 | 19.93 | 19.54 | +0.39 | 44 | 6 | 2 |
| IV-7 | 20.69 | 20.16 | +0.53 | 59 | 5 | 0 |
| BR-7 | 29.05 | 27.84 | +1.21 | 132 (0.82) | 26 | 4 |
| SR-2 | 64.42 | 63.89 | +0.53 | 44 | 1 | 0 |
| SR-3 | 58.92 | 58.31 | +0.61 | 56 | 2 | 0 |

BR-7 on optimized plans has the largest gap: +1.77, with 1.35 rule failures per 100.

**By scenario** (B_m1_scenario.csv)
- The gap runs from +0.11 (resampled history, base) to +1.30 (lower returns, optimized).
- By spec and scenario, from -0.13 (SR-3, tax cuts expire) to +1.94 (BR-7, lower returns) (B2_v0_spec_scenario_gap_wide.csv).

**Cells** (B_cell_gap.json)
- 1,400 cells, with a mean gap of 0.67.
- The worst cell is off by 7.0 points; 93 cells are off by more than 2.
- In 31 cells the rule beats Owl.

**The 1,000-path bank** (B2_1000_by_spec.csv; 10 scenarios, no truth)
- Pooled, the banks agree: 32.495% against 32.492% on 100 paths.
- By spec they do not. V0's fail rate on 1,000 paths minus the rate on 100 paths:

  | Spec | Difference (points) |
  |---|---|
  | SR-2 | -3.51 |
  | IV-2 | +2.87 |
  | BU-4 | -2.27 |
  | SR-3 | -2.12 |
  | IV-3 | +1.60 |
  | IV-7 | +1.24 |
  | IV-5 | +1.23 |
  | IV-1 | +0.18 |
  | BR-7 | -0.07 |

- So the by-spec fail levels on the 100-path bank carry several points of sampling error. The 100-path bank reuses the same 100 market paths per scenario for every record.
- Gaps to Owl and rule-failure counts are paired on the same paths, so they are less affected.
- Truth exists only on the 100-path bank.

**Variants side by side, both plans, fail %** (B_m1_pooled.csv)
- V0 32.49; V1 32.54; V2 32.51; V3 32.49.
- V4 (optimized plans only) 33.52, a gap of +2.50.
- V5 32.69.
- V6 32.19 (+0.37); V7 32.32 (+0.50).
- VM1 32.49; VM4 (optimized only) 31.89, identical to V0; VM5 32.47.
- On 1,000 paths: V0 32.50, V6 32.22, V7 32.34 (G_roth_last_cost.csv).

---

## C. Why

**Classes, M1 V0, both plans** (C_class_bands.csv, C_power.json)
- At 0.1%: 44,298 market failures, 564 ties, 627 rule failures (0.448 per 100), 24 "rule funds, Owl fails".
- Rule failures by band:

  | Band | Rule failures | Per 100 paths |
  |---|---|---|
  | 0.2% | 361 | - |
  | 0.31% | 192 | - |
  | b_m | 87 | 0.062 |
  | 0.64% | 15 | 0.011 |

- No "rule funds, Owl fails" path survives at b_m. This holds by construction, because b_m is at least term 2. It is not a finding.
- Rule failures at 0.1% by variant: V4 1,529 (optimized only), V5 857, V6 342, V7 450, VM1 625, VM4 426 (equal to V0 on optimized plans), VM5 615.

**Where rule failures fall** (C_m1_v0_rule_failure_summary.csv, B2_rule_failure_shape.csv)
- **How short:**
  - the rule's sustainable spending is a median 0.35% below the need (p90 0.86%, maximum 1.60%);
  - in the failing year, the rule pays a median 86% of that year's need (lowest 39%).
- **First failing year:**
  - 94.1% fail only in the last plan year, and 100% within the last 3;
  - the median first failing age is 95 (p1) and 94 (p2);
  - the same holds in every spec: 86-100% in the last year.
- **Accounts at the start of the failing year:**
  - taxable and pre-tax are both empty on 92.8% of these paths (100% optimized, 77.6% base);
  - the median Roth balance then is $32,515.
- **Market failures, for contrast** (C_m1_v0_timing_by_class.csv): a median of 7 years before the end, and only 3.7% in the last year.
- **Which variants fund V0's rule failures:** V6 43.5%, V7 17.7%, V5 13.9%, V4 0.47%, VM5 0.16%, and V1-V3, VM1 and VM4 none.
  - The order in which the top-up draws accounts decides most of these paths.
  - V5 drops the income cap and uses fixed dollars, and it funds 14%, so the guardrails matter for some of them.

**Per-record concentration** (pilot note 8; B2_concentration.json, B2_rule_failures_per_record.csv, I_power.csv)

| Set and band | Records with any | Effective records | Top-5 share | Largest record | phi |
|---|---|---|---|---|---|
| married, 0.1% | 66 of 70 | 42.7 | 21% | IV-3_r7, 32 | 5.8 |
| married, b_m | 29 | 17.8 | 39% | - | 3.7 |
| single versions, 0.1% | 32 | 24.8 | 28% | - | 5.1 |
| single versions, b_m | 28 | 17.2 | 45% | - | 4.5 |
| single broad run, 0.1% | 48 | 35.6 | 22% | - | 11.9 |
| single broad run, b_m | 39 | 27.3 | 28% | - | 8.0 |
| Tier 2 couples, 0.1% | 6 of 6 | 4.8 | 99% | - | 9.6 |

**Rule funds, Owl fails** (C_rule_funds_owl_fails.csv, B_rule_funds_owl_fails_by_variant.csv)
- V0: 24 paths at 0.1%, on 15 records. The largest Owl miss is 0.339% of need. None has a retainer breach.
- V6: 45 paths, 44 of them with Roth drawn while pre-tax is left. The largest miss is 0.75%.
- The single-version maximum is 1.17%.

---

## D. Guardrails for couples

Source: D_event_table.csv, D_married_minus_single.csv, D2_event_table_m1_{both,optimized,base}.csv, D2_event_table_single_version_*.csv, D2_event_table_side_e1_*.csv, D2_events_by_spec.csv. Values are % of path-years / % of paths.

**Married M1, optimized plans**
- Income cap: binding 31.68 / 73.6. It cuts conversions in 14.39 / 63.1 and withdrawals in 20.78 / 50.1.
- RMD above the cap: 15.14 / 36.4. All of it is p1; p2 is 0, since M1 puts all money on p1.
- Conversion ceiling (xmax): 8.97 / 53.0.
- Top-up: any 62.69 / 99.5; Roth 17.10 / 65.4.
- Need not met: 8.02 / 31.9.
- The plan holds no taxable money, but the path does: 26.10 / 56.5.
- IRMAA tier above the plan's: 2.64 / 11.7. The single versions show 18.62 / 89.1, because single filers face lower IRMAA thresholds.

**Married against the paired single versions** (same money, need and paths)
- They hit the conversion ceiling at the same rate: 8.97 against 9.24 path-years (-0.14 pp).
- Conversion cuts: 14.39 against 14.59 (-0.10 pp).
- Income cap binding: 31.68 against 30.22.
- Roth top-up: 17.10 against 19.56.
- The single broad run shows a conversion ceiling of 1.29 / 6.9 and conversion cuts of 9.47. That is a persona effect, because the income-valley records convert heavily. It is not a married effect.

**Events that never fire** under V0 for M1 couples, single versions or singles: the RMD floor, an unmet RMD, the plan's pre-tax at 0, and drain. Two of these fire in the survivor arms (section F).

**By spec, both plans** (D2_event_table_m1_both.csv)
- **Roth top-up:**
  - BU-4 has the largest share of path-years: 19.1 (67.2% of paths);
  - SR-2 has the largest share of paths: 69.8%;
  - BU-4 also has no conversion cut (0).
- **Need not met:** SR-2 and SR-3 have the most, 21.1 and 16.2.
- **Cuts for lack of headroom:** highest on IV-5, 14.6.
- **IRMAA tier above the plan:** runs from 1.0 to 5.6.
- Dollars as a share of lifetime need are in D2_usd_pct_need_m1.csv.

---

## E. Married against single

**T6, paired, 32 records with an ok single version** (E_t6_diff_ci.csv; record-cluster 95% CIs; following pilot note 2, by plan as well)

Married minus single, per 100 paths:

| Measure | Difference | 95% CI |
|---|---|---|
| rule failures at 0.1% | -0.43 (266 against 540 rule failures) | -0.57 to -0.30 |
| rule failures at b_m | -0.19 (41 against 160) | -0.26 to -0.12 |
| optimized plans, 0.1% | -0.53 | -0.74 to -0.34 |
| base plans, 0.1% | -0.33 | -0.59 to -0.10 |
| all failures | -6.03 | -7.29 to -4.77 |
| Owl failures | -5.59 | - |

- Couples are lower on 28 records and higher on 3.
- Without the 4 flagged single-version plans: -0.43 [-0.58, -0.29].
- Rule failures never fall on the same path for both versions (E_t6_same_path.csv).
- Most of the all-failure difference is Owl's too (-5.59 of -6.03): the married version funds more paths in hindsight as well.

**By spec, at 0.1%** (E_t6_diff_ci.csv, E_t6_by_spec.csv). These CIs rest on 4-8 records each, so they are rough.

| Spec | Difference | 95% CI |
|---|---|---|
| IV-1 | -0.59 | -0.84 to -0.33 |
| BU-4 | -0.40 | -0.64 to -0.21 |
| IV-2 | -0.23 | -0.30 to -0.15 |
| IV-3 | -0.33 | -0.92 to +0.07 |
| IV-5 | -0.81 | -1.20 to -0.43 |
| IV-7 | -0.30 | -0.55 to -0.01 |
| BR-7 | -0.19 | -0.41 to 0.00 |

**Heirs gap to Owl on paths both fund, married minus single** (E_t6_heirs_gap.csv)
- Both plans: +0.38 [-0.02, +0.87].
- Optimized: +1.54 [0.98, 2.11]. Couples are closer to Owl.
- BU-4: +2.92.

**Heirs medians** (pilot note 6; E_heirs_medians.csv)
- All paths: married $723k against single $515k.
- Paths both fund: $1.33M against $1.06M (+25%).
- On BU-4, the single version's all-path median is 0.

**T6 does not fire**, overall or in any spec (E_t6.json).

**Unpaired comparison** (E_unpaired_spec_vs_single_groups.csv). This is context only, because funded ratios and personas differ, as design D.1 notes. Married funded ratios run 0.04-0.90; BU-1 0.60-0.75; IV-4 0.00-0.34.
- Married specs minus the 52 broad singles: from -0.44 (BR-7) to -0.99 (IV-5) per 100. Pooled: -0.82 [-1.06, -0.58].
- Against BU-1: from -1.07 (BR-7) to -1.62 (IV-5).
- IV-4 is the only single group with the same persona as the income-valley couples, and there the direction reverses. Married specs are higher by +0.23 (IV-5) to +0.78 (BR-7), with every CI above 0 (for example, IV-1 +0.26 [0.08, 0.52]). IV-4 itself fails on only 2.37% of paths.
- The broad-run comparison (2.8x fewer rule failures for couples) is larger than the paired one (2.0x) because of the persona mix. The paired T6 result is the one to use.

---

## F. Survivor arms

Source: F_fail_rates.csv, F_classes.csv, F_s2_by_scenario.csv, F_s2_1000.csv, F_t5.json, F_counters.csv, F_edge_events.csv, F_edge_vs_convergence.csv, F_arm_vs_m1_base.csv, F_first_fail_vs_nd.csv, F_rmd_over_cap_jump.csv.

**What the arms are** (design C.4: modelling choices, not taken from the record)
- **S2:** p1 dies at 85, and everything passes to p2. The need stays at 100% of the couple's. p2 holds a $1 pre-tax token so that Owl writes p2's RMD rows.
- **S2-60:** as S2, but after the death the survivor's need falls to 60% of the couple's (chi 60).
- **S1:** p2 dies at 85, p1 holds everything throughout, and the need is unchanged.
- In S2 and S2-60, every record plans to 95, so the survivor phase is exactly 10 years. In S1 it is 6-10 years.

**S2 in full on BU-4 and IV-1** (10 scenarios)

| Scope | V0 fail % | Owl fail % | gap |
|---|---|---|---|
| BU-4 | 52.43 | 52.13 | +0.30 |
| IV-1 | 33.84 | 33.51 | +0.34 |
| pooled | 43.14 | 42.82 | +0.32 |

- Pooled V7 gap: +0.14. VS1 is identical to V0 in success.
- Rule failures at 0.1%: V0 51, V7 28. At b_m: 2 and 1.
- S2 on 1,000 paths, base scenario: IV-1 26.94%, BU-4 45.30%.
- In S2 the survivor gets less Social Security than the record says: 33% less on BU-4, and a median 11-21% less on IV-3, IV-5, IV-7 and SR-3 (section A). So this arm tests harsher households than the records describe.

**S2, S2-60 and S1 on all records** (base scenario)

| Arm | V0 fail % | Owl fail % | gap | rule failures at 0.1% | at b_m |
|---|---|---|---|---|---|
| S2 | 29.48 | 28.89 | +0.59 | 40 | 0 |
| S2-60 | 15.24 | 14.65 | +0.59 | 55 | 6 |
| S1 | 29.98 | 29.35 | +0.63 | 61 | 3 |
| M1, all 70 records | 25.74 | 24.96 | +0.78 | 72 | 7 |

The xmax167 sensitivity (conversion cap $167k; optimized plans only, IV-1, 8 records, 800 paths): V0 and Owl both fail 15.00%, with 1 rule failure. It is not comparable with the rows above.

**Against M1 on the same records and paths** (F_arm_vs_m1_base.csv)
- S2 fails more: 29.48% against 20.50%. The arm never funds a path where M1 fails.
- S2 median heirs: $564k against $821k on all paths; $1.06M against $1.34M on paths both fund.
- S2-60 fails less: 15.24% against 25.74%. That is because its need is cut to 60% for the last 10 years.
- S1: 29.98% against 22.73%.
- The survivor gap to Owl is no larger than M1's on the same records and base scenario: S2 +0.59 against M1 +0.77 (60 records), S2-60 +0.59 against +0.78 (70), S1 +0.63 against +0.76 (64). This is the main evidence that the method holds up after a death (independent recount, spot/spot_full.out).

**Timing** (F_first_fail_vs_nd.csv, F_first_fail_rel_year_hist.csv)
- Every survivor-arm rule failure comes after n_d, and none falls in the window [n_d-1, n_d+3].
- All S2 failures (51 of 51 in full, 40 of 40 base) and all 61 S1 failures are in the last plan year.
- S2-60 is different. At 0.1%, 43 of 55 are in the last year, 11 come one year earlier and 1 three years earlier. The earliest is 6 years after n_d. At b_m, 2 of 6 are in the last year and 4 one year earlier.

**T5 does not fire in Tier 1** (F_t5.json, F_rmd_over_cap_jump.csv)
- **Clause a:** ratio 0.0. With the death at 85 and the plan ending at 95, the window ends 6 years before the last plan year, and Tier 1 rule failures sit at the end of the plan. So clause a was not expected to fire on these arms, and its silence says little about survivor risk. In Tier 2, where deaths come at each couple's own ages, clause a does fire (section G).
- **Clause b:** the RMD-above-cap share in the 4 years after the death, against the 4 years before:

  | Arm | All records, base scenario | IV-1 and BU-4 only |
  |---|---|---|
  | S2 | 1.43 | 1.49 (10 scenarios) |
  | S2-60 | 1.57 | 1.68 (base) |
  | S1 | 1.42 | 1.58 (base) |
  | M1, at the same years | 1.02 | - |

- All are below 2. The factor 2 is an analysis choice (pilot note 4).
- After the death, S2's RMD-above-cap share exceeds M1's by 4.12 points (IV-1 and BU-4, 10 scenarios).

**VS1** (G_vs1_effect.json, G_adoption.csv)
- There is no change in rule failures on any arm.
- **S2 (40,800 paths):**
  - success differs on 1 path;
  - heirs differ by more than $1 on 2,538 paths;
  - of the 24,646 paths both fund, 21,989 have identical heirs;
  - the median heirs on paths both fund moves by -0.028%;
  - the per-path median change is 0, and +0.006% among paths that differ.
- **S2-60 (14,000 paths):** 0 success differences and 1,534 heirs differences. The median heirs moves by +0.06%.
- **S1 (12,800 paths):** 0 success differences and 1,105 heirs differences. The median heirs moves by +0.06%.

**Counters** (F_counters.csv)
- S2 V0: death_transfer on 37,682 paths; rmd_floor 699 path-years; plan_edge_pretax 699; survivor_rmd_unmodeled 0.
- S1: rmd_floor 3.

**Edge events against convergence** (pilot note 5; F_edge_events.csv, F_edge_vs_convergence.csv). plan_edge_pretax and rmd_floor fire only on:
- IV-1_r1@S2 optimized: an iteration-limit plan, plan years 34-35 of 36;
- IV-7_r4@S2, @S2-60 and @S1 optimized: oscillatory, years 33-35;
- IV-1_r1@S2-60 base: 3 path-years;
- IV-1_r4@S2 base: 6 path-years, year 16.

By convergence class: 2 of 11 iteration-limit plans, 4 of 308 oscillatory and 2 of 94 cycle-2 have edge events. These are end-of-plan artefacts of unsettled Owl plans, not a survivor mechanism.

---

## G. Two holders (Tier 2)

Source: tables_full/T2/T2_summary.json, T2_classes.csv, T2_adoption.csv, T2_events_v0.csv, T2_retainer.csv, T2_spouse_order.csv; checks/out/e5_tier2, e7_tier2, e8_tiers, e9_vcases (all ok) and e9_split_probe (fails). Run at the full run's b_m.

**Couples**
- Six hand-built couples from the vcases set, 12,000 paths.
- pension_couple was refused. It has a pension, which neither tier can carry (replay_base asserts no pension income). So Tier 2 says nothing about couples with a pension.

**Failure rates**
- V0 fails on 26.29% of paths, against 24.38% for Owl (J_combined.csv).
- Rule failures: 189 at 0.1% (1.575 per 100) and 87 at b_m (0.725). They are spread over 5 of the 6 couples:

  | Couple (optimized plans) | Rule failures |
  |---|---|
  | age_gap | 39 |
  | modest | 35 |
  | tests | 29 |
  | couple_doc | 23 |
  | couple50 | 22 |
  | big_ira | 2 |

- This is the highest rule-failure rate of any set. It sits above the M1 couples (0.448) and above the hand-built single cases (0.879; optimized 2.50 against 1.14). The comparison is unpaired and covers 6 couples, but it is the only test with money on both spouses (J.md, "One holder against two").
- The couples' own b_m terms are 0.284% and none, so b_m stays 0.4402%.

**Triggers**
- T1 does not fire. T2 fires: 17.1% of optimized paths have an IRMAA tier above the plan's.
- T3 does not fire: xmax_other_room is 3.55% of path-years, 0.64% net.
- T4 fires on clause b only. Clause a fails: the older spouse holds 0.305 of the lead path-years before n_d.
- T5 fires on clause a: 50 of the 189 rule failures start in [n_d-1, n_d+3], a per-year ratio of 2.06 (2.18 at b_m). Here the death is not tied to the plan end, so failures around the death show up. VS1 still has no effect.

**Candidates** (T2_adoption.csv)

| Candidate | 0.1% | b_m |
|---|---|---|
| VM2 (T3), optimized | 150 -> 149 (r=2, k=1) | 83 -> 80 (r=3, k=0) |
| VM2r | no change | no change |
| VM3 (T4) | 189 -> 194 (r=1, k=6) | 87 -> 85 |
| VM1 | 189 -> 191 | - |
| V6 | 189 -> 46 (-75.7%) | 87 -> 7 |
| V7 | 189 -> 149 (-21.2%; fails item 2 at 0.1%) | 87 -> 53 |

- None is adoptable.
- adopt_blocked_by_gate is recorded per band. It is False on all 6 VM2/VM2r/VM3 rows, because none of them passes the other items either.

**Spouse-order test and its gate**
- The test checks code symmetry and Owl's withdrawal split only, because the reversed plans mirror the per-person conversions.
- It passes (minimum agreement 1.0) only under the heirs band 1e-3 × max(heirs, need), which is an analysis choice.
- Under the design's own tie band (1e-3 × need), it fails on tests_couple's optimized plan: agreement 0.90 (V0), 0.92 (VM3), 0.91 (VM2) and 0.90 (VM2r), against the 0.99 bar. Heirs differ by up to $205.
- The split probe, which does test Owl's per-person conversion split, fails on 6 of 6 couples.
- So the VM2 and VM3 rule-failure counts and the T3 and T4 verdicts are provisional. No adoption outcome changes.

**Split probe**
- Success and rule failures do not depend on Owl's per-person conversion split, except V5 on big_ira_couple and V6 on couple50.
- Heirs do depend on it: agreement 0.22-0.86.
- A control re-solve at the same split already moves heirs: agreement 0.74 on modest_couple (up to $8,425) and 0.91 on age_gap_couple (up to $4,108). So Tier 2 heirs figures are conditional on the split.

**roth_early_blocked** (a spouse under 59½ holding Roth is barred from Roth top-up; owner default)
- 8,133 path-years, none binding (T2_events_v0.csv).
- By plan, base / optimized: age_gap_couple 3,075 / 3,846; couple_doc 564 / 648.

**E8 and E9**
- From the Tier 2 track (not re-derived here): couple_doc 63 / 55 and age_gap_couple 367 / 286; with age_gap need × 1.3: 600, of which 2 binding.
- Retainer breach under V0: 590 path-years, $12,422.

---

## H. Triggers and adoption

Source: G_triggers.json, G_triggers_by_spec.csv, G_adoption.csv/.json, G_adoption_by_spec.csv, G_married_or_general.csv, G_roth_last_cost.csv, G_vm4_mechanism.csv.

**T1 (headroom cuts; candidate VM1)**
- Married: clause a fires (21.05% of head path-years are cut), but clause b does not. Cut paths have fewer rule failures: -0.56 points [-0.70, -0.42]. So T1 does not fire.
- It fires on the single versions (clause b through heirs, -2.70), but not on the single broad run.
- By spec, it fires only on IV-5 and IV-7.

**T2 (IRMAA tier above plan; candidate VM4)**
- Fires for couples: 11.66% of optimized paths (16.10% on both plans), 0.052 years of need per path (0.073 on both).
- Also fires on the single versions (89.1%) and the single broad run (13.9%).
- By spec it fires everywhere except SR-3.

**T3 and T4** are Tier 2 only (section G). **T5 and T6** do not fire in Tier 1 (sections E and F).

**Adoption (D.3), married, 140,000 paths**

| Candidate | 0.1% | b_m | Notes |
|---|---|---|---|
| VM1 | 627 -> 625 (r=3, k=1) | 87 -> 87 | |
| VM4 (70,000 optimized paths) | 426 -> 426 (r=0, k=0) | 67 -> 67 | heirs change 0 |
| VM5 | 627 -> 615 (r=26, k=14, p=0.081, -1.9%) | 87 -> 83 (r=4, k=0, -4.6%) | |
| V6 | 627 -> 342 (r=327, k=42, -45.5%) | 87 -> 33 (-62.1%) | items 2-5 pass; heirs -0.137%; Roth while pre-tax left 1,002,772 path-years (item 6 fails) |
| V7 | 627 -> 450 (r=192, k=15, -28.2%) | 87 -> 55 (-36.8%) | items 2-5 pass; heirs +0.023%; 600,946 path-years (item 6 fails) |

- No cell is more than 2 points worse for any married candidate.
- Direction on 1,000 paths holds for all.

**Single versions**

| Candidate | 0.1% | b_m |
|---|---|---|
| VM1 | -0.4% | - |
| VM4 | +0.6%, worse (358 -> 360, r=1, k=3) | - |
| VM5 | -2.2% | -8.1% (160 -> 147, r=17, k=4) |
| V6 | -36.7% | - |
| V7 | -24.3% | - |

V7 fails item 2 at 0.1%, and item 3 too (2 cells are more than 2 points worse).

**Single broad run (side grid)**
- VM1 -0.5%, and its direction check fails on 1,000 paths.
- VM4: 688 -> 688.
- VM5: 1,318 -> 1,278 (r=41, k=1), -3.0% at 0.1% and -6.0% at b_m. Item 2 fails.

**By spec, married** (G_adoption_by_spec.csv)
- VM1, VM4 and VM5 never pass item 2.
- VM5 on BU-4 is worse: 55 -> 61 (k=6, p=0.031).
- V6 on BU-4: 55 -> 5. V7 on BU-4: 55 -> 14; on SR-2 44 -> 21; on SR-3 56 -> 27.

**Survivor arms**
- VS1: 0 change on S2, S2-60 and S1.
- V7 on S2 in full: 51 -> 28.

**VM4's mechanism** (pilot note 1; VM4 stays as built, vm4-1; G_vm4_mechanism.csv; the counts below are dated two years apart, so they are shown side by side)

| Set | cut path-years | cuts still paying a higher tier at n+2 | share of cuts | path-years above plan under V0 | short path-years | undone path-years | undone in cut years |
|---|---|---|---|---|---|---|---|
| married | 429 | 329 | 76.7% | 60,343 | 48,933 | 531 | 0 |
| single versions | 17,132 | 10,255 | 59.9% | 198,065 | 107,521 | 50,081 | 953 (1.9%) |
| single broad run | 375 | 205 | 54.7% | 42,372 | 32,988 | 727 | 12 |

- 522 of the 531 married undone years are on paths without a cut.
- "Short" years start above the threshold before the top-up, with no conversion left to cut. The guard cannot reach them.
- On BU-4, where the effect would matter, the guard never acts: cut 0, short 3,990, above plan 5,090. The single versions of BU-4 also have no cut, and 9,561 undone path-years.
- The year-level check matches the grid on all three pooled sets (checks/out/vm4_overlap.json).

**Married or general?** (32 paired records; G_married_or_general.csv)

Design D.3 counts a variant as married-specific only if the married effect beats the single one, so the married-minus-single CI must lie below 0. The verdict code now checks the sign.
- VM1, VM4 and VM5: the CI includes 0, so they are general. Judge them on the singles, where they fail.
- V6 and V7: the CI lies above 0, so the married gain is smaller in absolute terms. They are general changes, not married refinements.
  - V6: married -0.20 against single -0.31 per 100, a difference of +0.11 [0.03, 0.21].
  - V7: -0.10 against -0.20, a difference of +0.11 [0.04, 0.18].
- Relative to each starting level (married 266 and single 540 rule failures on these records), couples gain as much or more: V6 -47% against -36.7%, V7 -23% against -24.3%.

**The cost of keeping Roth last for couples** (pilot note 9; G_roth_last_cost.csv)
- **V7**, against V0:
  - saves 0.17 failures per 100 paths (0.16 on 1,000 paths);
  - rule failures: 0.13 per 100 at 0.1% and 0.02 at b_m;
  - closes 25.9% of V0's gap to Owl and removes 28.2% of rule failures;
  - draws Roth while pre-tax is left on 50.3% of paths;
  - heirs +0.02%.
- **V6**, against V0:
  - saves 0.30 per 100 paths (0.27 on 1,000);
  - rule failures: 0.20 per 100 at 0.1% and 0.04 at b_m;
  - closes 45.4% of the gap and removes 45.5% of rule failures;
  - draws Roth while pre-tax is left on 59.7% of paths;
  - heirs -0.14%.
- **By spec:** the cost is largest on BU-4, where V6 closes 89% of the gap (0.61 saved) and V7 63% (0.43); on BR-7, V6 saves 0.54.
- **Singles, for comparison:**
  - single versions: V7 saves 0.22 and V6 0.36;
  - single broad run: V7 saves 0.79 and V6 1.23 (broad/topup/analysis/tables/A_pooled.csv, read only).

---

## I. Refinement decision for married retirees

See the refinement_decision field. In short:
- No VM or VS candidate passes item 2. The observed effects for couples are 0-2% at 0.1% and at most 4.6% at b_m (VM5).
- Power is stated in I_power.csv: reductions of about 29% (0.1%) and 35% (b_m) would be detectable with 80% power on the married grid, but not by spec at b_m.
- T2's IRMAA crossings stay unaddressed. VM4 cannot reach most of them.
- V6 and V7 reduce rule failures a lot but break Roth last. They are general changes, reported and not adopted.
- Keep V0.

---

## J. The combined picture

Source: J_combined.csv, J.md. The table and the narrative are in the combined_picture field.

**Optimized and base plans separately** (J.md)
- Couples (M1): gap 0.87 / 0.47; rule failures 0.61 / 0.29 per 100.
- Singles (broad run): gap 1.59 / 1.48; rule failures 1.32 / 1.21 per 100.
- Tier 2 couples: gap 2.80 / 1.02; rule failures 2.50 / 0.65.
- Hand-built single cases: gap 1.39 / 0.88; rule failures 1.14 / 0.62.
- Heirs vs Owl on paths both fund:
  - couples -3.9% (optimized) / -1.7% (base);
  - singles -4.2% / -2.8%.
- All-path median heirs against Owl's all-path median:
  - married -4.0%;
  - single versions -4.0%;
  - single broad run -6.4%;
  - widowed singles -10.2%.
  - It is undefined where more than half the paths fail (SR couples, BU-4 single versions).

---

## K. What this cannot say; open items

**What this cannot say**
1. **Households Owl cannot fund.** Nothing is learned about them:
   - SR-1, SR-5 and SR-7 have no feasible M1 plan;
   - SR-2 r0 and r4 are owl_failed because Owl's loop did not settle (probes 1.005 and 0.999 of the need), not because they were shown infeasible;
   - so the shortfall-risk persona rests on 14 records;
   - no SR-2 or SR-3 single version is ok, so T6 has no SR data.
2. **Bank size.** Rates use 100 paths per cell, and truth exists only on that bank. The 1,000-path bank agrees pooled but moves per-spec fail rates by -3.5 to +2.9 points (SR-2 -3.5, IV-2 +2.9, BU-4 -2.3, SR-3 -2.1). Per-spec levels are approximate to a few points; paired gaps and counts are less affected.
3. **Survivor-arm coverage.**
   - Only IV-1 and BU-4 have all 10 scenarios. The rest are base scenario only, and S2 lacks most SR records.
   - Every death is at 85 with a 10-year survivor phase in S2 and S2-60, so failures around the death cannot be told apart from end-of-plan failures in Tier 1.
4. **Mapping gaps** (section A) bias the households, not the method's fit against Owl:
   - option B Social Security, down to -6.55% lifetime;
   - survivor Social Security: BU-4 -33%, and medians of -11% to -21% on IV-3, IV-5, IV-7 and SR-3;
   - the doubled pre-65 Medicare cost;
   - state tax, checked only where Owl taxes (IV-5).
5. **One holder.** Every M1 couple holds all money on p1.
   - The finding that couples have half the singles' rule failures is shown only for one-holder couples.
   - The six two-holder Tier 2 couples point the other way, on a small unpaired sample.
   - Tier 2 heirs are conditional on Owl's per-person conversion split.
   - VM2 and VM3 readings are provisional: the split probe fails, and the spouse-order gate passes only under an analysis-choice band.
   - Couples with a pension cannot be run.
6. **Flagged plans.** Owl-side gate failures (E3, E4, E7) leave 6 plans flagged for the owner. Removing them does not change T6: -0.43 [-0.58, -0.29].
7. **The yardstick is perfect hindsight per path.** Part of the gap cannot be closed by any rule that uses start-of-year information only.
8. **Spec-level refinements** cannot be judged at b_m (I_power.csv). b_m is also conservative, because term 1 comes from a path far above the need.

**Open items for the owner**
- V7 or V6 (breaking Roth last), as one decision for singles and couples; the costs are in section H.
- Whether to test an IRMAA guard that also limits pre-tax draws (T2 fires; VM4 cannot reach most crossings).
- The 6 flagged plans.
- Whether to keep the doubled pre-65 Medicare cost and option B as the mapping.
- Whether T5 clause b's factor 2 should stay. At 1.5 it would fire on S2-60 in both scopes (1.57 and 1.68), and on S1 only on IV-1 and BU-4 (1.58; all records 1.42). VS1 has no effect either way.
- Whether to add two-holder record mappings, to test the one-holder result.

---

## What was checked

**Gates**
- Feasibility: every record tried; failures reported with a maxSpending probe.
- E2 converter: 512 plans pass.
- E3 mean path: fails on 2 cells (Owl's senior-bonus residual).
- E4: fails on 4 BU-4 single plans (Owl's Medicare loop residual).
- State tax: 512 of 512.
- E7 Owl pinned: 151 of 166 (harness tolerances).
- E10 section A: 512 of 512 funded.
- E10 section B: 2,204 of 2,204 F03 truth cells, every scenario. Built and run in this step; it was missing before.
- Tier 2: E5, E7, E8 and E9 are ok. The split probe fails on 6 of 6 couples. The spouse-order gate passes only under the analysis-choice heirs band.
- The 6 Owl-side plans are flagged, not dropped.

**Provenance**
- Pins: 33,290 ok replay cells and 2,902 truth cells, all carrying date_pin 2026-12-06; replay cells also carry rules_rev 2026-12-06b.
- The Tier 1 rule code md5 equals full_run/rule_md5_at_start.txt.
- No rule code changed in this step, so the single-person cells are untouched and E1/E6 did not need re-running.
- No Owl solve was made in this step.
- No file under married/raw or broad/ is newer than this step's start. The broad listing hash is unchanged (696c8b32...).
- git status is clean in /home/user/analyst-agent and in scratchpad/integrate.
- VM4's year-level check matches the grid on all pooled sets.

**Audits reported by the verifier** (not re-run by me)
- An independent census found no missing, temporary or stray cells.
- 23 sampled replay cells and 5 truth cells re-ran in memory and matched exactly.
- side_e1 cells matched with rules2 imported.
- Six cells re-ran with Owl's solve disabled: no solve call, identical outputs.
- E8 was extended to four more plans and passed.
- A clean rebuild into a separate folder reproduced tables_full byte for byte.

**Rebuild**
- analysis/run_all.sh is still the single rebuild and exited 0.
- All 75 pilot tables are byte-identical to before this step.
- In tables_full, only the 10 files these fixes touch changed: A.md, A_summary.json, F.md, F_first_fail_vs_nd.csv, F_first_fail_rel_year_hist.csv, G.md, G_married_or_general.csv, G_vs1_effect.json, J.md, J_combined.csv.

**Verifier findings and verdicts** (all confirmed against code and data)
1. E10 section B never run on the full grid: confirmed, applied. Built and run; 2,204 of 2,204 pass.
2. Spouse-order gate passes only under an analysis-choice band: confirmed, applied in G and K.
3. "All 31,094" pins leave out Tier 2: confirmed, applied. A_summary now counts Tier 2: 33,290 replay and 2,902 truth cells.
4. and 15. The 1,000-path bank disagrees on more specs than BU-4: confirmed, applied in B and K.
5. VM4 on the single versions has the wrong sign: confirmed, applied (+0.6%, worse).
6. S2-60 failures are not all in the last year: confirmed (43 of 55; 2 of 6 at b_m), applied. S2-60 was added to F_first_fail_vs_nd.
7. T5 ratios mixed scopes: confirmed, applied.
8. Unpaired ranges were wrong: confirmed, applied.
9. VS1's -0.028% is a change of the median, and S2 only: confirmed, applied. Per-arm figures now in G_vs1_effect.json.
10. "0-2%" holds only at 0.1%: confirmed, applied.
11. BU-4 has the largest Roth top-up share of path-years, not of paths: confirmed, applied.
12. Survivor Social Security shortfall is not BU-4-only; the xmax167 row was mislabelled: confirmed, applied. xmax167 is also identified as a conversion-cap sensitivity, not a survivor arm.
13. Married-or-general verdict applied backwards: confirmed, applied. The verdict code is fixed in g_full.py and g_adoption.py, and V6/V7 are now general. Pilot output is unchanged, because no pilot CI excluded 0.
14. The 7x conversion-ceiling claim is a persona effect: confirmed, applied with the paired comparison.
16. Tier 2 left out of the combined picture: confirmed, applied. A J.md line was added, and the headline and narrative now carry the one-holder caveat.
17. S2-60 mislabelled and arms undefined: confirmed, applied. The j_combined label is fixed and definitions added in F.
18. Spouse-order test and pension_couple: confirmed, applied.
19. b_m term 1 comes from a path far from the need, and "none at b_m" holds by construction: confirmed, applied.
20. T2's IRMAA problem is unaddressed: accepted, applied in the decision. The size is stated from measured counts (short path-years against cuts), not from an RMD breakdown, which was not measured.
21. T5 clause a cannot fire in Tier 1: accepted with a correction. It does fire in Tier 2 (50 of 189 failures start in the window).
22. Unpaired comparisons are confounded: confirmed, applied.
23. Small numbers and wordings, items (a) to (h): all confirmed, all applied.

**Errors I found myself and fixed**
- The combined picture called the 0.35% shortfall "of one year's need". It is the sustainable-spending margin; in the failing year the rule pays a median 86% of the need.
- VM4 "misses 76.7% of the short years" was wrong. 76.7% of its cut years still pay a higher tier at n+2. The cut and above-plan counts are now shown side by side, as the pilot audit required.
- "Within 0.5-1.2 points except two" became +0.1 to +1.2, with three exceptions named.
- "Heirs 2-7% below" became 1-7%.
- Per-spec power "32-48%" became 31-48%.
**Independent recount after finalize** (spot/spot_full.py, output spot/spot_full.out)
- Recomputed from the raw replay and F03 truth cells with a separate script, not the analysis code.
- Every number checked matches: M1 pooled fail rates and rule failures at 0.1% and b_m for V0, V6, V7, VM1, VM4 and VM5; the nine per-spec rows of B2; the single versions; T6 (266 against 540, -0.428 per 100; 41 against 160 at b_m); S2 full, S2, S2-60 and S1 base; VS1; and Tier 2 for V0, V6, V7, VM1, VM2, VM2r and VM3, including the per-couple counts.
- One wording fix: the M1 comparison for the survivor arms now uses each arm's own records (S2 +0.59 against M1 +0.77 on its 60 records; previously +0.78, the 70-record figure). The M1 row in section F gains its b_m count (7).
- The E3 senior-bonus arithmetic was checked: 0.06 x 2 x (153,561.17 - 150,000) = 427.34; x 22% = 94.01; x 12% = 51.28. Both failing cells are oscillatory Owl plans.
