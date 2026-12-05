# Counterfactual tools: core tier

A scaffold for the core tier of the counterfactual analysis tools in
[Build Playbook Part 9](../docs/counterfactual-tools/README.md). The tools show what a
change to an engine assumption does to a client's plan, and what being wrong about it
costs.

Every counterfactual is three runs: **base** (the recommended strategy under base
assumptions), **exposed** (the same strategy under the changed assumption) and
**adapted** (the strategy re-optimized for it). Adapted minus exposed is the regret. A
regret matrix is that figure for every candidate strategy against every scenario.

This is a scaffold. It runs end to end over **toy engines**, so the scenario library,
the shock bank, the run records, the card and the matrix can be built and tested before
the real optimizer and simulator are connected. It is separate from the `analyst_agent`
package and imports nothing from it.

## Quick start

It needs Python 3.13 and numpy. Run from the repository root.

numpy is **not yet declared** in `pyproject.toml` or `uv.lock`: the lock could not be
regenerated where this scaffold was written. `uv add --group counterfactual numpy` adds
it. The repository's default `pytest` run only collects `tests/`, so the scaffold's tests
need the explicit path below.

```bash
python3 -m pytest counterfactual -q
```

```bash
python3 -m counterfactual.demo
```

The demo prints the playbook's worked example: one client deciding how much of a
$500,000 pre-tax balance to convert, against three later tax rates. The recommended
strategy has the lowest maximum regret ($9,000), and the card for the 30% scenario shows
$24,500 of damage, of which re-planning recovers $9,000.

## What is here

| Playbook ID | Tool | Module | State |
| --- | --- | --- | --- |
| F1 | Scenario library | `scenarios.py` | Built. The toy library's values are placeholders. |
| F2 | Strategy forms | `strategies.py` | Schedule, and commit and recourse. The rule form raises `NotImplementedError`. |
| F3 | Shock bank | `shocks.py` | Built, in both draw modes: stored normal shocks, and stored indices into a return history. |
| F4 | Run record and cache | `records.py` | Built, in memory, with a JSONL writer. |
| G1 | `resolve_under` | `workbench.py`, `gurobi_engine.py` | Wrapper built. Gurobi side written, **not yet run**. |
| G2 | `evaluate_fixed` | `workbench.py`, `gurobi_engine.py` | Wrapper built. Gurobi side written, **not yet run**. |
| G3 | `get_sensitivities` | `workbench.py`, `gurobi_engine.py` | Wrapper built. Gurobi side reads the fixed model; written, **not yet run**. |
| M1 | `simulate_under` | `workbench.py` | Wrapper built. The product simulator plugs in behind `SimulatorEngine`. |
| M2 | `compare_paired` | `workbench.py` | Built: paired difference, interval, win rate, flips and an exact test. |
| C1 | `counterfactual_card` | `card.py` | Built. |
| C2 | `regret_matrix` | `regret.py` | Built: optimizer layer, and a simulated layer per dimension. |

Other files: `engines.py` holds the two interfaces the real engines implement, `toy.py`
the toy engines and placeholder library, and `demo.py` the worked example.

The second tier and beyond (break-even, infeasibility, flip attribution, bump
sensitivities, stress paths, attribution, the hedged solve and the rest) are not here.

## Plugging in the real engines

Both engines sit behind an interface in `engines.py`. Nothing else in the package
touches a model or a simulation.

**The optimizer.** `gurobi_engine.GurobiOptimizer` implements `OptimizerEngine` over a
`ModelBuilder`, which the engine team supplies for the plan:

| `ModelBuilder` member | What it returns |
| --- | --- |
| `build(assumptions)` | A fresh `gurobipy` model for these assumption values, with every variable and constraint named |
| `decision_vars(model)` | Decision name to one variable per year |
| `unfunded_vars(model)`, `unfunded_penalty` | The penalized slack on the funding constraints, so a strategy that cannot be funded is measured instead of failing |
| `assumption_effects(model)` | For each assumption, how one more unit moves right-hand sides, constraint coefficients and objective coefficients |

Three behaviors follow from the model having SOS constraints and a linear objective:

- Sensitivities are read from `Model.fixed()`, and hold only while the SOS choice holds.
  The ranging interval is an outer limit, not a guarantee.
- Solves run with `MIPGap` at zero by default, and the gap achieved is returned on every
  result.
- A difference smaller than the solver gap is reported as zero. An optimizer-layer cell
  below zero by more than the gap raises `RegretInvariantError`.

A strategy the model cannot evaluate at all, even with the unfunded slack, raises
`SolveFailed` in the card and the matrix. It is never filled in with a number.

**The simulator.** Implement `SimulatorEngine.simulate_under(strategy, scenario, bank)`.
It must take its market draws from the `ShockBank` it is handed, in the draw mode the
scenario names, and return per-path arrays as well as the summary figures.

## Not yet run

`gurobipy` was not available where this scaffold was written. `gurobi_engine.py` and
`tests/test_gurobi_engine.py` have therefore never executed, and that test file is
skipped when `gurobipy` is missing. Running it is the first step in an environment that
has Gurobi:

```bash
python3 -m pytest counterfactual/tests/test_gurobi_engine.py -q
```

It checks the Gurobi path against the closed-form toy on a model small enough for the
size-limited license that ships with the `gurobipy` package, with and without an SOS
constraint.

## Experiments the tests already cover, in small

| Experiment | Test |
| --- | --- |
| X2: an optimum evaluated in its own scenario gives the optimum | `test_workbench.py` |
| X3: a sensitivity matches a re-solve inside its range (toy only) | `test_workbench.py` |
| X5: regret-matrix invariants | `test_regret.py` |
| Y1: pairing is tighter than independent runs; identical output on a repeated seed | `test_workbench.py`, `test_foundations.py` |
| Y2: generated returns match their parameters; the base case is reproduced exactly | `test_foundations.py` |
| Z2: damage plus recovered equals the total change | `test_card.py` |

These run on the toy engines. They show the tools are wired correctly; they say nothing
about the real engines until those are plugged in.

## To do next

1. Declare numpy: `uv add --group counterfactual numpy`, and commit the updated lock.
2. Run `tests/test_gurobi_engine.py` where Gurobi is installed, and fix what it finds.
3. Write the `ModelBuilder` for the real plan model, starting with the constraint names.
4. Implement `SimulatorEngine` over the product simulator, in both draw modes.
5. Replace the toy library with scenario library v0, still marked as placeholder values.
6. Run experiments X1, X4, Z1, Z4 and Z5 from the playbook, which need the real engines.
