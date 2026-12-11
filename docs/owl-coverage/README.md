# Owl coverage and speed

As of 2026-12-06, for `owlplanner` 2026.11.19 with `highspy` 1.16.1 and adapter version 2.

**Since MVP1 step 2 (2026-12-08), the Owl engine no longer simulates with Owl.** Owl
still optimizes; the simulator is the replay (`engines/owl/replay/`), which plays the
optimized plan forward by a fixed rule (V0h) and the base plan by the fixed order (B0h).
Since MVP1 step 2b the optimized plan's HSA pays for anything from 65, above the year's
medical costs as ordinary income, and is spent down by the plan's end. Since 2026-12-09
the spend-down takes only the balance beyond what the later years' medical costs will
use, the base plan's HSA also pays for anything from 65 (still drawn last, with no
spend-down), and the optimized plan's income cap holds each year to the exact ordinary
income of its own planned flows rather than to what Owl's solve charged. Since the same
date Owl solves under current law, the 2025 tax law with no end date; the return to
the rules from before 2018 in 2032, the base when this page was written, is now the
scenario `tax_cuts_expire`. A simulation takes a few seconds on 1,000 paths. Since
MVP1 step 3 each simulation also carries the plan's years on its mean path, with each
year's taxes; the agent spec describes them, and
[benchmark/mvp1/tax_check.py](../../benchmark/mvp1/tax_check.py) checks them against
Owl. Where this page describes simulated
paths, run times or the unfunded rate, it describes the per-path Owl simulator that
step 2 replaced. The replay's figures for every MVP1 record are in
[benchmark/mvp1/replay_table.md](../../benchmark/mvp1/replay_table.md). The replay reads
a case as Owl's solve does: balances on 1 January, Social Security after the earnings
test, and Owl's limit on Roth draws before 59½. What it refuses is listed in the agent
spec, under
[Owl, the prototype engine](../agent-spec/README.md#owl-the-prototype-engine).

**Since MVP1 step 4 (2026-12-10), six interim weakness rules run on Owl**
(`ANALYST_AGENT_WEAKNESSES=interim`) until the supplied weakness library arrives. They
read each plan's years on its mean path, so where this page says the yearly tax figures
are not returned or no rule exists, it describes the page's date. What each rule
measures is in the agent spec, under
[The interim library](../agent-spec/README.md#the-interim-library).

This page answers three questions about Owl, the prototype engine:

- Which capabilities from the original project plan can Owl support?
- What does the prototype do with each one?
- What does each one cost in time?

The full table, by area, is in [coverage-table.md](coverage-table.md). How the numbers
were measured is at the [end](#how-the-numbers-were-measured).

## Summary

- **Owl optimizes Roth conversions (by person and year), withdrawals (by person,
  account and year), and spending or bequest.** It also sweeps surplus cash into the
  taxable account. It can search claiming ages, but the adapter refuses that as too
  slow. Everything else is an input it takes as given:
  - wages and contributions;
  - the retirement date;
  - the asset mix;
  - Social Security claiming ages, as the prototype runs it;
  - the spending need.
- **Owl cannot choose contributions, so it cannot decide how much anyone saves.** It
  deposits the contribution amounts the user enters. It never decides how much to put
  into a 401(k), IRA, HSA or Roth account, or whether to use catch-up room; the only
  saving it chooses is sweeping surplus cash into the taxable account. It enforces no
  contribution limit. This is the largest gap against the plan, which puts savers at
  the centre of the benchmark.
- **The prototype refuses anyone still working.** That removes 55 of the benchmark's
  77 range specs: in each of them the drawn retirement year can fall in 2026 or later,
  so the person is still working in some draws. Six of the 11 weakness claims have no
  in-scope spec, four of them the contribution claims. A seventh, RMD pressure, keeps
  none of its own specs and survives only as a label on others (see
  [Contributions and accumulation](#contributions-and-accumulation)).
- **A run takes about 64 s today, and nearly all of it is simulation.** A run simulates
  two plans, the base and the optimized, each on 100 market paths plus about 135 more
  solves for heirs and stress tests: about 470 complete Owl solves. Each solve is a
  loop of about 15 linear programs, each solved from scratch. Optimizing takes 0.27 s,
  and everything outside the engines takes a few milliseconds.
- **Two changes to each solve plus a process pool would bring a run to about 12 s
  before the LLM wording (11.8 s, against 65 s today).** None of them is in the code
  yet. The two changes are a warm start for HiGHS within each simulated path and a
  looser loop tolerance (`relTol` 1e-3, equal to the adapter's own 0.1% gap floor).
  This was measured end to end through `Analyst.run`, with Owl patched in the process.
  - On the demo and a retired couple, success and risk figures are identical and the
    rest move by 0.2% or less.
  - Across 22 cases measured both ways (today's runs on 9 of them not re-checked),
    two success verdicts changed, each on a path within 0.05% of the need, and median
    net to heirs moved by up to 4.6%. Shortfall severity moved by 0.5% or less,
    except where one barely failing path changed: −50% on a case whose only failing
    path went from 0.03% to 0.02% short, and −15% on a widow, where one borderline path
    started failing.
  - Caching the base plan's simulation would bring the run to about 6 s (estimate).
  See [What one simulated path does](#what-one-simulated-path-does-and-why-it-is-slow)
  and [Speed options](#speed-options).
- **A third change, Owl's damping weight (0.3 → 0.7), brings a run to 7.0 s, but it is
  a decision about figures, not only speed.** In about 27,200 simulated solves at 0.7,
  across 22 cases, it lost no plan that 0.3 finds. Only one solve that 0.3 handles
  became unusable: a heirs path stopped at the iteration cap, within 0.14% of the 0.3
  value. It does move figures. 10 of 19,425 success verdicts flipped from fail to
  pass, all within 0.021% of the need. On a quarter of paths the heirs value moved by more than 0.1%, and by up to 9.1%, because
  the weight picks between two settled answers. See
  [The damping weight](#the-damping-weight).
- **Testing turned up problems in today's figures, at any setting.** Unusable heirs
  solves are used without a flag, some funded paths count $0 for heirs, and a few
  counterfactual settles never settle. See
  [Problems found on the way](#problems-found-on-the-way).
- **Supporting people still working would cost almost no speed.** One working client
  was measured: 11.4 s with the two safe changes, against 11.6 s for the retiree in the
  same sweep. It was timed by bypassing the retirees-only check. The limit is what Owl
  can decide, not time.

Earlier docs on this branch called the retirees-only rule a scope choice. For the
contribution claims it is also a limit of Owl: even with the rule lifted, Owl cannot
choose the fix those claims test. It can only price a contribution change written into
its inputs, as a what-if, and the prototype dropped what-ifs.

## Contributions and accumulation

**What the plan expects.**

- The benchmark includes people still working and saving: early-career savers,
  high-earning singles, peak-earning couples and pre-retirees. The moves open to them
  differ from a retiree's.
- `optimize_plan` returns yearly contributions by account.
- Four of the 11 weakness claims are about contributions: catch-up gap, capacity room,
  capacity overflow and the Roth IRA phase-out.

**What Owl does.**

- Wages and contributions are a yearly table the user fills in (Owl's own capability
  list: "User-supplied; no optimization of contribution amounts",
  `owlplanner/MODELING_CAPABILITIES.md:24`).
- Owl's decision variables are balances, deposits, spending, withdrawals, Roth
  conversions and its own tax helpers (`plan.py:2961-2976`). None of them is a
  contribution: the deposit variable only sweeps surplus cash into the taxable
  account.
- Contributions enter each year's balance as a fixed amount on the right-hand side of
  the constraints (`plan.py:3828`).
- No deferral, catch-up, IRA or HSA limit is enforced. A $60,000 deferral at 55 solved
  without complaint.
- Owl has no after-tax 401(k) basis, no pro-rata rule and no Roth IRA income
  phase-out. A backdoor Roth can only be entered as the resulting amounts.

**What the prototype does.** It refuses a plan with wages, months worked or a
contribution in any plan year (`OutOfScope`, reason `out_of_scope`). That follows the
decision to cover retirees only.

**What that leaves of the benchmark.** These numbers come from
`uv run python -m benchmark.ranges.retirees`.

"Working" means still working in 2026 in some draws of the spec's ranges.

| Weakness claim | Specs kept | Why the rest are out | Can Owl choose the fix? |
| --- | --- | --- | --- |
| catch_up_gap | 0 of 7 | all working | No: the fix is a contribution |
| capacity_room | 0 of 7 | all working | No: the fix is a contribution |
| capacity_overflow | 0 of 7 | all working | No: the fix is a contribution |
| roth_phaseout | 0 of 8 | all working | No: the fix is a contribution type, and Owl has no phase-out |
| rmd_pressure | 0 of 7 | all working | Yes, by Roth conversions; but the claim's test reads yearly tax figures the adapter does not return. In scope it survives only in the IV-7 composite and as a secondary label in eight specs |
| early_access | 0 of 7 | all working (early retirees retiring 2024-2033) | Partly: withdrawals and conversions yes, 72(t) and the Rule of 55 no |
| inherited_10yr | 0 of 7 | 6 working, 1 inherited IRA | No: Owl has no inherited IRA |
| ss_bridge | 1 of 7 | 6 working (newly retired couples retiring 2024-2026) | Withdrawals yes; the claiming-age search is refused as too slow |
| income_valley | 6 of 7 | 1 data gap | Yes, by Roth conversions; yearly tax figures not returned |
| shortfall_risk | 6 of 7 | 1 data gap | Yes |
| bracket_usage | 5 of 6 | 1 data gap | Yes, by withdrawals; but the claim is defined against a taxable-first base order that Owl solves only as a 54 s mixed-integer program, which is refused |

That is 18 of 77 specs kept. 55 are out because the person is still working in some
draws, 3 because of a data gap and 1 because the client holds an inherited IRA. Of the
four claims the 18 specs test as primary, only shortfall risk was measured at this
page's date, by a stand-in rule with its own threshold (15% failure; the benchmark fires
below 75% success). Since MVP1 step 4 the interim rules measure three of the four on Owl
until the supplied weakness library arrives; their scores on the 144 benchmark records
are in [benchmark/mvp1/weakness_table.md](../../benchmark/mvp1/weakness_table.md). The
fourth, the bridge to Social Security, is a claim made early although a later claim
would pay. Since interim-0.2 the interim rule of that name measures the savings drawdown
before Social Security instead, and the table follows the claim with a diagnostic.

**Options for people still working**, with what each costs:

1. **Lift the scope rule and take contributions as inputs.**
   - It costs almost no speed: one working client's run took 11.4 s with the two safe
     speed changes, against 11.6 s for the retiree in the same sweep.
   - Owl then projects the saving years exactly as entered and optimizes withdrawals
     and conversions around them.
   - It still cannot choose a contribution change. The four contribution claims could
     be detected, and a change priced as a what-if, but Owl would not find the change.
   - Contribution limits must be checked outside Owl.
2. **Search over contribution levels outside Owl.** Run Owl at several deferral levels
   and pre-tax/Roth splits, with IRS limits applied by the adapter.
   - Ranking candidates by Owl's own objective does not work. Under maximum bequest the
     value rises with every dollar saved and every year worked, so it always picks the
     largest.
   - A useful answer, such as the lowest saving rate that keeps simulated success above
     a target, needs a threshold search on simulated success. For one dimension with
     about 7 candidate levels, bisection needs about 3 simulations. That is about 18 s
     with the two safe speed changes, about 10-11 s with damping 0.7 as well, and about
     94 s today (estimates from measured parts). Adding the pre-tax/Roth split
     multiplies that.
   - Not built.
3. **An engine with contribution decision variables.** This is the supplied engine, or
   a change to Owl. Not measured.

## What Owl decides, takes as given, and cannot model

**Decides (optimizes):**

- Roth conversions by person and year.
- Withdrawals by person, account and year.
- First-year spending under maximum spending, or the bequest under maximum bequest.
- Surplus deposits to the taxable account.
- Claiming ages, but only through its `withSSAges="optimize"` search. The adapter
  refuses it because it is slow: 12.2 s against 0.13 s for one solve. On the demo
  client it moves claiming from 67 to 70 and raises the bequest from $391,918 to
  $478,744 (+22%), a gain the prototype does not show. Allowing the search would not
  be enough: simulated paths run with claiming ages fixed, and the strategy carries
  only conversions and withdrawals.

**Takes as given (inputs):**

- Wages and all contributions.
- The retirement date, which exists only as the year the wage rows stop.
- The asset mix and its glide path.
- Social Security benefit and claiming ages.
- Pensions and other income.
- The spending need and its profile.
- Life expectancy.
- The state of residence.
- An ACA benchmark premium before 65. The demo sets none: adding a $12k premium moves
  the demo's success from 0.59 to 0.49.

**Cannot model:**

- Inherited IRAs and their 10-year rule.
- 72(t) payments and the Rule of 55.
- After-tax 401(k) basis and the pro-rata rule.
- The Roth IRA income phase-out.
- Contribution, catch-up and HSA limits.
- Head of household filing.
- Replaying a fixed strategy. Owl has no way to pin withdrawals, so every simulated
  path re-plans them. (Since step 2 the replay does this outside Owl.)
- Unfunded amounts. Owl re-plans rather than leave a gap, so the unfunded rate is
  always zero. (The replay can leave a gap; its unfunded rate is not defined yet, so
  the engine still reports zero.)
- A bracket-target conversion rule.
- A proven optimum. Its loop can settle at different points: about 0.4-0.7% apart for
  an optimized plan, and up to 9.1% apart for heirs on one simulated path, depending on
  the damping weight.

**Computed inside Owl but not returned by the adapter:**

- Yearly taxable income and MAGI, and the bracket fill (from which a federal bracket
  can be read, but not an effective marginal rate).
- Social Security taxability, IRMAA and NIIT by year.

The income-valley, RMD-pressure and ride-along weakness tests read these, and also need
an effective marginal rate, which would have to be computed from them. Returning what
Owl holds is an adapter change, likely cheap but not measured.

**Modelled differently from the benchmark's checker:**

- Owl's state data taxes Minnesota Social Security in full.
- Owl enters New Jersey's pension and IRA exclusion as zero.
- Owl caps HSA withdrawals at qualified medical costs in every year. Since MVP1 step 2b
  the replay keeps that cap for the optimized plan only until the holder is 65, and
  since 2026-12-09 for the base plan too.
- Owl discounts tax-deferred and HSA money left to heirs by the plan's heirs' rate
  (30% in the demo); the checker takes 24% off pre-tax money only and counts the HSA in
  full.

The coverage table has the detail and the citations.

## What one simulated path does (and why it is slow)

This section describes the per-path Owl simulator, which MVP1 step 2 replaced with the
replay.

One path is one complete Owl solve of the whole plan (35 years for the demo). The path
supplies that path's yearly returns and inflation, and the committed Roth conversions
are pinned: every year's for the plan as it stands (none), and the first year's for
the optimized plan. Owl then re-plans every withdrawal, and every conversion that is
not pinned, knowing the whole path. The solve is not one linear program; it is a loop:

1. **Build the linear program in Python.**
   - 665 constraints by 1,019 variables, with about 3,700 non-zeros.
   - No integer variables.
   - Owl builds the rows that never change once per solve and replays them on later
     passes (`_fixedAcrossIterations`). On every pass it rebuilds the rows that depend
     on the loop (net cash flow, taxable income, capital-gains brackets and others) and
     assembles the whole matrix again through Python lists (`varmap.py` index lookups,
     `abcapi.py` `addElem`).
2. **Solve it with HiGHS from a cold start.**
   - Each pass creates a new `highspy.Highs` object, runs presolve, and takes about 690
     simplex iterations (686 on average).
   - Owl passes the previous pass's solution to HiGHS only as a mixed-integer start
     hint (`setSolution` in `plan.py` `_run_highs`). It never passes a simplex basis,
     so each pass starts cold.
3. **Recompute the nonlinear items from the answer:**
   - Medicare premiums and IRMAA;
   - the taxable share of Social Security;
   - capital-gains brackets and NIIT;
   - the senior deduction phase-out;
   - the taxable account's gain fraction (the share of each withdrawal that is a
     capital gain).
4. **Repeat until the objective and the fed-back items settle,** or until Owl detects a
   cycle, detects stagnation or reaches its iteration cap.
   - On the 20 timed paths this takes 4 to 27 passes, 15.6 on average (13.3 over all
     100 spending paths). Optimize at mean rates takes 9.
   - All 20 timed paths ended "oscillatory". For 15 of them the loop converged after
     the objective went up and down on the way. For the other 5, Owl detected a cycle
     between two plans and kept the better one.
   - On one captured path of 18 passes, from the eighth pass on the previous pass's
     basis was already optimal or nearly so: a warm start needed 0-1 simplex
     iterations and 1-3 ms. Owl solved each of these passes from scratch again, in
     15-25 ms.

**Where one path's 0.36 s goes** (one core, demo, 20 paths × 3 repeats):

| Part | Time per path | Share |
| --- | --- | --- |
| HiGHS solving, about 15.6 cold solves | about 280 ms | 77% |
| Building the linear program in Python | about 45 ms | 12% |
| Nonlinear updates, setup, copying the template, other Python | about 40 ms | 11% |

Copying the template is 0.3 ms and building the Owl plan from the case is 2 ms, so the
adapter's own plumbing is negligible.

**Why one plan's simulation is about 235 solves:**

- 100 paths at maximum spending give success, shortfall severity and sustainable
  spending.
- About 60 maximum-bequest solves, one per funded path, give median net to heirs.
- 3 stress tests × 25 paths give the healthcare, early-retirement and inflation risks.

That is roughly 3,200 linear programs (from the measured pass counts) and 73 s of one
core per plan. A run simulates both the base plan and the optimized plan, so it needs
roughly 6,500.

**Why threads do not fix it.** The adapter runs paths in a pool of min(8, CPU count)
threads: 4 on the machine measured here. HiGHS releases
Python's lock (the GIL) while it solves, but the Python part of each solve (building,
updating) does not. Threads give 2.2-2.5× on 4 cores, and processes give 3.8-4×.

**What does fix it:**

| Change | One path | One simulation on 4 processes | Effect on figures | Where |
| --- | --- | --- | --- | --- |
| Today (4 threads) | 0.36 s | 31.4 s on threads | — | — |
| Processes instead of threads | same | 19.0 s | none | adapter: about 25 lines for a pool forked per call, 60-100 for a long-lived pool |
| Warm-start HiGHS from the previous pass, reset at each solve | 3.6× faster | 6.0 s | ≤ 0.02% on 20 demo paths; −0.07% on one borderline widow path, enough to flip its verdict | Owl `_run_highs`, about 15 lines |
| `relTol` 1e-3 (equal to the adapter's 0.1% gap floor) | 1.4× faster | 16.4 s | ≤ 0.04% on 20 demo paths; −0.05% on that widow path (also flips it) | adapter options, one line |
| **The safe set:** warm start and `relTol`, on processes | not timed alone | 5.8 s | demo and couple: success and risks identical, the rest within 0.2% | as above |
| Damp the loop less (`_PSI_DAMP` 0.3 → 0.7) | 2.1× faster (8 passes) | 9.9 s | moves borderline verdicts and heirs; see [below](#the-damping-weight) | Owl constant |
| All three, on processes | 7.0× faster (0.05 s, about 6 passes) | 3.4-3.5 s | demo: success and risks identical; spending within $4; heirs within 0.31% | as above |

Across all of the demo's path solves, Owl's loop takes 13.8 passes on average today,
11.8 with the safe set and 5.9 with damping 0.7 as well. (The 15.6 above is the mean
over the 20 timed paths. Over all 100 spending paths it is 13.3, about the same as for
heirs and stress solves.)

Notes on the changes:

- **Reset the warm start at each solve.** Carrying the basis from one path to the next
  is no faster (3.37 s against 3.38 s). It also makes results depend on which path a
  worker solved before, so figures change from run to run.
- **Keep the warm start out of the counterfactual tools for now.**
  - The settle steps behind `resolve_under`, `evaluate_fixed` and the sensitivities
    were tested on 22 cases. The warm start moved 73 of 837 settled answers by more
    than the gap the adapter reports, 6 of them by more than 1% (up to 3.06%).
  - For example, a client claiming at 70 under a Social Security cut gets $58,462
    today against $56,741 with the warm start (−2.94%, reproduced twice), while the
    adapter reports a gap of 0.18%.
  - On simulated paths it moves spending only slightly (it alone flips the one
    borderline widow path in the `relTol` note below). So apply it to simulated paths
    only
    (`OwlCore._on_path`). The optimize step then runs without it, which costs at most
    about 0.1 s.
- **`relTol` 1e-3.**
  - It stops the loop once the objective moves by less than 0.1%. That is the floor
    the adapter already uses for its reported gap, so the reported gap does not change.
  - It removes the iteration-cap stops that today end 44 spending and stress solves
    on the 16 original cases.
  - It biases each path's spending slightly low: about 0.008% of the need below
    today, and 0.013-0.021% below a tight-tolerance answer. That is small, but it
    decides a verdict on a path that close to the need. One widow's path truly passes
    by $1-2 and fails with it.
- **Where the time goes with all three changes.** A path is 0.052 s with about 6 HiGHS
  runs of 2.9 ms each. HiGHS is now only a third of the time. Most of the rest is Owl's
  Python assembly of the linear program. Owl already builds the rows that never change
  once per solve, but on every pass it rebuilds the rows that depend on the loop and
  assembles the whole matrix again. Keeping one HiGHS model and updating only the
  coefficients that change would be an Owl change. It could give up to about 3× more
  per solve; that is an upper bound, not measured.

### The damping weight

`_PSI_DAMP` is the weight Owl gives each new estimate of the Social Security taxable
share (`plan.py:116`). At 0.3 the loop converges slowly. Owl's own source warns that
the outcome is chaotic in the weight: 0.4 and 0.7 broke a case that 0.3, 0.5, 0.6 and
0.8 all solve (`plan.py:6234-6237`).

**How it was tested.**

- Weight 0.7 was compared with 0.3, both with the safe set, on 22 cases: 21 retirees
  and the working client.
  - 16 cover the demo and 7 variants of it, 5 couples, a widow, a modest single and
    the working client.
  - 6 were built to stress Social Security taxability: a single who claimed at 70 with
    a large IRA (as two cases, maximum bequest and maximum spending), a retiree
    aged 62 who claims at 70, a couple 20 years apart in age, a couple with a
    non-indexed pension, and a single with royalty income.
- They ran on three path banks: `owl-mc-v0` and two 200-path banks (seeds 2002 and
  7331).
- That is about 60,700 simulated solves (about 27,200 at 0.7, as many at 0.3, and the
  rest on today's code) and 2 × 884 counterfactual settles.
- A second agent rewrote the patch from the spec and re-ran the tests independently.
  Where the two disagreed, its numbers are used.

**What 0.7 does not break:**

- Every optimize step that settles at 0.3 also settles at 0.7, though its objective
  moves by up to 0.39% (mostly 0.1% or less). No path or settle that has a plan at 0.3
  lost it at 0.7.
- Exactly one path solve became unusable at 0.7 that 0.3 handles: an iteration-cap
  stop on a heirs path, with a value within 0.14% of the 0.3 answer.
- Unusable heirs solves fall from 54 to 8 on the 16 original cases.
- It removes 3 unsettled results from the counterfactual tools and adds none.
- On spending paths it lands nearer the loop's true answer than 0.3 does. This was
  checked against a tight-tolerance reference on 240 paths.

**What 0.7 changes:**

- **Borderline verdicts.**
  - 10 of 19,425 success verdicts flip, all from fail to pass and all within 0.021% of
    the need.
  - The shift is one-way, not random: 0.7 raises a path's spending slightly on 90% of
    paths (median +0.0145% of the need).
  - One client's healthcare risk halved, from 0.08 to 0.04 on a 200-path bank.
- **Heirs.** Owl's heirs loop can settle at two distinct answers, and the weight picks
  which.
  - Where both weights report a settled answer, the heirs value differs by more than
    0.1% on 26.5% of paths, by up to 9.1%. On one path it is $125,705 at 0.3 and
    $137,145 at 0.7, and both are reported converged.
  - Median net to heirs mostly moves by 0.7% or less. On one modest single client it
    goes from $790 to $14,898.
- **0.5 is not a middle ground.** On a 200-path bank it flipped a verdict that 0.7
  does not, from pass to fail, against 0.7's one-way shift toward pass. It is also
  slower (7.8 s a run).

**Before adopting it:**

- Decide how to handle the heirs problems below, which exist at either weight.
- Pin the weight and record it in `ADAPTER_VERSION`, since it is a private,
  process-wide Owl constant.
- Re-run the 22-case suite at every Owl upgrade. Accept the upgrade only if:
  - every optimize step settles or fails as it does at 0.3;
  - there is no new no-plan or unsettled result against 0.3;
  - every verdict flip is within the adapter's 0.1% tolerance of the need.

### Problems found on the way

These exist in today's code too. The speed changes end the unusable spending and
stress solves and shrink some of the other problems, but remove none of the problems
listed below:

- On the 16 original cases, today has 106 unusable path solves out of about 7,500: 62
  heirs solves, and 44 spending and stress solves stopped at the iteration cap. The
  safe set removes the 44 and cuts the heirs ones to 54. Damping 0.7 cuts those to 8:
  7 of the 54 remain, and one is new (a heirs solve that 0.3 handles).
- Damping 0.7 also removes 3 of the 15 unsettled counterfactual settles. The three
  cases listed below still fail at either weight.

The problems:

- **Unusable heirs solves are used without a flag.**
  - When the heirs loop ends with an unsolvable iterate, the adapter takes Owl's early
    fallback value. When it stops at the iteration cap, the adapter uses the value as
    is. When it finds no plan, the adapter counts $0 (see the next problem).
  - On the 16 original cases, 62 heirs solves are unusable today, 54 with the safe set
    and 8 with damping 0.7. Of these, 52, 50 and 6 end with an unsolvable iterate; the
    rest stopped at the iteration cap or found no plan. Today's count was re-checked
    independently on 7 of the 16 cases.
  - These drive median net to heirs for some clients. The modest single's median is
    $790 at 0.3 and $14,898 at 0.7, because the weight decides which tight paths fall
    back.
  - Fix: flag the figure, or re-solve those paths at another weight.
- **Funded paths count $0 for heirs.** For a couple 20 years apart in age, the heirs
  solve finds no plan on 13 paths that the spending pass funds: 7 in the base plan and
  6 in the optimized plan (12 in all at damping 0.7). On the 16 original cases it
  happens on 3 paths today and with the safe set, and on 1 at 0.7. Owl's starting guesses
  make the first linear program infeasible before the loop can adjust. The adapter
  counts $0 heirs on those paths.
- **Some counterfactual settles never settle,** at either weight. Three cases fail:
  - a demo variant under longer life;
  - the modest single under a Social Security cut;
  - the working client under higher inflation.

  The tools fail on these.
- **The loop's tolerance decides borderline verdicts.**
  - The adapter accepts an answer within 0.1%, so a path within a few dollars of the
    need can pass or fail on the setting.
  - Against a tight-tolerance reference, both weights have outliers beyond 0.1%: up to
    +0.20% at 0.7 and −0.17% at 0.3.

**Tried and rejected:**

- **Capping the loop (`maxIter` 5).** 2.5× faster, but it returns the best plan so
  far, which biases spending low by 0.3% on average. Damping 0.7 gets most of that cut
  (2.1×) without the downward bias, though it moves other figures (see
  [The damping weight](#the-damping-weight)).
- **HiGHS settings** (presolve off, interior point, primal simplex, parallel, thread
  count): 0.8-1.1×.
- **Seeding each path from one fixed basis:** half the simplex iterations, no change in
  time.
- **MOSEK:** installed but unlicensed.
- **Tuning the thread pool** (GIL switch interval, 8 threads): no better.

## Performance cost per capability

Times are on 4 cores for the demo retiree unless noted. "Today" is the adapter as
committed. "Safe set" is the warm start on simulated paths and `relTol` 1e-3, on a
4-process pool, with damping left at 0.3. "All three" adds damping 0.7. Both pools
were forked from the warm parent on each call; a long-lived pool with the changes was
not measured. Estimates are marked. Safe-set estimates take 5.8 s per simulation,
the demo's measured figure.

**One plan's simulated figures (100 paths):**

| Figure | Owl solves | Today | 4 processes, Owl unchanged | All three |
| --- | --- | --- | --- | --- |
| Success, shortfall severity, sustainable spending | 100 | 12.7-13.4 s | 8.4 s | 2.1 s with heirs |
| Median net to heirs | about 60 | 7.5-8.5 s | 3.3 s | (in the line above) |
| Healthcare, early-retirement and inflation risks | 25 each | 10.3-11.6 s for all three | 2.2, 2.5 and 2.7 s | 1.25 s for all three |
| All seven | about 235 | 31.4 s | 19.0 s | 3.4-3.5 s |

With the safe set, all seven take 5.8 s: the demo's base and optimized simulations
took 5.77 and 5.82 s. The split by figure was not measured.

Each figure's cost is marginal on top of the 100 paths: heirs runs only on paths found
funded, and each stress test compares against those paths. Dropping a stress test
saves its own cost only.

**Whole runs and tools:**

| Capability | Today | Safe set | All three | Notes |
| --- | --- | --- | --- | --- |
| Non-engine work (checks, weakness stub, comparison, claims, guard, log) | 3-4 ms warm (6-7 ms inside a measured run) | the same | the same | not worth optimizing |
| Optimize (two solves) | 0.27 s | 0.16 s | 0.10 s | the safe-set figure includes the warm start; without it, as recommended, it falls between 0.16 and 0.27 s |
| Whole run, demo retiree | 63.5-65 s | 11.8 s | 7.0 s | measured through `Analyst.run` |
| Whole run, working client | 64.8 s (one run) | 11.4 s (one run) | 7.5 s (one run) | retirees-only check bypassed to time it; all three columns timed through the engines directly (the demo took 66.3, 11.6 and 7.2 s the same way) |
| Whole run, retired couple (58 and 60), 35 years | 100-101 s (one run each) | 19.1 s | 14.4 s | |
| Whole run, couple, 50 years | 222 s (one run, not re-checked) | 31.8 s (one run) | 27.3 s (one run) | through the engines directly |
| ACA premiums before 65 (loop mode) | +2.5% per path | +5% a run (12.2 s against 11.6 s, one run each) | +17% per path; +15% a run and per simulation in the damping test (8.3 s against 7.2 s; simulations 4.09 s against 3.57 s, one run each) | allowed today; the demo sets none |
| Two users at once on 4 cores | about 127 s each (estimate) | about 24 s each (estimate) | 13.1 s each | the single-run time × the number of users |
| Fresh process start (imports) | +1.7-1.8 s, or 2.5 s with the LLM policy | 0 in a warm server | 0 in a warm server | |
| `resolve_under`, `evaluate_fixed` | 0.26-0.45 s | not measured (no warm start) | 0.10 s | |
| Sensitivities (14 settles, 28 solves) | 4.45 s | not measured (on the pool, no warm start) | 0.47 s on the pool | serial today |
| Counterfactual card, one scenario | 95 s (one run) | about 18 s (estimate) | 10.9 s | 3 simulations |
| Regret matrix, 3 columns | 280 s (one run) | about 52 s (estimate) | 33 s (two runs) | 9 simulations |
| Regret matrix, 5 columns | 763 s (one run) | about 145 s (estimate) | about 91 s (estimate) | 25 simulations |
| Claiming age, Owl's search (refused) | 12.2 s per search solve, single (a settled optimize about 24 s, estimate); 67 s couple (earlier report, not re-measured) | not measured | 6.4 s single; 34 s couple (one run) | stays slow: runs in Owl's own threads |
| Claiming age, yearly grid of fixed-age settles | 3.2 s single (serial), 33.5 s couple (4 threads; 91 s serial) | not measured | 0.38 s single; 3.6 s couple (one run) | same answer single; −0.45% couple; the simulator does not yet take the chosen ages |
| Retirement date or saving level (threshold search, 3 simulations) | about 94 s (estimate) | about 18 s (estimate) | about 10-11 s (estimate) | not built |
| 1,000 paths, main figures, one plan | about 120-130 s (estimate) | about 17-22 s (estimate) | 12.9 s | all seven about 34 s per plan with all three (estimate) |
| Taxable-first base order (refused) | 54 s per optimize solve (one run) | not measured | not measured | mixed-integer |
| Exact Social Security taxability (refused) | 4.7 s per optimize solve | not measured | not measured | +14% bequest in the optimizer; its conversions pinned in a loop-mode solve give +0.9% (simulated effect not measured) |
| ACA credit co-optimization, `withACA="optimize"` (refused) | 8.3 s per optimize solve | not measured | 7.6 s (one run) | on the demo with a $12k benchmark premium added: +30% bequest in the optimizer; its conversions in loop mode give +3.4% |
| Exact tax modes on every simulated path (refused) | about 29-53 s (senior bonus, NIIT, Medicare), about 183 s (LTCG), about 110 min serial (SS taxability) per simulation, all estimates | not measured | not measured | mixed-integer on every path |
| LLM wording | not measured | not measured | not measured | estimated 1.2 / 4.0 / 11.5 s; no timeout on the default Anthropic client (the gateway path allows 120 s) |

The code refuses the exact modes for speed. The measurements add a second reason to
keep them refused: they raise the optimizer's number far more than the simulator can
show. The simulator re-plans every path in loop mode, and Owl cannot pin withdrawals:
even with the exact plan's conversions pinned in every year, a loop-mode solve gives
only +0.9% (SS taxability) and +3.4% (ACA). An optimum 14% or 30% above what the
simulated figures support would mislead.

## Speed options

These options were for the per-path Owl simulator. MVP1 step 2 took the last one, a
replay simulator, with its own rules (V0h, from the study's V0, and B0) rather than the
fixed schedule
measured here.

**Safe to adopt now**, in order of value, all measured on the demo unless marked:

1. **The two safe per-solve changes:** a warm start for HiGHS within each simulated
   path, reset at each solve, and `relTol` 1e-3.
   - With the process pool (option 2), a run drops from about 65 s to 11.8 s (5.5×),
     and a retired couple's from about 101 s to 19.1 s.
   - The warm start is in Owl (`_run_highs`): an upstream pull request, or a small
     patch the adapter applies. Apply it to simulated paths only.
   - `relTol` is one line in the adapter.
   - Bump `ADAPTER_VERSION`: figures move by about 0.01-0.2%, and more on borderline
     paths.
2. **A process pool instead of threads.**
   - A long-lived 4-process pool, started from a fork server with Owl already imported,
     gives exactly the same figures.
   - It uses about 0.6 GB for 4 workers.
   - A pool forked from the warm parent on each call is as fast; the measured runs
     used it. Forking needs HiGHS's scheduler reset first, and forking inside a
     multithreaded web server is risky in general.
   - A new pool per call from a fork server is about 9% slower.
3. **Cache the base plan's simulation, and compute it when the plan is loaded.**
   - The base plan is simulated as it stands, without the optimizer, so its figures
     depend only on the plan, the market set, the assumptions and the engine version.
   - A cached run is about 6 s with the safe set, which brings it under 10 s on 4
     cores without the damping change. With damping 0.7 as well it is about 3.6 s.
     Both are estimates: one simulation plus optimize.
4. **Send the code-written reply first.**
   - The code already has a code-written renderer (`plain_render`, the scripted
     policy's wording) and a guard fallback (`standard_honest_reply`). A model run uses
     neither unless the guard rejects the model's text.
   - Render and guard `plain_render` when the engines finish and show it, then swap in
     the model's wording when the guard passes it.
   - With the speed changes, the model call would be one of the largest waits (typical
     estimate 4.0 s, range 1.2-11.5 s, against 5.8 s per simulation with the safe set).
   - Set a timeout of about 10-15 s on it. The default Anthropic client has none, so a
     stalled connection hangs the run; the gateway path allows 120 s.
5. **Serve from a warm process.** Importing Owl and the adapter at start-up saves about
   1.7-1.8 s per request against one CLI process per request, or about 2.5 s with the
   LLM policy, which also builds the model client.

**Needs a decision about figures first:**

6. **Damping 0.7.** It takes the run from 11.8 to 7.0 s, and a couple's from 19.1 to
   14.4 s. In about 27,200 solves at 0.7 it lost no plan, and only one heirs solve
   that 0.3 handles became unusable (within 0.14%). But it moves borderline verdicts
   and heirs; see [The damping weight](#the-damping-weight) for what to settle first.

**Smaller wins:**

- Run the sensitivities' 14 settles (28 solves) on the pool.
- Choose claiming ages with a yearly grid, not Owl's search.
- A corrected "bequest first" pass: one maximum-bequest solve at the spending need per
  path gives success and heirs together, and unsettled answers are re-solved at
  maximum spending.
  - With all three changes and a corrected stress test, it takes one simulation from
    3.4 to 2.6 s on the demo, with figures identical (level pass 2.1 → 1.7 s, stress
    1.25 → 0.94 s).
  - It was not measured with the safe set.
  - On a 97%-success plan the corrected stress is slower, so keep today's stress there.

**Not recommended for speed:**

- **Fewer paths.** Owl's figures are already noisy at 100: the same optimized plan
  scores 0.60 on `owl-mc-v0` and 0.675 on another 200-path set. One plan's success
  has a standard error of about 4.8 points at 100 paths. If precision matters, 1,000
  paths take 12.9 s per plan for the main figures with all three changes (about
  17-22 s with the safe set, estimate).
- **A vectorized replay simulator** that applies a fixed schedule instead of
  re-planning each path.
  - It is much faster: all seven figures in 0.4-0.9 s per plan, and 1,000 paths in
    about 1-2 s.
  - It changes what the figures mean. Out of sample, the optimized plan's success is 3
    points lower and the improvement it reports shrinks from 4 points to 1. On
    `owl-mc-v0`, heirs are 20-22% lower.
  - Worth it only if the fixed-schedule meaning is wanted, or many more paths are
    needed.

**Latency budget on 4 cores, with the safe set and processes** (with damping 0.7 as
well, in brackets):

| Under 10 s | Under 30 s | Over 30 s |
| --- | --- | --- |
| Whole run with the base plan cached: about 6 s (3.6 s), estimates | Whole run, retiree 11.8 s (7.0 s) or working client 11.4 s (7.5 s), before LLM wording | Whole run, 50-year couple: 31.8 s (27.3 s), one run each |
| Optimize, `resolve_under`, `evaluate_fixed`, sensitivities | Whole run, retired couple: 19.1 s (14.4 s) | Regret matrix, 3 columns: about 52 s, estimate (33 s); 5 columns: about 145 s (about 91 s), estimates |
| Claiming age by grid for a single, plus a simulation of the choice: about 6-9 s (estimate) | Run plus LLM wording, an estimated 1.2-11.5 s more, unless the code-written reply goes first | All seven figures on 1,000 paths with Owl (about 68 s a run with all three, estimate) |
| | Counterfactual card: about 18 s, estimate (10.9 s) | Exact tax modes on simulated paths; taxable-first base order |
| | Two users at once: about 24 s each, estimate (13 s each) | Simulating every point of a grid |

The single claiming-grid estimate adds one simulation (5.8 s) to the grid's time, which
is 0.38 s with all three changes and 3.2 s today; the grid was not timed with the safe
set. For a couple the grid took 3.6 s with all three changes and 33.5 s today on
threads, plus about 9 s to simulate the choice.

**Capacity.** One 4-core machine serves about one demo run every 12 s with the safe set
(estimate), about one every 6 s with the base plan cached, or one every 6.5 s with all
three changes (measured with two users at once). N users at once each wait about that
interval × N, so a busy service needs more cores, or the base-plan cache, to keep the
typical wait under 10 s. A simulation with all three changes uses about 12.5 s of one
core at 93% parallel efficiency, so it should scale almost linearly with cores (not
tested beyond 4).

None of these changes is in the code yet.

## How the numbers were measured

- **Setup.**
  - A 4-core Linux container, Python 3.13, `owlplanner` 2026.11.19, `highspy` 1.16.1.
  - The demo client `job_loss_at_58_owl` on `owl-mc-v0`: 100 paths, seed 1001.
  - A retired couple aged 58 and 60 (a 35-year plan built from the tests' couple), and
    a 50-year couple (the tests' couple with life expectancies raised to 111 and 103).
  - A working client (wages $120k and a $20k 401(k) to 62), timed by bypassing the
    retirees-only check after validation.
- **Timing.**
  - Every timing ran inside the process with imports excluded.
  - A file lock kept one measurement on the CPU at a time.
  - Figures are medians of 3 repeats, with the spread recorded.
  - Some long runs were repeated only twice, and several only once: today's couple
    run (once through `Analyst.run`, 100 s, and once through the engines, 101 s), card and regret matrices, taxable-first, the couple's claiming search and
    grids, the ACA optimize solve with all three changes, and the 50-year couple (on
    unchanged Owl, and with the safe set and all three in the damping test). The table
    marks them.
- **Checks.**
  - Each group was re-checked by an independent verifier that re-measured most of its
    numbers; where they differed, the re-measured value is used. Not re-measured:
    today's 50-year couple (222 s), today's regret matrices (280 s, 763 s), Owl's
    couple claiming search (67 s) and the exact-mode simulation estimates. The "all three"
    column comes from one final check.
  - The safe set and the damping weight were tested last, on 22 cases (21 retirees
    and the working client) and
    three path banks (about 60,700 simulated solves and 2 × 884 counterfactual
    settles). A tight-tolerance reference (`relTol` 1e-8, up to 300 passes) was used on
    240 paths. A second agent rewrote the patch from the spec and re-ran it; its
    numbers are used where they differ (the safe-set demo run is 11.8 s, not 11.4 s).
    The demo, couple and all-three run times in the tables come from that re-run. Not
    re-checked: the 0.5 weight's results, and today's runs on 9 of the 16 original
    cases.
  - The earlier figure of "1.3× from threads" was wrong. It is 2.2-2.5×.
  - The speed changes were timed through the real seams (`Analyst.run`,
    `OwlSimulator`, the engines directly) with Owl patched in the process. The
    repository was not changed.
- **Not measured:**
  - a real LLM call (no gateway here);
  - the supplied weakness library;
  - the exact tax modes with the speed changes, except one ACA optimize solve (7.6 s
    with all three);
  - a long-lived pool combined with the speed changes;
  - the safe set with the warm start kept out of the settle steps, as recommended (the
    measured safe set applied it everywhere).
- **Where the scripts are.** The measuring scripts are not in the repository.

Earlier docs gave "about 75 s a run". Measured, it is 63.5-65 s.
