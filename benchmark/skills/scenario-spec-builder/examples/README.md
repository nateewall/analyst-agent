# Worked example: EX, both cells

`EX.yaml` is a **made-up** scenario, "early exit": a household that stops work before 62 on
savings sized for a normal retirement age, runs short on the median path, and is fixed by
working to 65. It exists only to show the definition format and the skill's loop on a small
case. It is not a benchmark claim and never goes in this repository's `benchmark/scenarios/`.

Below is SKILL.md followed literally, step by step, with the CLI, on both cells (default
engine `mccheck_lite 1`, 80 draws x 3 seeds, so the same files measure the same). Every number
is copied from a tool result. **If you are trying the skill to see whether it works, run it
before you read "The run"**: the sections below hold the tools' answers, so a run that has read
them first is not an independent test.

## Try it yourself (scratch folders only)

```bash
SCR=$(mktemp -d); mkdir -p "$SCR/scenarios" "$SCR/work"
cp benchmark/scenarios/*.yaml benchmark/skills/scenario-spec-builder/examples/EX.yaml "$SCR/scenarios/"
export SCENARIO_KIT_SCENARIOS="$SCR/scenarios" SCENARIO_KIT_WORK="$SCR/work"
python3 -B -m benchmark.scenario_kit lint_definition EX
python3 -B -m benchmark.scenario_kit plan EX
python3 -B -m benchmark.scenario_kit autotune EX WS
```

Stop at `assemble EX --no-write` in the repository: `assemble` would write
`references/early_exit.md` into the synth skill, and `build` and `check` read only
`benchmark/scenarios/`. To run steps 11-13, copy the repository (without `.git`, `.venv` and
`benchmark/work`) into `$SCR/repo`, put `EX.yaml` in its `benchmark/scenarios/`, `cd` there and
run the same commands with `SCENARIO_KIT_WORK="$SCR/work"` (and `SCENARIO_KIT_SCENARIOS`
unset): `build` then reads EX from its definition, with no Python edit.

## The run

**Steps 2-4.** `lint_definition EX`: ok, one warning ("scripts/check_output.py does not list
EX; it accepts EX as early_exit from this definition file ..."). `plan EX`: cells WS (P1, P2,
P3, P5, P8) and WM (P1, P2, P3, P8); it wrote `EX/WS_P1.yaml`, `EX/WM_P1.yaml` and
`EX/notes.md`; its `next`: `autotune EX WS, then autotune EX WM (SKILL step 5, one call per
cell): in each new P1 it sets _dial_ret_age so retirement_age() sits below 62 ...`.

**Step 5, WS.** `autotune EX WS` (19 seconds) did, as its log `EX/reports/WS_autotune.json`
records:

| What | Edit | Report after |
| --- | --- | --- |
| key dial to its bad side (`plan`'s `step6_edits`) | `_dial_ret_age: {uniform_int: [58, 61]}  # EX key dial (line 62)`; added the cause `retirement_age() < 62` | |
| `sample` | acceptance 0.0, `rejected_by` `bridge_years() <= 1` 1.0: its `next` deletes that guard of `_dial_ret_age` (retiring before 62 and claiming at 66+ is a bridge of 4+ years) | `sample` again: acceptance 1.0, `next` measure |
| P1, round 1 | fail `fire_rate 0.667 < 0.8; 100% of misses last to planning_year: set _dial_ret_age to 55-58 (now 58-61), so retirement_age() sits below 62; or add the constraint median_depletion_year() <= birth_year + 86`: the first option, `{uniform_int: [55, 58]}` | **pass**: fire 0.988, outcome 0.988, acceptance 0.923; twin outcome 0.067; `alternatives` `spend_cut_5pct` 0.135 |
| P2 | `derive EX WS P2`: `{fixed: 60}`, one whole year deeper than next to the line (quick fire estimate 0.287 at 61, 0.575 at 60); kept `retirement_age() >= 55` (UE's isolation) | **pass**, round 0: fire 0.617, outcome 0.617, acceptance 0.889 |
| P3 | `derive EX WS P3`: `{uniform_int: [62, 63]}`, `retirement_age() < 62` became `retirement_age() >= 62` | **pass**, round 0: fire 0.0, outcome 0.067, acceptance 0.923; `shortfall_risk` 0.692 (allowed through P1's secondary; P3's label does not list it, and its Leaks line says so) |

The result (`seconds` left out):

```json
{"ok": true, "code": "EX", "cell": "WS", "engine": "mccheck_lite 1",
 "rows": [
  {"cell": "WS", "slot": "P1", "status": "pass", "rounds": 1, "fire": 0.988, "outcome": 0.988,
   "acceptance": 0.923, "leaks": {"shortfall_risk": 1.0}, "rides_along": {"tax_torpedo": 0.304},
   "report": "EX/reports/WS_P1.json"},
  {"cell": "WS", "slot": "P2", "status": "pass", "rounds": 0, "fire": 0.617, "outcome": 0.617,
   "acceptance": 0.889, "leaks": {"shortfall_risk": 0.996, "income_floor_gap": 0.225},
   "rides_along": {"tax_torpedo": 0.229, "bracket_usage": 0.138}, "report": "EX/reports/WS_P2.json"},
  {"cell": "WS", "slot": "P3", "status": "pass", "rounds": 0, "fire": 0.0, "outcome": 0.067,
   "acceptance": 0.923, "leaks": {"shortfall_risk": 0.692, "income_floor_gap": 0.275},
   "rides_along": {"tax_torpedo": 0.208}, "report": "EX/reports/WS_P3.json"}],
 "prose": ["EX/WS_P1.yaml: the Household line (TODO prose)"],
 "log": "EX/reports/WS_autotune.json",
 "next": "write the header lines prose names in words (SKILL step 8); then autotune the next cell; once every cell has its rows, write notes.md (SKILL step 9)"}
```

**Step 5, WM.** `autotune EX WM` (23 seconds): the same path. Round 1 on P1 (`fire_rate 0.508
vs min 0.8`, `_dial_ret_age` 58-61 to 55-58) passed at fire 0.946; `derive` put P2 at 59 (fire
0.696) and P3 at 62-63 (fire 0.0, outcome 0.025), both passing at round 0.

**Steps 6-7.** Every row is `pass`: no hand repair, no question for the owner. Two calls tuned
both cells; a second `autotune EX WM` on the tuned files measures them, applies nothing and
leaves every file as it is.

**Step 8.** autotune wrote the P1 header notes from the reports; the Household line was the
agent's (here it replaced `# Household: TODO prose: what the WS cell draws, in words, with its
ranges.`):

```yaml
# EX-1-WS  early_exit, working single, P1 textbook.
# Household: the WS template: single, 30-50 in 2026, salary 60k-150k, saving 16.5-20% of pay,
# balance 0.85-1.0 of the age multiple, spending 0.64-0.74 of salary; claims at 66-70.
# Key dial: _dial_ret_age 55-58 (retirement_age() under 62).
# Selector: none.
# Isolation: the WS template's other guards kept; "bridge_years() <= 1" (guard _dial_ret_age)
#   deleted after sample: it rejected 100% of draws (sample).
# Measured (measure, mccheck_lite 1, 80 draws x 3 seeds): fire 0.988, outcome 0.988, acceptance
#   0.923, twin outcome 0.067.
# Leaks: shortfall_risk 1 (listed). Rides along: tax_torpedo 0.304.
# Limitation: a 5% spending cut also halves 0.135 of hits (alternatives).
# Round 1 (P1): fire_rate 0.667 vs min 0.8: set _dial_ret_age to 55-58 (was 58-61).
```

autotune wraps its lines at 96 columns; `#   ` continues one. P2 and P3 keep `derive`'s lines
and got a Measured and a Leaks line (P3's: `# Leaks: shortfall_risk 0.692 (P1 lists it; not on
this slot's label), income_floor_gap 0.275.`, wrapped). Before this step,
`assemble EX --no-write` refused: "EX/WS_P1.yaml, EX/WM_P1.yaml still hold a header line marked
TODO prose, which would go into the catalog as it is".

**Step 9.** No cell is NOT BUILT. Part of the prose; each rate names its slot, cell and tool:

```markdown
**P2 and P3.** P2 fixes the last working age at 60 (WS) and 59 (WM): 0.617 and 0.696 of draws
fire, and the same shares run short, so the borderline part is the outcome. P3 draws 62 to 63:
nothing fires, and 0.067 (WS) and 0.025 (WM) run short. `shortfall_risk` still fires in 0.692
of WS P3 draws and 0.554 of WM P3 draws; the P3 labels list it neither present nor absent
(measure, P2 and P3, 80 draws x 3 seeds, mccheck_lite 1).

**What the label claims.** The household stops work before 62 and working to 65 halves the
median-path shortfall. It does not claim that working longer is the only fix: a 5% spending cut
also halves 0.135 of the WS P1 hits and 0.225 of the WM P1 hits (measure, alternatives).
```

**Step 10.** `assemble EX --no-write`: ok, status `new`, `blocks_changed` `["EX WM", "EX WS"]`,
nothing written.

**Steps 11-13, in the scratch repository copy.** `assemble EX`: written. `build EX`: 9 specs,
EX-1, 2, 3, 5 and 8-WS and EX-1, 2, 3 and 8-WM, all `pass`. No other spec changed, and
`manifest.csv` only gained the nine EX rows. `check EX` (50 draws): all 9 ok, "done: the specs
pass the light checker": EX-1-WS fires 1.0, EX-2-WS marginal fires 38%, EX-3-WS 0% (unexpected
`shortfall_risk` 76%), EX-5-WS 1.0, EX-8-WS needs_data 1.0 (hidden household fires 94%), EX-1-WM
0.98, EX-2-WM marginal fires 82%, EX-3-WM 0% (`shortfall_risk` 48%), EX-8-WM needs_data 1.0.

**Step 14.**

| cell | slot | status | rounds | fire | outcome | acceptance | leaks >= 10% | report |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WS | P1 | pass | 1 | 0.988 | 0.988 | 0.923 | shortfall_risk 1.0 (listed) | EX/reports/WS_P1.json |
| WS | P2 | pass | 0 | 0.617 | 0.617 | 0.889 | shortfall_risk 0.996, income_floor_gap 0.225 | EX/reports/WS_P2.json |
| WS | P3 | pass | 0 | 0.0 | 0.067 | 0.923 | shortfall_risk 0.692, income_floor_gap 0.275 | EX/reports/WS_P3.json |
| WM | P1 | pass | 1 | 0.946 | 0.946 | 0.98 | shortfall_risk 1.0 (listed) | EX/reports/WM_P1.json |
| WM | P2 | pass | 0 | 0.696 | 0.696 | 0.988 | shortfall_risk 0.988, income_valley 0.129 | EX/reports/WM_P2.json |
| WM | P3 | pass | 0 | 0.0 | 0.025 | 0.98 | shortfall_risk 0.554, income_floor_gap 0.146 | EX/reports/WM_P3.json |

Then the build and check results above, and the questions for the owner step 14 lists (here:
the listed `shortfall_risk` leaks of 0.30 or more).

## The existing-scenario path (LB WS)

With the real definitions: `plan LB` says the catalog already holds LB, `next` `unpack LB`;
`unpack LB` wrote the 12 LB candidates and `notes.md`. `autotune LB WS` (10 seconds) found
nothing to do: no step 6 (the files are not `plan`'s), no `derive` (every file exists), every
slot passing at its first measure, and no file changed:

| slot | status | rounds | fire | outcome | acceptance | leaks >= 10% |
| --- | --- | --- | --- | --- | --- | --- |
| P1 | pass | 0 | 0.963 | 0.963 | 0.212 | shortfall_risk 1.0, income_floor_gap 0.183 |
| P2 | pass | 0 | 0.483 | 0.483 | 0.209 | shortfall_risk 1.0, income_floor_gap 0.246 |
| P3 | pass | 0 | 0.0 | 0.0 | 0.682 | shortfall_risk 0.417 |

`assemble LB --no-write`: status `unchanged`, no block changed.

## A repair on a committed cell (ES PS-H P2)

`autotune ES PS-H --slots P2` on an unpacked copy measured the committed ES-2-PS-H failing on
one leak and fixed it in one round:

```
# Round 1 (P2): leak:income_floor_gap 0.304 at or over max 0.3: set annuity_ok to false (was
#   {choice: [true, false]}).
```

The row: `pass`, rounds 1, fire 0.771, outcome 0.812, acceptance 0.828, `income_floor_gap`
0.208. Its `prose` names the file: the line comment on `annuity_ok` ("equal odds ... keeps
income_floor_gap under 30% in P2") was written before the round and now needs the agent's words
(step 8).

## A cell that stops (stop rule 3)

With EX's `shortfall_risk` secondary taken out of a scratch copy of the definition, `autotune EX
WS` passes the fire check in round 1 and then stops on the leak, whose only move is a definition
change:

```json
{"cell": "WS", "slot": "P1", "status": "not_built", "rounds": 1, "fire": 0.988,
 "outcome": 0.988, "acceptance": 0.923, "leaks": {"shortfall_risk": 1.0},
 "rides_along": {"tax_torpedo": 0.304}, "report": "EX/reports/WS_P1.json", "rule": 3,
 "reason": "stop rule 3: shortfall_risk fires 100% (max 30%): the catalog keeps shortfall_risk quiet only as a label secondary: stop rule 3, report shortfall_risk 100% to the owner"}
```

P2 and P3 are `not_reached` ("P1 is not built"); the P1 header ends with `# NOT BUILT:` and
that reason (wrapped), and `next` says to report it to the owner and mark `EX WS` NOT BUILT in
`notes.md` (steps 7 and 9). A second `autotune EX WS` returns the same row and edits nothing;
the log keeps the first call under `earlier`.
