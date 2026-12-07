# Replay variant for the broad run

This folder holds the replay the broad run uses. It replays the plan's optimized conversions and
withdrawals on market paths with the "shares with guardrails" rule (V0), plus five variants that
each switch one guardrail off. It does not re-solve Owl on any path. Owl's per-path answer is
used in one place only, `truth_cell.py`, as a yardstick to tell a market failure from a rule
failure.

All paths below are relative to this folder, `replay_scope/broad/rules` in the scratch directory.

## Changes after verification (rule revision 2026-12-06b)

Two changes to the variant family, after the broad run's verification. The broad run was re-run
with them (`../rerun/rerun_replay.py`). The code before them is in
`../archive/2026-12-06_before_fixes/rules/`. Each cell now records `rules_rev`.

- The income cap is a start-of-year decision. It now reads ordinary income at the plan's own
  expected taxable yield (`RuleParams.tau_exp`, `Year.start_of_year_view`), not the yield the path
  realises during the year. In year 0 it also reads the plan's own capital-gain rate. The year's
  tax is still settled with the realised yield, and the top-up still pays the year's actual bill.
- A conversion never takes the pre-tax room the year's RMD needs (step 1). This is a no-op for the
  shares. It binds for V5's fixed amounts: before, V5 could leave the RMD unmet. The new counter
  `rmd_room_conv_cut` records it.

What this changes in the results below: the regression against rules_hsa's R7 no longer holds
exactly, because R7's cap reads the realised yield. The mean-path, HSA-cap and counter checks
below were run before the change. The broad run's own V0 mean-path check, run after it, is
`../rerun/meanpath_v0.json`.

Kept as it was: in year 0 the tax on taxable withdrawals uses the path's last-year stock return.
This is Owl's own convention (`plan.py` `_effective_cap_gain_coef`), and the Owl yardstick uses it
too. It moves the year-0 tax bill only. The income cap does not read it; only the top-up, which
pays the year's actual bill, sees it.

## Results in short

- Regression: with no HSA and rules_hsa's settings, V0 gives rules_hsa's R7 results exactly, 14
  of 14 cells (`checks/out/regress_r7.json`).
- Counters change no figure: 187 of 187 cells identical (`checks/out/counters_identity.json`).
- Mean path: V0 funds the need in all 28 cells (18 in `checks/out/mean_path.json`, 10 in
  `checks/out/mean_path_personas.json`). Conversions match Owl's to $0.02 a year in 27 of 28;
  the exception is $14.93 in one year. Heirs are within 0.533% everywhere.
- HSA cap: equal to Owl's own cap in every year compared, and Owl's boundary test agrees to $1
  (`checks/out/mean_path.json`, `checks/out/owl_pinned_hsa.json`).
- Owl pinned to V0's mean-path decisions lands within $23.56 of the need for the HSA cases (with
  the bequest floor; `checks/out/owl_pinned_hsa.json`).
- Timing: about 1.7 s a cell at 100 paths and 3.2 s at 1,000 paths
  (`checks/out/timing_v0_demo.json`).

## Files

| File | What it is |
|---|---|
| `replay_base.py` | Copy of rules_hsa's file. Reads the medical inputs the HSA cap needs. |
| `rules.py` | Copy of rules_hsa's file. Old rules R0 to R7 unchanged. The variant family V0 to V5, the settings and the counters are added at the end. |
| `cases.py` | Rewritten from rules_hsa's file. Case loading, run setup cache, scenarios. |
| `run_cell.py` | New. The entry point the broad run calls. |
| `truth_cell.py` | New. Owl's per-path answer for one cell (yardstick only). |
| `checks/*.py` | The checks. Each writes its result to `checks/out/`. |
| `owl_pinned.py`, `probe.py`, `probe_rmd.py`, `timing.py`, `truth.py` | Copied from rules_hsa as they were. The broad run does not use them and they were not re-tested. |

rules_hsa itself was not edited. `checks/out/rules_hsa_md5_before.txt` holds its checksums from
before this work; they still match (all 15 files, `md5sum -c`).

## What changed against rules_hsa

### 1. HSA medical cap

Owl only lets the HSA pay qualified medical costs. Its row is `_add_hsa_medical_cap`: HSA
withdrawals in year n are at most Medicare premiums (Part B, Part D and IRMAA) plus the case's
other medical expenses for that year. Before 65 there are no Medicare premiums, so the cap is the
other medical expenses alone.

The replay now applies the same cap in two places:

- Step one (shares). The HSA share is cut to the cap. Counter: `hsa_cap_shares`.
- The shortfall top-up. The HSA can only add the room the share left under the cap. Dollars the
  HSA could have paid but the cap blocked go to Roth, or stay unfunded. Counter: `hsa_cap_topup`.

The cap uses the path's own Medicare premiums (from the path's income two years earlier, as Owl
does) and the path's price level. Other medical expenses grow as in Owl: today's amount times the
path's price index times (1 + medical inflation excess) to the power n.

`replay_base.Params` gained three fields: `other_med_k` (Owl's `other_medical_k`, read from the
case's `other_medical_expenses`), `med_rate` (the medical inflation excess) and `yob` (birth
year, for ages in the output). The Medicare premium block was moved into its own function
(`replay_base.medicare`) so the cap and the tax step use the same code. The arithmetic did not
change.

The cap only applies when the path holds HSA money. A case with no HSA runs exactly as before.

### 2. Medical inflation and the healthcare stress

`rules.with_medical_shock` now follows Owl's healthcare stress exactly. The medical factor is
(1 + e + shock) to the power n, where e is the case's medical inflation excess. Before, it was
(1 + e)^n times (1 + shock)^n. The two agree when e = 0, which is true for all 7 original cases.
The factor now also moves the other medical expenses, and so the HSA cap.

### 3. Success test, ties and bisection

These are the primary settings (`rules.PRIMARY`):

- A path succeeds when spending reaches the need times (1 - 0.00002) in every year. rules_hsa used
  (1 - 0.001).
- A tie is a failing path whose sustainable spending is within 0.1% of the need. Ties are counted
  in every cell (`ties` in the output).
- Sustainable spending is found by 20 bisection steps. rules_hsa used 10.
- The cash fill inside each year aims within the smaller of $0.50 and a quarter of the success
  tolerance. rules_hsa aimed within $0.50.

`rules.LEGACY` keeps rules_hsa's settings for the regression check. `run_cell.py --legacy` runs
with them.

### 4. The variant family

All six variants run on one code path, `rules.rule_variant`. With V0 and no HSA money it is
rules_hsa's R7 followed by its shortfall rule, step for step.

| Variant | What it does |
|---|---|
| V0 | Shares, RMD floor, income cap, HSA cap. Top-up order taxable, pre-tax, HSA, Roth. Surplus to taxable. |
| V1 | V0 without the income cap (plain shares). |
| V2 | V0 with Roth before HSA in the top-up (rules_hsa's order). |
| V3 | V0 without the HSA cap. |
| V4 | V0 with no conversions. Optimized plan only. On the base plan the cell is written as "skipped". |
| V5 | Fixed real dollars (the earlier R0 amounts), with V0's RMD floor, HSA cap, top-up and surplus. No income cap. |

### 5. Guardrail counters

`rules.Counters` records every guardrail event per path and year. For each event a cell reports
the path-years it fired, the number of paths where it ever fired, the real dollars involved and a
count by plan year. The events and what their dollars mean are listed in `rules.EVENT_DOC`. The
main ones:

- `income_cap_binding`, `income_cap_conv_cut`, `income_cap_w1_cut`: the income cap cut the
  conversion or the pre-tax withdrawal.
- `rmd_floor`, `rmd_over_cap`, `xmax`: the RMD raised the withdrawal, the RMD alone was above the
  cap, the conversion share hit the plan's maximum.
- `hsa_cap_shares`, `hsa_cap_topup`: the HSA cap blocked dollars.
- `topup_any` and one per account, `topup_exhausted` (a failing year), `cap_cut_then_topup_pretax`
  (the cap cut pre-tax money and the top-up drew it back in the same year).
- `plan_edge_*`, `share_on_empty_*`: the plan's share is undefined (the plan's balance is 0) or
  the path's account is empty.
- `deposit`: surplus went to taxable.

Per path, a cell also gives the first failing year and age, the balances at the start of the first
failing year and what was left after it, the HSA left on failing paths ("stranded"), lifetime tax,
Medicare premiums and conversions, end balances, and per-path event totals. The same counters are
kept for the three stress replays.

Events below $1 (nominal) are not counted. Recording only reads the replay's arrays; the check
below shows it changes no figure.

### 6. Cases

`cases.get_doc(case_id)` looks in this order: vcases (the prototype's cases), the two HSA test
cases, then `../cases/load.py get_doc(case_id)` (the broad case set, for example `BU-1_r0`).

The two HSA test cases are built from demo with `vcases.with_body`:

- `demo_hsa_early`: age 58, a $60,000 HSA and $4,000 a year of other medical expenses. Medicare
  starts in plan year 7, so the cap is $4,000 (grown) before then.
- `demo_hsa_medicare`: age 67 (on Medicare from year 0), an $80,000 HSA and $3,000 a year of
  other medical expenses.

A case the replay cannot run gets a status and a reason, and no cell runs:

- `excluded`: a married record (refused before any solve), an id of a married spec that the case
  set never built, or a case the case set's manifest left out on purpose. Couples are not made
  single.
- `unsupported`: the replay refuses the plan (for example ACA premiums before 65).
- `owl_failed`: Owl cannot solve the plan at the need.

For a broad case, the status in `../cases/manifest.json` is used as it stands.

`cases.load_run_setup` keeps what a run needs (both plans' rule parameters, target, horizon) in
`out/setup_cache/<case>.pkl`. The key is a hash of the case document, the Owl version and today's
date, so a changed case or a new day solves again.

## Scenarios

The rule's inputs (shares, income cap, RMD rates) always come from the plans solved under the
base scenario. A scenario changes the market paths and, where Owl's scenario changes them, some
plan inputs.

| Scenario | What changes in the replay |
|---|---|
| `base` | Base paths. |
| `stress_early` | Base paths, stocks 5 points lower in each of the first 10 years, on every path. |
| `stress_inflation` | Base paths, inflation 2 points higher every year, on every path. |
| `stress_healthcare` | Base paths, medical prices 2 points a year above inflation (Owl's formula). |
| `lower_returns`, `higher_inflation`, `higher_volatility`, `resampled_history` | The scenario's own paths. |
| `social_security_cut` | The scenario's paths and Owl's Social Security amounts for the scenario (swapped from Owl's build of it). |
| `faster_healthcare_costs` | The scenario's paths and Owl's medical factor for the scenario (Medicare premiums, other medical expenses, HSA cap). |
| `tax_cuts_expire_early` | The scenario's paths and the federal tax tables for the earlier expiry year (standard deduction, rates, bracket widths). A state deduction that follows the federal one follows the new tables. |

`longer_life` is out of scope. It adds years past the plan's last year, and the plan has no
shares, income cap or RMD inputs for them. Asking for it writes an `excluded` cell.

In the base cells, each of the three stress figures is also computed on the first quarter of the
paths, as Owl's own simulation does. The three stress scenarios above apply the stress to every
path instead.

A consistency check: `faster_healthcare_costs` builds its medical factor through Owl, and
`stress_healthcare` builds it in the replay. For demo_hsa_early they give the same figures
(`out/smoke/demo_hsa_early/*__faster_healthcare_costs__mc100__V0.json` and
`*__stress_healthcare__mc100__V0.json`: success 0.61 optimized and 0.60 base in both).

## Checks

### (a) Regression: V0 reproduces rules_hsa's R7

With no HSA, rules_hsa's tolerance and its 10-step bisection (`rules.LEGACY`), V0 gives exactly
rules_hsa's R7 results on the 7 original cases, mc100, both plans (14 cells). The seven figures
equal the saved rules_hsa results and a live run of rules_hsa's code. Every per-path array
(success, spending, heirs, first failing year, the three stress results) is bit-identical. This
holds with counters on and off.

- Script: `checks/regress_r7.py` (live rules_hsa dump: `checks/dump_rules_hsa_r7.py`).
- Result: `checks/out/regress_r7.json`, `"ALL_IDENTICAL": true`. Log: `checks/out/regress_r7.log`.

### Counters change no figure

For every variant and both plans, the seven figures, the tie count and every per-path array
(success, tie, spending, heirs, first failing year, worst spending ratio, the three stress
results) were compared with counters off and on. Cases: the 9 cases of (b) on mc100, base
scenario, plus the two HSA cases under social_security_cut, faster_healthcare_costs,
tax_cuts_expire_early and stress_early. All 187 cells are identical
(`checks/counters_identity.py`, result `checks/out/counters_identity.json`: `{"cells": 187,
"identical": 187}`).

### (b) Mean path: V0 reproduces Owl's plan

On Owl's own mean path, V0 with the primary settings should give back Owl's plan. 9 cases, both
plans, 18 cells (`checks/mean_path.py`, result `checks/out/mean_path.json`):

- The need is funded in every year in all 18 cells.
- Conversions match Owl's to $0.02 a year in 17 of 18 cells. The worst is demo_hsa_medicare,
  optimized plan: $14.93 in one year, and $551,524.57 in total against Owl's $551,581.78 (a
  difference of $57.21).
- Heirs are within 0.533% of Owl's plan in every cell (worst: demo_ns58, optimized).
- The HSA cap equals Owl's own cap (the right-hand side of its HSA row) in every year compared,
  to the cent: largest difference 0.0 in all four HSA cells (35, 35, 22 and 26 years compared;
  later years of demo_hsa_medicare optimized have an empty HSA, so no cap is computed there).
- Owl's HSA withdrawals are reproduced within $0.02 a year.

The two larger gaps were traced with one-off probes (not saved). Both start in Owl's own
fixed-point loop, not in the rule:

- demo_hsa_medicare, optimized. In a few middle years Owl's loop counts slightly more Social
  Security as taxable than the exact worksheet gives at Owl's own decisions. The replay pays a
  little less tax, deposits the saving to taxable, and the extra interest later pushes income just
  over Owl's income line. The income cap then trims the conversion by a few dollars a year.
- demo_hsa_early, base plan. The largest yearly gap in the pre-tax withdrawal is $6,016.68
  (`withdrawal_max_abs_year_err`), and heirs differ by -0.348%. It starts in year 4 where Owl's
  capital-gains loop and the replay disagree on a small amount of gains income. Plain demo shows
  the same effect with the opposite sign.

Changing the rule to absorb these would break the exact regression in (a), so the rule was left
as it is.

The same check on one draw of each single spec of the broad case set (BU-1_r0, BU-2_r0, BU-3_r0,
BU-5_r0, IV-4_r0; all five have an HSA and other medical expenses). 10 cells, result
`checks/out/mean_path_personas.json`:

- The need is funded in every year in all 10 cells.
- Conversions match Owl's to $0.0109 a year or better.
- Heirs are within 0.109% of Owl's plan (worst: BU-3_r0, optimized).
- The HSA cap equals Owl's in every year compared (largest difference 0.0).
- BU-3_r0 has the largest yearly withdrawal gaps (up to $2,169.39 pre-tax in the optimized plan),
  but its conversions and heirs still match as above.

### (c) Owl pinned to V0's decisions lands at the need

For the two HSA cases, every conversion and withdrawal V0 made on the mean path (HSA included)
was pinned in Owl. Owl then solved for the largest spending. If the replay's taxes, Medicare
premiums and HSA cap match Owl's, Owl lands at the need ($52,000). Script
`checks/owl_pinned_hsa.py`, result `checks/out/owl_pinned_hsa.json`.

| Case, plan | Owl spending minus need | Heirs, replay against Owl |
|---|---|---|
| demo_hsa_early, optimized | -$21.12 | -0.03% |
| demo_hsa_early, base | -$21.07 | -0.09% |
| demo_hsa_medicare, optimized | -$6.47 | -0.0% |
| demo_hsa_medicare, base (bequest floor at the replay's heirs) | +$23.56 | +0.1% |
| demo (control, no HSA), optimized | -$11.47 | +0.023% |
| demo (control, no HSA), base | -$5.33 | -0.007% |

With a bequest floor of 0, demo_hsa_medicare's base plan gives +$3,494.01 and heirs +21.265%.
This is a known Owl degeneracy on base plans: with no weight on the bequest, Owl can spend an
early surplus as extra tax. The floor removes it.

The cap boundary was tested directly. Only the year's HSA withdrawal was pinned, at the replay's
cap plus or minus $1 and $50, in years 0 and 1, all other decisions free. In both years of both
cases (16 solves), Owl refused +$1 and +$50 and accepted -$1 and -$50 (`cap_boundary_ok_seeded`:
true for both cases). So the replay's cap matches Owl's to within $1.

One caveat about Owl, not the replay. Owl starts its loop with Medicare premiums at 0, so its
first solve caps the HSA at the other medical expenses alone. A pinned HSA withdrawal above that
in a Medicare year makes that first solve infeasible, and Owl stops. The "seeded" runs start
Owl's loop from the replay's own premiums on the mean path (patched in the check's process only);
Owl still recomputes the premiums from its own income after every pass, so the answer is Owl's.
Unseeded, all full-pin runs of the HSA cases are infeasible, and so are all boundary tests in
Medicare years. Before Medicare (demo_hsa_early, years 0 and 1) the unseeded boundary tests give
the same answer as the seeded ones.

### HSA cap on market paths against Owl (an evaluation)

This is not a pass or fail check. For the two HSA cases, mc100, base scenario, both plans, V0
(HSA cap, HSA before Roth), V2 (Roth before HSA) and V3 (no HSA cap) were compared with Owl's own
answer on each path (`truth_cell.py`, Owl as committed). Script `checks/hsa_vs_owl.py`, result
`checks/out/hsa_vs_owl.json`; Owl's answers are in `out/truth/`.

| Case, plan | Owl success | V0 success | Paths only Owl funds | Paths only V0 funds | V0 p10 spending against Owl |
|---|---|---|---|---|---|
| demo_hsa_early, optimized | 0.66 | 0.62 | 4 | 0 | -1.685% |
| demo_hsa_early, base | 0.63 | 0.61 | 2 | 0 | -0.676% |
| demo_hsa_medicare, optimized | 0.99 | 0.99 | 0 | 0 | -2.42% |
| demo_hsa_medicare, base | 0.99 | 0.99 | 0 | 0 | -0.942% |

What it shows:

- On these two cases V0 never funds a path that Owl fails. Where Owl funds a path V0 fails, V0
  falls short by 0.355% to 0.919% of the need (`owl_only_rule_margin_pct`). There are no ties.
- On these two cases V2 and V3 give the same success and p10 as V0. The HSA is small next to the
  need, so the cap and the order rarely decide whether a path is funded.
- The order does decide what is left in the HSA when a path fails. On failing paths of
  demo_hsa_early the median HSA left is $0 under V0 and $11,846.52 (optimized) or $16,048.56
  (base) under V2 (`stranded_hsa_on_failing_paths_median`).
- The cap is active a lot. In demo_hsa_early, optimized, V0's cap clipped the HSA share in 302
  path-years on 32 paths, and blocked top-up money in 413 path-years on 69 paths.
- V3 is not a valid rule: it pays non-medical costs from the HSA, which Owl does not allow. It is
  kept only to measure what the cap costs.

`plan_edge_hsa` in demo_hsa_medicare, optimized (179 path-years) means the plan's HSA is empty in
its last years while the path still holds HSA money; the plan draws nothing there, so the money is
left to heirs. Its dollar figure is the sum of those balances over path-years, not money lost.

### (d) Timing

V0 on demo, one cell (all seven figures: the main replay with its bisection, and the three
stress replays), median of 3 runs, one process. Result `checks/out/timing_v0_demo.json`.

| Paths | Optimized, counters on | Optimized, counters off | Base, counters on | Base, counters off |
|---|---|---|---|---|
| 100 | 1.68 s | 1.55 s | 1.71 s | 1.70 s |
| 1,000 | 3.16 s | 3.05 s | 3.24 s | 3.04 s |

rules_hsa's settings take 0.96 s and 1.88 s for the optimized plan (same file). The extra time is
the 20-step bisection and the finer cash fill. Counters add up to 0.2 s a cell.

Setting up a case (Owl's two plan solves) is not in these times. It happens once per case and is
then read from the cache.

For comparison, Owl's per-path answer for one cell (100 paths, all seven figures) took 25 s to
40 s (`wall_s` in `out/truth/demo_hsa_early/*.json` and `out/truth/demo_hsa_medicare/*.json`).

### Case loading

`checks/loader_cases.py`, result `checks/out/loader_cases.json`:

- All 63 ids in `../cases/manifest.json` were classified: 52 run, 9 are `owl_failed` (the 8
  SR-4 draws and demo_ns64), 1 is `unsupported` (demo_aca12) and 1 is `excluded`
  (working_bypass). These are the manifest's own statuses.
- All 40 broad record cases that run have an HSA, so the HSA cap matters across the broad run.
- Two ids of married specs (BR-7_r0, SR-1_r3) and three vcases couples (modest_couple,
  tests_couple, age_gap_couple) were refused as `excluded`, before any solve.
- One draw of each single spec (BU-1_r0, BU-2_r0, BU-3_r0, BU-5_r0, IV-4_r0) ran a full cell,
  both plans, base scenario, mc100, V0: 10 of 10 cells `ok`, with counters and per-path arrays.

## How to run a cell

```
flock <scratch>/perf/cpu.lock <scratch>/integrate/.venv/bin/python run_cell.py <case_id> <plan> <scenario> <bank> <variant>
```

- `plan`: optimized, base, a comma list or `all`.
- `scenario`: one of the 11 above, a comma list or `all`.
- `bank`: `mc100`, `s2002x200`, `s1001x1000` or `s<SEED>x<N>`.
- `variant`: V0 to V5, a comma list or `all`.
- Flags: `--legacy`, `--no-counters`, `--no-cache`, `--out-dir DIR` (default `out/cells`),
  `--stdout`.

Each cell is written to `<out>/<case>/<plan>__<scenario>__<bank>__<variant>.json` (with
`__legacy` added under `--legacy`; schema
`broad-replay-cell-1`). It holds the status, the seven figures, ties, the counters of the main and
stress replays, the per-path arrays and the plan's own facts (`plan_info`: conversions, heirs,
years where the plan's balance is 0). Stdout gets one summary line per cell.

`truth_cell.py <case_id> <plan> <scenario> <bank>` writes Owl's per-path answer for the same cell
to `out/truth/<case>/<plan>__<scenario>__<bank>__owl-today.json`.

ANALYST_AGENT_ENGINES must be `owl`. Heavy runs hold the CPU lock.

## Limits

- `../cases/load.py` refuses to build a case when the year is not 2026, because the case set's
  birth years were fixed for plans that start in 2026. From 2027 the broad cases need a rebuild.
- `longer_life` is not supported (see Scenarios).
- Couples are not supported. The case set left out 12 married specs (`married_specs_excluded` in
  `../cases/manifest.json`, 8 draws each). Couples in vcases are refused by the loader.
- The pinned Owl check needs the seeding described in (c). This only affects the check.
