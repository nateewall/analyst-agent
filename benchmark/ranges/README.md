# Benchmark range specs

85 range specs for the 30-field benchmark record, one per expressible claim and permutation slot. At 3 draws per spec that is 255 sampled records before mccheck accepts or rejects any.

| Slot | Specs | Label |
| --- | --- | --- |
| P1 | 12 | textbook; present, clear; accepted |
| P2 | 12 | marginal; present, marginal; marginal |
| P3 | 12 | near miss; absent; accepted |
| P4 | 12 | household flip; present (confirm with checker) |
| P5 | 12 | high-tax state; present |
| P6 | 2 | blocked fix (RP and GI); next-best action |
| P7 | 11 | composite of two claims; both primary (none for BU) |
| P8 | 12 | data gap; needs_data |

P6 exists for IRA phase-out pressure (`backdoor_roth_available: false`) and the guaranteed income floor gap (`annuity_ok: false`). The record has no field that could block the fix for the other 10 claims. Tax bracket usage has no P7: every partner either needs a large pre-tax balance, which keeps its fix from paying, or is a working household.

## Files

- `specs/<ID>.md`: the skill's three YAML blocks (assumptions, record_params, label), as `retirement-scenario-synth` outputs them.
- `specs/<ID>_record_params.yaml` and `specs/<ID>_label.yaml`: the same blocks as separate files for the sampler and mccheck.
- `ride_alongs.yaml`: side claims the light checker saw fire in 70%+ of a spec's draws. `build.py` adds them to that spec's label as secondary, with a note to confirm with mccheck.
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
- `benchmark/mccheck_lite/` has drawn 50 records from every spec and screened them; see its `results/report.md`. Some windows are narrow on purpose (SR-2, SR-3, RM-2, RP-4 and most GI specs), so the sampler redraws often there.
- Whether each claim actually fires is mccheck's call. Expect its first batch to retune some ranges.
