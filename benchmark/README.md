# Benchmark

Synthetic benchmark inputs for the mccheck Monte Carlo checker (Build Playbook Parts 3 and 4). Each example is a 29-field benchmark record, defined on the Benchmark record tab of Part 3.

| Path | What it holds |
| --- | --- |
| `skills/retirement-scenario-synth/` | The skill that turns a claim, a persona and a permutation slot (P1 to P8) into sampling ranges for the record and a hidden label |
| `skills/retirement-scenario-synth/references/` | The catalog: one section per claim in `claims.md`, and one P7 composite per claim in `composites.md` |
| `skills/retirement-scenario-synth/scripts/check_output.py` | Structure checks for a skill output: all 29 fields, the range language, references and the label rules for each slot |
| `skills/retirement-scenario-synth/evals/` | Test prompts and graders for the skill |
| `ranges/specs/` | 78 range specs, each as the skill's three YAML blocks plus separate `record_params` and `label` files |
| `ranges/manifest.csv` | One row per spec: claim, slot, primary claims, expected verdict, difficulty |
| `ranges/build.py` | Rebuilds every spec from the catalog and validates each one |
| `mccheck_lite/` | A rough first checker: draws records from each spec, projects them at median returns, runs rough signature tests and writes `results/report.md` |

The 78 specs cover the 11 claims in slots P1 to P5, P7 and P8, plus P6 for IRA phase-out pressure. At three draws per spec they give 234 sampled records before mccheck accepts or rejects any.

Rebuild after changing the catalog:

```bash
python3 benchmark/ranges/build.py
```

Check one skill output by hand:

```bash
python3 benchmark/skills/retirement-scenario-synth/scripts/check_output.py OUTPUT.md
```

Every spec passes the structure checks, and `mccheck_lite` has drawn and screened 25 records from each one (`mccheck_lite/results/report.md`). Whether each claim enters the benchmark set is still mccheck's call.
