# Worked example: EX, one cell

`EX.yaml` is a **made-up** scenario, "early exit": a household that stops work before 62 on
savings sized for a normal retirement age, runs short on the median path, and is fixed by
working to 65. It exists only to show the definition format and the skill's loop on a small
case. It is not a benchmark claim and never goes in this repository's `benchmark/scenarios/`.

Below is SKILL.md followed literally, step by step, with the CLI, on the WS cell (default
engine `mccheck_lite 1`, 80 draws x 3 seeds, so the same file measures the same). Every number
is copied from a tool result.

## Try it yourself (scratch folders only)

```bash
SCR=$(mktemp -d); mkdir -p "$SCR/scenarios" "$SCR/work"
cp benchmark/scenarios/*.yaml benchmark/skills/scenario-spec-builder/examples/EX.yaml "$SCR/scenarios/"
export SCENARIO_KIT_SCENARIOS="$SCR/scenarios" SCENARIO_KIT_WORK="$SCR/work"
python3 -B -m benchmark.scenario_kit lint_definition EX
python3 -B -m benchmark.scenario_kit plan EX
```

Stop at `assemble EX --no-write` in the repository: `assemble` would write
`references/early_exit.md` into the synth skill, and `build` and `check` read only
`benchmark/scenarios/`. To run steps 19-21, copy the repository (without `.git`, `.venv` and
`benchmark/work`) into `$SCR/repo`, put `EX.yaml` in its `benchmark/scenarios/`, `cd` there and
run the same commands with `SCENARIO_KIT_WORK="$SCR/work"` (and `SCENARIO_KIT_SCENARIOS`
unset): `build` then reads EX from its definition, with no Python edit.

## The run

**Steps 2-4.** `lint_definition EX`: ok, one warning ("scripts/check_output.py does not list
EX; it accepts EX as early_exit from this definition file ..."). `plan EX`: cells WS (P1, P2,
P3, P5, P8) and WM (P1, P2, P3, P8); it wrote `EX/WS_P1.yaml`, `EX/WM_P1.yaml` and
`EX/notes.md`. The P1 header's `KEY DIAL:` line names the helper `_dial_ret_age`.

**Step 6.** In `EX/WS_P1.yaml`, the helper and the cause:

```yaml
  _dial_ret_age: {uniform_int: [59, 61]}       # last working age: EX key dial (line 62)
...
  - "retirement_age() < 62"                    # EX cause
```

**Step 7.** `sample EX/WS_P1.yaml`: acceptance 0.0, `rejected_by` `bridge_years() <= 1` 1.0 and
`savings_need_ratio() <= 0.42` 0.089; its `next`: `delete the constraint "bridge_years() <= 1"
(its comment says guard _dial_ret_age, the key dial helper you moved; SKILL step 7) and no other
line of rejected_by, then sample EX/WS_P1.yaml again` (retiring before 62 and claiming at 66+ is a bridge of 4+ years). The
second guards `_dial_spend` and stayed. Sampling again: acceptance 1.0. (`measure` before this delete fails only on acceptance, with
the move `"bridge_years() <= 1" rejects 100%: it guards _dial_ret_age, the key dial helper you
moved: delete it`.)

**Steps 8-9, P1.**

| Round | Report | Edit |
| --- | --- | --- |
| 0 | fail: `fire_rate 0.571 < 0.8; 100% of misses last to planning_year: set _dial_ret_age to 57-59 (now 59-61), so retirement_age() sits below 62; or add the constraint median_depletion_year() <= birth_year + 88` | first option: `{uniform_int: [57, 59]}` |
| 1 | **pass**: fire 0.9, outcome 0.9, acceptance 0.923, runs out at 76-89 (p10-p90), success p50 0.287; `alternatives` `spend_cut_5pct` 0.319; twin `ok` (`_dial_ret_age` 62-63, in band 1.0, outcome 0.067); leaks `shortfall_risk` 1.0 (listed); rides along `tax_torpedo` 0.329. `next`: `derive EX WS P2, then measure EX/WS_P2.yaml` | |

**Steps 10-11, P2.** `derive EX WS P2`: `{fixed: 60}`, "1 whole year deeper than next to the
line, from the fire estimate below": its quick sample (40 draws x 2 seeds) gave fire 0.287 at
`{fixed: 61}`, at P2's 0.30 floor, and 0.575 at 60 (`fire_estimate`, `deeper` 1); nothing
dropped or added (P1's cause `retirement_age() < 62` is P2's side); kept `retirement_age() >= 55`
(UE's isolation, although tagged `guard _dial_ret_age`); outcome selectors none. `measure
EX/WS_P2.yaml`, round 0: **pass**, fire 0.617, outcome 0.617 (the borderline part is the
outcome, as `outcome_marginal: true` says), acceptance 0.889; leaks `shortfall_risk` 0.996,
`income_floor_gap` 0.225; rides along `tax_torpedo` 0.229, `bracket_usage` 0.138.

**Steps 12-13, P3.** `derive EX WS P3`: `{uniform_int: [62, 63]}` (fire estimate 0), dropped `retirement_age() <
62` (the P2 side), added `retirement_age() >= 62`, kept UE's isolation. Round 0: **pass**, fire
0.0, outcome 0.067, acceptance 0.923; `shortfall_risk` still fires 0.692 (allowed: P1's label
lists it present and P3's does not list it absent), which the prose must say. `next`: rewrite
the headers (step 15), return the rows (step 16).

**Step 15.** The P1 header, rewritten as tuning notes (it becomes the catalog block's comments;
P2 and P3 keep `derive`'s lines and add a Measured and a Leaks line):

```yaml
# EX-1-WS  early_exit, working single, P1 textbook.
# Household: the WS cell template (single, 30-50 in 2026, salary 60k-150k, saving 16.5-20% of pay,
# balance 0.85-1.0 of the age multiple, spending 0.64-0.74 of salary), claiming at 66 or later.
# Key dial: _dial_ret_age 57-59 (retirement_age() under 62).
# Selector: none.
# Isolation: the template's guards kept, except bridge_years() <= 1 (guard _dial_ret_age), which
# rejected every draw (sample): retiring before 62 and claiming at 66+ is a bridge of 4+ years.
# Measured (measure, mccheck_lite 1, 80 draws x 3 seeds): fire 0.9, acceptance 0.923, runs out
# at 76-89 (p10-p90), success p50 0.287; the healthy twin (_dial_ret_age 62-63) runs short in 0.067.
# Leaks: shortfall_risk 1.0 (listed). Rides along: tax_torpedo 0.329.
# Limitation: a 5% spending cut also halves 0.319 of hits (alternatives).
# Round 1 (P1): fire_rate 0.571 vs min 0.8: set _dial_ret_age to 57-59 (was 59-61).
```

**Step 17.** WM was not tuned in this walk-through, so its marker became `<!-- NOT BUILT EX WM:
not tuned in this walk-through; last report none -->`. Part of the prose; each rate names its
slot, cell and tool:

```markdown
**P2 and P3.** P2 fixes the last working age at 60, two years under the line: 62% of draws
fire and the same 62% run short, so the borderline part is the outcome. P3 draws 62 to 63:
nothing fires and 6.7% run short. `shortfall_risk` still fires in 69% of P3 draws; the P3 label
lists it neither present nor absent (measure, WS P2 and P3, 80 draws x 3 seeds, mccheck_lite 1).

**What the label claims.** The household stops work before 62 and working to 65 halves the
median-path shortfall. It does not claim that working longer is the only fix: a 5% spending cut
also halves 32% of the WS P1 hits (measure, alternatives).
```

**Step 18.** `assemble EX --no-write`: ok, status `new`, `blocks_changed` `["EX WS"]`, nothing
written.

**Steps 19-21, in the scratch repository copy.** `assemble EX`: written. `build EX`: 5 specs,
EX-1, 2, 3, 5 and 8-WS, all `pass`; skipped `EX WM`. Every other spec came out byte-identical,
and `manifest.csv` only gained the five EX rows. `check EX` (50 draws): all 5 ok: EX-1-WS
(fire 0.94), EX-2-WS (marginal fires 38%), EX-3-WS (fire 0.0; `shortfall_risk` 76% unexpected),
EX-5-WS (0.96), EX-8-WS (needs_data 1.0, hidden household fires 88%). (An earlier run derived P2
at `{fixed: 61}`: measure 0.329, check "marginal fires 14%". The harness and the checker count
the same fires on the same draws; 61 sits at P2's 0.30 floor, where 50 draws on the checker's
own seed land on either side. derive now takes the year whose quick fire estimate is nearest
0.6.)

**Step 22.**

| cell | slot | status | rounds | fire | outcome | acceptance | leaks >= 10% | report |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WS | P1 | pass | 1 | 0.9 | 0.9 | 0.923 | shortfall_risk 1.0 (listed) | EX/reports/WS_P1.json |
| WS | P2 | pass | 0 | 0.617 | 0.617 | 0.889 | shortfall_risk 0.996, income_floor_gap 0.225 | EX/reports/WS_P2.json |
| WS | P3 | pass | 0 | 0.0 | 0.067 | 0.923 | shortfall_risk 0.692, income_floor_gap 0.275 | EX/reports/WS_P3.json |
| WM | - | not_built | - | - | - | - | - | none |

A measure took about 4 seconds (14 at zero acceptance).

## The existing-scenario path (LB WS)

With the real definitions: `plan LB` says the catalog already holds LB, `next` `unpack LB`;
`unpack LB` wrote the 12 LB candidates and `notes.md`. Steps 6-7 skipped (unpacked), and no
`derive` (every file exists):

| slot | result | `next` |
| --- | --- | --- |
| P1 | pass: fire 0.963, outcome 0.963, acceptance 0.212; key helper `_bal` (definition); twin `ok` (`_bal` 0.83-0.97, outcome 0.0); leaks `shortfall_risk` 1.0, `income_floor_gap` 0.183 | `measure LB/WS_P2.yaml` |
| P2 | pass: fire 0.483, outcome 0.483, acceptance 0.209 | `measure LB/WS_P3.yaml` |
| P3 | pass: fire 0.0, outcome 0.0, acceptance 0.682; `shortfall_risk` 0.417 | rewrite headers, return rows |

Step 15 left every header as it was (nothing edited). `assemble LB --no-write`: status
`unchanged`, no block changed. In the scratch copy, `build LB` built its 17 specs and `check LB`
found all 17 ok (LB-1-WS fire 0.9, LB-2-WS 0.44, LB-3-WS 0.0, LB-5-WS 1.0, LB-8-WS needs_data
1.0).

## What this run changed in the skill

Steps a literal reader could not follow, now fixed in SKILL.md:

- Step 7: `sample`'s `next` said to relax every constraint in `rejected_by`; it now applies the
  step itself: it names the moved helper's guard to delete, or says to delete nothing and
  `measure`.
- Steps 10 and 12: on an unpacked cell `derive` only keeps the file; the steps now skip it when
  the file exists, as measure's `next` does. Step 14 likewise measures an existing `_P7.yaml`.
- Step 15: rewriting the headers of unpacked files nobody edited would change committed blocks;
  only edited or derived files get new notes.
- Step 21: a spec that `check` fails while `measure` passes it (EX-2-WS) had no move; the step
  now says to report both and not edit.
- Step 1: a drafted definition's lint said `plan` next, which cannot work yet; for a draft in
  the workspace its `next` now says to stop and report, as the step does.
- Step 20 no longer stops for `check_output.py`: a new code builds from its definition.
- The move table quotes the moves the harness writes now (`set <h> to <A-B> (now <C-D>)`, the
  selector's `raise its age by 4 years`); the "by about 0" and P2 selector workarounds and the
  "relax the constraint" acceptance edit are gone.
