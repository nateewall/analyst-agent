---
name: scenario-spec-builder
description: "Build benchmark range specs for a retirement scenario from its definition file (benchmark/scenarios/<CODE>.yaml) with the scenario_kit tools. Plan or unpack the workspace, tune each household cell's P1, P2 and P3 candidates (and P7 composites) in a measure -> next_moves -> edit loop until the harness passes them, write the catalog prose from measured facts, then assemble, build and check. Use it when someone asks to add a new scenario or shortfall driver to the benchmark, tune or repair a scenario's cells or specs, fix a failing measure or check result, regenerate a scenario's catalog blocks, or rerun the specs on another Monte Carlo engine, even if they do not name the skill. Not for hand-writing one record_params and label for an existing claim (that is retirement-scenario-synth)."
---

# Scenario spec builder

You turn a **scenario definition** (`benchmark/scenarios/<CODE>.yaml`) into tuned candidate
files, `<CODE>/<CELL>_P1.yaml`, `_P2.yaml`, `_P3.yaml` (and `_P7.yaml`) per household cell,
plus the catalog prose in `<CODE>/notes.md`; `assemble`, `build` and `check` turn them into
specs. **Code decides every pass or fail.** You make the edits the tools name and never judge
a rate yourself. Fields: `references/definition.md`; a worked example: `examples/`. The engine
is `SCENARIO_KIT_ENGINE` (default the light checker's projection); reports name it.

## Tools

The same nine tools are typed tools and a CLI (`python3 -B -m benchmark.scenario_kit <tool>`
from the repository root). Every result is short JSON: `ok` first, `next` last.

| Tool call | CLI | Does |
| --- | --- | --- |
| `lint_definition(code_or_path)` | `lint_definition EX` | errors and warnings in a definition |
| `plan(code)` | `plan EX` | writes `<CODE>/<CELL>_P1.yaml` per cell and `notes.md` (never overwrites) |
| `unpack(code)` | `unpack LB` | for a scenario already in a catalog: its candidates and `notes.md` |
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

**A. Set up (main agent)**

1. Read `benchmark/scenarios/<CODE>.yaml`. If there is none, draft one from
   `references/definition.md` and `examples/EX.yaml` into `<CODE>/definition.yaml` in the
   workspace, `lint_definition <CODE>/definition.yaml`, fix its errors there, then stop and
   report the path, the lint result and the questions of `definition.md`'s drafting step 6: the
   owner copies it to `benchmark/scenarios/<CODE>.yaml` (`plan` fails until then).
2. `lint_definition CODE`. Fix format errors and typos; an error in a line, cause, fix,
   target or label is the owner's: stop and ask. Warnings may stay ("check_output.py does not
   list <CODE>; it accepts <CODE> ..." is expected: `build` reads a new code from its file).
3. `plan CODE`. If its `next` is `unpack CODE` (a catalog holds the code), `unpack CODE`.
4. Read `plan` in the result: per cell, the slots the builder makes. You write P1, P2 and P3
   for every cell, and P7 on a composite's cell. `build` makes P5 and P8 from P1. A cell in
   `out_of_reach` (no template dial puts the key dial on its bad side) is not tuned: its rows
   are `not_built` with that reason and report `none` (stop rule 3).
5. Give each cell to a `cell-tuner` subagent (section "Delegating"), or do steps 6-16 yourself,
   one cell at a time.

**B. One cell (cell-tuner)**

6. Edit `<CELL>_P1.yaml` so the key dial sits on its bad side (skip steps 6-7 when `unpack`
   wrote the file). The header's `KEY DIAL:` line names the expression, the line and the
   helper (`(inferred)` when the definition names none for the cell).
   - Set the helper's range on the bad side: at least 10% past the line for a ratio (LS saves
     0.03-0.09 under 0.15), 1 to 3 whole years for an age (EX retires at 59-61 under 62). A
     template dial written as an expression (`_dial_claim_age`, which `ss_age` reads) gets the
     range in its place, inside the field's 62-70 (an early claim: `{uniform: [62.0, 63.9]}`).
   - End the helper's line with `# <CODE> key dial (line <line>)`, not the side: derive keeps
     the comment on P2 and P3, where the side changes.
   - Add the cause constraints `plan`'s `next` lists, exactly as written. A cause the file
     already has (a template guard with the same text) stays as it is, once.
7. `sample <CODE>/<CELL>_P1.yaml`. If `acceptance` is under 0.05, do sample's `next`: it
   names one constraint whose comment says `guard <the helper you moved>` to delete (only that
   one; then sample again), or says to delete nothing and `measure`, whose move names the edit.
8. `measure <CODE>/<CELL>_P1.yaml`.
9. Not `pass`: run the repair loop (next section) until it passes or a stop rule ends the slot.
10. `derive CODE CELL P2`, unless `_P2.yaml` exists (unpack wrote it; measure's `next` then
    says `measure`). If derive errors, do its `next`: it names the copy, the permutation, the
    helper and its range (or a stop). Its result fields (`band`, `deeper`, `kept_isolation`
    ...) are already in the file's header lines: nothing to check or copy.
11. `measure <CODE>/<CELL>_P2.yaml`, then the repair loop.
12. `derive CODE CELL P3`, as in step 10 (by hand: `<CODE>-3-<CELL>`, `key_dial.near_miss`).
13. `measure <CODE>/<CELL>_P3.yaml`, then the repair loop.
14. Only on a composite's cell: if `<CELL>_P7.yaml` does not exist, copy P1 to it, set
    `permutation: <CODE>-7-<CELL>` and move the partner's key-dial helper to its bad side as
    measure's `next` says. Then `measure <CODE>/<CELL>_P7.yaml` and loop.
15. Rewrite the header of each passing file you edited or derived as tuning notes (section
    "Header notes"); a not-built file keeps its header plus the `# NOT BUILT:` line (stop
    rules). Leave an unpacked file you did not edit as it is. Change nothing below the header.
16. Return one row per slot: `cell`, `slot`, `status` (`pass`, `not_built` with its `reason`,
    or `not_reached` for slots after a not-built one), `rounds` (measures after the first;
    step 6-7 edits are not rounds), `fire`, `outcome`, `acceptance`, `leaks` (>= 0.10) and
    `report`, every number from that slot's last report.

**C. Catalog (main agent)**

17. In `notes.md`: for each `not_built` row, replace `<!-- BLOCK <CODE> <CELL> -->` with
    `<!-- NOT BUILT <CODE> <CELL>: <reason>; last report <report> -->`. Then write the prose
    (section "Prose").
18. `assemble CODE` with `write` false (`--no-write`). On an error do its `next` and repeat,
    except "holds committed blocks that assembling would drop" (an already built cell
    failed): stop and report. When every cell is NOT BUILT, its `next` sends you to step 22.
    Pass `drop` only when the owner asked to remove that cell.
19. `assemble CODE`. It writes the catalog file the definition names.
20. `build CODE`. It reads only `benchmark/scenarios/`; if it says the code is unknown, the
    definition is not there yet: stop and report.
21. `check CODE`. For a row that is not `ok`, `measure` the file its `next` names and run the
    repair loop (the rounds count toward that slot's limit), then repeat steps 19-21; a P5 or
    P8 move sends you to P1. If `measure` passes that file, do not edit: report both results
    as a question for the owner (check: 50 draws on its own seed; measure: 80 x 3).
22. Report a table, one row per cell and slot:

    | cell | slot | status | rounds | fire | outcome | acceptance | leaks >= 10% | report |
    | --- | --- | --- | --- | --- | --- | --- | --- | --- |
    | WS | P1 | pass | 2 | 0.9 | 0.9 | 0.923 | shortfall_risk 1.0 (listed) | EX/reports/WS_P1.json |

    Then `build` (built, failed, skipped), the `check` verdicts, each not-built cell and its
    reason, each "rides along in N% of draws" warning (the owner's ride-along run labels it),
    and a question for the owner for: a P2 `outcome_rate` over 0.90 while P2's outcome is
    marked marginal; a passing leak of 0.30 or more that a label lists; a P1 warning that a
    generic fix halves over 90% of hits; `check` and `measure` disagreeing.

## The repair loop

One round is one edit, then one `measure` of the same file:

1. `status` is `pass`: the slot is done.
2. Read `failed[0]` and `next_moves[0]` (the moves follow the order of `failed`).
3. Make the edit `next_moves[0]` names, as the table below turns it into an edit. Take its
   first option (the text before "; or" or ", or"). Take the option after "or" only when you
   took the first one for the same check last round and `measure` lists that check under
   `stalled` (it closed less than a fifth of the gap to its bound).
4. Add one header line: `# Round <n> (<slot>): <check> <value> vs <bound>: <what you changed>.`
5. `measure` the file again.

| The move says | You edit |
| --- | --- |
| `set <h> to <A-B> (now <C-D>)` (`<A to B>` when a bound is negative: `-0.26 to -0.1`); `set <h> to the near-miss band <A-B>` | helper `<h>`: `{uniform: [A, B]}`, `{uniform_int: [A, B]}` if it draws whole numbers, `{fixed: A}` for one number; keep its comment |
| `draw <name> from <A-B> (now <C-D>)` | helper or field `<name>` the same way |
| `..., and add the header line "<line>"` (`# Narrowing, stated: ...`, `# Widening, stated: ...`) | that edit, plus `<line>` in the header, exactly as quoted |
| `add the constraint <expr>`; `fail the <gate> gate: hold <expr>` | append `- "<expr>"` under `constraints`, exactly as written |
| `add <CODE>'s isolation as constraints: "<c>"; "<c2>"`; `add the constraints "<c>"; ...` | append each quoted expression |
| `delete the constraint "<c>"`; `"<c>" rejects N% ...: delete it` (or `delete the constraint`) | delete constraint `<c>` |
| `raise its age by 4 years (to birth_year + <N>) or delete it`; `raise its age from <old> to <N> ...`; `lower its age from <old> to <N> in "<c>"` | in that selector, `birth_year + <old>` becomes `birth_year + <N>` |
| `lower <expr> by about <X> (p50 now <Y>)` (or `raise`) | shift both bounds of the key helper (`key_helper`, else the `KEY DIAL:` line's) by X that way |
| `set <h> to its range in <file>`; `copy the helper on the KEY DIAL line of <file> ...` | copy that helper's leaf from `<file>` |
| `fix <field> at <v>` | `<field>: {fixed: <v>}` |
| `derive <CODE> <CELL> <slot> with overwrite` | call `derive` with `overwrite` (it rewrites the file from P1; add your round lines again); if it errors, do its `next` |
| `measure <CODE>/<CELL>_P1.yaml as P1 instead` (a P8 move) | measure that P1 and repair it there; `build` remakes P8 |
| `draws cannot be evaluated (<msg>)`; `cannot be sampled (<why>)` | fix the leaf or expression the message names |
| `stop rule 3, report ... to the owner`; a level still outside after 2 rounds | a definition change: stop rule 3 |

Never add back a guard you deleted in step 7 (EX's `bridge_years() <= 1`): it rejects every
draw; take the move's other option, else stop rule 3. `sample <file>` shows why draws miss
(each draw's key dial, causes, outcome, fix ratio); it judges nothing.

**Stop rules.** Stop a slot, and the cell's later slots, when:

1. 8 rounds (8 measures after the first) have not reached `pass`;
2. the same check failed 3 rounds in a row and both options of its move were tried;
3. the only move left changes the definition (a secondary to list, a line, a target, a fix, a
   level) or contradicts a cause;
4. `acceptance` stays under 0.05 after 2 rounds of its moves.

Then add `# NOT BUILT: <reason>` (the check, its last value and bound, what you tried) to that
candidate's header and keep the files. Its row is `not_built`, later slots `not_reached`. The
main agent writes the `notes.md` marker (step 17); `build` then skips the cell (P1, P2 and P3
must all pass).

## Editing a candidate

A candidate is a complete `record_params` file: header comments, then `permutation`, `claim`,
`persona`, `as_of`, `record_version`, `helpers`, `fields` (all 30) and `constraints`.

- Change only helper ranges and constraints, plus the header, and a field only when a move
  names it. A helper leaf is `{uniform: [a, b]}`, `{uniform_int: [a, b]}`, `{fixed: v}` or
  `{choice: [..], weights: [..]}`; bounds are numbers, never expressions.
- Keep all 30 fields and their expressions: they are the household construction.
- Never change `claim`, `persona`, `as_of`, `record_version` or `state`, or `permutation`
  except in a copy of P1 you make by hand (steps 10, 12, 14). Never write `{missing: true}`.
- Keep a line's trailing comment; update a range it quotes. Narrowing the household is
  allowed when stated (`# Narrowing, stated: <range> because <reason>.`); widening past the
  cell's range needs `# Widening, stated: ...` and a sentence in the prose.

## Header notes

The comments above `permutation:` become the catalog block's notes. In step 15 replace
everything above `permutation:` but the round lines (plan's lines and the `# Dials:` table
under them) with:

```
# EX-1-WS  early_exit, working single, P1 textbook.
# Household: <what the cell draws, in words, with its ranges>.
# Key dial: _dial_ret_age 57-59 (retirement_age() under 62).
# Selector: none (or the selector and why measure asked for it).
# Isolation: <guards kept; guards deleted and why>.
# Measured (measure, mccheck_lite 1, 80 draws x 3 seeds): fire 0.9, acceptance 0.923,
# twin outcome 0.067 (or: twin n/a, <its reason>).
# Leaks: shortfall_risk 1.0 (listed). Rides along: tax_torpedo 0.329.
# Limitation: a 5% spending cut also halves 0.319 of hits (alternatives).
# Round 1 (P1): fire_rate 0.571 vs min 0.8: set _dial_ret_age to 57-59 (was 59-61).
```

Copy numbers from the file's latest report, with tool and engine. Keep the round lines. The
twin and Limitation parts are P1's (`measure` reports `twin` and `alternatives` on P1 only).
P2 and P3 headers start with `derive`'s lines; keep them and add a Measured line (without the
twin), a Leaks line and the round lines below them.

## Delegating

Start one `cell-tuner` per cell, in parallel, with: the code, the cell, the workspace, the
slots (P1, P2, P3, plus P7 on a composite's cell), "follow steps 6-16 and the repair loop of
scenario-spec-builder; return step 16's rows". A tuner edits only its cell's files, never
`notes.md` or the definition. Wait for all rows, then do steps 17-22. Without `assemble` and
`build` among your tools (a tune-only run), stop after step 16 and report.

## Prose

Replace `notes.md`'s `<!-- prose: ... -->` placeholder with short paragraphs (construction,
key dial per slot, selectors, isolation, rides along, P5, P8, limitations), as the LS to UE
sections of `retirement-scenario-synth/references/shortfall.md` do. Only facts a tool
reported, each rate with its source and scope: "(measure, WS P1, 80 draws x 3 seeds,
mccheck_lite 1)". A label claims the cause is over its line and its fix halves the shortfall,
not that it is the only fix: state the P1 `alternatives` share, any narrowing or widening and
each not-built cell. Keep the headings and markers; write no YAML; leave other sections alone.

## Never do

- Never edit built specs, labels, `manifest.csv`, `ride_alongs.yaml` or the catalog files in
  `references/` by hand, and never write P5 or P8 files, `{missing: true}` or a state flip.
- Never change a definition to make a cell pass, or widen a cell's ranges silently.
- Never claim a rate, a pass or a cause the tools did not report, and never measure with fewer
  than the default draws.

References: `references/definition.md` (fields, expressions, isolation, key dial and helper),
`references/tuning.md` (reading a report, symptoms, lessons), `references/metrics.md` (metrics,
levels, other engines), `references/procedure-checklist.md` (steps to tick), `examples/`.
