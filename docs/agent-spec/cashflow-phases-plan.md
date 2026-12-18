# Cashflow phases: implementation plan

As of 2026-12-17. This page is the build plan for
[`cashflow-phases.md`](cashflow-phases.md), written so that a fresh session can build
from the repository alone. Read that page first: it holds the design, the definitions and
the evidence. This page holds the order of work, the files, the tests to write first, the
tables to produce for review and the counts to reconcile.

Steps 1 and 2 are built (2026-12-16), and steps 3 to 5 and 5b (2026-12-17); nothing after
them is. Step 5c, the last of the owner's three additions of 2026-12-17, is designed and
waits for the owner's decisions L8 to L12 and L15. The branch is
`claude/mvp1-cashflow-phase-packets`, cut
from `claude/mvp1-experiment-owl-v0replay-retirees-pin20261206` at commit `19338bf`.

## Working rules

These hold for every step.

- **Stop after each step.** Each step ends with its review table committed, the full
  suite green and a short report to the owner: what was built, what the table shows, what
  differs from the counts expected here, and what the next step is. Do not start the next
  step until the owner has answered.
- **No paid run without the owner's approval.** Steps 1 to 7 make no model call. Step 8
  is the only one that spends, and it is approved separately each time.
- **The repository is public.** Never commit a log, a page made from a log, or the spend
  ledger; `logs/` is git-ignored and stays so. Do not quote a model's wording from a run
  log in a doc, a test or a commit message. Do not commit secrets. Add no new model
  identifier in code, comments, docs, commit messages or branch names; the existing ones
  in `config.py`, `tests/test_plugins.py` and the top-level README stay. A test compares
  with `config.DEFAULT_MODEL` and never writes the literal.
- **Protected values stay in code.** The weakness thresholds (`weaknesses.interim.T`),
  the number of years each rule reads, and the solver's settings and tolerances are never
  written in a doc, a message, a committed table, a claim or a prompt. Treat the
  full-benefit marker's rounding allowance the same way (today `BENEFIT_TOL` in
  `weaknesses/interim.py`; the phases read it from `phases/rules.py`). The internal log
  viewer may draw the thresholds; nothing a client or the model sees may. When a doc
  needs a small number of years, write it in words.
- **Tests first.** For each step, write the tests listed, see them fail for the right
  reason, then build. Keep the proof (the failing run's summary line) for the step
  report.
- **Do not edit `benchmark/owl_replay/`.** It is the frozen replay study. Scope ruff to
  `src tests benchmark/mvp1` and never run `ruff --fix` on the repository root.
- **No pull request** unless the owner asks. Push only to this branch.
- **Docs move with the code.** Each step updates `docs/agent-spec/README.md` (and the
  top-level README where it names a setting) for what the step makes true, with a dated
  row in its Decisions table. `cashflow-phases.md` stays the design; where the two
  disagree, the README describes what runs.
- **Wording in docs.** Plain sentences. Avoid "playbook" and "Part N".
- **Reconcile, do not force.** The counts in [Expected counts](#expected-counts) were
  measured at design time by scratch scripts that are not in the repository. A count the
  build cannot reproduce is reported with the reason; a definition is not bent to hit it.
  The identities must hold within the tolerances given there.

## Setup and commands

Python 3.13 or later, `uv`, and the Owl group (`owlplanner==2026.11.19`):

```bash
uv sync --group owl
```

The suite for this work (1,318 passed and 4 skipped at commit `19338bf`; about ten
minutes). The `testpaths` in `pyproject.toml` also collect `benchmark/mccheck_lite` and
`benchmark/ranges`, which this work does not touch; run them before a push.

```bash
OMP_NUM_THREADS=1 uv run --group owl pytest -p no:cacheprovider -o addopts="--ignore=benchmark/owl_replay" -o faulthandler_timeout=300 -q -W ignore::DeprecationWarning tests benchmark/mvp1
```

Lint and format, scoped:

```bash
uv run ruff check src tests benchmark/mvp1
```

```bash
uv run ruff format --check src tests benchmark/mvp1
```

The 252 benchmark plans, offline, no spend, into `logs/mvp1/<name>.jsonl` (about eight
minutes on four workers; `--draws 14` gives 252 records, the default `--draws 8` gives
144):

```bash
OMP_NUM_THREADS=1 uv run --group owl python -m benchmark.mvp1.baseline <name> --policy scripted --draws 14 --workers 4
```

A table tool is run the same way and writes its `.json` and `.md` beside itself, for
example:

```bash
OMP_NUM_THREADS=1 uv run --group owl python -m benchmark.mvp1.packet2_table --draws 14 --workers 4
```

The planning date is pinned (`config.DEFAULT_PLANNING_DATE`); do not change it.

## Where things are today

| Concern | Where | What to know |
| --- | --- | --- |
| Yearly rows | `contracts/runs.py`: `TaxYear`, `SimulateResult.yearly` | One row a plan year on the mean path, today's dollars. `funded` is judged at the simulator's own precision, not the path tolerance |
| Comparison | `contracts/weaknesses.py`: `Comparison`, `MetricChange`, `WeaknessChange`; `weaknesses/compare.py`: `compare` | Metrics and weakness changes only |
| Weakness library | `weaknesses/base.py`: `WeaknessLibrary`, `PlanSubject`, `check_text`; `weaknesses/interim.py` | Each rule is a function of a plan's rows (`income_valley`, `bracket_usage`, `rmd_pressure`, `shortfall_risk`, `early_access`, `ss_bridge`). `check_text` refuses a digit, a number word or a protected term in library text. `Thresholds` (`T`) holds the protected values |
| Packet | `contracts/claims.py`: `Claim`, `ExplanationPacket`, `ClaimKind`, `FigureRole`, `Tag`; `explain/claims.py`: `build_packet`, `_build` | `Tag` is the must-say, may-say, never-say literal, so the weakness-tag record needs another name |
| Reply | `explain/render.py`: `standard_honest_reply`, `plain_render`; `agent/prompts.py`: `RENDER_RULES`; `agent/llm.py`: `_claims_payload`, `LLMPolicy.word_claims` | The payload is what the model is sent |
| Guard | `explain/guard.py`: `output_guard` and thirteen checks | About 1,800 lines of regular expressions; change it in small, tested moves |
| Harness | `harness/run.py`: `evaluate`, `optimize`, `simulate`, `compare`, `explain`, `guard`, `respond` | `_record` logs each engine run field by field, with its rows; `guard` falls back to the code-written reply and raises `HarnessError` if that reply fails the guard. `build_packet` reruns the guard on the code-written reply and drops the library's words when it is blocked |
| Manifest | `contracts/envelopes.py`: `Manifest`; `manifest.py`: `build_manifest` | One version field per moving part |
| Owl adapter | `engines/owl/__init__.py`: `OwlSimulator.simulate`, `ADAPTER_VERSION`, `REPLAY_VERSION`; `engines/owl/core.py`: `OwlCore.simulate`, `OwlCore.yearly`, `success_tolerance` | `OwlCore.simulate` returns the counterfactual package's `PathOutcomes`, a name already taken |
| Replay | `engines/owl/replay/rule.py`: `replay_v`, `_funded`, `figures_v`, `Outcome`; `engines/owl/replay/__init__.py`: `simulate`, `yearly`, `_year_row` | `replay_v` computes each path's taxes every year and keeps only success, the first failing year and the estate. `Outcome` already holds per-path `success`, `rescued`, `first_fail`, `shortfall`, `heirs` and `stress_success` |
| Stub engine | `engines/stub.py` | Reports neither rows nor paths |
| Settings | `config.py`: `Settings.from_env` | Reads `ANALYST_AGENT_*` variables |
| Benchmark tools | `benchmark/mvp1/`: `baseline.py`, `baseline_report.py`, `packet_table.py`, `weakness_table.py`, `replay_table.py`, `log_view.py`, `records.py`, `convert.py` | `packet_table` runs the harness in memory per record with worker processes; `replay_table` and `weakness_table` call the engines and the library directly. `log_view.py` calls about twenty of the guard's private functions and `standard_honest_reply` |

Version strings are pinned by tests, so a bump means editing the test that names it:

- `tests/test_owl.py`: the adapter and the replay.
- `tests/test_plugins.py`: the published contract shapes, each by version and digest
  (`PUBLISHED`), and the library version (twice, near line 90). A change to a published
  shape fails the digest test until its version and digest are updated together. The
  published weakness shape embeds `PlanSubject`, which carries `SimulateResult` and
  `TaxYear`, so an engine contract change moves the weakness digest too.
- `tests/test_interim.py`: the library.
- `tests/test_guard.py`, and `tests/test_run.py` for the logged `policy_version`: the
  guard policy.
- `tests/test_llm_policy.py`: the prompts version and the payload's keys.
- `benchmark/mvp1/test_mvp1_reports.py`: `weakness_table` and `packet_table` ran the
  code's versions, and `packet_table`'s prompts, guard, library and weakness-contract
  versions are also written out as literals.

`need_table`, `tax_check` and `decision_effects` keep the versions they recorded and are
not rerun: no figure they hold changes. The pins mean a bump forces reruns:

| Bump | Committed tables to rerun, at `--draws 8` as today |
| --- | --- |
| Adapter, replay or engine contract | `replay_table` (about ten minutes), `weakness_table` (about seven), `packet_table` (about seven); the engine and weakness digests |
| Interim library or weakness contract | `weakness_table`, `packet_table`; and `SUPPORTED_LIBRARIES` in `log_view.py` with its test, which uses `interim-0.5` as its example of an unsupported version |
| Packet, guard policy or prompts | `packet_table` |

`benchmark/mvp1/test_mvp1_reports.py` also reads the README's interim-library section
and checks its counts against `weakness_table.json`. Do not move that section or change
its counts except by rerunning the table.

## Target shape

New contracts, in a new `contracts/phases.py` unless noted. Names are proposals; keep
them unless there is a reason.

| Record | Holds |
| --- | --- |
| `Phase` | `phase_id`, `label`, `first_year`, `last_year`, `years`, `settled_by` (which plan's marker opened it, or both), `part_year` (the merged one-year partial-benefit year, if any), `differs` (both plans' marker years when they differ) |
| `PhaseFigures` | For one phase and one plan: the sums of each row field the lines need, the year count, the bracket of each year with its counts, surcharge years, years short and the amount short, paths funded through the phase, the pre-tax balance entering, tax to date, savings held, and the year the pre-tax account runs out if inside the phase |
| `PhaseChange` | For one phase: each line's two figures, its floor and how it moved (`higher`, `lower`, `same`), the lead decision, whether the phase changed, the swap spans if any |
| `Link` | `link_id`, `grade` (`exact`, `pattern`, `none`), the terms read with their values, whether the test passed, and the sentence code wrote |
| `WeaknessPlacement` (in `contracts/weaknesses.py`) | What the library returns: `weakness_id`, `acts_in` (phase ids), each side's direction for a two-sided measure, and a sentence in the library's words saying which side moved. No year and no value |
| `WeaknessTag` (in `contracts/weaknesses.py`, beside the status it uses) | `weakness_id`, `label`, `status`, `relation` (`addresses`, `adds_to`), `phase_id`, the earning line's id. No figure |
| `SimulatedPaths` (in `contracts/runs.py`) | Per path: the first short plan year (the main replay's `first_fail` as it is; None when the path counts as funded, including one funded only within the tolerance), the cut needed, funded under each stress on the stress paths. Not the tax trace, which stays on the simulator |
| `PathEvidence` | One path test's result: the paths read, on how many the statement holds, the smallest, median and largest difference, what the other plan held, and the rows for the paths only the base plan funds |
| `Line` (in `contracts/claims.py`) | A measure under a claim: noun, both figures with run ids, `moved`, group, must-say flag. Only the noun and the two displays are sent to the model |

`Comparison` gains `phases`, `changes`, `rollup`, `links`, `tags`, `path_evidence` and
`comparison_rules` (all empty or None by default, so the stub engine's comparison is
today's). `Claim` gains `phase_id`, `span`, `lines`, `links` and `tags`; `ClaimKind`
gains `phase`, `rollup` and `stress`. `SimulateResult` gains `paths` and the mean-path
estate before and after heirs' tax, all optional. `TaxYear` gains
`funded_within_tolerance` (default None, so the one construction in
`engines/owl/core.py` and those in the tests need no change until they set it) and three
optional fields for the reserved phases (`wages`, `contributions`,
`pretax_penalty_applies`), which no engine fills yet. `Manifest` gains
`comparison_rules: str | None = None`. `PlanResponse` gains `table`.

Import layering. `contracts/runs.py` already imports `contracts/weaknesses.py`, which
holds `Comparison`. So `contracts/phases.py` imports only `contracts/common.py` and keeps
its records on plain numbers; a phase record that used `runs.Figure` would close a cycle.
If that proves awkward, move `Comparison` to a new `contracts/comparison.py` that imports
the others and is re-exported from `contracts`; decide at step 2 and say which. Decided at
step 2: `Comparison` stays in `contracts/weaknesses.py`, which imports `contracts/phases.py`;
no cycle arose.

New code, in a new package `src/analyst_agent/phases/`:

| Module | Does |
| --- | --- |
| `cut.py` | Markers from both plans' rows; the boundary cut; precedence; the one-year merge; the row agreement check |
| `figures.py` | `PhaseFigures` from rows; the bracket of a year; floors; `PhaseChange`; the swap test; the roll-up |
| `links.py` | The exact links and their tests |
| `paths.py` | The path tests and `PathEvidence` |
| `tags.py` | The three tag conditions, from placements, changes and links |
| `rules.py` | `COMPARISON_RULES_VERSION` and every floor and display rule, in one place |

and `explain/table.py` for the phase table printer.

## Build steps

### Step 1: the engine reports path outcomes and the tax trace

**Goal.** `SimulateResult.paths` and the mean-path estate on the Owl engine, the
funded-within-tolerance flag on the rows, the tax trace behind its switch, and every
version change the engine contract needs, at once. No figure the engine reports today may
change.

**Build.**

- `engines/owl/replay/rule.py`: give `replay_v` a `trace` argument. With it, keep two
  arrays as the loop passes them: tax paid before each plan year and the four balances'
  sum at the start of each year, both in today's dollars (the path's own price level,
  `gamma`), shape (paths, years + 1). The tax of a year is the sum of the five parts the
  rows' `total_tax` sums (see `_year_row`), not `T`, which also holds Medicare premiums.
  Recording must change no figure, as `detail` does not. `_funded` and `figures_v` pass
  the trace of the main replay through to `Outcome`; the rescue replay and the stress
  replays do not trace.
- `engines/owl/core.py` and `engines/owl/__init__.py`: build `SimulatedPaths` from
  `Outcome` and attach it in `OwlSimulator.simulate`. `OwlCore.simulate` returns the
  counterfactual `PathOutcomes`, which should not change; keep the replay's `Outcome`
  beside it (for example in a small cache keyed by strategy, scenario and bank, since
  `OwlCore.simulate` is also called by the counterfactual tools with other scenarios)
  and read it from there. Record the trace only for the single run's base-scenario
  call. A path's first short year is the main replay's
  `first_fail` as it is; a path that is funded only within the tolerance (`rescued`) has
  none.
- The mean-path estate: report the estate before heirs' tax and the heirs' tax on it,
  from the same mean-path run that gives the rows, so that the roll-up and the
  `estate_parts` test read the engine's figures and the agent never holds the heirs'
  rate.
- `OwlCore.yearly`: set `funded_within_tolerance` on each row, from the row's spending
  against its need and `success_tolerance()`. The agent never holds the tolerance.
- `contracts/runs.py`: `SimulatedPaths`, the `TaxYear` fields, `SimulateResult.paths`
  and the estate fields. The trace is not on the contract: it stays on the simulator,
  and the comparison is handed a reader for the run. A test proves that neither the
  `engine_run` log record nor a dumped `RunState` holds any of it.
- `harness/run.py`: `_record` logs engine runs field by field; add the path outcomes and
  the estate to the `engine_run` record.
- `config.py`: `path_tax_detail` from `ANALYST_AGENT_PATH_TAX_DETAIL`, on by default.
- `engines/base.py`: contract 0.5.0, with the docstring saying path outcomes are optional
  and must reproduce the engine's own metrics by the definitions the engine states.
- Versions: `ADAPTER_VERSION` 8, a new `REPLAY_VERSION` (replay5), engine contract
  0.5.0, and weakness contract 0.4.0, because the published weakness shape embeds the
  rows and the result. Update both digests in `tests/test_plugins.py` and the
  `weakness_contract` literal in `benchmark/mvp1/test_mvp1_reports.py`. Rerun
  `replay_table`, `weakness_table` and `packet_table`.

**Tests first** (`tests/test_replay.py`, `tests/test_owl.py`, `tests/contract/`):

- With `trace` on and off, every array `replay_v` returns today is bit-identical, on a
  funded and a short benchmark record.
- The seven metrics of both plans are unchanged from the committed `replay_table.json`
  on every record the suite already solves.
- Adapter equalities: the share of paths with no first short year is the probability of
  success; the median cut over failing paths is the shortfall severity; each stress risk
  is the unstressed funded share less the stressed one on the stress paths.
- On the mean path (one path of `R.tau_exp`), the trace's tax before year n equals the
  rows' `total_tax` summed over the years before n, within a cent a year; its savings at
  year n equal row n-1's four end-of-year balances for n of 1 or more, and the replay's
  own opening balance (`bal_n`) at year 0.
- `funded_within_tolerance` is true wherever `funded` is, and on a row short by less
  than the tolerance.
- The reported estate before heirs' tax equals the last row's four balances, and the
  estate after heirs' tax is that less the heirs' tax rounded to the cent: within a few
  cents of the replay's own `bequest_real` on the mean path, never above the estate, and
  equal to it when heirs owe nothing.
- The `engine_run` log record of a simulation holds the path outcomes and no trace, and
  so does a dumped `RunState`; with the switch off the reader returns nothing.
- The published shapes' digests in `tests/test_plugins.py` match the new versions.
- The stub engine's `SimulateResult.paths` is None and the harness still answers.

**Review table.** `benchmark/mvp1/path_table.py`, at `--draws 14`, in `replay_table`'s
shape (it calls the engines directly): per record, paths funded by each plan, by both, by
only one; first short years by phase are added at step 2. Totals: the three adapter
equalities hold on every record; seconds and peak memory a record with the switch on and
off; the size of the logged path outcomes (the spec first estimated about 12 to 14 KB a
simulation; step 1 measured 16 to 26 KB, median about 20 KB).

**Done when** the equalities hold on all 252, the metrics are unchanged, and the timing
is in the step report. If the switch costs more than a few percent of a record's time,
say so and ask whether to keep it on.

### Step 2: phases, figures and changes

**Goal.** `Comparison.phases`, `changes` and `rollup`, built from rows and path outcomes
alone. No weakness, no claim, no wording.

**Build.** `phases/cut.py`, `phases/figures.py`, `phases/rules.py`; `contracts/phases.py`;
the harness's `compare` step calls them when both simulations have rows, logs them in the
`comparison` record (sums and year counts, never averages), and raises `HarnessError`
when the two plans' rows disagree on `year`, `ages` or `need`. `Manifest.comparison_rules`
is `phases-0.1` (`phases-0.2` from step 4).

Definitions to implement exactly as [the spec](cashflow-phases.md#phases) gives them:
markers from both plans, the earlier one; boundaries, not yearly tests; precedence; the
one-year partial-benefit merge; the bracket of a year from the last dollar less the
allowance; "most" only on a strict majority, and the tie rule; the effective rate's
denominator; the floors ($500 for every dollar line, compared on yearly averages for
yearly lines; the bracket allowance as a share of the need the plan is judged at,
`OptimizeResult.need.judged_at`, or, when `need` is None, the first row's `need`, which
equals `judged_at` on all 252 benchmark plans); direction on the unrounded difference;
the lead decision; the swap test and the year an account runs out; the print rule (a
line is printed unless both plans' figures round to zero; no entering balance for the
first phase); the roll-up, with the running-tax year and the engine's reported estate,
checked against the last row's balances.

The reserved phases are built in `cut.py` behind their row fields: with the fields None
(every engine today) they never open.

**Tests first** (`tests/test_phases.py`, synthetic rows unless noted):

- The cut on rows for: a single person already claiming; a couple claiming in different
  years; a first benefit that starts in a part year (the merge, with its clause); a plan
  whose full benefit starts in its first RMD year (no full-benefit phase); a base plan
  whose pre-tax account empties before the last ten years (its years stay early RMD
  years); a plan shorter than ten years.
- Markers that differ between the plans open the phase at the earlier and are reported
  in `differs`; rows that differ on `need` raise.
- Reserved phases: synthetic rows with wages, with the penalty flag, and with one
  spouse's age None, each alone and together, against the precedence order. With the
  fields None nothing changes.
- The bracket: a year a few dollars over a top reads in the bracket below; a year at
  zero reads "no taxable income"; a tie names both brackets with counts.
- Floors: a difference just under and just over each floor; display rounding never flips
  a direction.
- Identities on real records (two or three the suite already solves): taxable income is
  ordinary income less the deduction, within a cent; total tax is its five parts within
  0.0201 (each part is rounded to the cent); the phases' tax adds to lifetime tax; the
  phases partition the plan's years.
- The print rule: a line zero on both plans is absent; the first phase has no entering
  balance.
- The stub engine gives a comparison with no phases.

**Review table.** `benchmark/mvp1/phase_table.py`, at `--draws 14`, in `packet_table`'s
harness shape, since it needs the `Comparison`. It must not hold weakness counts (see
step 3). Totals to print and compare with
[Expected counts](#expected-counts): phases by kind and length; changed phases by kind;
the lead decision; the direction table; brackets; swaps; lifetime tax, the estate, the
running-tax year; and the three worked examples of the spec, figure for figure.

**Done when** the identities hold on all 252, the worked examples match the spec's
figures (which do not depend on the floors), and the counts under the $500 floor are in
the step report beside the design-time ones.

**Built 2026-12-16.** Done on all three counts; the recount is under
[Step 2's recount](#step-2s-recount). Choices the definitions left open, made in the code
and pinned by `tests/test_phases.py`:

- A line has moved when the difference is strictly more than its floor; at the floor it
  reads "about the same".
- The impact is taxable income, tax, the effective rate and the bracket. Years with a
  Medicare surcharge are a figure of the phase, not an impact.
- A bracket reading that differs only in a tie (the same direction, different rates) is
  counted apart and does not make the impact move.
- The reserved markers are read from both plans: the earlier first year and the later
  last year.
- The one-year partial-benefit merge applies only to a phase that opens at the first
  benefit; a partial-benefit phase cut short by a reserved phase stays its own phase.
- The running-tax year is the last year the optimized plan's running tax is not below
  the base plan's; from the year after, it is below for good.
- A pre-tax account runs out in the first year its balance is nil after a year that held
  money, or after a year that drew on it or converted from it.
- Years short of the need are read from `funded_within_tolerance`, and from `funded`
  where an engine gives no tolerance flag.
- The two plans' rows must also agree on the plan-year order; the harness's
  `HarnessError` names what differs.

### Step 3: weakness placement and tags

**Goal.** `Comparison.tags`, with the placement computed inside the library.

**Build.**

- `weaknesses/base.py`: an optional `place` on the library, taking both plans'
  `PlanSubject`, the phases and the phase changes and returning `WeaknessPlacement`s. A
  library without it places nothing. Publish `place` and `WeaknessPlacement` under
  `weaknesses` in `cli.py` (`_contracts`) so another library can implement them: weakness
  contract 0.5.0, with a new digest in `tests/test_plugins.py`.
- `weaknesses/interim.py`: placement for income valley, tax bracket usage and RMD tax
  pressure. The rules count years but keep no list of them today: change each of the
  three to record the years it counts in a private structure that never reaches the
  `detail` it returns (the committed `weakness_table` reads `detail` through a whitelist
  that must never name it), and map those years to phase ids inside the library. For RMD
  tax pressure return each side's direction and the sentence saying which side moved.
  `check_text` validates a whole `WeaknessText`; factor its per-part checks (no digit, no
  number word, no protected term) out so the sentence is checked on its own. Library
  `interim-0.4`; no verdict or value may change. Update the library pins in
  `tests/test_plugins.py`, `tests/test_interim.py` and `test_mvp1_reports.py`.
- `phases/tags.py`: the three conditions and the tag table of
  [the spec](cashflow-phases.md#weakness-tags). A one-year phase gets no tag.
- `benchmark/mvp1/log_view.py`: `SUPPORTED_LIBRARY` becomes the set of `interim-0.3` and
  `interim-0.4`, since no verdict or value changes, so the paid slice's log still loads.
  Its tests change their example of an unsupported version and gain one that a log of
  each version loads; the rest keep passing.
- Reruns: `weakness_table`, `packet_table`.

**Tests first** (`tests/test_interim.py`, `tests/test_phases.py`):

- Every verdict and value in the committed `weakness_table.json` is unchanged.
- `WeaknessPlacement` holds no year and no number, as a model and as JSON, and the
  rules' `detail` holds no list of counted years.
- Synthetic rows for each tag row of the spec's table, and for each way a tag is
  refused: the weakness did not move; it moved but the decision did not, or moved the
  other way; the phase is one year long; RMD tax pressure with only the first-years side
  moved earns a tag in the phase holding the plan's first year and nowhere else.
- The income valley that grew: the tag names lower pre-tax withdrawals.
- Shortfall risk and the bridge are never tagged.

**Review table.** `benchmark/mvp1/tag_table.py`, at `--draws 14`, in `packet_table`'s
harness shape: tags by weakness, phase and relation; plans with no tag; weaknesses that
moved and earned no tag, with the reason. It also runs the leak check of
[What a reader could work out](cashflow-phases.md#what-a-reader-could-work-out): for
every plan, the closest one-sided bound a reader could form from the figures a reply
shows and the weakness counts, against the lines in `T`, failing under a margin held
with the thresholds. A single year's figure that can be worked out from a bracket's year
counts and a phase average counts as shown. The table prints pass or fail and the number
of plans checked, never a distance. The tool must not write per-phase taxable income
beside weakness counts.

**Done when** the counts are reconciled, the leak check passes, and the owner has
accepted or refused the residual.

**Built 2026-12-17.** The counts are reconciled tag by tag under
[Step 3's recount](#step-3s-recount) and the leak check passes on every plan; the
owner accepted the residual on 2026-12-17. `weakness_table` and `packet_table` were rerun: every
verdict, value and packet is as before, and only the library and contract versions
moved. Choices the definitions left open, made in the code and pinned by
`tests/test_phases.py` and `tests/test_interim.py`:

- A placement names, for each phase, the part a weakness acts in there (`PhasePlace`:
  the years it counted, the plan's first years, the years before the first RMD year, the
  first RMD years), not the bare phase, so the tag test knows which row of the table
  applies. A phase can carry two parts of RMD tax pressure (the plan's first years and
  before the first RMD year).
- `Comparison.placements` is kept beside `tags`, so the log shows what the library
  placed as well as what was tagged.
- The `pretax_balance` link and `Comparison.links` are built here, not in step 4,
  because the RMD tags need the link. It is tested only on a phase where the optimized
  plan's RMDs are lower than the floor allows to be the same, and never on the phase
  holding the plan's first year. With the RMDs not lower there it is not tested, and a
  tag that needs it is refused.
- The first-years tag needs higher conversions, as the spec's table says. The design's
  counts also let higher pre-tax withdrawals earn it; on the benchmark this changes no
  tag.
- RMD tax pressure that grew is never tagged: the tag table has no row for it.
- A side of RMD tax pressure moved when the two plans differ by more than a twentieth of
  a point.
- Where several decision lines match, the tag names the one with the largest yearly
  change.
- A phase that earned a weakness's tag one way keeps no refusal for it from another
  part.
- The one-year test comes last, so the table counts the tags a one-year phase would have
  earned.
- The reader check bounds each year against that year's bracket tops, and where the
  reader cannot tell which years were counted it takes the bound that holds whichever
  they were. It reads each phase of a group on its own as well as the group: a reader
  who knows how many of the group's years were counted knows at least how many of each
  phase's were, and so how many of those lie in the bracket shown. It assumes the reader
  knows each year's bracket and the top a year crossed, which can only bring a bound
  closer. The margin was set inside the closest bound on
  the benchmark, so a change that lets a reader come closer fails the check; its value
  stays in the code.
- `log_view.py` reads `SUPPORTED_LIBRARIES`, the two library versions.

### Step 4: links and what reads worse

**Goal.** `Comparison.links` and `path_evidence`: every exact link, the path tests, and
the treatment of each reading that is worse or larger. Step 3 built `Comparison.links`
with the `pretax_balance` link, which the RMD tags need; this step adds the others.

**Build.** `phases/links.py` and `phases/paths.py`, per
[the spec's Causes](cashflow-phases.md#causes). Each link records its inputs and result
in the `comparison` log record. The path tests read the trace through the simulator's
reader; with the switch off they return counts only. Log the reduced record, and the rows only for
the paths the base plan alone funds.

**Tests first** (`tests/test_phases.py`, `tests/test_owl.py`):

- Each exact link on synthetic figures: it passes when its terms hold, fails when one
  does not, and writes "because" only when the tested term carries at least half the
  change.
- `pretax_balance` on a real record with lower RMDs, and its refusal when the RMD share
  of the prior balance differs between the plans by more than one part in ten thousand.
  The share is compared where either plan has an RMD and both have a prior balance over
  $1,000; a year where only one plan has an RMD fails it (built in step 3).
- The path tests on hand-made outcomes and traces: paths only the base plan funds, only
  the optimized plan funds, and both fail; under ten paths no pattern is claimed.
- Stress: a reading is worse only when the stressed funded count is lower, including a
  reading that does not show larger.
- Sustainable spending under its floor reads "about the same".
- With the switch off the path evidence holds counts and no amounts.

**Review table.** `benchmark/mvp1/worse_table.py`, at `--draws 14`, in `packet_table`'s
harness shape: every reading that shows worse or larger, with its treatment; lifetime
tax where higher, with the estate test; each link's pass counts; the path tests' totals.

**Done when** the counts are reconciled and every worse or larger reading has an exact
link, a pattern with its count, or the no-cause sentence.

**Built 2026-12-17.** The counts are reconciled under
[Step 4's recount](#step-4s-recount): every worse or larger reading has an exact link, a
pattern with its count, or the no-cause sentence, and the spec's three worked examples
are reproduced figure for figure. The comparison rules moved to `phases-0.2`;
`phase_table` and `tag_table` were rerun and only that version moved (`tag_table` now
counts the `pretax_balance` link by its id, since a phase holds other links). Choices the
definitions left open, made in the code and pinned by `tests/test_phases.py`:

- `Link` gains `about` (the impact, stress, plan or path group a link is about, where a
  phase or plan holds more than one) and `because` (code may write the cause word: the
  link passed and its tested term carries at least half the change). The sentence each
  link carries is written in step 5.
- "Paid more tax" in the path tests means more than $500, the dollar floor, rather than
  any amount: 2,728 of the 2,865 paths only the optimized plan funds, against the
  design's 2,733, which took any amount and summed Medicare premiums in. No other
  path-test count moves.
- `income_parts` is tested wherever taxable income moved, either way. "Because" needs
  conversions and pre-tax withdrawals together to carry at least half the change in
  ordinary income, the design's measure.
- `bracket_from_income` is one link per impact that moved (tax, effective rate,
  bracket), either way. It passes only where ordinary income moved the same way by more
  than the dollar floor a year. "Because" also needs taxable income to have moved that
  way, ordinary income to carry at least half its change and, for the tax and the
  effective rate, the tax at the ordinary rates to carry at least half the change in
  total tax. Where an impact is lower and ordinary income is not, it fails; the deduction
  used is higher in each such phase, and the terms are listed side by side.
- `severity_mix` writes "because" only where funding the paths only the optimized plan
  funds, alone, carries at least half the rise in severity, so a path the optimized
  plan newly fails never counts toward the mix; `only_base` is among its terms.
- `pretax_balance` writes "because" only where what was converted or drawn before
  carries at least half the gap in the balance entering the phase.
- `account_empty` sits on the phase holding the year after the account runs out, and is
  not written when it runs out in the plan's last year, where nothing could be drawn
  after it.
- `estate_parts` also checks that heirs' tax lies between nothing and the pre-tax and HSA
  money.
- The paths both plans fail are tested only where severity reads larger and, like for
  like, deeper, both as the figures show.
- What each reading is said as (`phases.readings`) is computed from the comparison and
  not logged; the packet reads it in step 5. A stress reading that shows smaller while
  no more paths are funded under the stress is not marked an improvement.
- The harness reads both plans' traces after the second simulation and logs only the
  reduced evidence. With the switch off or a trace the simulator no longer holds, the
  evidence holds counts only, and `Comparison.path_traces` says which (`read`, `off` or
  `missing`); on the stub, which has no rows, or an engine that reports no path
  outcomes, there is no path evidence at all. `figures.check_paths` now also fails the
  run when the stress paths or stresses differ between the plans, a path has no cut, or
  a trace does not cover every path and year.

### Step 5: packet 2, the code-written reply and the phase table, built beside packet 1

**Goal.** The packet and the reply of [the spec](cashflow-phases.md#the-packet-version-2),
built and measured but not yet served. The harness keeps serving packet 1 under
`placeholder-2` until step 6: it raises `HarnessError` when the code-written reply fails
the guard, and `build_packet` reruns the guard and drops the library's words when a reply
is blocked, so serving packet 2 before the guard can judge it would fail runs. Nothing
the harness, the model client or the prompts do changes in this step.

**Build.**

- `contracts/claims.py`: `Line`, the new claim kinds and fields, all optional, so packet
  1 is unchanged.
- `explain/claims.py`: packet 2 beside today's (a separate builder, or a version
  argument that defaults to 1): phase, roll-up and stress claims; the line shape
  "{Noun} is higher: {optimized}, against {base} under the base plan."; must-say per the
  spec. Each phase claim states the base plan's withdrawal order for its years as what
  the decision departs from.
- `explain/table.py`: the phase table as Markdown. `explain/render.py`: the code-written
  reply for packet 2 in the spec's order.
- With no phases (the stub engine) packet 2 is the plan-level packet and the reply has no
  table.

**Tests first** (`tests/test_explain.py`):

- A phase claim's statement, figures, anchors and lines for a changed phase, an
  unchanged one, a swap, a one-year merge, an RMD-only phase and a tagged phase.
- The table's rows equal the comparison's lines under the print rule; it is absent with
  no phases.
- The reply order; the no-cause sentence; the weakness claim's three closings.
- No protected term or threshold in any packet 2 or table on the benchmark.
- Every existing test of packet 1, the reply, the harness and the logs passes unchanged.

**Review table.** A new `benchmark/mvp1/packet2_table.py`, at `--draws 14`, in
`packet_table`'s harness shape: it takes the comparison from the harness run and calls the
packet-2 builder, the renderers and `output_guard` directly. Claims by kind and tag; the
count of figures the prose must hold per plan (median, 90th percentile, most), split into
today's and the added ones; the size of the payload a model would be sent and of both
code-written texts; and how `placeholder-2` judges the code-written reply, by check.
Failures there are the work list for step 6, not a reason to weaken the reply.
`packet_table` and its committed numbers stay as they are.

**Done when** the measured prose load is in the step report. The model words the whole
packet (the owner's decision of 2026-12-15); code prints only the table.

**Built 2026-12-17.** The prose load is measured under
[Step 5's recount](#step-5s-recount). Packet 2 is `explain/packet2.py` (`build_packet2`),
with the line shape in `explain/lines.py`, the table in `explain/table.py` and the reply
in `render.code_written_reply`; packet 1's builder was cut into helpers the two share,
and packet 1 is unchanged on every record. The tests are in `tests/test_packet2.py`.
Choices the spec left open, made in the code and pinned by those tests:

- The base plan's order and the HSA rule are words of the engine's replay rules
  (`RuleWords`; the Owl replay's are `OWL_REPLAY`, the RMD drawn first where the base
  plan has one). A comparison with phases and no rule words is refused, since the order
  is the owner's requirement and cannot be read from the comparison. Step 6 should take
  them from the simulator.
- A phase is also must-say when a line it covers, years short of the need or paths
  funded, is printed and moved: 1,001 must-say phases against the spec's 998.
- In a tagged phase no single year's figure is printed: a swap with a one-year span is
  told by its counts of years, with no span line and no span row; where a plan is short
  in one year its years short are given without the amount; and the year a plan's
  pre-tax account runs empty is left out ("in these years ... runs empty") where it
  would leave one year on either side.
- A one-year phase is said as one year: "In 2030" for the phase's sums, and the bracket
  with no count of years ("12%") and no "in most years".
- The tag sentence is a required phrase (its status words and the line that earned it,
  near the weakness's label). A resolved tag whose relation is "adds to" is left unsaid
  (none of the 252 plans has one).
- A stress claim is directed "worse" only when fewer paths are funded under the stress;
  a larger severity and a larger stress that funds as many paths or more carry no
  direction and forbid both "worse" and "better" (and "improved") near their label. A
  smaller stress that funds no more paths is a may-say claim, said "smaller" and never
  better. A forbidden word counts in the label's sentence and in the next one when it
  starts by pointing back ("It is worse."), and not when negated ("not worse", "no
  better"). The stress claim requires its four funded counts and the count of stress
  paths.
- The counts each plan alone funds (lower success, severity's mix, the roll-up's paths
  funded) and each stress reading's funded counts are figures with the plan's role, each
  pair its own group, so a reply that swaps the two plans in them is caught; the count
  of stress paths, the same on both plans, stays a count.
- A link that passed without "because" has its terms said side by side with no cause
  word; a tax link that failed gets the no-cause sentence. Where a lower impact's test
  failed and no income parts are said (taxable income about the same), the failed
  test's terms are said side by side, not recorded as a link said; with no test at all,
  the no-cause sentence. The RMD line says "because" of the lower balance entering it
  only where the `pretax_balance` link says because; else the balance is given beside
  it. The conversions are given as the reason only where tax is higher and the rate
  lower.
- The impact's required phrase takes its name before or after how it moved ("a higher
  bracket", "the bracket is higher", "less tax"), across a figure with a decimal point.
  The base plan's order is required on the first must-say phase, and its order with the
  RMD drawn first on the first must-say phase where the base plan has an RMD.
- The short-years sentence's level both plans are judged at is the phase claim's own
  figure (role "judged") and anchor, not only the need claim's.
- The path facts: on the paths only the base plan funds, the range of the extra tax and
  what the base plan still held, over the paths where the statement holds, and when they
  first fall short; on the paths both plans fail, the count only; on the paths only the
  optimized plan funds, a may-say claim with the amounts only where the statement holds
  on every path (the evidence's amounts are over all the paths read). With the path
  detail off, the counts and the no-cause sentence.
- The weakness closing: the single-year closing whenever a weakness has no tag and was
  refused in a one-year phase, whatever its other refusals; RMD tax pressure's sides in
  the library's words where they fit, else in code's words from which side moved.
  Packet 2 has no second pass that drops the library's words; that waits for step 6's
  guard.
- Under `placeholder-2`, each line's pair of figures is its own group (`Claim.labels`),
  so a figure equal to one on another line is not read as that line's. The estate on the
  average-return path is labelled apart from the median net to heirs, and heirs' tax on
  that estate is its own pair of dollar figures, with no rate, while the owner's
  decision on its rate is open.
- Packet 1's claims serialize without packet 2's fields where they are unset, so its
  logged JSON is byte for byte what it was.

**Reviewed 2026-12-17.** An adversarial review (truth, safety, the review table), each
finding verified, found 23 issues, all confirmed. 19 are fixed above and in the review
table, and 2 in part; what is left is step 6's, since it needs the guard or is its
seeds:

- A phase's required phrases (its impact, its tag sentence, the base plan's order) are
  met anywhere in the text under `placeholder-2`, by another phase, the roll-up or the
  weakness claims. Step 6 judges each phase claim's `requires` inside its own section
  (`Claim.span` starts it), and adds each dropped sentence as a seed.
- The pair labels ("pre_ss#0") are owners to `placeholder-2`'s label check, so a weakness
  named beside its line's figure, in one sentence, is blocked though true. Step 6 reads
  the pairs apart from the claims' labels.
- Swaps of the two plans that still pass: the bracket's pair (read after the labelled
  pairs, since its display is no single figure) and the amounts on the path facts (the
  extra tax, what a plan still held). They join the seeded errors.
- Packet 2 prints exact phase sums and differences of taxable income in tagged phases
  (the terms and the income parts), finer than the table's averages `tag_table`'s bound
  check assumes. Rerun at that precision on 41 records in review, it still passes,
  closest margin unchanged; step 6 runs the bound check on what packet 2 prints.
- IV-5_r4 (`direction_words` on a value coincidence), and the rule words taken from the
  simulator rather than passed in.

### Step 5b: the most impactful label and savings by account

**Goal.** The first and third of the owner's additions of 2026-12-17, as
[the spec](cashflow-phases.md#labels-the-most-impactful-change-the-strongest-markets-savings-by-account)
designs them: in each changed phase, the change that adds the most to the plan's goal,
sized by a replay with that change taken out; and four account lines under Savings held
at each phase end. Built into packet 2 beside packet 1; step 6 built `placeholder-3` and
switched to packet 2, so the label's sentences had to exist before it, and step 6 added
their guard check and seeds.

**The owner's decisions.** Taken on 2026-12-17: L1 (a), so `ACCOUNT_SPLIT_SHOWN` is True
and the heirs' tax rate joins the key assumptions; L2 (a); and, on the word to start
step 5b, the recommended options of L3 to L7, L13 and L14. The account lines are built
whatever L1 says; L1 only sets `ACCOUNT_SPLIT_SHOWN`.

**Build.**

| Where | What |
| --- | --- |
| `engines/base.py` | An `UndoReplays` protocol, read through `undo_replays_of(simulator, plan, solution, market_set)`, in the pattern of `path_trace_of`. It is None for the stub and for a simulator without the reader. The handle exposes primitives only: `mean_goal(undo)`, `mean_funds_at(undo, need)`, `mean_estate(undo)` (the estate after heirs' tax on the average-return path, for the self-check on both kinds of plan), `later_dollars(undo, first_year)` (each later year's conversions and withdrawals, by account, for the knock-on), `span_draws(undo, first_year, years)` (the span's draws by account, the HSA's included), `goal` and `version`, and from step 5c `reading()` and `on_paths(paths, plan, undo)`. `undo` is `(first_plan_year, years, "conversions" \| "withdrawals")` or None |
| `engines/owl/undo.py` (new), `engines/owl/__init__.py` | Rebuilds both plans' `RuleParams` from the core's caches. Taking a change out is `dataclasses.replace(R, fx=…)` (the conversion shares set to 0 in the span) or `fw=…` (the taxable, pre-tax and Roth shares set to 0 in the span, the HSA's kept), then `replay.mean_path_of` for the goal and the rows. On a spending plan the goal is a bisection of the average-return path's yearly spending between $0 and twice the need, with the replay's own bisection steps (`rule.spending_v` cannot be used: it stops at the need on a funded path). No edit to `replay/rule.py` or `replay/__init__.py`. A core that has left the cache is rebuilt (one solve) |
| `phases/effects.py` (new); constants beside the floors in `phases/rules.py` | Which changes are tested, from `PhaseChange.lines`; the self-check; the ranking, the floor, the near tie and none; a withdrawal mix that takes nothing out; the withdrawal phrase, from the plan's span draws against the replay's; the quicker test for spending plans, bounded on both sides; the knock-on dollars of later years and the span's HSA change |
| `phases/figures.py`, `phases/rules.py` | The four account lines (group `running`, not per year) and the identity check, added to `PhaseChange.lines` only while `ACCOUNT_SPLIT_SHOWN` is True |
| `harness/run.py` (compare step) | Calls the reader after `phases.from_runs`. Adds one `Link` of grade `replay` per tested changed phase (`undo_effect`, about the phase; `terms` keyed by change, `conversions` and `withdrawals`, with the goal, the floor and the later years' dollars of each; `passed` when a label stands). `Comparison.undo` holds the reader's version, `"off"` or `"missing"`. The handle is dropped after the compare step |
| `contracts/` | `LinkGrade` adds `replay`; `FigureRole` adds `effect`; `Comparison` adds `undo: str \| None = None`. Engine contract 0.6.0 (the shapes and digest unchanged) |
| `explain/packet2.py`, `explain/lines.py`, `explain/table.py` | The label part, the not-the-lead form, the near tie and the none sentences in the phase claim; the plan's disclosure; the method sentence; the table row (a text cell) and its legend; the account rows, the tax status sentence and their legend |
| `config.py` | `ANALYST_AGENT_UNDO_REPLAYS`, on by default. With it off there are no labels and no markets claim; the account lines are unaffected |

`Link.terms` stays `dict[str, float]`: the keys name the change ("conversions",
"withdrawals", "conversions_later_with", …) and never a year.

**Logged.** The replay links: each change's effect, the outcome, the later years'
dollars, and the self-check. About 1 to 2 KB a plan. Never logged: an undone plan's rows
or balances, or its estate before heirs' tax.

**Tests first.**

`tests/test_undo.py` (Owl):

- `undo_replays_of` is None for the stub and for a simulator without the reader. With the
  switch off, `comparison.undo == "off"` and there are no replay links.
- The self-check: with nothing taken out, `mean_path_of` reproduces the comparison's
  estate after heirs' tax on the average-return path to the cent, both read in the same
  run; a synthetic mismatch gives `"missing"` and no sentence.
- Taking the conversions out zeroes them in the span only: rows before the span are
  identical to the cent, and every `RuleParams` field but `fx` is identical. The same for
  the withdrawal mix with `fw`, with the HSA's planned shares unchanged; a synthetic case
  where the fallback order draws the HSA shows its dollars may move.
- Taking the withdrawal mix out draws the RMD first, then taxable, pre-tax, the HSA within
  medical costs, Roth and the HSA beyond them.
- The quicker spending test agrees with a full search for each change, above and below
  the floor on both sides: a synthetic effect of −$600 a year is found and logged, one of
  +$300 is known to be within the band. The spending goal's bisection agrees with a
  full search. Two calls give the same figures.
- `simulate` and every reported figure are unchanged. The engine digest is unchanged, and
  the contract is "0.6.0".

`tests/test_phases.py` (synthetic effects and rows):

- The changes tested follow the lines that moved; a rule line is never tested; an
  RMD-only or unchanged phase is never tested.
- The withdrawal phrase follows the replay, not the base plan: a synthetic phase where the
  plan draws more pre-tax than the base plan but less than its fallback order would says
  "less from pre-tax accounts". A mix that takes nothing out is never an effect, and its
  phase says the withdrawals already follow the fallback order.
- The largest positive effect above $500 labels. A negative effect never labels and is
  logged. A near tie names both. "None" appears only in a tested phase, and an untested
  phase has no row and no sentence.
- The goal follows the objective. The link's grade is `replay`, with terms keyed by
  change. `comparison_rules == "phases-0.3"`.
- The four account lines add to Savings held within a cent at every phase end, on both
  plans, and a synthetic mismatch fails the run. The pre-tax line equals the next phase's
  pre-tax entering. With `ACCOUNT_SPLIT_SHOWN` False they are in no line.

`tests/test_packet2.py`:

- Each form: conversions; the withdrawal mix with its directions; a spending plan; not
  the lead, with the labelled line and the added sentence; the near tie.
- The anchors, the required phrases ("average-return path", the change's noun) and the
  must-say flags. The per-phase "none" sentence is may-say, and the disclosure appears
  only with an unlabelled tested changed phase. A `replay` sentence holds "would".
- The table row comes first in a tested changed phase as a text cell naming the path;
  "None adds more than $500" stands otherwise; there is no row in an untested phase. The
  legend is printed. "A year" appears only on spending effects.
- The account rows print by today's rule and are never must-say, rounded each on its own,
  with the legend's note; the tax status sentence is may-say and holds no number.
- Packet 1 is unchanged byte for byte. No undone figure before heirs' tax appears in any
  claim. The weakness digest is unchanged.
- Each code-written sentence passes the guard checks it will meet at step 6: a `replay`
  sentence keeps "would", and the method sentence holds no cause word.

Goldens: IV-1_r0, BU-1_r0 and SR-5_r10 reproduce the spec's label sentences and table
rows, and SR-1_r4 its account rows.

**Review table.** A new `benchmark/mvp1/label_table.py`, at `--draws 14`, in
`packet2_table`'s harness shape. For the label, by phase: changed and labelled phases
(conversions / withdrawal mix); the same as the lead or not; none, by plan type and by
reason (below the floor, or the self-check failed); near ties; negative effects, logged;
the effect's percentiles, and counts at $600 and $1,000 or less; the label's agreement
under later years held at the optimized plan's dollars (computed here, not in the
harness, by wrapping the replay's yearly step in the table's own code as the design
measurement did, with the HSA held too and the income cap lifted in those years;
`replay/rule.py` is not edited); the later years' dollars; and, on need plans, the all-path agreement. Per plan:
the replay's seconds (median and most, by goal); the withdrawal phrase's agreement with
the lines against the base plan; mixes that take nothing out; the span's HSA change;
conversion labels whose later conversions fall because the income cap fills rather than
because the balance is smaller; the prose load and required phrases,
before and after; `placeholder-2` on the code-written reply, by check; the leak scan. For
the account lines: phase ends shown; rows per plan; small rows; plan sides off by
rounding; reconcile failures; the largest difference by account; and the reader check
below.

**The reader checks.** `tag_table`'s reader check gains two routes, reporting pass or
fail and never a distance. The first is tax bracket usage's dollar line from what the
taxable and Roth accounts open a year with, in today's form and with the split, taking
the tighter. The second is one year's pre-tax outflow in a two-year tagged phase, solved
from the boundary pre-tax balances. Its growth is taken both ways: from today's lines
(Savings held less the next phase's pre-tax entering, across a phase with no other
flows), and, with the split, from printed HSA balances. The route exists in packet 2 as
built, so this part is built whatever L1 says. Its test is whether the solved year brings
a reader's bound on a rule's line inside the reader check's margin; where it does, that
phase carries no tag, as a one-year phase. `label_table` models three readers of the
heirs' tax rate: growth from two printed HSA balances; growth from the pre-tax account's
own entering balances and outflows; and, with the split, the last phase's growth from
Savings held at its end. It counts the plans where the rate comes within 0.5%. Since
L1 it gates nothing; with the split off it must still count no plan beyond today's 38
(21 by the HSA, 17 by the pre-tax account), which checks the reader model itself.

**Reruns.** The engine contract's version string moves in every committed table that
records it, and `phases-0.3` reruns the phase, tag, worse and packet2 tables: about 65
minutes in all. Their numbers must not move except where these additions add lines; a
moved number is a bug until explained. `packet_table`'s numbers stay as committed; only
its versions change. The undo reader's version (`undo-1`) joins `table_versions`.

**Done when:**

- the suite is green;
- `label_table` is committed and reconciles with
  [the counts below](#steps-5b-and-5cs-counts), or each difference has its reason;
- the code-written reply still passes `placeholder-2` on at least the 251 plans it passes
  today;
- the seconds and the prose load are in the step report.

**Built 2026-12-17.** The counts are reconciled under
[Step 5b's recount](#step-5bs-recount). The reader is `engines/owl/undo.py` (`OwlUndo`,
`undo-1`), behind `ANALYST_AGENT_UNDO_REPLAYS`; the label is `phases/effects.py`, which
makes the links and reads them back (`outcome`), so the packet and the table read the
same thing; the account lines are in `phases/figures.py`; the compare step calls the
reader in `harness/run.py` (`_undo`) and drops it after. Packet 2's label parts are in
`explain/packet2.py` and the table row in `explain/table.py`. The tests are in
`tests/test_undo.py`, `tests/test_phases.py` and `tests/test_packet2.py`, and the review
table is `benchmark/mvp1/label_table.py`. Choices the plan left open, made in the code
and pinned by those tests (the spec's "As built in step 5b" lists the packet's):

- The self-check reads both estates in the same run: the replay with nothing taken out
  must give the estate after heirs' tax that the simulation reported, to the cent's
  rounding, and on a plan judged at its need it must fund the need. Otherwise the
  comparison says `missing` and no phase is labelled. All 252 plans pass.
- The spending goal is the replay's own bisection between nothing and twice the need,
  from the replay with nothing taken out. The quicker test asks whether the path,
  with the change taken out, still funds that goal less $500 and whether it funds it
  plus $500. A full search runs only where it falls short of the first or funds the
  second, and on a withdrawal mix whose draws match the plan's, to tell whether it
  takes nothing out.
- A fifth outcome, short: on a plan judged at its need, a change whose removal leaves
  the average-return path short of the need is not compared, nothing is said and the
  table has no row. None of the 252 plans has one.
- The withdrawal phrase comes from the span's draws by account, the plan's against the
  replay's, each account moved only beyond $500 a year; the HSA's change is logged and
  never named.
- The label's agreement with later years held at the optimized plan's dollars is
  measured in `label_table` only, by wrapping the replay's yearly step for that call;
  `replay/rule.py` is not edited, and the build never says it.
- Where the label is not the lead and the lead's own change moves the goal by $500 or
  less, the added sentence reads "would change it by no more than $500". The design's
  "by $500 or less" read to `placeholder-2` as the size of a change, and where a plan's
  own line is $500 too (five plans) it failed `plan_attribution`.
- `tag_table`'s reader check gained the balance route and the two-year route, each
  reported pass or fail; both pass. A route's plans are those where a reader can form
  the bound at all.

### Step 5c: the change that costs heirs the most in the strongest markets

**Goal.** The second addition: where the optimized plan leaves heirs less on the 100 of
the 1,000 paths with the highest returns on its own mix, a `markets` claim says so with
the path-by-path figure, and names the change behind it in its phase where all five of
the spec's conditions hold. The weakest-markets side is built the same way. A separate
stop: it costs the most and is the least robust, and the owner may defer it after step
5b.

**Before building, the owner answers** decisions L8 to L12 and L15.

**Build.**

- The handle's `reading()` (each path's reading, from the paths it already draws, with
  one mix for both plans: each account's mix weighted by the client's balances today) and `on_paths(paths, plan, undo)` (heirs
  and funded on a subset of paths, the rescue included). Paths do not interact, so a
  replay on the group's 100 paths equals the 1,000-path run on those paths.
- `phases/markets.py` (new): the groups; the self-check that the handle's funded flags on
  the group equal `SimulatedPaths`', and that its heirs over the 1,000 paths give each
  plan's published median net to heirs to the cent (heirs on the group come only from
  the handle); the strongest test (path by path, both halves); the
  weakest test (funded counts from `SimulatedPaths`, then heirs only on the paths both
  plans fund); the naming, with its five conditions, only where a test fires; the
  trade-off on all 1,000 paths only where a change is named.
- `harness/run.py`: two links per side that fires, `market_gap` (grade `pattern`: the
  group's size, the both-funded count {k}, the count where heirs get less {j}, the gap and
  its halves) and `market_cost` (grade `replay`, about the phase and change: the cost, its
  halves, with and without).
- `ClaimKind` adds `markets` and `FigureRole` adds `without`. `explain/packet2.py` and
  `explain/table.py`: the claim in item 6, the named part of the phase claim, the row and
  the legend.

**Never logged:** the per-path arrays, the readings, the group's path indices and their
return levels. All of it is computed in memory in the compare step and dropped with the
handle.

**Tests first** (`tests/test_undo.py`, `tests/test_phases.py`, `tests/test_packet2.py`):

- The reading ranks a synthetic higher-return path higher, and equals the stock share
  reading where every account holds one mix. With two accounts holding different mixes,
  both plans get the same group. A group is a tenth of the paths, with ties by index.
- The subset identity, and both self-checks (funded flags, and the median net to heirs):
  a mismatch gives `missing` and no claim.
- The strongest test needs −$500 overall and in each half; one half alone does not fire.
  {j} counts the both-funded paths where heirs get less, and the claim never holds either
  plan's median.
- Naming needs all five conditions; with any one missing the no-cause sentence is used.
  The upside condition reads the named change's own effect on the goal (whether or not it
  labels its phase) and the funded counts; a synthetic named change in a phase with no
  label is named.
- The trade-off uses "more" or "fewer" only beyond 5 paths. The weakest side fires at
  more than 5 paths (synthetic).
- `markets` is must-say only when it fires, holds no span and sits in item 6. The named
  phase holds the named part and the table row. A plan where nothing fires gets nothing.
- No reading value, path index or return level appears in any claim, link, log or table.

Goldens: BU-1_r0 and SR-1_r4 named, SR-5_r10 and SR-5_r12 with the no-cause sentence,
IV-1_r0 with no claim.

**Review table.** `label_table` gains: fires overall and in both halves; named, by phase
and change; not named, by the condition that failed; {j} over {k}; the trade-off by the
floor; the all-path heirs agreement; the gap as a share of the base plan's median heirs
there (median and largest); the weakest side at 1 and at more than 5 paths; the seconds
where it fires; and the added load.

**Done when** as in step 5b. Step 6 then adds the market family, the risk forms and their
seeds. The ten-plan slice of step 8 holds three plans where it fires (BU-1_r0, BU-2_r0 and
BU-4_r0), all named.

### Step 6: guard `placeholder-3`, and the switch to packet 2

**Goal.** The guard of
[the spec](cashflow-phases.md#the-output-guard-policy-placeholder-3), then the harness,
the payload and the prompts move to packet 2 together.

**Build.**

- `explain/guard.py`, one check at a time: sections from code-owned spans, then each
  changed check, then each new one. A packet with no phase claim must be judged as
  `placeholder-2` judges it.
- The switch, once every adopted check passes the code-written reply on all 252 plans:
  `build_packet` serves packet 2 (`PACKET_VERSION` 2) and drops library words as today
  when a reply is blocked; `harness/run.py` guards the prose, then appends the table,
  logs the prose and the table apart in `reply_attempt`, and sets `PlanResponse.text` to
  the whole reply and `PlanResponse.table` to the table.
- `agent/llm.py`: `_claims_payload` sends each claim's lines, each line as its noun and
  its two displays only; `moved`, the group and the must-say flag are kept from the
  model. `agent/prompts.py`: the phase order, higher and lower for phase lines, no cause
  the claims do not hold, do not reproduce the table. `PROMPTS_VERSION` 0.4.0.
- `benchmark/mvp1/log_view.py` keeps passing: it calls the guard's private functions and
  `standard_honest_reply`, so change it in the same commit as any signature it uses.
- From steps 5b and 5c: `label_words`, the risk forms in `BANNED_WORDS` and the
  extensions to six checks, as
  [the spec's guard section](cashflow-phases.md#the-output-guard-policy-placeholder-3)
  lists them, and their 21 seeds in the canary section. The prompts gain one rule: say
  that a change adds the most, or costs heirs the most in the strongest markets, only
  where a claim does and in its words; keep "would"; add no cause and no share.
- `GUARD_POLICY_VERSION` `placeholder-3`. Update the pins in `tests/test_guard.py`,
  `tests/test_run.py`, `tests/test_llm_policy.py` and `test_mvp1_reports.py`.

**Tests first** (`tests/test_guard.py`, `tests/test_run.py`, `tests/test_logs.py`,
`tests/test_llm_policy.py`):

- For each changed or new check, a passing text and the seeded errors of the spec (a
  figure moved under another phase; the two plans swapped in one line; a cause added; a
  neutral line called worse; a weakness invented; a tag moved to an untagged phase; a
  bracket called a marginal rate; a yearly figure called a total), plus the library's
  own sentences that hold a cause word, which must pass.
- The table is appended after the guard has passed the prose, and never judged by it;
  `reply_attempt` logs both apart; the logged `policy_version` is `placeholder-3`.
- The payload's keys gain `lines`, and a line's keys are the noun and the two displays.
  It still holds no label, status, direction, role, requirement or forbid, and no
  weakness placement.
- Existing stub-engine tests of the packet, the reply and the logs still pass.

**Adoption rule.** A check is switched on only when the code-written reply passes it on
all 252 plans and its seeded errors fail on every plan where the seed applies. A check
that cannot meet both is left off and reported.

**Review table.** `packet2_table` replaces `packet_table` under that name, rewritten for
packet 2 at `--draws 14` (update its tests), with a canary section: per check, passes on
correct text and catches per seeded error.

**Done when** the suite is green with packet 2 served, and the canary section shows every
adopted check passing correct text and catching its seeds.

**Built 2026-12-18.** Every check is adopted. On all 252 plans the code-written prose and
the plain prose pass all nineteen checks, each of the 46 planted errors is blocked by a
check meant to catch it on every plan it fits (`packet2_table.md`, section Canary), and
six truthful rewordings (`guard_seeds.REWORDINGS`: a "because" for code's "as", "Even
so", "Next," before a span, a dash in a span, a phase as a heading and bullets, a lone
year at a neighbouring phase's edge) pass. The
guard's phase reading is `explain/guard_phases.py` (sections, measures and the six new
checks), called from `_phase_checks` in `explain/guard.py`; a packet with no phase claim
gets the thirteen checks of `placeholder-2`, unchanged but for `plan_attribution`'s comma
(below). The harness serves packet 2 to
engines that name their replay rules (`Engines.replay_rules`: `owl_replay` for Owl, whose
words are `packet2.RULE_WORDS`); the stub names none and is served packet 1, with no
table, and the manifest records which (`packet` `2.4`, packet 2 with its own version, or
`1`). The tests are `tests/test_guard_phases.py` (new), `tests/test_run.py`,
`tests/test_llm_policy.py`, `tests/test_packet2.py` (on the Owl records the served packet
is the one rebuilt beside it, and every planted error that fits is caught),
`benchmark/mvp1/test_mvp1_reports.py` and `benchmark/mvp1/test_mvp1_log_view.py`. Choices
made in the code and pinned by those tests:

- Step 5c is not built, so its parts wait for it: the market word family, the `markets`
  claim's anchors and forbid, and its planted errors.
- The risk forms are not added to `BANNED_WORDS`. They are `guard_phases.RISK_WORDS`,
  read by `vocabulary` with "risk" alone outside its labels on a packet with phases only,
  so a packet-1 reply is judged as before.
- The planted errors are `benchmark/mvp1/guard_seeds.py`: the spec's eight, some in two
  forms (a weakness invented in a list and as "the X weakness", a tag moved, copied or
  said plainly, a total given "a year" in the roll-up and in a phase), the label's
  eleven with both other goals, three for savings by account, the two risk forms, and
  those the step's review added: a span's words exchanged or dropped, a wrong
  direction verb or a direction turned round after "Even so", a yearly figure said in
  total, a bracket swapped (also where a plan has no taxable income), a cause swapped or
  put on the roll-up, a later phase's line in the roll-up under earlier years, and the
  label after the phases, in other rank words, as a ratio, ranked plan-wide or without
  its scope, or said of tax before or after its figure. "A balance
  said while the split is withheld" has no planted error: a withheld balance is in no
  claim, so `number_provenance` blocks it.
- A section runs from its span to the next span, the opening words of a plan-level claim,
  or a weakness label not tagged in that phase. A sentence that points back ("here",
  "these years", "this phase", "these conversions") stays in its section, so a tag
  copied into a later paragraph is still judged there. Within a line only a plan-level
  term at a sentence's head ends a section, and a sentence holding a value only its
  phase holds never does; a phase's opening line alone (a heading) never ends.
- `measure_binding` also reads a line's two figures in order: where a noun's lines hold a
  pair one way round, the pair said the other way round fails, unless "base" sits before
  it in the clause.
- `plan_attribution` ties a figure to the plan named just before it across a comma ("the
  base plan, 40.6%"), within a line, but not across a joining word ("the base plan,
  though shortfall severity is 5.5%") and not when the figure starts a count of years
  ("the base plan, in N of N years").
- A rank word with no change as its subject ("neither adds the most") passes, and "fell
  short" is no direction. A rank keeps its phase's scope in its clause ("Of the changes
  in these years", the span or the label), and a ratio of changes always fails.
- A line told in spans is sent with its span in its noun ("Pre-tax withdrawals through
  2042", "from 2043"; packet 2's version 4), and a span line's figure keeps a year of its
  own span in its clause or sentence.
- Where two lines that moved apart hold the same figure, the noun before the direction
  word picks the line; a line that moved less than a change may also be called what its
  two figures show. "Even so" is no cause.
- A phase opened again after its section ended is a section of its own. Outside the
  sections, a figure only phases hold may not sit in a sentence whose years none of
  those phases covers.
- The fallback on a packet with phases is the code-written prose, then the table
  (`code_written_reply`). The table is appended after the guard and never judged; the
  harness logs it apart in `reply_attempt` as `table`.
- `packet2_table` keeps its name and gains the canary; `packet_table` is retired, not
  replaced: its committed `.json` and `.md` stay as packet 1's last record, and running
  it stops with a message unless `--markdown-only`. `label_table` hooks the served
  packet. From here a packet, guard or prompts bump reruns `packet2_table` and
  `label_table`.
- Known and left as they are, from the step's adversarial review: a cause in words no
  list holds ("because Social Security is smaller") passes, for the judge stage; a
  phase opened mid-sentence or in brackets ("Full benefits (2033 to 2038; ...)") and a
  status said before a colon in other words ("What is new under the optimized plan:")
  are blocked although true, so the reply falls back to code's; a yearly figure said as
  a total in words the lists do not hold ("across these years"), a weakness on a line of
  its own with no pointer word, rank words outside the closed lists and rarer direction
  verbs ("are cut", "edge up") pass.
- `log_view.py` describes the six new checks and rebuilds packet 2's code-written reply
  with its table. Its tests keep a packet-1 log (the Owl engines with no replay rules
  named) and add a short packet-2 log; the viewer's packet-2 pages are step 7.

### Step 7: the viewer and scoring

**Goal.** `benchmark/mvp1/log_view.py` shows a packet-2 log: phases with both plans'
lines, links with their tests, tags with their three conditions, the path evidence, the
prose beside the code-written reply and the table; from steps 5b and 5c, each phase's
replay effects and the markets links. A packet-1 log must still load, as it does from
step 3. `benchmark/mvp1/baseline_report.py` computes the scores of
[the spec](cashflow-phases.md#scoring) for any log.

**Tests first** (`benchmark/mvp1/test_mvp1_log_view.py`,
`benchmark/mvp1/test_mvp1_baseline.py`): a small packet-1 log and a packet-2 log both
load; each score on a hand-made log with a known answer.

**Review.** Run the offline 252 with the scripted policy and report the scores for the
code-written reply. The viewer's page is made from a log: send it to the owner as a
file, never commit it.

### Step 8: paid wording, with approval

Only after the owner approves each run.

1. The same ten records as the slice of 2026-12-14 (`--policy llm --draws 14 --spread
   --limit 10 --workers 3`, under a new run name). That slice cost about $0.006 on packet
   1; packet 2 sends more, so estimate a few cents. The cap stays at its default. Report
   the guard's pass rate by check, the scores, and a side-by-side with the packet-1 slice
   if its log is available. The slice already holds the labels of step 5b and, if step
   5c is built, its markets claims (the spec's counts), so they need no separate run.
2. Only after the owner has read the ten replies and judged whether the phase approach
   reads more logically, the other 242 with `--resume`. Estimated from the slice, under
   a dollar.

The model client reads `ANTHROPIC_API_KEY` from the environment, and `analyst-agent
doctor` prints only whether a key is set. Never print the key, never ask for it in chat,
and check it only with a shell test that prints a word. In the cloud session of
2026-12-14 the key was held under another variable name, because that runtime withholds a
variable of this name; set it for the run's process only.

## Expected counts

Measured at design time on the 252 plans (see [the spec](cashflow-phases.md)).
Identities carry their tolerance and must hold; the rest are to be reconciled. Every count
a floor decides (changed phases, must-say phases, directions, tags, readings that are
worse) was measured with the outline's floors, shares of the need; step 2 recounts them
under the $500 floor and reports both.

| What | Expected |
| --- | --- |
| Plans funded at the stated need / judged below it | 195 / 57 |
| Phases | 1,055: pre-Social Security 178, partial-benefit 124, full-benefit 249, early RMD 252, last ten 252 |
| Plans with three / four / five phases | 63 / 79 / 110 |
| One-year partial-benefit phases merged | 64 |
| Markers on which the two plans differ | None |
| Changed phases | 936: 178, 103, 204, 213, 238 |
| Phases where only the RMD line moved | 44: early RMD 32, last ten 12 |
| Phases where the impact moved and no decision line did | 14, 8 of them among the 44 |
| Phase claims that are must-say | 986 of 1,055 |
| Phases where the bracket in most years differs | 746: lower 423, higher 303, and 20 where only a tie differs |
| Phases where the bracket is lower while the tax on the last dollar is higher by a point or more | 131 |
| Phase sides with no strict majority | 82 of 2,110 |
| Swaps | 69: early RMD 44, last ten 22, pre-Social Security 3 |
| Lifetime tax lower / higher / about the same | 211 / 24 / 17 |
| Estate on the mean path higher / about the same / lower | 195 / 57 / 0 |
| Years short of the need on the mean path, by the rows' `funded` flag | Base plan: on all 57 plans judged below the stated need and on no other. Optimized plan: in its last year on 23 of the 57. Recount with `funded_within_tolerance` (step 1, `path_table.md`: the base plan on all 57 and on no other; the optimized plan on 19 of the 57) |
| Taxable income is ordinary income less the deduction | Within a cent, all 15,982 plan-years |
| Total tax against its five parts | Within 0.0201, every plan-year |
| The RMD share of the prior balance is equal on both plans | Within one part in ten thousand, all 4,367 plan-years where both plans have an RMD and a prior balance over $1,000 |
| Share funded, median cut, stress drops against the seven metrics | Exact, every plan |
| Tagged phases | 391 of 936: 141, 33, 96, 121, 0 |
| Tags | 480: 471 "addresses", 9 "adds to" |
| Plans with a tag / without | 214 / 38 |
| Readings that show worse or larger today | 399 on 189 plans: success 16, severity 63, sustainable spending 35, stress 285 |
| Sustainable spending lower / about the same / higher, with the floor | 2 / 158 / 92 |
| Stress readings where fewer paths are funded under the stress | 21 |
| Severity readings deeper like for like | 22 of 63 |
| Paths only the base plan funds | 37 on 21 plans; the tax statement holds on 36 |
| Paths only the optimized plan funds | 2,865 on 213 plans; the tax statement holds on 2,733 |
| Figures the prose must hold, today | Median 14, 90th percentile 24, most 33 |
| Added by the phases and the roll-up, on the adopted must-say list | Median 26, 90th percentile 31, most 35 (median 44, 90th percentile 55, most 64 if the impact's figures were required too) |

The worked examples of the spec (IV-1_r0, BU-1_r0, BR-7_r3) are the closest thing to a
golden file: step 2's table must reproduce their phase lines (the IV-1_r0 table is
printed in full under the print rule), step 4's their links and path facts.

### Step 2's recount

Built 2026-12-16, `benchmark/mvp1/phase_table.md`, through the harness on all 252
records. Every count no floor decides is the design's, and the table's `problems` check
fails the run otherwise: the need split, the phases and their lengths, the merge, the
markers, the brackets in most years (lower on 423 phases, higher on 303, only a tie
differs on 20; 82 of 2,110 phase sides with no strict majority), the swaps and the share
of converted dollars by phase. The three identities hold on every record. The counts a
floor decides, under the $500 floor:

| What | Outline's floors | $500 floor |
| --- | --- | --- |
| Changed phases | 936: 178, 103, 204, 213, 238 | 965: 178, 104, 213, 224, 246; at least one on every plan |
| Phases where only the RMD line moved | 44: early RMD 32, last ten 12 | 33: early RMD 27, last ten 6 |
| Phases where the impact moved and no decision line did | 14, 8 of them among the 44 | 3, all three with the RMD line moved |
| Phases told in the prose | 986 of 1,055 | 998 of 1,055 |
| Lifetime tax lower / higher / about the same | 211 / 24 / 17 | 216 / 35 / 1 |
| Where lifetime tax is higher, the lifetime rate | About the same on all 24 | About the same on all 35 |
| Estate after heirs' tax higher / about the same / lower | 195 / 57 / 0 | 195 / 57 / 0 |
| Plans with a running-tax year | 167 | 188 |
| Lead decision, by phase (conversions / pre-tax / taxable / Roth) | pre-SS 164/14/0/0; partial 55/47/1/0; full 88/114/0/2; early RMD 1/212/0/0; last ten 0/229/0/9 | pre-SS 164/14/0/0; partial 55/48/1/0; full 96/115/0/2; early RMD 3/221/0/0; last ten 0/236/0/10 |
| Phase lines where paths funded moved / differ at all | Not measured | 258 / 467 |

Years short of the need, read from `funded_within_tolerance`: the base plan on all 57
plans judged below the stated need and on no other, the optimized plan on 19 of them, as
step 1's `path_table.md` found.

The $500 floor on a total moves 11 plans' lifetime tax from "about the same" to
"higher", by $608 to $2,912 over the plan, each under 2% of that plan's lifetime tax.

### Step 3's recount

Built 2026-12-17, `benchmark/mvp1/tag_table.md`, through the harness on all 252
records. Every tag keeps the rules of the tag table (the table's `problems` check fails
the run otherwise), only the three rules that act in phases are placed, and the reader
check passes on the 229 plans where a reader can form a bound. The design's tags were
recomputed plan by plan from its own script and set against the build's:

| What | Design | Build |
| --- | --- | --- |
| Tagged phases | 391 of 936 changed: 141, 33, 96, 121, 0 | 378 of 965 changed: 141, 34, 97, 106, 0 |
| Tags | 480: 471 addresses, 9 adds to | 469: 459 addresses, 10 adds to |
| Plans with a tag / without | 214 / 38 | 212 / 40 |
| Income valley, moved / tagged | 91 / 90 | 91 / 91 |
| Tax bracket usage, moved / tagged | 57 / 56 | 57 / 56 |
| RMD tax pressure, moved / tagged | 162 / 157 | 162 / 156 |
| Would-be tags on a one-year phase | 19 | 18 |
| RMD tax pressure: first years higher with RMD years lower / not lower / RMD years lower only | 74 / 87 / 1 | 74 / 87 / 1 |
| Plans with no weakness / of them converting above the floor | 19 / 11 | 19 / 12 |

Every difference is one of two:

- **The link.** 16 tags of RMD tax pressure on the phase holding the first RMD year are
  refused, and a seventeenth would-be tag on a one-year phase with them: the RMD-years
  side fell and pre-tax withdrawals are lower there, but the optimized plan's RMDs in
  that phase are not lower by more than the floor, so the `pretax_balance` link has
  nothing to explain and is not tested. The design's link asked only that the pre-tax
  balance entering the first RMD year be lower. Two plans (SR-7_r3, SR-7_r12) lose their
  only tag this way. The table's "Moved and not tagged" names each plan once, under the
  refusal closest to a tag, so SR-7_r12, whose first phase is one year long, is counted
  there under the one-year phase and only SR-7_r3 under the link.
- **The $500 floor.** 5 tags are new, each on a decision line that moved by more than
  $500 a year and less than the outline's floor of 2% of the need: one each of tax bracket
  usage (early RMD years), income valley (adds to, pre-Social Security years) and RMD tax
  pressure (in the pre-Social Security, partial-benefit and full-benefit years).

So the early RMD years lose 16 tagged phases and gain one, and the partial-benefit and
full-benefit years gain one each. The owner kept the stricter link on 2026-12-17, after step 4.
The `pretax_balance` link was tested on the 251 phases with lower RMDs and passed on all
of them. On the 162 plans where RMD tax pressure moved, the phase holding the first RMD
year has lower RMDs on 122 (the link passes there) and not on 40.

### Step 4's recount

Built 2026-12-17, `benchmark/mvp1/worse_table.md`, through the harness on all 252
records, with the readings and the path facts read back on their own (the directions
from the figures as the packet shows them, what each reading is said as, the funded
counts, path sets and like-for-like severity from the logged path outcomes, the path
tests from the traces read again after the run) and the production path tests on those
traces equal to what the harness logged; lifetime tax and the phase links' results are
printed as logged. Every count no floor decides is the design's (the split by stress and
the 16 plans are from the design's measurement; the spec gives 285 and 21):

| What | Design | Build |
| --- | --- | --- |
| Readings that show worse or larger | 399 on 189 plans: 16, 63, 35, 0, 90, 90, 105 | The same |
| Larger stress readings: more / as many / fewer funded under the stress | 225 / 42 / 18 | The same |
| Stress readings funding fewer | 21 on 16 plans, 18 by one or two paths, 3 not larger | The same |
| Plans where the stress paths and all paths move success differently | 38 | 38 |
| Severity larger: deeper like for like / not | 22 / 41; 15 of the 22 on ten or more paths | The same |
| Paths only the base plan funds | 37 on 21 plans | The same |
| Paths only the optimized plan funds | 2,865 on 213 plans | The same |

The counts a floor decides, or that read each path's tax (which the design took with
Medicare premiums and the engine takes without them):

| What | Design | Build ($500 floor) |
| --- | --- | --- |
| Readings the reply must say | 369 at the outline's floor, two of them spending readings lower | 368 on 179 plans; 23 with one said as worse. Success, severity and the stresses, which no floor decides: 367, as designed |
| Sustainable spending lower / about the same / higher | 2 / 158 / 92 (outline's floor) | 1 / 165 / 86; BR-7_r3 is lower |
| Treatments | — | Success: exact 16. Severity: exact 41, pattern 15, none 7. Sustainable spending: none 1. Stress: exact 288 |
| Only the base plan funds: the tax statement holds | 36 of 37; median $43,652 more; base held $30,994; 35 in the last year | The same; it fails on IV-2_r6 |
| Only the optimized plan funds: the tax statement holds | 2,733; 124 of the 125 plans with ten or more paths on over half | 2,728 (more than $500); 124 of 125 |
| Both fail, severity deeper: a pattern | All 15 plans with ten or more paths | The same |
| Lifetime tax higher; the estate gain exceeds the extra tax | 24; 22 (outline's floor) | 35; 32. It fails on SR-1_r11, SR-5_r3 and SR-5_r7, each judged below the stated need with almost no estate |
| `income_parts`, taxable income higher: phases / carried by at least half | 399 / 396 (outline's floors) | 415 / 409; lower 545 / 500 |
| `bracket_from_income`, higher tax / rate / bracket | 383 / 358 / 303, all passing | 379 / 358 / 303, all passing, "because" in 378 / 358 / 302; where lower it fails in 25 / 47 / 33, the deduction used higher in each |
| `pretax_balance` | 124 plans | 251 phases on 130 plans, all passing; "because" in 234 |
| `account_empty` | 131 base plans | 130: the 131st runs out in its last year |
| `severity_mix` | 41 of the 63 not deeper | 41, each passing with "because"; "because" on 59 of the 245 plans tested |
| `stress_arithmetic`, `success_paths`, `lifetime_parts`, `estate_parts` | Every reading or plan | The same |

### Step 5's recount

Built 2026-12-17, `benchmark/mvp1/packet2_table.md`, through the harness on all 252
records: the harness built, guarded and sent packet 1 as before, and the table built
packet 2 beside it from the same comparison and optimize run, with the Owl replay's rule
words. A number the prose must hold is a number in a must-say claim's anchors, or in the
text one of its required phrases must sit beside, which the guard's `must_say_present`
requires (a span "2026 to 2032" holds two); the design's
count of today's load was taken another way and does not reproduce. Median / 90th
percentile / most, per plan:

| What | Design | Build |
| --- | --- | --- |
| Phase claims that are must-say | 986 (outline's floors); 998 under the $500 floor | 1,001; 54 may-say. The three more are phases where only years short or paths funded moved |
| What reads worse or larger, said must-say | 368 (step 4) | 368: 80 worse-reading claims and 288 stress claims |
| Paths only the optimized plan funds, a may-say claim | 213 plans | 213 |
| Numbers the prose must hold, packet 1 | 14 / 24 / 33 | 11 / 16 / 22 |
| Added by the phases and the roll-up | 26 / 31 / 35 | 28 / 35 / 40 |
| Packet 2's plan-level claims | — | 14 / 29 / 34; 11 / 16 / 20 without the stress claims' funded counts and count of stress paths |
| Packet 2, all | A median of 55 (the spec review, on an earlier list) | 43 / 62 / 72 |
| Phrases the must-say claims require | — | 17 / 22 / 27 |
| Claims payload a model would be sent, characters | — | Packet 1: median 2,500, most 4,950. Packet 2: median 11,138, from 7,119 to 14,685 |
| Code-written prose, phase table, code-written reply, characters (median) | — | 7,272; 2,298; 9,589 (the reply at most 12,659) |
| `placeholder-2` on the code-written prose and on the plain prose | 233 of 252 (a draft packet) | 251 of 252, strict and lenient. IV-5_r4 fails `direction_words`: "about the same" stands beside a percentage equal to one in the list of what reads better, which a check keyed by value alone cannot tell apart |
| Leak scan of the prose, the table and the reply | — | No protected term, no rule's line, no single-year figure on the 9 tagged phases that had one to show (a one-year span, the amount short in one year, the year an account runs empty). Apart: in 32 tagged phases a reader could work out one year's taxable income from the bracket line and the average, which `tag_table`'s bound check covers |
| Packet 1 | Unchanged | The same sizes and fields (claims by kind and tag, the need, the options, what reads worse, each weakness's status and direction) as the committed `packet_table.json` on all 144 records it holds; its logged JSON byte for byte as built before the change on all 252 |

The phases add a little more than the design expected, since the numbers a required
phrase must sit beside are counted too. The plan-level claims grow because each
stress claim requires its funded counts: that is where a narrower must-say list would
save most, if the paid slice shows the model cannot hold the load.

### Steps 5b and 5c's counts

Measured at design time on 2026-12-17 by scratch scripts at `5d1e91c`, on all 252
records, with the replay the engine already has. The build reconciles against these.

| What | Expected |
| --- | --- |
| Changed phases tested | 965 |
| Labelled (conversions / withdrawal mix) | 644 (404 / 240); by phase 151, 68, 165, 151 and 109 |
| The same as the lead / differs | 529 / 115; all 115 conversions where the lead is a withdrawal line |
| None (need plans / spending plans) | 321 (120 / 201) |
| Near ties | 1 (IV-1_r6, partial benefit) |
| Negative effects beyond −$500, logged | 31, all withdrawal mixes |
| Withdrawal mixes that take nothing out | 92 of the 950 tested; the only test of 24 phases with no label; the lead's own change in 25 phases the conversions label |
| The withdrawal phrase against the lines against the base plan | Agrees on 231 of the 240 withdrawal-mix labels; opposite on an account on 6 |
| Withdrawal mixes that move the span's HSA draws | 102 of 950 (97 by more than $500); 21 labels by more than $500 a year |
| Self-check failures | None expected: the build reads both figures from the same run. The scratch measurement, against figures cached from an earlier run, found 11 plans more than a cent apart |
| Plans with the disclosure | 140 |
| Plans with a label | 226 (31 of the 57 spending plans) |
| The label the same with later years held at the optimized plan's dollars | 951 of 965 phases |
| Need-plan labels whose all-path effect is above $500 | 393 of 601 |
| The account lines add to Savings held | Every phase end, both plans |
| Account rows per plan, every end shown | 15 / 19 / 20, least 8 |
| Plan sides off by $1 or $2 from rounding | 652 of 2,110 |
| Small rows (under $1,000) | 373 taxable, 73 pre-tax, 29 HSA |
| The heirs' tax rate within 0.5% from rolled-forward balances, split off | About 38 plans, today's residual: 21 by the HSA, 17 by the pre-tax account |
| Strongest markets: the claim fires | 75 (66 need, 9 spending) |
| … a change named | 64: 62 early-RMD withdrawal mixes, 1 partial benefit, 1 pre-Social Security |
| … not named | 11 (4 need, 7 spending): halves 3, no upside 7 (6 spending, 1 need: SR-2_r13), under half the gap 1 |
| The named change with against without it, over 1,000 paths | more by more than 5: 39; by 1 to 5: 24; as many: 1; fewer: 0 |
| Weakest markets: fires | 0 (the base plan funds more on 14, by 4 paths at most) |
| Numbers the prose must hold | 43 / 62 / 72 becomes 49 / 65 / 77 (the label adds 3 / 9 / 11, the markets claim 0 / 7 / 7) |
| Required phrases | 17 / 22 / 27 becomes 21 / 26 / 32, by the spec's count |
| The ten-plan slice | 24 labels, 14 phases with none, 3 labels that differ from the lead, 3 plans where the markets claim fires |

### Step 5b's recount

Built 2026-12-17, `benchmark/mvp1/label_table.md`, through the harness on all 252
records, against [the counts above](#steps-5b-and-5cs-counts). Every plan ran the
undo replays and passed the self-check, and no tested phase was short. Median / 90th
percentile / most, per plan, where three figures are given.

| What | Design | Build |
| --- | --- | --- |
| Changed phases tested | 965 | 965 |
| Labelled (conversions / withdrawal mix), a near tie under its larger effect | 644 (404 / 240) | 643 (404 / 239). The one fewer is SR-5_r9's partial-benefit withdrawal mix, which lies at the floor: a full search puts it a few cents over $500 a year, and the quicker test finds the path still funds the plan's spending less $500. It also gives the build's partial benefit 67 (68), the same as the lead 528 (529) and none on spending plans 202 (201) |
| Labelled, by phase | 151, 68, 165, 151, 109 | 151, 67, 165, 151, 109 |
| The same as the lead / differs | 529 / 115, all 115 conversions | 528 / 115, all 115 conversions |
| None (need plans / spending plans) | 321 (120 / 201) | 322 (120 / 202) |
| Near ties | 1 (IV-1_r6, partial benefit) | 1 (IV-1_r6, partial benefit) |
| Short | — | 0 |
| Negative effects beyond −$500, logged | 31, all withdrawal mixes | 31, all withdrawal mixes |
| Self-check failures | None expected | 0 |
| Withdrawal mixes that take nothing out | 92 of 950; the only test of 24 phases with no label; the lead's own change in 25 phases the conversions label | The same |
| The withdrawal phrase against the lines against the base plan | Agrees on 231 of 240; opposite on an account on 6 | Agrees on 229 of 238; opposite on 6. The build counts the withdrawal-mix labels that carry a phrase: not SR-5_r9's, and not the near tie, which names the withdrawal mix without one |
| Withdrawal mixes that move the span's HSA draws | 102 of 950 (97 by more than $500); 21 labels by more than $500 a year | 101 (64 by more than $500); 21 labels. The build nets the span's years, as the link holds them; the design summed each year's change unsigned |
| Plans with the disclosure | 140 | 140 |
| Plans with a label | 226 (31 of the 57 spending plans) | 226 (31) |
| The label the same with later years held at the optimized plan's dollars | 951 of 965 | 947: of the other 18, 4 move to the other change, 6 lose the label and 8 gain one; 11 of the 18 are on spending plans, and the 5 spending labels lost are all under $600 a year |
| Need-plan labels whose all-path effect is above $500 | 393 of 601 (51 below −$500) | 393 of 601 (51 below −$500, 157 within) |
| The label's effect | — | Need plans $6,629 / $33,843 / $185,835 (10th, 50th, 90th percentile). Spending plans $522 / $625 / $976 a year; 18 at $600 a year or less, 38 at $1,000 or less |
| Conversion labels whose later conversions fall by more than $500 | — | 256, all because the income cap fills, none because the balance is smaller |
| The replay's seconds per plan | About 0.3 on a need plan, 2 on a spending plan | Need plans 0.3 / 0.4 / 0.5 (median, 90th percentile, most); spending plans 1.9 / 2.7 / 3.7 |
| Numbers the prose must hold | 43 / 62 / 72 becomes 49 / 65 / 77 (the label adds 3 / 9 / 11) | The label adds 3 / 9 / 11, as designed; 43 / 62 / 72 becomes 48 / 64 / 74. The design's after also holds step 5c's markets claim |
| Required phrases | 17 / 22 / 27 becomes 21 / 26 / 32 | The label adds 3 / 5 / 5, one per labelled phase and one for the disclosure; 17 / 22 / 27 becomes 19 / 26 / 32 |
| Claims payload, characters | — | 11,756.5 / 13,460 / 15,291 becomes 13,059 / 15,141 / 16,749 (median, 90th percentile, most). The before already holds the account lines |
| `placeholder-2` on the code-written prose and the plain prose | At least 251 | 251 of 252 on each, strict and lenient; the one failure is IV-5_r4's `direction_words`, step 6's known work |
| `placeholder-2` on the code-written reply, with the table | — | Strict 147 of 252, against 155 at step 5's commit (its table did not measure the reply; counted again on that commit). Of the 8 new failures, 7 are plans whose own line is $500, read against "None adds more than $500" (`plan_attribution`), and one is the near tie, IV-1_r6, whose row name reads as a rank (`forbidden_phrases`). Of the 97 before, 94 are a figure in one plan's column (a count such as a bracket's years, a rate or a dollar figure) that the guard also finds given to the other plan (`plan_attribution`); the rest are three `number_provenance` failures and IV-5_r4's `direction_words`. Step 6's work |
| Leak scan | — | No protected term, no rule's line, no single-year figure in a tagged phase |
| The account lines add to Savings held | Every phase end, both plans | Every phase end, both plans; no miss of more than a cent |
| Account lines printed and moved, by phase end | The spec's table | The same, cell for cell, and the account the plans differ on most |
| Account rows per plan, every end shown | 15 / 19 / 20, least 8 | 15 / 19 / 20, least 8 |
| Plan sides whose rounded parts add to Savings held only within $1 or $2 | 652 of 2,110 | 655. The build rounds halves up, as the table prints; the design rounded them to even |
| Small rows (under $1,000) | 373 taxable, 73 pre-tax, 29 HSA | The same, and no Roth row |
| The heirs' tax rate within 0.5%, split off | About 38 plans: 21 by the HSA, 17 by the pre-tax account | 38 base plan sides: 21 and 17. The design read the base plan only; the build also reads the optimized plan's side and finds one, BU-5_r3's, by the pre-tax account |
| … split on | About 182 of the 194 | 193 base plan sides, the third reader alone 180; it gates nothing since the owner's ruling |
| `tag_table`'s new routes | — | Both pass: the bound from what the taxable and Roth accounts open a phase with forms on 7 plans, a two-year tagged phase's year solves on 3, and neither comes inside the reader check's margin. The table's own route passes on 229, as before |

## What happens to packet 1

- Packet 1 and guard `placeholder-2` served until the switch at step 6. Packet 1 is
  still served to engines that name no replay rules (the stub), and judged by the
  thirteen checks as before. `packet_table`'s committed tables stay as packet 1's last
  record; the tables that hook the harness (`packet2_table`, `label_table`) were rerun
  on packet 2.
- The paid slice of 2026-12-14 (ten plans, packet 1) is the "before" record. Its log is
  not in the repository; the viewer must still load such a log.
- The other 242 plans of that run are not run on packet 1.

## Risks and fallbacks

| Risk | Sign | Fallback |
| --- | --- | --- |
| The model cannot hold the phase lines | The paid slice fails `number_provenance` or `must_say_present` on phase claims | Make the impact may-say as well, then narrow what else is must-say, and report to the owner. Code does not print the phase sections (the owner's decision of 2026-12-15) |
| The tax trace is slow or heavy | Step 1's timing | Turn the switch off; claims fall back to counts and the no-cause sentence |
| A guard check cannot be both passed by correct text and failed by its seeds | Step 6's canaries | Leave it off, report it, and narrow what the model may say instead |
| A tag sentence trips `status_words` | Step 5's table, judged by `placeholder-2` | Change the sentence, not the status rule; the forms in the spec are a design |
| The reserved phases' precedence is wrong for real plans | Synthetic tests only until an engine reaches them | Keep them switched off for real plans; the order is the owner's to set |
| The leak check fails | Step 3 | Show taxable income only in untagged phases, and ask the owner |
| The trace enters a log or a saved state | Step 1's tests | The reader must hold nothing a dump can reach; drop it once the comparison is built |
| A label reads as "the rest of the plan kept" | Step 6's seeds, the paid slice | The sentence names the rule ("every other year left to the optimized plan's rules"); the later years' dollars are logged, and `label_table` shows the label under held dollars |
| The replay seconds on spending plans | Step 5b's table | The quicker test; if still slow, turn `ANALYST_AGENT_UNDO_REPLAYS` off, which removes the labels and the markets claim and nothing else |
| The prose cannot hold the added numbers | The paid slice | The spec's three levers, in order; code never prints the sentences |
| A reader works out the heirs' tax rate from the account lines | `label_table`'s reader check | Ruled disclosable on 2026-12-17 (L1 a) |

## Decisions needed from the owner, and when

| Decision | Needed by |
| --- | --- |
| Whether the heirs' tax rate is a key assumption | Ruled on 2026-12-17: it is (the spec's decision L1 a), and savings by account prints |
| The three additions' decisions L1 to L7, L13 and L14 | Taken on 2026-12-17: L1 (a), L2 (a), the rest as recommended |
| Decisions L8 to L12 and L15, and whether to build step 5c at all | Before step 5c |
| The order among the reserved phases | Before a plan reaches one |
| Whether the other 242 plans run, after the owner reads the ten-plan slice | After step 8's first run |

Taken on 2026-12-15, after the plan was written: a dollar line has changed when the plans
differ by more than $500; the base plan's withdrawal order is said with the decisions
(step 5's phase claims carry it); the model may word the whole packet, and code prints
only the table; the owner reads the ten-plan slice before the other 242 run.
Taken on 2026-12-16: keep the tax-detail switch on; after step 2, keep the effective
rate's half point and the paths' 0.5% share as their floors, for now.
Taken on 2026-12-17, after step 3: accept the residual route toward a protected line;
taxable income stays in tagged phases. After step 4: keep the stricter `pretax_balance`
link on the phase holding the first RMD year.

Step 1 was built on 2026-12-16. Over the 252 records the switch changed no result and no
time beyond the run-to-run noise (in all, the switch on took 0.4% less). Its peak memory
was measured on each spec's first record only (36 simulations of 18 records), because the
allocation tracer slows the simulation it measures: about 0.5 MB more with the switch on.
The owner kept it on (2026-12-16).
