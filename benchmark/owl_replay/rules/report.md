# Proportional decision rules for the replay simulator: scoping report (single person)

## Bottom line

- **Recommended: R7 plus an Owl re-solve of a 2% band around the need.**
  - R7 applies Owl's balance shares, with the pre-tax outflow capped at Owl's ordinary-income level for that year.
  - R1 is the simpler and faster fallback (plain balance shares). It matches R7 to within 0.1 on success and p10, and is worse only on median heirs.
- **No rule alone closes the hindsight gap.** No rule that only sees the past matches Owl's per-path re-solve.
  - Every rule fails on some paths that Owl funds ("Owl-only" paths). Under R7 that is 50 of 4,200 path evaluations, against 72 for the fixed-dollar R0.
  - A rule almost never funds a path that Owl fails: once under R7, and that path is a tolerance tie.
  - Every Owl-only path sits within 1.6% below the need under R1 and R7 (1.9% under any proportional rule), and within 2.6% under R0.
- **Proportional rules (best: R1 and R7) tighten the spending-level figures.** Against Owl:
  - p10 sustainable spending error: from -2.4% (R0) to -0.7%;
  - shortfall-severity error: from +1.3 to +0.3 points;
  - success error: from -1.8 to -1.2 points.
- **They do not fix the optimized-minus-base gain.**
  - On demo with seed 2002, Owl shows +4.0 points; every rule shows +1.0 to +1.5.
  - Error over all 14 case x bank cells: mean absolute 0.9 to 1.25 points for every rule.
- **The 2% band re-solve fixes success, the gain and all three stress risks.** It re-solves with Owl every path the rule fails by less than 2% of the need: 3.9 paths per 100 on average, 11 at most. Against Owl, afterwards:
  - success is exact except the one tie (mean absolute error 0.04 points);
  - the gain is off by 0.07 points on average, 1.0 at most;
  - the healthcare, early-retirement and inflation risks match exactly in all 84 cells, when the same band is applied to each shocked replay.
- **Re-solving the top and bottom 10% (the question asked) is the wrong set for success.** Those paths are not where the rules disagree with Owl.
  - Re-solving the bottom 12% and top 10% leaves the success error unchanged.
  - It does tighten p10 sustainable spending, from -0.73% to -0.10% under R7.
  - It costs 22 paths per 100.
  - Best offered as an option the advisor can turn on (section 4).
- **Speed (demo, all seven figures per plan, one process):** Owl as committed takes 32 s at 100 paths on 4 threads.

  | | 100 paths | 1,000 paths |
  |---|---|---|
  | R7 | 1.0 s | 1.8 s |
  | R1 | 0.6 s | 1.2 to 1.3 s |
  | R0 | 0.4 s | 0.8 to 1.0 s |

  The band adds Owl solves for about 4% of the paths. That is an estimated 1 s at 100 paths and about 10 s at 1,000. Owl on every path is an estimated 3.5 to 6 minutes at 1,000 paths, extrapolated from its 200-path runs.
- **Median heirs is the one figure nothing cheap fixes.** R7 is a median 3.5% low (range -24% to +1%), because Owl's hindsight bequest re-optimizes every funded path. A re-solve set would have to cover most funded paths. Report it as the heirs under the rule, a conservative figure.

## 1. What was run

**Plans**
- *Optimized*: the plan `OwlCore.settle` produces. Owl's simulation pins only year 0 (commit and recourse, 1 year) and re-solves the rest of each path with hindsight.
- *Base*: the plan as it stands, with zero Roth conversions pinned in every year.

**Ground truth**
- Owl as committed: `OwlCore.simulate`, unmodified, with stress included. It was run once per case, plan and bank and saved to disk.
- Per path it records:
  - maxSpending, which gives sustainable spending and success (Owl's test: spending at least the need, within 1e-6);
  - maxBequest at the need on funded paths, which gives heirs;
  - the three stresses on the first quarter of the paths (25 of 100, or 50 of 200).

**Cases and banks**
- 7 single-person cases: demo, widow72_FL, modest_single, torpedo_single, late_claim_62_70, other_inc_single, demo_ns58.
- 2 banks:
  - `owl-mc-v0` (100 paths, seed 1001; "mc100");
  - an out-of-sample bank of 200 paths with seed 2002 ("s2002x200").
- In all: 7 cases x 2 plans x 2 banks = 28 cells per rule, and 4,200 path evaluations per rule.

**Replay**
- Each rule runs vectorized over all paths, year by year, through the prototype's replay of Owl's tax rows:
  - federal brackets and the senior deduction;
  - Social Security taxability;
  - capital-gains stacking and NIIT;
  - the 10% early-withdrawal penalty before 59 1/2;
  - state tax;
  - Medicare and IRMAA on the MAGI from two years earlier;
  - Owl's carryover row.
- The file is a copy of the prototype loop. Its only change: the case's other income now counts toward income and cash.

**The seven figures** are computed exactly as `core.simulate` defines them.
- Sustainable spending uses the cheap bisection: 10 steps on the failing paths only, from 0 to the need. When fewer paths fail than the 10th percentile needs, the funded paths are also bisected, from the need to twice the need.
- The stress sets are the same first quarter of the paths. Each stress shock:
  - healthcare: medical costs rise 2% a year faster;
  - early retirement: stock returns are 5 points lower for the first 10 years;
  - inflation: inflation is 2 points higher every year.

## 2. The rules, defined precisely

**Common frame (year n, one path).** Each rule decides year n from what is known at the start of year n:
- the start-of-year balances b = (b0 taxable, b1 tax-deferred, b2 Roth, b3 HSA);
- the price index gamma_n, which is realized inflation through year n-1;
- the MAGI from year n-2;
- Owl's mean-rate solution of the plan for year n.

Notation:
- **Owl's mean-path solution.** It gives, for each year: the conversion xBar_n, the withdrawals wBar_jn, the balances bBar_jn, the deposit dBar_n and the price index gammaBar_n. OBar_n is the ordinary income G_n + e_n: wages, pre-tax withdrawals, conversions, taxable Social Security and other ordinary income, before the deduction. It is the same income measure that sets the bracket.
- s_n = gamma_n / gammaBar_n: the path's price level over the plan's.
- rmd = rho_n b1, the required minimum distribution.
- xmax: the plan's maxRothConversion in nominal dollars, or 0 for a plan with no conversions, such as the base plan.
- Need_n = need0 gamma_n xi_n / xi_0, where xi is the spending profile.
- **Shares.** fx_n = xBar_n / bBar1_n and fw_jn = wBar_jn / bBar_jn, clipped to [0, 1]. A share is 1 where Owl draws from an account it shows as empty. m_jn = wBar_jn / sum_j wBar_jn is Owl's withdrawal mix.

**No rule sees later years.** The year's tax bill is settled within the year, as in Owl's cash-flow row. It therefore includes interest the taxable account earns that year. That interest is the only within-year quantity any rule reads; a real deployment would know it when the tax is settled.

Every rule ends the year in the same way:
- **Surplus.** Cash after tax above the need goes to taxable as a deposit d. The deposit is solved from d = cash(d) - Need_n, in 3 fixed-point steps, because the deposit itself earns the year's interest.
- **Failure.** A path fails in the first year that spending falls below Need_n (1 - 1e-3).
- **Fallback F(w, x).** It enforces the RMD (rmd <= w1 <= b1 - x). It then draws the smallest extra amount E that brings cash after tax up to Need_n, to within $0.50. The secant method runs inside a bracket and falls back to bisection when a step leaves it. E is taken in order from taxable, tax-deferred, Roth, then HSA, each up to its remaining balance.

| rule | conversion x | withdrawals w | shortfall | why it was tested |
|---|---|---|---|---|
| **R0** fixed real dollars | min(xBar_n s_n, b1) | min(wBar_jn s_n, b_j); RMD enforced | F, taxable then tax-deferred then Roth (the prototype's loop, unchanged) | the prototype; must reproduce the prior figures |
| R0n | as R0 | as R0 | F, with HSA last | R0 on the new solver; a check that the solver is equivalent |
| **R1** balance shares | min(fx_n b1, xmax) | fw_jn b_j, with w1 <= b1 - x | F | proportional decisions: each account moves as Owl's share of it |
| **R2** need-driven, Owl's mix | min(xBar_n s_n, b1) | total E solved so cash after tax = Need_n; w_j = min(m_jn E, b_j); what an account cannot pay passes down the fallback order; w1 >= rmd | built in | spending-led, keeps Owl's source mix |
| **R3** bracket target | min(xmax, max(0, P1 - w1)) | P1 = the pre-tax outflow (w1 + x) at which ordinary income reaches OBar_n s_n, bounded below by the RMD and above by b1. The need is funded from pre-tax up to P1 (none beyond the RMD before 59 1/2), then taxable, Roth and HSA, then pre-tax beyond P1. Three alternations between the target and the need. | built in | Owl as a bracket filler |
| **R4** | R3, also capped at fx_n b1 | as R3 | built in | R3 with the share cap |
| R5 (added) | the room left to the bracket target after R2's withdrawals, clipped to [0, min(xmax, fx_n b1)]; starts from min(xBar_n s_n, cap); three alternations | as R2 | built in | need-driven withdrawals plus bracket-filling conversion |
| R6 (added) | min(xmax, fx_n b1) | as R2 | built in | R2 with R1's conversion share |
| **R7 (added)** | R1's x, then cut (see below) | R1's w (with w1 >= rmd), then cut | F | R1 without its over-conversion after strong markets |

**R7 in full.** R7 starts from R1's x and w. It then solves for P1, the pre-tax outflow at which ordinary income reaches OBar_n s_n, given R1's other withdrawals.
- Let over = max(0, w1 + x - max(P1, rmd)).
- Cut the conversion first: x <- x - min(over, x).
- Cut the pre-tax withdrawal with what remains, never below the RMD.
- Run F.

**Why R7 was added.** Under R1 the conversion and the pre-tax withdrawal grow with b1. After strong markets that pushes ordinary income above Owl's planned real level, into brackets and IRMAA tiers that Owl's plan avoided. The cap removes that excess and never binds on weak paths. R7 lowers R1's median-heirs error from -6.9% to -3.5% and cuts Owl-only paths from 52 to 50. It costs 1.6 times R1's time.

**Why R3 and R4 fail.** They fail the basic test of reproducing Owl on its own mean path. The rule funds spending from pre-tax first, which uses up the bracket room that Owl fills with conversions. On demo they convert $86k against Owl's $190k, and on the optimized plans they lose 2 to 8% of mean-path heirs.

## 3. Results

Signed errors are rule minus Owl. Success, the risks and shortfall are in points; spending and heirs are in percent.

### 3.1 Summary over all 28 case x plan x bank cells

#### Summary per rule over every case x plan x bank

Signed figures are rule minus Owl. Success and risks in points; spending, heirs in %. 7 cases x 2 plans x 2 banks = 28 rows.

Heirs: rows where Owl's median heirs is under $20k are left out (modest base on mc100: $787; demo_ns58: $0), since a median that sits on the zero-heirs mass is not a meaningful percentage.

| rule | success err (pts): mean signed, mean abs, max abs | paths Owl-only / rule-only | gain err (pts): mean abs, max abs | sust. p10 err %: mean, worst | median heirs err %: median, range | shortfall err (pts): mean | stress err (pts): mean abs, max abs |
|---|---|---|---|---|---|---|---|
| R0 | -1.80, 1.80, 6.0 | 72 / 0 | 0.89, 3.0 | -2.41, -3.92 | -5.0, -73.4 to -1.1 | +1.27 | 2.21, 16 |
| R0n | -1.80, 1.80, 6.0 | 72 / 0 | 0.89, 3.0 | -2.41, -3.92 | -5.0, -73.4 to -1.1 | +1.27 | 2.21, 16 |
| R1 | -1.21, 1.29, 4.0 | 52 / 1 | 1.00, 3.0 | -0.75, -1.66 | -6.9, -24.6 to +1.2 | +0.31 | 1.79, 16 |
| R2 | -1.70, 1.70, 7.0 | 67 / 0 | 1.11, 2.5 | -0.80, -2.05 | -6.7, -30.3 to +1.5 | +0.23 | 2.26, 20 |
| R3 | -1.48, 1.48, 6.0 | 59 / 1 | 1.25, 3.0 | -1.50, -2.75 | -8.6, -40.9 to +4.1 | +0.75 | 1.83, 16 |
| R4 | -1.41, 1.41, 6.0 | 57 / 1 | 1.11, 3.0 | -1.29, -2.65 | -8.2, -40.4 to +4.1 | +0.67 | 1.79, 16 |
| R5 | -1.43, 1.43, 7.0 | 57 / 0 | 0.93, 4.0 | -0.75, -1.63 | -4.5, -30.3 to +1.5 | +0.24 | 2.10, 20 |
| R6 | -1.57, 1.57, 7.0 | 63 / 0 | 1.21, 4.0 | -0.75, -1.63 | -4.9, -30.3 to +1.5 | +0.22 | 2.14, 20 |
| R7 | -1.14, 1.21, 4.0 | 50 / 1 | 1.00, 3.0 | -0.73, -1.64 | -3.5, -24.4 to +1.4 | +0.31 | 1.71, 16 |

### 3.2 Success and path-level agreement

Disagreements run almost entirely one way, as they must for a rule that cannot see ahead: the rule fails where Owl, with hindsight, funds. The figure in parentheses is "Owl-only paths / rule-only paths".

There are only two rule-only paths:
- one under R1 and R7: demo_ns58 optimized, mc100, where Owl's re-solve is 0.04% short of the need;
- one under R3 and R4: late_claim base, mc100, where Owl is 0.08% short.

Owl's success test allows 1e-6, so Owl counts both paths as failing. The replay's test allows 1e-3, so the rules count them as funded. Both are tolerance ties, not decision differences.

#### Probability of success, mc100: rule (Owl-only paths / rule-only paths)

| case | plan | Owl | R0 | R0n | R1 | R2 | R3 | R4 | R5 | R6 | R7 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| demo | optimized | 0.600 | 0.600 (0/0) | 0.600 (0/0) | 0.600 (0/0) | 0.600 (0/0) | 0.600 (0/0) | 0.600 (0/0) | 0.600 (0/0) | 0.600 (0/0) | 0.600 (0/0) |
| demo | base | 0.590 | 0.590 (0/0) | 0.590 (0/0) | 0.590 (0/0) | 0.580 (1/0) | 0.590 (0/0) | 0.590 (0/0) | 0.580 (1/0) | 0.580 (1/0) | 0.590 (0/0) |
| widow72 | optimized | 0.840 | 0.790 (5/0) | 0.790 (5/0) | 0.800 (4/0) | 0.790 (5/0) | 0.780 (6/0) | 0.780 (6/0) | 0.810 (3/0) | 0.810 (3/0) | 0.800 (4/0) |
| widow72 | base | 0.840 | 0.780 (6/0) | 0.780 (6/0) | 0.810 (3/0) | 0.770 (7/0) | 0.780 (6/0) | 0.780 (6/0) | 0.770 (7/0) | 0.770 (7/0) | 0.810 (3/0) |
| modest | optimized | 0.550 | 0.530 (2/0) | 0.530 (2/0) | 0.530 (2/0) | 0.530 (2/0) | 0.530 (2/0) | 0.530 (2/0) | 0.530 (2/0) | 0.530 (2/0) | 0.530 (2/0) |
| modest | base | 0.530 | 0.530 (0/0) | 0.530 (0/0) | 0.530 (0/0) | 0.520 (1/0) | 0.530 (0/0) | 0.530 (0/0) | 0.520 (1/0) | 0.520 (1/0) | 0.530 (0/0) |
| torpedo | optimized | 0.660 | 0.640 (2/0) | 0.640 (2/0) | 0.640 (2/0) | 0.640 (2/0) | 0.630 (3/0) | 0.640 (2/0) | 0.640 (2/0) | 0.640 (2/0) | 0.640 (2/0) |
| torpedo | base | 0.640 | 0.600 (4/0) | 0.600 (4/0) | 0.620 (2/0) | 0.620 (2/0) | 0.630 (1/0) | 0.630 (1/0) | 0.620 (2/0) | 0.620 (2/0) | 0.630 (1/0) |
| late_claim | optimized | 0.640 | 0.600 (4/0) | 0.600 (4/0) | 0.600 (4/0) | 0.600 (4/0) | 0.600 (4/0) | 0.600 (4/0) | 0.610 (3/0) | 0.590 (5/0) | 0.610 (3/0) |
| late_claim | base | 0.580 | 0.540 (4/0) | 0.540 (4/0) | 0.570 (1/0) | 0.560 (2/0) | 0.570 (2/1) | 0.570 (2/1) | 0.560 (2/0) | 0.560 (2/0) | 0.570 (1/0) |
| other_inc | optimized | 0.670 | 0.660 (1/0) | 0.660 (1/0) | 0.670 (0/0) | 0.650 (2/0) | 0.650 (2/0) | 0.660 (1/0) | 0.670 (0/0) | 0.670 (0/0) | 0.670 (0/0) |
| other_inc | base | 0.670 | 0.660 (1/0) | 0.660 (1/0) | 0.670 (0/0) | 0.670 (0/0) | 0.670 (0/0) | 0.670 (0/0) | 0.670 (0/0) | 0.670 (0/0) | 0.670 (0/0) |
| demo_ns58 | optimized | 0.310 | 0.310 (0/0) | 0.310 (0/0) | 0.320 (0/1) | 0.310 (0/0) | 0.310 (0/0) | 0.310 (0/0) | 0.310 (0/0) | 0.310 (0/0) | 0.320 (0/1) |
| demo_ns58 | base | 0.310 | 0.310 (0/0) | 0.310 (0/0) | 0.310 (0/0) | 0.310 (0/0) | 0.310 (0/0) | 0.310 (0/0) | 0.310 (0/0) | 0.310 (0/0) | 0.310 (0/0) |

#### Probability of success, s2002x200: rule (Owl-only paths / rule-only paths)

| case | plan | Owl | R0 | R0n | R1 | R2 | R3 | R4 | R5 | R6 | R7 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| demo | optimized | 0.675 | 0.645 (6/0) | 0.645 (6/0) | 0.645 (6/0) | 0.650 (5/0) | 0.645 (6/0) | 0.645 (6/0) | 0.650 (5/0) | 0.650 (5/0) | 0.645 (6/0) |
| demo | base | 0.635 | 0.635 (0/0) | 0.635 (0/0) | 0.635 (0/0) | 0.635 (0/0) | 0.635 (0/0) | 0.635 (0/0) | 0.635 (0/0) | 0.635 (0/0) | 0.635 (0/0) |
| widow72 | optimized | 0.830 | 0.815 (3/0) | 0.815 (3/0) | 0.820 (2/0) | 0.815 (3/0) | 0.815 (3/0) | 0.815 (3/0) | 0.820 (2/0) | 0.820 (2/0) | 0.820 (2/0) |
| widow72 | base | 0.830 | 0.815 (3/0) | 0.815 (3/0) | 0.825 (1/0) | 0.815 (3/0) | 0.815 (3/0) | 0.815 (3/0) | 0.815 (3/0) | 0.815 (3/0) | 0.825 (1/0) |
| modest | optimized | 0.620 | 0.595 (5/0) | 0.595 (5/0) | 0.595 (5/0) | 0.595 (5/0) | 0.595 (5/0) | 0.595 (5/0) | 0.595 (5/0) | 0.595 (5/0) | 0.595 (5/0) |
| modest | base | 0.610 | 0.595 (3/0) | 0.595 (3/0) | 0.590 (4/0) | 0.595 (3/0) | 0.600 (2/0) | 0.600 (2/0) | 0.595 (3/0) | 0.595 (3/0) | 0.590 (4/0) |
| torpedo | optimized | 0.655 | 0.645 (2/0) | 0.645 (2/0) | 0.645 (2/0) | 0.635 (4/0) | 0.640 (3/0) | 0.640 (3/0) | 0.650 (1/0) | 0.640 (3/0) | 0.645 (2/0) |
| torpedo | base | 0.640 | 0.630 (2/0) | 0.630 (2/0) | 0.635 (1/0) | 0.640 (0/0) | 0.635 (1/0) | 0.635 (1/0) | 0.640 (0/0) | 0.640 (0/0) | 0.635 (1/0) |
| late_claim | optimized | 0.620 | 0.600 (4/0) | 0.600 (4/0) | 0.595 (5/0) | 0.590 (6/0) | 0.600 (4/0) | 0.600 (4/0) | 0.595 (5/0) | 0.590 (6/0) | 0.595 (5/0) |
| late_claim | base | 0.600 | 0.555 (9/0) | 0.555 (9/0) | 0.590 (2/0) | 0.575 (5/0) | 0.590 (2/0) | 0.590 (2/0) | 0.575 (5/0) | 0.575 (5/0) | 0.590 (2/0) |
| other_inc | optimized | 0.670 | 0.660 (2/0) | 0.660 (2/0) | 0.660 (2/0) | 0.660 (2/0) | 0.660 (2/0) | 0.660 (2/0) | 0.660 (2/0) | 0.655 (3/0) | 0.660 (2/0) |
| other_inc | base | 0.670 | 0.660 (2/0) | 0.660 (2/0) | 0.660 (2/0) | 0.665 (1/0) | 0.670 (0/0) | 0.670 (0/0) | 0.665 (1/0) | 0.665 (1/0) | 0.660 (2/0) |
| demo_ns58 | optimized | 0.485 | 0.475 (2/0) | 0.475 (2/0) | 0.475 (2/0) | 0.475 (2/0) | 0.475 (2/0) | 0.475 (2/0) | 0.475 (2/0) | 0.475 (2/0) | 0.475 (2/0) |
| demo_ns58 | base | 0.470 | 0.470 (0/0) | 0.470 (0/0) | 0.470 (0/0) | 0.470 (0/0) | 0.470 (0/0) | 0.470 (0/0) | 0.470 (0/0) | 0.470 (0/0) | 0.470 (0/0) |

### 3.3 Optimized-minus-base success gain

#### Optimized minus base gain in success (points): Owl, then each rule

| case | bank | Owl | R0 | R0n | R1 | R2 | R3 | R4 | R5 | R6 | R7 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| demo | mc100 | +1.0 | +1.0 | +1.0 | +1.0 | +2.0 | +1.0 | +1.0 | +2.0 | +2.0 | +1.0 |
| demo | s2002x200 | +4.0 | +1.0 | +1.0 | +1.0 | +1.5 | +1.0 | +1.0 | +1.5 | +1.5 | +1.0 |
| widow72 | mc100 | +0.0 | +1.0 | +1.0 | -1.0 | +2.0 | +0.0 | +0.0 | +4.0 | +4.0 | -1.0 |
| widow72 | s2002x200 | +0.0 | +0.0 | +0.0 | -0.5 | +0.0 | +0.0 | +0.0 | +0.5 | +0.5 | -0.5 |
| modest | mc100 | +2.0 | +0.0 | +0.0 | +0.0 | +1.0 | +0.0 | +0.0 | +1.0 | +1.0 | +0.0 |
| modest | s2002x200 | +1.0 | +0.0 | +0.0 | +0.5 | +0.0 | -0.5 | -0.5 | +0.0 | +0.0 | +0.5 |
| torpedo | mc100 | +2.0 | +4.0 | +4.0 | +2.0 | +2.0 | +0.0 | +1.0 | +2.0 | +2.0 | +1.0 |
| torpedo | s2002x200 | +1.5 | +1.5 | +1.5 | +1.0 | -0.5 | +0.5 | +0.5 | +1.0 | +0.0 | +1.0 |
| late_claim | mc100 | +6.0 | +6.0 | +6.0 | +3.0 | +4.0 | +3.0 | +3.0 | +5.0 | +3.0 | +4.0 |
| late_claim | s2002x200 | +2.0 | +4.5 | +4.5 | +0.5 | +1.5 | +1.0 | +1.0 | +2.0 | +1.5 | +0.5 |
| other_inc | mc100 | +0.0 | +0.0 | +0.0 | +0.0 | -2.0 | -2.0 | -1.0 | +0.0 | +0.0 | +0.0 |
| other_inc | s2002x200 | +0.0 | +0.0 | +0.0 | +0.0 | -0.5 | -1.0 | -1.0 | -0.5 | -1.0 | +0.0 |
| demo_ns58 | mc100 | +0.0 | +0.0 | +0.0 | +1.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +1.0 |
| demo_ns58 | s2002x200 | +1.5 | +0.5 | +0.5 | +0.5 | +0.5 | +0.5 | +0.5 | +0.5 | +0.5 | +0.5 |

**No rule alone tracks the gain better than R0.** Mean absolute error is 0.89 points for R0 and 1.00 for R7.

**The band re-solve does track it** (section 4). The gain is the figure the advisor uses to compare strategies. It is also the figure most sensitive to the hindsight gap: on demo with seed 2002, Owl's optimized plan funds 5 to 6 paths that the rules lose.

### 3.4 p10 sustainable spending, median heirs, shortfall severity

#### Sustainable spending p10: Owl ($), rule error (%)

| case | plan | bank | Owl | R0 | R0n | R1 | R2 | R3 | R4 | R5 | R6 | R7 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| demo | optimized | mc100 | 45,621 | -3.1% | -3.1% | -1.7% | -1.6% | -2.5% | -2.2% | -1.6% | -1.6% | -1.6% |
| demo | optimized | s2002x200 | 45,391 | -3.1% | -3.1% | -1.3% | -1.4% | -2.4% | -1.8% | -1.4% | -1.4% | -1.2% |
| demo | base | mc100 | 44,835 | -2.4% | -2.4% | -0.6% | -0.7% | -0.9% | -0.9% | -0.7% | -0.7% | -0.6% |
| demo | base | s2002x200 | 44,878 | -2.8% | -2.8% | -0.9% | -0.9% | -1.2% | -1.2% | -0.9% | -0.9% | -0.9% |
| widow72 | optimized | mc100 | 56,274 | -1.8% | -1.8% | -1.2% | -1.8% | -2.0% | -2.0% | -1.2% | -1.2% | -1.2% |
| widow72 | optimized | s2002x200 | 57,050 | -2.1% | -2.1% | -1.6% | -2.0% | -2.7% | -2.7% | -1.6% | -1.6% | -1.6% |
| widow72 | base | mc100 | 56,060 | -1.8% | -1.8% | -0.5% | -1.3% | -1.8% | -1.8% | -1.3% | -1.3% | -0.5% |
| widow72 | base | s2002x200 | 56,652 | -2.2% | -2.2% | -0.6% | -1.4% | -2.1% | -2.1% | -1.4% | -1.4% | -0.6% |
| modest | optimized | mc100 | 30,601 | -3.0% | -3.0% | -0.7% | -0.9% | -2.5% | -1.9% | -0.8% | -0.8% | -0.7% |
| modest | optimized | s2002x200 | 30,904 | -3.2% | -3.2% | -0.9% | -0.8% | -2.7% | -1.6% | -0.6% | -0.6% | -0.8% |
| modest | base | mc100 | 30,546 | -2.8% | -2.8% | -0.9% | -0.9% | -1.6% | -1.6% | -0.9% | -0.9% | -0.9% |
| modest | base | s2002x200 | 30,855 | -3.0% | -3.0% | -0.8% | -0.5% | -1.1% | -1.1% | -0.5% | -0.5% | -0.8% |
| torpedo | optimized | mc100 | 55,916 | -1.3% | -1.3% | -0.7% | -0.8% | -1.1% | -0.8% | -0.7% | -0.7% | -0.7% |
| torpedo | optimized | s2002x200 | 54,319 | -1.6% | -1.6% | -0.8% | -0.7% | -1.2% | -0.9% | -0.8% | -0.8% | -0.8% |
| torpedo | base | mc100 | 55,587 | -1.4% | -1.4% | -0.3% | -0.2% | -0.5% | -0.5% | -0.2% | -0.2% | -0.3% |
| torpedo | base | s2002x200 | 54,019 | -1.7% | -1.7% | -0.4% | -0.3% | -0.7% | -0.7% | -0.3% | -0.3% | -0.3% |
| late_claim | optimized | mc100 | 43,004 | -1.3% | -1.3% | -0.5% | -0.3% | -1.0% | -0.8% | -0.2% | -0.2% | -0.5% |
| late_claim | optimized | s2002x200 | 40,199 | -1.3% | -1.3% | -0.2% | -0.2% | -0.9% | -0.7% | -0.2% | -0.2% | -0.2% |
| late_claim | base | mc100 | 42,853 | -2.1% | -2.1% | -0.2% | -0.1% | -0.0% | -0.0% | -0.1% | -0.1% | -0.2% |
| late_claim | base | s2002x200 | 40,108 | -2.4% | -2.4% | -0.5% | -0.3% | -0.5% | -0.5% | -0.3% | -0.3% | -0.5% |
| other_inc | optimized | mc100 | 27,711 | -2.4% | -2.4% | -1.1% | -1.0% | -2.0% | -1.2% | -0.9% | -0.9% | -1.0% |
| other_inc | optimized | s2002x200 | 27,636 | -2.4% | -2.4% | -1.0% | -0.8% | -1.9% | -1.0% | -0.8% | -0.8% | -0.9% |
| other_inc | base | mc100 | 27,633 | -2.5% | -2.5% | -0.7% | -0.4% | -0.6% | -0.6% | -0.4% | -0.4% | -0.6% |
| other_inc | base | s2002x200 | 27,570 | -2.3% | -2.3% | -0.5% | -0.4% | -0.6% | -0.6% | -0.4% | -0.4% | -0.5% |
| demo_ns58 | optimized | mc100 | 45,622 | -3.9% | -3.9% | -1.1% | -1.1% | -2.5% | -2.2% | -1.1% | -1.1% | -1.1% |
| demo_ns58 | optimized | s2002x200 | 45,391 | -3.9% | -3.9% | -0.8% | -1.0% | -2.4% | -1.9% | -1.0% | -1.0% | -0.7% |
| demo_ns58 | base | mc100 | 44,835 | -2.7% | -2.7% | -0.0% | -0.0% | -1.1% | -1.1% | -0.0% | -0.0% | -0.0% |
| demo_ns58 | base | s2002x200 | 44,878 | -3.1% | -3.1% | -0.3% | -0.2% | -1.6% | -1.6% | -0.2% | -0.2% | -0.3% |

#### Median net to heirs: Owl ($), rule error (%)

| case | plan | bank | Owl | R0 | R0n | R1 | R2 | R3 | R4 | R5 | R6 | R7 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| demo | optimized | mc100 | 115,693 | -21.6% | -21.6% | -19.2% | -22.0% | -24.0% | -24.4% | -21.8% | -21.9% | -24.0% |
| demo | optimized | s2002x200 | 275,143 | -2.7% | -2.7% | -1.8% | -2.5% | -3.4% | -3.4% | -2.7% | -2.4% | -1.7% |
| demo | base | mc100 | 65,962 | -19.8% | -19.8% | -21.4% | -30.3% | -25.8% | -25.8% | -30.3% | -30.3% | -21.5% |
| demo | base | s2002x200 | 240,544 | -1.3% | -1.3% | -3.1% | -1.8% | -2.0% | -2.0% | -1.8% | -1.8% | -1.7% |
| widow72 | optimized | mc100 | 236,550 | -4.6% | -4.6% | -3.2% | -4.5% | -8.8% | -8.8% | -3.9% | -4.5% | -3.2% |
| widow72 | optimized | s2002x200 | 381,100 | -2.4% | -2.4% | -1.9% | -2.3% | -9.9% | -9.9% | -2.3% | -2.4% | -2.4% |
| widow72 | base | mc100 | 217,059 | -2.6% | -2.6% | -0.2% | -4.8% | -1.7% | -1.7% | -4.8% | -4.8% | +0.9% |
| widow72 | base | s2002x200 | 342,081 | -1.1% | -1.1% | +1.2% | -0.6% | -0.7% | -0.7% | -0.6% | -0.6% | +1.4% |
| modest | optimized | mc100 | 9,010 | +28.5% | +28.5% | -0.2% | +38.5% | -9.9% | -9.9% | +43.4% | +30.8% | +32.3% |
| modest | optimized | s2002x200 | 53,274 | -5.3% | -5.3% | -9.2% | -4.8% | -12.6% | -12.5% | -4.2% | -5.0% | -5.6% |
| modest | base | mc100 | 787 | +1121.2% | +1121.3% | +1130.6% | +640.3% | +1105.6% | +1105.6% | +640.3% | +640.3% | +1311.0% |
| modest | base | s2002x200 | 46,053 | -4.1% | -4.1% | -11.1% | -4.2% | -0.9% | -0.9% | -4.2% | -4.2% | -7.0% |
| torpedo | optimized | mc100 | 57,095 | -6.0% | -6.0% | -7.5% | -6.9% | -10.6% | -10.6% | -5.5% | -6.7% | -7.0% |
| torpedo | optimized | s2002x200 | 121,451 | -3.6% | -3.6% | -4.1% | -6.5% | -8.5% | -8.5% | -2.5% | -3.1% | -3.5% |
| torpedo | base | mc100 | 48,582 | -18.1% | -18.1% | -8.1% | -19.1% | -1.7% | -1.7% | -19.1% | -19.1% | -4.2% |
| torpedo | base | s2002x200 | 102,185 | -7.6% | -7.6% | -2.7% | +1.5% | +2.2% | +2.2% | +1.5% | +1.5% | -0.3% |
| late_claim | optimized | mc100 | 62,849 | -27.2% | -27.2% | -24.6% | -23.8% | -40.9% | -40.4% | -24.5% | -27.5% | -24.4% |
| late_claim | optimized | s2002x200 | 98,886 | -18.8% | -18.8% | -18.3% | -22.6% | -27.6% | -27.5% | -18.8% | -27.1% | -18.6% |
| late_claim | base | mc100 | 31,998 | -73.4% | -73.4% | -7.3% | -7.0% | -2.4% | -2.4% | -7.0% | -7.0% | -7.3% |
| late_claim | base | s2002x200 | 58,221 | -34.3% | -34.3% | -7.7% | -24.7% | +4.1% | +4.1% | -24.7% | -24.7% | -6.6% |
| other_inc | optimized | mc100 | 70,371 | -5.3% | -5.2% | -6.5% | -11.9% | -9.7% | -8.0% | -2.0% | -3.1% | -2.8% |
| other_inc | optimized | s2002x200 | 82,452 | -3.1% | -3.1% | -3.8% | -1.2% | -5.8% | -5.7% | -1.3% | -3.3% | -3.5% |
| other_inc | base | mc100 | 65,387 | -4.7% | -4.7% | -7.7% | -9.4% | -9.4% | -9.4% | -9.4% | -9.4% | -1.6% |
| other_inc | base | s2002x200 | 76,320 | -3.7% | -3.7% | -3.4% | -9.0% | -8.7% | -8.7% | -9.0% | -9.0% | +0.1% |
| demo_ns58 | optimized | mc100 | 0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| demo_ns58 | optimized | s2002x200 | 0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| demo_ns58 | base | mc100 | 0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| demo_ns58 | base | s2002x200 | 0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |

Leave out the modest base row on mc100 when reading the heirs percentages (Owl's median is $787) and every demo_ns58 row (median $0). In the remaining rows the median heirs falls on a path close to the success boundary, so heirs there are small and percentage errors are magnified. The rows most affected are demo on mc100 and late_claim, where success is 0.58 to 0.64.

#### Shortfall severity: Owl, rule minus Owl (points)

| case | plan | bank | Owl | R0 | R0n | R1 | R2 | R3 | R4 | R5 | R6 | R7 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| demo | optimized | mc100 | 0.084 | +2.6 | +2.6 | +1.5 | +1.5 | +2.2 | +1.9 | +1.5 | +1.5 | +1.5 |
| demo | optimized | s2002x200 | 0.076 | +1.8 | +1.8 | +1.0 | +1.0 | +1.7 | +1.4 | +1.0 | +1.0 | +1.0 |
| demo | base | mc100 | 0.098 | +1.7 | +1.7 | +0.6 | +0.7 | +0.9 | +0.9 | +0.7 | +0.7 | +0.7 |
| demo | base | s2002x200 | 0.083 | +1.8 | +1.8 | +0.9 | +0.9 | +1.0 | +1.0 | +0.9 | +0.9 | +0.9 |
| widow72 | optimized | mc100 | 0.078 | -0.0 | -0.0 | -0.3 | -0.0 | -0.1 | -0.1 | -0.0 | -0.0 | -0.3 |
| widow72 | optimized | s2002x200 | 0.076 | +0.4 | +0.4 | +0.0 | +0.4 | +0.8 | +0.8 | +0.1 | +0.1 | +0.1 |
| widow72 | base | mc100 | 0.085 | -0.6 | -0.6 | -1.0 | -1.5 | -0.6 | -0.6 | -1.5 | -1.5 | -1.0 |
| widow72 | base | s2002x200 | 0.081 | +0.4 | +0.4 | +0.0 | -0.4 | +0.3 | +0.3 | -0.4 | -0.4 | -0.1 |
| modest | optimized | mc100 | 0.081 | +1.7 | +1.7 | +0.1 | +0.1 | +1.3 | +1.1 | +0.0 | +0.0 | +0.1 |
| modest | optimized | s2002x200 | 0.084 | +1.7 | +1.7 | +0.3 | +0.4 | +1.4 | +1.2 | +0.2 | +0.2 | +0.3 |
| modest | base | mc100 | 0.073 | +2.4 | +2.4 | +1.0 | +0.7 | +1.5 | +1.5 | +0.7 | +0.7 | +1.0 |
| modest | base | s2002x200 | 0.083 | +1.7 | +1.7 | +0.4 | +0.4 | +1.1 | +1.1 | +0.4 | +0.4 | +0.4 |
| torpedo | optimized | mc100 | 0.041 | +0.5 | +0.5 | +0.3 | +0.2 | +0.1 | +0.3 | +0.2 | +0.2 | +0.3 |
| torpedo | optimized | s2002x200 | 0.072 | +0.9 | +0.9 | +0.2 | +0.3 | +0.7 | +0.5 | +0.5 | +0.2 | +0.2 |
| torpedo | base | mc100 | 0.044 | +0.4 | +0.4 | -0.4 | -0.3 | -0.1 | -0.1 | -0.3 | -0.3 | -0.2 |
| torpedo | base | s2002x200 | 0.072 | +1.2 | +1.2 | +0.3 | +0.5 | +0.5 | +0.5 | +0.5 | +0.5 | +0.3 |
| late_claim | optimized | mc100 | 0.057 | -0.4 | -0.4 | -0.8 | -0.9 | -0.2 | -0.2 | -0.9 | -0.9 | -0.7 |
| late_claim | optimized | s2002x200 | 0.082 | +0.7 | +0.7 | -0.2 | -0.3 | +0.8 | +0.3 | -0.3 | -0.4 | -0.2 |
| late_claim | base | mc100 | 0.049 | +0.4 | +0.4 | +0.1 | -0.3 | -0.1 | -0.1 | -0.3 | -0.3 | +0.1 |
| late_claim | base | s2002x200 | 0.083 | +1.6 | +1.6 | +0.2 | +0.1 | +0.3 | +0.3 | +0.1 | +0.1 | +0.2 |
| other_inc | optimized | mc100 | 0.081 | +1.7 | +1.7 | +0.7 | +0.4 | +1.2 | +0.8 | +0.6 | +0.6 | +0.7 |
| other_inc | optimized | s2002x200 | 0.070 | +1.2 | +1.2 | +0.4 | +0.3 | +0.9 | +0.6 | +0.4 | +0.3 | +0.3 |
| other_inc | base | mc100 | 0.083 | +1.7 | +1.7 | +0.6 | +0.4 | +0.5 | +0.5 | +0.4 | +0.4 | +0.6 |
| other_inc | base | s2002x200 | 0.071 | +1.2 | +1.2 | +0.4 | +0.2 | +0.3 | +0.3 | +0.2 | +0.2 | +0.3 |
| demo_ns58 | optimized | mc100 | 0.129 | +2.6 | +2.6 | +0.8 | +0.8 | +1.2 | +1.2 | +0.8 | +0.8 | +0.8 |
| demo_ns58 | optimized | s2002x200 | 0.140 | +2.5 | +2.5 | +0.9 | +0.8 | +1.7 | +1.7 | +0.9 | +0.9 | +0.8 |
| demo_ns58 | base | mc100 | 0.139 | +1.9 | +1.9 | +0.2 | +0.1 | +0.8 | +0.8 | +0.1 | +0.1 | +0.2 |
| demo_ns58 | base | s2002x200 | 0.152 | +1.6 | +1.6 | +0.2 | +0.0 | +0.8 | +0.8 | +0.0 | +0.0 | +0.1 |

### 3.5 Stress risks (the 3 stresses on the first quarter of the paths)

On mc100 each stress set has 25 paths, so one path is 4 points. Most cells are 0 or +/-1 path. The largest error is demo base healthcare on mc100: Owl 0.04, rules 0.20 to 0.24 (4 to 5 more paths of 25). Owl re-optimizes withdrawals to absorb the extra medical cost on paths just above the need; a rule cannot.

#### Healthcare risk: Owl, rule minus Owl (points)

| case | plan | bank | Owl | R0 | R0n | R1 | R2 | R3 | R4 | R5 | R6 | R7 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| demo | optimized | mc100 | 0.00 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 |
| demo | optimized | s2002x200 | 0.02 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 |
| demo | base | mc100 | 0.04 | +16.0 | +16.0 | +16.0 | +20.0 | +16.0 | +16.0 | +20.0 | +20.0 | +16.0 |
| demo | base | s2002x200 | 0.02 | +0.0 | +0.0 | +0.0 | +2.0 | +0.0 | +0.0 | +2.0 | +2.0 | +0.0 |
| widow72 | optimized | mc100 | 0.00 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 |
| widow72 | optimized | s2002x200 | 0.00 | +0.0 | +0.0 | +0.0 | +0.0 | +2.0 | +2.0 | +0.0 | +0.0 | +0.0 |
| widow72 | base | mc100 | 0.00 | +4.0 | +4.0 | +0.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +0.0 |
| widow72 | base | s2002x200 | 0.00 | +2.0 | +2.0 | +0.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +0.0 |
| modest | optimized | mc100 | 0.04 | -4.0 | -4.0 | -4.0 | -4.0 | -4.0 | -4.0 | -4.0 | -4.0 | -4.0 |
| modest | optimized | s2002x200 | 0.02 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 |
| modest | base | mc100 | 0.00 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| modest | base | s2002x200 | 0.00 | +2.0 | +2.0 | +2.0 | +2.0 | +0.0 | +0.0 | +2.0 | +2.0 | +2.0 |
| torpedo | optimized | mc100 | 0.04 | -4.0 | -4.0 | -4.0 | -4.0 | -4.0 | -4.0 | -4.0 | -4.0 | -4.0 |
| torpedo | optimized | s2002x200 | 0.00 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | -2.0 | +0.0 |
| torpedo | base | mc100 | 0.00 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 |
| torpedo | base | s2002x200 | 0.00 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| late_claim | optimized | mc100 | 0.00 | +4.0 | +4.0 | +4.0 | +8.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 |
| late_claim | optimized | s2002x200 | 0.00 | +0.0 | +0.0 | +0.0 | -2.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| late_claim | base | mc100 | 0.00 | +8.0 | +8.0 | +8.0 | +8.0 | +8.0 | +8.0 | +8.0 | +8.0 | +8.0 |
| late_claim | base | s2002x200 | 0.02 | +0.0 | +0.0 | +2.0 | +0.0 | +2.0 | +2.0 | +0.0 | +0.0 | +2.0 |
| other_inc | optimized | mc100 | 0.08 | +4.0 | +4.0 | +4.0 | +4.0 | +0.0 | +4.0 | +4.0 | +4.0 | +4.0 |
| other_inc | optimized | s2002x200 | 0.08 | +0.0 | +0.0 | +0.0 | +0.0 | -2.0 | -2.0 | +0.0 | +2.0 | +0.0 |
| other_inc | base | mc100 | 0.08 | +4.0 | +4.0 | +4.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| other_inc | base | s2002x200 | 0.10 | -2.0 | -2.0 | -2.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | -2.0 |
| demo_ns58 | optimized | mc100 | 0.00 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| demo_ns58 | optimized | s2002x200 | 0.04 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 |
| demo_ns58 | base | mc100 | 0.00 | +0.0 | +0.0 | +4.0 | +4.0 | +0.0 | +0.0 | +4.0 | +4.0 | +0.0 |
| demo_ns58 | base | s2002x200 | 0.00 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |

#### Early-retirement risk: Owl, rule minus Owl (points)

| case | plan | bank | Owl | R0 | R0n | R1 | R2 | R3 | R4 | R5 | R6 | R7 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| demo | optimized | mc100 | 0.32 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| demo | optimized | s2002x200 | 0.22 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 |
| demo | base | mc100 | 0.32 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| demo | base | s2002x200 | 0.24 | +0.0 | +0.0 | +0.0 | +2.0 | +0.0 | +0.0 | +2.0 | +2.0 | +0.0 |
| widow72 | optimized | mc100 | 0.32 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 |
| widow72 | optimized | s2002x200 | 0.16 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 |
| widow72 | base | mc100 | 0.32 | +4.0 | +4.0 | +0.0 | +0.0 | +4.0 | +4.0 | +0.0 | +0.0 | +0.0 |
| widow72 | base | s2002x200 | 0.16 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 |
| modest | optimized | mc100 | 0.28 | -4.0 | -4.0 | -4.0 | -4.0 | -4.0 | -4.0 | -4.0 | -4.0 | -4.0 |
| modest | optimized | s2002x200 | 0.20 | +0.0 | +0.0 | -2.0 | +0.0 | +0.0 | +0.0 | -2.0 | -2.0 | -2.0 |
| modest | base | mc100 | 0.24 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| modest | base | s2002x200 | 0.18 | +0.0 | +0.0 | +2.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +2.0 |
| torpedo | optimized | mc100 | 0.20 | -4.0 | -4.0 | -4.0 | -4.0 | -4.0 | -4.0 | -4.0 | -4.0 | -4.0 |
| torpedo | optimized | s2002x200 | 0.14 | +2.0 | +2.0 | +4.0 | +2.0 | +2.0 | +2.0 | +2.0 | -0.0 | +2.0 |
| torpedo | base | mc100 | 0.16 | +4.0 | +4.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| torpedo | base | s2002x200 | 0.16 | +6.0 | +6.0 | +4.0 | +2.0 | +4.0 | +4.0 | +2.0 | +2.0 | +4.0 |
| late_claim | optimized | mc100 | 0.16 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 |
| late_claim | optimized | s2002x200 | 0.14 | +0.0 | +0.0 | +0.0 | -2.0 | +0.0 | +0.0 | +0.0 | -2.0 | +0.0 |
| late_claim | base | mc100 | 0.16 | +8.0 | +8.0 | +0.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +0.0 |
| late_claim | base | s2002x200 | 0.14 | +4.0 | +4.0 | +0.0 | +2.0 | +0.0 | +0.0 | +2.0 | +2.0 | +0.0 |
| other_inc | optimized | mc100 | 0.20 | +0.0 | +0.0 | +0.0 | +0.0 | -4.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| other_inc | optimized | s2002x200 | 0.20 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 |
| other_inc | base | mc100 | 0.20 | +0.0 | +0.0 | +0.0 | +4.0 | +0.0 | +0.0 | +4.0 | +4.0 | +0.0 |
| other_inc | base | s2002x200 | 0.20 | -2.0 | -2.0 | -2.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | -2.0 |
| demo_ns58 | optimized | mc100 | 0.20 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| demo_ns58 | optimized | s2002x200 | 0.16 | -2.0 | -2.0 | +0.0 | -2.0 | +0.0 | +0.0 | -2.0 | -2.0 | +0.0 |
| demo_ns58 | base | mc100 | 0.20 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| demo_ns58 | base | s2002x200 | 0.16 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |

#### Inflation risk: Owl, rule minus Owl (points)

| case | plan | bank | Owl | R0 | R0n | R1 | R2 | R3 | R4 | R5 | R6 | R7 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| demo | optimized | mc100 | 0.40 | +4.0 | +4.0 | +0.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 |
| demo | optimized | s2002x200 | 0.26 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| demo | base | mc100 | 0.44 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| demo | base | s2002x200 | 0.26 | +2.0 | +2.0 | +2.0 | +2.0 | +4.0 | +4.0 | +2.0 | +2.0 | +2.0 |
| widow72 | optimized | mc100 | 0.32 | +8.0 | +8.0 | +0.0 | +8.0 | +4.0 | +4.0 | +0.0 | +0.0 | +0.0 |
| widow72 | optimized | s2002x200 | 0.16 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 |
| widow72 | base | mc100 | 0.32 | +4.0 | +4.0 | +0.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +0.0 |
| widow72 | base | s2002x200 | 0.16 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 |
| modest | optimized | mc100 | 0.28 | -0.0 | -0.0 | -0.0 | -0.0 | -4.0 | -4.0 | -4.0 | -4.0 | -0.0 |
| modest | optimized | s2002x200 | 0.20 | +4.0 | +4.0 | +6.0 | +6.0 | +0.0 | +0.0 | +4.0 | +6.0 | +6.0 |
| modest | base | mc100 | 0.24 | +4.0 | +4.0 | +4.0 | +4.0 | +0.0 | +0.0 | +4.0 | +4.0 | +4.0 |
| modest | base | s2002x200 | 0.20 | +6.0 | +6.0 | +6.0 | +8.0 | +0.0 | +0.0 | +8.0 | +8.0 | +6.0 |
| torpedo | optimized | mc100 | 0.20 | -0.0 | -0.0 | -0.0 | -0.0 | -0.0 | -0.0 | -0.0 | -0.0 | -0.0 |
| torpedo | optimized | s2002x200 | 0.20 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 | +0.0 | +2.0 |
| torpedo | base | mc100 | 0.24 | +4.0 | +4.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| torpedo | base | s2002x200 | 0.22 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 |
| late_claim | optimized | mc100 | 0.20 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 | +4.0 |
| late_claim | optimized | s2002x200 | 0.16 | +0.0 | +0.0 | +0.0 | -2.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| late_claim | base | mc100 | 0.28 | +0.0 | +0.0 | +0.0 | +0.0 | +4.0 | +4.0 | +0.0 | +0.0 | +0.0 |
| late_claim | base | s2002x200 | 0.22 | -2.0 | -2.0 | +0.0 | -4.0 | +0.0 | +0.0 | -4.0 | -4.0 | +0.0 |
| other_inc | optimized | mc100 | 0.28 | +4.0 | +4.0 | +4.0 | +4.0 | -4.0 | +0.0 | +4.0 | +4.0 | +4.0 |
| other_inc | optimized | s2002x200 | 0.30 | +0.0 | +0.0 | +0.0 | +0.0 | -2.0 | -2.0 | +0.0 | +0.0 | +0.0 |
| other_inc | base | mc100 | 0.32 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| other_inc | base | s2002x200 | 0.30 | +0.0 | +0.0 | -2.0 | +2.0 | +0.0 | +0.0 | +2.0 | +2.0 | -2.0 |
| demo_ns58 | optimized | mc100 | 0.20 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| demo_ns58 | optimized | s2002x200 | 0.24 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 | -2.0 |
| demo_ns58 | base | mc100 | 0.20 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| demo_ns58 | base | s2002x200 | 0.20 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |

### 3.6 Where the disagreements sit, and per-path errors

#### Where the success disagreements sit (both banks, both plans)

Owl-only paths: the rule's sustainable spending over the need (%), pooled. Rule-only paths: Owl's. Band: rule-failing paths within m% below the need (paths to re-solve) and the Owl-only paths they contain.

| rule | Owl-only paths: rule margin % (n, median, worst) | rule-only: Owl margin % (n, median) | band 1%: re-solve / catches | 2% | 3% | 5% | Owl-only total |
|---|---|---|---|---|---|---|---|
| R0 | 72, -0.68, -2.64 | 0, +0.00 | 73 / 55 | 151 / 70 | 224 / 72 | 418 / 72 | 72 |
| R0n | 72, -0.68, -2.64 | 0, +0.00 | 73 / 55 | 151 / 70 | 224 / 72 | 418 / 72 | 72 |
| R1 | 52, -0.49, -1.56 | 1, -0.04 | 77 / 49 | 159 / 52 | 259 / 52 | 462 / 52 | 52 |
| R2 | 67, -0.39, -1.66 | 0, +0.00 | 93 / 58 | 178 / 67 | 280 / 67 | 482 / 67 | 67 |
| R3 | 59, -0.78, -1.86 | 1, -0.08 | 66 / 40 | 162 / 59 | 239 / 59 | 447 / 59 | 59 |
| R4 | 57, -0.78, -1.76 | 1, -0.08 | 68 / 39 | 160 / 57 | 240 / 57 | 447 / 57 | 57 |
| R5 | 57, -0.49, -1.56 | 0, +0.00 | 88 / 52 | 171 / 57 | 272 / 57 | 472 / 57 | 57 |
| R6 | 63, -0.39, -1.56 | 0, +0.00 | 93 / 58 | 174 / 63 | 277 / 63 | 477 / 63 | 63 |
| R7 | 50, -0.49, -1.56 | 1, -0.04 | 75 / 47 | 161 / 50 | 264 / 50 | 465 / 50 | 50 |

#### Per path, against Owl (pooled medians over cases, plans, banks)

| rule | heirs ratio rule/Owl on paths both fund: median of medians | p10 of p10s | spending err % on paths both fail: median of medians |
|---|---|---|---|
| R0 | 0.972 | 0.827 | -2.04 |
| R0n | 0.972 | 0.827 | -2.04 |
| R1 | 0.925 | 0.857 | -0.73 |
| R2 | 0.982 | 0.904 | -0.76 |
| R3 | 0.940 | 0.889 | -1.36 |
| R4 | 0.940 | 0.889 | -1.02 |
| R5 | 0.981 | 0.907 | -0.70 |
| R6 | 0.982 | 0.913 | -0.70 |
| R7 | 0.962 | 0.904 | -0.71 |

## 4. Re-solving at the margins: which paths should Owl re-solve?

This answers the question of a full re-solve of the top and bottom 10%. Owl's per-path answers are independent of one another and already saved. Substituting them on a chosen set of paths therefore gives exactly what a hybrid would report; no new Owl solves were needed.

Each set is chosen from the rule's own replay alone; no Owl answer is used to pick it:
- **band**: rule-failing paths whose sustainable spending under the rule is within 2% below the need;
- **tails**: the bottom 12% by the rule's sustainable spending (10% plus the two ranks the p10 interpolation reads), and the top 10% by the rule's heirs;
- **band + tails**: both sets together.

Script: `hybrid.py`.

| rule | paths re-solved by Owl | per 100 paths: mean, max | success err (pts): mean abs, max abs | sust. p10 err %: mean, worst | median heirs err %: median, worst abs | p90 heirs err %: median, worst abs | shortfall err (pts): mean, max abs |
|---|---|---|---|---|---|---|---|
| R0 | none (rule only) | 0.0, 0 | 1.80, 6.0 | -2.41, -3.92 | -5.0, 73.4 | -2.3, 10.9 | +1.27, 2.61 |
| R0 | band 2% | 3.7, 11 | 0.05, 1.0 | -2.41, -3.92 | -5.0, 73.4 | -2.3, 10.9 | +1.80, 2.61 |
| R0 | tails (bottom 12% + top 10%) | 21.5, 22 | 1.80, 6.0 | -0.74, -2.39 | -5.0, 73.4 | -2.0, 9.8 | +1.01, 2.61 |
| R0 | band + tails | 25.2, 33 | 0.05, 1.0 | -0.74, -2.39 | -5.0, 73.4 | -2.0, 9.8 | +1.55, 2.61 |
| R1 | none (rule only) | 0.0, 0 | 1.29, 4.0 | -0.75, -1.66 | -6.9, 24.6 | -5.9, 18.2 | +0.31, 1.48 |
| R1 | band 2% | 3.9, 12 | 0.04, 1.0 | -0.75, -1.66 | -6.9, 24.6 | -5.9, 18.2 | +0.72, 1.55 |
| R1 | tails (bottom 12% + top 10%) | 21.5, 22 | 1.29, 4.0 | -0.11, -1.03 | -6.9, 24.6 | -5.2, 16.7 | +0.19, 1.48 |
| R1 | band + tails | 25.4, 34 | 0.04, 1.0 | -0.11, -1.03 | -6.9, 24.6 | -5.2, 16.7 | +0.59, 1.54 |
| R7 | none (rule only) | 0.0, 0 | 1.21, 4.0 | -0.73, -1.64 | -3.5, 24.4 | -4.2, 11.2 | +0.30, 1.48 |
| R7 | band 2% | 3.9, 11 | 0.04, 1.0 | -0.73, -1.64 | -3.5, 24.4 | -4.2, 11.2 | +0.70, 1.55 |
| R7 | tails (bottom 12% + top 10%) | 21.5, 22 | 1.21, 4.0 | -0.10, -1.03 | -3.5, 24.4 | -3.7, 10.2 | +0.19, 1.48 |
| R7 | band + tails | 25.4, 33 | 0.04, 1.0 | -0.10, -1.03 | -3.5, 24.4 | -3.7, 10.2 | +0.57, 1.54 |

**Stress: the same 2% band, applied to each shocked replay.** The rule's shocked spending comes from a 10-step bisection on the shocked failures.

| rule | stress | rule alone, err (pts): mean abs, max abs | rule + 2% band on the shocked replay: mean abs, max abs | shocked paths re-solved per stress set (25 or 50 paths): mean, max |
|---|---|---|---|---|
| R0 | healthcare | 2.57, 16 | 0.00, 0 | 1.2, 5 |
| R0 | early | 2.00, 8 | 0.00, 0 | 1.2, 4 |
| R0 | inflation | 2.07, 8 | 0.00, 0 | 2.0, 5 |
| R1 | healthcare | 2.57, 16 | 0.00, 0 | 1.2, 5 |
| R1 | early | 1.36, 4 | 0.00, 0 | 1.2, 3 |
| R1 | inflation | 1.43, 6 | 0.00, 0 | 1.9, 5 |
| R7 | healthcare | 2.29, 16 | 0.00, 0 | 1.1, 5 |
| R7 | early | 1.29, 4 | 0.00, 0 | 1.1, 3 |
| R7 | inflation | 1.57, 6 | 0.00, 0 | 2.0, 5 |

**Optimized-minus-base gain, rule alone and with the band (points):**

| case | bank | Owl | R0 | R0 + band | R1 | R1 + band | R7 | R7 + band |
|---|---|---|---|---|---|---|---|---|
| demo | mc100 | +1.0 | +1.0 | +1.0 | +1.0 | +1.0 | +1.0 | +1.0 |
| demo | s2002x200 | +4.0 | +1.0 | +4.0 | +1.0 | +4.0 | +1.0 | +4.0 |
| widow72 | mc100 | +0.0 | +1.0 | +1.0 | -1.0 | +0.0 | -1.0 | +0.0 |
| widow72 | s2002x200 | +0.0 | +0.0 | +0.0 | -0.5 | +0.0 | -0.5 | +0.0 |
| modest | mc100 | +2.0 | +0.0 | +2.0 | +0.0 | +2.0 | +0.0 | +2.0 |
| modest | s2002x200 | +1.0 | +0.0 | +1.0 | +0.5 | +1.0 | +0.5 | +1.0 |
| torpedo | mc100 | +2.0 | +4.0 | +2.0 | +2.0 | +2.0 | +1.0 | +2.0 |
| torpedo | s2002x200 | +1.5 | +1.5 | +1.5 | +1.0 | +1.5 | +1.0 | +1.5 |
| late_claim | mc100 | +6.0 | +6.0 | +6.0 | +3.0 | +6.0 | +4.0 | +6.0 |
| late_claim | s2002x200 | +2.0 | +4.5 | +2.5 | +0.5 | +2.0 | +0.5 | +2.0 |
| other_inc | mc100 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| other_inc | s2002x200 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| demo_ns58 | mc100 | +0.0 | +0.0 | +0.0 | +1.0 | +1.0 | +1.0 | +1.0 |
| demo_ns58 | s2002x200 | +1.5 | +0.5 | +1.5 | +0.5 | +1.5 | +0.5 | +1.5 |

Reading:
- **The success boundary is in the middle of the distribution.** In these cases success runs from 0.31 to 0.84, so the boundary is nowhere near the 10% tails. The band is the set that matters for success, the gain and the stress risks; with it, all three match Owl.
- **Band width.** At 1% the band misses 3 of R7's 50 Owl-only paths. At 2% it misses none, at 3.9 re-solves per 100. At 3% it re-solves 6.5 per 100 for no further gain.
- **The bottom tail is what fixes p10 sustainable spending.** Because of rank mixing, it only works when the rule is already close. R7 improves from -0.73% to -0.10% (worst -1.03%); R0 only from -2.41% to -0.74%.
- **The top tail barely moves the p90 heirs.** The rule's ranking by heirs differs from Owl's, so the paths substituted at the boundary are not the ones Owl ranks there.
- **Shortfall severity gets slightly worse with the band** (+0.30 to +0.70 points for R7). The band turns the shallow near-need failures into Owl's answers, mostly successes. The paths left in the failing set are deeper ones where the rule is about 0.7% low, and the cancellation between the two errors is lost. Fixing it needs Owl's answers on the failing paths near the median shortfall, and a band at the need does not reach them.
- **What this means for the advisor's shock treatments.** The replay takes any shocked rate set or cost shock at replay cost. `with_medical_shock` and shifted rate arrays are the two used here. The 2% band on the shocked replay then makes the success-based risk exactly Owl's for 1 to 2 Owl solves per stress set.

  A reasonable menu:
  1. rule only (instant);
  2. rule + band (the default: Owl-exact success, gain and stress risks);
  3. rule + band + bottom tail (also p10 within about 1%);
  4. full Owl re-solve of the chosen shock set (the formal evaluation, about 0.1 s per path on 4 threads).

**Cost of the band.** Owl's own path solves cost 0.08 to 0.14 s each, in wall time on 4 threads, across the 7 cases. That figure is measured from the ground-truth runs. At 1,000 paths a 2% band means roughly:
- 39 maxSpending solves (110 at worst);
- about 12 maxBequest solves on the paths it turns into successes;
- about 10 shocked solves per stress.

That is about 10 s typical and 30 s at worst. This is an estimate from the measured per-path cost; no hybrid pipeline was timed end to end.

## 5. Checks that the replay itself is right

**R0 reproduces the prototype.** R0 is the prototype's own loop and reproduces the earlier verified figures. R0n, the same rule on the new solver, matches R0 on every figure and within $0.1 on heirs.

**The mean-path check: each rule on Owl's own mean-rate path.** Each cell shows:
- heirs at the need against Owl's solved plan (%);
- sustainable spending (16-step bisection) against Owl's maxSpending on that path with the simulation's pins (%);
- where conversions differ, the rule's total conversions against Owl's.

| case | plan | R0 | R0n | R1 | R2 | R3 | R4 | R5 | R6 | R7 |
|---|---|---|---|---|---|---|---|---|---|---|
| demo | optimized | +0.1 / -0.5 | +0.1 / -0.5 | +0.1 / -0.5 | +0.1 / -0.6 | -2.2 / -0.1 / x 86k of 190k | -2.2 / -0.1 / x 86k of 190k | +0.1 / -0.5 | +0.1 / -0.6 | +0.1 / -0.5 |
| demo | base | +0.2 / -0.9 | +0.2 / -0.9 | +0.2 / -0.9 | -0.8 / -0.9 | -1.8 / -0.9 | -1.8 / -0.9 | -0.8 / -0.9 | -0.8 / -0.9 | +0.2 / -0.9 |
| widow72 | optimized | +0.0 / -1.0 | +0.0 / -1.0 | +0.0 / -0.9 | +0.0 / -0.9 | -7.0 / -0.5 / x 24k of 266k | -7.0 / -0.5 / x 24k of 266k | +0.0 / -0.7 | +0.0 / -0.8 | +0.0 / -0.9 |
| widow72 | base | +0.0 / -0.1 | +0.0 / -0.1 | +0.0 / -0.1 | -0.9 / -1.0 | -0.8 / +0.0 | -0.8 / +0.0 | -0.9 / -1.0 | -0.9 / -1.0 | +0.0 / -0.1 |
| modest | optimized | +0.2 / -1.6 | +0.2 / -1.6 | +0.2 / -1.6 | +0.2 / -1.4 | -7.3 / -0.3 / x 16k of 58k | -7.3 / -0.3 / x 16k of 58k | +0.2 / -1.2 | +0.2 / -1.4 | +0.2 / -1.6 |
| modest | base | +0.2 / -0.9 | +0.2 / -0.9 | +0.2 / -0.9 | -1.4 / -0.9 | -1.5 / -0.1 | -1.5 / -0.1 | -1.4 / -0.9 | -1.4 / -0.9 | +0.2 / -0.9 |
| torpedo | optimized | +0.1 / -0.8 | +0.1 / -0.8 | +0.1 / -0.8 | +0.1 / -0.7 | -3.7 / -0.3 / x 60k of 130k | -3.7 / -0.3 / x 60k of 130k | +0.1 / -0.6 | +0.1 / -0.7 | +0.1 / -0.8 |
| torpedo | base | +0.1 / -0.5 | +0.1 / -0.5 | +0.1 / -0.5 | +2.3 / -0.6 | +2.1 / -0.0 | +2.1 / -0.0 | +2.3 / -0.6 | +2.3 / -0.6 | +0.1 / -0.5 |
| late_claim | optimized | +0.1 / -0.8 | +0.1 / -0.8 | +0.1 / -0.8 | +0.1 / -0.8 | -7.7 / -0.6 / x 53k of 191k | -7.7 / -0.6 / x 53k of 191k | +0.1 / -0.7 | +0.1 / -0.8 | +0.1 / -0.8 |
| late_claim | base | +0.1 / -0.7 | +0.1 / -0.7 | +0.1 / -0.4 | +14.4 / -0.4 | +14.4 / -0.7 | +14.4 / -0.7 | +14.4 / -0.4 | +14.4 / -0.4 | +0.1 / -0.4 |
| other_inc | optimized | +0.1 / -1.3 | +0.1 / -1.3 | +0.1 / -1.3 | +0.1 / -1.3 | -5.6 / -0.2 / x 33k of 66k | -5.6 / -0.2 / x 33k of 66k | +0.1 / -1.0 | +0.1 / -1.3 | +0.1 / -1.3 |
| other_inc | base | +0.1 / -0.8 | +0.1 / -0.8 | +0.1 / -0.8 | -8.6 / -0.8 | -8.1 / -0.5 | -8.1 / -0.5 | -8.6 / -0.8 | -8.6 / -0.8 | +0.1 / -0.8 |
| demo_ns58 | optimized | +0.5 / -0.2 | +0.5 / -0.2 | +0.5 / -0.2 | +0.7 / -0.2 | -6.5 / -0.1 / x 65k of 152k | -6.5 / -0.1 / x 65k of 152k | +0.7 / -0.1 | +0.7 / -0.2 | +0.5 / -0.2 |
| demo_ns58 | base | +0.3 / -0.4 | +0.3 / -0.4 | +0.3 / -0.4 | +0.4 / -0.2 | -6.8 / -0.2 | -6.8 / -0.2 | +0.4 / -0.2 | +0.4 / -0.2 | +0.3 / -0.4 |

- **R0, R0n, R1 and R7** reproduce Owl's mean-path conversions to the dollar, and heirs within +0.5%.
- **R2, R5 and R6** keep the conversions, but on base plans their heirs differ from Owl's plan by -8.6% to +14.4%. They size withdrawals to the need in Owl's mix, while Owl's own base plans draw differently and deposit the surplus.
- **R3 and R4** do not reproduce Owl's conversions.
- **Sustainable spending on the mean path** is 0 to 1.6% below Owl's maxSpending under every rule. The rule keeps decisions sized for the need, while Owl re-optimizes for maximum spending; this is the same hindsight gap seen per path.

**Owl fully pinned to each rule's mean-path decisions.** Owl is given every conversion and withdrawal the rule made and left to solve only spending and deposits, with maxSpending and no bequest floor.

#### Owl fully pinned to each rule's mean-path decisions (maxSpending)

Owl first-year spending minus the need ($), and replay heirs vs Owl's bequest for the same decisions (%).

| case | plan | R0 | R0n | R1 | R2 | R3 | R4 | R5 | R6 | R7 |
|---|---|---|---|---|---|---|---|---|---|---|
| demo | optimized | -12, +0.02% | -12, +0.02% | -12, +0.02% | -20, -0.04% | -21, -0.04% | -21, -0.04% | -20, -0.04% | -20, -0.04% | -12, +0.02% |
| demo | base | -11, +0.00% | -11, +0.00% | -5, -0.01% | -17, -0.11% | -20, -0.14% | -20, -0.14% | -17, -0.11% | -17, -0.11% | -5, -0.01% |
| widow72 | optimized | -6, -0.01% | -6, -0.01% | -6, -0.01% | -11, -0.02% | -14, -0.03% | -14, -0.03% | -11, -0.02% | -11, -0.02% | -6, -0.01% |
| widow72 | base | +115, +8.51% | +115, +8.51% | +116, +8.52% | -9, -0.05% | -9, -0.05% | -9, -0.05% | -9, -0.05% | -9, -0.05% | +116, +8.51% |
| modest | optimized | -8, +0.18% | -7, +0.19% | -7, +0.19% | -9, -0.03% | -12, -0.04% | -12, -0.04% | -9, -0.03% | -9, -0.03% | -8, +0.14% |
| modest | base | +6, +7.88% | +6, +7.88% | +6, +7.85% | -7, -0.03% | -9, -0.05% | -9, -0.05% | -7, -0.03% | -7, -0.03% | +6, +7.83% |
| torpedo | optimized | -16, -0.08% | -16, -0.08% | -16, -0.09% | -17, -0.09% | -16, -0.08% | -16, -0.08% | -17, -0.09% | -17, -0.09% | -16, -0.09% |
| torpedo | base | -4, -0.13% | -4, -0.13% | -4, -0.12% | -14, -0.09% | -14, -0.08% | -14, -0.08% | -14, -0.09% | -14, -0.09% | -4, -0.12% |
| late_claim | optimized | -19, -0.06% | -19, -0.06% | -19, -0.06% | -19, -0.06% | -19, -0.06% | -19, -0.06% | -19, -0.06% | -19, -0.06% | -19, -0.06% |
| late_claim | base | -18, -0.18% | -18, -0.18% | -18, -0.17% | -19, -0.07% | -19, -0.08% | -19, -0.08% | -19, -0.07% | -19, -0.07% | -18, -0.17% |
| other_inc | optimized | -7, -0.01% | -7, +0.06% | -7, +0.06% | -8, -0.03% | -8, -0.04% | -8, -0.04% | -8, -0.03% | -8, -0.03% | -7, -0.01% |
| other_inc | base | +0, -0.00% | +0, -0.00% | +0, -0.00% | -6, -0.02% | -7, -0.02% | -7, -0.02% | -6, -0.02% | -6, -0.02% | +0, -0.00% |
| demo_ns58 | optimized | -2, +0.48% | -2, +0.48% | -2, +0.48% | -20, -0.21% | -21, -0.24% | -21, -0.24% | -20, -0.21% | -20, -0.21% | -2, +0.48% |
| demo_ns58 | base | -20, -0.48% | -20, -0.48% | -20, -0.47% | -21, -0.53% | -20, -0.52% | -20, -0.52% | -21, -0.53% | -21, -0.53% | -20, -0.47% |

In 118 of 126 cells, Owl's first-year spending is between $21 below the need and the need itself (0.04% at most) and its bequest is within 0.53% of the replay's heirs. The replay's tax arithmetic therefore holds for every rule's own decisions.

The 8 exceptions are widow72 base and modest base under R0, R0n, R1 and R7 (+8.5% and +7.9% heirs). They are an Owl degeneracy, not a replay error:
- With every decision pinned and no weight on the bequest, Owl disposes of the early surplus by booking it as extra tax. In years 0 to 2 that is $15.7k of tax against $8.6k; the difference is the replay's deposits.
- The LP's lambda is 0 there, so it is indifferent between the two.

**A finding about Owl itself.** On late_claim, Owl's own base solve is not optimal. R2's decisions, pinned in Owl, give a bequest of $196.6k on the mean path, against $171.6k for Owl's base plan. Owl's loop reported that pinned solve as oscillatory. The base-plan ground truth inherits whatever this costs.

## 6. Speed

#### Wall time per plan, all seven figures, cheap bisection (demo, median of 3, seconds)

| rule | optimized 100 | base 100 | optimized 1,000 | base 1,000 | success only, optimized 100 / 1,000 | tax evaluations per year (main replay, optimized 100) |
|---|---|---|---|---|---|---|
| R0 | 0.40 | 0.44 | 1.02 | 0.81 | 0.045 / 0.136 | n/a (legacy loop) |
| R0n | 0.48 | 0.48 | 0.96 | 0.99 | 0.039 / 0.134 | 8.0 |
| R1 | 0.63 | 0.61 | 1.20 | 1.29 | 0.066 / 0.149 | 9.0 |
| R2 | 0.71 | 0.78 | 1.50 | 1.87 | 0.067 / 0.251 | 11.1 |
| R3 | 1.66 | 2.04 | 3.64 | 3.94 | 0.191 / 0.498 | 30.1 |
| R4 | 2.19 | 1.98 | 3.99 | 4.05 | 0.180 / 0.508 | 31.4 |
| R5 | 1.55 | 0.95 | 3.29 | 2.02 | 0.124 / 0.360 | 21.2 |
| R6 | 0.94 | 0.76 | 1.42 | 1.95 | 0.072 / 0.246 | 11.2 |
| R7 | 0.99 | 1.00 | 1.76 | 1.81 | 0.074 / 0.219 | 13.7 |

#### Owl ground truth wall time per plan (as committed, 4 threads)

| case | mc100 optimized | mc100 base | s2002x200 optimized | s2002x200 base |
|---|---|---|---|---|
| demo | 32.2 | 32.2 | 64.5 | 68.6 |
| widow72 | 20.3 | 19.1 | 44.3 | 39.9 |
| modest | 25.2 | 26.4 | 59.5 | 58.3 |
| torpedo | 22.1 | 22.4 | 44.7 | 45.3 |
| late_claim | 29.1 | 29.5 | 59.7 | 61.7 |
| other_inc | 21.1 | 24.8 | 41.6 | 48.2 |
| demo_ns58 | 28.2 | 28.7 | 53.7 | 52.4 |

- Rule timings: one process, paths prebuilt, median of 3, run under the CPU lock.
- Owl's timings: 4 threads.
- Wall time for all seven figures in the evaluation runs, median over the 14 case x plan cells:

  | rule | 100 paths | 200 paths |
  |---|---|---|
  | R0 | 0.29 s | 0.32 s |
  | R1 | 0.44 s | 0.50 s |
  | R7 | 0.69 s | 0.78 s |
  | R3 and R4 | about 1.7 s | about 1.9 s |
- Building the rule parameters from the solved plan takes 1 ms.
- The time is dominated by the cheap bisection (10 extra replays of the failing paths) and the three stress replays. The main success replay is only 0.07 s at 100 paths and 0.22 s at 1,000 for R7.

## 7. Recommendation and why

**Use R7 for the per-path decisions, and re-solve the 2% band around the need with Owl.**
- R7 has the fewest Owl-only paths (50), the smallest success error (-1.14 points), the best median heirs of any rule (-3.5%) and a p10 error of -0.73%.
- It reproduces Owl's mean path exactly and passes the fully pinned check.
- It is 33 times faster than Owl at 100 paths. At 1,000 paths it is more than 100 times faster; Owl's 1,000-path time is extrapolated from its 200-path runs, not measured.
- The band adds about 4% of the paths as Owl solves. It makes success, the optimized-minus-base gain and all three stress risks match Owl. That matters most for the gain, the number the advisor compares strategies with.

**When to take R1 instead.** R1 is the same rule without the bracket cap. It is about 35% faster (0.63 s against 0.99 s at 100 paths) and has identical success and p10 errors to within 0.1. Its median-heirs error is twice R7's (-6.9% against -3.5%). Use R1 if replay speed must be pushed further.

**Not recommended:**
- R2, R5 and R6 (need-driven in Owl's mix) are no better on success and are worse on base-plan heirs.
- R3 and R4 (bracket targets) do not reproduce Owl's mean path, and they are the slowest, at 2 to 4 times R1.

## 8. Failure modes

1. **The hindsight gap cannot be removed by any rule.** Owl's per-path re-solve knows the whole path. Without the band, success is understated by about 1.2 points on average and 4 at worst, and the gain can be off by 3 points. The band is not optional if the gain is shown.
2. **Median heirs is understated.** Per path, R7's heirs are 0.96 of Owl's (median on jointly funded paths; p10 of 0.90). Median heirs runs from -3.5% (median over cells) to -24% (late_claim and demo on mc100, where the median falls on near-boundary paths). No small re-solve set fixes this. Present it as heirs under a simple rule, or re-solve maxBequest on every funded path, which costs as much as Owl's own heirs batch.
3. **Shortfall severity** stays +0.3 points deep under the rule alone, and +0.7 with the band (section 4).
4. **Stress noise.** The mc100 stress sets have 25 paths each, so any single cell moves in 4-point steps. Without the band, rules can be off by 4 to 5 paths in a cell (demo base healthcare). The band brings every cell to exact.
5. **Rank mixing at the tails.** A tail re-solve puts Owl's values next to the rule's at the quantile boundary. It fixes p10 only when the rule's bias is already small (R7, R1), not for R0.
6. **The tolerance tie.** The replay calls a path funded within 1e-3 of the need; Owl's test is 1e-6. That produced the two rule-only paths. If exact agreement on ties matters, tighten the replay's test to about 2e-5, just above its $0.50 cash tolerance.
7. **R7's cost.** The bracket-target solve raises tax evaluations from 9.0 to 13.7 per year, which makes R7 1.6 times slower than R1. It is still 0.99 s against 32 s for Owl at 100 paths.
8. **Owl as ground truth has its own noise.** Its base solve is not optimal on late_claim (section 5), and its loop tolerance (1e-3) is the scale of the tie above.
9. **The within-year tax.** It uses the year's own taxable-account interest, as Owl does. It is not a look-ahead across years, but a deployed policy would only know it at year-end.

## 9. What blocks couples

1. **Two sets of accounts.** Owl indexes balances, withdrawals and conversions by spouse (b_ijn, w_ijn, x_in). Both replay files carry one person's four accounts. Every array needs a spouse axis, with RMDs, conversions and the 59 1/2 penalty at each spouse's own age.
2. **First death.**
   - Owl moves the deceased's accounts to the survivor in the death year, split by the fractions phi_j, and leaves the rest as a partial bequest to heirs. The pre-tax part of that bequest is taxed at nu.
   - The replay needs both the transfer and the partial bequest in heirs.
   - Owl fixes the death year (deterministic life expectancy), so this is a schedule, not a random event.
3. **Filing status.** It changes from married filing jointly to single after the first death. Brackets, the standard deduction, the senior bonus, the Social Security taxability thresholds, the NIIT threshold and the IRMAA tiers all have to follow a status that varies by year.
4. **Survivor spending and benefits.** Spending drops to the survivor fraction chi. Social Security switches to the survivor benefit as Owl computes it. Medicare premiums are two per year before the death and one after.
5. **Rules need a split.**
   - R1's shares generalize per spouse and per account with no ambiguity.
   - R7's cap is a household ordinary-income target. When it binds, the rule must say whose conversion and pre-tax withdrawal is cut first. A proposal: pro rata to each spouse's planned pre-tax outflow for that year. It is untested.
   - The fallback order also needs a spouse order within each account type.
6. **No couple ground truth was run.** `truth.py` would run unchanged, but none of the 7 cases is a couple, so nothing here is verified for couples.

## 10. Scripts and outputs

All files are under `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules/`. Nothing in the repository was modified. Python: `integrate/.venv/bin/python` with `ANALYST_AGENT_ENGINES=owl`. All heavy runs were wrapped in `flock` on the shared CPU lock.

**Scripts**
- `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules/cases.py`: case setup (settled optimized plan, zero-conversion base plan), the two banks, the conversion cap
- `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules/truth.py`, `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules/run_truth.sh`: Owl ground truth via `core.simulate`, unchanged
- `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules/replay_base.py`: the prototype loop, with other income added (R0)
- `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules/rules.py`: the rules R0 to R7, the solvers, the replay and the seven figures
- `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules/evaluate.py`, `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules/run_eval.sh`, `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules/run_r7.sh`: every rule against the truth, plus the mean-path check
- `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules/owl_pinned.py`: Owl fully pinned to each rule's mean-path decisions
- `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules/timing.py`: wall time at 100 and 1,000 paths
- `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules/hybrid.py`: re-solve sets (band, tails, stress band) evaluated by substitution
- `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules/summarize.py`: writes `out/tables.md`
- `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules/build_report.py`: writes this report
- `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules/smoke.py`, `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules/smoke2.py`: early smoke tests

**Outputs** (all in `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules/out/`)
- `truth_<bank>_<case>.npz` and `.json`: 28 pairs, per-path Owl answers, figures, wall times and mean-path values. Logs: `truth.log`, `truth.err`.
- `eval_<case>.json` (7 files): figures, agreement, margins, bands, stress agreement, gains, mean-path check and wall times, per bank, rule and plan. Logs: `eval.log`, `r7.log`.
- `pinned_<case>.json` (7): fully pinned check. Log: `pinned.log`. `pinned_bequest_<case>.json` (7) holds the first, abandoned version (maxBequest at the need, which Owl often could not solve).
- `timing_demo.json`
- `hybrid_<case>.json` (7) and `hybrid.log`
- `tables.md`: every table in section 3, in full.
- `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules/report.md`: this report.

**To reproduce**, from `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules`:

```
run_truth.sh, then run_eval.sh, then run_r7.sh
flock ../../perf/cpu.lock ../../integrate/.venv/bin/python hybrid.py <cases>
../../integrate/.venv/bin/python summarize.py
../../integrate/.venv/bin/python build_report.py
```
