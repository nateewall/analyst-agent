"""Assemble report.md from the prose below, out/tables.md and the per-case JSON outputs.

usage: build_report.py      Output: report.md (next to this script)
"""

import json
import os
import re

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
CASES = ["demo", "widow72_FL", "modest_single", "torpedo_single", "late_claim_62_70", "other_inc_single", "demo_ns58"]
SHORT = {"widow72_FL": "widow72", "modest_single": "modest", "torpedo_single": "torpedo",
         "late_claim_62_70": "late_claim", "other_inc_single": "other_inc"}
RULES = ["R0", "R0n", "R1", "R2", "R3", "R4", "R5", "R6", "R7"]
BANKS = ("mc100", "s2002x200")


def sections():
    text = open(os.path.join(OUT, "tables.md")).read()
    parts = re.split(r"^### ", text, flags=re.M)
    out = {}
    for p in parts[1:]:
        head, _, body = p.partition("\n")
        out[head.strip()] = body.strip()
    return out


def sec(S, prefix):
    for k, v in S.items():
        if k.startswith(prefix):
            return f"#### {k}\n\n{v}\n"
    raise KeyError(prefix)


def mean_path_table():
    rows = ["| case | plan | " + " | ".join(RULES) + " |", "|---|---|" + "---|" * len(RULES)]
    for c in CASES:
        e = json.load(open(f"{OUT}/eval_{c}.json"))
        for w in ("optimized", "base"):
            cells = []
            for r in RULES:
                m = e["mean_path"][r][w]
                cell = f"{m['heirs_err_pct_vs_plan']:+.1f} / {m['sustainable_err_pct_vs_owl']:+.1f}"
                if m["conv_max_abs_year_err"] > 1:
                    cell += f" / x {m['conv_total_rule'] / 1000:.0f}k of {m['conv_total_owl'] / 1000:.0f}k"
                cells.append(cell)
            rows.append(f"| {SHORT.get(c, c)} | {w} | " + " | ".join(cells) + " |")
    return "\n".join(rows)


def hybrid_tables():
    H = {c: json.load(open(f"{OUT}/hybrid_{c}.json")) for c in CASES}
    t1 = ["| rule | paths re-solved by Owl | per 100 paths: mean, max | success err (pts): mean abs, max abs | sust. p10 err %: mean, worst | median heirs err %: median, worst abs | p90 heirs err %: median, worst abs | shortfall err (pts): mean, max abs |",
          "|---|---|---|---|---|---|---|---|"]
    label = {"none": "none (rule only)", "band": "band 2%", "tails": "tails (bottom 12% + top 10%)", "both": "band + tails"}
    for rule in ("R0", "R1", "R7"):
        for st in ("none", "band", "tails", "both"):
            rs, se, p10, hm, h9, sh = [], [], [], [], [], []
            for c in CASES:
                for b in BANKS:
                    n = 100 if b == "mc100" else 200
                    for w in ("optimized", "base"):
                        d = H[c][b][rule][w][st]
                        rs.append(d["resolved"] * 100 / n)
                        se.append(d["success_err_pts"])
                        p10.append(d["p10_err_pct"])
                        if H[c][b][rule][w]["owl"]["heirs_med"] >= 20000:
                            hm.append(d["heirs_med_err_pct"])
                        h9.append(d["heirs_p90_err_pct"])
                        sh.append(d["shortfall_err_pts"])
            t1.append(f"| {rule} | {label[st]} | {np.mean(rs):.1f}, {np.max(rs):.0f} | {np.mean(np.abs(se)):.2f}, {np.max(np.abs(se)):.1f} | "
                      f"{np.mean(p10):+.2f}, {min(p10):+.2f} | {np.median(hm):+.1f}, {np.max(np.abs(hm)):.1f} | "
                      f"{np.median(h9):+.1f}, {np.max(np.abs(h9)):.1f} | {np.mean(sh):+.2f}, {np.max(np.abs(sh)):.2f} |")
    t2 = ["| rule | stress | rule alone, err (pts): mean abs, max abs | rule + 2% band on the shocked replay: mean abs, max abs | shocked paths re-solved per stress set (25 or 50 paths): mean, max |",
          "|---|---|---|---|---|"]
    for rule in ("R0", "R1", "R7"):
        for kind in ("healthcare", "early", "inflation"):
            e0, e1, nr = [], [], []
            for c in CASES:
                for b in BANKS:
                    for w in ("optimized", "base"):
                        d = H[c][b][rule][w]["stress"][kind]
                        e0.append(d["rule_err_pts"])
                        e1.append(d["hybrid_err_pts"])
                        nr.append(d["band_resolved"])
            t2.append(f"| {rule} | {kind} | {np.mean(np.abs(e0)):.2f}, {np.max(np.abs(e0)):.0f} | {np.mean(np.abs(e1)):.2f}, {np.max(np.abs(e1)):.0f} | {np.mean(nr):.1f}, {np.max(nr)} |")
    t3 = ["| case | bank | Owl | R0 | R0 + band | R1 | R1 + band | R7 | R7 + band |", "|---|---|---|---|---|---|---|---|---|"]
    for c in CASES:
        for b in BANKS:
            cells = []
            owl = None
            for rule in ("R0", "R1", "R7"):
                o, ba = H[c][b][rule]["optimized"], H[c][b][rule]["base"]
                owl = 100 * (o["owl"]["success"] - ba["owl"]["success"])
                for st in ("none", "band"):
                    cells.append(f"{owl + o[st]['success_err_pts'] - ba[st]['success_err_pts']:+.1f}")
            t3.append(f"| {SHORT.get(c, c)} | {b} | {owl:+.1f} | " + " | ".join(cells) + " |")
    return "\n".join(t1), "\n".join(t2), "\n".join(t3)


S = sections()
T_HYB, T_STRESS_HYB, T_GAIN_HYB = hybrid_tables()
T_MEAN = mean_path_table()
D = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/rules"

REPORT = f"""# Proportional decision rules for the replay simulator: scoping report (single person)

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

{sec(S, "Summary per rule")}
### 3.2 Success and path-level agreement

Disagreements run almost entirely one way, as they must for a rule that cannot see ahead: the rule fails where Owl, with hindsight, funds. The figure in parentheses is "Owl-only paths / rule-only paths".

There are only two rule-only paths:
- one under R1 and R7: demo_ns58 optimized, mc100, where Owl's re-solve is 0.04% short of the need;
- one under R3 and R4: late_claim base, mc100, where Owl is 0.08% short.

Owl's success test allows 1e-6, so Owl counts both paths as failing. The replay's test allows 1e-3, so the rules count them as funded. Both are tolerance ties, not decision differences.

{sec(S, "Probability of success, mc100")}
{sec(S, "Probability of success, s2002x200")}
### 3.3 Optimized-minus-base success gain

{sec(S, "Optimized minus base gain")}
**No rule alone tracks the gain better than R0.** Mean absolute error is 0.89 points for R0 and 1.00 for R7.

**The band re-solve does track it** (section 4). The gain is the figure the advisor uses to compare strategies. It is also the figure most sensitive to the hindsight gap: on demo with seed 2002, Owl's optimized plan funds 5 to 6 paths that the rules lose.

### 3.4 p10 sustainable spending, median heirs, shortfall severity

{sec(S, "Sustainable spending p10")}
{sec(S, "Median net to heirs")}
Leave out the modest base row on mc100 when reading the heirs percentages (Owl's median is $787) and every demo_ns58 row (median $0). In the remaining rows the median heirs falls on a path close to the success boundary, so heirs there are small and percentage errors are magnified. The rows most affected are demo on mc100 and late_claim, where success is 0.58 to 0.64.

{sec(S, "Shortfall severity")}
### 3.5 Stress risks (the 3 stresses on the first quarter of the paths)

On mc100 each stress set has 25 paths, so one path is 4 points. Most cells are 0 or +/-1 path. The largest error is demo base healthcare on mc100: Owl 0.04, rules 0.20 to 0.24 (4 to 5 more paths of 25). Owl re-optimizes withdrawals to absorb the extra medical cost on paths just above the need; a rule cannot.

{sec(S, "Healthcare risk")}
{sec(S, "Early-retirement risk")}
{sec(S, "Inflation risk")}
### 3.6 Where the disagreements sit, and per-path errors

{sec(S, "Where the success disagreements sit")}
{sec(S, "Per path, against Owl")}
## 4. Re-solving at the margins: which paths should Owl re-solve?

This answers the question of a full re-solve of the top and bottom 10%. Owl's per-path answers are independent of one another and already saved. Substituting them on a chosen set of paths therefore gives exactly what a hybrid would report; no new Owl solves were needed.

Each set is chosen from the rule's own replay alone; no Owl answer is used to pick it:
- **band**: rule-failing paths whose sustainable spending under the rule is within 2% below the need;
- **tails**: the bottom 12% by the rule's sustainable spending (10% plus the two ranks the p10 interpolation reads), and the top 10% by the rule's heirs;
- **band + tails**: both sets together.

Script: `hybrid.py`.

{T_HYB}

**Stress: the same 2% band, applied to each shocked replay.** The rule's shocked spending comes from a 10-step bisection on the shocked failures.

{T_STRESS_HYB}

**Optimized-minus-base gain, rule alone and with the band (points):**

{T_GAIN_HYB}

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

{T_MEAN}

- **R0, R0n, R1 and R7** reproduce Owl's mean-path conversions to the dollar, and heirs within +0.5%.
- **R2, R5 and R6** keep the conversions, but on base plans their heirs differ from Owl's plan by -8.6% to +14.4%. They size withdrawals to the need in Owl's mix, while Owl's own base plans draw differently and deposit the surplus.
- **R3 and R4** do not reproduce Owl's conversions.
- **Sustainable spending on the mean path** is 0 to 1.6% below Owl's maxSpending under every rule. The rule keeps decisions sized for the need, while Owl re-optimizes for maximum spending; this is the same hindsight gap seen per path.

**Owl fully pinned to each rule's mean-path decisions.** Owl is given every conversion and withdrawal the rule made and left to solve only spending and deposits, with maxSpending and no bequest floor.

{sec(S, "Owl fully pinned")}
In 118 of 126 cells, Owl's first-year spending is between $21 below the need and the need itself (0.04% at most) and its bequest is within 0.53% of the replay's heirs. The replay's tax arithmetic therefore holds for every rule's own decisions.

The 8 exceptions are widow72 base and modest base under R0, R0n, R1 and R7 (+8.5% and +7.9% heirs). They are an Owl degeneracy, not a replay error:
- With every decision pinned and no weight on the bequest, Owl disposes of the early surplus by booking it as extra tax. In years 0 to 2 that is $15.7k of tax against $8.6k; the difference is the replay's deposits.
- The LP's lambda is 0 there, so it is indifferent between the two.

**A finding about Owl itself.** On late_claim, Owl's own base solve is not optimal. R2's decisions, pinned in Owl, give a bequest of $196.6k on the mean path, against $171.6k for Owl's base plan. Owl's loop reported that pinned solve as oscillatory. The base-plan ground truth inherits whatever this costs.

## 6. Speed

{sec(S, "Wall time per plan")}
{sec(S, "Owl ground truth wall time")}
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

All files are under `{D}/`. Nothing in the repository was modified. Python: `integrate/.venv/bin/python` with `ANALYST_AGENT_ENGINES=owl`. All heavy runs were wrapped in `flock` on the shared CPU lock.

**Scripts**
- `{D}/cases.py`: case setup (settled optimized plan, zero-conversion base plan), the two banks, the conversion cap
- `{D}/truth.py`, `{D}/run_truth.sh`: Owl ground truth via `core.simulate`, unchanged
- `{D}/replay_base.py`: the prototype loop, with other income added (R0)
- `{D}/rules.py`: the rules R0 to R7, the solvers, the replay and the seven figures
- `{D}/evaluate.py`, `{D}/run_eval.sh`, `{D}/run_r7.sh`: every rule against the truth, plus the mean-path check
- `{D}/owl_pinned.py`: Owl fully pinned to each rule's mean-path decisions
- `{D}/timing.py`: wall time at 100 and 1,000 paths
- `{D}/hybrid.py`: re-solve sets (band, tails, stress band) evaluated by substitution
- `{D}/summarize.py`: writes `out/tables.md`
- `{D}/build_report.py`: writes this report
- `{D}/smoke.py`, `{D}/smoke2.py`: early smoke tests

**Outputs** (all in `{D}/out/`)
- `truth_<bank>_<case>.npz` and `.json`: 28 pairs, per-path Owl answers, figures, wall times and mean-path values. Logs: `truth.log`, `truth.err`.
- `eval_<case>.json` (7 files): figures, agreement, margins, bands, stress agreement, gains, mean-path check and wall times, per bank, rule and plan. Logs: `eval.log`, `r7.log`.
- `pinned_<case>.json` (7): fully pinned check. Log: `pinned.log`. `pinned_bequest_<case>.json` (7) holds the first, abandoned version (maxBequest at the need, which Owl often could not solve).
- `timing_demo.json`
- `hybrid_<case>.json` (7) and `hybrid.log`
- `tables.md`: every table in section 3, in full.
- `{D}/report.md`: this report.

**To reproduce**, from `{D}`:

```
run_truth.sh, then run_eval.sh, then run_r7.sh
flock ../../perf/cpu.lock ../../integrate/.venv/bin/python hybrid.py <cases>
../../integrate/.venv/bin/python summarize.py
../../integrate/.venv/bin/python build_report.py
```
"""

with open(os.path.join(HERE, "report.md"), "w") as f:
    f.write(REPORT)
print(len(REPORT))
