---
name: scenario-spec-builder
description: "Build benchmark range specs for a retirement scenario from its definition file (benchmark/scenarios/<CODE>.yaml) with the scenario_kit tools. Plan or unpack the workspace, tune each household cell's P1, P2 and P3 candidates (and P7 composites) in a measure -> next_moves -> edit loop until the harness passes them, write the catalog prose from measured facts, then assemble, build and check. Use it when someone asks to add a new scenario or shortfall driver to the benchmark, tune or repair a scenario's cells or specs, fix a failing measure or check result, regenerate a scenario's catalog blocks, or rerun the specs on another Monte Carlo engine, even if they do not name the skill. Not for hand-writing one record_params and label for an existing claim (that is retirement-scenario-synth)."
---

# Scenario spec builder

You turn a **scenario definition** into tuned **candidate files**, one per household cell and
slot, and from them a catalog section that the range builder turns into specs. **Code decides
every pass or fail.** You edit files and follow the `next_moves` the tools give you. You never
judge a rate yourself.

What you produce:

- `<work>/<CODE>/<CELL>_P1.yaml`, `_P2.yaml`, `_P3.yaml` per cell (and `_P7.yaml` per composite):
  full `record_params` files whose header comments are the tuning notes;
- `<work>/<CODE>/notes.md`: the catalog prose, with one marker per block;
- through `assemble`, `build` and `check`: the catalog file in
  `skills/retirement-scenario-synth/references/`, the specs in `benchmark/ranges/specs/`, and a
  light-checker verdict per spec;
- a final report table (step 22).

## Inputs

- **The definition**, `benchmark/scenarios/<CODE>.yaml`: the test (cause, outcome, fixes), the
  key dial, the isolation line, the cells, the slots and the label secondaries. Every field is in
  `references/definition.md`; `examples/EX.yaml` is a small worked example.
- **Personas**: the definition's `personas` pick the household cells (WS, WM, PS, PM). Each cell
  starts from a template whose ranges are the persona's (`benchmark/scenario_kit/cells/`).
- **Metric levels** (optional): the definition's `levels`, such as "success probability p50 at
  most 0.6 on P1". The harness checks them; see `references/metrics.md`.
- **Engine**: `SCENARIO_KIT_ENGINE` (default: the light checker's projection). Reports name it.

## Tools

Nine tools, the same as typed tools and as a CLI (`python3 -B -m benchmark.scenario_kit <tool>`
from the repository root). Every result is short JSON: `ok` first, `next` last.

| Tool call | CLI | Does |
| --- | --- | --- |
| `lint_definition(code_or_path)` | `lint_definition EX` | errors and warnings in a definition |
| `plan(code)` | `plan EX` | writes `<CODE>/<CELL>_P1.yaml` per cell and `notes.md` (never overwrites) |
| `unpack(code)` | `unpack LB` | for a scenario already in a catalog: its candidates and `notes.md` |
| `sample(path, n=5)` | `sample EX/WS_P1.yaml` | a few draws with the key dial and every step of the test |
| `measure(path)` | `measure EX/WS_P1.yaml` | the pass/fail report: `status`, `failed`, `next_moves` |
| `derive(code, cell, slot)` | `derive EX WS P2` | a P2 or P3 draft from P1 |
| `assemble(code, write)` | `assemble EX --no-write` | the catalog file from `notes.md` and the candidates |
| `build(code)` | `build EX` | the code's specs, validated (`benchmark/scenarios` only) |
| `check(code)` | `check EX` | the light checker on the built specs |

**Paths.** Tools take candidate paths relative to the workspace: `EX/WS_P1.yaml`. File tools
need the workspace folder in front: in the deep agent `/benchmark/work/EX/WS_P1.yaml`; in a
shell `benchmark/work/EX/WS_P1.yaml`, or the folder `SCENARIO_KIT_WORK` (or `--work DIR`) sets.

## Procedure

Do the steps in order. Each step is one tool call or one file edit.

**A. Set up (main agent)**

1. Read the definition file. If there is none, draft one from `references/definition.md` and
   `examples/EX.yaml` into `<work>/<CODE>/definition.yaml`, `lint_definition` that path, and
   stop: the person reviews it and copies it to `benchmark/scenarios/`.
2. `lint_definition CODE`. Fix errors that are format or typos. An error in a line, cause,
   fix, target or label entry is the person's decision: stop and ask. Warnings may stay; "does
   not list <CODE>" is expected for a new code until the owner adds it to `check_output.py`.
3. `plan CODE`. If the result says a catalog already holds the code, call `unpack CODE` instead.
4. Read `plan` in the result: the cells, and per cell the slots the builder makes. You write
   P1, P2 and P3 for every cell, and P7 on a composite's cell. `build` makes P5 and P8 from P1:
   never write those.
5. Give each cell to a `cell-tuner` subagent (section "Delegating"), or do steps 6-16 yourself,
   one cell at a time.

**B. One cell (cell-tuner)**

6. Edit `<CELL>_P1.yaml` so the key dial sits on its bad side (skip steps 6-7 for an unpacked
   cell). The header's `KEY DIAL:` line names the expression, the line and the helper.
   - Set the helper's range on the bad side: at least 10% past the line for a ratio (LS saves
     0.03-0.09 under 0.15), 1 to 3 whole years for an age (EX retires at 59-61 under 62).
   - End the helper's line with a comment that names the dial and its line, not the side:
     `# EX key dial (line 62)`. Derive keeps it on P2 and P3, where the side changes.
   - Add each `cause` expression of the definition as a constraint, exactly as written.
7. `sample <CODE>/<CELL>_P1.yaml`. If `acceptance` is under 0.05 and `rejected_by` names a
   constraint whose comment says `guard <the helper you moved>`, delete that constraint (it
   held your dial healthy) and sample again. Never delete a guard of another helper: EX's
   sample also named `savings_need_ratio() <= 0.42`, a `_dial_spend` guard, and it stayed.
8. `measure <CODE>/<CELL>_P1.yaml`.
9. Not `pass`: run the repair loop (next section) until it passes or a stop rule ends the cell.
10. `derive CODE CELL P2`; skip it when `_P2.yaml` exists (`unpack` wrote it). Without
    `key_dial.helper` it errors: copy P1 to `_P2.yaml`, set `permutation: <CODE>-2-<CELL>` and
    move the helper by hand, as the error's `next` says.
11. `measure <CODE>/<CELL>_P2.yaml`, then the repair loop.
12. `derive CODE CELL P3`; skip it when `_P3.yaml` exists, as in step 10.
13. `measure <CODE>/<CELL>_P3.yaml`, then the repair loop.
14. Only if the definition lists a composite on this cell: copy P1 to `<CELL>_P7.yaml`, set
    `permutation: <CODE>-7-<CELL>`, move the partner's key dial helper to its bad side (as in
    the partner's own P1 for this cell), then `measure <CODE>/<CELL>_P7.yaml` and loop.
15. Rewrite each candidate's header as tuning notes (section "Header notes"). Comments do not
    change a measure; do not edit anything below the header in this step.
16. Return one row per slot (step 22's columns) and every not-buildable reason.

**C. Catalog (main agent)**

17. Write the prose in `notes.md` (section "Prose").
18. `assemble CODE` with `write` false (`--no-write`). On an error, fix what it names (usually a
    missing `_P2` or `_P3` file) and repeat this step.
19. `assemble CODE`. It writes the catalog file the definition names.
20. `build CODE`. If validation says the code or id is unknown, stop: the owner must add
    `CODE: id` to `CLAIMS` (and the code to `CELL_CLAIMS`) in `check_output.py`.
21. `check CODE`. For each spec that is not `ok`, `measure` the file its `next` names and run
    the repair loop; those rounds count toward that slot's limit. A P5 or P8 spec comes from P1:
    repair P1, then repeat steps 19-21.
22. Report a table, one row per cell and slot:

    | cell | slot | status | rounds | fire | outcome | acceptance | leaks >= 10% | report |
    | --- | --- | --- | --- | --- | --- | --- | --- | --- |
    | WS | P1 | pass | 2 | 0.99 | 0.99 | 0.35 | shortfall_risk 1.00 (listed) | EX/reports/WS_P1.json |

    Then the `build` result (built, failed, skipped), the `check` verdicts, each not-buildable
    cell with its reason, and each question for the definition's owner. Ask one when a passing
    report shows: P2 `outcome_rate` over 0.90 while the definition marks the P2 outcome marginal
    (`outcome_marginal`); a leak of 0.30 or more that passes only because a label lists it; a P1
    warning that a generic fix halves over 90% of hits; a P8 hidden field the cause does not read.

## The repair loop

One round is one edit, then one `measure` of the same file:

1. `status` is `pass`: the slot is done.
2. Read `failed[0]` and `next_moves[0]`. The moves come in the order of `failed`.
3. Make the edit `next_moves[0]` asks for: one or two changes (one helper range, one
   constraint). Take its first option unless it says "by about 0", or you took that option last
   round and the value did not move toward its bound; then take the option after "or".
4. Add one header line: `# Round <n> (<slot>): <check> <value> vs <bound>: <what you changed>.`
5. `measure` the file again.

Turning a move into an edit:

| The move says | You edit |
| --- | --- |
| move `<dial>` (helper `_x`) further below/above `<line>`: lower/raise it by about D | shift both bounds of `_x` by D in that direction; keep the width |
| add the constraint `<expr>` | append `- "<expr>"` under `constraints`, exactly as quoted |
| add `<CODE>`'s isolation as constraints | append each quoted expression |
| draw `<dial>` from the near-miss band | set the helper to that band (`derive` did this for P3) |
| move `<dial>` back toward `<line>` by about D ... or widen its range across the line (P2 too clear) | first round: move the helper's bound farthest from the line toward it by D, rounding toward the line (EX: 59-61 by 1.5 gives 61). If `fire_rate` did not drop: an outcome selector is forcing the shortfall, so raise its age by 4 (`<= birth_year + 88` to `+ 92`) or delete it. Widen across the line only when there is no selector, and then delete the side constraint `derive` added |
| the near miss must last: `median_depletion_year() > planning_year` (P3) | append it, or delete a selector that forces the shortfall |
| fix or draw a named field (`annuity_ok`, `target_asset_mix`, `balance_roth`) to quiet a leak | edit exactly those fields; this is the one case where you change a field |
| acceptance: "`<c>`" rejects N% | widen the helper ranges that feed `<c>`, or relax `<c>` |
| list it as a secondary / a cell secondary | a definition change: stop the cell (stop rule 3) |
| hide `<field>` (P8) | `build` makes P8: report it; never write `{missing: true}` |

A move that asks for a constraint the cause contradicts (a guard you deleted in step 7, such as
UB's `bridge_years() <= 1` for an early exit) would reject every draw. Do not add it: take the
move's other option, else the next failed check's move.

Use `sample <file>` when you cannot see why draws miss: it shows each draw's key dial, causes,
outcome and fix ratio. It judges nothing.

**Stop rules.** Stop a slot, and with it the cell, when:

1. 8 rounds (8 measures after the first) have not reached `pass`;
2. the same check failed 3 rounds in a row and both options of its move were tried;
3. the only move left changes the definition: a secondary to list, a line, a target or a fix;
4. `acceptance` stays under 0.05 after 2 rounds of relaxing.

Then record the cell as **not buildable**: in `notes.md` replace `<!-- BLOCK <CODE> <CELL> -->`
with `<!-- NOT BUILT <CODE> <CELL>: <reason>; last report <CODE>/reports/<file>.json -->`
(`build` then skips the cell and lists it), add `# NOT BUILT: <reason>` to the candidate's
header, and keep the files. The reason names the check, its last value and bound, and what you
tried. A cell needs P1, P2 and P3 all passing to be built.

## Editing a candidate

A candidate is a complete `record_params` file: header comments, then `permutation`, `claim`,
`persona`, `as_of`, `record_version`, `helpers`, `fields` (all 30) and `constraints`.

- **Change only helper ranges and constraints**, plus the header, and a field only when a move
  names it. A helper leaf is `{uniform: [a, b]}`, `{uniform_int: [a, b]}`, `{fixed: v}` or
  `{choice: [..], weights: [..]}`; bounds are numbers, never expressions.
- **Keep all 30 fields** and their expressions: they are the household construction.
- Never change `permutation`, `claim`, `persona`, `as_of`, `record_version` or `state`, and never
  write `{missing: true}`.
- Keep a line's trailing comment; update a range it quotes.
- Narrowing the household (ages, salary) is allowed when stated: add
  `# Narrowing, stated: <range> because <reason>.` Going past the cell's own range (the
  template header gives it) needs `# Widening, stated: ...` and a sentence in the prose.

## Header notes

The comment lines above `permutation:` become the catalog block's tuning notes. In step 15
replace plan's instruction lines ("Every dial still sits in its healthy band...") with:

```
# EX-1-WS  early_exit, working single, P1 textbook.
# Household: <what the cell draws, in words, with its ranges>.
# Key dial: _dial_ret_age 59-61 (retirement_age() under 62).
# Selector: median_depletion_year() <= birth_year + 88 (<why measure asked for it>).
# Isolation: <guards kept; guards deleted and why>.
# Measured (measure, mccheck_lite 1, 80 draws x 3 seeds): fire 0.99, acceptance 0.35,
# twin outcome 0.07.
# Rides along: shortfall_risk 1.00 (listed), income_floor_gap 0.23.
# Limitation: a 5% spending cut also halves 0.44 of hits (alternatives).
# Round 1 (P1): fire_rate 0.571 vs min 0.8: added the selector.
```

Copy numbers from the latest report of that file; say which tool and engine gave them. Keep the
round lines. P2 and P3 headers start with `derive`'s lines; add the same kinds of notes below.

## Delegating

When a `cell-tuner` subagent is available, start one per cell and run them in parallel. Give
each: the code, the cell, the workspace folder, "follow steps 6-16 and the repair loop of
scenario-spec-builder", the slots to tune (P1, P2, P3, plus P7 when a composite sits on the
cell) and "return step 16's rows" (or the JSON object its own prompt asks for, with the same
numbers). A tuner edits only its own cell's files and never `notes.md`, the definition or
anything outside the workspace. The main agent waits for all rows, then does steps 17-22. When
`assemble` and `build` are not among your tools (a tune-only run), stop after step 16 and
report.

## Prose

Replace `notes.md`'s `<!-- prose: ... -->` placeholder with short paragraphs: construction,
key dial bands per slot, selectors, isolation, rides along, P5, P8, limitations. The model is
`benchmark/skills/retirement-scenario-synth/references/shortfall.md` (the LS to UE sections).

- **Only facts a tool reported.** Every rate comes from a report or a `check` row, with its
  source: "(measure, WS P1, 80 draws x 3 seeds, mccheck_lite 1)".
- **Scope every rate** to the cells and slots it was measured on. Write "every record" only
  when every report shows it. Rates from 50 draws move by about 7 points between runs.
- **Say what a label claims**: the cause is over its line and its fix halves the median-path
  shortfall; not that it is the only fix. A P1 `alternatives` share is a limitation to state.
- **State exceptions**: any narrowing or widening, a loosened avoid rule, a not-buildable cell.
- Keep the headings and markers plan wrote, write no YAML blocks, and leave other scenarios'
  sections as they are.

## Never do

- Never edit built specs (`benchmark/ranges/specs/`), labels, `manifest.csv` or the catalog
  files in `references/` by hand: `assemble` and `build` write them.
- Never change a definition's lines, cause, fixes, targets, levels or label entries to make a
  cell pass. Stop and report instead.
- Never widen a persona's or cell's ranges silently.
- Never claim a rate, a pass or a cause the tools did not report; never round a fail into a pass.
- Never write P5 or P8 files, `{missing: true}` or a state flip: `build` makes them.
- Never measure with fewer draws than the default to make a slot pass.

## References

- `references/definition.md`: every definition field, the expression namespace, isolation, key
  dial bands, LS annotated.
- `references/tuning.md`: symptom -> move table from the five shortfall drivers.
- `references/metrics.md`: shortfall, success probability, net to heir, levels, other engines.
- `references/procedure-checklist.md`: the steps as a checklist to tick.
- `examples/`: the made-up EX scenario and a measured walk-through of one cell.
