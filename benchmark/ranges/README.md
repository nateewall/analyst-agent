# Benchmark range specs

165 range specs for the 30-field benchmark record. The first 12 claims have one spec per expressible permutation slot. The five shortfall drivers have one per household cell and slot (see `references/shortfall.md` in the skill). At 3 draws per spec that is 495 sampled records before mccheck accepts or rejects any.

| Slot | Specs | Label |
| --- | --- | --- |
| P1 | 30 | textbook; present, clear; accepted |
| P2 | 30 | marginal; present, marginal; marginal |
| P3 | 30 | near miss; absent; accepted |
| P4 | 12 | household flip; present (confirm with checker) |
| P5 | 17 | high-tax state; present |
| P6 | 2 | blocked fix (RP and GI); next-best action |
| P7 | 14 | composite of two claims; both primary (none for BU) |
| P8 | 30 | data gap; needs_data |

P6 exists for IRA phase-out pressure (`backdoor_roth_available: false`) and the guaranteed income floor gap (`annuity_ok: false`). The record has no field that could block the fix for the other claims. Tax bracket usage has no P7: every partner either needs a large pre-tax balance, which keeps its fix from paying, or is a working household.

The five shortfall drivers (LS, ES, LB, UB, UE) are built per household cell: WS working single, WM working couple, PS pre-retiree single, PM pre-retiree couple, and PS-H and PM-H for elevated health costs (ES only). Their spec ids carry the cell, as in `LS-1-WS` or `ES-2-PM-H`. Every cell has P1, P2, P3 and P8. Each claim has one P5 cell (WS, or PS for UB), and there are three P7 composites: LS-7-WS, ES-7-PS and UE-7-WS. They have no P4, because single and married are separate cells, and no P6, because no record field blocks their fixes.

## Files

- `specs/<ID>.md`: the skill's three YAML blocks (assumptions, record_params, label), as `retirement-scenario-synth` outputs them.
- `specs/<ID>_record_params.yaml` and `specs/<ID>_label.yaml`: the same blocks as separate files for the sampler and mccheck.
- `ride_alongs.yaml`: side claims the light checker saw fire in 70%+ of a spec's draws. `build.py` adds them to that spec's label as secondary, with a note to confirm with mccheck.
- `manifest.csv`: one row per spec with its claim, slot, primary claims, expected verdict, difficulty and constraint count.
- `build.py`: rebuilds every spec, then runs the skill's `scripts/check_output.py` on each. The first 12 claims come from the skill's `references/claims.md` and `references/composites.md`. The definition-driven scenarios come from their definitions in `benchmark/scenarios/<CODE>.yaml` (test id, P5 cell, P8 field, label secondaries) and from their cell and composite blocks in the other `references/*.md` files (`shortfall.md` for the five shortfall drivers). `--only CODE` rebuilds one code's specs and updates only its rows of `manifest.csv`.

## Rebuild

From the repository root:

```bash
python3 benchmark/ranges/build.py
```

It reads `benchmark/skills/retirement-scenario-synth/` and `benchmark/scenarios/`, and rewrites `benchmark/ranges/specs/` and `manifest.csv`. To rebuild one code only (other specs and manifest rows stay as they are):

```bash
python3 benchmark/ranges/build.py --only LB
```

## What has and has not been checked

- Every spec passes `check_output.py`: all 30 fields, valid ranges and references, no reference cycles, and the label rules for its slot.
- `benchmark/mccheck_lite/` has drawn 50 records from every spec and screened them; see its `results/report.md`. Some windows are narrow on purpose (SR-2, SR-3, RM-2, RP-4, most GI specs, and the shortfall drivers' depletion selectors), so the sampler redraws often there.
- Whether each claim actually fires is mccheck's call. Expect its first batch to retune some ranges.
