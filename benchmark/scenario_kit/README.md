# scenario_kit

`scenario_kit` turns a scenario definition (`benchmark/scenarios/<CODE>.yaml`) into benchmark range specs. Code measures every candidate and decides pass or fail, and `autotune` applies the moves the reports name, one cell per call; the agent (or you) drafts definitions, decides about a cell autotune could not build, and writes the prose. The design contract, with every interface, is [`DESIGN.md`](DESIGN.md).

Run everything from the repository root with `python3 -B`.

## The tools

Ten typed tools share one workspace. Each is a plain function in `tools.py` that returns a short JSON-safe dict, and each is a CLI subcommand that prints that dict:

```bash
python3 -B -m benchmark.scenario_kit <tool> [args]
python3 -B -m benchmark.scenario_kit <tool> --help
```

| Tool | Does |
| --- | --- |
| `lint_definition CODE_OR_PATH` | Checks a definition: errors and warnings, each naming the key at fault; a warning names each cell whose template cannot put the key dial on its bad side. A clean draft in the workspace: `next` says stop and report, for the owner to copy it to `benchmark/scenarios/` |
| `plan CODE` | The cells × slots the builder will make, plus a skeleton: `<CELL>_P1.yaml` per cell from the cell templates (every dial healthy) and `notes.md`, the catalog template. A cell whose template cannot reach the key dial's bad side is listed in `out_of_reach` and not tuned (its rows are `not_built`). `step6_edits` gives the first edits (the key helper on the bad side, the causes) as ops per new P1. Never overwrites a file |
| `unpack CODE` | For a scenario already in a catalog (`shortfall.md` holds LS, ES, LB, UB and UE): its candidates and `notes.md` |
| `autotune CODE CELL [--slots P1,P2] [--max-rounds 8] [--overwrite]` | Tunes one cell in code: in a P1 `plan` wrote, the key helper to its bad side, the causes and the guard deletes `sample` names; then per slot (P1, P2, P3, plus P7 on a composite's cell) `measure` and `next_edits[0]` round by round, with one `# Round n (Px): ...` header line each, until it passes or a stop rule of the skill ends it. P2 and P3 come from `derive`, P7 from a copy of P1, unless the file exists and autotune did not write it (`--overwrite` remakes it). Writes the header notes of each passing file it edited (a Household line marked `TODO prose` is left for the agent) and `# NOT BUILT: <reason>` on a slot it stopped. Returns one row per slot (`pass`, `not_built` with its reason and stop `rule`, `not_reached`); every round of every call is in `<CODE>/reports/<CELL>_autotune.json`. A slot whose header ends with a stop's `# NOT BUILT:` line is not tuned past it. Same files, same result |
| `sample PATH [--n 5]` | A few drawn records with the key dial, the screen values and every step of the test. Under 0.05 acceptance its `next` names the moved helper's guard to delete, or the constraint that rejects most draws and says to `measure` |
| `measure PATH [--slot P1] [--draws 80]` | The harness report: `status`, `failed` checks and `next_moves`, each a concrete edit (most move the key helper's range, `set _bal to 0.35-0.45 (now 0.85-0.95)`; `key_helper` names it, from the definition or inferred from the draws); side tests such as `tax_torpedo` ride along and never fail. `next_edits` holds the same moves as structured ops (one list of options per move; `edits.apply_ops(path, option)` makes one). Saved under `<CODE>/reports/` with every move's ops. On a pass, `next` is the next slot in order (P1, P2, P3, P7, then the cell's rows) |
| `derive CODE CELL P2\|P3 [--overwrite]` | A P2 or P3 draft from P1 with the key dial's helper (named, or inferred from P1's draws) moved into the slot's band: P2 one whole step or about 5% past the line (deeper, up to 3 steps, when a quick sample says it would fire under 45% there; `fire_estimate` and `acceptance_estimate` in the result), P3 the near miss. When no draw of the result passes its constraints it writes nothing and `next` names the alternative helper and range. Drops only the helper's guards, its own cause bounds on P3 and the other slot's side; keeps other scenarios' isolation. An existing file is kept unless `--overwrite` |
| `assemble CODE [--no-write] [--drop LB:WS]` | Writes the catalog file the definition names (`catalog`, default `<id>.md`) from `notes.md` and the candidates. A committed block that `notes.md` marks NOT BUILT or omits is an error unless `--drop` names it, and so is a candidate header that still holds a `TODO prose` line |
| `build CODE` | Builds and validates the code's specs only (`build.py --only CODE`) |
| `check CODE [--draws 50]` | Runs the light checker on the code's built specs, one row per spec with metrics |

Every result starts with `ok`. It is false when the call failed (`error` says why) or what it checked did not pass (lint errors, a failing report, a spec that fails validation or the light checker); the CLI then exits with status 1. Every result ends with `next`, the step to take after it.

### Settings

| Variable | Default | Sets |
| --- | --- | --- |
| `SCENARIO_KIT_WORK` | `benchmark/work` (git-ignored) | The workspace root; each tool also takes `--work DIR` |
| `SCENARIO_KIT_SCENARIOS` | `benchmark/scenarios` | Where definitions are read; each tool except `build` and `check` also takes `--scenarios DIR`. The range builder and the light checker always read `benchmark/scenarios` |
| `SCENARIO_KIT_ENGINE` | `benchmark.scenario_kit.engines.mccheck_lite:make_engine` | The projection engine (below) |

The workspace holds one folder per scenario, `<CODE>/`, with `<CELL>_P1.yaml`, `_P2.yaml`, `_P3.yaml` and `_P7.yaml` candidates (full `record_params` files whose header comments are the tuning notes), `notes.md` and `reports/`, plus `sizes.json` at the root (measured opportunity sizes). Paths you pass to `sample` and `measure` may be relative to the workspace (`LB/WS_P1.yaml`).

### A new scenario

```bash
python3 -B -m benchmark.scenario_kit lint_definition ZZ        # scenarios/ZZ.yaml (a draft: lint its path)
python3 -B -m benchmark.scenario_kit plan ZZ
python3 -B -m benchmark.scenario_kit autotune ZZ WS            # P1, P2, P3 (and P7): rows per slot
python3 -B -m benchmark.scenario_kit autotune ZZ PS            # ... one call per cell
# a not_built row: its reason goes to the owner, or (a "hand repair" reason) edit the file as
#   references/tuning.md says, then: autotune ZZ WS --slots P2,P3
# then the TODO prose header lines, the NOT BUILT markers and the prose in notes.md
python3 -B -m benchmark.scenario_kit assemble ZZ --no-write
python3 -B -m benchmark.scenario_kit assemble ZZ
python3 -B -m benchmark.scenario_kit build ZZ                  # needs scenarios/ZZ.yaml
python3 -B -m benchmark.scenario_kit check ZZ
```

### An existing scenario

```bash
python3 -B -m benchmark.scenario_kit unpack LB
python3 -B -m benchmark.scenario_kit autotune LB WS            # measures; repairs a failing slot
python3 -B -m benchmark.scenario_kit measure LB/WS_P2.yaml     # one report, by hand
python3 -B -m benchmark.scenario_kit assemble LB --no-write    # preview: which blocks change
python3 -B -m benchmark.scenario_kit assemble LB
python3 -B -m benchmark.scenario_kit build LB
python3 -B -m benchmark.scenario_kit check LB
```

`unpack` writes the whole catalog into `notes.md` with only this code's blocks as markers. `assemble` takes the other codes' blocks from the current catalog file, so an older `notes.md` never undoes another scenario's change. An unchanged workspace assembles back to the catalog byte for byte. A cell of this code that the catalog holds is never dropped silently: to remove it on purpose, mark it NOT BUILT in `notes.md` and run `assemble LB --drop LB:WS` (repeat `--drop` for more).

`scripts/check_output.py` (the validator `build` runs) accepts a code it does not hard-code from its definition file in `benchmark/scenarios/` (id, cells, claim order after its own claims), so a new scenario builds without editing Python. Its hard-coded claims stay authoritative: `lint_definition` errors when a definition gives one of them another id. Run standalone, it takes `--scenarios DIR` (default `$SCENARIO_KIT_SCENARIOS`, else `benchmark/scenarios`).

## Plugging in your own engine

Everything that needs a projection goes through the `Engine` protocol in `engine.py`: the harness's base evaluations, the definitions' fixes, the generic alternatives and the healthy twin, `sample`'s test steps and `check`'s metrics. Point `SCENARIO_KIT_ENGINE` at a factory and nothing else changes:

```bash
export SCENARIO_KIT_ENGINE=my_package.engines:make_engine
python3 -B -m benchmark.scenario_kit measure LB/WS_P1.yaml
```

`make_engine()` is called with no arguments and returns an object with:

```python
class MyEngine:
    name = "my_mc"  # reports say "<name> <version>"
    version = "3"
    # The record fields your projection reads: a P8 that hides one of them makes every
    # definition needs_data.
    fields_read = frozenset({...})

    def evaluate(self, record: dict, fix: Fix | None = None) -> Evaluation:
        """The median-path projection of one 30-field record, with one Fix applied."""

    def success_probability(self, record: dict) -> float:
        """Share of market paths on which the plan never runs short."""
```

- `Evaluation` (`engine.py`) carries `rows` (one per plan year with at least `year`, `age`, `working`, `unmet`, `penalty`), `shortfall` (total unmet spending, 2026 $), `depletion_year` (first year with unmet over $1 before `planning_year`, else None), `end_balances` (`pre`, `roth`, `taxable`, `hsa`, `inherited` at the end of `planning_year`) and `engine`.
- A `Fix` has a `kind` from `FIX_KINDS`, an `amount` and, for `annuity_income`, a `year`. Raise `CannotRepresent` for a kind or a record your engine cannot handle: the test skips that fix and names it, and the harness counts a record it cannot project under its `errors` check.
- Be deterministic (same record and fix, same result) and treat records as read-only. Cache base evaluations if projections are slow: one P1 measure projects about 240 records, each with its fixes.
- `success_below` definitions need `success_probability(record, fix=...)` to judge their fixes; without that optional argument every such fix is skipped.

`load_engine()` reports a bad import string, a module that fails to import, or a factory that raises or returns an object without these attributes, as a ValueError naming the variable. `test_engine.py` shows the contract the default adapter meets (each fix kind maps to one projection option, determinism, caching).

What stays on the light checker whatever the engine: the sampler's screen functions inside candidate constraints (`median_depletion_year()` is the screen's own 2.6% real projection), the light checker's claim tests that the harness counts as leaks, and `check`'s verdicts (`mccheck_lite.run.check_spec`). Expect the screen selectors to need retuning against a full Monte Carlo engine; the reports' `outcome_rate` and `misses` show where.

## Tests

```bash
python3 -B -m pytest benchmark/mccheck_lite benchmark/scenario_kit -q
python3 -B -m benchmark.scenario_kit.equivalence      # definitions vs the original hand-coded tests
```

`test_tools.py` runs every tool in a temporary workspace: it unpacks and assembles `shortfall.md` byte for byte and rebuilds LB's specs in place, leaving the committed files as they are.
