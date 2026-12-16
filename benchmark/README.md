# Benchmark

Synthetic benchmark inputs for the mccheck Monte Carlo checker (Build Playbook Parts 3 and 4). Each example is a 30-field benchmark record, defined on the Benchmark record tab of Part 3.

| Path | What it holds |
| --- | --- |
| `skills/retirement-scenario-synth/` | The skill that turns a claim, a persona and a permutation slot (P1 to P8) into sampling ranges for the record and a hidden label |
| `skills/retirement-scenario-synth/references/` | The catalog: one section per claim in `claims.md`, one P7 composite per claim in `composites.md`, and the five shortfall drivers, cell by cell, in `shortfall.md` |
| `skills/retirement-scenario-synth/scripts/check_output.py` | Structure checks for a skill output: all 30 fields, the range language, references and the label rules for each slot |
| `skills/retirement-scenario-synth/evals/` | Test prompts and graders for the skill |
| `ranges/specs/` | 165 range specs, each as the skill's three YAML blocks plus separate `record_params` and `label` files |
| `ranges/manifest.csv` | One row per spec: claim, slot, primary claims, expected verdict, difficulty |
| `ranges/build.py` | Rebuilds every spec from the catalog and validates each one |
| `ranges/ride_alongs.yaml` | Side claims `mccheck_lite` saw fire in 70%+ of a spec's draws; `build.py` adds them to the labels as secondary |
| `mccheck_lite/` | A rough first checker: draws records from each spec, projects them at median returns, runs rough signature tests and writes `results/report.md` |

The 165 specs cover the 17 claims. The first 12 have slots P1 to P5 and P8, P7 for every claim except tax bracket usage (no coherent partner), and P6 for IRA phase-out pressure and the guaranteed income floor gap: 85 specs. The five shortfall drivers (low savings rate, elevated spending, low balance, underfunded Social Security bridge, underfunded early retirement) come in 18 household cells of working and pre-retiree households, single and married. Each cell has P1, P2, P3 and P8, each claim has one P5, and there are three P7 composites: 80 specs. At three draws per spec they give 495 sampled records before mccheck accepts or rejects any.

Rebuild after changing the catalog:

```bash
python3 benchmark/ranges/build.py
```

Check one skill output by hand:

```bash
python3 benchmark/skills/retirement-scenario-synth/scripts/check_output.py OUTPUT.md
```

Every spec passes the structure checks, and `mccheck_lite` has drawn and screened 50 records from each one (`mccheck_lite/results/report.md`). Whether each claim enters the benchmark set is still mccheck's call.
