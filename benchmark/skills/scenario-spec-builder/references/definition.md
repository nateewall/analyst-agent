# The scenario definition

A definition is one YAML file, `benchmark/scenarios/<CODE>.yaml`. It holds a scenario's test,
its key dial and isolation line, and the build settings the range builder reads. It is the
**only** place the test lives: the harness, the light checker and the builder all read it. The
definition belongs to the person who asked for the scenario. While you tune cells you read it;
you change it only when that person says so (see SKILL.md, "Never do").

`lint_definition CODE` (or a path) checks it: errors must be fixed, warnings may stay. The
model rejects unknown keys, so a misspelled key is an error, not a silent default.

Contents: drafting one; the fields; the expression namespace; how isolation works; choosing
key dial bands; LS annotated. A complete small example is `../examples/EX.yaml`.

## Drafting a new definition

When the person asks for a scenario that has no file yet (SKILL step 1):

1. Copy `../examples/EX.yaml` to `<CODE>/definition.yaml` in the workspace (the deep agent:
   `/benchmark/work/<CODE>/definition.yaml`) and drop its "WORKED EXAMPLE" comment.
2. Set `code`, `id`, `title`, `summary`, `cause_text`, `line_text`, `fix_text` and `catalog`
   (`<id>.md`) from the request; `personas` (and `cells`) for who it applies to.
3. Write the test: `cause` with the key dial against its line, `outcome`, `fixes`. Words about
   what the plan could afford under another choice ("savings that only just cover a claim at
   full retirement age") are the fix test (`fixes`, `fix_share`), not a cause. A bound on a
   rate or percentile over the draws ("success probability p50 at most 0.6") is a `level`:
   `outcome: success_below` with fixes never fires on the default engine (`metrics.md`).
   Words that tie two dates ("claims within a year of retiring") are a cause on their
   difference, both ways: `abs(claim_year() - first_retired_year()) <= 1`. `bridge_years()`
   counts only a claim after the first retired year (0 for one before it), and
   `bridge_years() <= 1` is UB's isolation, which the templates already hold as a guard
   (lint warns on a cause copied from another scenario's isolation). The templates work to
   64-67, so a claim at 62-63.9 comes before the last paycheck (`earnings_test` rides along)
   unless `_dial_ret_age` moves too.
4. Set `key_dial` (below: line, side, `healthy`, `near_miss`, and `helper`, the template dial
   in the dial's units, or none) and `isolation` (the dial held at `healthy`). The key dial
   must be one the cell templates' dials can move (the `# Dials:` table in each
   `scenario_kit/cells/<CELL>.yaml`). `ss_age` reads `_dial_claim_age` in every template: by
   default it follows the retired age within 66-70 (the `ss_bridge` avoid rule), and a
   candidate sets it to a range inside `ss_age`'s 62-70 (an early claim: 62.0-63.9), so a
   cause on a claim before 66 is in reach of every cell (`helper: _dial_claim_age`).
5. Labels: `opportunities` (each fix as a label action, as EX does; reuse the catalogs' action
   names: `delay_claim`, `delay_retirement`, `raise_savings`, `reduce_spending`), `secondary`
   (a `median_shortfall` outcome carries `median_shortfall` and `shortfall_risk` present),
   `p3_secondary`, `slots` (`P5` one cell, `P8` a field the cause reads). An opportunity's
   `years` take a year symbol bare (`claim_year`, `retirement_year + 1`); only expressions
   call screen functions with parentheses (`claim_year()`).
6. `lint_definition <CODE>/definition.yaml`, fix each error in that file, and stop: report the
   path and the lint result. The person copies it to `benchmark/scenarios/<CODE>.yaml`; until
   then `plan` cannot read it. Report as questions for the person: a lint warning that a cell
   cannot reach the key dial's bad side (`plan` marks it `out_of_reach`; it cannot be built),
   and any claim in `retirement-scenario-synth/references/claims.md` whose "Fires when" covers
   the cause (a claim at 62 to 65 is BR `ss_bridge`: its specs would leak it in every draw).
   A scenario that claims before 66 overlaps BR `ss_bridge`, so its drafting questions ask the
   owner whether `ss_bridge` is listed as a secondary (expected present); the owner decides.
   An early-claim scenario (EC: claims at 62-63, runs short, claiming at 67 halves it) was
   drafted, built on PS and shelved. Its shortfall came from benefits withheld under the
   earnings test while the household still worked; with `mccheck_lite` 2 crediting those
   months back at full retirement age, as SSA does, its P1 fires 0.06 instead of 0.98. A claim
   after the last paycheck did not build either (fire 0.76, twin 0.60 on PS), WS ran short
   only by crossing ES's line, and GI `income_floor_gap` fired in every PS draw. Before
   drafting a claim-age cause, ask whether the household claims while working, and whether GI
   or BR already covers it.

## The fields

Types: `str`, `float`, `bool`, `expr` (an expression string, next section), `list`, `map`.
"Required" means the file must set it.

### Identity and prose

| Key | Type | Default | Meaning | Example |
| --- | --- | --- | --- | --- |
| `code` | str, two capitals | required | Spec ids start with it (`LS-1-WS`). Not a `claims.md` claim or another definition's code. `check_output.py` accepts a code it does not hard-code from its definition file in `benchmark/scenarios/` (a lint warning says so); no Python edit. A code or id it hard-codes must keep its pairing (a lint error otherwise). | `code: LS` |
| `id` | str, `snake_case` | required | The test id used in labels and by the checker. Not an existing checker test. | `id: low_savings_rate` |
| `title` | str | required | Short name. | `title: Low savings rate` |
| `summary` | str | required | One or two sentences: cause, outcome, fix. Shown in the catalog and to agents. | see LS below |
| `cause_text` | str | none | The catalog's "cause" column. | `cause_text: Saves too little` |
| `line_text` | str | none | The catalog's "line" column. | ``line_text: "`savings_rate()` under 0.15"`` |
| `fix_text` | str | none | The "Fires when" fix sentence. | `fix_text: save up to 15% of salary` |
| `catalog` | str, `name.md` | `<id>.md` | The file in `retirement-scenario-synth/references/` that `assemble` writes. Lower case; never `claims.md` or `composites.md`. Several scenarios may share one. | `catalog: shortfall.md` |

### Who it applies to

| Key | Type | Default | Meaning | Example |
| --- | --- | --- | --- | --- |
| `personas` | list of str | required (1+) | Personas the scenario draws from. Each maps to a cell: `working_single` and `early_career_saver` to WS, `working_couple` and `peak_earning_couple` to WM, `pre_retiree_single` to PS, `pre_retiree` to PM. | `personas: [working_single, working_couple]` |
| `cells` | list of str | the personas' cells, in order | The household cells to build. A variant `XX-H` is cell `XX` built differently (ES's health-cost cells). | `cells: [WS, WM, PS, PM, PS-H, PM-H]` |

### The test

| Key | Type | Default | Meaning | Example |
| --- | --- | --- | --- | --- |
| `gate` | `working`, `retired`, `any` | `working` | `working`: `retirement_year >= 2026`; `retired`: before 2026. | `gate: working` |
| `cause` | list of expr | `[]` | All must hold. Record fields and screen functions only. | `- "savings_rate() < 0.15"` |
| `conditions` | list of expr | `[]` | Checked after the outcome; path facts allowed. | `- "depletion_year <= claim_year() + 5"` (UB) |
| `outcome` | `median_shortfall`, `success_below`, `net_to_heir_below` | `median_shortfall` | What must go wrong (see `metrics.md`). | `outcome: median_shortfall` |
| `outcome_line` | float | none | Required for `success_below` (a share) and `net_to_heir_below` (a multiple of salary); ignored for `median_shortfall`. | `outcome_line: 2.0` |
| `fixes` | list of `{kind, amount, year}` | `[]` | The fixes tried. `kind` is one of `extra_taxable_saving`, `retire_later` (whole years), `spend_override` (total spending), `claim_age`, `extra_pretax_deferral`, `switch_to_roth`, `annuity_income` (needs `year`). `amount` and `year` are numbers or expressions (path facts allowed). | `- {kind: retire_later, amount: 2}` |
| `fix_share` | float in (0, 1] | `0.5` | The best fix must bring the shortfall to at most this share of the base. | `fix_share: 0.5` |

With no fixes the test fires on the outcome and conditions alone (a lint warning). A fix the
engine cannot apply is skipped and named in the detail; a fix `year` that is not a whole number
is skipped, never truncated.

### Key dial and isolation

| Key | Type | Default | Meaning | Example |
| --- | --- | --- | --- | --- |
| `key_dial.expr` | expr | required | The one number the scenario is about. Should appear in a cause (lint warns otherwise). | `expr: "savings_rate()"` |
| `key_dial.line` | float | required | The threshold in the cause. | `line: 0.15` |
| `key_dial.bad_side` | `below`, `above` | required | The side where the cause holds. | `bad_side: below` |
| `key_dial.line_is_bad` | bool | `false` | True when the line itself counts as bad (UB: a bridge of 3 or more). | `line_is_bad: true` |
| `key_dial.healthy` | float | required | Where other scenarios hold this dial (the isolation margin). Must be on the healthy side. | `healthy: 0.165` |
| `key_dial.near_miss` | `[lo, hi]` | required | The P3 band, on the healthy side; `derive` draws it. | `near_miss: [0.165, 0.195]` |
| `key_dial.helper` | `_name`, or a map cell -> `_name` | none | The candidate helper that draws this number in its own units: one name for every cell, or one per cell. A cell without one gets the drawn helper that tracks the dial best, inferred per candidate (the report's `key_helper`, `source: inferred`). `derive`, the moves and the healthy twin use it. | `helper: _dial_ret_age`; `helper: {WS: _bal, WM: _bal}` |
| `key_dial.note` | str | none | How the catalog's cells really dial it, when that differs. | UB's `_fund` note |
| `isolation` | expr or list of expr | `[]` | Constraints another scenario's spec adds to hold this cause healthy, with its margin. | `isolation: "savings_rate() >= 0.165"` |

### Labels

| Key | Type | Default | Meaning | Example |
| --- | --- | --- | --- | --- |
| `opportunities` | list of `{action, years, size, note}` | `[]` | Label opportunities on P1, P2, P5, P7. `years` is `[start, end]`, each a year or a year symbol (`retirement_year`, `claim_year`, `rmd_start_year`, `taxable_exhausted_year`, `pretax_exhausted_year`, `roth_exhausted_year`, `age_59_5_year`, `ten_year_deadline`, `planning_year`, `birth_year`) plus or minus whole years. `size` is a $/yr expression; `assemble` measures its 10th to 90th percentile over 300 draws. | `- {action: delay_retirement, years: [retirement_year + 1, retirement_year + 2]}` |
| `partner_opportunities` | list or null | `opportunities` | What this scenario adds as the second cause of a two-cause cell or composite. | LB: only "work two more years" |
| `secondary` | list of `{id, expected, strength, note}` | `[]` | Secondary label entries on every slot but P3. `expected` is `present` or `absent`; `strength` `clear` or `marginal`. `build` writes each with `role: secondary` (the claim's own test gets `role: primary`); never write `role` here. | `- {id: shortfall_risk, expected: present}` |
| `p3_secondary` | list | `[]` | The P3 label's secondaries (replaces `secondary` there). `measure` still allows P1's present secondaries on P3 (the same household, near the line); `check` notes one firing in 30% or more as unexpected, which never fails the spec. | `- {id: median_shortfall, expected: absent}` |
| `outcome_marginal` | bool | `true` | P2 marks `median_shortfall` marginal. Set false when P2's outcome is clear and the borderline part is the cause or the fix (LS, UB). | `outcome_marginal: false` |

### Slots, cells, composites

| Key | Type | Default | Meaning | Example |
| --- | --- | --- | --- | --- |
| `slots.P5` | cell | none | The one cell `build` flips to a high-tax state. | `P5: WS` |
| `slots.P8` | record field | none | The field P8 hides. It must decide the claim: without it the cause cannot be computed. | `P8: contribution_pre` |
| `cell_options.<CELL>.secondary` | list | `[]` | Added after `secondary` in that cell (not P3). | LS PS: `low_balance` present |
| `cell_options.<CELL>.p3_secondary` | list | definition's | Replaces `p3_secondary` in that cell. | LS PS |
| `cell_options.<CELL>.partner` | code | none | A two-cause cell: labels add the partner's `partner_opportunities` and an interaction. | `partner: LB` |
| `cell_options.<CELL>.interaction` | `reinforcing`, `competing`, `sequencing` | `reinforcing` | The two-cause interaction. | |
| `cell_options.<CELL>.outcome_marginal` | bool | definition's | Overrides `outcome_marginal` in that cell. | |
| `cell_options.<CELL>.p8` | field | `slots.P8` | Overrides the P8 field in that cell. | ES PS-H: `health_expenses` |
| `cell_options.<CELL>.opportunities` | list | definition's | Replaces the opportunities in that cell. | LB PS: only `delay_retirement` |
| `composites` | list of `{partner, cell, interaction, secondary}` | `[]` | P7 specs, one per cell at most: this scenario first, the partner second. | `- {partner: LB, cell: WS}` |

### Targets, levels, heir rate

| Key | Type | Default | Meaning | Example |
| --- | --- | --- | --- | --- |
| `targets.<SLOT>.<key>` | share in [0, 1] | the harness defaults | Overrides a harness target: `fire_min`, `fire_max`, `needs_data_min`, `hidden_fire_min`, `acceptance_min`, `leak_max`, `outcome_max`. | `targets: {P2: {fire_max: 0.85}}` |
| `targets.side_tests` | list of test ids | the harness's side tests | Replaces the tests that ride along instead of leaking (default `tax_torpedo`, `bracket_usage`, `rmd_pressure`, `niit`, `irmaa_cross`, `hsa_gap`, `earnings_test`). | `side_tests: [tax_torpedo]` |
| `levels` | list of `{metric, stat, min, max, slots}` | `[]` | Metric levels a slot's summary must meet (`metrics.md`). | `- {metric: success_probability, stat: p50, max: 0.6, slots: [P1]}` |
| `heir_rate` | float in [0, 1] | `0.24` | The heir's tax rate on pre-tax, inherited IRA and HSA money in `net_to_heir`. | `heir_rate: 0.24` |

Harness defaults: P1, P5 and P7 fire at least 0.80; P2 fires 0.30 to 0.90; P3 fires at most 0.30
and runs short in at most 0.30 of draws (unless its secondaries list `median_shortfall` present);
P8 needs data in 0.99 and its hidden household fires in 0.80; acceptance at least 0.05; any
unlisted leak under 0.30. Side tests never fail: they are reported under `rides_along`.

## The expression namespace

Every expression (cause, conditions, fix amounts and years, `key_dial.expr`, isolation,
opportunity sizes) may use:

- **Record fields**, by name: `retirement_year`, `planning_year`, `birth_year`,
  `spouse_birth_year`, `ss_age`, `state`, `filing_status`, `target_asset_mix`, `salary`,
  `salary_inflation_adjusted`, `spouse_salary_share`, `ss_income`, `expenses`,
  `health_expenses`, `balance_pre`, `basis_balance`, `contribution_pre`, `balance_roth`,
  `contribution_roth`, `backdoor_roth_available`, `annuity_ok`, `profit_share_percent`,
  `match_percent`, `balance_hsa`, `contribution_hsa`, `balance_taxable`,
  `contributions_taxable`, `inherited_ira_balance`, `original_owner_birth_year`,
  `original_owner_deceased_year`.
- **Screen functions**, always called with parentheses: `savings_rate()`, `spending_ratio()`,
  `savings_need_ratio()`, `balance_ratio()`, `bridge_years()`, `retirement_age()`,
  `claim_year()`, `first_retired_year()`, `median_depletion_year()`, `funded_ratio()`,
  `magi_2026()`, `multiple_target(a)`, `age(y)`, and the rest of the synth skill's table
  (`retirement-scenario-synth/SKILL.md`, "Screen functions").
- **Builtins**: `min`, `max`, `abs`, `round`, `floor`, `ceil`, `p1`, `p2`, `True`, `False`, `None`.
- **Path facts** (from the base median-path evaluation), only in `conditions` and fix amounts
  and years: `depletion_year`, `shortfall`, `penalized_years` (retired years before 59.5 that
  pay the penalty), `first_retired_age`, `success` (success probability), `net_to_heir`.

Not allowed: range-spec helpers (`_name`: a definition never sees a candidate's helpers),
attribute access, subscripts, lambdas, comprehensions, starred arguments, assignment
expressions. A screen function named without `()` is an error.

## How isolation works

A spec for one scenario must not also be a spec for another. Each definition says, in
`isolation`, how another scenario's spec holds it healthy: the cause line moved past by a
margin (`savings_rate() >= 0.165` is 10% past LS's 0.15). A cause that sits right on its line
reads as that cause's near miss too.

- The cell templates already carry every ported scenario's isolation as **guards**: constraints
  tagged `# guard <dial>`. When you move a dial to its bad side, the guard on that dial is what
  `sample` names in `rejected_by`; delete only that one.
- `measure` runs every other definition's test on each draw. A test that fires in 0.30 or more
  of draws and that no label entry lists fails as `leak:<id>`; its move quotes that
  definition's `isolation` constraints. Leaks from 0.10 are reported.
- Light-checker claim tests that are not definitions (`income_floor_gap`, `shortfall_risk`,
  `early_access` ...) leak the same way; their moves quote the catalog's usual way to keep each
  quiet. Side tests (`tax_torpedo`, `bracket_usage`, `rmd_pressure` ...) ride along instead and
  never fail.
- The **healthy twin** (P1 only) redraws the key helper from `near_miss`, drops the cause
  constraints and the outcome selectors, and must run short in at most 0.30 of draws. If it runs
  short more, another cause is driving the shortfall; the move names whose isolation to add.
  It is `n/a` (never a failure) when the helper is not in the dial's units (UB's `_ret_age`),
  on a two-cause cell, or when the redraw does not land the dial in the band.
- Isolation that cannot hold (an early exit always opens a bridge) must rest on another step of
  the other test failing: EX keeps UB quiet because its money lasts past `claim_year() + 5`.
  Write that down in the definition's `key_dial.note` and the prose.

## Choosing key dial bands

- **`line`** is the number in the cause. **`bad_side`** is where the cause holds; set
  `line_is_bad` when the line value itself is bad (a bridge of 3 **or more**).
- **`healthy`** is where other scenarios hold this dial: 5% to 10% past the line on the healthy
  side for a ratio (LS 0.165 for 0.15; LB 0.80 for 0.75; ES 0.76 for 0.80), a whole value clear
  of the line for a count or an age (UB 1 for 3; UE 55 for 55). `isolation` says the same as a constraint.
- **`near_miss`** is P3's band: 10% to 30% past the line on the healthy side for a ratio
  (LS `[0.165, 0.195]`). For a count, an age or a year, 10% is meaningless: cross the rule
  boundary by one or two steps (UE `[55, 56]`, EX `[62, 63]`, UB `[2, 2]`). Both ends must be
  healthy (lint checks).
- **P2's band** is not in the definition: `derive` draws within 5% of the line on its bad side
  (`[0.1425, 0.15]` for LS), starting a step past P1's range when P1 ends next to the line. A
  whole-number helper starts at the one whole number next to the line (EX: 61). P2 also
  raises P1's outcome selectors by 4 years (up to the planning age, 95), so the outcome stays
  marginal. derive then samples the file quickly; where P2 would fire in under 45% of draws it
  goes up to 3 steps deeper and keeps the one nearest 0.6, so a 50-draw `check` does not flip
  it. EX from P1 55-58 without a selector: 61 fires about 0.29, so WS gets `{fixed: 60}` and WM
  `{fixed: 59}`; the header's Fire estimate line says which.
- **`helper`** names the helper in the dial's own units, so that `derive`, the moves and the
  twin can move it: for a new scenario the template dial, `_dial_save` (savings_rate),
  `_dial_spend` (spending_ratio), `_dial_bal` (balance_ratio), `_dial_ret_age` (retirement_age),
  `_dial_claim_age` (ss_age, every cell: an expression by default, 66-70; a candidate gives it a
  range inside 62-70), `_dial_claim_gap` (years from the first retired age to the default claim,
  PS and PM). The ported definitions map their cells'
  own helpers: LS `_sr`, LB `_bal`, ES `_spend` (WS, WM, PS, PM), UE `_ret_age` (WS, WM). ES's
  PS-H and PM-H (`_over`, a share over the binding line) and UB (`bridge_years()` comes from
  `_ret_age` and `ss_age`) have none: the harness infers one, and the twin there is `n/a`.
  When no template dial draws the dial in its units (a bridge length), leave
  `helper` out; `lint_definition` warns when no template dial reaches the bad side at all.
- When the cells dial something else than `expr` (UB dials bridge funding, `_fund`), say so in
  `key_dial.note`.

## LS, annotated

```yaml
code: LS                          # spec ids LS-<slot>-<cell>
id: low_savings_rate              # the label and checker id
title: Low savings rate
summary: >-                       # cause, outcome and fix in two sentences
  The household saves under 15% of pay, counting the employer match and HSA; on the median path
  it runs out, and saving 15% for the remaining working years halves the shortfall.
cause_text: Saves too little
line_text: "`savings_rate()` under 0.15, employer match, profit share and HSA included"
fix_text: save up to 15% of salary for the remaining working years
catalog: shortfall.md             # shared with ES, LB, UB, UE
personas: [working_single, working_couple, pre_retiree_single, pre_retiree]
cells: [WS, WM, PS, PM]           # one cell per persona
gate: working                     # households still earning in 2026
cause:
  - "savings_rate() < 0.15"       # the key dial against its line
conditions: []
outcome: median_shortfall         # the median path runs out before planning_year
fixes:                            # brings saving to 15% for the remaining working years
  - {kind: extra_taxable_saving, amount: "(0.15 - savings_rate()) * salary"}
fix_share: 0.5                    # ... and must at least halve the shortfall
key_dial:
  expr: "savings_rate()"
  line: 0.15
  bad_side: below
  healthy: 0.165                  # 10% past the line: what ES, LB, UB, UE specs hold
  near_miss: [0.165, 0.195]       # P3: 10% to 30% past the line
  helper: {WS: _sr, WM: _sr, PS: _sr, PM: _sr}   # the cells' own helper that draws savings_rate()
isolation: "savings_rate() >= 0.165"
opportunities:                    # sized by assemble from P1 and P2 draws
  - action: raise_savings
    years: [2026, retirement_year]
    size: "(0.15 - savings_rate()) * salary"
    note: to a 15% savings rate, employer money included
secondary:                        # every shortfall driver lists both
  - {id: median_shortfall, expected: present}
  - {id: shortfall_risk, expected: present}
p3_secondary:                     # the near miss lasts
  - {id: median_shortfall, expected: absent}
outcome_marginal: false           # P2's outcome is clear; the borderline part is the fix
slots: {P5: WS, P8: contribution_pre}   # without the deferral, the saving rate is unknown
cell_options:
  PS:                             # a pre-retiree saving 2-5% also has too little saved:
    secondary:                    # two-cause cells with LB
      - {id: low_balance, expected: present}
    partner: LB
    p3_secondary:                 # P3 keeps the low balance, so LB is present there
      - {id: low_balance, expected: present}
      - {id: median_shortfall, expected: present}
  # PM: the same as PS
composites:                       # LS-7-WS: low saving with a low balance
  - {partner: LB, cell: WS}
heir_rate: 0.24
```

Why each choice: the pre-retiree cells failed the single-cause check (a 5% spending cut halved
almost every LS hit, and healthy savers passed the same depletion window as often), so they
were rebuilt as two-cause cells with LB; see `retirement-scenario-synth/references/shortfall.md`,
"LS". `outcome_marginal: false` came from a review that found LS's P2 outcome in 92% to 100% of
draws (light checker, 50 draws): marking it marginal would have been a false label claim.
