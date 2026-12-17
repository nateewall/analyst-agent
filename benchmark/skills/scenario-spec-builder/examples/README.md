# Worked example: EX, one cell

`EX.yaml` is a **made-up** scenario, "early exit": a household that stops work before 62 on
savings sized for a normal retirement age, runs short on the median path, and is fixed by
working to 65. It exists only to show the definition format and the skill's loop on a small
case. It is not a benchmark claim, it is not in `benchmark/scenarios/`, and nothing is built
from it.

Below is the skill followed step by step, with the CLI, on the WS cell, in two passes over the
same definition (default engine `mccheck_lite 1`, 80 draws x 3 seeds, so the same file measures
the same). The tables are the second pass, which followed the current SKILL.md; the header notes
and prose are from the first pass, whose P1 is the same file. Every number is copied from a
tool result.

## Try it yourself (scratch folders only)

```bash
SCR=$(mktemp -d); mkdir -p "$SCR/scenarios" "$SCR/work"
cp benchmark/scenarios/*.yaml benchmark/skills/scenario-spec-builder/examples/EX.yaml "$SCR/scenarios/"
export SCENARIO_KIT_SCENARIOS="$SCR/scenarios" SCENARIO_KIT_WORK="$SCR/work"
python3 -B -m benchmark.scenario_kit lint_definition EX
python3 -B -m benchmark.scenario_kit plan EX
```

Stop at `assemble EX --no-write`. `assemble` without it would write
`references/early_exit.md` into the synth skill, and `build` and `check` read only
`benchmark/scenarios/`, where EX does not belong.

## The run

**Steps 2-4.** `lint_definition EX`: ok, one warning ("scripts/check_output.py does not list EX
as early_exit"), expected for a new code. `plan EX`: cells WS (P1, P2, P3, P5, P8) and WM (P1,
P2, P3, P8); it wrote `EX/WS_P1.yaml`, `EX/WM_P1.yaml` and `EX/notes.md`.

**Step 6.** In `EX/WS_P1.yaml`, the helper the `KEY DIAL:` line names, and the cause:

```yaml
  _dial_ret_age: {uniform_int: [59, 61]}       # last working age: EX key dial (line 62)
...
  - "retirement_age() < 62"                    # EX cause
```

**Step 7.** `sample EX/WS_P1.yaml`: acceptance 0.0, `rejected_by` `bridge_years() <= 1` 1.0 and
`savings_need_ratio() <= 0.42` 0.089. The first is tagged `guard _dial_ret_age` (the dial just
moved: retiring before 62 and claiming at 66+ is a bridge of 4+ years), so it was deleted; the
second guards `_dial_spend` and stayed. Sampling again: acceptance 1.0.

**Steps 8-9, P1.**

| Round | Report | Edit |
| --- | --- | --- |
| 0 | fail: `fire_rate` 0.571 < 0.8; misses: `outcome` 1.0; move: "move retirement_age() ... lower it by about 0 (p50 now 60); or add the constraint median_depletion_year() <= birth_year + 88" | the first option says "by about 0", so the second: append the selector |
| 1 | **pass**: fire 0.992, acceptance 0.349, alternatives `spend_cut_5pct` 0.441, twin outcome 0.067; leaks `shortfall_risk` 1.0 (listed), `income_floor_gap` 0.225 | |

**Steps 10-11, P2.** `derive EX WS P2`: band [59, 61] (5% of an age line spans three years, so
it equals P1's), selectors kept. It also dropped the template's UE guard
`retirement_age() >= 55`, because it contains the key-dial expression; harmless here, since the
band stays above 55.

| Round | Report | Edit |
| --- | --- | --- |
| 0 | fail: `fire_rate` 0.992 > 0.9; move: "back toward 62 by about 1.5 (hits p50 59), or widen its range across the line" | far bound 59 + 1.5, rounded toward the line: `_dial_ret_age: {fixed: 61}` |
| 1 | fail: `fire_rate` 1.0 > 0.9 (did not drop), `leak:income_floor_gap` 0.379 | the selector forces the shortfall: `<= birth_year + 88` to `+ 92` |
| 2 | fail: `leak:income_floor_gap` 0.425, `leak:bracket_usage` 0.35 (fire 0.879, in band) | as the move says: `annuity_ok: {fixed: false}`, `target_asset_mix: {uniform_int: [5, 6]}` |
| 3 | fail: `leak:bracket_usage` 0.463 (fire 0.617) | as the move says: `balance_roth: {fixed: 0}` |
| 4 | **pass**: fire 0.646, outcome 0.646, acceptance 0.217; leaks `shortfall_risk` 1.0, `income_floor_gap` 0.125 | |

The borderline part of this P2 is the outcome (`outcome_rate` equals `fire_rate`), which matches
the example's `outcome_marginal: true`.

**Steps 12-13, P3.** `derive EX WS P3`: band [62, 63], added `retirement_age() >= 62`, dropped
the selector (the near miss must last). Round 0 **passes**: fire 0.0, outcome 0.067, acceptance
0.923. `shortfall_risk` still fires 0.692 (allowed: P1's label lists it present and P3's
`p3_secondary` does not list it absent), which the prose must say.

**Step 15.** The P1 header, rewritten as tuning notes (it becomes the catalog block's comments):

```yaml
# EX-1-WS  early_exit, working single, P1 textbook.
# Household: the WS cell template (single, 30-50 in 2026, salary 60k-150k, saving 16.5-20% of pay,
# balance 0.85-1.0 of the age multiple, spending 0.64-0.74 of salary), claiming at 66 or later.
# Key dial: _dial_ret_age 59-61 (retirement_age() under 62); the first retired age is 60-62, past
# 59.5, so early_access stays quiet.
# Selector: median_depletion_year() <= birth_year + 88; without it 57% of draws run short and
# every miss lasts to planning_year (measure, round 0).
# Isolation: the template's guards kept, except bridge_years() <= 1 (guard _dial_ret_age), which
# rejected every draw (sample): retiring before 62 and claiming at 66+ is a bridge of 4+ years.
# Measured (measure, mccheck_lite 1, 80 draws x 3 seeds): fire 0.992, acceptance 0.349, runs out
# at 81-90 (p10-p90), success p50 0.32; the healthy twin (_dial_ret_age 62-63) runs short in 0.067.
# Rides along: shortfall_risk 1.0 (listed), income_floor_gap 0.225.
# Limitation: a 5% spending cut also halves 0.441 of hits (alternatives).
# Round 1 (P1): fire_rate 0.571 vs min 0.8: added median_depletion_year() <= birth_year + 88.
```

**Step 17.** Part of the first pass's prose in `notes.md`; each rate names its slot, cell and tool:

```markdown
**Selector.** P1 needs `median_depletion_year() <= birth_year + 88`: without it 57% of draws run
short and every miss lasts (measure, WS P1, 80 draws x 3 seeds, mccheck_lite 1). With it the
test fires in 99% of WS P1 draws, which run out at 81 to 90 (p10 to p90).

**What the label claims.** The household stops work before 62 and working to 65 halves the
median-path shortfall. It does not claim that working longer is the only fix: a 5% spending cut
also halves 44% of the WS P1 hits (measure, alternatives).
```

The first pass reached a P2 pass by another route (exit 60-61, selector `+ 92`, `annuity_ok`
false and mix 5-6: fire 0.658), so its P2 prose differs from the tables above.

**Step 18.** WM was not tuned in this walk-through, so its marker in `notes.md` became
`<!-- NOT BUILT EX WM: not tuned in this walk-through; last report none -->`.
`assemble EX --no-write`: ok, status `new`, `blocks_changed` `["EX WS"]`, nothing written. Steps
19-21 were not run (see "Try it yourself").

## What the run changed in the skill

The first pass of this run found steps that a literal reader could not follow, and SKILL.md
now says what to do: find the guard to delete with `sample` (step 7); take the other option
when a move says "by about 0"; on a P2 that stays too clear, loosen the outcome selector; end
the key dial's helper comment with the line, not the side, since `derive` keeps it on P2 and P3.

## The existing-scenario path (LB WS)

With the real definitions: `plan LB` says the catalog already holds LB and to `unpack LB`;
`unpack LB` wrote the 12 LB candidates and `notes.md`; `measure LB/WS_P2.yaml` passed (fire
0.483, acceptance 0.209). `derive LB WS P3` errors, since the ported definitions name no
`key_dial.helper`, and its `next` says to copy P1 and edit `_bal` by hand to draw
`balance_ratio()` from 0.83 to 0.97.
