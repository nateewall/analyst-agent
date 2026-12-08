# Replay simulator: scope

Scope for a fast replay simulator: proportional decision rules on every path, with full Owl re-solves near the need, at the tails, and on shocks an advisor picks. Single-person retirees first. Couples are listed as later work.

Every number is either measured, with its output file cited, or labelled "estimate". All file paths are relative to the scratchpad, `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/`. Times are engine time on the shared 4-core machine, with imports excluded. Each timing ran alone under the CPU lock.

`file:line` citations into `src/` are to the code at commit 7220b7c, before the MVP1 changes; the code has moved since.

Abbreviations used below:
- **"safe set"**: the speed patch from `docs/owl-coverage/README.md`. It adds a warm start within each solve, `relTol` 1e-3 and a 4-process pool, and keeps damping at 0.3. The README measures a whole Owl run at 11.8 s with it, against 63.5-65 s today.
- **"today's Owl"**: Owl as committed, on the adapter's 4-thread pool.
- **"run"**: one analysis. It simulates two plans: the base plan as it stands and the optimized plan.

## In short

- **What to build.** A vectorized replay applies a proportional rule, R7, on every path. Owl then re-solves only the few paths where its hindsight re-plan would change a reported figure. A panel then re-solves the worst and best 10% of paths and prices what holding the rule costs there. Advisor shocks run the same steps under a chosen scenario.
- **Speed, measured end to end on the demo (both plans; `scope/out/e2e_*.json`):**

  | | first answer (rule) | checked figures | plus the top and bottom 10% |
  |---|---|---|---|
  | 100 paths, safe set | 2.0 s | 4.1 s | 6.2 s |
  | 100 paths, today's Owl | 2.2 s | 11.7 s | 18.0 s |
  | 1,000 paths, safe set | 3.8 s | 9.4 s | 22.2 s |
  | 1,000 paths, today's Owl | 4.0 s | 36.5 s | 104.8 s |

  The baselines are about 64 s for a whole Owl run today and 11.8 s with the safe set, both at 100 paths (README). At 1,000 paths a whole Owl run is an estimated 7 to 11 minutes today.
- **Accuracy.**
  - The checked figures equal Owl's own figures in every measured cell for:
    - probability of success;
    - the optimized-minus-base gain;
    - p10 sustainable spending;
    - all three stress risks.
  - The one exception is a tolerance tie on a path 0.04% short of the need.
  - Median heirs is within 0.36%, and exact in all but one cell.
  - Shortfall severity is within 0.8 points.
  - This holds on 9 cases, 3 path banks with Owl truth, 2 advisor shocks and 2 Owl configurations (sections 2.4 and 4). The shock cells were checked against the safe set's Owl, which itself differs from today's Owl by up to 1 point of success (section 4).
- **The rule alone is not enough for the gain.** R7 alone understates success by 1.1 points on average and 4.5 at worst. The gain can then shrink from Owl's +4.0 points to +1.0. The re-solve near the need fixes this for about 4 extra Owl solves per 100 paths.
- **The top and bottom 10% (your "formal cost and risk").**
  - The rule ranks paths almost exactly as Owl does, so it picks the right tail paths.
  - In the worst 10%, hindsight re-planning recovers 0.3 to 1.3% of the need and rescues no path. The tail risk is real under any withdrawal plan.
  - In the best 10%, hindsight finds 0.7 to 1.7% of the need in extra spending. For optimized plans it also finds 7 to 9% more for heirs.
  - Two caveats. The spending figures come from a coarse 10-step bisection. It overstates the best-10% figure by about 0.1 to 0.2 points and the worst-10% figure by about 0.05 (section 3.1). Also, the worst-10% figures rest on the rule's replay of failing paths, which has not yet been checked against Owl (section 2.3).
- **Effort (estimate).**
  - About 13 to 20 working days (2.5 to 4 weeks) to ship for single retirees within today's replay coverage. Plans the replay cannot represent fall back to full Owl.
  - About 5.5 to 8 days (1 to 1.5 weeks) more for full single-person parity.
  - About 6 to 9 days (1 to 2 weeks) more for couples.

## 1. What is proposed, and what the figures would mean

**Today.** Each of the 100 paths is a full Owl solve of the whole plan.
- Optimized plan: the first year's conversions are pinned. Every later decision is re-planned knowing the whole path.
- Base plan: zero conversions are pinned in every year. Withdrawals are re-planned knowing the whole path.
- maxSpending on each path gives success and sustainable spending.
- maxBequest at the need, on funded paths, gives heirs.
- 3 stress tests run on the first 25 paths.
- That is about 235 solves per plan, 31 s per plan, and 63.5-65 s per run (README; `perf/speed_verified.md`, GROUP replay).
- The figures mean: "commit to the first year, then re-plan the rest of each path with perfect hindsight".

**Proposed.** Each run happens in four steps:
1. **Rule on every path.** A vectorized replay applies R7 on every path, every year, using only what is known at the start of that year (section 2). It gives all seven figures for both plans. This is the first answer: 2.0-2.2 s at 100 paths.
2. **Owl check.** Owl re-solves, exactly as today, three kinds of path:
   - the paths where the rule falls short of the need by less than 2% (the "band");
   - the same band on each stress test;
   - a few paths around the ranks that p10 spending, median heirs and median shortfall read.

   That is 53 solves per run at 100 paths, against about 470 today. Their answers replace the rule's answers on those paths, which gives the checked figures: 4.1 s with the safe set, 11.7 s with today's Owl.
3. **Tail check.** Owl re-solves the worst and best 10% of paths and reports the cost and risk of holding the rule there. That is 54 solves at 100 paths, ready at 6.2 s or 18.0 s.
4. **Advisor shocks.** Steps 1 to 3 run under a scenario the advisor picks (section 4).

**What each set of figures means.**

| set | meaning | when it is ready (100 paths, safe set) | agreement with today's figures |
|---|---|---|---|
| rule figures | What a client gets who follows the stated rule each year, with no hindsight | 2.0 s | Success 1.1 points low on average (4.5 at worst); gain off by up to 4.5 points; p10 0.6-0.7% low; median heirs about 3.5% low |
| checked figures | The rule on every path. Wherever Owl's hindsight re-plan would change a reported figure, Owl's answer is used. | 4.1 s | Equal to today's figures on success, gain, p10, median heirs and the three risks; shortfall within 0.8 points |
| tail panel | On the worst and best 10% of paths: the rule against Owl's hindsight re-plan | 6.2 s | Each number is Owl's own answer on those paths |

**Today's meaning is kept by the checked figures. The stated rule's meaning is in the rule figures and the tail panel.** The owner decides which one is the headline (section 9). The recommendation is checked figures as the headline, for two reasons:
- The gain, the number the advisor compares strategies by, is unreliable from the rule alone.
- Checked figures keep today's tests and claims valid.

The rule figures can be shown beside them as "if the client follows this rule", and the tail panel prices the difference at the margins.

## 2. The decision rule

### 2.1 Which rule

**Recommended: R7.** It uses Owl's balance shares, with the pre-tax outflow capped at the ordinary income Owl's plan has in that year.

**Fallback: R1.** It uses plain balance shares. It is simpler and about 40% faster, and matches R7 on success and p10. Its median heirs error is twice R7's.

Seven other rules were tested and rejected (section 2.5).

### 2.2 R7, defined

R7 is built from Owl's one solve of the plan at mean rates, its "mean path". On each path, the rule decides year n only from what is known at the start of year n:
- the start-of-year balances b = (b0 taxable, b1 tax-deferred, b2 Roth, b3 HSA);
- the price index gamma_n, which is realized inflation through year n-1;
- the MAGI from year n-2, for IRMAA;
- the plan's year-n values from the mean path.

The year's tax is settled within the year, as in Owl's cash-flow row. So it includes that year's interest on the taxable account.

From Owl's mean path, per year n:
- xBar_n: the conversion;
- wBar_jn: the withdrawal from account j;
- bBar_jn: the start-of-year balance;
- OBar_n = G_n + e_n: ordinary income before the deduction.

Derived quantities:
- s_n = gamma_n / gammaBar_n: the path's price level over the plan's.
- Need_n = need0 x gamma_n x xi_n / xi_0, where xi is the spending profile.
- RMD = rho_n x b1.
- xmax: the plan's maxRothConversion in nominal dollars, or 0 for a plan with no conversions.
- Shares, clipped to [0, 1]: fx_n = xBar_n / bBar1_n and fw_jn = wBar_jn / bBar_jn. A share is 1 where Owl draws an account it shows as empty.

Each year, on each path:
1. **Proportional decisions (this is R1).**
   - Conversion x = min(fx_n x b1, xmax).
   - Withdrawals w_j = fw_jn x b_j, with RMD <= w1 <= b1 - x.
2. **Income cap (R7's addition).** Solve for P1, the pre-tax outflow (w1 + x) at which ordinary income reaches OBar_n x s_n, given the other withdrawals. Let over = max(0, w1 + x - max(P1, RMD)). Cut the conversion first, then the pre-tax withdrawal, never below the RMD.
3. **Fallback.** If cash after tax is below Need_n, draw the smallest extra amount that closes the gap, to within $0.50. It comes from taxable, then tax-deferred, then HSA, then Roth, each up to its balance. Roth is last by the owner's choice.
   - **HSA cap.** The HSA draw must be capped at the year's remaining medical room: Medicare premiums plus qualified medical expenses, minus what the shares already took from the HSA. Owl caps HSA withdrawals this way (`plan.py` `_add_hsa_medical_cap`), and before Medicare the cap is zero unless medical expenses are set. Anything above the room comes from Roth. The prototype does not apply the cap yet (section 7, item 11).
   - **Why HSA before Roth costs nothing in tax.** Both withdrawals are tax-free, but heirs pay ordinary income tax on an inherited HSA and none on a Roth. Spending the HSA first leaves heirs more, which is also how Owl values the two.
   - **Measured effect so far: none.** The order was swapped in `replay_scope/rules_hsa/` and R7 re-run on all 28 in-sample cells (`rules_hsa/compare.py`): every figure is unchanged. None of the 7 test cases holds an HSA, so the fallback never had HSA money to draw (`rules_hsa/probe.py`). The validation matrix needs a case with an HSA (section 8).
4. **Surplus.** Cash after tax above the need goes to taxable. The deposit solves d = cash(d) - Need_n in 3 fixed-point steps, because the deposit earns the year's interest.
5. **Failure.** A path fails in the first year spending falls below Need_n x (1 - 1e-3).

**What the cap guarantees, and what it does not.** After step 2, ordinary income is at most max(cap, income with the pre-tax withdrawal at exactly the RMD and no conversion). The RMD is never cut. If the RMD alone exceeds the cap, conversions are zero and the withdrawal is exactly the RMD, which is the lowest income any RMD-compliant decision can have. The cap does not hold in two cases:
- **The RMD alone exceeds the cap.** On paths where the pre-tax balance has grown faster than the plan in real terms, the RMD alone exceeds the cap. This happened in 3.6-13.4% of RMD years, by a median of 17-45% of the cap.
- **The fallback draws pre-tax money to meet spending (step 3).** This happened in about 3-15% of path-years.

Source: `replay_scope/rules_hsa/probe_rmd.py`, mc100, all 7 cases, both plans. It found no violation of the guarantee itself.

**Why the cap.** Under R1, the conversion and the pre-tax withdrawal grow with the pre-tax balance. After strong markets they push income into brackets and IRMAA tiers that Owl's plan avoided. The cap removes that excess, and it never binds on weak paths. It halves R1's median-heirs error, from -6.9% to -3.5%.

Source: `replay_scope/rules/report.md` section 2. The code is `replay_scope/rules/rules.py` (`rule_R7`, `rule_params`).

**What the rule needs exported from Owl's solve:**
- per year: fx_n, fw_jn and OBar_n;
- the replay parameters already read from the solved plan: tax tables, Social Security, RMD divisors, the spending profile, the allocation and the Medicare inputs (`params_from_plan`).

The base plan has no withdrawals of its own today (`core.as_it_stands()` carries only zero conversions). It needs one Owl solve with conversions pinned at zero, which takes 0.07-0.17 s (`replay_scope/tails/out/latency_*.json`, B).

### 2.3 Measured evidence: the rule alone against Owl

All rows are rule minus Owl as committed. Success and the gain are in points; spending and heirs are in %.
- In-sample: 7 single cases x 2 plans x 2 banks (owl-mc-v0 and 200 paths with seed 2002) = 28 cells and 4,200 path evaluations. Source: `replay_scope/rules/report.md` section 3.1, reproduced exactly in `replay_scope/verify_rules/verification.md`.
- Out of sample: 6 new cells (demo_CA, torpedo_maxspend, seed 7331), 2,200 path evaluations. Source: `verify_rules/verification.md` section 3.

| | R0 (the earlier prototype: fixed real dollars) | R1 (shares) | R7 (shares + income cap) |
|---|---|---|---|
| success error, in-sample: mean signed / mean abs / worst | -1.80 / 1.80 / 6.0 | -1.21 / 1.29 / 4.0 | -1.14 / 1.21 / 4.0 |
| success error, out of sample: mean signed / worst | -1.25 / 4.5 | -1.12 / 4.5 | -1.04 / 4.5 |
| paths Owl funds and the rule does not / the reverse (in-sample) | 72 / 0 | 52 / 1 | 50 / 1 |
| worst rule margin on those Owl-only paths, in / out of sample | -2.64% / -1.27% | -1.56% / -1.07% | -1.56% / -1.07% |
| gain error, in-sample: mean abs / worst | 0.89 / 3.0 | 1.00 / 3.0 | 1.00 / 3.0 |
| gain error, out of sample: mean abs / worst | 1.00 / 3.5 | 0.92 / 4.5 | 0.75 / 4.5 |
| p10 sustainable spending error, in-sample mean / worst (out-of-sample mean) | -2.41% / -3.92% (-2.19%) | -0.75% / -1.66% (-0.55%) | -0.73% / -1.64% (-0.55%) |
| median heirs error, in-sample median (range); out-of-sample median | -5.0% (-73 to -1); -7.6% | -6.9% (-25 to +1); -3.5% | -3.5% (-24 to +1); -3.7% |
| shortfall severity error, mean | +1.27 | +0.31 | +0.31 |
| stress risk error, mean abs / worst | 2.21 / 16 | 1.79 / 16 | 1.71 / 16 |
| all seven figures, one plan, 100 / 1,000 paths (demo) | 0.33-0.39 s / 0.76 s | 0.54-0.58 s / 1.07-1.17 s | 0.89-1.00 s / 1.74-1.80 s |

The timings in the last row come from `verify_rules/out/vtime_demo.json`.

Where the errors sit:
- The rule's disagreements run one way. It fails paths Owl funds with hindsight, and they all sit just below the need.
- The one rule-only path is a tolerance tie: Owl is 0.04% short and the replay's test allows 0.1%.
- Example of the gain shrinking (`verify_rules/verification.md` section 3): on late_claim with seed 7331, Owl's gain is +6.5 points and R7 alone shows +2.0.

**Mean-path reproduction** (`rules/report.md` section 5, re-aggregated in the verification):
- R7 reproduces Owl's mean-path conversions to the dollar in all 14 plans.
- Its heirs are within +0.53% of Owl's on the mean path.
- On the mean path, sustainable spending is 0 to 1.6% below Owl's maxSpending. That is the hindsight gap without any market noise.

**Owl pinned to R7's own decisions.** Owl was given every conversion and withdrawal R7 made, and left to solve only spending.
- Mean path, R7: in 12 of 14 plan cells, Owl lands between $21 below the need and the need itself, and within 0.53% of the replay's heirs.
  - The 2 exceptions are widow72_FL base and modest_single base, at +8.5% and +7.9% heirs.
  - They are an Owl degeneracy: with every decision pinned and no weight on the bequest, Owl books the early surplus as extra tax.
  - With a bequest floor, Owl matches to within $7 and 0.2%.
  - Across all 9 rules tested, it is 118 of 126 cells (`rules/report.md` section 5).
- Real paths: 24 in all, 12 of demo_CA (California tax, IRMAA) and 12 of widow72_FL (`verify_rules/out/vpinned*.json`, `vpinned2_*.json`).
  - Without a bequest floor, Owl lands within $15 below the need.
  - On widow72_FL base it lands $17 to $140 above the need instead, with heirs gaps up to +7%. This is the same degeneracy.
  - One widow72_FL base path lands $58.8 short of the need. This is the tolerance tie in section 2.6.
  - With the floor set to the replay's heirs (8 paths), Owl lands within -$11 to +$5 of the need, and its bequest within 0.2%.

So the replay's tax arithmetic matches Owl's for the rule's own decisions **on paths the rule funds**. Those 24 paths were all drawn from funded paths (`vpinned.py` picks from `np.flatnonzero(ok)`).

**Not yet validated: failing paths.** The fallback that runs after a shortfall (section 2.2, step 3) has not been checked against Owl. The earlier fixed-dollar replay's fallback decisions are a warning sign: pinned into Owl, they made Owl reject 10 to 12 paths as infeasible (`perf/speed_verified.md`, GROUP replay). The worst-10% figures in the tail panel (section 3.2) come from replays of failing paths. So a failing-path check is a prerequisite for that panel (section 8): pin Owl to R7's decisions on bottom-decile paths.

### 2.4 Measured evidence: the rule with the Owl check

The check re-solves three sets.
- The band and the stress band are chosen from the rule's own replay.
- The rank windows are chosen after the band's Owl answers are substituted.
- The heirs window also uses the band's maxBequest answers.

So the check is three sequential Owl pool calls (C1, C2 and C3 in section 5.1), each waiting on the one before.
- **Band.** Rule-failing paths whose sustainable spending is within 2% below the need. Owl maxSpending on each, then maxBequest on those Owl funds. On average 3.9 paths per 100 in-sample (11 at most), and 4.3 out of sample (7 at most).
- **Stress band.** The same band on each stress test's shocked replay. On average 1.1 to 2.0 paths per stress set, 5 at most.
- **Rank windows.** Applied after the band is substituted:
  - plus or minus 3 ranks around the p10 rank (6 maxSpending solves);
  - plus or minus 3 ranks around the median failing path (6 maxSpending solves);
  - plus or minus 5 ranks around the median heirs (10 maxBequest solves).

Results against Owl as committed:

| figure | rule alone | rule + band and windows | source |
|---|---|---|---|
| success | 1.21 points mean abs, 4.0 worst | 0.04 mean abs; one 1-point tie; out of sample exact | `rules/report.md` section 4; `verify_rules/verification.md` section 3 |
| optimized-minus-base gain | 1.00 mean abs, 3.0 worst | 0.07 mean abs, 1.0 worst (the tie); out of sample exact | same |
| three stress risks | 1.71 mean abs, 16 worst | exact in all 84 in-sample cells and all out-of-sample stress sets | same |
| p10 sustainable spending | -0.73% mean | exact in all 40 cells (28 in, 12 out) | `verify_rules/out/vp10win_*.json` |
| median heirs | -3.5% median, 24% worst | within 0.36% in 22 cells; exact in 10 out-of-sample cells | `verify_rules/out/vmed2_*.json` |
| shortfall severity | +0.31 points | +0.07 mean, 0.53 worst | `verify_rules/out/vmed2_*.json` |

**My end-to-end runs reproduce this** (`replay_scope/scope/e2e.py`, outputs `replay_scope/scope/out/e2e_*.json`). The runs cover 14 plan cells:
- demo and widow72_FL against Owl as committed (owl-mc-v0);
- 10 plan cells under the safe set with Owl truth: widow72_FL base, social_security_cut on demo (two banks) and on widow72_FL, and higher_inflation on demo.

In every one of the 14 cells, the checked figures equal Owl's for success, p10, median heirs and all three risks. Shortfall is within 0.80 points; the worst is demo, social_security_cut, optimized, at 0.1406 against 0.1326.

### 2.5 Rules rejected

- **R0, fixed real dollars (the earlier prototype).** It has the worst success error, -1.80 points (72 Owl-only paths), and a p10 error of -2.4%.
- **R2, R5 and R6, need-driven withdrawals in Owl's mix.** They are no better on success. On base plans their mean-path heirs differ from Owl's by -8.6% to +14.4%.
- **R3 and R4, bracket targets.** They do not reproduce Owl's mean-path conversions: $86k against $190k on the demo. They are also 2 to 4 times slower than R1.

Source: `rules/report.md` sections 2, 5 and 7.

### 2.6 Known failure modes of R7

1. **The hindsight gap cannot be closed by any rule.** About 1.2% of path evaluations are funded by Owl and failed by R7. They are all within 1.6% below the need. The band is what removes them. If a case has Owl-only paths deeper than 2% below the need, the band misses them.
   - A guard, untested: if Owl funds a band path in the lowest quarter of the band, widen the band by 1% and re-solve.
   - The 3% band caught everything too, at 6.5 solves per 100.
2. **The gain is wrong without the check.** It is off by 3 points in-sample and 4.5 out of sample. Do not show the rule's gain as a comparison without the band.
3. **Stress risks without the check.** They can be off by 4 of 25 paths (16 points). An example is demo base healthcare: 0.20 against Owl's 0.04, because the rule cannot re-time withdrawals around the extra cost.
4. **Median heirs is low without the check:** -3.5% median, -24% worst, where the median falls on paths near the need.
5. **Shortfall is slightly deep:** +0.3 points.
6. **Tolerance tie.** The replay treats a path as funded within 1e-3 of the need; Owl's test is 1e-6. This hides real 0.1% shortfalls; one widow path is $58.8 short. Tighten the replay's test to about 2e-5.
7. **Within-year conventions shared with Owl.**
   - The year's tax uses that year's taxable-account interest.
   - Year 0's capital-gain fraction uses the path's last-year S&P return (Owl's convention, `plan.py` line 6089).
   - Neither biases the comparison with Owl. A real client would not know either in advance.
8. **R7 costs 1.6 times R1** in tax evaluations: 13.7 against 9.0 per year.
9. **Owl as the reference has its own noise.**
   - Owl's base plan is not optimal on late_claim.
   - Its loop tolerance decides borderline verdicts.
   - Unusable heirs solves are used without a flag (README, "Problems found on the way").
   - The checked figures inherit all of this on the paths Owl re-solves.
10. **Not tested:**
    - couples (R7's income cap is a household figure, so it needs a rule for which spouse to cut);
    - ACA cases (the replay refuses them);
    - scenarios that extend the horizon (`longer_life`).

## 3. The tail check: top and bottom 10%

### 3.1 How paths are picked

Let k = round(0.1 x number of paths).
- **Bottom k:** the lowest by the rule's sustainable spending. The figures already compute this with a 10-step bisection on failing paths.
- **Top k:** the highest by the rule's heirs at the need, which the success replay gives for free.

No extra replay is needed to pick either set.

A 10-step bisection on the top k paths, on [need, 4 x need], gives the rule's sustainable spending there. It costs 0.8-1.4 s per run.
- It feeds two measures: headroom and spending left on the table (section 3.2). Dropping it drops both.
- Its resolution is coarse. Ten steps on that range leave a step of 0.29% of the need, and the bisection returns the lower end. So it understates the rule's spending on the top paths.
- Against a 24-step bisection, the understatement is 0.11 to 0.21 points of the need on average, and 0.275 at most (`review_scope/bisect_bias.out`). That overstates spending left on the table by 10-30% of its measured value.
- The bottom set's 10-step bisection on [0, need] overstates recovered spending by about 0.05 points.
- Fix: use 16 to 20 steps, or interpolate between the last two brackets. Replay steps are cheap. This brings the bias under 0.01 points. The figures in section 3.2 are from the 10-step version.

Why the rule's ranking can be trusted:
- Over 12 rankings, its rank correlation with Owl's sustainable spending is 0.9998 (minimum 0.9994).
- Its bottom 10% by sustainable spending contains 90-100% of Owl's bottom 10%. This is from the verifier, with a 16-step bisection on 8 cells. The tails agent's 6 case-and-bank pairs give 95-100%.
- Its top 10% by heirs, the ranking used here, contains 95-100% of Owl's top 10% (verifier). Ranked by sustainable spending instead, it contains 100% (`rank_rules.out`).

Sources: `replay_scope/tails/out/rank_rules.out`; `verify_rules/verification.md`, rank agreement. Over all 28 R7 cells, the top-10% heirs overlap averages 99.8% (minimum 95%). In the 10 plan cells with Owl truth from the end-to-end runs, bottom recall is 0.9-1.0 and top recall is 1.0 (`scope/out/e2e_F03_*.json`, `truth`).

So "the worst 10% under the rule" and "the worst 10% under Owl" are, to within one path, the same paths.

**Pairing across strategies.**
- Owl's own tails are the same paths for the base and the optimized plan in all 6 case-and-bank pairs checked: Jaccard 1.00 at both ends (`tails/out/rank_table.txt`).
- R7's sets overlap at least 0.91 at the bottom and 1.00 at the top between the two plans (`rank_rules.out`).
- Option A: use one set per run, picked from the base plan's replay, for every strategy. This keeps `compare_paired` paired.
- Option B: use each plan's own set. This describes each plan's own tail more exactly.

The choice is a decision for the owner (section 9).

### 3.2 The formal cost and risk measures

Per plan, on the tail paths, with all money as a share of the need. These are defined in `replay_scope/tails/measures.py`.

**Bottom 10% (risk):**
- **ES_rule and ES_owl.** The mean sustainable spending over the bottom 10%, under the rule and under Owl's hindsight re-plan. This is a 10% expected-shortfall (CVaR) measure.
- **Recovered = ES_owl - ES_rule.** The spending that re-planning with hindsight would add in the worst decile.
- **Rescued.** The share of bottom paths Owl funds that the rule fails.
- **Avoidable share = 1 - SF_owl / SF_rule,** where SF is the mean shortfall below the need over the bottom 10%. It is the part of the tail shortfall that re-planning removes.
- **Worst path,** under the rule and under Owl.

**Top 10% (cost):**
- **Headroom.** The rule's mean sustainable spending above the need.
- **Spending left on the table.** The mean of (Owl's sustainable spending - the rule's).
- **Bequest left on the table.** The mean of (Owl's maxBequest at the need - the rule's heirs), in dollars and as a share of Owl's tail bequest.

**Measured, R7 against Owl as committed** (3 cases x 2 banks x 2 plans = 12 cells; `replay_scope/tails/out/measures_R7.out`):

| measure | base plans | optimized plans |
|---|---|---|
| recovered in the worst 10% | 0.34-0.73 points of the need | 0.63-1.31 points |
| paths rescued in the worst 10% | 0 in every cell | 0 in every cell |
| avoidable share of the tail shortfall | 2.3-4.4% | 3.4-9.8% |
| spending left on the table, best 10% | 0.66-1.18 points | 0.77-1.74 points |
| bequest left on the table, best 10% | -0.2% to +0.5% | 7.1-9.0% ($50.6k to $260.6k per path) |

For comparison, the earlier fixed-dollar prototype (R0) leaves 1.6-2.4 points unrecovered in the worst 10% (`tails/out/measures.txt`). The proportional rule closes about two thirds of that.

Precision of this table:
- The two spending rows use the 10-step bisection in section 3.1. "Spending left on the table" is overstated by about 0.1 to 0.2 points and "recovered" by about 0.05.
- Every number on the worst-10% side uses the rule's replay of failing paths, which is not yet checked against Owl (section 2.3).

**How to read it.**
- The worst decile is bad because of the markets, not because the rule is fixed. Even with perfect hindsight, Owl funds about 82% of the need there on the demo and rescues no path.
- The rule's cost is in the best decile, and mostly for optimized plans: with hindsight, Owl leaves heirs 7-9% more. One likely reason is that it converts more after strong markets. That is a hypothesis: conversions on these paths were not measured.

### 3.3 How it is shown

One panel per plan, under the headline figures. An example from the demo, optimized plan, owl-mc-v0, safe set (`scope/out/e2e_F03_mc100_demo_base.json`, `tail_measures`):

> **Worst 10 of 100 paths.** Following the rule, the client funds 81.6% of the need on average, and 75.3% on the worst path. Re-planning each year with perfect hindsight would fund 82.2%, and rescue none of these paths.
>
> **Best 10 of 100 paths.** The rule funds the need with 58% to spare. Re-planning with hindsight would add 1.3% of the need in spending, or leave heirs $197k more per path (8.7% of what hindsight would leave).

(The 1.3% is from the 10-step bisection. A finer one would give about 1.2%; section 3.1.)

Rules for the panel:
- Label it "re-planned by Owl with hindsight", not as a better strategy. No client can re-plan with hindsight.
- Show the path count: 10 of 100 has a wide error band.

### 3.4 Measured cost

Tail check for both plans, after the checked figures, reusing any path Owl already solved (`scope/out/e2e_*.json`, D):

| | solves (maxSpending + maxBequest) | safe set | today's Owl |
|---|---|---|---|
| 100 paths, demo | 34 + 20 | 2.0-2.2 s | 6.3 s |
| 100 paths, widow72_FL | 31-34 + 20 | 1.5-1.6 s | 3.8 s |
| 1,000 paths, demo | 394 + 200 | 12.8 s | 68.3 s |

Each time includes 0.8-1.4 s of replay for the top-set bisection. The tails agent's own timing of the same check, ranked with the earlier prototype, agrees: 1.36 s and 6.15 s at 100 paths, and 11.5-12.2 s and 62-71 s at 1,000 (`tails/out/summary.txt`, `latency_*.json`). Today's Owl at 1,000 paths is over a minute, so at that size the tail check needs the safe set, or must stay on request.

## 4. Advisor shocks

**What the advisor can choose:**
- **A scenario from the library** (`src/engines/owl/market.py:52-123`): `lower_returns`, `higher_inflation`, `social_security_cut`, `longer_life`, `tax_cuts_expire_early`, `faster_healthcare_costs`, `higher_volatility` or `resampled_history`. These are already addressable through `simulate_under(..., scenario_id)` and the CLI's `--scenario`.
- **The three stress tests,** as today.
- **The tail fraction:** 10% by default, or 5% or 20%.
- **Full Owl on every path,** for a formal evaluation of one chosen shock. This is today's `core.simulate`: 5.8 s per plan with the safe set, or 31 s today, at 100 paths (README).

**What runs for a shock:** the same steps as a normal run.
1. The rule replays every path under the scenario. The strategy is the one built at the base scenario; only the market and inputs change.
2. The Owl check gives checked figures under the shock.
3. Optionally, Owl re-solves the scenario's own top and bottom 10%.

**What each scenario needs in the replay:**

| scenario | what changes | replay status |
|---|---|---|
| higher_inflation, lower_returns, higher_volatility, resampled_history | the paths only | works now; higher_inflation measured below |
| social_security_cut | Social Security amounts (`zeta`) | works now, by swapping in the rebuilt amounts; measured below |
| faster_healthcare_costs | the Medicare cost factor | works for cases without ACA (`with_medical_shock`) |
| tax_cuts_expire_early | the tax tables | needs per-scenario tax parameters; 1 h (estimate) |
| longer_life | horizon, RMD divisors, profile, Medicare months | needs decisions past the plan's last year; 2-4 h (estimate) |

**Measured** (`scope/out/e2e_F03_*_{social_security_cut,higher_inflation}.json`, `e2e_today_mc100_demo_social_security_cut.json`):

| shock, case, bank | rule alone: success error, optimized | rule alone: gain (Owl's) | checked figures against Owl | time, safe set: first / checked / with tails | today's Owl |
|---|---|---|---|---|---|
| social_security_cut, demo, 100 paths | -2.0 points | +2.0 (+4.0) | success, p10, heirs, risks exact; shortfall +0.80 | 2.1-2.2 / 3.4-3.6 / 5.4-5.6 s | 2.4 / 8.2 / 13.5 s |
| social_security_cut, demo, 200 paths (seed 2002) | -1.5 | +0.5 (+2.0) | exact; shortfall +0.75 | 2.4 / 4.6 / 7.6 s | not run |
| social_security_cut, widow72_FL, 100 | -5.0 | +1.0 (+2.0) | exact; shortfall 0 | 1.3 / 3.1 / 4.6 s | not run |
| higher_inflation, demo, 100 | -1.0 | +3.0 (+4.0) | exact; shortfall +0.15 | 2.2 / 3.8 / 6.1 s | not run |
| social_security_cut, demo, 1,000 paths | no Owl truth | +1.3 (checked: +2.8) | no truth at 1,000 | 4.3 / 8.1 / 19.4 s | not run |

Other observations from the shock runs:
- Under a shock, the rule alone misses more: up to 5 points of success, and up to 12 points on a risk. Example: widow72_FL, optimized, social_security_cut. Healthcare risk is 0.04 under the rule against 0.12 under Owl; early-retirement risk is 0.20 against 0.32.
- The check restores all of these.
- In every shock cell, the rule's worst 10% is Owl's worst 10% to within one path, and its best 10% matches Owl's exactly.
- Hindsight recovers 0.3-1.2 points of the need in the worst 10%, about 0.05 less with a finer bisection, and rescues no path. In the best 10%, it leaves 7.2-8.2% more for heirs on optimized plans.
- **The shock cells were checked against the safe set's Owl, not today's.** "Exact" here means equal to the safe set's figures.
  - The safe set moves path answers by 0.09% or less (`tails/out/summary.txt`, "F03 against today").
  - Near the need, that is enough to flip a verdict. widow72_FL base success is 0.83 with the safe set and 0.84 today. At 1,000 paths, the demo's success is 0.583 and 0.611 with the safe set, against 0.584 and 0.612 today (`scope/out/e2e_{F03,today}_*.json`).
  - So adopting the safe set moves success by up to about 1 point. Paths within 0.1% of the need should be flagged as ties under either setting.

**Cost per extra shock:** at 100 paths, about 3.5 s for checked figures and 5.5 s with tails using the safe set. With today's Owl, about 8 s and 13.5 s.

A shock also re-runs the three stress tests under the scenario. Dropping them for shocks would save two things:
- the stress-band selection, about 0.35 s of replay;
- the stress-band solves. These are part of the first Owl call, C1, which has 8 to 27 solves per run at 100 paths (`C1_jobs`). C1 also holds the main band, and the split between the two was not logged.

## 5. Speed budget

### 5.1 Measured engine time for one run (both plans)

The time runs from a fresh `OwlCore` to each milestone, with imports excluded (`scope/out/e2e_*.json`; median of 2 reps where 2 were run). The stages are:
- **A:** settle the optimum (2 solves) and the base plan (1 solve), and build the rule's parameters.
- **B:** the rule's seven figures for both plans.
- **C:** the Owl check, in 3 sequential pool calls.
- **D:** the tail check, in 2 pool calls.

| demo | A | B | first answer | C (Owl solves) | checked figures | D (Owl solves) | tails done |
|---|---|---|---|---|---|---|---|
| 100 paths, safe set | 0.20 s | 1.80 s | 2.0 s | 2.05 s (53) | 4.1 s | 2.16 s (54) | 6.2 s |
| 100 paths, today's Owl | 0.39 s | 1.85 s | 2.2 s | 9.46 s (53) | 11.7 s | 6.31 s (54) | 18.0 s |
| 1,000 paths, safe set | 0.20 s | 3.57 s | 3.8 s | 5.64 s (187) | 9.4 s | 12.81 s (594) | 22.2 s |
| 1,000 paths, today's Owl | 0.40 s | 3.64 s | 4.0 s | 32.50 s (191) | 36.5 s | 68.29 s (594) | 104.8 s |
| widow72_FL, 100 paths, safe set | 0.15 s | 1.07 s | 1.2 s | 1.48 s (53) | 2.7 s | 1.61 s (51) | 4.3 s |
| widow72_FL, 100 paths, today's Owl | 0.22 s | 1.18 s | 1.4 s | 5.93 s (55) | 7.3 s | 3.77 s (50) | 11.1 s |

Spread across reps: the first answer varied by 0.4 s or less, and checked and total times by 0.2 s or less.

Against Owl on every path:
- **100 paths.** A whole run is 63.5-65 s today and 11.8 s with the safe set (README). Checked figures arrive about 5.5 times sooner with today's Owl doing the re-solves (11.7 s), and about 2.9 times sooner with the safe set (4.1 s).
- **1,000 paths.**
  - Owl on every path is an estimated 3.3 to 5.7 minutes per plan today for all seven figures, extrapolated from 200-path runs (`verify_rules/verification.md`).
  - With the safe set, the README estimates 17-22 s per plan for the main figures. All seven figures cost more: roughly 45-60 s per plan. That is an estimate, not a measurement: it scales the safe set's main-figure time by the README's ratio of all seven to the main figures with all three changes (34 / 12.9). The README's 34 s per plan for all seven is with all three changes, not the safe set.
  - Checked figures come at 9.4 s with the safe set and 36.5 s with today's Owl.

**Where the checked-figure time goes** (100 paths, safe set):
- the rule's figures, 1.8 s;
- choosing the stress band, 0.35 s;
- three Owl pool calls of 10, 23 and 20 solves: 0.33, 0.79 and 0.57 s.

Small batches are latency-bound. On today's threads, 1 solve takes 0.42 s, 4 take 0.73 s and 12 take 1.77 s (`verify_rules/out/vtime_demo.json`). So the implementation must put both plans and all stresses into one pool call per step. It must not loop over plans and stresses, as the verifier's timing did: that took 3.4-4.4 s per plan. The check needs three steps, not one, because each step's selection uses the previous step's Owl answers (section 2.4).

### 5.2 What can run after the first answer

The order of what the user sees, at 100 paths with the safe set:
1. **About 2 s:** the rule figures for both plans, labelled "following the rule; being checked".
2. **About 4 s:** the checked figures replace them. The moves can be large. Typical and worst measured moves:
   - success: about 1 point, up to 5 (widow72_FL under social_security_cut);
   - p10 spending: under 1%, up to about 2% (+1.6% on the demo, optimized);
   - median heirs: 3-4%, up to about 30% (+27% and +32% on the demo at 100 paths);
   - a stress risk: up to 16 points (demo base healthcare, 0.20 to 0.04).

   The rule figures should carry a label saying they are provisional and can move this much.
3. **About 6 s:** the tail panel.
4. **On request:** each advisor shock, at about 3.5 s for checked figures and 5.5 s with tails.

The LLM wording, estimated at 1.2-11.5 s (README), can start from the rule figures and be re-checked when the checked figures land. Or it can wait for the checked figures. That is a product decision.

### 5.3 Further cuts (all estimates, not measured)

- **Run the two plans' replays in two processes.** The replay is single-threaded. B would drop from 1.8 s to about 1.0 s, putting the first answer near 1.2 s.
- **Cache the base plan's results.** They depend only on the plan, the bank, the scenario and the engine version (README speed option 3). On repeat runs this halves B and C.
- **Use R1 for the per-path rule.** B would drop from 1.8 s to about 1.1 s.
  - Checked success should not change, because the band fixes R1 as well (`rules/report.md` section 4: R1 + band has 0.04 points of success error).
  - The p10 and heirs windows were measured only with R7. R1's heirs error is twice R7's, so its ranks may fall outside the windows. Check this with R1 before relying on it.
  - The rule figures and the tail panel would have twice R7's heirs error.
- **Merge the heirs-window pool call into the one before it.** This means picking a wider heirs window from the replay alone, because today it depends on the second call's answers. About 0.3-0.6 s; untested.
- **Use a long-lived process pool** instead of forking one per call (README option 2).
- **Drop the top-set bisection in the tail check:** 0.8-1.4 s. This also drops the headroom and spending-left-on-the-table measures.

Together these would bring a run at 100 paths to about 1.2 s for the first answer and 2.5 s for checked figures. That is an estimate.

### 5.4 Capacity (estimate)

A run with tails on the demo, at 100 paths and with the safe set, measured (`scope/out/e2e_F03_mc100_demo_base.json`):
- about 3.2 s of single-threaded replay: B 1.8 s, stress-band selection 0.35 s, tail ranking 1.1 s;
- about 2.8 s in five Owl pool calls: C1 to C3 0.33, 0.79 and 0.57 s; D1 and D2 0.69 and 0.38 s.

The replay is the larger part and runs on one core, so it is the serial bottleneck for one run's latency.

A run uses at most about 14 core-seconds (3.2 + 4 x 2.8), and less where the pool sits idle on small batches. One 4-core machine could then serve about one run every 3.5 s at worst, if runs overlap (estimate). That is roughly 3 times today's safe-set Owl capacity of one run every 12 s (README). Running the two plans' replays in separate processes (section 5.3) is the first cut for both latency and capacity.

## 6. Where it plugs into the code

All references are to the worktree `integrate/` (branch `claude/counterfactual-single-run`), from `replay_scope/map/map.md`.

**Simulation seam.** The replay goes inside `OwlCore.simulate` (`src/analyst_agent/engines/owl/core.py:364-416`), selected by the `Carry` form.
- Both `OwlSimulator` (the single run, `__init__.py:122-145`) and `OwlScenarioSimulator` (`__init__.py:228-238`) already call `core.simulate`.
- So both pick up the replay together, and the stage-0 equality test (`metrics == PathOutcomes.figures`) still holds.
- Option: register an `OwlReplaySimulator` in `src/analyst_agent/bootstrap.py:44-55`, and keep today's simulator for "full Owl on every path".

**New code (estimate: about 800-1,000 lines plus tests):**
- `engines/owl/replay.py`: a port of `replay_scope/rules/replay_base.py` and `rules.py`, keeping only R7 (and R1), the cheap bisection and the stress replays.
- `engines/owl/check.py`, containing:
  - band, stress-band and window selection;
  - a heterogeneous batch call `_many_jobs([(template, rates, objective, options), ...])` beside `core._many` (`core.py:358-362`);
  - the substitution that produces the checked figures;
  - the tail check and its measures.

**Rule export.** `core.strategy` (`core.py:245-255`) adds share decisions to `OptimizeResult.decisions` as new keys:
- `conversion_share:{name}` and `withdrawal_share:{account}:{name}`;
- `income_target:{name}`, which is OBar_n in today's dollars.

Changes this requires:
- The decisions docstring (`src/analyst_agent/contracts/runs.py:24-27`), which says "nominal dollars", must allow unitless shares.
- The base plan needs its own strategy, built from one Owl solve with conversions pinned at zero. Today `as_it_stands()` (`core.py:257-263`) carries no withdrawals.
- **Pins depend on more than the keys.** `core.pins` (`core.py:268-301`) reads only `roth_conversion:*` keys, so the new keys are ignored there. But what it pins depends on `pinned_whole(strategy, carry)` (`core.py:304-307`):
  - when `strategy.source == "current"` or the carry form is SCHEDULE, it pins every year;
  - otherwise it pins only `carry.committed_years`.
- So the new strategies must keep today's pins:
  - The base plan must keep zero conversions pinned in every year. Either keep `source="current"` on its new strategy or extend `pinned_whole` to cover it. A base strategy built through `core.strategy` would not have that source, would pin only the first year, and would change the base figures.
  - The RULE carry for the optimized plan must keep `committed_years = 1`.
  - Add a test that `pins()` output is unchanged for both plans.
- `Strategy.fingerprint` includes `source == "current"`. If the base strategy's source changes, its cache keys change too.

**Form and fingerprint:**
- `Carry` (`src/analyst_agent/counterfactual/strategies.py:62-82`) must accept `StrategyForm.RULE`, which raises `NotImplementedError` today at lines 73-74. It needs a rule id and a check spec, for example key `rule:r7v1/check:b2w3h5`.
- `Strategy.fingerprint` (`strategies.py:42-51`) rounds to 2 decimals. Share keys need 6 decimals, or basis points, or two strategies would collide.

**Figures and contract:**
- The seven metric keys stay as they are.
- The tail measures and the rule figures go into `PathOutcomes` (`src/analyst_agent/counterfactual/engines.py:127-147`) as new optional fields. That is an internal dataclass, so no contract bump.
- To surface them on the single run's `SimulateResult` (`contracts/runs.py:41-52`, `extra="forbid"`), bump `ENGINE_CONTRACT_VERSION` (`engines/base.py:41`) from 0.3.0.
- `unfunded_rate` (`core.py:415`, always 0 today) becomes real. Decide whether it is 1 minus checked success, or the paths where the rule's fallback fired. Once it is above 0, the unfunded sentence in `src/analyst_agent/explain/claims.py:219-233` appears.

**Labels.** Each figure set carries its form:
- rule figures: "following the stated rule (R7)";
- checked figures: "stated rule, checked by Owl near the need and at the reported percentiles";
- tail panel: "worst and best 10%, re-planned by Owl with hindsight".

Add a sentence to `claims.py` naming the form. Today it discloses only the path count, at lines 235-247.

**Records, cache key and version:**
- Bump `ADAPTER_VERSION` to the next number ("3" went to the planning-date pin and "4" to the spending-need fallback; `engines/owl/__init__.py`). Alternatively, give the simulator its own version suffix, for example `owl-2026.11.19+adapter3+r7c1`, so the optimizer's cache survives. `Engines.version` joins both.
- The counterfactual run key (`workbench.py:176-185`) already includes `carry.key`. With the rule id and check spec in the key, nothing else changes.
- The tail check gets its own `RunKind`, `"tail_resolve"` (`records.py:22`), keyed by scenario id, values hash, strategy fingerprint, bank fingerprint and tail spec (fraction, ranking, rule id). Turning tails on or off then never invalidates a cached replay.
- The single-run harness record (`harness/run.py:92-115`) has no form field. Put the form in the version string.

**Tests that change:**
- the form-label assertion `"commit_and_recourse:1"` (`tests/test_owl.py:415-423`);
- new parity tests: the replay against Owl on fixed paths, per covered tax item;
- a golden test of the checked figures against saved Owl truth on owl-mc-v0.

**Market set.** Moving from 100 to 1,000 paths is one line (`src/analyst_agent/config.py:86`). It is a decision, not a requirement (section 9).

## 7. Parity work: matching Owl's model for retirees

Status of the replay against Owl's model for a single person. Effort is for one engineer, including a parity test against Owl on fixed paths. All efforts are estimates from `replay_scope/map/map.md` section 3, corrected by the verifications.

| # | Owl piece | status | effort (estimate) |
|---|---|---|---|
| 1 | Federal brackets and indexing | covered | 0 |
| 2 | Standard deduction, 65+ extra, senior bonus | covered | 1 h of tests |
| 3 | Tax-law expiry year | covered for the plan; per-scenario tables missing (`tax_cuts_expire_early`) | 1 h |
| 4 | Capital gains and qualified dividends stacking | covered | 0 |
| 5 | NIIT | covered without the net-investment column | with item 18 |
| 6 | Social Security taxability | covered (single) | with couples |
| 7 | State tax | partial: pension exemption and deduction slack missing; California checked on 12 pinned paths (demo_CA) | 0.5-1 d |
| 8 | Medicare, IRMAA, two-year lag | covered (single); `previousMAGIs` and the Part D base premium missing | 1 h |
| 9 | ACA before 65 | missing: the replay refuses a premium (demo_aca12) | 1-1.5 d |
| 10 | RMDs | covered; QCD offset missing | with item 18 |
| 11 | HSA | partial: Owl's medical cap on HSA withdrawals not applied. Now needed in phase 1, because the fallback draws HSA before Roth | 3-4 h |
| 12 | Taxable basis and gain fraction | Owl's legacy rule covered; tracked basis missing | 4-6 h |
| 13 | Dividends and interest | covered | 0 |
| 14 | Spending profile | covered | 0 |
| 15 | Couples | missing (below) | 4-6 d |
| 16 | Pensions | missing | 2-3 h |
| 16b | SPIA | missing | 2-3 h |
| 17 | 10% penalty before 59 1/2 | covered | 0 |
| 18 | Other income | partial: positive other income added in `rules/replay_base.py`; negative other income, net investment income, big-ticket items and QCDs missing | 1 d |
| 19 | Heirs' tax rate | covered | 0 |
| 20 | Five-year Roth rule, Roth basis before 59 1/2 | missing | 0.5-1 d |
| 21 | Surplus deposits to taxable | covered (single) | 0 |
| 22 | maxSpending bequest floor in the success test | missing | 1 h |
| 23 | `minTaxableBalance` | missing | 1 h |
| 24 | `withMedicare` "none", fixed SS taxability | missing | 1 h |
| 25 | Success tolerance (1e-3 against Owl's 1e-6) | decision: tighten to about 2e-5 | 0.5 h |
| 26 | Rule parameters under scenarios | partial: Social Security cut done here; tax expiry and longer life missing | 2-4 h |
| 27 | Healthcare stress formula | identical when the case's base medical excess is 0 (verified); differs otherwise | 1-2 h |

Not needed, because the adapter already refuses them:
- wages and contributions;
- fixed assets;
- taxable-first ordering;
- `spendingSlack`;
- the mixed-integer modes.

**Totals (estimate):**
- single-person parity: 5.5 to 8 days;
- couples: 4 to 6 days, plus 2 to 3 days of couple validation.

**Until parity is done,** a plan the replay cannot represent (ACA, pensions, SPIA, the timeseries columns) should be routed to today's full Owl simulation. That takes 5.8 s per plan with the safe set, or 31 s today. It is slower but correct, and the figures say which form ran.

**What blocks couples** (`rules/report.md` section 9; `map.md` item 15):
1. **Two sets of accounts.** Every array needs a spouse axis. RMDs, conversions and the 59 1/2 penalty apply at each spouse's own age.
2. **First death.** The deceased's accounts move to the survivor by the fractions phi_j. The rest is a partial bequest, taxed at nu on its pre-tax part. Owl fixes the death year, so this is a schedule, not a random event.
3. **Filing status** changes from joint to single after the first death. Brackets, the deduction, the senior bonus, the Social Security thresholds, NIIT and IRMAA must follow a status that varies by year.
4. **The survivor.** Spending falls to the fraction chi. Social Security switches to the survivor benefit. Medicare premiums go from two to one.
5. **R7 needs a household split.** R1's shares generalize per spouse with no ambiguity. R7's cap is a household income target, so when it binds, the rule must say whose conversion and withdrawal to cut first. Pro rata to each spouse's planned pre-tax outflow is a proposal; it is untested. The fallback also needs a spouse order within each account type.
6. **No couple ground truth exists yet.** `vcases.py` has two couples (age_gap_couple and pension_couple) to start from. Owl couple runs are slow today: about 100 s a run, 19.1 s with the safe set (README). So the speed gain for couples should be larger than for singles (estimate).

## 8. Validation plan and acceptance criteria

**Ground truth.**
- `OwlCore.simulate` runs unchanged on every path, both plans, under the same Owl configuration the product will use for re-solves. If the safe set is adopted, also run today's Owl. On one widow path, the safe set flips a verdict that is within $1-2 of the need (README); the truth must use the same setting as the product.
- `replay_scope/rules/truth.py` and `replay_scope/scope/e2e.py --truth` already do this.

**Matrix:**
- Cases: all 13 single-person cases in `perf/damping/verify/vcases.py`. demo_aca12 joins after the ACA parity work. None of these holds an HSA, so add at least two: one already on Medicare, and one retiring before 65 with qualified medical expenses set, which tests the zero cap before Medicare.
- Banks: owl-mc-v0 (100 paths, seed 1001), 200 paths with seed 2002, 200 paths with seed 7331, and one 1,000-path bank. The 1,000-path bank has no Owl truth yet. Owl truth at 1,000 paths costs roughly 45-60 s per plan for all seven figures with the safe set (estimate, section 5.1).
- Scenarios: base, every library scenario the replay supports, and the three stresses.
- Machine time (estimate), assuming 13 cases, base plus the 6 scenarios the replay supports now, and both plans:
  - about 4 to 5 hours of Owl truth with the safe set, of which the 1,000-path bank is about two thirds;
  - about 1.5 hours more for today's Owl, if it is run on the 100-path bank only;
  - running today's Owl on every bank would add roughly 5 times as much, which is not recommended.
- **Failing paths** (prerequisite for the worst-10% panel, section 2.3): Owl pinned to R7's decisions on at least 10 bottom-decile paths per case, both plans.

**Acceptance for the checked figures** (they claim today's meaning, so they must match Owl):

| figure | required agreement per plan cell | measured so far |
|---|---|---|
| probability of success | equal to Owl, except paths within 0.1% of the need (tolerance ties), which are flagged | equal in 53 of 54 cells; the 54th is off by 1 point from one tolerance tie |
| optimized-minus-base gain | equal, except ties | equal in all cells, plus one tie |
| healthcare, early-retirement and inflation risks | equal, except ties | equal in all cells |
| p10 sustainable spending | within 0.1% | exact in 54 cells |
| median net to heirs (where Owl's median is at least $20k) | within 0.5% | within 0.36%; exact in all but one cell |
| shortfall severity | within 1.0 point | within 0.80 |
| band coverage | no Owl-only path deeper than 1.5% below the need (three quarters of the 2% band) | **fails in-sample today:** worst 1.56% in-sample, 1.07% out of sample |

The band caught every Owl-only path measured, but the in-sample margin misses the coverage threshold by 0.06 points. Before shipping, do one of these:
- widen the band to 2.5% and re-measure. The cost is an estimated 5 solves per 100 paths, between the 2% band's 3.9 and the 3% band's 6.5;
- or keep 2%, add the guard in section 2.6 (untested so far), and loosen the threshold to 1.75%.

If any cell fails coverage after that, widen the band and re-run before shipping.

**Acceptance for the rule figures and the tail panel** (they claim the rule's meaning, so they must be correct, not equal to Owl):
- **Mean path.** R7 reproduces Owl's mean-path conversions to the dollar, and heirs within 0.6%.
- **Pinned Owl, funded paths.** Owl pinned to R7's decisions, with a bequest floor at the replay's heirs, on at least 20 real paths per case. It must land within $25 of the need and within 0.5% of the replay's heirs.
  - Measured so far, this holds on 8 paths with the floor (-$11 to +$5, within 0.2%).
  - Without the floor, the criterion fails on widow72_FL base: +$17 to +$140 and heirs gaps up to 7%. That is the Owl degeneracy in section 2.3, so the criterion is stated with the floor.
  - Tolerance ties (one widow72_FL base path is $58.8 short) are flagged, not counted.
- **Pinned Owl, failing paths.** Owl pinned to R7's decisions on bottom-decile paths must solve, without infeasibility, and land within $25 of the rule's sustainable spending. **Not yet run.** The worst-10% panel waits on it.
- **No rule-only paths** except ties.
- **Tail sets.** Recall against Owl's own top and bottom 10% is at least 0.9 in every plan cell.
- **Tail measures, Owl side.** Computed by the pipeline, they equal the same measures computed from full Owl truth on the same paths. This is deterministic, so the match must be exact.
- **Tail measures, rule side.** The rule's sustainable spending on the tail paths is within 0.01 points of the need of a 24-step bisection. The 10-step version measured here fails this (section 3.1).

**Acceptance for speed** (demo, warm process, 4 cores, safe set):
- at 100 paths: first answer at most 2.5 s, checked figures at most 5 s, tails done at most 8 s;
- at 1,000 paths: checked figures at most 12 s, tails done at most 30 s.

Measured so far: 2.0, 4.1 and 6.2 s; then 9.4 and 22.2 s.

**Determinism.** The same inputs give bit-identical figures twice in a row. The replay is deterministic. Under the safe set, the warm start resets at each solve.

**On every Owl upgrade,** re-run the parity tests and the acceptance matrix. The replay re-implements Owl's tax rows from Owl's own tables, so a change in Owl's model must show up as a failed parity test.

## 9. Phases and decisions

### 9.1 Phases (all efforts are estimates for one engineer)

| phase | what | effort |
|---|---|---|
| 0 | Adopt the safe set: warm start on simulated paths, `relTol` 1e-3, a process pool (README "Speed options"). It is not strictly required, but at 1,000 paths and with tails, today's Owl takes 37-105 s. It moves success by up to about 1 point against today's Owl (section 4), so re-baseline the golden figures with it. | 1-2 days |
| 1 | Replay core and checked figures, single person, today's coverage, with refused plans routed to full Owl. Covers: R7 port, rule export, the base strategy, `Carry` RULE form, fingerprint, the check with a heterogeneous batch call, labels, version, records, golden and parity tests. | 6-9 days |
| 2 | Tail panel and advisor shocks: `RunKind` "tail_resolve", scenario parameters for tax expiry and longer life, a finer tail bisection, the failing-path check, panel text and claims. | 4-6 days |
| 3 | Validation run and sign-off against section 8 | 2-3 days, plus about 5-7 h of machine time (estimate) |
| 4 | Single-person parity (section 7) | 5.5-8 days |
| 5 | Couples, including the R7 household split, and couple validation | 6-9 days |

- Single retirees within today's replay coverage: phases 0 to 3, about 13 to 20 working days (2.5 to 4 weeks).
- Full single-person coverage: about 5.5 to 8 days (1 to 1.5 weeks) more.
- Couples: about 6 to 9 days (1 to 2 weeks) more.

### 9.2 Decisions for the owner

1. **Headline figures: checked or rule?**
   - Checked figures keep today's meaning and every downstream threshold.
   - Rule figures describe a plan a client can actually follow, but they understate success and the gain.
   - Recommended: checked figures as the headline, rule figures beside them, and the tail panel to price the gap.
2. **R7 or R1.**
   - R7 has half R1's heirs error in the rule figures and the tail panel, for about 0.7 s more per run at 100 paths.
   - The checked figures are expected to be the same either way. Only success was measured with R1 plus the band; the p10 and heirs windows were measured only with R7.
   - Recommended: R7.
3. **100 or 1,000 paths.**
   - 1,000 paths cut the sampling error on success from about 4.9 to 1.55 points (`perf/speed_verified.md`). On the same plan, Owl scores 0.60 and 0.675 on two banks.
   - With the safe set, checked figures arrive at 9.4 s against 4.1 s.
   - Recommended: 1,000 once the safe set ships, 100 until then.
4. **Tail check: always, in the background, or on request.**
   - It costs 2.2 s at 100 paths and 12.8 s at 1,000 with the safe set, or 6.3 s and 68 s today.
   - Recommended: in the background after the checked figures at 100 paths; on request at 1,000 paths with today's Owl.
5. **Tail sets: one shared set or one per plan.**
   - A shared set, picked from the base plan, keeps comparisons paired.
   - Each plan's own set describes its tail exactly. They differ by at most about 1 path in 10.
   - Recommended: shared.
6. **Tail fraction choices for advisors.** Offer 5%, 10% and 20%, plus "full Owl on every path" for one chosen shock.
7. **The success tolerance** (2e-5 against Owl's 1e-6) and **the definition of `unfunded_rate`.**
8. **Out-of-scope plans.**
   - Route them to full Owl (correct but slower), or refuse them until parity.
   - Recommended: route them, with the form shown.
9. **Couples:** when, and whether R7's household cap splits pro rata.
10. **Contract.**
    - Bump `ENGINE_CONTRACT_VERSION` to put rule figures and tail measures on the single run.
    - Or keep them in the counterfactual records only.

## Sources and what was measured for this scope

- **Rules:** `replay_scope/rules/report.md`, with corrections from `replay_scope/verify_rules/verification.md`. Where they differ, the verification is used here: speed of rule plus band, median heirs and shortfall windows, and tail sets.
- **Tails:** no `tails/report.md` or `verify_tails/verification.md` was written to disk. Their numbers are taken from the outputs: `replay_scope/tails/out/{summary.txt, measures.txt, measures_R7.out, rank_table.txt, rank_rules.out, band.txt, extra.out, latency_*.json}` and `replay_scope/verify_tails/out/{vcheck.out, vnew.out, vextra.out, vshock_r7.out}`.
  - The verifier's re-computation matches the tails measures to within 0.064 points of the need. The gap is the 10-step bisection's resolution (section 3.1).
- **Review:** an adversarial review of this scope (`replay_scope/review_scope/`) found 19 issues. Each was checked against the outputs and corrected here.
  - Its new cells (demo_CA, torpedo_maxspend, seed 7331) show the same recall: 0.9-1.0.
  - Its p10 check shows that the bottom 10% alone does not give Owl's p10 exactly: it is off by up to 0.42% in 3 of 12 cells. The p10 window is used for that instead.
- **Code map:** `replay_scope/map/map.md`.
- **Earlier replay:** `perf/speed_verified.md`, GROUP replay.
- **Owl speed:** `integrate/docs/owl-coverage/README.md`.
- **New for this scope:** the end-to-end timing and accuracy of the whole proposed pipeline. Script: `replay_scope/scope/e2e.py`. Runners: `replay_scope/scope/run_f03.sh` and `run_today.sh`. Outputs: `replay_scope/scope/out/e2e_*.json` and `run.log`.
  - It differs from the verified method in three small ways. Each was checked against Owl truth in the 14 plan cells above:
    - The stress band is chosen with one replay at 0.98 x need, not a 10-step bisection. This is equivalent to within the bisection's 0.1% resolution.
    - The top 10% is ranked by the rule's heirs, not its sustainable spending.
    - Owl answers from the check are reused in the tail check.
  - All runs used the CPU lock. The repository was not modified.
