# Counterfactual tools in the single-run scaffold

As of 2026-12-05. How the counterfactual core tier (the [Part 9 document](README.md)
and its [scaffold](scaffold.md)) fits the agent this repository builds: the single
run in [`docs/agent-spec`](../agent-spec/README.md).

**In short.** The core tier now sits in the engine layer of the scaffold and shares
its contracts. One engine plug-in serves both the single run and the counterfactual
tools, and on Owl, the prototype engine, the counterfactual base reproduces the
single run exactly. The tools are not yet part of the run itself: nothing the agent
says comes from a card or a matrix. Part 9's own build order puts that step after
the core tier is proven (its step 6). This page records what that step must respect.

## Words that mean different things

| Part 9 | Single run | Code |
| --- | --- | --- |
| Base run: the recommended strategy under base assumptions | The optimized plan (subject `optimized`) | `ThreeRuns.recommended` |
| "The current plan" row in the regret matrix | The base plan as it stands (subject `base`) | `Strategy(source="current")` |
| Base scenario | The run's own assumptions and market set | scenario ID `base` |
| The seven dimensions | The seven metrics in `placeholders.METRICS` | Same names |

The card's first column is called `recommended` in code, so it cannot be read as the
single run's base plan.

## What the scaffold changed so the two fit

| Part 9 scaffold as written | Now |
| --- | --- |
| A separate top-level package that imported nothing from the agent | `analyst_agent.counterfactual`, packaged, run by the default `pytest` |
| Its own engine interface, separate from the single run's | One plug-in: `Engines.counterfactual` carries the scenario-aware engines beside the single run's `Optimizer` and `Simulator`. `workbench_for(engines, plan, market_set)` binds them to one plan, per request. |
| The card and matrix re-solved their own "recommended" strategy | They take the run's strategy: `strategy_from_optimize(OptimizeResult)`. `OptimizeResult.decisions` carries it by name and year (engine contract 0.3.0). |
| Its own copy of the metric directions, defaulting unknown ones to "higher is better" | `placeholders.METRICS`, with an error on an unknown metric |
| Its own market-set naming and seed | `ShockBank.for_market_set` uses the run's market sets |
| Its own run records and JSONL file | `counterfactual_run` records in the run's log, with the version manifest |
| A free-text plan version in the cache key | The plan's content hash, the value the single run logs as `plan_hash` |
| The three stress metrics on the card and in the matrix | Level metrics only (`LEVEL_METRICS`). The stresses duplicate library scenarios such as higher inflation. |
| No check that the counterfactual base matches the run | `tests/contract/test_counterfactual_contract.py`: Part 9's stage-0 check, on whichever engines are configured |

## What Part 9 assumed that the single run removed

The Part 9 document was written against the earlier, larger agent design. These
parts of it do not apply to the single run as it stands:

| Part 9 assumes | Single run |
| --- | --- |
| New agent tools `run_counterfactual`, `get_regret_matrix`, `find_breakeven`, and an extended `get_sensitivities` | The agent calls no tools. A counterfactual would be a harness step, like evaluate and compare. |
| The agent picks a scenario through `edit_model` | There is no `edit_model`. Code picks the scenarios (S8 already says so). |
| Skills that see the tools: Preset what-ifs, Respond to a challenge, Compare two strategies, Rule-of-thumb check, Comparable strategies, Handle a preference | None of these skills exists in the single run |
| `rank_levers` with G7, `get_data_gaps` with C4, `evaluate_plan` with a fragility finding | None of these tools exists. A fragility finding would be a weakness rule. |
| S7: "the target and threshold checks run only on base assumptions" | There are no target or threshold checks. The equivalent: the headline comparison uses base assumptions only, and a scenario figure never stands in for a base figure. |
| S10: "counts against the run budget in S3" | There is no run budget. A wall-clock budget per step is needed instead (below). |
| Log records L1, L2 and the exposure record | `counterfactual_run` records in the run's log. Exposure is out of scope. |

## When the card joins the run

This is not built. When it is, the harness step and the explanation need:

1. **A step after Compare**, on a code-selected list of approved library scenarios.
   Each scenario is handled on its own: a scenario the engine cannot evaluate is
   reported as such ("the engine could not evaluate the plan under X"), and the rest
   of the answer stands. `RegretInvariantError` and `NotPaired` stay bugs.
2. **A time budget** per step from the settings. On Owl a card takes about 15 s on
   1,000 paths since MVP1 step 2 (the demo, measured 2026-12-08); before step 2 it took
   about 1.5 minutes on 100 paths.
3. **Contracts the response can carry.** The card and the matrix hold numpy arrays,
   which the pydantic response and run state cannot. Define pydantic summaries in
   `contracts/` and convert at the boundary.
4. **Claims labelled as hypothetical (S9).** New claim kinds carrying the scenario ID
   and version and the strategy form. The guard checks that every scenario figure sits
   next to its scenario's label and is never worded as a forecast.
5. **Disclosure.** Only approved scenarios, and only key assumptions in their labels
   (`Assumption.disclosure`). Owl's `volatility_scale` is marked protected.
6. **A fresh workbench per request.** The engines and the store hold per-plan state.

## Running the core tier today

| Engines | What runs | How |
| --- | --- | --- |
| Toy (tests and the demo only) | The worked conversion example | `uv run python -m analyst_agent.counterfactual.demo` |
| Owl (prototype) | Card, matrix and sensitivities on a retired client's Owl case | `ANALYST_AGENT_ENGINES=owl uv run analyst-agent counterfactual --scenario social_security_cut --matrix higher_inflation` |
| Gurobi | G1 to G3 on the toy conversion model only | `uv run --group gurobi pytest tests/counterfactual/test_gurobi_engine.py` (`uv sync --group gurobi` alone would remove Owl) |
| The supplied engine package | Nothing yet | Its factory sets `Engines.counterfactual`, then the stage-0 contract test must pass |

## Owl as the engine: what its figures mean

**Since MVP1 step 2 (2026-12-08), the simulated figures come from the replay, not from
Owl.** Each strategy is replayed by a fixed rule on every path: the scenario's optimum
and the recommended strategy by V0h, the plan as it stands by the fixed order (B0;
B0h since 2026-12-09, whose HSA pays for anything from 65). V0h is the study's V0,
except that since MVP1 step 2b the HSA pays for anything from 65 and is spent down by
the plan's end (since 2026-12-09, only the balance beyond what later years' medical
costs will use). They carry the `rule` form. Nothing is re-planned along a path, so recovered is no
longer limited to this year's Roth conversion. The unfunded rate is still reported as
zero until it is defined for the replay. Scenarios that change how long the plan runs
are not offered. The replay reads a case as Owl's solve does (balances on 1 January,
Social Security after the earnings test, Owl's limit on Roth draws before 59½). A case
it does not cover is refused at the first simulation. A run simulates the base plan
first, so it hands such a case off before any solve; the counterfactual tools optimize
and resolve the scenarios first, then stop at their first simulation. The bullets below
describe the
per-path Owl simulator before step 2; the optimizer row still comes from Owl as
described.

- **Each simulated path is a full Owl re-optimization.** Owl cannot replay a fixed
  strategy on a new path. The committed Roth conversions are pinned, and Social
  Security claiming ages are held. Everything else is re-planned knowing the whole
  path. That is commit and recourse with hindsight, labelled
  `commit_and_recourse:1` on every simulated figure. It is optimistic next to a
  fixed schedule.
- **So "recovered" is small on Owl.** The exposed run already re-plans every year
  after the first on each path. The adapted run differs only in this year's decisions,
  so recovered measures the value of changing this year's Roth conversion.
- **Only Roth conversions can be committed.** Owl has no way to pin withdrawals.
- **The unfunded rate is always zero.** Owl re-plans a path rather than leave a
  planned withdrawal unfunded.
- **Sensitivities come from re-solving** (central differences on settled solves,
  forward from a lower bound). Owl's duals price no return, inflation or tax
  assumption. A difference between two points smaller than their gaps is noise.
- **Owl's solve is a self-consistent loop, and it can settle at different points**
  depending on where it starts: about 0.4% apart on the demo case's `longer_life`.
  Without a correction, the recommendation pinned as a schedule beat that scenario's
  optimum by $1,378 and stopped the matrix (`RegretInvariantError`). So every optimum
  and every evaluation that re-plans is settled (`OwlCore.settle`): solved, solved
  again with the first solve's conversions pinned in every year, and the better kept.
- **Settling does not find every point.** On a couple's case, the base
  recommendation pinned as a schedule led Owl to a point 0.7% above the settled
  `lower_returns` optimum; under the default carry a cell beat the optimum by $608
  on another couple. (Measured with the 2025 tax law ending in 2032, the base
  assumption until 2026-12-09. Under current law the same couple's pinned
  recommendation beats the `higher_inflation` optimum instead, by $4,531, about 0.6%
  of the estate.) Owl's optimum is the best its loop found, not a proven one, so
  `OwlScenarioOptimizer.exact` is False. For an optimizer that is not exact, a cell
  that beats the optimum by more than the two gaps is reported as zero regret (not
  "inside the solver gap") and flagged, on the matrix and on the card. The reference
  stays the optimizer's optimum: re-basing a column on the best row would make a
  cell's regret depend on which other rows and columns were asked for, and the card
  would disagree with the matrix. An exact optimizer (the toy, Gurobi) still stops with
  `RegretInvariantError`.
- **The solver gap** is the wider of the spread between those two solves and Owl's
  stopping rule: 0.1%, Owl's `absTol` ($100 by default, on Owl's own objective: the
  bequest, or lifetime spending for maxSpending), the case's `relTol` or `gap` if it
  loosens them, and any oscillation Owl measured. It is observed, not proven. Regret
  inside it is reported as zero. Each gap is relative to its own solve's objective, so
  `optimizer_regret` turns each into dollars on its own objective, and adds the two,
  since both values are uncertain: a $100 floor on a near-zero bequest must not be
  scaled by the optimum.
- **A loop that stops on an iteration it cannot solve** raises `NotSettled`: it is
  neither an optimum nor proof that a strategy is infeasible.
- **Spending is first-year spending** (Owl's `g_n[0]`, what `netSpending` sets), not
  Owl's profile-neutral basis, which differs by about 8% on a "smile" profile.
- **A strategy pinned whole** (the plan as it stands, or a schedule) holds no
  conversion in the extra years of a longer-life scenario.
- **Plans start in the planning date's year** (`ANALYST_AGENT_PLANNING_DATE`, pinned to
  2026-12-06 by default; `today` follows the real date, and then figures change on
  1 January for the same inputs), with balances as of 1 January unless the case sets
  `basic_info.start_date` ("today" and 29 February are refused; null or blank is
  1 January). A stored strategy from another year is refused.
- **The three stress metrics** run on the first quarter of the paths (25 of 100), so
  one path moves them by 4 points.
