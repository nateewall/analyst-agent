# Benchmark range specs

78 range specs for the 29-field benchmark record, one per expressible claim and permutation slot. At 3 draws per spec that is 234 sampled records before mccheck accepts or rejects any.

| Slot | Specs | Label |
| --- | --- | --- |
| P1 | 11 | textbook; present, clear; accepted |
| P2 | 11 | marginal; present, marginal; marginal |
| P3 | 11 | near miss; absent; accepted |
| P4 | 11 | household flip; present (confirm with checker) |
| P5 | 11 | high-tax state; present |
| P6 | 1 | blocked fix (RP only); next-best action |
| P7 | 11 | composite of two claims; both primary |
| P8 | 11 | data gap; needs_data |

P6 exists only for IRA phase-out pressure (`backdoor_roth_available: false`). The record has no field that could block the fix for the other 10 claims.

## Files

- `specs/<ID>.md`: the skill's three YAML blocks (assumptions, record_params, label), as `retirement-scenario-synth` outputs them.
- `specs/<ID>_record_params.yaml` and `specs/<ID>_label.yaml`: the same blocks as separate files for the sampler and mccheck.
- `manifest.csv`: one row per spec with its claim, slot, primary claims, expected verdict, difficulty and constraint count.
- `build.py`: rebuilds every spec from the skill's `references/claims.md` and `references/composites.md`, then runs the skill's `scripts/check_output.py` on each.

## Rebuild

From the repository root:

```bash
python3 benchmark/ranges/build.py
```

It reads `benchmark/skills/retirement-scenario-synth/` and rewrites `benchmark/ranges/specs/` and `manifest.csv`.

## What has and has not been checked

- Every spec passes `check_output.py`: all 29 fields, valid ranges and references, no reference cycles, and the label rules for its slot.
- The constraints call screen functions (`funded_ratio()`, `est_taxable_income()` and others) that the sampler must implement as SKILL.md defines them. Nothing here has drawn a record yet, so redraw rates are unknown; some windows are narrow on purpose (CU-7, CC-7, RP-4).
- Whether each claim actually fires is mccheck's call. Expect its first batch to retune some ranges.
