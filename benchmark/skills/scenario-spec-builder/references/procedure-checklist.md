# Procedure checklist

The steps of `SKILL.md`, one line each, to copy into a working note and tick. SKILL.md has the
details; when the two differ, SKILL.md is right.

## A. Set up (main agent)

- [ ] 1. Read `benchmark/scenarios/<CODE>.yaml` (none: draft `<work>/<CODE>/definition.yaml`, lint it, stop)
- [ ] 2. `lint_definition CODE`; errors in lines, causes, fixes, targets or labels: stop and ask
- [ ] 3. `plan CODE` (catalog already holds it: `unpack CODE`)
- [ ] 4. Note the cells and slots; P5 and P8 come from `build`
- [ ] 5. One `cell-tuner` per cell, or steps 6-16 per cell yourself

## B. One cell (cell-tuner), cell: ____

| Step | P1 | P2 | P3 | P7 (composite only) |
| --- | --- | --- | --- | --- |
| key dial to its bad side, cause as constraints (6) | [ ] | derive (10) [ ] | derive (12) [ ] | partner dial (14) [ ] |
| `sample`, delete only the moved helper's rejecting guard (7) | [ ] | | | |
| `measure` (8, 11, 13, 14) | [ ] | [ ] | [ ] | [ ] |
| repair rounds used (max 8) | __ | __ | __ | __ |
| status: pass / not buildable | __ | __ | __ | __ |
| header rewritten as tuning notes (15) | [ ] | [ ] | [ ] | [ ] |

- [ ] 16. Rows returned: cell, slot, status, rounds, fire, outcome, acceptance, leaks >= 10%, report

Each repair round: read `failed[0]` and `next_moves[0]` -> one edit (first option, unless "by
about 0" or no progress last round) -> one `# Round <n> (<slot>): ...` header line -> `measure`.

Stop the cell when: 8 rounds without a pass; the same check failed 3 rounds with both options
tried; only a definition change is left; acceptance under 0.05 after 2 relax rounds. Then:
`<!-- NOT BUILT <CODE> <CELL>: <reason>; last report <file> -->` in `notes.md`,
`# NOT BUILT: <reason>` in the header, files kept.

## C. Catalog (main agent)

- [ ] 17. Prose in `notes.md`: measured facts only, each rate with its tool, slot, cell, engine
- [ ] 18. `assemble CODE --no-write` until ok
- [ ] 19. `assemble CODE`
- [ ] 20. `build CODE` (code unknown to `check_output.py`: stop, the owner adds it)
- [ ] 21. `check CODE`; repair any spec that is not ok through its P1, P2, P3 or P7 file, then 19-21
- [ ] 22. Report table, build and check results, not-buildable cells, questions for the owner

## Never

- [ ] No hand edits to built specs, labels, `manifest.csv` or catalog files
- [ ] No change to the definition's lines, causes, fixes, targets, levels or labels to pass a cell
- [ ] No silent widening; no P5 or P8 files; no `{missing: true}`; no fewer draws
- [ ] No rate, pass or cause the tools did not report
