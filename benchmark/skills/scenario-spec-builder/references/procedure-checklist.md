# Procedure checklist

The steps of `SKILL.md`, one line each, to copy into a working note and tick. SKILL.md has the
details; when the two differ, SKILL.md is right.

## A. Set up (main agent)

- [ ] 1. Read `benchmark/scenarios/<CODE>.yaml` (none: draft `<CODE>/definition.yaml` in the workspace, lint that path, stop for the owner)
- [ ] 2. `lint_definition CODE`; errors in lines, causes, fixes, targets or labels: stop and ask
- [ ] 3. `plan CODE` (its `next` says `unpack CODE`: `unpack CODE`)
- [ ] 4. Note the cells and slots; P5 and P8 come from `build`; a cell in `out_of_reach` is not tuned (rows `not_built` with its reason)
- [ ] 5. One `cell-tuner` per cell, or steps 6-16 per cell yourself

## B. One cell (cell-tuner), cell: ____

| Step | P1 | P2 | P3 | P7 (composite only) |
| --- | --- | --- | --- | --- |
| key dial to its bad side, causes as constraints (6; skip when unpacked) | [ ] | derive unless the file exists (10) [ ] | derive unless the file exists (12) [ ] | copy P1 unless the file exists (14) [ ] |
| `sample`, delete only the moved helper's rejecting guard (7) | [ ] | | | |
| `measure` (8, 11, 13, 14) | [ ] | [ ] | [ ] | [ ] |
| repair rounds used (max 8; measures after the first) | __ | __ | __ | __ |
| status: pass / not_built / not_reached | __ | __ | __ | __ |
| header rewritten as tuning notes, if you edited or derived it (15) | [ ] | [ ] | [ ] | [ ] |

- [ ] 16. Rows returned: cell, slot, status, rounds, fire, outcome, acceptance, leaks >= 10%, report (and a reason when not_built)

Each repair round: read `failed[0]` and `next_moves[0]` -> one edit from the move table (first
option, unless you took it last round and the value did not move) -> one `# Round <n> (<slot>):
...` header line -> `measure`.

Stop the slot when: 8 rounds without a pass; the same check failed 3 rounds with both options
tried; only a definition change is left; acceptance under 0.05 after 2 rounds of its moves.
Then `# NOT BUILT: <reason>` in that candidate's header, files kept, row `not_built`.

## C. Catalog (main agent)

- [ ] 17. `notes.md`: each `not_built` row's marker becomes `<!-- NOT BUILT <CODE> <CELL>: <reason>; last report <report> -->`; then the prose (measured facts only, each rate with its tool, slot, cell, engine)
- [ ] 18. `assemble CODE --no-write` until ok ("would drop" a committed block: stop and report; `drop` only on the owner's word)
- [ ] 19. `assemble CODE`
- [ ] 20. `build CODE` (reads `benchmark/scenarios/` only; a new code needs no Python edit)
- [ ] 21. `check CODE`; repair a spec that is not ok through the file its `next` names, then 19-21; `measure` passes it: report both to the owner
- [ ] 22. Report table, build and check results, not-built cells, rides-along warnings, questions for the owner

## Never

- [ ] No hand edits to built specs, labels, `manifest.csv`, `ride_alongs.yaml` or catalog files
- [ ] No change to the definition to pass a cell
- [ ] No silent widening; no P5 or P8 files; no `{missing: true}`; no fewer draws
- [ ] No rate, pass or cause the tools did not report
