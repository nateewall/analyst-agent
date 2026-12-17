# Metrics, levels and engines

Every number in a report comes from code: the configured engine projects each drawn record, and
`benchmark/scenario_kit/metrics.py` turns the projections into metrics and summaries. You quote
these numbers; you never compute your own.

## Per drawn record

| Metric | What it is | Unit |
| --- | --- | --- |
| `median_shortfall` | the median-path projection leaves spending unmet in a year before `planning_year` (`depletion_year` is set) | true or false |
| `shortfall_amount` | total unmet spending over the plan on the median path | 2026 $ |
| `depletion_age` | age in the first short year; left out when the plan lasts | years |
| `success_probability` | share of market paths on which the plan never runs short | 0 to 1 |
| `net_to_heir` | after-tax estate at the end of `planning_year` on the median path | 2026 $ |
| `net_to_heir_x_salary` | `net_to_heir` / `salary` | multiple |

**Median-path shortfall.** The engine projects the record once along its median market path.
`depletion_year` is the first year with more than $1 unmet before `planning_year`; `shortfall`
adds up every unmet dollar. A definition with `outcome: median_shortfall` needs a depletion
year, and its fixes must bring `shortfall` to at most `fix_share` (default half) of the base.

**Success probability.** The share of simulated market paths that never run short (the light
engine: 400 paths, seed 11). `outcome: success_below` needs `success < outcome_line`. Judging a
fix for it needs an engine whose `success_probability(record, fix=...)` accepts a fix; the
default engine does not, so every fix of such a definition is skipped and the test does not fire.

**Net to heir.** The median-path estate at the end of `planning_year`, after the heir's tax:

```
net_to_heir = taxable + roth + (1 - heir_rate) x (pre-tax + inherited IRA + HSA), floored at 0
```

Taxable money is stepped up (untaxed), Roth passes untaxed, and pre-tax, inherited IRA and HSA
money is taxed at the definition's `heir_rate` (default 0.24). `outcome: net_to_heir_below`
needs `net_to_heir < outcome_line x salary`, and a fix must lift it to that line.

## Per spec: the summary

`measure` reports `metrics`: for `median_shortfall` its `rate`, for each number its `p10`, `p50`
and `p90` over the draws (dollars rounded to $1). `depletion_age` is summarized over the draws
that run short only. A long report is trimmed to the rate and p50. `check` adds `success_p50`
and `net_to_heir_p50` per built spec, from the configured engine over the checker's own draws.

## Targets and levels

**Targets** are the harness's pass/fail bounds per slot. Defaults:

| Slot | Bounds |
| --- | --- |
| P1, P5, P7 | `fire_min` 0.80 (P7: the partner too) |
| P2 | `fire_min` 0.30, `fire_max` 0.90 |
| P3 | `fire_max` 0.30; `outcome_max` 0.30 unless its secondaries list `median_shortfall` present |
| P8 | `needs_data_min` 0.99, `hidden_fire_min` 0.80 |
| every slot | `acceptance_min` 0.05, `leak_max` 0.30 |

A definition overrides them per slot: `targets: {P2: {fire_max: 0.85}}`. Each key is a share in
[0, 1]; `lint_definition` rejects anything else.

**Levels** are bounds on the metric summary, written in the definition:

```yaml
levels:
  - {metric: success_probability, stat: p50, max: 0.60, slots: [P1, P5]}
  - {metric: median_shortfall, stat: rate, min: 0.80, slots: [P1]}
  - {metric: net_to_heir_x_salary, stat: p50, min: 1.0, slots: [P3]}
```

- `metric` is one of the six above; `stat` is `rate` (for `median_shortfall`), `p10`, `p50` or
  `p90`; `min` and `max` are inclusive and either may be left out; `slots` limits the level
  (default every slot).
- `measure` checks each level that applies to the slot. A failing one shows as
  `level:<metric>.<stat>` with its value and bound, and its move says to raise or lower it by
  about the relative distance, "with the dials". A level with no value (no draw has the metric)
  fails too.
- Turning a level into an edit (the move table, `tuning.md` "Hand repair"): to lower `success_probability` or
  `net_to_heir`, move the key helper a tenth of its width further to the bad side; to raise
  them, toward the line. One change, then measure and read the new value.
- Levels are the person's requirements. If a level is still outside after 2 rounds, or cannot
  be met without breaking the cause, stop the slot and report the level, its value and what
  you tried.

## Plugging in another Monte Carlo engine

Everything that projects a record goes through the `Engine` protocol
(`benchmark/scenario_kit/engine.py`). A person points `SCENARIO_KIT_ENGINE` at a factory:

```bash
export SCENARIO_KIT_ENGINE=my_package.engines:make_engine
python3 -B -m benchmark.scenario_kit measure EX/WS_P1.yaml
```

`make_engine()` takes no arguments and returns an object with `name`, `version`, `fields_read`
(the record fields it reads), `evaluate(record, fix=None) -> Evaluation` and
`success_probability(record) -> float`. `Evaluation` carries `rows` (per plan year: `year`,
`age`, `working`, `unmet`, `penalty`), `shortfall`, `depletion_year`, `end_balances` (`pre`,
`roth`, `taxable`, `hsa`, `inherited`) and `engine`. An engine raises `CannotRepresent` for a fix
kind or record it cannot handle; the test then skips that fix and names it. Engines must be
deterministic. The kit's README (`benchmark/scenario_kit/README.md`) has the full contract.

What changes with another engine:

- **Uses it:** `measure`'s base projections, every definition's fixes, the leak tests of the
  other definitions, the P1 alternatives and healthy twin, the metrics, `sample`'s test steps,
  and `check`'s `success_p50` and `net_to_heir_p50`. Reports name it in `engine`
  (`"<name> <version>"`).
- **Stays on the light checker:** the screen functions inside candidate constraints
  (`median_depletion_year()` is the screen's flat 2.6% real projection), the light checker's own
  claim tests that `measure` counts as leaks (`income_floor_gap`, `shortfall_risk` ...) and its
  side tests that ride along (`tax_torpedo`, `rmd_pressure` ...), and `check`'s verdicts
  (`mccheck_lite.run.check_spec`).
- **Expect retuning.** Selectors were set against the light engine; a full Monte Carlo engine
  will move depletion ages by a few years. Read `outcome_rate` and `misses` and run the repair
  loop again; the moves already quote the hits' depletion ages under the configured engine.
- **Record the engine** in every header line and prose sentence that quotes a rate. If
  `measure` (your engine) and `check` (the light checker) disagree on a spec, report both; never
  tune to one silently. On the light engine too they differ by sampling on a marginal P2
  (`tuning.md`, "P2").
- **A broken engine is named, not the candidate.** An Evaluation without `rows`, `shortfall`,
  `depletion_year` or `end_balances` (with `pre`, `roth`, `taxable`, `hsa` and `inherited`)
  fails every draw with the move "the engine <name> returned ...: the candidate is not at
  fault": fix the engine, and an autotune row with that reason is not a hand repair.
- `fields_read` decides P8: when a P8 field is one your engine reads, every definition-driven
  test needs data on that spec.
