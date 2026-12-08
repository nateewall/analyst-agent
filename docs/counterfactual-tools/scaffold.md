# Counterfactual tools: core tier

A scaffold for the core tier of the counterfactual analysis tools in
[Build Playbook Part 9](README.md). The tools show what a change to an engine
assumption does to a client's plan, and what being wrong about it costs. How they fit
the single-run agent is in [single-run-fit.md](single-run-fit.md).

Every counterfactual is three runs: **recommended** (the recommended strategy under
the base assumptions; Part 9's "base" column), **exposed** (the same strategy under the
changed assumption) and **adapted** (the strategy re-optimized for it). The regret is
how much better adapted is than exposed. A regret matrix is that figure for every
candidate strategy against every scenario.

The code is `analyst_agent.counterfactual`. It runs over three kinds of engines: the
toy engines (for the tests and the worked example), Owl (the prototype engine), and a
Gurobi model through a `ModelBuilder` (run so far on the toy model only).

## Quick start

```bash
uv sync
```

```bash
uv run pytest tests/counterfactual
```

```bash
uv run python -m analyst_agent.counterfactual.demo
```

The demo prints the playbook's worked example: one client deciding how much of a
$500,000 pre-tax balance to convert, against three later tax rates. The recommended
strategy has the lowest maximum regret ($9,000), and the card for the 30% scenario shows
$24,500 of damage, of which re-planning recovers $9,000.

On Owl, for a retired client's Owl case. Since MVP1 step 2 a card takes about 15 s on
`loop-v0`'s 1,000 paths, and the command below, with its matrix, about 33 s (the demo,
measured 2026-12-08). Before step 2 a card took about 1.5 minutes on 100 paths.

```bash
uv sync --group owl
```

```bash
ANALYST_AGENT_ENGINES=owl uv run analyst-agent counterfactual --scenario social_security_cut --matrix higher_inflation
```

## What is here

| Playbook ID | Tool | Module | State |
| --- | --- | --- | --- |
| F1 | Scenario library | `scenarios.py` | Built. Runs are keyed on the resolved values, not the version string. The toy and Owl libraries hold placeholder values. |
| F2 | Strategy forms | `strategies.py` | Schedule, commit and recourse, and (since MVP1 step 2) rule, which the Owl engine's replay simulator carries; the optimizers refuse it. `strategy_from_optimize` carries the run's strategy in. |
| F3 | Shock bank | `shocks.py` | Built, in both draw modes, from the run's market sets. Its fingerprint covers the drawn values. |
| F4 | Run record and cache | `records.py` | Built. Records go to the run's log with the version manifest. |
| G1 | `resolve_under` | `workbench.py` | Built on the toy, Owl and Gurobi engines |
| G2 | `evaluate_fixed` | `workbench.py` | Built on the toy, Owl (Roth conversions only) and Gurobi engines |
| G3 | `get_sensitivities` | `workbench.py` | Toy: closed form. Owl: re-solving. Gurobi: duals of the fixed model. |
| M1 | `simulate_under` | `workbench.py` | Built on the toy and Owl engines. Each simulator labels its strategy form. |
| M2 | `compare_paired` | `workbench.py` | Built: paired difference, interval, win rate in the measure's direction, flips and an exact test |
| C1 | `counterfactual_card` | `card.py` | Built. Takes the run's recommended strategy. |
| C2 | `regret_matrix` | `regret.py` | Built: optimizer layer, and a simulated layer per level metric |

Other files: `engines.py` holds the interfaces the engines implement, `toy.py` the toy
engines and library, `gurobi_engine.py` the Gurobi adapter, and `demo.py` the worked
example. The Owl adapter is in `analyst_agent/engines/owl/`.

The second tier and beyond (break-even, infeasibility, flip attribution, bump
sensitivities, stress paths, attribution, the hedged solve and the rest) are not here.

## Reading a card

- **Damage** is how much worse the exposed run is than the recommended one, and
  **recovered** is how much better the adapted run is than the exposed one. Both are
  oriented by the measure's direction, so positive damage is always harm and positive
  recovered is always gain.
- On the optimizer row, recovered is the regret, reported as zero inside the solver
  gap.
- Every row carries the strategy form it was computed under. The optimizer row uses
  the form passed in (default commit and recourse, one year). Simulated rows use the
  simulator's own form: `schedule` for the toy, `rule` for Owl (the replay, since MVP1
  step 2; before it, `commit_and_recourse:1` with hindsight).
- A strategy that beats a scenario's optimum by more than the gap stops the card and
  the matrix (`RegretInvariantError`) when the optimizer is exact (the toy, Gurobi):
  an engine is then wrong. Owl's optimizer is not exact (`exact = False`), so there
  the cell's regret is reported as zero, not inside the gap, and the card and the
  matrix carry a flag. The reference stays the optimizer's own optimum.

## Plugging in engines

One engine plug-in serves the single run and these tools. A factory named in
`ANALYST_AGENT_ENGINES` returns `analyst_agent.engines.Engines`. When the engines support
scenarios, `Engines.counterfactual` holds a `CounterfactualEngines` with three methods:

| Method | Returns |
| --- | --- |
| `library()` | The scenario library whose assumption names the engine knows how to apply |
| `for_plan(plan)` | An `OptimizerEngine` and a `SimulatorEngine` bound to one plan |
| `bank(plan, market_set)` | The stored draws for the plan's horizon on one of the run's market sets |

`workbench_for(engines, plan, market_set, log=..., manifest=...)` builds the workbench
for one request. The contract test `tests/contract/test_counterfactual_contract.py`
checks Part 9's stage-0 rule on whichever engines are configured: the base scenario
reproduces the single run's figures exactly.

**Gurobi.** `gurobi_engine.GurobiOptimizer` implements `OptimizerEngine` over a
`ModelBuilder`, which the engine team supplies for the plan:

| `ModelBuilder` member | What it returns |
| --- | --- |
| `build(assumptions)` | A fresh `gurobipy` model for these assumption values, with every variable and constraint named |
| `decision_vars(model)` | Decision name to one variable per year |
| `unfunded_vars(model)`, `unfunded_penalty` | The penalized slack on the funding constraints, so a strategy that cannot be funded is measured instead of failing |
| `assumption_effects(model)` | For each assumption, how one more unit moves right-hand sides, constraint coefficients and objective coefficients |

- G1 and G2 report the penalized objective, so an optimum evaluated in its own
  scenario gives the optimum back.
- Sensitivities are read from `Model.fixed()` and hold only while the SOS choice
  holds.
- Solves run with `MIPGap` at zero by default. A time limit or a suboptimal stop
  raises `SolveFailed`; it is never reported as infeasible.

## Experiments the tests already cover, in small

| Experiment | Test |
| --- | --- |
| X2: an optimum evaluated in its own scenario gives the optimum | `test_workbench.py`, `test_gurobi_engine.py`, `test_owl.py` |
| X3: a sensitivity matches a re-solve inside its range (toy only) | `test_workbench.py` |
| X5: regret-matrix invariants | `test_regret.py` |
| Y1: pairing is tighter than independent runs; identical output on a repeated seed | `test_workbench.py`, `test_foundations.py` |
| Y2: generated returns match their parameters; the base case is reproduced exactly | `test_foundations.py` |
| Z2: damage and recovered add up to the total change | `test_card.py` |
| Stage 0: the base scenario reproduces the single run | `tests/contract/test_counterfactual_contract.py` on Owl |

The toy tests show the tools are wired correctly. The Owl tests show they run on a
real retirement model. Neither says anything about the product engines until those
are plugged in.

## To do next

1. Write the `ModelBuilder` for the product's plan model, starting with the constraint
   names, and run `tests/counterfactual/test_gurobi_engine.py` against it.
2. Implement `SimulatorEngine` over the product simulator, in both draw modes, and set
   `Engines.counterfactual` in its factory.
3. Replace the placeholder libraries with scenario library v0 from compliance and the
   investment office, still marked as placeholders.
4. Run experiments X1, X4, Z1, Z4 and Z5 from the playbook. On Owl, Z4 (strategy form)
   is limited to committing Roth conversions.
5. Wire the card into the run, as set out in [single-run-fit.md](single-run-fit.md).
