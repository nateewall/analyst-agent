# scenario_kit design contract

`scenario_kit` turns a **scenario definition** (one YAML file) into benchmark range specs, the way
the five shortfall drivers (LS, ES, LB, UB, UE) were built by hand. Code measures and decides
pass or fail. The agent (Claude Code, or a deep agent on the chat model or a smaller model at
normal reasoning) drafts and repairs ranges by following `skills/scenario-spec-builder/SKILL.md`.

Design rules, in priority order:

1. **Code decides; the agent edits.** Every number that gates progress (fire rate, attribution,
   leaks, metric levels, acceptance) is computed and judged by code. The agent never judges a
   rate itself; it reads a report's `status` and `next_moves`.
2. **Small-model friendly.** Each step is one typed call with a JSON result. Results are short,
   name the failing check, and say which dial to move and which way.
3. **Engine-agnostic.** Everything that needs a projection goes through the `Engine` protocol, so
   a full Monte Carlo engine plugs in with no edits (`SCENARIO_KIT_ENGINE=pkg.module:factory`).
4. **One source of truth.** A scenario's test lives only in its definition. The light checker's
   tests for definition-driven scenarios are generated from the definitions.

## Layout

```
benchmark/
  scenarios/<CODE>.yaml           scenario definitions (LS, ES, LB, UB, UE ported first)
  scenario_kit/
    DESIGN.md                     this file
    README.md                     how to run the tools and plug in an engine
    engine.py                     Fix, Evaluation, Engine protocol, CannotRepresent, load_engine()
    engines/mccheck_lite.py       default engine: adapter over benchmark.mccheck_lite
    metrics.py                    net_to_heir, summary stats, level checks
    definition.py                 pydantic model of a definition + lint()
    rules.py                      generic test: evaluate(defn, record, hidden, engine), path facts
    equivalence.py                definitions vs the original hand-coded shortfall tests (exact)
    cells/{WS,WM,PS,PM}.yaml      base cell templates with named dials (healthy by default)
    cells.py                      persona -> cell map, template loading, plan of cells x slots
    feeders.py                    which drawn helpers feed an expression (Spearman over draws)
    harness.py                    measure(candidate, slot) -> Report (pass/fail + next moves)
    catalog.py                    workspace candidates <-> skills/.../references/<catalog> blocks
    tools.py                      typed operations (JSON in, JSON out) shared by CLI and agent
    cli.py, __main__.py           python -m benchmark.scenario_kit <command> ...
    test_*.py                     pytest: python -m pytest benchmark/scenario_kit -q
  skills/scenario-spec-builder/   SKILL.md + references (definition format, tuning playbook, metrics)
  spec_agent/                     deep agent (deepagents) that runs the skill over the typed tools
  work/                           default tools workspace (git-ignored; SCENARIO_KIT_WORK)
```

## Engine protocol (`engine.py`)

```python
@dataclass(frozen=True)
class Fix:
    kind: str            # one of FIX_KINDS
    amount: float = 0.0  # $/yr, years, age or $ total, by kind
    year: int | None = None   # annuity purchase year (annuity_income only)

FIX_KINDS = frozenset({
    "extra_taxable_saving",   # $ a year of new saving while working, into taxable
    "retire_later",           # whole years of extra work
    "spend_override",         # total retirement spending (expenses + health), 2026 $
    "claim_age",              # Social Security claim age
    "extra_pretax_deferral",  # move $ a year of taxable saving into pre-tax
    "switch_to_roth",         # amount ignored; pre-tax deferrals go Roth
    "annuity_income",         # real income bought at `year`
})

@dataclass
class Evaluation:
    rows: list[dict]           # one per plan year; keys at least: year, age, working, unmet, penalty
    shortfall: float           # total unmet spending over the plan, 2026 $
    depletion_year: int | None # first year with unmet > 1 and year < planning_year, else None
    end_balances: dict         # pre, roth, taxable, hsa, inherited at the end of planning_year
    engine: str                # engine name and version

class Engine(Protocol):
    name: str
    version: str
    fields_read: frozenset[str]   # record fields evaluate() and success_probability() read
    def evaluate(self, record: dict, fix: Fix | None = None) -> Evaluation: ...
    def success_probability(self, record: dict) -> float: ...   # share of paths never short

class CannotRepresent(Exception): ...   # the engine cannot apply this fix or record

def load_engine(spec: str | None = None) -> Engine
    # spec or env SCENARIO_KIT_ENGINE, an import string "pkg.module:factory";
    # factory() returns an Engine. Default: "benchmark.scenario_kit.engines.mccheck_lite:make_engine".
    # Only spec=None falls back: an empty or blank spec is an error; an empty or blank
    # environment variable counts as unset.
    # Raises ValueError naming the string and the problem: malformed; the module cannot be
    # imported or raises while importing (SyntaxError included; the message names the
    # exception type); no such factory; not callable; factory() raises (named with its
    # exception); the result lacks an Engine attribute. Each call builds a new engine.
```

`record` is the 30-field benchmark record with hidden (P8) values already substituted. Engines
are deterministic: same record and fix, same result. `Fix` does not check its kind; an engine
raises `CannotRepresent` for a kind it lacks.

`fields_read` is the set of record fields the engine's projection reads; `rules.py` step 1 uses it
for `needs_data`. For mccheck_lite it is `signatures.PROJECTION_FIELDS`.

The mccheck_lite adapter (`engines/mccheck_lite.py`, `make_engine()`, name `mccheck_lite`,
version `1`, so `Evaluation.engine == "mccheck_lite 1"`) maps each kind to one
`project.Options` field, so a fix runs exactly the projection the hand-coded tests run:
`extra_taxable_saving`, `spend_override`, `extra_pretax_deferral` pass `amount` through;
`retire_later` needs a whole number of years (else `CannotRepresent`); `claim_age` is
`float(amount)`; `switch_to_roth` ignores `amount`; `annuity_income` needs a whole `year` in
2026..`planning_year` (else `CannotRepresent`). A record missing a field the projection needs
(or `spouse_birth_year` when married, or `original_owner_deceased_year` when
`original_owner_birth_year` is set) also raises `CannotRepresent`; `evaluate` checks the record
before it builds the fix's options, so an `annuity_income` fix on a record without
`planning_year` is `CannotRepresent` too (as is `options()` called directly on one). `depletion_year` is
`signatures.depletion_year`; `end_balances` is `project.Result.end_balances` (balances after the
last plan year's growth); `success_probability(record)` is
`project.success_probability(project(record))` (400 paths, seed 11). Base evaluations
(`fix=None`) and success probabilities are cached per record (LRU of 256, keyed on the record's
items and value types), so a returned `Evaluation` may be shared: treat it as read-only.

## Metrics (`metrics.py`)

Per drawn record:

| metric | definition |
| --- | --- |
| `median_shortfall` | bool: `depletion_year is not None` |
| `shortfall_amount` | `Evaluation.shortfall` |
| `depletion_age` | `depletion_year - birth_year`, or None |
| `success_probability` | `Engine.success_probability(record)` |
| `net_to_heir` | median-path after-tax estate at the end of `planning_year`, 2026 $: `taxable + roth + (1 - heir_rate) * (pre + inherited + hsa)`, floored at 0. Taxable is stepped up (untaxed), Roth untaxed, pre-tax, inherited IRA and HSA taxed at `heir_rate` (default 0.24, set per definition) |
| `net_to_heir_x_salary` | `net_to_heir / salary`, or None when salary is 0 |

Per spec: rates for booleans; p10, p50, p90 for numbers. A **level** is `{metric, stat, min, max}`
with `stat` one of `rate`, `p10`, `p50`, `p90`; `check_levels()` returns pass/fail per level.

Functions: `net_to_heir(evaluation, heir_rate=0.24) -> float`;
`record_metrics(record, evaluation, engine, heir_rate=0.24) -> dict` (keys in `METRICS` order);
`summarize(list_of_metric_dicts) -> {metric: {"rate": r} | {"p10", "p50", "p90"}}` (None values
are dropped, so `depletion_age` summarizes only the draws that run short; percentiles are
numpy's linear ones; a metric with no values gets None); `check_levels(summary, levels) ->
[{metric, stat, value, min, max, ok}]` (`min` and `max` optional and inclusive; a missing value
fails; an unknown metric or stat raises ValueError).

## Scenario definition (`definition.py`, `benchmark/scenarios/<CODE>.yaml`)

A definition holds one scenario's test, its key dial and isolation margin, and the build
settings the range builder needs. The pydantic model rejects unknown keys. Abridged `LS.yaml`:

```yaml
code: LS                          # two capital letters, unique across claims.md and scenarios/
id: low_savings_rate              # test id used in labels and by the checker
title: Low savings rate
summary: one or two sentences, shown to agents and in docs
cause_text: Saves too little      # optional catalog prose: the cause column of the claims table,
line_text: "`savings_rate()` under 0.15, ..."   # its line column,
fix_text: save up to 15% of salary for the remaining working years   # and the fix sentence
catalog: shortfall.md             # references/ file that holds its blocks (default <id>.md)
personas: [working_single, working_couple, pre_retiree_single, pre_retiree]
cells: [WS, WM, PS, PM]           # derived from personas when omitted; variants like PS-H allowed
gate: working                     # working: retirement_year >= 2026 | retired: < 2026 | any
cause:                            # all must hold (screen functions and record fields)
  - "savings_rate() < 0.15"
conditions: []                    # checked after the outcome; may use path facts (below)
outcome: median_shortfall         # median_shortfall | success_below | net_to_heir_below
outcome_line: null                # for success_below / net_to_heir_below (x salary for the latter)
fixes:                            # the best fix must bring the shortfall to <= fix_share x base
  - {kind: extra_taxable_saving, amount: "(0.15 - savings_rate()) * salary"}
fix_share: 0.5
key_dial:                         # the one number the scenario is about
  expr: "savings_rate()"
  line: 0.15
  bad_side: below                 # below | above: the cause holds on this side of the line
  line_is_bad: false              # true when the line itself counts as bad (UB: bridge of 3+)
  healthy: 0.165                  # where other scenarios hold this one (isolation)
  near_miss: [0.165, 0.195]       # P3 band: 10% to 30% past the line on the healthy side
  note: null                      # optional: how the catalog's cells actually dial it
isolation: "savings_rate() >= 0.165"   # one expression or a list: what other scenarios add
opportunities:                    # this scenario's label opportunities on P1, P2, P5 (and P7)
  - action: raise_savings
    years: [2026, retirement_year]          # a year, or a year symbol +/- whole years
    size: "(0.15 - savings_rate()) * salary"  # $/yr expression; omit for non-dollar actions
    note: to a 15% savings rate, employer money included
partner_opportunities: null       # what it adds as a second cause (default: opportunities)
secondary:                        # label secondaries on P1, P2, P5, P7 and P8
  - {id: median_shortfall, expected: present}
  - {id: shortfall_risk, expected: present}
p3_secondary:                     # the P3 label's secondaries
  - {id: median_shortfall, expected: absent}
outcome_marginal: false           # P2 marks median_shortfall marginal unless false (default true)
slots: {P5: WS, P8: contribution_pre}   # the P5 high-tax-state cell; the field P8 hides
cell_options:                     # per-cell build settings (below)
  PS:
    secondary: [{id: low_balance, expected: present}]
    partner: LB
    p3_secondary:
      - {id: low_balance, expected: present}
      - {id: median_shortfall, expected: present}
composites:                       # P7 specs: this scenario first, a partner second
  - {partner: LB, cell: WS}
targets: {}                       # per-slot overrides of the harness's default targets
levels: []                        # metric levels the specs' summaries must meet
heir_rate: 0.24                   # for net_to_heir
```

Every key:

| key | meaning |
| --- | --- |
| `code`, `id` | `code` is two capital letters; neither may be a claims.md claim or an existing checker test (claims.md ids, `check_output.py`'s `RIDE_ALONG`), and both are unique across `scenarios/`. `check_output.py` accepts a code its `CLAIMS` does not hard-code from the definition file itself (below), so a new code builds without editing Python; a definition that gives a hard-coded code another id, or a hard-coded id another code, is a lint error (the hard-coded entry stays authoritative). |
| `title`, `summary` | name and one- or two-sentence description. |
| `cause_text`, `line_text`, `fix_text` | optional prose for the catalog: the claims table's cause and line columns, and the "Fires when" fix sentence. |
| `catalog` | optional: the file in the skill's `references/` that holds this scenario's cell and composite blocks; `catalog_file()` gives it, default `<id>.md`. The five shortfall drivers share `shortfall.md`. Several scenarios may share one file. `build.py` reads blocks from every `references/*.md` whatever this says; `tools.assemble` writes this file and `tools.unpack` reads it (else any other `references/*.md` that holds the code's blocks). |
| `personas`, `cells` | personas the scenario draws from; `cells` defaults to their cells (`cells.PERSONA_TO_CELL`, in persona order). A variant `XX-H` is a cell `XX` built differently (ES's health-cost cells). |
| `gate`, `cause`, `conditions`, `outcome`, `outcome_line`, `fixes`, `fix_share` | the test; see the generic test below. A fix is `{kind, amount, year}`: `kind` from `FIX_KINDS`; `amount` (default 0) and `year` (`annuity_income` only) are numbers or expressions, path facts allowed. |
| `key_dial` | `expr`, `line`, `bad_side`, `line_is_bad` (default false), `healthy`, `near_miss` `[lo, hi]`, optional `note`, optional `helper`: the candidate helper that draws this number in the dial's own units (as `_dial_save` draws `savings_rate()` in the cell templates), either one name for every cell or a map cell -> name (`{WS: _bal, WM: _bal, PS: _bal, PM: _bal}`); a cell the map leaves out has none, and the harness infers one per candidate (`key_helper`). `helper_for(cell)` gives a cell's helper (None for a cell not in the map); `margin()` is `abs(line - healthy)`. `is_bad(value)` applies the side and the line. The shortfall maps, checked by hand on every unpacked P1 (the helper equals the dial in every draw): LS `_sr`, LB `_bal`, ES `_spend` and UE `_ret_age` (WS and WM) on the plain cells. Left out: ES PS-H and PM-H (their P1s draw `_over`, the share over the binding line, so the dial is derived), UE's P3 draws `_sep`, and UB has none (`bridge_years()` is derived from `_ret_age` and `ss_age`). |
| `isolation` | one expression or a list (stored as a list): the constraints another scenario's spec adds to hold this cause healthy, with its margin. |
| `opportunities` | list of `{action, years, size, note}`. `years` is `[start, end]`, each a year or one of `check_output.py`'s `YEAR_SYMBOLS` (or `birth_year`) plus or minus whole years. `size` is a record expression; the label's `size_per_year` is the 10th to 90th percentile of its positive values over 300 drawn records, rounded to $1,000 (`[0, 1000]` when none is positive), as in shortfall.md. Label entries get `scenario: <id>`. |
| `partner_opportunities` | the opportunities this scenario adds when it is the second cause of a two-cause cell or a composite; default `opportunities` (LB lists only "work two more years"). |
| `secondary`, `p3_secondary` | label secondaries, each `{id, role: secondary, expected: present or absent, strength: clear or marginal (optional), note (optional)}`. `secondary` goes on every slot but P3; `p3_secondary` is the P3 list. |
| `outcome_marginal` | default true: the P2 label marks `median_shortfall` `strength: marginal`; false leaves it plainly present (LS, UB). |
| `slots` | `P5`: the one cell built in a high-tax state; `P8`: the record field P8 hides. |
| `cell_options` | per cell: `secondary` (added after the definition's, not on P3), `p3_secondary` (replaces the definition's), `partner` (code of a second cause: a two-cause cell whose P1, P2 and P5 labels add the partner's `partner_opportunities`, and whose P1, P2, P5 and P8 labels carry the interaction), `interaction` (`reinforcing` default, `competing`, `sequencing`), `outcome_marginal` and `p8` (override the definition's), `opportunities` (replace the definition's in that cell; LB's pre-retiree cells). |
| `composites` | P7 specs: `{partner, cell, interaction, secondary}`. Label primaries are this scenario then the partner; secondaries are the definition's `secondary` plus the composite's; opportunities are this scenario's in that cell plus the partner's `partner_opportunities`; one interaction. |
| `targets` | `{slot: {key: share}}` with keys `fire_min`, `fire_max`, `needs_data_min`, `hidden_fire_min`, `acceptance_min`, `leak_max`, `outcome_max` (each in [0, 1]) overriding the harness defaults; and optional `side_tests`, a list of checker test ids that replaces the harness's `SIDE_TESTS` (tests that ride along instead of leaking). `side_tests()` gives the list, or None when not set. |
| `levels` | list of `{metric, stat, min, max, slots}` for `metrics.check_levels`; `slots` limits a level to some slots (default all). |
| `heir_rate` | the heir's tax rate on pre-tax, inherited and HSA money in `net_to_heir`. |

Build-setting accessors on a `Definition`: `catalog_file()`, `options(cell)`, `p8_field(cell)`,
`p2_outcome_marginal(cell)`, `label_secondary(cell, slot)` (label entries as dicts),
`cell_opportunities(cell=None)`, `as_partner_opportunities()`; and `expressions()` (every
expression with where it sits and whether path facts are allowed), `test_expressions()` (cause,
conditions, fix amounts and years), `cause_line(name)` (the constant a cause compares `name()`
with, e.g. 0.15 for LS's `savings_rate`).

Expression namespace (for `cause`, `conditions`, fix amounts and years, `key_dial.expr`,
`isolation`, `size`): every record field, every screen function in `sampler.SCREEN_NAMES` (bound
to the record, always called: `savings_rate()`), the sampler's builtins (`min`, `max`, `abs`,
`round`, `floor`, `ceil`, `p1`, `p2`, `True`, `False`, `None`), and these path facts (computed
from the base `Evaluation`, only valid in `conditions` and fix amounts and years):
`depletion_year`, `shortfall`, `penalized_years` (retired rows before age 59.5 with a penalty),
`first_retired_age` (`first_retired_year() - birth_year`), `success`, `net_to_heir`. Range-spec
helpers (`_name`) are not in the namespace. Attribute access, subscripts, lambdas,
comprehensions, starred arguments and assignment expressions are not allowed.

Functions: `load_definition(path)` (raises `DefinitionError` naming the file and each problem);
`load_all(dir=benchmark/scenarios)` (code -> definition in file-name order; a code defined twice
raises); `lint(defn, others) -> {errors, warnings}` (`others` may include `defn` itself);
`lint_path(path, dir=None)` (load errors come back as lint errors; others from `dir`, default
the file's folder); `validator_claims()` (`check_output.py`'s `CLAIMS`, in order);
`record_fields()`; `claims_md_codes()`.

`lint()` errors: an expression that does not parse, names an unknown name, a range-spec helper or
a path fact outside conditions and fix amounts, calls a value or uses a banned construct, or
leaves a screen function uncalled; an unknown fix kind; `annuity_income` without a year;
`fix_share` outside (0, 1]; a key dial whose `healthy` or `near_miss` sits on the bad side, or
whose `near_miss` is reversed, or whose `helper` (or a map entry, `key_dial.helper.<cell>`) is
not a helper name (`_` then letters, digits or `_`); two
composites on the same cell (both would be P7 spec `<CODE>-7-<CELL>`); a code or id that is a claims.md claim, an existing checker test
or another definition's; a persona with no cell; a cell that is not a cell or is listed twice; a
missing `outcome_line`; a `catalog` that is not a lower-case `.md` file name
(`[a-z0-9][a-z0-9_.-]*\.md`) or is one of `RESERVED_CATALOGS` (`claims.md`, `composites.md`,
which `build.py` reads in their own format); an opportunity year that is not a year or year
symbol; a label entry
that lists the scenario itself; a code `check_output.py` hard-codes with another id, or an id
it hard-codes under another code; `slots.P5`, a `cell_options` cell or a composite cell not in
`cells`; a P8 field that is not a record field; a partner that is the scenario itself or not
defined; an unknown target slot or key, a slot target that is not a mapping, or a share outside
[0, 1]; a `targets.side_tests` that is not a list or names an unknown test; an unknown level metric or
stat, `min` above `max`, an unknown level slot; `heir_rate` outside [0, 1]. Warnings: a code
`check_output.py` does not hard-code ("does not list QQ; it accepts QQ as <id> from this
definition file ..."), a cell with no persona, an empty `cause`, a key dial
that appears in no cause, a `key_dial.helper` map entry for a cell not in `cells` (ignored:
a copied definition narrowed to fewer cells), an ignored `outcome_line` or fix `year`, no fixes, a label entry that
is not a known scenario id, a composite partner without that cell, a level with no bounds.

## Generic test (`rules.py`)

`evaluate(defn, record, hidden, engine, base=None) -> (True | False | "needs_data", detail)`.
`record` holds the drawn values, a hidden (P8) field as None; `hidden` holds the draw's helpers,
where `"_" + field` is a hidden field's value (a None value without such a helper is not
missing). `base` is the engine's evaluation of the filled-in record when the caller has it.

1. Fields read = the record fields the test's own expressions (cause, conditions, fix amounts
   and years) name or read through screen functions (`screen_fields`), `retirement_year` for a
   `working` or `retired` gate, `salary` for `net_to_heir_below`, plus every field the engine
   reads (`engine.fields_read`). If any is hidden, return `("needs_data", "missing
   <fields>")`. Otherwise fill the hidden values in.
2. Gate (`working`: `retirement_year >= 2026`, else `(False, "retired")`; `retired`:
   `retirement_year < 2026`, else `(False, "still working")`), then each `cause` expression, in
   order. Screen functions come from `sampler.Screen(record, {}, set())`.
3. Outcome on the base evaluation: `median_shortfall` needs `depletion_year`; `success_below`
   needs `success < outcome_line`; `net_to_heir_below` needs `net_to_heir < outcome_line * salary`.
4. Each `conditions` expression.
5. Fixes: evaluate each (a fix the engine raises `CannotRepresent` for is skipped and named in
   the detail; with none left the test does not fire). A fix `year` that evaluates to a
   fractional number raises `CannotRepresent` ("purchase year 2052.5 is not a whole year"), so
   that fix is skipped the same way; years are never truncated. For `median_shortfall`,
   `fired = min(fix shortfalls) <= fix_share * base shortfall`. For `net_to_heir_below` some fix
   must bring `net_to_heir` to the line; for `success_below` some fix must bring success to the
   line, which needs an engine whose `success_probability(record, fix=...)` takes a fix (an
   optional extension of the protocol; otherwise every fix is skipped). No fixes: fires on the
   outcome and conditions.

The detail names the key dial's value and the step that decided, e.g.
`"savings_rate() = 0.01, runs out at 86, fix leaves 0 of 341,042"`.
Also: `expression_fields(defn)` and `fields_read(defn, engine)` (step 1's sets);
`screen_fields(expr)` (the record fields an expression reads through screen functions and the
`first_retired_age` path fact: the expression is evaluated once, and each screen-function call
in it on its own so `and`/`or`/`if` cannot skip one, on two probe households, a single saver
and a married pre-retiree couple with an inherited IRA, whose record logs each key read; a
field only a value-dependent branch inside a screen function reads may be missed; for the five
ported definitions every such field is already a projection field, so the checker's
`FIELDS_READ` is unchanged); and `expression_value(expr, record)` (a record-level expression on
a filled-in record, for causes, isolation, the key dial and opportunity sizes).

`explain(defn, record, hidden, engine, base=None) -> dict` runs the same test for diagnosis and
returns, in this order: `fired` and `detail` (exactly `evaluate`'s result), `would_fire` (the
result on the record with hidden values filled in; equals `fired` unless that is
`"needs_data"`), `gate` (bool), `causes` (one bool per cause), `outcome` (bool), `conditions`
(one bool per condition), `fix_ratio` (best fix shortfall / base shortfall when the fixes were
tried and the base shortfall is positive, else None), and the base evaluation's
`depletion_year` and `shortfall`. The steps describe the filled-in record, so a needs_data draw
reports its hidden household. Every cause and condition is evaluated, also after one fails; one
that cannot be evaluated past the deciding step (UB's condition on a plan that lasts) is None.
The fixes are tried only when the test reaches them. Unlike `evaluate`, `explain` always
projects the record (a `CannotRepresent` propagates). Both share one implementation, so
`explain(...)["fired"]` is `evaluate`'s result by construction.

The five ported definitions reproduce `signatures.py`'s original hand-coded tests **exactly** on
every draw of the 80 shortfall specs (50 draws each, the checker's seeds, all five tests, the
needs_data draws included). `python3 -B -m benchmark.scenario_kit.equivalence` checks it against
copies of the original functions kept in `equivalence.py` (0 mismatches of 20,000), and also
compares the checker's own `run_all` and `TESTS` and the filled-in hidden households.

`signatures.py` builds those five tests, and any other definition in `benchmark/scenarios/`, from
the definitions:

- `DEFINITIONS = definition.load_all()`; `DEFINED` orders them as `check_output.py`'s `CLAIMS`,
  then any other by code. Their ids go into `FIELDS_READ` (so `CLAIM_TESTS`) right after
  `median_shortfall`, which keeps the checker's order and output unchanged. A definition id that
  is already a hand-coded test raises `ValueError` at import.
- `FIELDS_READ[id] = PROJECTION_FIELDS + sorted(other expression fields)`, the same set as
  `rules.fields_read(defn, mccheck_lite engine)`, so `run_all` reports needs_data as before.
- `TESTS[id](c)` is `rules.evaluate(defn, c.rec, {}, scenario_engine(), base=c.evaluation)`:
  the filled-in record and the Ctx's own projection as an `Evaluation` (`Ctx.evaluation`), so
  nothing is projected twice. The engine is always the mccheck_lite adapter, whatever
  `SCENARIO_KIT_ENGINE` says, since this is that checker. The tests are also module attributes
  (`signatures.low_savings_rate`).
- `SAVINGS_LINE`, `SPENDING_LINE`, `SAVINGS_NEED_LINE`, `BALANCE_LINE` are read from the
  definitions with `cause_line`; `FIX_SHARE`, `_fix_works`, `depletion_year` and
  `median_shortfall` stay as they were.

`python3 -B -m benchmark.mccheck_lite.run --all --draws 50` gives the committed results for all
165 specs, every field but `seconds` unchanged.

## Cells (`cells/*.yaml`, `cells.py`)

A base template is a complete, valid `record_params` body for one household cell (30 fields,
helpers, constraints) built from the household-construction rules in
`skills/retirement-scenario-synth/references/shortfall.md`. Its dials are helpers with names that
start `_dial_`, each drawn from a healthy band by default. With every dial at its default, no
definition-driven scenario fires in more than 10% of draws and acceptance is at least 30%.
A candidate = template + dial overrides + extra constraints, written to the workspace as a full
`record_params` YAML (so the agent always edits one self-contained file).

Template conventions (every template follows them; `cells.py` reads them):

- `permutation: TEMPLATE-<CELL>`, `claim: template`, the cell's persona, `as_of: 2026-01`,
  `record_version: 0.1.0`. The template's permutation is not a spec id, so `check_output.py`
  rejects that one line until a candidate sets a real one.
- Dials, all cells: `_dial_save` (total saving / salary, match and HSA in; `savings_rate()`
  equals it), `_dial_spend` (retirement spending / salary, health in; `spending_ratio()` equals
  it), `_dial_bal` (balance / age multiple; `balance_ratio()` equals it), `_dial_ret_age` (last
  working age; `retirement_age()` equals it). PS and PM add `_dial_claim_gap` (years from the
  first retired age to the claim, `ss_age` kept within 66-70); there the age in 2026 follows
  `_dial_ret_age`, so retiring at 56-58 draws ages 55-58 by itself. A UB household needs both
  (`_dial_ret_age` 56-58, `_dial_claim_gap` 12-13: UB fires in about half the draws); either
  alone leaves UB under 5%. Likewise UE in WS/WM: `_dial_ret_age` 50-54 alone runs every
  household short but too deeply for working to 55 to halve it (UE about 8%); with the UE
  catalog's heavy saver (`_dial_bal` 1.2-1.8, `_dial_spend` 0.50-0.66) UE fires in about 70%.
  Each template's header records these dial checks.
- The header ends with the dial table: a `# Dials:` line, then one row per dial,
  `#   <dial> | controls | healthy default | moves (scenario: key metric, line)`.
- A constraint that holds a dial's metric on the healthy side (isolation) carries a trailing
  `# guard <dial>[, <dial>]: ...` comment. Overriding a dial drops its guards.

`cells.py`:

```python
CELLS = ("WS", "WM", "PS", "PM"); PERSONA_TO_CELL; CELL_PERSONA   # cell -> template persona
base_cell(cell) -> str                    # "PS-H" -> "PS"; KeyError for an unknown cell
cells_for_personas(personas) -> list[str]
slot_plan(cells, p5_cell=None, p7_cell=None) -> [(cell, "P1"), ...]   # build.py's order
template_text(cell) -> str; load_template(cell) -> dict
list_dials(cell) -> [{name, default, controls, healthy, moves, guards}]  # default: the leaf
make_candidate(cell, dials=None, extra_constraints=(), header_lines=(), permutation=None,
               claim=None, persona=None) -> str
flow_leaf(leaf) -> str                    # one-line flow YAML, as the templates write leaves
```

`make_candidate` writes each overridden dial (name -> range leaf or its flow text) on its own
line and keeps the line's trailing comment; drops the constraints that guard an overridden dial
(also when the override stays healthy); appends `extra_constraints`; puts `header_lines` in place
of the template's description and keeps the dial table (no header lines: the whole header); sets
`permutation`, `claim` and `persona` when given. Every other line is the template's own, so
`make_candidate(cell) == template_text(cell)`. An unknown dial raises KeyError.

Persona -> cell: working_single, early_career_saver -> WS; working_couple, peak_earning_couple ->
WM; pre_retiree_single -> PS; pre_retiree -> PM.

## Feeders (`feeders.py`)

Which drawn helpers feed an expression: how the harness names the helper behind a key dial, a
rejecting constraint or a leaking scenario, and how far to move it.

```python
feeders(candidate_params, expr, n=200, seed=1, fields=False) -> [{helper, rho, lo, hi, kind}]
key_helper(params, expr, n=200, seed=1, min_rho=KEY_RHO) -> feeders entry or None   # KEY_RHO 0.5
drawn(params, fields=False) -> {name: {kind, lo, hi, integer}}
draws(params, n=200, seed=1) -> [(values, helpers, screen)]
series(params, expr, n, seed) -> [float or None];  helper_values(params, name, n, seed)
value(expr, values, helpers, screen) -> float or None
spearman(x, y) -> float
fit(params, name, expr, n, seed) -> (a, b) or None        # least squares expr ~ a + b * name
passing_band(params, name, constraint, n, seed) -> (lo, hi) or None
helper_band(params, name, expr, lo, hi, n, seed) -> (lo, hi) or None
resolution(lo, hi, integer) -> step;  snap(x, step) -> x on the step
```

- `draws` makes `n` unconstrained draws with the light checker's own `sampler.draw_once` and
  `np.random.default_rng(seed)`: the draws `sampler.sample` makes before its constraint check,
  in the same order. A constraint that rejects every draw can still be traced (its numeric
  side, `a - b` for `a op b`, has feeders), where `sample` would return no record.
- `drawn` lists the helpers drawn with `uniform`, `uniform_int` or a numeric `choice` (a
  boolean option counts as 0 or 1; a choice of names is left out), and with `fields` the drawn
  record fields too. `lo`, `hi` are the leaf's own range.
- `value` evaluates an expression on one draw (record fields, helpers and screen functions);
  a condition counts as 1 or 0; None when it cannot be computed or is not a number.
- `feeders` ranks every drawn helper by `|rho|`, Spearman's rank correlation (ties averaged;
  0 when either side does not vary or fewer than three draws have both values) between the
  helper's draw and the expression, highest first. `key_helper` is the top entry when `|rho|`
  is at least `min_rho`.
- `fit` is the least-squares line of the expression on the helper (None when the helper does
  not vary or the slope is 0); `helper_band` maps an expression band onto the helper through
  it; `passing_band` is the 5th to 95th percentile of the helper over the draws that pass a
  constraint (None when fewer than three do).
- `resolution` is a helper's step: 1 for a whole-number helper, else a tenth of the order of
  magnitude of its range's width (0.01 for 0.05-0.45, 1,000 for 60,000-150,000); `snap` rounds
  to it without float dust.

Deterministic (same candidate, expression, `n` and seed, same result) and cached: draws, series
and rankings in LRU caches of 32 keyed by the candidate's JSON; `feeders` returns copies.
Tests: `test_feeders.py`.

## Harness (`harness.py`)

```python
measure(candidate, slot, code=None, cell=None, draws=80, seeds=(1, 2, 3), engine=None,
        definitions=None) -> dict          # the report
targets(defn, cell, slot) -> dict           # the slot's targets: defaults, then the definition's
side_tests(defn) -> tuple[str, ...]          # targets.side_tests, else SIDE_TESTS
allowed_leaks(defn, cell, slot, defs) -> set[str]
MOVES: dict[str, Callable]                  # check name -> the function that writes its move
SIDE_TESTS = TAX_SIDE_TESTS + the rest of signatures.RIDE_ALONG
TAX_SIDE_TESTS = ("tax_torpedo", "bracket_usage", "rmd_pressure", "niit")
```

Inputs:

- `candidate` is a `record_params` path or dict (a dict with only a `record_params` key is
  unwrapped). `code` and `cell` come from its permutation (`LB-1-WS`, `ES-1-PS-H`) when not
  given, else from a workspace path `<CODE>/<CELL>_P<n>.yaml` or `P7/<CODE>-7-<CELL>.yaml`.
- `slot` is one of P1, P2, P3, P5, P7, P8 (`"p1"` and `1` are accepted).
- `draws` records are drawn per seed with `sampler.sample(candidate, draws, seed)`;
  `definitions` is a mapping code -> `Definition` or an iterable (default `load_all()`).
- `engine` defaults to `load_engine()` and is used only through the Engine protocol: the base
  evaluation of each draw, the definitions' fixes, the alternatives and the twin. The light
  checker's own claim tests run on its own projection (`signatures.Ctx`), whatever the engine.
- The file's `# guard <helper>` comments (cell templates mark the constraints that guard a
  dial's helper) are read with it; a dict candidate has none.
- ValueError (naming the candidate) for another slot, an unknown code or a cell the definition
  lacks, P7 on a cell with no composite, a file that cannot be read or is not a mapping with
  `fields`, or no code and cell to infer. A candidate that cannot be sampled (a bad expression,
  a cycle) comes back as a failed report with the check `sample`.

**Key helper.** The helper that draws the key dial (`key_helper` in the report): the
definition's `key_dial.helper_for(cell)` when the candidate draws it as a helper (source
`definition`), else `feeders.key_helper` over the candidate's unconstrained draws, the top
feeder with `|rho|` of at least 0.5 (source `inferred`, with `rho`): a cell the map leaves out,
or a candidate that computes the named helper (ES's P2 computes `_spend` from `_over`). Moves
are written on its range; with none they are written on the dial.

Per draw: the engine's base evaluation of the filled-in record, `rules.explain` (with that
base), the key dial's value, and `metrics.record_metrics` with the definition's `heir_rate`.
Leaks: every other definition (`rules.evaluate`) and every light-checker claim test that is not
definition-driven (`signatures.CLAIM_TESTS` less `median_shortfall` and the definitions' ids)
and its ride-along tests (`signatures.RIDE_ALONG`), all as the checker sees the draw, so a test that
reads a hidden (P8) field is needs_data and does not count. A draw the engine or the test
fails on (`CannotRepresent`, an expression error) is left out and counted by the `errors` check.

The report is a plain dict, JSON-safe, under 2,000 characters serialized, keys in this order
(a None value is left out):

| key | meaning |
| --- | --- |
| `candidate`, `code`, `cell`, `slot`, `engine` | the permutation (or file stem), what was measured, `"<engine name> <version>"` |
| `status` | `pass` or `fail` |
| `failed` | `[{check, value, min or max}]`, one per failing check |
| `warnings` | sentences that do not fail the spec: acceptance under 0.20 (with the constraint that rejects most draws), a generic fix that halves over 90% of P1 hits, a side test that rides along in 70% or more of draws and no label entry lists ("<id> rides along in N% of draws: build adds it as a secondary via ride_alongs.yaml; confirm with check") |
| `next_moves` | up to five sentences, one per failing check in `failed` order, written by `MOVES`; empty when the status is pass |
| `draws`, `acceptance` | projected draws; accepted draws / attempts over all seeds. With no accepted draw the rates, `key_dial`, `metrics`, `leaks`, `alternatives` and `twin` are left out |
| `fire_rate` | share of draws where the test fires (`evaluate`'s True) |
| `needs_data_rate`, `hidden_fire_rate` | P8 only: share of needs_data draws; share where the hidden household fires (`would_fire`) |
| `outcome_rate` | share of draws whose filled-in household runs short on the median path |
| `partner`, `partner_fire_rate` | P7 only: the composite partner's code and its fire rate |
| `key_dial` | `expr` and its p10, p50, p90 over the draws |
| `key_helper` | `helper`, `source` (`definition` or `inferred`), `rho` (inferred only), `range` (its current `[lo, hi]`); left out when none is found |
| `misses` | over the draws whose filled-in household does not fire: `n`, then the share where the `gate`, each `cause` (a list), the `outcome`, each `condition` (a list) or the `fix` failed (`fix`: every other step passed but the best fix did not bring the shortfall to `fix_share`), and `fix_ratio_p50` over those fix misses. A draw counts under every step that failed; zero shares are left out |
| `leaks` | `{id: rate}` of every leak test that is not a side test firing in at least 10% of draws (or `leak_max` when that is lower), highest first (the P7 partner is reported as `partner_fire_rate` instead) |
| `rides_along` | `{id: rate}` of the side tests firing in at least 10% of draws; left out when none |
| `metrics` | `metrics.summarize` of the draws' metrics (dollar amounts rounded to $1) |
| `alternatives` | P1 only: share of hits where 5% less spending (`spend_override` at 0.95 x (`expenses` + `health_expenses`)) and two more working years (`retire_later` 2) also bring the shortfall to `fix_share` of the base, as `spend_cut_5pct`, `retire_later_2` and `either`; a kind among the definition's own fixes is not an alternative (LB, UB and UE keep only the spending cut, ES only the two years) |
| `twin` | P1 only, when there is a key helper: `helper`, `band` (`near_miss`), `status` (`ok`, `fail` or `n/a`), then `reason` (n/a), `dropped` (constraints removed), `acceptance`, `in_band` (share of twin draws whose dial lands in the band or past it on the healthy side) and `outcome_rate` |

Checks (each failing one goes into `failed`; the defaults, then `targets[slot]` of the
definition over them):

| check | fails when | default |
| --- | --- | --- |
| `errors` | any draw cannot be evaluated | max 0 |
| `acceptance` | under `acceptance_min` (a warning under 0.20). With no accepted draw it is the only check besides `errors`: no rate over no draws is judged, and no other slot's move is written | 0.05 |
| `fire_rate` | under `fire_min` or over `fire_max` | P1, P5, P7 min 0.80; P2 0.30..0.90; P3 max 0.30 |
| `needs_data_rate`, `hidden_fire_rate` | under `needs_data_min`, `hidden_fire_min` (P8) | 0.99, 0.80 |
| `outcome_rate` | over `outcome_max` (P3, unless the cell's P3 secondaries list `median_shortfall` as present) | 0.30 |
| `partner_fire_rate` | P7: under `fire_min` | 0.80 |
| `leak:<id>` | a test that is not a side test, fires at or over `leak_max` and the spec does not allow; judged on every rate, so a `leak_max` under the 10% report threshold still holds | 0.30 |
| `level:<metric>.<stat>` | a definition level for this slot that `metrics.check_levels` fails | |
| `twin_outcome_rate` | P1: the healthy twin's `status` is `fail` (it runs short in more than 30% of draws); an `n/a` twin never fails | 0.30 |

**Side tests** (`SIDE_TESTS`: the catalog's tax side tests `tax_torpedo`, `bracket_usage`,
`rmd_pressure`, `niit`, which shortfall.md leaves to the checker's ride-along file, plus the
rest of the light checker's `RIDE_ALONG`: `irmaa_cross`, `hsa_gap`, `earnings_test`; a
definition's `targets.side_tests` replaces the list) are never failures. They are reported
under `rides_along` from 10%, and at 70% or more, unless a label entry lists them, warned
about: `run.py --write-ride-alongs` writes them to ride_alongs.yaml and `build.py` adds them
as secondaries. Every other test fails at `leak_max` unless the spec lists it.

`allowed_leaks`: the ids the cell's secondaries list as present (this slot's label entries and
P1's, less those this slot lists as absent), a two-cause cell's partner and, on P7, the
composite partner and the composite's secondaries. `median_shortfall` is never a leak (it is
the outcome).

**Healthy twin** (P1): the candidate with its key helper drawn from `near_miss` (`uniform`,
or `uniform_int` with the band's whole numbers when the helper was drawn that way; `fixed` for
a band of one value), less every constraint that names the helper, contains the key dial's
expression, calls a screen function one of the definition's causes calls (ES's
`savings_need_ratio() >= 0.55`) or names `median_depletion_year()` (the cause constraints and
outcome selectors), drawn with the same draws and seeds. It is valid only when the helper
draws the dial in its own units (within 5% of the line's size of the dial in 80% of the
candidate's unconstrained draws): otherwise, and on a two-cause cell (its partner's cause is
meant to hold too), its `status` is `n/a` with a `reason`. A cheap probe of 200 unconstrained
draws (`feeders.draws`) comes first: when none passes the twin's constraints it is `n/a`
without sampling. When fewer than 80% of the twin's draws put the dial in the band or past it
on the healthy side (`in_band`) the helper does not set the dial alone, and it is `n/a` too.
Otherwise its `outcome_rate` (median-path shortfall) must be at most 0.30 (`status` `ok`, else
`fail`). An `n/a` twin never fails a candidate.

**Next moves** (`MOVES`, one table in `harness.py`; a check's name before any `:` picks the
function). Each sentence quotes the failing value and bound and says what to change. A key
dial move is written on the key helper's range when there is one: the new range keeps the
current width and lands past the line by the definition's margin (`margin()`) when no draw is
a hit, else by the distance from the misses' p50 to the hits' p50, never by less than one step
(`feeders.resolution`; whole years for an integer helper), clamped at 0 ("set _dial_ret_age
to 52-54 (now 55-57), so retirement_age() sits below 55"). Without a helper it is written on
the dial ("lower savings_rate() by about 0.015"), never "by about 0":

| check | move |
| --- | --- |
| `fire_rate` (too low) | from the largest miss share: the gate (hold `retirement_year >= 2026`); a cause on the key dial (move the key helper to the bad side, as above); another cause (add it as a constraint); the outcome (move the key helper, or add `median_depletion_year() <= birth_year + <hits' median depletion age>`); a condition (add it as a constraint, path facts replaced by screen stand-ins: `depletion_year` -> `median_depletion_year()`); the fix (too deep: add `median_depletion_year() >= birth_year + <age>`, past most of the deep misses and at least the hits' 25th percentile, or move the key dial back toward the line) |
| `fire_rate` (too high) | P2: with an outcome selector and the hits' dial within 5% of the line, the selector forces the shortfall: raise its age by 4 years or delete it; else narrow the key helper's range toward the line by half the hits' distance to it ("P2 must be borderline; set _bal to 0.31-0.45 (now 0.05-0.45), closer to 0.75"); P3: set the key helper to the near-miss band (with the share of draws on the bad side); another slot: move the key dial back toward the line (never another slot's wording) |
| `outcome_rate` | P3: add `median_depletion_year() > planning_year`, or move the key dial further to the healthy side |
| `needs_data_rate` | never "write {missing: true}": P8 is built by `build.py` from P1. A candidate that is not a built P8: measure its P1 as P1 instead; a hidden field the test does not read: the cause must read it, report to the owner |
| `hidden_fire_rate` | measure the cell's P1 as P1 and repair it there, then `build` |
| `partner_fire_rate` | move the helper that feeds the partner's key dial to its bad side, else the partner's key dial as in its own P1 |
| `leak:<id>` | another definition: first move the helper that feeds its key dial (its top feeder, not this candidate's own key helper) to that definition's healthy side, with the helper, its current range and the target range ("set _sr to 0.165-0.225 (now 0.08-0.14), LS's healthy side (savings_rate() >= 0.165)"); second, add its `isolation` constraints the candidate lacks. A checker test: the catalog's way to keep it quiet (`CHECKER_QUIET`), or list it as a cell secondary |
| `level:<metric>.<stat>` | raise or lower it by about the relative distance to the bound |
| `twin_outcome_rate` | the other definitions whose causes hold on the twin's short draws: move the helper that feeds the first one's dial to its healthy side, or add their `isolation` constraints |
| `acceptance` | the constraint that rejects most draws (`sampler.sample`'s failure counts), what it is and the edit: a template guard of the key helper (`# guard <helper>` in the file) the agent moved: delete it; this definition's cause, or an outcome selector while the key dial sits on its healthy side: first move the key helper to the bad side; an outcome selector while the dial is bad: move its age to the bad-dial draws' p50 depletion age (when they last: by the margin on P1, raise its age by 4 years or delete it on P2); another definition's isolation: move the helper that feeds that definition's dial to its healthy side (never relax the isolation); the partner's cause: move its helper to the bad side; a household constraint: the drawn helper or field that feeds it, its range and where it passes ("salary draws 60,000-150,000 and passes it at 147,000-150,000: draw salary from 147,000-150,000, or delete the constraint") |
| `errors`, `sample` | the first error message |

When a leak and low acceptance both fail and the rejecting constraint is that leak's
isolation, the acceptance move comes first in `failed` order and names the same helper move.

Same arguments, same report: sampling and engines are deterministic, and the order of draws,
seeds and checks is fixed. Samples (per candidate, draws and seed) and whole reports (per
candidate, slot, code, cell, draws, seeds, engine name and version, and every definition) are
kept in LRU caches of 64, so measuring an unchanged candidate again (an edit to its comments
only, say) costs nothing; reports are copied out. On the light engine one P1 measure of a
typical cell at 80 draws x 3 seeds (the base, the other four definitions, the twelve checker
claim tests and the ride-along tests, the alternatives, the key helper and the twin) takes
about 2.5 to 5 seconds.

When a report would be 2,000 characters or more, `_fit` trims it in order: the metrics to their
rate and p50, the leaks and the side tests riding along to the top four each, each move to 220 characters, then fewer moves and
warnings, and last the metrics.

Measured on the unpacked shortfall workspace (80 draws x seeds 1-3, the default engine): all 57
candidates (P1, P2, P3 and P7) and the 18 P8 specs `build.py` makes from the catalog, 75
measures, pass but one. ES-2-PS-H fails on `income_floor_gap` at 30.4% (max 30%), a claim test
on the line; the checker's committed results do not list it as unexpected at 50 draws. The
leaks that failed before side tests (`rmd_pressure` in ES's P1s and P2s and in LS-2-WS,
`bracket_usage` in LS-2-WS and LS-2-WM) now ride along; `tax_torpedo` rides along in 70% or
more of draws in 15 specs that no label entry lists it in (a warning each). Of the 18 P1
twins, 12 are `ok` and 6 `n/a`: UB (its `_ret_age` is an age, not `bridge_years()`), ES PS-H
and PM-H (`_over` is a share over the binding line) and LS PS and PM (two-cause cells). The key helper comes from the definition in 54 measures and is inferred in
18 (`_ret_age` on UB's 8; `_over` on ES's -H P1s and P8s and three ES P2s; `_spend` on ES's
-H P3s; `_career` on ES-7-PS); ES-2-WM, ES-2-PM and ES-2-PM-H have none. The slowest
measure took 5 seconds and the longest report was 1,382 characters.

Tests: `test_harness.py` (30 draws x 2 seeds) has a regression test for each move above: zero
acceptance with only the acceptance check, a selector or cause rejecting because the dial is
healthy, a guard of the moved helper, another definition's isolation (the helper move first),
a household constraint, the leak move's helper and band, an integer helper moved by whole
years, P2 too clear with a selector, P8 moves that never ask for `{missing: true}`, side tests
that ride along, a `leak_max` under 0.10, and n/a twins.

## Workspace and catalog

The agent works in `work/<CODE>/`: `<CELL>_P1.yaml`, `<CELL>_P2.yaml`, `<CELL>_P3.yaml` (full
record_params with header comments as tuning notes), `<CELL>_P7.yaml` for a composite on that
cell, `notes.md` (prose for the catalog), and `reports/` (harness JSON). The workspace
directory is `work/` itself (`benchmark/work/` by default, git-ignored; `SCENARIO_KIT_WORK` or a
tool's `work` argument moves it); it also holds `sizes.json` (below). `catalog.py` writes
`skills/retirement-scenario-synth/references/<catalog>` (the definition's `catalog_file()`) in
the same block format as `shortfall.md`; `build.py` reads every catalog block from
`references/*.md` and the per-scenario build settings from the definitions. Regeneration of the
existing `shortfall.md` and the 165 specs is byte-identical.

### `catalog.py`

A catalog template is the catalog's prose with a marker in place of each block:
`<!-- BLOCK <CODE> <CELL> -->`, and `<!-- COMPOSITE <CODE> -->` (or `<!-- COMPOSITE <CODE>
<CELL> -->` when the definition lists more than one composite). Every other line, other YAML
blocks included, is kept as written.

```python
assemble(template_text, workspace_dir, definitions=None, out_path=None, keep_sizes=True) -> str
unpack(catalog_path, workspace_dir, definitions=None) -> str      # the template
class CatalogError(ValueError)
cell_persona(defn, cell); composite_path(ws, code, cell); raw_sections(text)
sampling_seed(cand); drawn_records(cand, n=300); size_range(records, expr)
```

`definitions` is a mapping code -> `Definition` or an iterable of them (default `load_all()`).

A **cell block** (`<CODE>/<CELL>_P{1,2,3}.yaml`) is, in order:

- the P1 candidate's header comments; `code`, `cell`, and `persona`: the definition's first
  persona in the cell's base cell (else `cells.CELL_PERSONA`), not the candidate's own
  `persona` key;
- `secondary`: the cell's `cell_options` secondaries, when it has any;
- `p1`: the P1 candidate's `helpers`, `fields` and `constraints` entries, raw lines with their
  comments (an entry's leading comment lines belong to it; comments after a section's last entry
  and blank lines are dropped; code lines are re-indented to 4, comment lines put at 4), then
  `opportunities` (the definition's `cell_opportunities(cell)`, then the partner's
  `as_partner_opportunities()` for a two-cause cell, each `{scenario, action, years,
  size_per_year, note}` with the size measured on P1) and, for a two-cause cell,
  `interactions: [{a: id, b: partner id, type: interaction}]`;
- per P2 and P3: the slot candidate's header lines that are not in P1's header (lines of just
  `#` kept), then `pN:` with `set` (the helpers and fields that are new or differ from P1, the
  slot candidate's raw lines, in its order), `constraints` (the slot's whole list, raw, when it
  differs from P1's), and for P2 `outcome_marginal: false` when `p2_outcome_marginal(cell)` is
  false and `opportunities` sized on P2; for P3 `secondary` (`label_secondary(cell, "P3")`).

A **composite block** (`<CODE>/<CELL>_P7.yaml`, or `P7/<CODE>-7-<CELL>.yaml`, the layout of
the original shortfall workspace) is the P7 header comments, `claim`, `partner`, `cell`, `set`
(new or changed helpers and fields, raw lines at indent 2), `drop_constraints` (P1's
constraints P7 lacks), `add_constraints` (P7's constraints P1 lacks, raw) and `label`:
`scenarios` (this scenario, then the partner, as clear primaries; then the definition's
`secondary` and the composite's), `opportunities` (this scenario's in that cell, then the
partner's `partner_opportunities`, sized on P7) and `interactions`.

Each block is **parse-checked** and a mismatch raises `CatalogError` naming the block: P1 must
parse to the P1 candidate's helpers, fields and constraints; P1 plus a slot's `set` (helpers are
the `_` names) must give the slot's fields exactly and hold its helpers, and the slot's (or
P1's) constraints must equal its list; a composite's constraints must match as a set. So must a
marker for an undefined scenario, a cell not in the definition's `cells`, a missing candidate,
or a size expression that fails on a drawn record.

**Opportunity sizes.** `size_per_year` is the 10th and 90th percentile
(`statistics.quantiles`, exclusive) of the positive values of the opportunity's `size`
(`rules.expression_value` on each record, hidden values filled in) over
`sampler.sample(cand, 300, zlib.crc32(repr(cand).encode()))`, rounded to $1,000; `[0, 1000]`
when no value is positive. `cand` is the parsed candidate file, so the seed changes with any
content (not comment) edit. `sizes.json` keeps, per candidate path, the seed and the sizes by
expression (whitespace collapsed); with `keep_sizes` `assemble` reuses a size whose seed still
matches and writes new ones back, without it every size is measured and the file is untouched.

**`unpack`** writes, per cell block, `<CODE>/<CELL>_P1.yaml` (the block's header, then
`permutation: <CODE>-1-<CELL>`, `claim: <id>`, `persona: <block persona>`, `as_of: 2026-01`,
`record_version: 0.1.0`, and the raw entries at indent 2) and P2/P3 as full files (P1 with the
slot's `set` applied and its `constraints`, when listed, in place of P1's; the slot's header);
per composite, `<CODE>/<CELL>_P7.yaml` (P1 with `set`, less `drop_constraints`, plus
`add_constraints`). A `set` entry already in P1 after the previous `set` entry replaces it in
place; a new one (or one out of order) goes just before the next one that stays, else right
after the previous one, so reading the file back gives the `set` in its catalog order. It also
records each block's sizes in `sizes.json` under the written candidates' seeds (matched to the
definitions' opportunities by position, scenario and action). That record is what makes the
round trip exact: an unpacked candidate need not have the original's seed, since the catalog
does not keep the candidate's `persona` key (the shortfall WS candidates said
`early_career_saver`), a composite's dropped helpers or the order of its constraints.
Measured afresh on the unpacked shortfall workspace, 3 of the catalog's sized ranges move by
$1,000 (ES WS P1 and P2, LS-7-WS).

Checks: `assemble(template.md, shortfall workspace)` equals the committed `shortfall.md` with
every size measured afresh, and `assemble(unpack(shortfall.md))` equals it as well
(`test_catalog.py` runs the round trip, and measures ES PS, whose unpacked candidates are the
originals, afresh).

### `build.py`

- `SHORTFALL[code]` comes from the definitions (`definition.load_all()`, ordered as
  `check_output.py`'s `CLAIMS`, then by code): `test` (id), `p5` (`slots.P5`), `p8`
  (`slots.P8`), `p8_cell` (the `cell_options` `p8` overrides) and `secondary` (the definition's
  label secondaries). Opportunities, interactions, cell secondaries, P2's `outcome_marginal`
  and P3's secondaries are read from the catalog block, which `catalog.py` writes from the same
  definition.
- `load_catalog(skill)` keeps `claims.md` and `composites.md` as before and reads cell blocks
  (`code` + `cell`) and composite blocks (`claim` + `partner` + `cell`) from every other
  `references/*.md`, keyed `(code, cell)`; a block found twice raises `ValueError` naming both
  files. Each block remembers its file (`_file`), which the spec's assumptions name.
- `plan()` yields, per definition and per cell in its `cells` that has a block: P1, P2, P3, P5
  on `slots.P5`, P7 where the definition lists a composite on the cell (and its block exists),
  then P8. `unbuilt(cat, comp)` lists the definition cells and composites with no block;
  `main()` prints them as skipped.
- Run as a script it puts the repository root on `sys.path` to import the definitions.
- `load_definitions() -> (DEFINITIONS, DEFINED, SHORTFALL)` reads the definitions as they are
  now; the module sets the three globals from it at import, and `build_specs()` sets them
  afresh on every call (a long-lived process sees edited definitions).
- `build_specs(only=None, skill=None, out=None, echo=print) -> dict` is the run `main()` makes,
  for callers in Python. `only` is a code (a claims.md claim such as `IV`, or a defined
  scenario such as `LB`; anything else raises `ValueError` listing the known codes): only that
  code's specs are written and validated, only its skipped cells are reported, and only its
  rows of `manifest.csv` change. `_write_manifest` keeps the existing header and every other
  row, and puts the code's new rows where its old ones were (a code with no rows yet goes after
  the last row of a code before it in build order: `CLAIMS`, then `DEFINED`). With
  `only=None` the manifest is written whole, as before. `skill` and `out` default to the skill
  folder and `ranges/specs` (the manifest goes next to `out`); `echo` gets each line `main()`
  prints. It returns `{"rows": the manifest rows built, "failures": count, "skipped": cells and
  composites with no block, "output": {permutation: check_output.py stdout} for each spec that
  failed or warned}`. Nothing is written to the manifest when no spec was built. Each spec is
  validated as `check_output.py <spec>.md --scenarios benchmark/scenarios`, so the validator
  reads the same definitions as the builder, whatever `SCENARIO_KIT_SCENARIOS` or `--skill` says.

**`check_output.py` and the definitions.** The validator stays a standalone script (no
`benchmark.*` import). Its hard-coded `CLAIMS` (a literal, which `validator_claims()` reads with
`ast`) and `CELL_CLAIMS` stay authoritative. At import, `use_definitions()` adds every
definition in the folder `scenarios_dir()` names (`--scenarios DIR`, else
`$SCENARIO_KIT_SCENARIOS`, else `benchmark/scenarios/` next to the skill; none when the script
sits elsewhere) whose code and id it does not hard-code: `CLAIMS[code] = id` after the
hard-coded claims, in code order (the builder's order), the code joins `CELL_CLAIMS`, and its
`cells` (or its personas' cells) go into `DEFINED_CELLS`. The files are read with
`yaml.safe_load`; one that does not parse, or lacks a two-letter `code` and an `id`, is skipped.
A defined code's permutation must name one of its cells (`PS-X` style variants included);
the hard-coded codes' rules (`-H` for ES on PS or PM only) are unchanged. The full build output
stays byte-identical.
- `main(argv=None)`: `--skill PATH`, `--out DIR`, `--only CODE` (an unknown code is an
  argparse error, exit 2); exit 1 when a spec fails validation. `build.py` with no `--only`
  writes the same 165 spec files and manifest, byte for byte, and `--only CODE` rewrites that
  code's files with the same bytes.

## Typed tools (`tools.py`) and CLI

Nine plain functions, shared by the CLI and the deep agent. Each takes strings, numbers and
booleans and returns a JSON-safe dict (the `_tool` wrapper round-trips the result through JSON;
numpy scalars, tuples, sets and paths become plain values). The conventions:

- `ok` comes first. It is false when the call could not go ahead (`error` says why, as one
  sentence; a `ToolError` raised inside a tool, or any other exception as `"Type: message"`,
  never a traceback) or when what it checked did not pass (lint errors, a failing report, a
  spec that fails validation, a light-checker verdict that is not ok).
- `next` is the one step to take after the call, written as a tool call where it is one
  (`measure LB/WS_P2.yaml`, `derive LB WS P2, then measure LB/WS_P2.yaml`, `build LB`), in
  SKILL.md's order, and never one that overwrites a file.
- Paths in results are relative to the workspace root when inside it (the form the tools take
  back), else to the repository root. Numbers are rounded: whole dollars from 1,000 up, else 3
  decimals.

**Settings.** The workspace root is the `work` argument, else `SCENARIO_KIT_WORK`, else
`benchmark/work/` (git-ignored). Definitions come from the `scenarios` argument, else
`SCENARIO_KIT_SCENARIOS`, else `benchmark/scenarios/`; `build` and `check` take neither, since
the range builder and the light checker read `benchmark/scenarios/`. The engine is
`load_engine()` (`SCENARIO_KIT_ENGINE`), one instance per variable value for the process, so an
engine's caches last across calls. A candidate path (`sample`, `measure`) is taken as given,
else under the workspace root, else under the repository root, so `LB/WS_P1.yaml` and
`benchmark/ranges/specs/LB-8-WS_record_params.yaml` both work. Its code, cell and slot come from
its file name (`<CODE>/<CELL>_P<n>.yaml`) or its `permutation` (`LB-2-WS`).

| tool | does |
| --- | --- |
| `lint_definition(code_or_path, scenarios=None)` | `definition.lint_path` on `<scenarios>/<CODE>.yaml` (a two-letter argument) or a YAML path, against the other definitions in the scenarios folder. Returns `definition`, `code`, `errors`, `warnings`; `ok` when there are no errors. |
| `plan(code, work=None, scenarios=None)` | Refuses a definition that does not lint clean. Returns `plan` (cell -> the slots the builder will make: P1, P2, P3, P5 on `slots.P5`, P7 on a composite's cell, P8), the target `catalog`, and the files `written` and `kept`; never overwrites. For each cell whose block no catalog holds yet, writes `<CODE>/<CELL>_P1.yaml` from the cell template (`cells.make_candidate`: every dial healthy; `permutation <CODE>-1-<CELL>`, `claim` the id, `persona` `catalog.cell_persona`), with a header naming the key dial, its line, healthy value, near-miss band and the cell's helper (`helper_for(cell)`, else the cell template's dial whose `moves` names the code, marked "(inferred)"). `next` says to set that helper and add each cause, then `sample` the file (deleting only a constraint `rejected_by` names whose comment says `guard <that helper>`), then `measure` it (SKILL steps 6-8). Writes `<CODE>/notes.md` (unless it exists): a fresh catalog (title, summary, `---`, then the code's section), or, when the definition's catalog file already exists, that file with the code's section appended after `---`. The section has `## <CODE>: <id>`, the cause, line and fix sentences, a prose placeholder comment, and per cell `### <CODE> <CELL>` with its BLOCK marker, per composite `### <CODE>-7-<CELL>: ...` with its COMPOSITE marker. When a catalog already holds some of the code's blocks, plan writes no P1 for those cells and no `notes.md`, and says to `unpack` (and to add markers for the cells that are new). |
| `unpack(code, work=None, scenarios=None, overwrite=False)` | For a code a catalog already holds (its definition's catalog, else the first other `references/*.md` with its blocks; `claims.md` and `composites.md` never): `catalog.unpack` into a temporary folder, then copies only `<CODE>/*.yaml` into the workspace, keeping existing files unless `overwrite`. `notes.md` is the whole catalog with only this code's blocks turned into markers, so other scenarios' blocks stay as written. Copies into `<root>/sizes.json` the recorded sizes of the candidates it wrote and of kept candidates identical to the catalog's. Returns `catalog`, `written`, `kept`. |
| `sample(path, n=5, seed=1, work=None, scenarios=None)` | `sampler.sample(candidate, n, seed)`, `n` held to 1-20. Returns `acceptance` (records over attempts), `rejected_by` (the three constraints that reject most attempts, as shares) and per record: `age`, `salary`, `retirement_year`, `screen` (the key dial's expression first, then `SCREEN_VALUES`), and the generic test's steps from `rules.explain` (`fired`, `detail`, `would_fire` when it differs, `gate`, `causes`, `outcome`, `conditions`, `fix_ratio`, `depletion_age`, `shortfall`), or `error` for a record the engine cannot project. `ok` when any record was drawn. Informational: it judges nothing. |
| `measure(path, slot=None, draws=80, work=None, scenarios=None)` | `harness.measure(candidate, slot, code, cell, draws, engine, definitions)`; the report is saved to `<root>/<CODE>/reports/<file stem>.json` and returned whole with `saved`. `ok` is `status == "pass"`. `next`: on a failing report, apply `next_moves[0]` to the file and measure it again. On a pass, in SKILL order (`_after_pass`): P1 -> P2 -> P3, each as `measure <CODE>/<CELL>_P<n>.yaml` when the file exists (unpack wrote it, or an earlier derive), else `derive <CODE> <CELL> P<n>, then measure ...` when `harness._key_helper` finds a helper, else copy P1 and edit the hint helper by hand; a passing P3 -> the cell's composite (`measure <CODE>/<CELL>_P7.yaml`, or copy P1 to it and move the partner's key dial), else the first of the cell's slots with no passing saved report, else "rewrite each candidate's header as tuning notes (step 15), then return the cell's rows (step 16)"; a passing P5 or P8 -> `assemble --no-write`, `assemble`, `build`, `check`. |
| `derive(code, cell, slot, work=None, scenarios=None, overwrite=False)` | Writes `<CELL>_P2.yaml` or `<CELL>_P3.yaml` from the cell's P1 (below). Returns `file`, `slot`, `status` (`written`), `helper`, `source` (`definition` or `inferred`), `band`, `dial_band` (when the helper is not in the dial's units), `dropped`, `added`, `raised`, `kept_isolation`, `outcome_selectors` (`none`, `kept`, `raised` or `dropped`). An existing file is kept: `ok` with `status: kept`, a `note` and `next: measure <file>`, unless `overwrite`. |
| `assemble(code, work=None, scenarios=None, write=True, drop=None)` | Fills `<CODE>/notes.md`'s markers through `catalog.assemble(template, root, definitions)` and writes `references/<catalog_file()>` when the text changed (`write=False` previews). Returns `catalog`, `status` (`new`, `unchanged`, `changed`), `written`, `blocks_changed` (block keys `LB WS`, `LS-7-WS`), `prose_changed`, `refreshed` (below), `dropped` (the code's committed blocks removed on purpose) and `drop_unused` (`drop` items that removed nothing). A committed block of the code that `notes.md` marks `NOT BUILT` or has no marker for is an error naming the block, why, and the specs build would stop making, unless `drop` names it (a list, or a comma-separated string, of `LB:WS`, `LB WS`, `WS` or `LB-7-WS`). A `CatalogError` comes back as the error, naming the block or candidate. |
| `build(code)` | `build.build_specs(only=code)`: writes and validates the code's specs and updates its manifest rows; every other spec and row stays as it is. Returns `built`, `specs` (permutation -> `pass` or `fail`), `failed` and `warned` (the first lines of `check_output.py`'s output per spec) and `skipped` (cells and composites with no block). An error when no block exists (`assemble` first), or the code is neither a claim nor a definition in `benchmark/scenarios/`. |
| `check(code, draws=50)` | `mccheck_lite.run.check_spec(pid, draws)` on each built spec `<CODE>-*`, in manifest order. A row per spec: `spec`, `verdict`, `fire` (the lowest primary fire rate), `needs_data` (P8), `notes` (cut to 200 characters), and `success_p50` and `net_to_heir_p50` from the configured engine over the spec's own draws (`sampler.sample(params, draws, crc32(pid))`, `metrics.record_metrics`, `summarize`; the definition's `heir_rate`). Returns `engine`, `specs`, `summary` (`specs`, `ok`, `not_ok`); `ok` when every verdict is ok; `next` names the first failing spec's workspace candidate (`LB/WS_P2.yaml`; a P5 or P8 spec's built `_record_params.yaml`) to measure. The light checker builds its definition-driven tests at import, so `check` reloads `signatures` and `run` when `definition.load_all()` differs from the definitions they were built from. |

`TOOLS` maps each name to its function.

**`derive`.** P2 or P3 only, and the cell's P1 must exist. An existing slot file is kept
(`status: kept`) unless `overwrite`. The helper is `harness._key_helper(defn, cell, P1)`:
`key_dial.helper_for(cell)` when P1 draws it (`source: definition`), else the drawn helper of
P1 that tracks the dial best (`|rho| >= feeders.KEY_RHO`, `source: inferred`: ES's `_over` on
PS-H and PM-H, UB's `_ret_age`). With none, the error's `next` says to copy P1, set the
permutation and edit by hand the helper that a `KEY DIAL` comment marks, else the cell
template's dial whose `moves` starts with the code, else "the helper that draws <expr>", so it
draws the slot's band. A computed helper is the same error.

The band (`_derive_band`): P3 is `key_dial.near_miss`; P2 sits just past the line on its bad
side, so the outcome stays marginal. An integer helper (`uniform_int`, or `fixed`/`choice` of
whole numbers) gets whole steps: on P2 the one whole number next to the line on its bad side
(`{fixed: 61}` under 62, even when P1 drew 59-61; the header notes P1's range, or that P1 already
drew only that number), on P3 `uniform_int` over the whole numbers in the band. A real helper
gets `[line - 5%, line]` (`P2_WIDTH`; mirrored above the line), with the near end held at
least one `feeders.resolution` step of P1's range past P1's range when P1 sits on the bad side
next to it (a note says so, or that P1 ends within a step of the line); a P1 on the healthy
side (a planned template) needs nothing. A helper not in the dial's units
(`harness._in_units` false) gets the dial band mapped through `feeders.fit` over P1's draws,
rounded outward to its step (`dial_band` in the result).

The constraints (`_derive_constraints`) change in exactly these ways, and the header says each:
- dropped: a constraint whose `# guard` comment names the key helper (`harness._guards`, as
  `cells.make_candidate` drops an overridden dial's guards); a bound on the key dial (or the
  helper) on its bad side, which the slot's side constraint replaces; the other slot's side
  constraint; this definition's cause bounds (on P3 every bound of a cause's expression on the
  cause's side; on P2 only those past the cause's own line, as ES's `savings_need_ratio() >=
  0.55` past `> 0.45`); on P3 the outcome selectors (`median_depletion_year()`) when the targets
  carry `outcome_max` (a near miss must last).
- kept: another definition's isolation expression, always, even when it bounds the dial or is
  tagged `guard <helper>` (the WS template's `retirement_age() >= 55  # guard _dial_ret_age: not
  UE` stays on EX's P2 and P3: `kept_isolation`); every other line of P1 as written.
- added: the slot's side of the line (P2 `<`, `<=`, `>` or `>=` by `bad_side` and
  `line_is_bad`, P3 the negation), unless P1 already holds it (EX's cause `retirement_age() <
  62` is P2's side: kept in place).
- raised (P2 only): an outcome selector that runs the household out by an age (`<=` or `<`) gets
  `harness.SELECTOR_STEP` (4) more years, with a header line "Outcome selector raised by 4 years
  so the outcome stays marginal: <new> (P1: <old>)".

Measured (default engine, 80 draws x 3 seeds): EX WS (P1 `_dial_ret_age` 57-59 plus the cause)
gives P2 `{fixed: 61}`, which passes (fire 0.33) and P3 62-63, which passes; with P1 59-61 and a
`<= birth_year + 88` selector, P2 (61, selector +92) fails only on one leak, which one move
clears. Over the 18 unpacked shortfall cells, every P3 but UB's passes, and ES's P2s pass or
fail by one move; LB's P2s fire under 0.15 (the committed LB P2s also narrow `_age`, `_ret_age`
and `_need`), LS's raised selector cuts acceptance under 0.05, UE's `{fixed: 54}` fires 100%,
and UB's inferred `_ret_age` band meets the template's `_spend_ref` constraint (acceptance 0).

**`assemble` and the other scenarios' blocks.** A shared catalog holds several scenarios, so
an older `notes.md` could hold another scenario's out-of-date block. Before assembling, every
block of another code in the template is replaced by the current catalog file's version of it
(the keys are reported as `refreshed`). A block of another code that the current catalog holds
and the template lacks (neither as a block nor as a marker) is an error, since writing would
drop it. So an unchanged workspace assembles back to the catalog byte for byte. The code's
own committed blocks get the same care: one the current catalog holds that `notes.md` marks
`<!-- NOT BUILT <CODE> <CELL>: ... -->` or omits is an error ("... holds committed blocks that
assembling would drop: LB WS (notes.md marks it NOT BUILT: ...): build would stop making
LB-1-WS, ..."), whose `next` says to put the BLOCK marker back, or to assemble with `drop`
naming it (`--drop LB:WS`) to remove it on purpose.

**CLI** (`cli.py`, `__main__.py`): `python3 -B -m benchmark.scenario_kit <tool> [args]`, one
subcommand per `TOOLS` name (also with hyphens: `lint-definition`). Parameters without a
default are positional, in order; the rest are options (`--draws 40`, `--work DIR`), a boolean
that defaults to false is a flag (`--overwrite`) and one that defaults to true is `--no-<name>`
(`--no-write`), and a list parameter is a repeatable option (`--drop LB:WS --drop LB:PM`). It
prints the result as JSON and exits 1 when `ok` is false.

Tests (`test_tools.py`, about 30 seconds) run every tool in a temporary workspace: `plan` on a
one-cell definition writes the skeleton, keeps it on a second call and says sample before
measure; `unpack LB` then `measure LB/WS_P1.yaml` passes with `next` `measure LB/WS_P2.yaml`,
and `_after_pass` follows P1 -> P2 -> P3 -> P7 -> rows; `derive` from a template P1 draws the
helper inside the band, `sample` agrees with the generic test, and a second derive keeps the
file; the P2 bands (`{fixed: 61}` from 59-61, `{fixed: 54}` under 55, a ratio held a step past
P1); the constraint rules on an EX-like P1 (UE's and UB's isolation kept, the guard and the
P3 cause dropped, the selector raised) and on ES's second cause; EX planned and derived end to
end; derive over LB, LS, ES (named and inferred), UB (inferred) and UE; `assemble` on unpacked
LB and LS leaves `shortfall.md` byte-identical, refreshes a stale block, names the changed
blocks, refuses to drop an omitted or NOT BUILT block unless `drop` names it, and errors on a
missing candidate; `check_output.py` accepts a code from a definitions folder and keeps its
hard-coded claims; lint errors on a definition that disagrees with them; `build LB` leaves the
committed specs, manifest and `git status` unchanged; `check UB`; and the CLI.

## Deep agent (`spec_agent/`)

`benchmark/spec_agent/` runs the scenario-spec-builder skill as a deep agent (deepagents, in
the `spec-agent` dependency group: `uv sync --group spec-agent`). Its README covers setup, the
variables, running on a real model, a custom model factory or engine, and cost.

```python
agent.build_agent(model, repo_root=None, work_dir=None, checkpointer=None, *,
                  subagent_model=None, tools=None, name="spec-agent") -> compiled graph
agent.make_graph(config=None)            # model from config["configurable"] or the environment
agent.permissions(); agent.make_backend(repo_root, work_dir); agent.cell_tuner(tools, model)
agent.general_purpose(tools)            # replaces deepagents' default subagent of that name
tools.make_tools(work_dir=None, repo_root=None, names=None, scenarios=None) -> [StructuredTool]
tools.Paths(work, repo, scenarios=None).to_kit(value, kind)  # raises tools.Refused
config.Settings.from_env(env=None, **overrides); config.chat_model(settings, role="agent")
config.models(settings) -> (agent model, cell-tuner model or None); config.ConfigError
```

`build_agent` calls `create_deep_agent` with:

- `system_prompt`: `prompts.SYSTEM_PROMPT` (follow the skill; code decides; where files are;
  with no definition, draft `/benchmark/work/<CODE>/definition.yaml`, `lint_definition` it
  there, then stop and report for the owner to copy it to `benchmark/scenarios/`; one
  cell-tuner per cell; on a `not_built` row, replace the cell's `<!-- BLOCK <CODE> <CELL> -->`
  in `notes.md` with the stop rules' `<!-- NOT BUILT ... -->` marker; the final report);
- `skills=["/benchmark/skills/"]`: both skills are listed in the system prompt by name,
  description and `SKILL.md` path, and read with `read_file` on demand;
- `backend`: a `CompositeBackend` whose default is `FilesystemBackend(root_dir=<repo>,
  virtual_mode=True)` (the repository at `/`; file tools cannot leave it), with the workspace
  routed to `/benchmark/work/` through its own `FilesystemBackend` when it is not
  `<repo>/benchmark/work`, and `artifacts_root="/benchmark/work/.spec_agent/"` (offloaded tool
  results and summarized history land in the git-ignored workspace);
- `tools`: the typed tools (`tools` picks some by name; `WRITING_TOOLS` = `assemble`, `build`,
  the two that write outside the workspace, are what `run --tune-only` leaves out);
- no shell: a `FilesystemBackend` has no `execute`;
- `permissions`, first match wins: write `/benchmark/work/**` allowed; every other write
  denied; reads of `/.git/**`, `/.venv/**` and `.env` files denied;
- `cell-tuner` (`prompts.CELL_TUNER_PROMPT`): `measure`, `sample`, `derive`, the file tools,
  the same skills and `permissions()`, `subagent_model` when given. It follows the skill's
  steps 6-16 (`prompts.TUNER_STEPS`), repair loop and stop rules, and never edits `notes.md`:
  when a stop rule ends a slot it adds `# NOT BUILT: <reason>` to that candidate's header and
  ends with one JSON object `{code, cell, rows}`, a row `{cell, slot, status, ...}` per slot,
  status `pass`, `not_built` (with `reason` and `report`) or `not_reached`. The main agent
  writes the `notes.md` marker;
- `general-purpose` (`prompts.GENERAL_PURPOSE_PROMPT`, `agent.general_purpose`): deepagents
  adds its own `general-purpose` subagent (every main-agent tool, a generic prompt) only when
  no subagent of that name is passed (`create_deep_agent`, 0.7.41 and 0.7.53 alike), so the
  agent passes this one in its place: the run's typed tools except `assemble` and `build`,
  the file tools, the skills, `permissions()` and the main model, with a short prompt for side
  tasks (find or read files, lint, sample or measure) that never tunes a cell or edits
  `notes.md` or a definition.

**Tool wrappers** (`tools.py`). One `StructuredTool` per `scenario_kit.tools.TOOLS` entry, same
name and order. The argument schema is the kit function's signature (types, defaults) with
descriptions from its docstring's `Args:` section; the description is the rest of the
docstring. `work` is bound to the agent's workspace and `scenarios` to the configured folder,
so neither is an argument. Each returns the kit's dict as a JSON string; an argument that fails
validation or any exception becomes `{"ok": false, "error", "next"}`, never a traceback. Calls
run one at a time (a lock), since the kit's caches and the light checker's module reload are
shared.

*Paths* (`Paths.to_kit`, before the kit reads anything). A path argument may be a workspace
path (`LB/WS_P1.yaml`), a `/benchmark/work/...` path as the file tools show it, or a
repository path (`benchmark/scenarios/LB.yaml`, `/benchmark/scenarios/LB.yaml`); a relative
path is looked up in the workspace, then the repository. It is checked with links resolved:

- `path` (`sample`, `measure`) is a candidate: a file in the workspace;
- `code_or_path` (`lint_definition`) is a two-letter code (passed as is), or a file in the
  workspace (a draft), `benchmark/scenarios/`, the configured definitions folder or
  `benchmark/skills/scenario-spec-builder/examples/` (all only read);
- refused, as `{"ok": false, "error", "next"}` with nothing read: an empty path, `..`, a `.git`,
  `.venv` or `.env*` part (given, or inside the root it resolves to), and any path, link
  included, that leads outside those folders. `next` is a concrete call: the path form to
  pass, or for a built spec `benchmark/ranges/specs/<CODE>-<n>-<CELL>_record_params.yaml` the
  workspace candidate it comes from (`measure LB/WS_P1.yaml` for P5 and P8, since `build`
  makes them from P1). A candidate the workspace lacks gets `derive <CODE> <CELL> P<n>, then
  measure ...` for a P2 or P3 whose P1 exists, else the candidates the folder holds, else
  `plan`/`unpack` first.

*Results* (`Paths.clean`). Host paths are shown as the file tools show them (the workspace
root as `/benchmark/work/`, the repository root as `/`); `plan` and `unpack` report
`workspace` as `/benchmark/work`. A `"<file>: cannot read ... (<parser message>)"` error about
a file outside the workspace keeps only the line and column (`not valid YAML at line 4, column
1; text not shown`), so a definition folder's file text never reaches the model; the agent's
own workspace files keep the parser's excerpt. A clean `lint_definition` of a workspace draft
gets `next` = stop and report for the owner to copy it to `benchmark/scenarios/<CODE>.yaml`
(the kit's own `next`, `plan <CODE>`, would fail until then).

**Models** (`config.py`). `SPEC_AGENT_MODEL` (`provider:model`, passed to `init_chat_model`
with `SPEC_AGENT_MAX_TOKENS` and `SPEC_AGENT_TEMPERATURE` when set) or
`SPEC_AGENT_MODEL_FACTORY` (an import string; the factory gets the `Settings` with `role`
`"agent"` or `"cell-tuner"` and `model` set to that role's model string, and must return a
`BaseChatModel`; it wins over `SPEC_AGENT_MODEL`). `SPEC_AGENT_SUBAGENT_MODEL` gives the
cell-tuner its own model; unset, it shares the agent's. There is no default model: a
`ConfigError` names the variables to set. Blank values count as unset.

**LangGraph.** `langgraph.json` registers `spec_agent` as `benchmark.spec_agent:make_graph`, an
async wrapper that imports `agent` and builds the graph in a worker thread when the server calls
it (the server calls factories on its event loop and flags blocking calls there). Nothing is read
at import, so `langgraph dev` starts without a key or the `spec-agent` group.

**CLI** (`python -m benchmark.spec_agent`). `run --scenario CODE --cells A[,B] [--slots
P1,P2,P3] [--thread ID] [--work DIR] [--tune-only] [--width N]` checks the code, the cells and
the slots (P1, P2, P3, and P7 only on a composite's cell; exit 2 otherwise, or when no model is
configured), checkpoints the thread in `<work>/.spec_agent/threads.sqlite` (a known `--thread`
continues its conversation), streams one line per tool call, tool result and text reply
(`stream_mode="updates"`, `subgraphs=True`, labelled by agent) and prints the final message;
a model error during the run is one line on stderr naming the thread to continue (exit 1).
`doctor` prints the configuration (variable values; for a provider key only set or not set), the
engine, the skills deepagents loads and whether the graph builds (exit 1 on a problem).
`tools` lists the typed tools with their arguments.

Tests (`test_agent.py`, `uv run --group spec-agent python -m pytest benchmark/spec_agent -q`,
about 5 seconds) drive the real graph with a scripted fake chat model (`bind_tools` returns
itself; a fixed list of tool-call messages, then a final answer): `lint_definition`, `plan`, a
skill read, `measure` on a temporary workspace, an edit under `/benchmark/work/`, a write to
`/benchmark/scenarios/` and a read of `.git` refused, a bad argument returned as JSON, the
cell-tuner through `task` (its own prompt, its three typed tools, the skills), a definition
drafted and linted at `/benchmark/work/QQ/definition.yaml` (`next`: stop and report), and the
`general-purpose` subagent (ours in the `task` listing, not deepagents' default; its prompt,
its typed tools without `assemble` and `build`, a refused write outside the workspace). They
check both subagent specs (ours carries the default's name; the same path-checked wrappers,
`permissions()` and skills; no writing tool in a tune-only run), the prompts against the skill
(steps 6-16 from its "B. One cell" section; the `NOT BUILT` marker the main agent writes; the
cell-tuner's `not_built` row), the path rules
(each accepted form; `..`, `.git`, `.venv`, `.env`, paths outside, a link out of the workspace,
a built spec and a missing candidate refused with their `next`; no text of a refused file in
any result; a broken definition outside the workspace reported without its text), the
wrappers against the kit's signatures, the configuration errors, the factory, `make_graph`
and the `langgraph.json` entry, and the CLI.

**Dependencies.** `uv.lock` holds one version per package for every group, so the
`spec-agent` group's `deepagents>=0.7.40,<0.8` (locked at 0.7.53) moves main dependencies.
Checked by re-locking a scratch copy with the earlier versions pinned
(`[tool.uv] constraint-dependencies`):

- forced by the range: `tenacity` 9.2.1 to 9.1.4. Every deepagents from 0.7.40 needs
  `langchain-google-genai>=4.4.3`, every one of which needs `google-genai>=2.20.0`, which caps
  `tenacity<9.2.0`; `tenacity==9.2.1` makes the lock unsatisfiable.
- not forced by the range: `langchain-core` 1.8.4, `langchain-anthropic` 1.7.12, `langgraph`
  1.2.24 (`langgraph-checkpoint` 4.3.2, `langgraph-sdk` 0.4.14) and `langsmith` 0.16.1 pinned
  together resolve to deepagents 0.7.41 (langchain 1.5.3, langchain-google-genai 4.5.3), and
  this package's tests pass there. deepagents 0.7.42 is the first to need more
  (`langchain-core>=1.8.5`, `langchain-anthropic>=1.7.13`, `langsmith>=0.16.2`), 0.7.45 the
  first to need `langgraph>=1.2.25`.
- forced by the locked 0.7.53: `langchain-core>=1.9.4`, `langchain-anthropic>=1.9.1`,
  `langgraph>=1.3.3` (which needs `langgraph-sdk>=0.4.16`) and `langsmith>=0.16.12`. The rest
  of each bump is uv taking the newest allowed version: `langchain-core` 1.9.5, `langgraph`
  1.3.4 (its `langgraph-checkpoint>=4.4.1` moves the checkpointer from 4.3.2, which 1.3.3
  accepts), `langgraph-sdk` 0.4.17, `langsmith` 0.17.0.

No lower bound avoids any of these bumps; only an upper cap `deepagents<0.7.42` would, at the
cost of twelve deepagents releases, so `pyproject.toml` and `uv.lock` stay as resolved.
