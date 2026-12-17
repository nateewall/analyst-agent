---
name: scenario-spec-builder
description: "Build benchmark range specs for a retirement scenario from its definition file (benchmark/scenarios/<CODE>.yaml) with the scenario_kit tools. Plan or unpack the workspace, tune each household cell's P1, P2 and P3 candidates (and P7 composites) with one autotune call per cell (the measure -> edit loop runs in code until the harness passes them or a stop rule ends the slot), write the catalog prose from measured facts, then assemble, build and check. Use it when someone asks to add a new scenario or shortfall driver to the benchmark, tune or repair a scenario's cells or specs, fix a failing measure or check result, regenerate a scenario's catalog blocks, or rerun the specs on another Monte Carlo engine, even if they do not name the skill. Not for hand-writing one record_params and label for an existing claim (that is retirement-scenario-synth)."
---

# Scenario spec builder

You turn a **scenario definition** (`benchmark/scenarios/<CODE>.yaml`) into tuned candidate
files, `<CODE>/<CELL>_P1.yaml`, `_P2.yaml`, `_P3.yaml` (and `_P7.yaml`) per household cell,
plus the catalog prose in `<CODE>/notes.md`; `assemble`, `build` and `check` turn them into
specs. **Code decides every pass or fail**, and code tunes the cells: `autotune` measures each
file and applies the harness's moves itself. You draft definitions, decide what happens to a
cell autotune could not build, write the prose and run the catalog steps. Fields:
`references/definition.md`; a worked example: `examples/`. The engine is `SCENARIO_KIT_ENGINE`
(default the light checker's projection); reports name it. `SCENARIO_KIT_WORK` is the
workspace; `SCENARIO_KIT_SCENARIOS` a definitions folder other than `benchmark/scenarios/` (a
scratch trial; `build` and `check` still read only `benchmark/scenarios/`).

## Tools

The same ten tools are typed tools and a CLI (`python3 -B -m benchmark.scenario_kit <tool>`
from the repository root). Every result is short JSON: `ok` first, `next` last.

| Tool call | CLI | Does |
| --- | --- | --- |
| `lint_definition(code_or_path)` | `lint_definition EX` | errors and warnings in a definition |
| `plan(code)` | `plan EX` | writes `<CODE>/<CELL>_P1.yaml` per cell and `notes.md` (never overwrites) |
| `unpack(code)` | `unpack LB` | for a scenario already in a catalog: its candidates and `notes.md` |
| `autotune(code, cell, slots, max_rounds)` | `autotune EX WS --slots P2,P3` | tunes one cell's slots in code (default P1, P2, P3, and P7 on a composite's cell); one row per slot |
| `sample(path, n=5)` | `sample EX/WS_P1.yaml` | a few draws with the key dial and every step of the test |
| `measure(path)` | `measure EX/WS_P1.yaml` | the pass/fail report: `status`, `failed`, `next_moves` |
| `derive(code, cell, slot, overwrite)` | `derive EX WS P2` | a P2 or P3 file from P1 (overwrites only with `overwrite`, `--overwrite`) |
| `assemble(code, write, drop)` | `assemble EX --no-write` | the catalog file from `notes.md` and the candidates |
| `build(code)` | `build EX` | the code's specs, validated (reads `benchmark/scenarios` only) |
| `check(code)` | `check EX` | the light checker on the built specs |

**Paths.** Tools take workspace paths (`EX/WS_P1.yaml`); file tools need the workspace in
front: `/benchmark/work/EX/WS_P1.yaml` in the deep agent, else `SCENARIO_KIT_WORK`'s folder.

## Procedure

Do the steps in order. Each step is one tool call or one file edit.

**A. Set up**

1. Read `benchmark/scenarios/<CODE>.yaml`. If there is none, draft one from
   `references/definition.md` and `examples/EX.yaml` into `<CODE>/definition.yaml` in the
   workspace, `lint_definition <CODE>/definition.yaml`, fix its errors there, then stop and
   report the path, the lint result and the questions of `definition.md`'s drafting step 6: the
   owner copies it to `benchmark/scenarios/<CODE>.yaml` (`plan` fails until then). The worked
   example `examples/EX.yaml` is no such draft: it never goes there (`examples/README.md`).
2. `lint_definition CODE`. Fix format errors and typos; an error in a line, cause, fix,
   target or label is the owner's: stop and ask. Warnings may stay ("check_output.py does not
   list <CODE>; it accepts <CODE> ..." is expected: `build` reads a new code from its file).
3. `plan CODE`. If its `next` is `unpack CODE` (a catalog holds the code), `unpack CODE`.
4. Read `plan` in the result: per cell, the slots the builder makes. P1, P2 and P3 are tuned
   for every cell, and P7 on a composite's cell; `build` makes P5 and P8 from P1. A cell in
   `out_of_reach` (no template dial puts the key dial on its bad side) is not tuned: its rows
   are `not_built` with that reason and report `none` (stop rule 3).

**B. Tune, one call per cell**

5. `autotune CODE CELL` for each cell not in `out_of_reach`, one cell at a time. In a P1
   that `plan` wrote it moves the key helper to its bad side, adds the causes and deletes only
   the guard `sample` names; then it measures each slot and applies `next_edits[0]` round by
   round (each round adds a `# Round <n> (<slot>): ...` header line) until the slot passes or
   a stop rule ends it. P2 and P3 come from `derive`, P7 from a copy of P1, unless the file
   exists (`unpack` wrote it). Every round is in `<CODE>/reports/<CELL>_autotune.json`
   (earlier calls under `earlier`).
6. Read `rows`, one per slot: `cell`, `slot`, `status`, `rounds` (measures after the first,
   the file's earlier round lines included), `fire`, `outcome`, `acceptance`, `leaks` (0.10 or
   more), `rides_along`, `report` and, unless it passed, `reason` (and `rule`, the stop rule's
   number). `status` is `pass`, `not_built` (a stop rule or a hand repair ended the slot; its
   header ends with `# NOT BUILT: <reason>`) or `not_reached` (a slot after a not-built one).
   Copy rows as they are; never recompute a number.
7. A `not_built` row whose `reason` starts with `hand repair` names an edit code cannot make:
   make it as `references/tuning.md` ("Hand repair") says, then
   `autotune CODE CELL --slots <that slot and the later ones>` (its rounds count toward the
   slot's limit). Any other `not_built` row (`stop rule 1` to `4`) is a question for the owner:
   do not tune that cell further; it gets the NOT BUILT marker in step 9. A later call returns
   the same row and edits nothing (unless you raise `max_rounds` past a stop rule 1 limit). A
   `reason` that starts `the engine` is the engine's fault, not the candidate's: report it.
8. `prose` in the result lists what is left to you: replace each `TODO prose: ...` line with
   what it asks, in words (the Household line: what the cell draws, with the ranges in the
   file's helpers); where derive's lines or line comments predate the round lines, fix any that
   no longer match the file; a widening autotune stated gets a sentence in step 9's prose.
   Change nothing else: the other lines are autotune's.

**C. Catalog**

9. In `notes.md`: for each `not_built` row, replace `<!-- BLOCK <CODE> <CELL> -->` with
   `<!-- NOT BUILT <CODE> <CELL>: <reason>; last report <report> -->`. Then write the prose
   (section "Prose").
10. `assemble CODE` with `write` false (`--no-write`). On an error do its `next` and repeat,
    except "holds committed blocks that assembling would drop" (an already built cell
    failed): stop and report. When every cell is NOT BUILT, its `next` sends you to step 14.
    Pass `drop` only when the owner asked to remove that cell.
11. `assemble CODE`. It writes the catalog file the definition names.
12. `build CODE`. It reads only `benchmark/scenarios/`; if it says the code is unknown, the
    definition is not there yet: stop and report.
13. `check CODE`. For a row that is not `ok`, `autotune CODE CELL --slots <its slot>` (a P5 or
    P8 spec: `--slots P1`; `build` remakes them), then repeat steps 11-13. If autotune passes
    it without a new round, do not edit: report both results as a question for the owner
    (check: 50 draws on its own seed; measure: 80 x 3, so a marginal P2 can differ by 0.3 from
    sampling alone). `check`'s "unexpected" notes (a test the spec's label does not list, such
    as a side test or a P1 secondary on P3, firing in 30% or more) never fail a spec.
14. Report a table, one row per cell and slot:

    | cell | slot | status | rounds | fire | outcome | acceptance | leaks >= 10% | report |
    | --- | --- | --- | --- | --- | --- | --- | --- | --- |
    | WS | P1 | pass | 1 | 0.988 | 0.988 | 0.923 | shortfall_risk 1.0 (listed) | EX/reports/WS_P1.json |

    Then `build` (built, failed, skipped), the `check` verdicts, each not-built cell and its
    reason, each "rides along in N% of draws" warning (the owner's ride-along run labels it),
    and a question for the owner for: a P2 `outcome_rate` over 0.90 while P2's outcome is
    marked marginal; a passing leak of 0.30 or more that a label lists; a P1 warning that a
    generic fix halves over 90% of hits; a `check` verdict that is not ok on a slot `measure`
    passes.

## Stop rules

autotune (and a hand repair) stops a slot, and the cell's later slots, when:

1. 8 rounds (8 measures after the first) have not reached `pass` (`max_rounds`);
2. the same check failed 3 rounds in a row and every option (up to two) of the same move was
   tried (one move whatever its numbers; rule 4 and a level's rule 3 are checked first);
3. the only move left changes the definition (a secondary to list, a line, a target, a fix, a
   level) or contradicts a cause;
4. `acceptance` stays under 0.05 after 2 rounds of its moves.

The candidate's header then ends with `# NOT BUILT: <reason>` (`stop rule <n>: `, the check,
its last value and bound, what was tried) and the files stay. `build` skips a cell whose P1,
P2 or P3 is NOT BUILT in `notes.md` (step 9). Which rule a reason names, and how autotune
reads each, is in `references/tuning.md` ("How autotune reads the stop rules").

## Editing a candidate

You edit a candidate only for a hand repair (step 7) or its header prose (step 8). A
candidate is a complete `record_params` file: header comments, then `permutation`, `claim`,
`persona`, `as_of`, `record_version`, `helpers`, `fields` (all 30) and `constraints`.

- Change only helper ranges and constraints, plus the header, and a field only when a move
  names it. A helper leaf is `{uniform: [a, b]}`, `{uniform_int: [a, b]}`, `{fixed: v}` or
  `{choice: [..], weights: [..]}`; bounds are numbers, never expressions.
- Keep all 30 fields and their expressions: they are the household construction.
- Never change `claim`, `persona`, `as_of`, `record_version` or `state`, or `permutation`
  except in a copy of P1 you make by hand. Never write `{missing: true}`.
- Keep a line's trailing comment; update a range it quotes. Narrowing the household is
  allowed when stated (`# Narrowing, stated: <range> because <reason>.`); widening past the
  cell's range needs `# Widening, stated: ...` and a sentence in the prose (autotune writes the
  line for a widening it makes and lists it in `prose`).

## Header notes

The comments above `permutation:` become the catalog block's notes. For a passing P1 that
`plan` wrote, autotune replaces plan's lines (and the `# Dials:` table) with:

```
# EX-1-WS  early_exit, working single, P1 textbook.
# Household: TODO prose: what the WS cell draws, in words, with its ranges.
# Key dial: _dial_ret_age 55-58 (retirement_age() under 62).
# Selector: none.
# Isolation: the WS template's other guards kept; "bridge_years() <= 1" (guard _dial_ret_age)
#   deleted after sample: it rejected 100% of draws (sample).
# Measured (measure, mccheck_lite 2, 80 draws x 3 seeds): fire 0.988, outcome 0.988, ...
# Leaks: shortfall_risk 1 (listed). Rides along: tax_torpedo 0.304.
# Limitation: a 5% spending cut also halves 0.135 of hits (alternatives).
# Round 1 (P1): fire_rate 0.667 vs min 0.8: set _dial_ret_age to 55-58 (was 58-61).
```

Every number comes from the file's latest report. Lines are wrapped at 96 columns (`#   `
continues one); P1's `# Narrowing, stated:` and `# Widening, stated:` lines stay. P2, P3 and P7
keep the lines `derive` (or the copy) wrote and get a Measured line (no twin), a Leaks line and
their round lines. Leaks marks a leak `(listed)` on the slot's label, or `(P1 lists it; not on
this slot's label)` where `measure` allows P1's secondary. A file autotune did not edit stays
as it is. You write only what `prose` lists (step 8).

## Prose

Replace `notes.md`'s `<!-- prose: ... -->` placeholder with short paragraphs (construction,
key dial per slot, selectors, isolation, rides along, P5 and P8 from the definition's `slots`
and `plan` (`build` makes them later: no rate for them), limitations), as the LS to UE
sections of `retirement-scenario-synth/references/shortfall.md` do. Only facts a tool
reported, each rate with its source and scope: "(measure, WS P1, 80 draws x 3 seeds,
mccheck_lite 2)". A label claims the cause is over its line and its fix halves the shortfall,
not that it is the only fix: state the P1 `alternatives` share, any narrowing or widening and
each not-built cell. Keep the headings and markers; write no YAML; leave other sections alone.

## Never do

- Never edit built specs, labels, `manifest.csv`, `ride_alongs.yaml` or the catalog files in
  `references/` by hand, and never write P5 or P8 files, `{missing: true}` or a state flip.
- Never change a definition to make a cell pass, or widen a cell's ranges silently.
- Never tune a cell by hand past a stop rule or a `# NOT BUILT:` line, or edit a file
  autotune wrote except for step 7 or 8.
- Never claim a rate, a pass or a cause the tools did not report, and never measure or
  autotune with fewer than the default draws.

References: `references/definition.md` (fields, expressions, isolation, key dial and helper),
`references/tuning.md` (reading a report and the rows, the hand repair, symptoms, lessons),
`references/metrics.md` (metrics, levels, other engines), `references/procedure-checklist.md`
(steps to tick), `examples/`.
