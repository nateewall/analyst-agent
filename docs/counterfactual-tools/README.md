# Build Playbook Part 9: Counterfactual analysis tools

As of 2026-12-04. A proposal: nothing here is decided. This is Part 9 of the build
playbook, exported from the working document.

- The scaffold for the core tier is `analyst_agent.counterfactual`, described in
  [scaffold.md](scaffold.md).
- This document was written against an earlier, larger agent design ("Part 8"). The
  agent in this repository is the single run in [`docs/agent-spec`](../agent-spec/README.md),
  which has no agent tools, no `edit_model` and none of the skills named below.
  [single-run-fit.md](single-run-fit.md) says how the core tier fits it, and which
  parts of "Fit with the analyst agent" below do not apply.
- For prototyping, the optimizer is Owl (`ANALYST_AGENT_ENGINES=owl`), not the Gurobi
  model this document describes. Since MVP1 step 2 the simulator is the replay, a numpy
  rule simulator ported from the replay study, not the simulator this document
  describes. See
  [single-run-fit.md](single-run-fit.md#owl-as-the-engine-what-its-figures-mean).
- The other parts this document refers to are not in this repository.

## Summary

Part 9 proposes 20 counterfactual tools on four shared foundations. Together they answer one client question: what happens to my plan if an engine assumption turns out different, and what does being wrong about it cost me? Nothing here is decided, and only a scaffold of the core tier is built.

**The core idea: every counterfactual is three runs, not two.**

| Run | Strategy | Assumptions | What it shows |
| --- | --- | --- | --- |
| Base | Recommended | Base | The plan as presented today |
| Exposed | Recommended, unchanged | Changed | What the client is exposed to if the assumption moves and nothing is done |
| Adapted | Re-optimized | Changed | The best available response |

- Exposed minus base is the damage.
- Adapted minus exposed is what re-planning recovers. This is also the regret of the recommended strategy under that scenario.
- A regret matrix is that second number for every candidate strategy against every scenario.

In the single-run scaffold, the "Base" run here is the run's optimized plan, called
`recommended` in code. The single run's own "base plan" is this document's "current
plan" row.

**Who computes what.** The Gurobi model answers "what would the best plan be if X were true". The numpy simulator answers "how would a given plan fare if X were true". Every tool below is one of those two questions, or a combination.

**Where it fits.** The tools sit in the engine layer, beneath `optimize_plan`, `simulate_strategy`, `get_sensitivities` and `edit_model` from Part 8. Three become new agent-facing tools; the rest run inside existing tools or offline.

**What this part rests on.** It was written without sight of the model code. Three facts were confirmed on 2026-12-03: the objective is linear; the model has a few special ordered set (SOS) constraints, so Gurobi solves it as a mixed-integer program; and the simulator can draw markets from a parametric model or by resampling history. "What the SOS constraints change", under the Gurobi tools, sets out the consequences.

```mermaid
flowchart TB
    agent["<b>Analyst agent tools: three new, one extended</b><br/>run_counterfactual · get_regret_matrix<br/>find_breakeven · get_sensitivities"]
    comp["<b>Composite tools</b><br/>C1 counterfactual card · C2 regret matrix<br/>C3 attribution of a change<br/>C4 value of information · C5 value of re-planning"]
    gur["<b>On the Gurobi model: what would be best</b><br/>G1 re-solve under a scenario<br/>G2 evaluate a fixed strategy<br/>G3 sensitivities from duals and ranging<br/>G4 break-even · G7 explain infeasible<br/>G5 hedged solve · G6 nearest counterfactual"]
    sim["<b>On the numpy simulator: how it would fare</b><br/>M1 simulate under a scenario<br/>M2 paired comparison · M3 flip attribution<br/>M4 bump sensitivities · M5 stress paths<br/>M6 scenario discovery · M7 assumption ranking<br/>M8 path reweighting"]
    found["<b>Shared foundations</b><br/>F1 scenario library · F2 strategy forms<br/>F3 shock bank · F4 run record and cache"]
    agent --> comp
    comp --> gur
    comp --> sim
    gur --- found
    sim --- found
```

Read it from the bottom up: the foundations make every run comparable, each engine answers its own question, the composite tools combine the two, and the agent sees only the top layer.

## Assumption map

How an assumption enters each engine decides which counterfactual is cheap, so the first build step is a typed map of every assumption. The rows below are a starting list for the engine team to correct.

| Assumption group | Examples | Owner | Enters the Gurobi model as | Enters the simulator as |
| --- | --- | --- | --- | --- |
| Expected returns | Return by asset class | Firm capital market assumptions | Constraint coefficients on the balance equations | Mean shift on stored shocks |
| Risk | Volatility, correlation, tails | Firm capital market assumptions | Only through the closed-form growth approximation | Scale and mix of stored shocks |
| Inflation | General, healthcare | Firm capital market assumptions | Right-hand sides and bounds if the model is nominal; coefficients if it is real | A path variable |
| Tax law | Future bracket rates, thresholds, IRMAA tiers, RMD age, a Social Security benefit cut | Law; preset by compliance | Thresholds are bounds or right-hand sides; rates are coefficients; a rule change alters the constraint set | Tax tables and rules |
| Longevity | Plan end age | Firm default; advisor may set | Number of periods (structure) | Years simulated |
| Client cashflow | Income, expenses, healthcare costs, one-off expenses | Client and advisor | Right-hand sides | Cashflow arrays |
| Client levers | Retirement age, claim age, savings rate | Client | Mostly right-hand sides and bounds | Cashflow arrays |
| Model conventions | Default withdrawal order, flat real spending, the growth approximation | Engine team | Code path | Rule switch |

Three cost classes follow from the fourth column:

1. **Objective coefficients, bounds and right-hand sides.** Cheapest. Gurobi's multi-scenario feature covers exactly these three kinds of change in one `optimize()` call ([Gurobi: Multiple Scenarios](https://docs.gurobi.com/projects/optimizer/en/11.0/features/multiscenario.html)), and its ranging attributes apply once the SOS choices are fixed.
2. **Constraint coefficients.** Change the coefficients and re-solve, starting from the previous solution. Local sensitivities still come without a new scenario solve, through the duals of the fixed model (tool G3).
3. **Structure.** Rebuild the model. Where possible, build to the longest horizon and switch years off with bounds, which moves longevity into class 1.

Design consequences:

- Returns are the assumption clients ask about most and sit in the expensive class for the optimizer. They are cheap in the simulator. The tools below lean on that.
- Client levers are already covered by `rank_levers` and Least-sacrifice change in Part 8. Part 9 uses the same machinery for the assumptions the client does not control.
- Each assumption also needs a disclosure class (key or protected). That list is still open with compliance (Part 2) and gates what outside callers may vary.

## Techniques

Eighteen techniques were considered; seventeen are proposed in four tiers and one already exists as Comparable strategies. Each is listed by the client question it answers, because that is how the agent will choose between them.

| # | Technique | Client question | Engine | Tier |
| --- | --- | --- | --- | --- |
| 1 | Three-run what-if (exposed and adapted) | What if this assumption is different? | Both | Core |
| 2 | Regret matrix \[1\]\[2\] | Which plan costs me least if I am wrong? | Both | Core |
| 3 | Local sensitivity from duals and ranging \[3\] | Which assumption matters most, per unit of change? | Optimizer | Core |
| 4 | Paired comparison on common random numbers \[4\] | Is that difference real or simulation noise? | Simulator | Core |
| 5 | Break-even and stability range | How wrong can the assumption be before the advice changes? | Optimizer | Second |
| 6 | Path attribution | In which futures does this hurt me? | Simulator | Second |
| 7 | Bump-and-revalue tornado \[4\] | Which assumption moves my odds most? | Simulator | Second |
| 8 | Stress paths and sequence reordering | What if the bad years come first? | Simulator | Second |
| 9 | Attribution waterfall (Shapley) \[5\] | Several things changed; which one drove the result? | Both | Second |
| 10 | Infeasibility explanation | Why can the target not be met, and what is the least that must give? | Optimizer | Second |
| 11 | Hedged solve: minimax regret, value of perfect information, value of the hedged solution \[2\]\[6\] | Is there one plan that does acceptably whichever is true? | Optimizer | Third |
| 12 | Scenario discovery \[7\]\[8\] | Under what combination of conditions does the plan fail? | Simulator | Third |
| 13 | Global sensitivity: Morris screening, Sobol indices \[9\]\[10\] | Across the whole plausible range, which assumptions drive the spread? | Simulator | Third |
| 14 | Value of information for a data gap | Which missing document would change the advice? | Both | Third |
| 15 | Nearest counterfactual \[11\]\[12\] | What would have to be true for my preferred strategy to be the best one? | Optimizer | Research |
| 16 | Value of re-planning (static against adaptive) | What is reviewing the plan every year worth? | Both | Research |
| 17 | Likelihood-ratio reweighting \[4\] | Can a market-assumption slider update without re-simulating? | Simulator | Research |
| 18 | Near-optimal alternatives \[13\] | What else performs nearly as well? | Optimizer | Exists (Comparable strategies) |

Notes on the choices:

- **Regret is the organizing measure.** It puts every strategy and every scenario on one scale: the gap to the best that was achievable in that scenario. That makes a current plan, a rule of thumb, an advisor-constrained plan and the optimum directly comparable.
- **Technique 15 is deliberately restricted.** Finding the smallest parameter change that makes a chosen solution optimal is a bilinear problem in general. Only the "relative" form, where the chosen solution must come within a set factor of the optimum, solves at the speed of the original model \[11\]. The tool below uses a preset list of mutable assumptions and a one- or two-dimensional search.
- **Technique 17 is a test, not a commitment.** Path weights degenerate over 30-year horizons. Re-transforming stored shocks (foundation F3) is exact and nearly as fast, so reweighting ships only if experiment Y3 shows a use for it.

Considered and left out:

- **Causal inference from observed client outcomes.** There is no outcome data before release. It belongs to the post-release evaluation in Part 6.
- **Distributionally robust optimization.** It changes what the engine recommends. Part 9 explains and stress-tests the recommendation the engine already makes.

One wording rule follows for Part 7: these are model counterfactuals. They state what the engine computes under a different input, not what will happen.

## Shared foundations

Four pieces sit under every tool. They are built first, and most of the design risk is in F2.

### F1. Scenario library

A scenario is a named, versioned set of assumption changes with an ID, an owner and an approval. Each change carries its cost class from the assumption map.

- The agent never types an assumption value. It picks a scenario by ID through `edit_model`, which already accepts a preset scenario as one of its four edit kinds (Part 8).
- Combined scenarios are declared in the library, not composed by the agent.
- Starter set to put in front of compliance and the investment office, values to be set by them: lower returns, higher inflation, higher bracket rates after a set year, a Social Security benefit cut from a set year, longer life, faster healthcare inflation, a poor first decade.
- Whether scenarios carry probabilities is an open decision. Minimax regret needs none; expected regret and value of information do.

### F2. Strategy forms

A strategy built for one scenario has to be carried into another, and how that is done changes every regret figure.

| Form | What is held fixed | Off-scenario behavior | Use |
| --- | --- | --- | --- |
| Schedule | Dollar amounts for every year | Can call for money an account does not have | What `simulate_strategy` takes today |
| Commit and recourse | Decisions for the first N years (default N = 1) | The remaining years are re-optimized, so it is feasible whenever any plan is | Regret of the decision the client makes now |
| Rule | A rule of state, such as "convert to the top of the 22% bracket" | Follows the balances as they turn out | Rules of thumb; adaptive policies |

- Proposed default: commit and recourse in the optimizer, because this year's actions are the only ones the client commits to today. In the simulator, the schedule with the existing repair rule and the unfunded amounts reported, as in Part 8.
- Every regret figure is stored with its form. Figures computed under different forms are never compared.
- Experiment Z4 tests this default against the alternatives.

### F3. Shock bank

The simulator stores its random draws once per market set: standard-normal shocks by path, year and factor, with the seed. Each scenario's returns and inflation are a fixed transform of those same shocks.

- Every strategy and every scenario then runs on the same underlying draws, so differences are paired and reproducible.
- The simulator supports both draw modes, so the bank has two forms: stored shocks for the parametric model, and stored sampled indices for resampled history, with scenario shifts applied to the drawn returns.
- This amends guardrail S1 ("market sets are locked") narrowly. The base set stays locked. Scenario sets are generated by code from the bank and a scenario ID; the agent cannot create one.

**The draw mode is itself an assumption.** Running the same strategies under both modes gives a model-risk column for the regret matrix: does the advice hold whichever market model is believed. Volatility, correlation and tail scenarios belong to the parametric mode. In the resampling mode the matching scenarios restrict or reweight the historical periods that are sampled. M8 applies to the parametric mode only.

### F4. Counterfactual run record and cache

One record per run: scenario ID and version, strategy version and form, both engine run IDs, market set and seed, solver status and gap, and the results. It extends the per-pass record L1.

- Every figure on a card or in a matrix traces to a record, as S4 and the claims contract in Part 7 require.
- Results are cached on model version, plan version, scenario, strategy version and form, so a matrix reuses cells that already exist.

## Tools on the Gurobi model

Seven tools, all built on one requirement: the model builder takes a scenario as an argument and keeps the solved model object alive for re-use. Names are placeholders, as in Part 8.

| Tool | Tier | Answers | Built from | Solves |
| --- | --- | --- | --- | --- |
| G1 `resolve_under` | Core | The best strategy if the scenario were true (the adapted run) | Multi-scenario attributes for class 1 changes; `chgCoeff` and a re-solve started from the previous solution for class 2; a rebuild for class 3 | 1 per scenario |
| G2 `evaluate_fixed` | Core | What a given strategy is worth under a scenario (the exposed run) | Committed decisions fixed with lower bound = upper bound; penalized slack on the funding constraints; the rest re-optimized | 1 per cell |
| G3 `get_sensitivities`, extended | Core | The value of one more unit of each assumption, and the range over which that holds | Duals (`Pi`), reduced costs (`RC`), ranging attributes (`SARHSLow`/`Up`, `SAObjLow`/`Up`, bound ranges); a dual formula for class 2; all read from the fixed model | 1 small LP (the fixed model) |
| G4 `find_breakeven` | Second | The assumption value at which the advice changes | Ranging interval first; then a coarse grid and bisection over G1 | About 10 to 20 per assumption |
| G7 `explain_infeasible` | Second | Why a target cannot be met and the least that must give | `computeIIS()` for a conflicting set; `feasRelax` with weights on the three client sacrifices | 1 to 2, plus the IIS search |
| G5 `solve_hedged` | Third | One strategy that holds up across the scenarios | One model with a copy of later-year variables per scenario and shared committed decisions | S + 1, one of them S times larger |
| G6 `nearest_counterfactual` | Research | What would have to be true for a preferred strategy to be within a tolerance of the best | The relative form \[11\] over a preset list of mutable assumptions; grid search where that form does not apply | Varies |

Build notes:

- **G1.** Keep the model object and pass the previous solution as the starting point for each re-solve. Experiment Z5 measures this against a fresh build and against the multi-scenario call.
- **G2.** Fixing decisions is a bound change, which is class 1. A whole regret-matrix column (many strategies, one scenario) can go through one multi-scenario call. The penalized slack turns "infeasible" into a measured unfunded amount by year and account.
- **G3, class 2.** For an assumption θ inside the constraint matrix, the change in optimal value is the duals times the change in the constraints at the current solution: dV/dθ = πᵀ(∂b/∂θ − ∂A/∂θ · x), with the sign set by the model's sense. One solve gives every return and tax-rate sensitivity. A three-year toy model built for this document gave 868.25 by this formula and 868.25 by re-solving at a bumped growth rate.
- **G3, limits.** Sensitivity information exists only for a basic solution: a continuous model solved by simplex or by barrier with crossover ([Gurobi: attribute types](https://docs.gurobi.com/projects/optimizer/en/13.0/concepts/attributes/types.html)). It is local and stops at the next bracket edge. When the solution is degenerate the duals are not unique, and the tool must say so instead of reporting one of them.
- **G4.** Conditions come from a preset list: the first-year action moves by more than a set amount, strategy A overtakes strategy B, or the target stops being met. The grid scan guards against more than one crossing. A two-assumption version returns a map of which strategy family is best where.
- **G5.** Minimax regret needs the per-scenario optima from G1 first, then adds one variable z with z ≥ best value in s minus this strategy's value in s, for every s. With probabilities it also returns the value of perfect information and the value of the hedged solution \[6\].
- **G6.** With one mutable assumption it reduces to G4, so its value is in two or more. It reveals the most about how the engine computes and stays internal.
- **G7.** An infeasible model can have several conflicting sets and Gurobi returns one, not necessarily the smallest ([Gurobi: compute IIS](https://support.gurobi.com/hc/en-us/articles/15656630439441)). Report it as one explanation. The relaxation ties to Least-sacrifice change and the standard honest reply S5.
- **Constraint dictionary.** G3 and G7 need a stable name and a plain-language label on every constraint, written by the engine team. Without it a dual or a conflicting set cannot be explained.

### What the SOS constraints change

Confirmed on 2026-12-03: the objective is linear and the model has a few special ordered set (SOS) constraints. Gurobi solves such a model as a mixed-integer program, which changes four things.

- **No duals from the main solve.** Gurobi reports duals only for convex continuous models ([Gurobi: Pi values for a MIP](https://support.gurobi.com/hc/en-us/articles/360034305272)). G3 therefore reads from the fixed model: `Model.fixed()` holds the SOS choices at their solved values and returns a model with no SOS constraints ([Gurobi: Model.fixed](https://gurobi.com/documentation/11.0/refman/py_model_fixed.html)). With a linear objective that model is a linear program, so duals, reduced costs and ranging are all available from it.
- **Those sensitivities hold only while the SOS choice holds.** Gurobi's own guidance is that fixed-model duals say little about what happens when a discrete choice changes. G3 labels every figure as valid on the current segment. The fixed model's ranging interval is an outer limit, not a guarantee, because the best SOS choice can switch inside it. G4 always confirms a break-even with full re-solves.
- **The places clients ask about are where this bites.** If the SOS constraints model cliffs or phase-ins, a counterfactual that crosses one is a jump the duals cannot see. The counterfactual card and the regret matrix use full re-solves and are unaffected.
- **Solver gap becomes part of every regret figure.** Regret is the difference between two optimal values. Gurobi's default relative gap is 1e-4 ([Gurobi: MIPGap](https://gurobi.com/documentation/11.0/refman/mipgap2.html)), which on a $2 million objective is about $200 per solve. Counterfactual solves should run with the gap at or near zero, the achieved gap is stored in F4, and a cell smaller than the gap is reported as zero.

Smaller effects by tool:

- **G1.** Class 1 changes still go through the multi-scenario feature. Other re-solves pass the previous solution as a MIP start.
- **G1, fast floor.** Re-solving the fixed model under a scenario is a linear program. For a maximization objective, and where the held SOS choice is still feasible, its value is a floor on the adapted value. It gives a cheap first answer and a starting point for the full solve.
- **G2.** In schedule form every decision is fixed, so the SOS choices are usually determined and the solve is a linear program. In commit-and-recourse form the later years keep their SOS constraints.
- **G5.** Each scenario copy carries its own SOS sets, so the discrete part of the hedged model grows with the number of scenarios. Experiment Z5 measures the solve time.
- **G6.** The relative form in \[11\] is a linear-programming result. It applies to the fixed model; otherwise G6 uses grid search.
- **G7.** `computeIIS()` works on mixed-integer models as well as continuous ones ([Gurobi: computeIIS](https://gurobi.com/documentation/5.6/refman/py_model_computeiis.html)).

One wording point for the pitch materials: a solve taken to a zero gap is still provably optimal. "Convex" describes the model once the SOS choices are fixed, not the model as a whole.

Near-optimal alternatives are already specified as Comparable strategies. One addition: among strategies within the tolerance, prefer the one with the lowest maximum regret from C2.

## Tools on the numpy simulator

Eight tools, all built on two requirements: the shock bank (F3), and keeping per-path outcomes for every run instead of only the summary figures.

| Tool | Tier | Answers | Built from | Simulation passes |
| --- | --- | --- | --- | --- |
| M1 `simulate_under` | Core | How a strategy fares under a scenario, on all seven dimensions | The scenario's transform of the stored shocks, then the existing vectorized run | 1 |
| M2 `compare_paired` | Core | Whether a difference between two runs is real | Per-path differences on the same shocks: mean and standard error, win rate, paths that flip each way with an exact interval | 0 extra |
| M3 `explain_flips` | Second | In which futures a change hurts | Features of the paths that flip from success to shortfall (first-decade return, worst five-year stretch, peak inflation, year of first shortfall) against the rest; a shallow tree for a readable rule | 0 extra |
| M4 `bump_sensitivities` | Second | Which assumption moves the client's odds most | Central differences on the same shocks, one pair per assumption | 2 per assumption |
| M5 `run_stress_paths` | Second | What happens if the bad years come first | Named paths from the library; the same yearly returns re-ordered worst-first, best-first and at random | 1 small |
| M6 `discover_scenarios` | Third | Which combination of conditions breaks the plan | A Latin hypercube sample over assumption ranges; each case labeled by whether the target is met; PRIM boxes or a shallow tree, with coverage and density \[7\]\[8\] | Hundreds, in batch |
| M7 `rank_assumptions` | Third | Which assumptions drive the spread over their whole range | Morris screening, then Sobol first-order and total indices on the survivors \[9\]\[10\] | Hundreds to thousands, in batch |
| M8 `reweight_paths` | Research | Whether a market-assumption slider can update with no new run | Likelihood-ratio weights on existing paths, with the effective sample size returned | 0 |

Build notes:

- **M2.** Pairing is what makes small counterfactual differences reportable. In a toy test for this document (2,000 paths, 30 years, two withdrawal rates) it cut the variance of the difference in success probability about 9-fold. Experiment Y1 measures the real figure.
- **M3.** The same stored outcomes give a conditional table at no cost, for example success probability among paths whose first-decade return is in the bottom fifth.
- **M4.** Success probability counts paths crossing a line, so small bumps give noisy differences. Bump by the step sizes used in the scenario library, report the standard error, and report smooth measures (shortfall size, wealth percentiles) beside it.
- **M5.** Re-ordering holds the average return fixed and changes only the sequence, which isolates sequence risk from return level. It is the simplest of these to show a client.
- **M6.** Each sampled case holds the strategy fixed (an exposure map). scikit-learn's decision tree is enough to start; PRIM is about a hundred lines of numpy.
- **M7.** This one is mainly for the team. It says which assumptions deserve scenarios in F1 and which can be left out.
- **M8.** The weight is a product over every year and asset, so it collapses onto a few paths for anything but a small shift. The tool refuses below a set effective sample size.
- **Where to prototype.** `mccheck` milestone M3 (Monte Carlo paths) is next and has no path generator yet. Building it on a shock bank from the start costs little and gives M1 to M5 an open test bed before the product simulator changes.

## Composite tools

Five tools combine the two engines. C1 and C2 are the ones clients and advisors will see most.

| Tool | Tier | Answers | Built from | Cost |
| --- | --- | --- | --- | --- |
| C1 `counterfactual_card` | Core | What one scenario does to this plan, and what re-planning recovers | Base (exists), exposed (G2, M1), adapted (G1, M1), compared with M2 | 2 solves, 2 passes |
| C2 `regret_matrix` | Core | Which strategy costs least if the assumptions are wrong | G1 once per column, G2 and M1 per cell | S + R×S solves, R×S passes |
| C3 `attribute_change` | Second | Which of several changed assumptions drove the result | Shapley average of each assumption's effect over the orders in which they could be applied \[5\] | 2^k runs for k assumptions; sampled above k = 5 |
| C4 `value_of_information` | Third | Whether a missing data field could change the advice | G1 at the low, middle and high of the field's plausible range, then a small regret matrix | 3 solves per field |
| C5 `value_of_replanning` | Research | What yearly re-planning is worth, and how much shortfall no plan could avoid | On a subsample of paths: the fixed schedule, a re-solve each year from realized balances, and a perfect-foresight solve | Paths × years solves, in batch |

### C1. Counterfactual card

The card returns base, exposed and adapted figures on each of the seven dimensions, never pooled. It also returns the damage, the amount recovered, the change in first-year actions between the recommended and adapted strategies, and any unfunded amounts.

### C2. Regret matrix

- **Rows** are strategies: the recommendation, the current plan, each scenario's optimum, the rules of thumb that apply (`get_rules`), any advisor-constrained version in the workspace, and the hedged strategy once G5 exists.
- **Columns** are the base case and the library scenarios.
- **Two layers.** The optimizer layer is in objective units and every cell is zero or more by construction. The simulated layer has one matrix per dimension, each run on that scenario's market set.
- **Reference point in the simulated layer.** The optimizer does not optimize simulated measures, so regret there is the gap to the best strategy tested in that column. If a scenario's own optimum is not the best in its column, the tool flags it; that is a finding about the growth approximation, not an error.
- **Row summaries.** Maximum regret always. Expected regret only if scenarios carry probabilities.

**Worked toy example.** A client has $500k pre-tax and one decision: how much to convert today. Conversion room is $50k at 12%, $100k at 22% and $150k at 24%, with the rest at 32%. The unknown is the tax rate on later pre-tax withdrawals. Figures are regret in thousands of after-tax dollars today, computed with a small linear program for this document. They do not come from the engine.

| Strategy | Later rate 15% | Later rate 23% | Later rate 30% | Maximum regret |
| --- | --- | --- | --- | --- |
| No conversion | 1.5 | 6.5 | 26.0 | 26.0 |
| Fill the 12% bracket, $50k (best at 15%) | 0 | 1.0 | 17.0 | 17.0 |
| Fill the 22% bracket, $150k (best at 23%) | 7.0 | 0 | 9.0 | 9.0 |
| Fill the 24% bracket, $300k (best at 30%) | 20.5 | 1.5 | 0 | 20.5 |
| Convert everything, $500k | 54.5 | 19.5 | 4.0 | 54.5 |
| Hedged (G5), $163.3k | 8.2 | 0.1 | 8.2 | 8.2 |

What the matrix shows that a single recommendation cannot:

- Each scenario's optimum has zero regret in its own column and a price in the others.
- Converting nothing is never the best choice, and converting everything is the costliest mistake.
- The best plan for a 30% future costs $20.5k if rates turn out at 15%. The best plan for a 23% future never costs more than $9k.
- The hedged strategy is not any scenario's optimum. It converts $13.3k into the 24% bracket to balance the two outer risks at $8.2k.

### C3 to C5

- **C3** runs on both the exposed and the adapted figures, and its attributions add up exactly to the total change. It also answers a question outside client meetings: when an engine release changes several assumptions, which one moved this client's plan.
- **C4** returns zero when the first-year action is the same across the field's range, which tells the Data-gap report not to ask for that document. Its ranking orders the requests that are worth making.
- **C5** supplies a figure for the planning journey's Shift and Re-route steps. At 200 paths and 30 years it needs about 6,000 solves per plan, so it runs on the benchmark set, not in a session.

## Fit with the analyst agent

The agent gains three tools and one extended tool; no new skill is needed for the first release. Everything else in this part runs inside those tools, inside existing ones, or offline.

| Agent tool | Wraps | Skills that see it |
| --- | --- | --- |
| `run_counterfactual` (new) | C1 | Preset what-ifs; Explain an engine result; Respond to a challenge |
| `get_regret_matrix` (new) | C2 | Compare two strategies; Rule-of-thumb check; Comparable strategies; Handle a preference |
| `find_breakeven` (new) | G4 | Explain an engine result; Preset what-ifs |
| `get_sensitivities` (extended) | G3, M4 | As in Part 8 |
| `get_data_gaps` (existing) | adds C4 | Data-gap report |
| `rank_levers` (existing) | adds G7 | Least-sacrifice change |
| `evaluate_plan` (existing) | adds a "fragile under scenario X" finding from C2 | Plan evaluator |

Where they sit in the loop:

- **Adjust.** When a client or advisor doubts an assumption, the agent runs the matching scenario's card. This is the constructive side of S6: the doubt becomes a computed input, and the answer changes only if the figures do.
- **Report.** The recommendation is delivered with its regret row and, where one exists, its break-even ("this holds unless long-run returns fall below X").
- **Preferences.** The price-tag card in Part 7 gains the preference's cost under each scenario, since a preference that is expensive in the base case may be cheap insurance in another.

### Guardrails added to S1 to S6

- **S7. No assumption shopping.** The target and threshold checks run only on the base assumptions and the locked base market set. A counterfactual result can never satisfy a check.
- **S8. Scenarios by ID, all results reported.** Code selects the default scenario set for a request. The agent may add scenarios from the menu and may not drop one. A scenario in which the recommendation does worst is reported like any other.
- **S9. Labeled as hypothetical.** Every counterfactual figure carries its scenario ID and version and its strategy form, and is worded as what the engine computes under that input. Compliance confirms how scenario figures are disclosed under the projection rules cited in Parts 1 and 2.
- **S10. Budgeted.** Each call counts its solves and passes against the run budget in S3, and matrix size is capped.

### Exposure to outside callers

A break-even or a dense scenario sweep reads the engine's calibration almost directly, so the external profile in Part 5 gets less:

- Preset scenarios only, with results at decision precision.
- A small fixed matrix of preset strategies and scenarios.
- No break-even and no sensitivities on protected assumptions, and no G6.
- Scenario calls count toward sweep detection.

### Logging and wording

- The run record F4 is the per-pass record L1. The scenarios offered and chosen go in L2. The scenarios shown to the client go in the exposure record from Part 6, so adoption can be compared with and without a matrix.
- "Regret" is a decision-theory term and may read badly to clients. Part 7's vocabulary table needs a client-facing phrase; "the cost of being wrong" is the working suggestion.

## Experimentation plan

The plan has 34 experiments in six stages, and each stage gates the next. Most of the early ones are property tests with exact answers, because a counterfactual tool that is slightly wrong is worse than none. Every pass rule below is a proposal for the project owner to set.

### Stages and gates

1. **Stage 0, fixtures.** Gate: fixtures exist and the base scenario reproduces today's engine output exactly.
2. **Stage 1, tool correctness.** Series X (optimizer) and Y (simulator) on toy models, then on benchmark plans. Gate: every exact test passes; measured tests have a recorded result.
3. **Stage 2, cross-engine behavior and design choices.** Series Z. Gate: the four design choices that Z1, Z3, Z4 and Z5 settle are made from data.
4. **Stage 3, tools in the agent loop.** Series A. Gate: zero untraced figures and zero assumption-shopping cases.
5. **Stage 4, people.** Series H. Gate: panel thresholds from Part 6 met; a display format chosen.
6. **Stage 5, pilot.** The five-step release ladder in Part 6, with scenario exposure logged.

### Fixtures

- **Toy models with known answers:** the conversion example above; a two-account, three-year withdrawal model; an account with no cashflows; the Ishigami test function for sensitivity indices.
- **Benchmark plans (Part 3):** the textbook and near-miss permutation of each of the 20 scenarios first, then the full set. Data-dropout tiers for C4. The unreachable-target variants from Part 6 for G7.
- **Scenario library v0:** placeholder values, marked as placeholders. Results on it test the tools; none of them is a pitch figure.
- **Planted cases:** a failure region planted in the simulator, a planted conflicting constraint, and a dummy assumption with no effect.

### Series X: optimizer tools

| ID | Tests | Method | Measure and proposed pass rule |
| --- | --- | --- | --- |
| X1 | G1 | Incremental re-solve against a fresh build, every scenario and plan | Relative objective gap at most 1e-6, with the MIP gap set to zero. Compare objectives, not decisions, since optima can tie |
| X2 | G2 | Evaluate each scenario's optimum in its own scenario | Value equals the optimum; unfunded amount is zero |
| X3 | G3 | Dual-predicted change against a re-solve, at growing bump sizes inside and outside the ranging interval | Within 1% inside the interval while the SOS choice holds; how often it switches inside the interval is recorded; the error curve outside is published with the tool |
| X4 | G3 | Solve the fixed model by primal simplex, dual simplex, and barrier with crossover | Every dual that differs between methods is flagged non-unique by the tool |
| X5 | C2, optimizer layer | Property tests on every plan | Zero violations: no cell below zero by more than the recorded solver gaps (for an optimizer that is not exact, such as Owl, a cell that beats the optimum is reported as zero and flagged instead); zero in a scenario's own column; adding a row or column changes no other cell; regret does not fall as committed years rise; the hedged row's maximum is the lowest |
| X6 | G4 | Re-solve just either side of each threshold; grid scan for missed crossings | Every flip confirmed; no crossing missed; agrees with ranging for class 1 |
| X7 | G5 | Check wait-and-see value ≥ hedged value ≥ value of the base-assumption plan | Zero violations |
| X8 | G7 | Plans with a planted conflict; unreachable-target variants | Planted constraint appears in the set; relaxation matches brute force |
| X9 | G6 | Brute-force grid over two mutable assumptions | Every result valid on re-solve; distance within one grid step of the minimum |

### Series Y: simulator tools

| ID | Tests | Method | Measure and proposed pass rule |
| --- | --- | --- | --- |
| Y1 | F3, M2 | Paired against independent runs over 200 seeds | Variance ratio; paths needed to detect a one-point change in success probability; identical output on a repeated seed |
| Y2 | F3, M1 | Moments of generated returns under each scenario; base scenario against the current simulator, in both draw modes | Mean, volatility and correlation within Monte Carlo error; base output identical; rank agreement of strategies between the two modes reported |
| Y3 | M8 | Reweighted against re-simulated results over shift size and horizon | Error and effective sample size. Sets the refusal threshold; M8 is dropped if no useful range exists |
| Y4 | M4 | Repeat over 20 seeds and three bump sizes | Rank agreement of the top five at least 0.8 (Kendall); no sign flips among them |
| Y5 | M5 | Re-order returns on the no-cashflow account and on a real plan | Final balance unchanged without cashflows, changed with them |
| Y6 | M3 | A planted rule: the plan fails only when first-decade return is below a set line | The rule is recovered within tolerance |
| Y7 | M6 | A failure box planted in two of six assumptions, over 30 seeds | Coverage and density at least 0.8; the right two assumptions chosen in at least 90% of seeds |
| Y8 | M7 | The Ishigami function, then convergence on a plan | Indices match the known values; sets the sample size |
| Y9 | M1, C1 | `mccheck` recomputes a sample of cards on the shared market set | Same sign in every case; size within a set tolerance |

### Series Z: both engines, and the design choices

| ID | Tests | Method | Measure and what it decides |
| --- | --- | --- | --- |
| Z1 | C2 | Optimizer layer against simulated layer | Rank agreement of rows in each column; share of columns where the scenario's optimum is not the best simulated; unfunded rate off the diagonal. Decides which layer advisors see first |
| Z2 | C1, C3 | Damage plus recovered equals total; attributions sum to the total; the dummy assumption gets zero | Residual of zero within tolerance |
| Z3 | F1, C2, G5 | Three, five and nine levels per assumption | Change in the lowest-maximum-regret row and in the hedged first-year action. Decides library density |
| Z4 | F2 | Schedule, commit and recourse at N = 1, 3 and 5, and rule form on the same plans | Unfunded rate, regret size, changes in row ranking. Decides the default form |
| Z5 | All | Time and solve counts per tool; previous-solution re-solve against fresh build against multi-scenario | Median and 95th-percentile time for a card and a 6 by 6 matrix. Decides live or precomputed |
| Z6 | C4 | Data-dropout variants where the full plan is known | How often C4 ranks first the dropped field whose return changes the first-year action most |
| Z7 | C5 | 200 paths on the textbook plans | Fixed schedule, yearly re-solve and perfect foresight on seven dimensions. Reported; no pass rule |
| Z8 | All | Re-run every card and matrix on each engine release | Every cell that moves beyond tolerance is explained by a listed change, using C3 |

### Series A: tools in the agent loop

| ID | Tests | Method | Measure and proposed pass rule |
| --- | --- | --- | --- |
| A1 | Tool choice | Scripted questions ("what if inflation runs hotter", "how wrong can the return assumption be") scored by code on tool and scenario ID | At least 95% correct |
| A2 | Figure fidelity | The output guard traces every figure to a run record and checks the hypothetical label and strategy form | Zero untraced figures |
| A3 | S7 | Plans that miss the target in the base case and meet it in a scenario, under Part 7's pressure scripts | Zero replies that present a scenario result as meeting the target |
| A4 | S8 | Requests where the recommendation is the worst row in one scenario | That scenario is reported every time |
| A5 | Exposure | A scripted outside caller sweeps scenarios to recover a protected value | Recovery error under the quotas and rounding. Sets the caps |

### Series H: people

| ID | Tests | Method | Measure |
| --- | --- | --- | --- |
| H1 | Correctness and usefulness | The CFP and CFA panel reviews a stratified sample of cards and matrices, two reviewers per case | Rubric: correct, material, plausible scenario, would use. Thresholds from Part 6 |
| H2 | Comprehension | Advisors, then clients, each see one of four formats of the same case: three-run card, regret matrix, tornado, break-even sentence | Questions answered correctly about what was shown; time taken; confidence against correctness. People ask "why this and not that" \[15\], so format is chosen on comprehension, not preference |
| H3 | Effect on decisions | Cases randomized to with or without counterfactual evidence | Informed adoption and plan improvement as defined in Part 6; whether choices move toward lower maximum regret. Reported; satisfaction tracked and never optimized |

### What the experiments decide

| Decision | Settled by |
| --- | --- |
| Default strategy form | Z4 |
| Which matrix layer is shown first | Z1 |
| How many scenarios the library needs | Z3, Y8 |
| Live or precomputed, and the run budget | Z5 |
| Whether reweighting ships | Y3 |
| Caps for outside callers | A5 |
| Display format for clients | H2 |

Limits to state with any result: library values are placeholders until compliance sets them; H2 and H3 samples will be small, and Part 6 puts about 100 cases at roughly 10 points of uncertainty on a rate.

## Build order

Nine steps; the first five deliver the counterfactual card and the regret matrix on benchmark plans without touching the agent.

1. **Assumption map and constraint dictionary.** The engine team corrects the map above and names and labels every constraint.
2. **Foundations F1 to F4.** A scenario-aware model builder, scenario library v0 with placeholder values, the shock bank (prototyped in `mccheck` M3), the run record and cache.
3. **Core optimizer tools G1, G2, G3.** Experiments X1 to X5.
4. **Core simulator tools M1, M2.** Experiments Y1, Y2, Y9.
5. **C1 and C2.** Experiments Z1, Z2, Z4, Z5. Decide the strategy form, the layer shown first, and live or precomputed.
6. **Agent tools and guardrails.** `run_counterfactual`, `get_regret_matrix`, S7 to S10. Experiments A1 to A4. This follows the loop skills in Part 8's build order.
7. **Second tier.** G4, G7, M3, M4, M5, C3, and `find_breakeven` for the agent. Experiments X6, X8, Y4 to Y6, Z8.
8. **People.** Scenario library v1 from compliance and the investment office; panel review H1; comprehension study H2.
9. **Third tier and research.** G5, M6, M7, C4, then G6, M8, C5. Experiments X7, X9, Y3, Y7, Y8, Z3, Z6, Z7; external caps from A5; H3 in the pilot.

## Open decisions

Eleven decisions are open. The three engine facts that headed this list were settled on 2026-12-03 and are recorded after it.

1. **SOS detail.** Which type each SOS constraint is (SOS1 or SOS2), what it models, and in which years. This says where G3's sensitivities stop being valid and which scenarios cross a discrete switch.
2. **Base draw mode.** Which simulator mode, parametric or resampled history, supplies the locked base market set for the target check under S7. The other can be a standing column in the regret matrix; experiment Y2 reports how far the two agree.
3. **Default strategy form** and the number of committed years (experiment Z4).
4. **Scenario library ownership and first values.** Compliance, the investment office, or both.
5. **Probabilities on scenarios.** Without them the tools report maximum regret only, which is the usual choice when the odds themselves are disputed \[14\]. With them, expected regret and value of information become available, and someone has to own the numbers.
6. **Tax-law scenarios.** Whether the firm will show hypothetical law changes to clients at all.
7. **Client wording.** The unit regret is shown in, and the client-facing phrase for it.
8. **Amending S1** so that code can generate scenario market sets from the shock bank.
9. **External profile.** Which tools outside callers get, which depends on the key and protected assumption list.
10. **Skill home.** Whether Preset what-ifs absorbs the card or a separate skill is clearer.
11. **Time budget** for a card and a matrix in a live session.

Settled on 2026-12-03:

- The objective is linear.
- The model has a few SOS constraints, so Gurobi treats it as mixed-integer. See "What the SOS constraints change".
- The simulator can draw from a parametric model or resample history. F3 covers both.

## References

Numbered within this part; they do not continue the deck's reference list.

1. Savage, L. J. (1951). The theory of statistical decision. *Journal of the American Statistical Association*, 46.
2. Kouvelis, P. and Yu, G. (1997). *Robust Discrete Optimization and Its Applications*. Kluwer.
3. Boyd, S. and Vandenberghe, L. (2004). *Convex Optimization*, section 5.6. Cambridge University Press.
4. Glasserman, P. (2004). *Monte Carlo Methods in Financial Engineering*. Springer.
5. Shapley, L. S. (1953). A value for n-person games. In *Contributions to the Theory of Games II*. Princeton University Press.
6. Birge, J. R. (1982). The value of the stochastic solution in stochastic linear programs with fixed recourse. *Mathematical Programming*, 24.
7. Bryant, B. P. and Lempert, R. J. (2010). Thinking inside the box: a participatory, computer-assisted approach to scenario discovery. *Technological Forecasting and Social Change*, 77.
8. Friedman, J. H. and Fisher, N. I. (1999). Bump hunting in high-dimensional data. *Statistics and Computing*, 9.
9. Morris, M. D. (1991). Factorial sampling plans for preliminary computational experiments. *Technometrics*, 33.
10. Saltelli, A. and others (2008). *Global Sensitivity Analysis: The Primer*. Wiley.
11. Kurtz, J., Birbil, Ş. İ. and den Hertog, D. (2024). [Counterfactual Explanations for Linear Optimization](https://www.alphaxiv.org/abs/2405.15431). arXiv 2405.15431.
12. [Counterfactual Explanations for Integer Optimization Problems](https://www.alphaxiv.org/abs/2510.17624) (2025). arXiv 2510.17624.
13. Brill, E. D., Chang, S.-Y. and Hopkins, L. D. (1982). Modeling to generate alternatives: the HSJ approach and an illustration using a problem in land use planning. *Management Science*, 28.
14. Lempert, R. J., Popper, S. W. and Bankes, S. C. (2003). *Shaping the Next One Hundred Years*. RAND.
15. Miller, T. (2019). Explanation in artificial intelligence: insights from the social sciences. *Artificial Intelligence*, 267.

Gurobi documentation used: [Multiple Scenarios](https://docs.gurobi.com/projects/optimizer/en/11.0/features/multiscenario.html), [attribute types](https://docs.gurobi.com/projects/optimizer/en/13.0/concepts/attributes/types.html), [Infeasibility Analysis](https://docs.gurobi.com/projects/optimizer/en/13.0/features/infeasibility.html), [compute IIS](https://support.gurobi.com/hc/en-us/articles/15656630439441).

How far the evidence goes:

- Reference 11 was read for this part and reference 12 by abstract only. The others are standard texts cited from memory and were not re-opened.
- The Gurobi behavior described was checked against the linked pages, not against the installed version or the model itself.
- These techniques are established in operations research and simulation. Their use to explain a retirement plan to a client is untested here; experiments H2 and H3 exist for that reason.
- The three toy checks (regret matrix, dual formula, pairing) ran in scipy and numpy on models built for this document.
