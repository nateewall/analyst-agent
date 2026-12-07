# Verification of the "rules" scoping report (proportional decision rules for the replay)

All paths below are under `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/`. I wrote my scripts in `verify_rules/` and my outputs in `verify_rules/out/`. I did not modify any repository file or any file in `rules/`. Every CPU-heavy command ran under `flock perf/cpu.lock`.

## Verdict

**The report's numbers are right.**
- Every figure I re-derived matches the saved outputs exactly.
- The re-run replays and the re-run Owl ground truth are bit-identical to the saved ones.
- I found no look-ahead in the rules, no year-indexing error, no nominal/real mix-up and no departure from Owl's tax arithmetic, beyond two within-year conventions noted below.
- The 2% band holds out of sample, on 6 new cells.

**Three of its conclusions are wrong or overstated:**
1. **Speed of the recommended setup (R7 + 2% band).** I timed it end to end on demo: 3.4 to 4.4 s at 100 paths and 15 to 17 s at 1,000. The report estimated "R7 about 1 s, plus about 1 s for the band" and "about 10 s more at 1,000".
   - "33 times faster" and "more than 100 times faster" are true only of the rule alone.
   - R7 + band is about 7 to 9 times faster than Owl's 32 s at 100 paths, and about 12 to 23 times faster at 1,000.
2. **"Median heirs is the one figure nothing cheap fixes" is wrong.** Re-solve a window of plus or minus 5 ranks around the median of the rule's heirs (10 maxBequest solves per plan). Median heirs then matches Owl to within 0.36% in all 22 in-sample cells, and exactly in all 10 out-of-sample cells.
3. **The tail analysis chose the wrong sets.** It was not the rankings that disagree.
   - **p10:** a window of plus or minus 3 ranks around the p10 rank (6 solves) gives Owl's p10 exactly in all 40 cells. The bottom-12% tail (12 to 22 solves) leaves a mean of -0.10% and a worst of -1.03%.
   - **p90 heirs:** the "top 10%" set leaves out the rank that `np.quantile(.., 0.9)` mostly reads. Adding two ranks takes the p90 heirs error from a median of -3.7% to 0.00%.
   - **Ranking:** the rule's top-10% heirs set overlaps Owl's by 95 to 100%, contrary to the report's explanation.

## CONFIRMED

### 1. Audit of the scripts

**Ground truth (`rules/truth.py`)**
- It calls `OwlCore.simulate` unchanged and only records `core._many` batches on the instance.
- My own re-run of demo on mc100 (`verify_rules/vtruth.py`, my own setup in `vsetup.py`) is bit-identical on all 12 per-path arrays: max absolute difference 0.0.
- The npz arrays reproduce every saved json figure exactly, in all 28 cells (worst relative difference 0.0; `agg_check.py`). They are recomputed the way `core.simulate` defines them: success at 1e-6, median shortfall over failing paths, `quantile(.., 0.1)`, median heirs, and stress = base rate on the first k paths minus the shocked rate.

**No look-ahead in the rules or the re-solve sets.** Each rule reads only:
- start-of-year balances;
- gamma_n, the cumulative product of inflation through year n-1;
- s = gamma_n / gammaBar_n;
- the MAGI from year n-2;
- the RMD on start-of-year b1;
- Owl's mean-path arrays (`x_in`, `w_ijn`, `b_ijn`, `G_n + e_n`), which are the same on every path.

The `band`, `tails` and `stress band` sets in `hybrid.py` are chosen from the rule's own replay. Owl's answers are only substituted on them.

**Units and indexing**
- `maxRothConversion` is scaled by units ("k"), so it is $100k. Owl applies it as a fixed nominal bound on `x` (`plan.py`, `setRange(x, 0, rhsopt)`), so the nominal `xmax` is correct.
- The need is need0 * gamma_n * xi_n / xi_0, which is Owl's `g_n`.
- IRMAA uses the MAGI from n-2, with zeros for n < 2. Owl's `prevMAGI` defaults to zeros, and none of the cases set `previousMAGIs`.
- No case sets `spendingSlack` (`probe_opts.py`), so Owl's maxSpending success means the same as the replay's "funds the profile every year".
- The healthcare shock: the replay uses med_excess * 1.02^n and Owl uses (1 + 0 + 0.02)^n. These are identical because the base excess is 0.
- Other income: Owl's `other_inc_in` is read as nominal from the time lists and is not re-indexed per path, so holding it fixed is correct.

**Timings**
- `timing.py` and the evaluations ran under the lock, with imports and paths excluded.
- My re-timing of all seven figures on demo, median of 3, in seconds:

  | rule | 100 paths | 1,000 paths |
  |---|---|---|
  | R0 | 0.33 to 0.39 | 0.76 |
  | R1 | 0.54 to 0.58 | 1.07 to 1.17 |
  | R7 | 0.89 to 1.00 | 1.74 to 1.80 |

  The report has 0.40/0.44, 0.63/0.61 and 0.99/1.00 at 100 paths, and 1.0/0.8, 1.2/1.3 and 1.8/1.8 at 1,000.
- Owl on demo mc100 took 33.9 and 34.6 s, against the report's 32.2 and 32.2 (`verify_rules/out/truth.log`).
- Owl's per-path cost in the saved batches is 0.077 to 0.141 s on 4 threads (report: 0.08 to 0.14).

### 2. Re-run and re-aggregation

**Re-run.** R0, R1 and R7 on demo, late_claim_62_70 and torpedo_single, both banks and both plans (18 rule x cell runs, `veval.py ... rules`):
- the figures match `eval_<case>.json` with a max absolute difference of 0.0;
- the Owl-only and rule-only counts are identical.

Evidence: `verify_rules/out/veval_rules_*.json`, `eval_subset.log`.

**Independent re-aggregation (`agg_check.py`).** Every row of the section 3.1 summary is reproduced for all 9 rules, including R7: -1.14 / 1.21 / 4.0; 50 / 1; 1.00 / 3.0; -0.73 / -1.64; -3.5 (-24.4 to +1.4); +0.31; 1.71 / 16. The following also match:
- the gain table (section 3.3);
- every row of the section 4 hybrid table: for R7 + band, 3.9 per 100 and 11 at most; success 0.04 / 1.0; tails p10 -0.10 / -1.03;
- the stress band table: 0.00 in all 84 cells;
- the gain-with-band table;
- the band-width counts (section 3.6).

**Mean-path and pinned checks** (re-aggregated from the json files):
- R0, R0n, R1 and R7 reproduce Owl's conversions to the dollar in all 14 plans.
- Heirs are within +0.53%. That is demo_ns58 optimized; the report says "+0.5%".
- 118 of 126 pinned cells fall within -$21..0 of the need and 0.53% of Owl's bequest.
- The late_claim base numbers ($196.4k replay, $196.6k Owl pinned, $171.6k Owl's plan) are as reported.

**The 8 pinned exceptions are an LP degeneracy, as claimed.** `vpinned_floor.py` solves the same full pinning with a bequest floor at the replay's heirs x 0.998:
- widow72 base: Owl reaches the need to within +$3.0 to +3.4, with a bequest of $435.2k against the replay's $436.1k;
- modest base: within -$6.6 to -6.9, with $73.9k against $74.0k.

The decisions are the same, so the replay's heirs are attainable in Owl. Evidence: `verify_rules/out/vpinned_floor.json`.

**R0 reproduces the earlier prototype** (`perf/speed_verified.md`, GROUP replay):
- demo s2002 optimized: 0.645 against Owl's 0.675; base 0.635 against 0.635;
- heirs -21.6% and -19.8%;
- p10 -3.06% and -2.38%;
- base healthcare 0.20 against 0.04;
- shortfall 10.99% against 8.38%.

### 3. New cells and banks: the 2% band holds out of sample

**Cells run.** I ran Owl ground truth myself (`vtruth.py`) on:
- demo, seed 7331 x 200;
- demo_CA (state tax, CA), mc100 and seed 7331 x 200;
- torpedo_maxspend, mc100 (a maxSpending case, target $64,980);
- late_claim_62_70, seed 7331 x 200;
- modest_single, seed 7331 x 200.

That is 6 new cells, 12 plans and 2,200 path evaluations per rule (`veval.py ... verify`).

**Results.** "Success err" is the rule's success minus Owl's, in points.

| | Owl-only / rule-only | worst Owl-only margin | success err: signed mean, max abs | + 2% band: success and gain | gain err, rule alone: mean abs, max | stress err: rule alone (mean abs, max), + band | p10 err: rule, + tail | median heirs err, rule (median) |
|---|---|---|---|---|---|---|---|---|
| R0 | 29 / 0 | -1.27% | -1.25, 4.5 | exact | 1.00, 3.5 | 1.83, 8 / 0.06, max 2 | -2.19%, -0.92% | -7.6% |
| R1 | 26 / 0 | -1.07% | -1.12, 4.5 | exact | 0.92, 4.5 | 1.67, 8 / 0.00 | -0.55%, -0.03% | -3.5% |
| R7 | 25 / 0 | -1.07% | -1.04, 4.5 | exact | 0.75, 4.5 | 1.50, 8 / 0.00 | -0.55%, -0.02% | -3.7% |

- The 2% band caught every Owl-only path in all 12 plans and every stress set. It re-solved 4.3 paths per 100 on average for R7, 7.0 at most.
- At 1% it would miss 2 of R7's 25 Owl-only paths. The in-sample finding (1% misses some, 2% none) holds.
- **The band is essential when the gain is shown.** Example: late_claim on seed 7331. Owl's gain is +6.5 points; R7 alone shows +2.0; with the band it shows +6.5.

Evidence: `verify_rules/out/veval_verify_*.json`, `rest.log`.

**The tax arithmetic holds off the mean path, including CA state tax and IRMAA.** `vpinned.py` and `vpinned2.py` pin Owl to R7's decisions on 24 real paths of demo_CA (seed 7331) and widow72_FL (seed 2002), spread from the lowest to the highest heirs.
- Without a bequest floor, Owl's first-year spending is within -$15..0 of the need, except:
  - widow72 base: +$17 to +$140, the degeneracy again;
  - one path at -$58.8, which is 0.1% of the need and the tolerance tie.
- Without the floor the heirs gaps are up to +7%. With the floor at the replay's heirs (8 paths), Owl reaches the need to within -$11..+5 and the bequest is within 0.2%.

Evidence: `vpinned_R7_*.json`, `vpinned2_*.json`.

## CORRECTIONS

### 1. Speed of the recommended configuration

The report says that at 100 paths R7 takes 1.0 s, the band adds an estimated 1 s, and R7 is "33 times faster"; and that at 1,000 paths the band adds about 10 s and R7 is "more than 100 times faster".

I measured the whole pipeline (`vtime.py`, demo, Owl's thread pool as committed):
1. R7's seven figures;
2. Owl maxSpending on the band;
3. maxBequest on the band paths Owl funds;
4. for each of the three stresses: the shocked band (bisection, then Owl maxSpending), with the healthcare template built as `core._stress` builds it.

| plan, paths | total | rule | band (Owl) | stress band (Owl) | band paths / bequest solves / shocked paths |
|---|---|---|---|---|---|
| optimized, 100 | 3.42 s | 0.86 | 0.33 | 2.23 | 1 / 0 / 2 |
| base, 100 | 4.44 s | 0.88 | 0.54 | 3.02 | 1 / 0 / 6 |
| optimized, 1,000 | 17.17 s | 1.67 | 7.95 | 7.55 | 32 / 19 / 22 |
| base, 1,000 | 15.07 s | 1.58 | 6.00 | 7.49 | 31 / 7 / 35 |

- **Why the estimate was low.** The estimate used Owl's throughput per path in large batches. A small batch is bounded by latency instead:

  | solves in the batch | wall time |
  |---|---|
  | 1 | 0.42 s |
  | 4 | 0.73 s |
  | 12 | 1.77 s |

  The band needs up to 5 sequential batches, plus a template build for the healthcare stress.
- **Speed-up against Owl:**
  - 100 paths: about 7 to 9 times, against Owl's 32 to 35 s.
  - 1,000 paths: about 12 to 23 times, against Owl's extrapolated 208 to 343 s.

  The 33 and more-than-100 figures describe the rule alone, not the recommended setup.
- **Smaller points.**
  - The extrapolation from the 200-path runs gives 3.3 to 5.7 minutes, not "3.5 to 6".
  - The "bottom 12%" tail is 22/200 = 11% on the 200-path banks.

### 2. Median heirs can be fixed cheaply

The report says median heirs is "the one figure nothing cheap fixes", and its failure mode 2 says "no small re-solve set fixes this".

**Test (`vmed.py`, `vmed2.py`, R7).** On top of the 2% band, I substituted Owl's heirs on a window of plus or minus k ranks around the median rank. The ranks are of the rule's heirs, with band paths already replaced by Owl's answers, so no Owl answer outside the band is used to pick the window.

| | cells | k = 3 (6 solves): median, mean abs, worst | k = 5 (10 solves): mean abs, worst | band only: median, worst abs |
|---|---|---|---|---|
| in sample (Owl median at least $20k) | 22 | 0.00, 0.45%, 4.92% | 0.02%, 0.36% | -3.5%, 24.4% |
| out of sample | 10 | worst 0.11% | 0.00% in every cell | -3.7%, 9.4% |

Evidence: `verify_rules/out/vmed.json`, `vmed2_28.json`, `vmed2_12.json`.

**Why it works.** The rule ranks paths almost exactly as Owl does (NEW 2). Only the level is biased, about 4% low, so a narrow window around the quantile's rank removes the bias.

### 3. The tails were the wrong re-solve sets for p10 and p90; the rankings agree

**p10 (`vp10win.py`, R7, on top of the band).** The sets compared are a window of plus or minus 3 ranks around rank 0.1(n-1) (6 maxSpending solves) and the report's bottom ceil(10%)+2.

| | cells | ±3 window | ±5 window | bottom ceil(10%)+2 (12 or 22 solves) |
|---|---|---|---|---|
| in sample | 28 | 0.00% in every cell | 0.00% in every cell | mean -0.10%, worst -1.03% |
| out of sample | 12 | 0.00% in every cell | 0.00% in every cell | mean -0.02%, worst -0.13% |

The report's account, that the bottom tail "only works when the rule is already close", explains why a wide tail fails. It is not a reason to expect every cheap set to fail.

**p90 heirs (`vp90.py`).** `np.quantile(h, 0.9)` on 100 paths is 0.9 x sorted[89] + 0.1 x sorted[90]. The rule's top-10 set covers ranks 90 to 99 only. The rank that carries 90% of the weight is never substituted.
- With the top ceil(10%)+2: the p90 heirs error is a median of 0.00% and a worst of 1.27%, over 28 cells.
- With the report's top 10%: a median of -3.74% and a worst of 10.15%. These are its own numbers, reproduced.

The report's explanation, "the rule's ranking by heirs differs from Owl's", is not supported. Its own bottom tail already adds 2 ranks for this reason; the top tail does not.

**Rank agreement (`vtails.py`).** For R7 and R1 on 8 cells, including 2 out of sample:

| measure | range |
|---|---|
| rule's bottom 10% by sustainable spending (full 16-step bisection), overlap with Owl's bottom 10% | 90 to 100% |
| top 10% by heirs, overlap | 95 to 100% |
| Spearman correlation of sustainable spending | 0.999 to 1.000 |
| top-10% heirs overlap over all 28 R7 cells | mean 99.8%, minimum 95% |

### 4. Shortfall severity can also be fixed cheaply

The report says that fixing shortfall severity "needs Owl's answers on the failing paths near the median shortfall, and a band at the need does not reach them". It identified the set but did not test it.

**Test.** A window of plus or minus 3 ranks around the median rank of the failing paths (6 maxSpending solves), on top of the band.

| | cells | ±3 window: mean, worst abs | band only: mean |
|---|---|---|---|
| in sample | 28 | +0.07 points, 0.53 | +0.70 |
| out of sample | 12 | +0.04, 0.36 | +0.51 |

Evidence: `vmed2_*.json`.

**Implication for the menu.** Take R7 + the 2% band + a p10 window (±3) + a median-heirs window (±5) + a shortfall window (±3).
- That is about 4 + 6 + 10 + 6 = 26 Owl solves per plan at 100 paths. Only the band grows with N: about 40 + 22 at 1,000 paths.
- All seven figures then match Owl: success, the gain and the stress risks exactly; p10 exactly; median heirs within 0.36%; shortfall within 0.53 points; over 40 cells.
- I did not time this end to end. The windows need one or two more sequential Owl batches. From the measured latency, that is about +1.5 to 3.5 s at 100 paths. This is an estimate.

## NEW findings

1. **Out-of-sample confirmation** (section 3 above). The case is a maxSpending case (torpedo_maxspend), a CA state-tax case (demo_CA) and a fresh seed (7331). R7 has 0 rule-only paths and its Owl-only margins are no worse than -1.07%. The 2% band leaves zero error on success, the gain and the stresses.
2. **The rule ranks paths like Owl** (CORRECTION 3). For the user's "formally evaluate the top and bottom 10%" use, this is the useful property:
   - the paths the rule names as the worst and best 10% are almost exactly Owl's;
   - so an advisor-chosen tail re-solve with Owl evaluates the right paths;
   - a shock treatment re-solved on those paths gives Owl's answers on Owl's own tails.
3. **The replay refuses ACA cases.** `demo_aca12` (age 58, ACA premium of $12k) stops on `assert p.slcsp_annual == 0` (`vaca.py`). `replay_base.params_from_plan` also refuses:
   - wages and contributions;
   - pensions and SPIAs;
   - big-ticket items;
   - QCDs;
   - net investment income;
   - a per-year gain fraction (basis tracking);
   - negative other income.

   Section 9 lists only couples as a blocker. A pre-65 client with ACA, like the demo person at 58, is blocked today.
4. **Year-0 capital-gain fraction.** `cgr = max(0, roll(stock, 1) - mu)` gives year 0 the path's last-year S&P return. This is Owl's own convention (`plan.py` line 6089: "n=0 -> tau_kn[0,-1]"), so it is no bias against the ground truth. A deployed rule could not know it, though, and it affects only year 0's tax on taxable withdrawals. The report discloses the within-year interest but not this.
5. **The replay's 1e-3 tolerance hides real 0.1% shortfalls.** On widow72 base (seed 2002, path 172), Owl pinned to R7's own decisions is $58.8 (0.1%) short of the need, while the replay counts the path as funded. This supports the report's failure mode 6: tighten the test to about 2e-5.

## What I could not check

- **Couples.** No couple case was run; the replay asserts a single person.
- **ACA cases.** The replay refuses them.
- **Rules not re-run.** I re-ran only R0, R1 and R7. R0n and R2 to R6 are checked only by re-aggregating the saved json, and their mean-path conversion claims for R3 and R4 (for example $86k of $190k) are not re-run.
- **Late_claim base.** The claim that Owl's base plan is suboptimal ($171.6k against $196.6k with R2's decisions pinned) is checked only against the saved json. Owl's pinned solve there is "oscillatory", so it carries Owl's loop noise.
- **Timing coverage.** The end-to-end hybrid timing covers demo only, and the extended menu (the rank windows) was not timed. Owl at 1,000 paths was not run; it remains an extrapolation.
- **The tolerance-tie path.** The rule-only path on demo_ns58 optimized, mc100, was not re-examined individually.

## Scripts and outputs (`verify_rules/`)

**Setup and ground truth**
- `vsetup.py`: my own setup, using the same product calls as `engines/owl/__init__.py`.
- `vtruth.py`, `run_truth.sh`: `core.simulate` ground truth for the new cells.

**Re-checking the report**
- `agg_check.py`: re-aggregates the saved json and npz files.
- `veval.py`, `run_eval_subset.sh`: rules against the truth, with my own band and tail code.

**Pinned checks**
- `vpinned.py`, `vpinned2.py`, `vpinned_floor.py`.

**Re-solve sets**
- `vtails.py`, `vp90.py`, `vmed.py`, `vmed2.py`, `vp10win.py`.

**Other**
- `vtime.py`: timing.
- `vaca.py`: the ACA case.
- `probe_opts.py`: case options.

**Outputs and logs (`out/`)**
- `truth_*`, `veval_*`, `vpinned*`, `vmed*`, `vp10win_*`, `vp90.json`, `vtails.json`, `vtime_demo.json`;
- logs: `truth.log`, `eval_subset.log`, `rest.log`, `p2.log`.
