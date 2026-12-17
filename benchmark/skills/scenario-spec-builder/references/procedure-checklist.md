# Procedure checklist

The steps of `SKILL.md`, one line each, to copy into a working note and tick. SKILL.md has the
details; when the two differ, SKILL.md is right.

## A. Set up

- [ ] 1. Read `benchmark/scenarios/<CODE>.yaml` (none: draft `<CODE>/definition.yaml` in the workspace, lint that path, stop for the owner; the example `EX.yaml` never goes there: scratch folders and `SCENARIO_KIT_SCENARIOS`)
- [ ] 2. `lint_definition CODE`; errors in lines, causes, fixes, targets or labels: stop and ask
- [ ] 3. `plan CODE` (its `next` says `unpack CODE`: `unpack CODE`)
- [ ] 4. Note the cells and slots; P5 and P8 come from `build`; a cell in `out_of_reach` is not tuned (rows `not_built` with its reason)

## B. Tune, one call per cell

| Cell | 5. `autotune CODE CELL` | 6. rows: P1 / P2 / P3 / P7 status (rounds) | 7. not_built: hand repair + `--slots`, or owner | 8. `prose` items done |
| --- | --- | --- | --- | --- |
| ____ | [ ] | __ / __ / __ / __ | [ ] | [ ] |
| ____ | [ ] | __ / __ / __ / __ | [ ] | [ ] |

- A row's `reason` starting with `hand repair`: one edit by `references/tuning.md` ("Hand repair"), then `autotune CODE CELL --slots <that slot and later>`.
- A reason starting with `stop rule 1` to `4`: no more tuning (a later call returns the same row); a question for the owner and the NOT BUILT marker (step 9).
- A reason starting with `the engine`: the engine's fault, not the candidate's; report it.
- `prose` items: `TODO prose` lines, derive's lines or comments that predate the round lines, and each widening (a sentence in step 9's prose).

## C. Catalog

- [ ] 9. `notes.md`: each `not_built` row's marker becomes `<!-- NOT BUILT <CODE> <CELL>: <reason>; last report <report> -->`; then the prose (measured facts only, each rate with its tool, slot, cell, engine; P5 and P8 from the definition's `slots`, no rate)
- [ ] 10. `assemble CODE --no-write` until ok ("would drop" a committed block: stop and report; `drop` only on the owner's word)
- [ ] 11. `assemble CODE`
- [ ] 12. `build CODE` (reads `benchmark/scenarios/` only; a new code needs no Python edit)
- [ ] 13. `check CODE`; a spec that is not ok: `autotune CODE CELL --slots <its slot>` (P5, P8: P1), then 11-13; autotune passes it with no new round: report both to the owner ("unexpected" notes never fail a spec)
- [ ] 14. Report table, build and check results, not-built cells, rides-along warnings, questions for the owner

## Never

- [ ] No hand edits to built specs, labels, `manifest.csv`, `ride_alongs.yaml` or catalog files
- [ ] No change to the definition to pass a cell
- [ ] No tuning by hand past a stop rule; no edit of autotune's files beyond steps 7 and 8
- [ ] No silent widening; no P5 or P8 files; no `{missing: true}`; no fewer draws
- [ ] No rate, pass or cause the tools did not report
