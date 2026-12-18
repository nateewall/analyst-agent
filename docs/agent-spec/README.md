# Analyst agent spec

As of 2026-12-16. This is the spec the scaffold in this repository is built from. It
stands on its own. The plan to run and tune the agent is in
[`docs/prototype-plan`](../prototype-plan/README.md).

The analyst agent explains how optimizing a plan improved it. One run takes a base
plan, finds its weaknesses, optimizes it, simulates the result, compares the
optimized plan with the base plan, and explains the improvement: how much each
weakness changed, and which weaknesses remain. The engines do the math, a supplied
weakness library measures the weaknesses, code compares the plans and writes the
claims, and the model only words them.

A redesign of the explanation, approved in outline and built through its step 5b (the
engine's path outcomes, the phases, the weakness tags, the links, packet 2, and in each
phase the most impactful change and savings by account; packet 2 is built but not yet
served), organises it by cashflow phase: what the optimized plan changed in each phase, what that did to income,
brackets, tax and the plan's cover, and weaknesses as tags on those changes. See
[`cashflow-phases.md`](cashflow-phases.md) for the design and
[`cashflow-phases-plan.md`](cashflow-phases-plan.md) for the build plan. The owner's three
additions of 2026-12-17 (the most impactful change in each phase, the change that costs
heirs the most in the strongest markets, and savings by account at each phase end) are
designed there as build steps 5b and 5c; step 5b is built and step 5c is not. Until it
is all built, this page describes what runs.

## Scope

The prototype supports **one run** and nothing else, for **people already in
retirement**: no wages and no contributions to any account from the plan's first year
on. They may still be waiting to claim Social Security or a pension. Pay for
part-time or consulting work counts as work. On Owl, a plan for someone still working
is handed to the advisor as `out_of_scope`; the stub engine, a wiring stand-in, does
not check. Owl could not choose how much anyone saves in any case: it takes
contributions as fixed inputs. What Owl can and cannot support
from the original plan, and what each capability costs in time, is in
[Owl coverage and speed](../owl-coverage/README.md).

| In scope | Out of scope for now |
| --- | --- |
| One base plan in, one explanation out | Plans for people still working |
| Plans for people already in retirement | Least-sacrifice changes and choosing the next lever |
| Weakness evaluation on the base plan and on the optimized plan | Data-gap reports |
| One optimization and one simulation of each plan | Rules of thumb and comparable strategies |
| A code-owned comparison of the two plans | Preset what-ifs |
| An advisor-facing explanation, checked by the output guard | Client preferences, challenges and any return path |
| Production-shaped logs | Multi-pass loops, run budgets, targets and stop rules |
| | Session workspaces and saved plan versions |
| | Client-facing wording, outside callers |
| | LangSmith or any other tracing service |
| | Counterfactual cards and regret matrices in the answer (they run beside it; below) |

The agent calls no tools. The harness makes every engine and library call, in a fixed
order, and hands the agent a locked list of claims to word.

**Counterfactual tools.** The core tier of the counterfactual tools (what a changed
assumption does to the plan, and what being wrong about it costs) is in the repository
at the engine layer: `analyst_agent.counterfactual`, documented in
[`docs/counterfactual-tools`](../counterfactual-tools/README.md). It shares this run's
engines, market sets, metrics and log, and its base scenario reproduces this run's
figures. It is not part of the run: nothing in the explanation comes from it yet.
[single-run-fit.md](../counterfactual-tools/single-run-fit.md) sets out what joining
the run would need.

## What is supplied separately

The internal environment supplies these. Each has a stand-in in the scaffold so the
run works before it arrives, and each plugs in from the environment with no edit to
the code.

| Component | Supplied as | Stand-in in the scaffold | Plugs in at |
| --- | --- | --- | --- |
| LLM gateway | The internal gateway and its contract | Anthropic API, or a draft HTTPS adapter | `ANALYST_AGENT_LLM_PROVIDER`: a factory returning a LangChain `BaseChatModel` |
| Optimizer and simulator | A Python package and its contracts | For prototyping, Owl as the optimizer and the replay of its plans as the simulator (`ANALYST_AGENT_ENGINES=owl`, see [Engines](#engines)). For tests, a closed-form toy (`engines/stub.py`). | `ANALYST_AGENT_ENGINES`: a factory returning `Engines` |
| Plan schema | With the engine contracts | `PlanDocument` with an opaque `body`: an Owl case (`owl-case-1`) for Owl, a small demo schema for the stub | The plan file a caller sends |
| Weakness signatures and rules | A library of rules | For prototyping on Owl, six interim rules that read the plan's years (`ANALYST_AGENT_WEAKNESSES=interim`, see [The interim library](#the-interim-library)). By default and for tests, three stand-in rules (`weaknesses/stub.py`). | `ANALYST_AGENT_WEAKNESSES`: a factory returning `WeaknessLibrary` |

Also needed, from other owners:

| Input | Owner | Placeholder |
| --- | --- | --- |
| Must-say list and vocabulary table for the output guard | Compliance | Placeholder lists in `explain/guard.py` and `explain/claims.py` |
| Published market sets, metric definitions, key and protected assumption split | Data science | `placeholders.py` |
| Benchmark base plans with hidden labels | Benchmark owner | One demo plan |

## Role

What the agent does:

- Words a locked list of claims about one run, for an advisor, leading with the result.

What it never does:

- The math. Every figure comes from an engine run or a weakness evaluation.
- Decide what improved. The comparison is code.
- Choose inputs: the plan comes from the caller, the market set from the settings.
- Write or change a weakness rule, a claim or a figure.
- Keep memory between runs, or call a tool.

### The agent at a glance

| Part | Spec |
| --- | --- |
| Model | One model, reached through the LLM gateway. The prototype starts on a Haiku-level model (`claude-haiku-5-5`). |
| Instructions | The role, the never list above, the persona, and the rule that both engines are presented. No guardrail depends on them. |
| Tools | None |
| State | None |
| Input | A locked list of claims (the explanation packet) |
| Output | Text. It must pass the output guard, or the code-written reply is sent instead. The code-written reply is also sent when the model declines or its call fails. |
| Calls per run | One |

## The run

```mermaid
flowchart LR
    plan([base plan]) --> evaluate["1 Evaluate<br/>simulate base · find weaknesses"]
    evaluate --> optimize["2 Optimize"]
    optimize --> simulate["3 Simulate<br/>optimized strategy"]
    simulate --> compare["4 Compare<br/>find weaknesses · compare plans"]
    compare --> explain["5 Explain<br/>claims · agent words them"]
    explain --> guard{"6 Guard"}
    guard --> advisor([advisor])
    evaluate -. cannot represent .-> handoff([hand-off to advisor])
    optimize -.-> handoff
    simulate -.-> handoff
```

| Step | Actor | What happens | Hands on |
| --- | --- | --- | --- |
| 1 Evaluate | Simulator, weakness library | Simulates the base plan as it stands on the run's market set. Runs every weakness rule on it. | The base plan's metrics and weaknesses |
| 2 Optimize | Optimizer | Solves for the best strategy for the base plan under the fixed assumptions | Yearly contributions, conversions and withdrawals |
| 3 Simulate | Simulator | Runs the optimized strategy on the same market set and seed | The optimized plan's metrics and unfunded rate |
| 4 Compare | Weakness library, code | Runs the same rules on the optimized plan. Compares every metric and every weakness with the base plan. | The comparison |
| 5 Explain | Code, then the agent | Code turns the comparison into tagged claims. The agent words them. | Text for the guard |
| 6 Guard | Code | Checks the wording. If it fails, or the model declined or its call failed, sends the code-written reply. Logs the wording in full. | The response |

The harness makes every call and attaches the market set and seed. The caller cannot
choose them, and the agent never sees them.

### Comparing the two plans

For every metric, the comparison records the base value, the optimized value and the
improvement (positive means better, in that metric's direction).

For every weakness either plan shows, it records a status and an improvement:

| Status | Base plan | Optimized plan |
| --- | --- | --- |
| Resolved | Present | Not present |
| Remaining | Present | Present |
| New | Not present | Present |
| Absent | Not present | Not present (not reported) |

The improvement is the change in the rule's measure, in its unit and direction, and
the relative improvement is that change as a share of the base value. A rule must
measure both plans the same way; if it does not, the run fails as a bug.

When both simulations have yearly rows (on Owl, since cashflow phases build step 2), the
comparison also holds the plans' cashflow phases, built by code from the rows, the path
outcomes and the mean-path estate alone (`analyst_agent.phases`, contracts in
`contracts.phases`): `phases` (each phase's years, and each plan's sums and counts in it,
never yearly averages), `changes` (each line on both plans, its floor and whether it moved
higher, lower or not, the bracket in most years, the lead decision, any swap) and
`rollup` (lifetime tax split at the first RMD year; `running_tax_below_after`, the last
year the optimized plan's running tax is not below the base plan's, after which it is
below for good; the estate before and after heirs' tax). Since build step 3 it also
holds `links` (on each phase where the optimized plan's RMDs are lower, the
`pretax_balance` link: whether they are lower because its pre-tax balance is, the RMD
share of the prior balance being the same on both plans), `placements` (where the
weakness library places each weakness among the phases, with no year and no number; see
[Weakness library](#weakness-library)) and `tags` (each weakness named in a phase, with its
status, whether the change there addresses it or adds to it, and the decision line that
earned it; `phases.tags`, by the rules of
[the tags](cashflow-phases.md#weakness-tags)). Since build step 4 `links` holds every link
of [the Causes](cashflow-phases.md#causes), each with its terms, whether it passed and
whether code may write "because" (the tested term carries at least half the change): per
phase `income_parts`, `bracket_from_income` (one per impact that moved), `pretax_balance`
and `account_empty`; per plan `lifetime_parts`, `estate_parts`, `success_paths`,
`severity_mix`, `stress_arithmetic` (one per stress) and `path_tax` (a pattern, never a
cause word). `path_evidence` holds the path tests: on the paths only one plan funds, and
on the paths both fail where severity reads larger and deeper as shown, how many paths
there are, on how many the failing plan had paid more than $500 more tax before the year
it first fell short, the least, median and largest difference, what the funding plan
still held, and, for the paths only the base plan funds, each path's year and figures. It
is read from each path's tax and savings, which the simulator keeps behind the switch and
the harness reads after the run; the traces are never logged. With the switch off, or a
trace the simulator no longer holds, the evidence holds counts only, and `path_traces`
says which (`read`, `off` or `missing`); with no path outcomes there is no evidence.
Since build step 5b each phase's lines include the four accounts' balances at its end
(taxable, pre-tax, Roth and the HSA, in today's dollars), which must add to Savings held
within a cent on both plans or the run fails; and `links` holds, for each changed phase
whose Roth conversions or withdrawal mix moved, an `undo_effect` link of grade `replay`:
the optimized plan replayed on the average-return path with that change taken out of the
phase's years and every other year left to its rules, and how much less of the plan's
goal (the estate after heirs' tax, or on a spending plan the yearly spending) it then
reaches. Its terms are keyed by change and never by a year, and it passes when one
change adds the most, or two about the same (a near tie), by more than $500 (see
[the label](cashflow-phases.md#the-most-impactful-change-in-each-phase)). The replays
come from the simulator's optional reader (`engines.base.UndoReplays`, read with
`undo_replays_of`), behind `ANALYST_AGENT_UNDO_REPLAYS` (on by default; off changes no
engine figure and gives no label), and `Comparison.undo` names the reader's version, or
says `off` or `missing`. An undone plan's rows, balances and estate before heirs' tax are
never logged.
What each metric reading is said as, and with what, is `phases.readings` (not logged; the packet reads it from build step 5). `comparison_rules`
names the rules they were built by (`phases-0.3`); with no rows, as on the stub, the
others are empty and it is None. The two plans' rows must agree on the year, the ages and
the need in every year, the path outcomes must cover the same paths and the same stress
paths, a trace must hold every path and year of its plan, and the estate must
be the last row's balances to the cent; if not, the run fails as a bug (`HarnessError`).
They are logged on the `comparison` record, and since build step 6 packet 2 words them
for the model and the code-written reply (served to the Owl engines that name their
replay rules). The cut, the lines and the floors are in
[`cashflow-phases.md`](cashflow-phases.md).

## Inputs and outputs

### Request

| Field | Holds |
| --- | --- |
| `plan.plan_id` | The caller's ID for the base plan |
| `plan.schema_version` | The plan schema the body follows |
| `plan.body` | The plan, as the supplied engines and weakness rules read it. The scaffold never reads it. |
| `render` | Who the wording is for. Only `advisor` is allowed. |

Any other field is rejected, so a caller cannot supply a market set, a seed or an
assumption.

### Response

| Field | Set by | Holds |
| --- | --- | --- |
| `request_id` | Entry point | Joins the response to its log records |
| `status` | Code | Answered, handed to advisor, or refused |
| `reason_code` | Code | Why it was handed off or refused |
| `note` | Engine, on a hand-off | What the engine could not do, for the advisor: for example "The fast simulator does not yet cover pension income, so this plan needs an advisor's review." |
| `comparison` | Code | Every metric and weakness, base against optimized, and the cashflow phases when the simulator gives yearly rows |
| `claims` | Code | The explanation packet: the locked, tagged claims |
| `text` | Agent, after the guard passes it | The explanation, or the code-written reply |
| `standard_reply_used` | Guard | True when the code-written reply was sent: the agent's wording was blocked, the model declined, or its call failed |
| `run_ids` | Harness | Every engine run and weakness evaluation behind the figures |

### Fixed outcomes when a full answer is not possible

| Situation | What the caller gets |
| --- | --- |
| The request has an unknown field or a malformed plan | Refused: `invalid_request` |
| Client-facing wording is asked for | Refused: `render_not_entitled` |
| The engine cannot represent the plan | Handed to the advisor: `cannot_represent` |
| The client is still working (wages or contributions in a plan year) | Handed to the advisor: `out_of_scope` |
| The simulator does not cover the plan (on Owl: for example a pension, or savings held by both spouses) | Handed to the advisor: `out_of_scope`, with a note naming what is not covered |
| The model declines to word the claims | The code-written reply |
| The model's wording fails the guard | The code-written reply |
| The model call fails after its retries | The code-written reply; the log keeps the error |
| The spend stop refuses a model call, or its ledger cannot be read or written | The run stops with an error (`SpendCapReached`, `SpendLedgerCorrupt`, `SpendLedgerUnusable`): a refused call is not a failed one |
| A supplied component breaks its contract | The run fails with an error. This is a bug, not an answer. |

## Division of authority

| Decision or output | Who makes it | How the limit is enforced |
| --- | --- | --- |
| The base plan | The caller | The request carries a plan and nothing else |
| Assumptions and the market set | The firm | Set in the settings, attached by the harness, fixed for the run |
| The optimized strategy | Optimizer | The agent cannot supply or change it |
| How each plan holds up | Simulator | Same market set and seed for both plans |
| Which weaknesses a plan has, and their size | Weakness library | The agent adds none and changes none |
| What improved, what remains, what is new | Code | The comparison; not a tool, not the model |
| Figures and claims | Code, from run records | Every figure carries its run ID |
| Wording | Agent | Inside the claims, then checked by the guard |
| What to do with the result | Advisor | The agent has no write or send action |

## Engines

The harness-side contract is `Optimizer` and `Simulator` in
`src/analyst_agent/engines/base.py`. The supplied package is wrapped behind them by a
factory. Every implementation must:

1. Answer `optimize(plan, strategy_id)` for the plan and strategy it was given, with
   the strategy's yearly cashflows and its `decisions`: each named decision with one
   value per plan year, year 0 being now. That is how the counterfactual tools carry
   the run's strategy into a scenario.
2. Answer `simulate(plan, solution, market_set)` with every metric in
   `placeholders.METRICS` and the unfunded rate, on exactly the market set passed.
   With `solution=None` it simulates the base plan as it stands.
3. Be deterministic: the same plan, strategy, market set and seed give the same figures.
4. Raise `CannotRepresent` for a plan it cannot model. Any other exception is a bug.
5. Name its build in `version`.

`tests/contract/test_engine_contract.py` checks these against whichever engines are
configured, with no figures named, so it passes unchanged on the stub, Owl and the
supplied engines. The engine contract is version 0.6.0. A simulator may also report
`SimulateResult.empty_account_draws` (see Owl below); it is optional and logged only.

Since contract 0.4.0 a simulator may also report `SimulateResult.yearly`: the plan's
years on its mean path, one `TaxYear` row a year. The mean path is the single market
path on which every year earns the average returns and inflation the plan was solved
at. The simulator replays each plan there by the same rule it uses on that plan's
simulated paths, so both plans' years are measured on the same path with the same tax
formulas, and the rows do not depend on the market set. Each plan keeps its own rule,
though, and on Owl the two rules differ in more than the strategy (see Owl, yearly
rows). Each row gives, in today's dollars to the cent:

- the year, each person's age, and the year's price level on the mean path;
- the need, what was spent, and whether the year was funded;
- Social Security, other income, the RMD, each withdrawal, the Roth conversion, the
  taxable part of an HSA draw, and any surplus put into the taxable account;
- interest, dividends and gains, taxable Social Security, ordinary income, the
  deduction available and used, taxable income and MAGI;
- federal tax, capital-gains tax, NIIT, the early-withdrawal penalty, state tax and
  their total, and, apart, Medicare premiums with the IRMAA surcharge and tier;
- that year's federal rates and bracket tops, the rate on the next dollar of taxable
  income, and how much more taxable income fits in its bracket;
- what one more dollar of Roth conversion would cost in federal and in state tax, and
  the conversion that would fill the bracket. These differ from the two before while
  Social Security is still being phased into taxable income (each dollar of income can
  make up to $0.85 of benefits taxable), while the senior deduction phases out, and
  while income is below the deduction;
- the four balances at the end of the year.

`contracts.TaxYear` defines each field. The rows are optional: a simulator that does not
compute them leaves them empty, as the stub does. The run logs them on each
simulation's `engine_run` record. The interim weakness rules read them (see
[The interim library](#the-interim-library)), so they reach the packet only through
those rules' measures and words. No row reaches the packet or the model itself (MVP1
step 5).

On 2026-12-09, with the base plan's new rule on Owl (B0h, below), the description of
`hsa_taxable` changed from "0 for the base plan" to "0 before the year the HSA's holder
turns 65": on Owl a base plan's rows can now tax an HSA draw from 65. The contract's
shape did not change, so its version stayed 0.4.0 (weakness contract 0.2.0): a
contract's version changes with its shape (`tests/test_plugins.py`). The engine's own
version names the rule (`REPLAY_VERSION`, replay3-v0hb0hr20261209). On 2026-12-10 V0h's
top-up changed (below) and the contract did not, so only the engine's version moved
(replay4-v0hb0hr20261210).

Since contract 0.5.0 (cashflow phases, build step 1) a simulator may also report what
each simulated path did and the estate on the mean path, for the comparison by cashflow
phase that is being built:

- `SimulateResult.paths` (`SimulatedPaths`), in the market set's path order: the plan
  year in which each path first fell short of the need (none on a path that counts as
  funded, including one funded only within the simulator's tolerance), the share of
  the need it would have to cut, and, on the stress paths, whether it is funded under
  each stress. They must reproduce the simulator's own metrics by the definitions it
  states: on Owl the share of paths with no short year is the probability of success,
  the median cut over failing paths is the shortfall severity, and each stress risk is
  the unstressed funded share on the stress paths less the stressed one.
- `SimulateResult.estate` (`MeanPathEstate`): the estate on the mean path, before
  heirs' tax (the last row's four balances) and after it (what heirs keep once the
  simulator has taxed what heirs pay income tax on), so no other part of the agent
  holds the heirs' rate. The two differ by the heirs' tax to the cent, so what heirs keep
  is never the larger, and the two are equal when heirs owe nothing.
- `TaxYear.funded_within_tolerance`: whether the year's spending reached the need
  less the tolerance a simulated path is judged by. It is the row's own test, not the
  path's: a path is judged on a replay of its own at the lowered need. It is true
  wherever `funded` is. Three more fields, `wages`,
  `contributions` and `pretax_penalty_applies`, are for the working-years phases the
  design reserves; no simulator fills them yet.

All are optional: None from a simulator that does not report them, as the stub
does. The run logs `paths` and `estate` on each simulation's `engine_run` record, and
since build step 2 the comparison's phases read them with the rows (see
[Comparing the two plans](#comparing-the-two-plans)). A simulator may also keep, for the simulations it ran last,
each path's tax paid to date and savings held at the start of every year
(`engines.base.PathTrace`), read back by its `path_trace` (see `path_trace_of`). Owl
keeps its last four simulations, so a run finds its own two unless other runs have
simulated more than two plans since; the reader then returns None.
That trace is never on a result, so it is never logged and never in the run's state.
On Owl it is kept behind `ANALYST_AGENT_PATH_TAX_DETAIL` (on by default; off changes no
engine figure, but since build step 4 the comparison's path tests then hold counts only,
and `Comparison.path_traces` says whether the traces were read, off or missing). The
weakness contract moved with it (0.4.0), because the subject a weakness library reads
embeds the simulation. The engine's version is
owl-2026.11.19+adapter8+replay5-v0hb0hr20261210: neither rule changed, and every
figure is the same as before.

Since contract 0.6.0 (cashflow phases, build step 5b) a simulator may also replay the
optimized plan on its average-return path with one change, its Roth conversions or its
withdrawal mix, taken out of some years and every other year left to its own rules
(`engines.base.UndoReplays`, read through its `undo_reader`; see `undo_replays_of`). The
comparison reads it for each phase's most impactful label, and the harness drops it after
the comparison step; nothing it returns is on a result. A simulator without it is never
asked, and no published shape changed. Owl's (`engines/owl/undo.py`, version `undo-1`)
rebuilds the optimized plan's replay rules and sets the conversions, or the planned
taxable, pre-tax and Roth withdrawals, to nothing in those years, so a year without its
withdrawals is met by the rule's own fallback order; on a plan judged on spending it
finds the most the path can spend a year by the replay's own bisection. It is kept behind
`ANALYST_AGENT_UNDO_REPLAYS` (on by default). Owl's `simulate` and every figure it reports
are unchanged.

An engine package that supports scenarios also sets `Engines.counterfactual`, so one
plug-in serves the counterfactual tools too. Its base scenario must reproduce
`optimize` and `simulate` exactly; `tests/contract/test_counterfactual_contract.py`
checks that.

### Owl, the prototype engine

For prototyping, the optimizer is Owl
([mdlacasse/Owl](https://github.com/mdlacasse/Owl), package `owlplanner` 2026.11.19), a
US retirement planner that optimizes withdrawals, Roth conversions and spending with
linear programming, and the simulator replays Owl's plans on the market paths without
Owl (`src/analyst_agent/engines/owl/replay/`). `ANALYST_AGENT_ENGINES=owl` selects
both; `uv sync --group owl` installs Owl. The adapter is `src/analyst_agent/engines/owl/`.

- **The plan** is an Owl case (`schema_version` `owl-case-1`), plus other income by
  year. Every key is checked against Owl's schema, because Owl silently defaults a
  misspelled key and a missing birth date. Market rates, tax-law timing, Social
  Security cuts and excess medical inflation are refused in the plan: they are the
  firm's assumptions, set from the scenario library.
- **Tax law.** The base assumes current law: the 2025 tax law (OBBBA) with no end date
  (Owl's year 2099; scenario library `owl-placeholder-1`, since 2026-12-09). Owl still
  ends the senior bonus deduction after 2028, as the law provides. A return to the tax
  rules from before 2018 (their rates and brackets, and their smaller standard
  deduction) is a scenario, `tax_cuts_expire`, from 2032. Until 2026-12-09 the base
  itself switched to those rules in 2032, and the scenario `tax_cuts_expire_early`
  moved the switch to 2028.
- **Retirees only.** Wages, months worked or a contribution to any account in a plan
  year raise `OutOfScope` (a kind of `CannotRepresent`), and the run is handed to the
  advisor as `out_of_scope`. Pay for work, including part-time and consulting, belongs
  in wages; the adapter cannot tell work income entered as other income. Pensions and
  Social Security go in the case's `fixed_income`, rent in `net inv`, other income not
  from work in `other inc`. The five years before the plan may hold past wages and
  contributions: Owl reads them for the Social Security earnings test and the Roth
  five-year rule.
- **Optimize** solves the case's objective (maximum spending or maximum bequest) with
  Owl at the assumed mean rates. The strategy is Owl's Roth conversions and
  withdrawals by person and year. Spending is always first-year spending in today's
  dollars, the amount `netSpending` sets. Owl's solve is a loop that can settle at
  different points (about 0.4% apart on one scenario of the demo case), so each
  optimum is the better of two solves: one free, one with the first's Roth conversions
  pinned. The solver gap is the wider of the spread between them and Owl's stopping
  rule (0.1% of the objective, Owl's $100 absolute tolerance on its own objective, or
  looser `relTol` and `gap` the case sets, widened when the loop oscillates). When two
  solves are compared, each one's gap is taken on its own objective and the two add.
  A loop that stops because an iteration cannot be solved is not an optimum.
- **The spending need.** A maximum-bequest case states a need (`netSpending`). When
  Owl cannot settle the largest estate that funds it (no plan is feasible, or the
  loop does not settle), the plan is solved for the most it can spend instead. If
  that is below the need by more than the solve's precision (at least 0.1%), the plan
  is short: the spending plan is recommended, and both the base plan and the
  recommended one are judged at what the plan can fund. Otherwise the need counts as
  funded and is still the level judged. The optimizer's result carries the
  stated need, the level judged, and the most the plan can fund (`SpendingNeed`), and
  the run log records them. Only when Owl can do neither is the plan handed to the
  advisor (`cannot_represent`).
- **Owl's optimum is not proven.** Another strategy's conversions can lead Owl's loop
  to a better point than its own optimum: about 0.6% better on a couple's case (an
  estate $4,531 larger under `higher_inflation`). Owl's
  optimizer therefore declares itself not exact. Where a strategy beats the optimum,
  the counterfactual tools report its regret as zero and flag it, instead of stopping
  as they do for an exact optimizer. Regret is always measured from the optimizer's
  own optimum, so the card and the matrix agree.
- **Simulate.** Owl solves each plan once. Since MVP1 step 2 the simulator replays it
  on every path of the market set by a fixed rule, ported from the replay study
  (`benchmark/owl_replay/`, rules revision 2026-12-06b). Nothing is solved per path, so
  no figure uses hindsight. A rule decides each year from what is known at its start:
  the path's balances, its price level so far, and the plan's own amounts for that year.
  The year's taxes are settled within the year.
  - The optimized plan is replayed by **V0h, shares with guardrails**. Each year it
    converts the plan's share of the pre-tax balance (at most `maxRothConversion`) and
    draws the plan's share of each account. It takes at least the RMD and keeps ordinary
    income at the plan's level, cutting the conversion first, then pre-tax draws above
    the RMD. It tops up any shortfall from taxable, pre-tax, the HSA and Roth, in that
    order; from the year the HSA's holder turns 65, only the HSA within the year's
    medical costs comes before Roth (below). A surplus goes to taxable. Since 2026-12-09
    the plan's level is the ordinary income of Owl's own planned flows by the exact
    formulas: its pre-tax draws and conversions, the interest its taxable account earns
    at the plan's rates, other income, and taxable Social Security by IRS Publication
    915 on those same flows, with nothing carried over from Owl's loop. It is worked out
    in the case the plan was solved in, so a plan keeps its own level in any scenario.
    Before, the level was the ordinary income Owl's last solve charged, whose taxable
    Social Security is the share Owl fixed from its loop's previous iteration; Yearly
    rows, below, measures what that cost. As a rule, V0h is the study's V0 with one
    change, for the HSA, made in MVP1 step 2b (2026-12-08) and revised on 2026-12-09
    and 2026-12-10:
    - Before the HSA's holder turns 65, the HSA pays at most the year's medical costs
      (Medicare premiums and other medical costs), as Owl caps it.
    - From the year the holder turns 65 (the year of the birthday counts whole, as Owl
      counts 59 1/2), the HSA pays for anything. The plan's own HSA share still stays
      within the year's medical costs, as Owl planned it. The top-up may draw all of
      the HSA: the part up to what is left of the year's medical costs before Roth,
      and the part beyond them only after Roth (since 2026-12-10). So the top-up draws
      taxable, pre-tax, the HSA within the medical costs, Roth, then the HSA beyond
      them. Before, it drew all of the HSA before Roth, so a short year could spend the
      reserve the floor below keeps back for later medical costs, taxed as ordinary
      income, while Roth still held money. In a year the top-up does not reach the HSA
      beyond its medical costs, or reaches it with Roth already drawn in full, both
      orders draw the same.
    - From that year each year draws at least the HSA's start-of-year balance beyond
      what the later plan years' medical costs will use, over the plan years left
      (since 2026-12-09). That reserve is the later years' medical costs at this
      year's price level with medical prices' own growth above inflation, without any
      IRMAA surcharge (a later year's tier depends on income not yet earned), and not
      discounted. The last year has no reserve and draws all that is left, so the HSA
      is empty at the plan's end, the estimated end of life, and the floor never takes
      it below what later years' medical costs will draw from it tax-free. A draw above
      the year's need is deposited in taxable. MVP1 step 2b's floor spread the whole
      balance evenly over the years left, which drained what Owl's plan kept for the
      last years' medical costs (see Yearly rows).
    - The part of a year's HSA draw up to its medical costs stays tax-free. The rest is
      ordinary income: federal taxable income, MAGI (so IRMAA two years on), the income
      that sets how much Social Security is taxed, and state taxable income. It is not
      net investment income, carries no penalty after 65, and takes no part of a
      state's retirement-income exclusion, which Owl gives to pre-tax draws,
      conversions and pensions only.
    - California and New Jersey do not recognize HSAs, so there the part is not state
      income. Their tax on HSA contributions and earnings is not modeled, as in Owl.
    - From that year an empty HSA is not counted in the empty-account shares below:
      the rule empties it by the plan's end on purpose, and once Roth is empty a short
      year's top-up may still spend the reserve. Counted, a planned HSA draw from 65
      that finds the HSA empty would flag more than 5% of paths on 110 of the 144
      benchmark records, both before and after 2026-12-10. A path that falls short
      draws every account, the HSA included, so a failing path usually counts; so does
      a funded path on which the HSA ran out early. Drawing the HSA beyond medical costs
      after Roth keeps it on some of those funded paths: the average share of paths
      falls from 38.0% to 37.6%, on 45 records, by the most on IV-3_r5 (59.6% to
      53.2%), and rises on none (`decision_effects.md`).
    - The income cap reads ordinary income without the HSA's taxable part, so it does
      not cut conversions or pre-tax draws to make room for it. This matters only in a
      year whose spend-down floor is above its medical costs. In MVP1 step 2b, counting
      it gave the same figures on 16 benchmark records.
    - A holder who does not reach 65 within the plan keeps the cap in every year and
      has no floor.
  - The base plan as it stands is replayed by **B0h, the fixed order**: no Roth
    conversion; the RMD, then taxable, pre-tax beyond the RMD, Roth, and the HSA last.
    B0h is the study's B0 with one change, for the HSA, since 2026-12-09:
    - Before the HSA's holder turns 65, the HSA pays at most the year's medical costs,
      as Owl caps it and as in V0h. HSA money above that stays in the account.
    - From the year the holder turns 65, the HSA pays for anything, as in V0h: the part
      of a year's draw above its medical costs is ordinary income, by the same rules
      (California and New Jersey included). It is still drawn last, only once taxable,
      pre-tax and Roth are empty, and there is no spend-down floor, so HSA money the
      base plan does not need stays in the account. On a funded path the heirs pay
      their tax rate on it.
    - On every path where B0h never draws the HSA beyond the year's medical costs, that
      path's results are B0's bit for bit. Before, the base plan was replayed by B0,
      which caps the HSA at the year's medical costs in every year, so a path could fail
      with money left in it.
  - Before the holder is 59 1/2, V0h and B0h both keep Roth draws within Owl's limit:
    Roth draws to date stay within the Roth balance on 1 January of the plan's first
    year, plus conversions at least five years old, so earnings never come out before
    59 1/2. Roth money above that limit is not drawn that year.
  - The case's inputs (tax tables, Social Security, medical prices, starting balances)
    come from the scenario simulated, read as Owl's solve reads them. Balances entered
    at a later start date are taken back to 1 January at each path's own first-year
    return, as Owl does on each path of its own Monte Carlo, so every path holds the
    balances entered on the start date and only the rest of that year is at risk. Social Security is after the SSA earnings test on wages from the years
    before the plan. A strategy's decisions come from its own Owl solve. So the
    simulator carries only a strategy the engine solved: the recommendation, or a
    scenario's optimum. Any other strategy is `cannot_represent`. The strategy form
    on every simulated figure is `rule`.
  - A path succeeds when the plan funds the need in every year: the need as resolved
    above for a maximum-bequest case, otherwise the base plan's maximum first-year
    spending under the base assumptions. A shortfall within the solve's precision on
    spending counts as funded: a path that fails is replayed at the need less that
    share, and is funded if that replay funds every year. The share is 0.1% when the
    plan is the largest estate, since that solve holds spending at the need and its gap
    is on the estate. It is the solve's gap, at least 0.1%, when the plan was solved for
    the most it can spend. The three stresses use the same test.
- **What the figures mean under the replay.**
  - Probability of success: the share of paths funded, as above.
  - Shortfall severity: on failing paths, the median flat cut the plan needs to be
    funded, (need - sustainable spending) / need. It is not the share of lifetime
    spending left unfunded.
  - Sustainable spending: the 10th percentile over paths of the most the plan's rule
    can fund in every year, as a flat need in today's dollars, found by bisection.
    Funded paths are set to the need unless the 10th percentile reads them, so the
    per-path values are capped and are not paired across strategies. When it reads
    them, they are searched above the need, and the top of the search doubles until
    the figure is below it, so the figure is never the top of the search.
  - Median net to heirs: the after-tax estate left by following the plan at the
    need, in today's dollars, with no re-planning. It is 0 on a failing path, whose
    accounts are empty by then (except HSA money above the medical cap, on a path that
    fails before the holder is 65). The optimized plan leaves no HSA money when the
    holder reaches 65 within the plan; the base plan's HSA money is taxed at the heirs'
    rate.
  - Healthcare risk: medical prices two points a year faster. In Owl's model that moves
    Medicare premiums and the HSA cap only; the health part of the need does not grow.
    From 65 the cap holds only the optimized plan's own HSA share; either plan's
    top-up, and the optimized plan's spend-down floor, may go above it. There the
    stress also moves the HSA's tax-free part, and the reserve the floor keeps for
    later medical costs.
  - Early retirement and inflation risks: stock returns five points lower in each of
    the first ten years; inflation two points higher every year. Each risk is the drop
    in success on the first quarter of the paths (at least 10).
- **Figures and limits.**
  - The unfunded rate stays zero on the replay, so no packet carries it (owner,
    2026-12-11); the empty-account shares are monitored in the logs. The replay
    counts how often a planned draw met an empty account (a balance of $1 or less), by
    kind: taxable, tax-deferred, tax-free, HSA, Roth conversion, and any. The run logs
    those shares on each simulation's `engine_run` record (`empty_account_draws`). They
    are large: for the optimized plans of the 144 benchmark records, 59% of paths on
    average, and 28-49% on the four plans that succeed on every path, because a share
    rule on a path worse than the plan's mean empties an account before the plan does.
    The base plan's shares are zero, since it plans no draw. From the year the HSA's
    holder turns 65 the optimized plan's HSA is not counted, since V0h spends it down
    on purpose.
  - The stress metrics run on the first quarter of the paths.
  - Over the 144 benchmark records (`benchmark/mvp1/replay_table.md`), the optimized
    plan's success averages 0.680 and the base plan's 0.670. The optimized plan is
    ahead by 0.011 on average and by at most 0.049, equal on 17 records, and behind on
    8, by at most 0.004 (BR-7_r3, BR-7_r4, IV-2_r1, IV-2_r2, IV-2_r6, IV-3_r2, IV-3_r5,
    IV-5_r1). Before the decisions of 2026-12-09 (MVP1 step 3) the averages were 0.666
    and 0.640, and it was behind on 1 record. Almost all of the change comes from the
    tax law, which lifts the base plan more (+0.027 against +0.015); the base plan's
    HSA from 65 adds 0.002 to the base plan, and the new income-cap target and HSA
    floor move the optimized plan's average by less than 0.0001 (at most 0.002 on a
    record). The decision of 2026-12-10, V0h's top-up drawing the HSA beyond medical
    costs only after Roth, changes no record's success and leaves the base plan as it
    was. It changes how the optimized plan draws, by more than half a cent, on 8,101 of
    the 144,000 paths, on 67 records, and raises its median heirs on 15 records, by at
    most $3,694 (IV-2_r4); all seven figures are unchanged, to the cent, on 127 records.
    `benchmark/mvp1/decision_effects.md` measures each decision in turn.
  - After 59 1/2 the replay may draw converted money within five years of its
    conversion, which the IRS allows. Owl's plan does not: it keeps recent conversions
    in Roth at every age.
  - A simulation takes a few seconds on 1,000 paths: a median of 3.6 s and at most
    7.7 s over both plans of the 144 benchmark records, three at a time on four cores
    (`benchmark/mvp1/replay_table.md`).
  - Plans start in the year Owl treats as today, which the adapter pins to the
    planning date (`ANALYST_AGENT_PLANNING_DATE`, 2026-12-06 by default, recorded on
    every log record's manifest). With `today` instead, figures change on 1 January
    for the same inputs. Balances are as of 1 January unless the case sets
    `basic_info.start_date` (a missing, null or blank one is 1 January). "today", Owl's
    own default, is refused because the figures would change from day to day, and so
    is 29 February.
  - Solver options that start a search or a mixed-integer solve are refused: a
    claiming-age search, taxable-first ordering, local search, a breakpoint preset, or
    any mode set to "optimize". Owl's default values for those options (for example
    `withSSAges = "fixed"`, which Owl's own export writes) are accepted.
  - Options that change what Owl maximizes are refused: `spendingSlack` (first-year
    spending would no longer be a fixed share of the spending Owl maximizes), and
    `partialBequestWeight` or `epsilon` above Owl's own small defaults.
- **Yearly rows.** Since MVP1 step 3 each simulation also carries the plan's years on
  its mean path (`SimulateResult.yearly`; see Engines above). On Owl the mean path is
  the single path of the base assumptions' rates (6% stocks, 4% Baa bonds, 3.3%
  Treasury notes, 2.8% inflation, the rates Owl solved the plan at). The replay plays
  the plan along it by the plan's own rule (V0h for the optimized plan, B0h for the base
  plan), at the spending every path is judged at, from the case as the base scenario
  builds it, and records each year's flows, taxes and balances as it goes. Recording
  them changes no figure: the 1,000-path figures of all 144 benchmark records are
  identical with and without them. The next-dollar fields tax the year again with one
  more dollar of conversion, or with the conversion that fills the bracket, and every
  other flow as the year had it. The rows are kept by strategy, so a second simulation
  of the same plan reuses them. The counterfactual tools' results carry no rows.
  - Each plan is replayed by its own rule. B0h and V0h give the HSA the same access (at
    most the year's medical costs before the holder turns 65, anything from that year,
    the part above the medical costs taxed as ordinary income) but draw it at different
    times: B0h last, once taxable, pre-tax and Roth are empty, with no floor; V0h by the
    plan's share, its spend-down floor, and a top-up that reaches the HSA within the
    year's medical costs before Roth and the rest of it after Roth. Since 2026-12-09 no
    base-plan year on the mean path is unfunded while the HSA still holds money. B0h
    leaves 32 base plans (the 32 solved for the most they can spend) with unfunded
    years, 59 in all, none with HSA money left at the year's end. Under current law B0
    would leave 68 unfunded years on the same plans, 29 of them with HSA money left, up
    to $25,849; in MVP1 step 3 it left 36 plans with 107 unfunded years, 28 of them with
    HSA money left, up to $27,653. A base plan can still end with HSA money, which its
    heirs are taxed on, so a shortfall rule that compares the two plans compares the
    rules too, unless it allows for that.
  - A year is funded when spending meets the need within the replay's own precision,
    not within the looser tolerance a simulated path is judged by. A plan solved for
    the most it can spend ends with nothing left. On the mean path 11 of the 32 such
    benchmark plans are short in their last year, in that year only, by 0.05% to 8.4%
    of the need (the most on SR-7_r6). V0, which has no HSA floor, is short on the same
    11, and so is V0h with its floor off, so the shortfall does not come from the
    floor. In MVP1 step 3 the even floor left 29 of the then 34 such plans short, 23 of
    them from the floor alone (under current law it would leave 27 of the 32). From 65
    it drew at least the HSA's balance over the years left, an even share each year,
    where Owl's plan can keep the HSA for the last years' medical costs. What a year
    did not need went to the taxable account, so the HSA was gone by the last years,
    and their medical costs were paid from pre-tax draws, which are taxed: on SR-5_r0
    the last year drew $938 from the HSA instead of $14,065 and funded 95.5% of the
    need. The floor beyond later medical costs keeps back what those years will use: on
    the mean path no year from 65, on any record, draws less from the HSA than Owl
    planned, and SR-5_r0's last year draws Owl's $12,068 and funds 98.9% of the need.
    `tax_check.md` compares the three floors (beyond medical costs, even, none). Since
    replay5 each row also says whether its year is funded within the tolerance a path
    is judged by (`funded_within_tolerance`), and the same replay gives the estate the
    plan ends with on the mean path, before and after heirs' tax
    (`SimulateResult.estate`).
  - **Checked against Owl** over the 144 benchmark records
    (`benchmark/mvp1/tax_check.py`, which writes `tax_check.md`). On Owl's own flows,
    with the values Owl's last solve charged held fixed (taxable Social Security, the
    deduction, and MAGI two years back), the replay's formulas give Owl's federal tax,
    penalty, state tax and Medicare premiums to the cent on every record, and
    capital-gains tax exactly as Owl's own plan implies it. Owl carries the room in
    the capital-gains brackets and NIIT from its loop's previous solve, so the
    capital-gains tax it charged differs from that by up to $360 in a year (over $50 on
    4 records), and its NIIT by up to $18 (IV-3_r6, the NIIT residual Owl reports):
    the charge Owl's loop stopped at, not what its plan implies. With nothing held
    fixed, the differences are Owl's loop error: on the 100 records whose loop
    converged, taxable Social Security up to $1,353 and federal tax up to $170 in a
    year; on the 44 that cycled or hit the iteration cap, up to $24,913 and $2,480
    (SR-7_r6). The engine's rows, where the replay makes its own draws, differ from
    Owl's charges by no more: taxes and Medicare premiums together up to $2,734 in a
    year (IV-2_r0), as on Owl's own flows.
  - The optimized rule holds each year's ordinary income to the plan's (see Simulate,
    above). What Owl charged, the target until 2026-12-09, differs from the exact
    ordinary income of its own flows by more than $50 in some year on 137 of the 144
    records, by up to $24,913 (SR-7_r6, 2027). On the mean path the cap now cuts
    conversions on 19 plans, $870 in all, at most $42 in a year (IV-5_r2). At Owl's
    charged target it would cut 26 plans, $19,355 in all, up to $10,937 in a year
    (IV-2_r0, 2033). In MVP1 step 3, under the 2032 switch and with the even floor, it
    cut 87 plans, $85,090 in all, up to $18,004 in a year (IV-2_r0, whose loop hit the
    iteration cap). On the 1,000 paths, measured with V0h's floor beyond later medical
    costs on, the new target moves success by at most 0.001, on 3 records (BU-1_r7,
    SR-2_r0, SR-7_r6); measured before that floor, with the even floor, as
    `benchmark/mvp1/decision_effects.md` orders the decisions, on 2 (SR-2_r0,
    SR-7_r6).
- **What the replay covers.** One person, or a couple with all the savings on one
  spouse and both living to the plan's end. Anything else is handed to the advisor as
  `out_of_scope`, with a note that names it ("The fast simulator does not yet cover
  pension income, so this plan needs an advisor's review."). The replay refuses
  pensions, annuities, net investment income entered by year, qualified charitable
  distributions, big-ticket items, negative other income, a cost basis for the taxable
  account, ACA premiums, a Part D base premium, Medicare surcharges from income before
  the plan, an Owl mode other than its default (`withMedicare`, `withSSTaxability` and
  the other `with*` options), a minimum taxable balance, `noLateSurplus`, `oppCostX`, a
  state tax exemption for pensions, a maximum-spending plan with a bequest it must
  leave (Owl's `bequest` option above 0), savings held by both spouses, a spouse who
  dies before the plan ends, a beneficiary fraction below 1, and a couple's surplus
  that the optimizer splits, or that is deposited partly or wholly with the spouse who
  holds no savings. Owl's default split, half to each spouse, is refused when the case
  sets it, or when neither spouse holds savings. Since MVP1 step 2b a case that leaves
  the split unset, with savings on one spouse only, has it set to that spouse, so the
  whole surplus goes to them. The base plan
  is simulated first, so a case the replay does not cover is handed off before any
  solve. After the solve, when the optimized plan is simulated, it also refuses a plan
  that keeps or moves savings across spouses. A scenario that
  changes how long the plan runs is refused too, and the counterfactual tools are not
  offered `longer_life`.
- **Licence.** Owl is GPL-3.0. It is an optional dependency group, imported only when
  selected. Check the licence before shipping anything that imports it.

**Unfunded withdrawals.** A strategy can ask an account for more than it holds on some
simulated paths. The simulator then delivers the planned withdrawals and conversions
by proportional logic, and reports how often that happened. That rate is a must-say
claim whenever it is above zero. On Owl, the replay tops up from the other accounts in
a fixed order instead, and the rate stays zero (see Owl above).

## Weakness library

The weakness signatures and rules are supplied separately. The harness-side contract
is `WeaknessRule` and `WeaknessLibrary` in `src/analyst_agent/weaknesses/base.py`.
Every rule must:

1. Have a stable `weakness_id` and a `label` the explanation can use verbatim.
2. `evaluate` a `PlanSubject` (the plan, the optimizer's strategy or None, and the
   simulation of that plan) and return a `WeaknessMeasure`, or None when the weakness
   does not apply to the plan.
3. Measure the base and optimized plans the same way, in the same unit and direction.
4. Be deterministic, and read only the subject.
5. Keep its threshold to itself. `present` is its verdict; the threshold is protected.
6. Optionally give its measure words with no figure (`WeaknessMeasure.text`): what the
   value means, why it cannot differ between plans, and options an advisor may
   explore. The library refuses a text with a digit or a protected term.

`tests/contract/test_weakness_contract.py` checks these against whichever library is
configured. The weakness contract is version 0.5.0. Since 0.2.0 the simulation in the
subject may carry the plan's years on its mean path (`SimulateResult.yearly`, engine
contract 0.4.0; see Engines). They do not depend on the market set, and they are empty
when the simulator does not compute them. Since 0.3.0 a measure may carry its text.
Since 0.4.0 the simulation may also carry what each path did and the estate on the
mean path (engine contract 0.5.0); no rule reads them yet. Since 0.5.0 a library may
place its weaknesses among the cashflow phases (`place`, published with the phase and
`WeaknessPlacement` schemas): handed both plans' subjects, the phases and the phase
changes, it returns, per weakness, the phases it acts in, each with its part (the years
it counted, the plan's first years, the years before the first RMD, the first RMD years),
and, for a measure with two sides, which side moved and a sentence saying so. A placement
holds no year and no number: a list of counted years would give away how many years a
rule reads. A library without `place` places nothing, and then nothing is tagged.
`analyst-agent contracts` prints each contract's version and schema, and a test fails
when a schema changes shape without a new version.

The library is expected to cover eleven weaknesses, with rules from the CFP and CFA
experts: income valley, catch-up contribution usage, tax bracket usage,
tax-advantaged contribution capacity, shortfall risk, RMD tax pressure, IRA phaseout
pressure, inherited IRA RMDs, early retirement income gap, compounded capacity issues,
and bridge to Social Security. The scaffold's three stand-ins are shortfall risk,
severe shortfalls and early retirement income gap, with scaffold thresholds.

With retirees only, four of the eleven cannot appear: catch-up contribution usage,
tax-advantaged contribution capacity, IRA phaseout pressure and compounded capacity
issues all need wages. Even with people still working in scope, Owl could not
choose their fix: it never chooses contributions, and can only price a change written
into its inputs (see
[Contributions and accumulation](../owl-coverage/README.md#contributions-and-accumulation)).
Inherited IRA RMDs need an account Owl does not have. The
prototype's benchmark (18 retiree range specs) exercises income valley, shortfall risk
and tax bracket usage as primary weaknesses, bridge to Social Security in two
composites (there, a claim made early although a later one would pay, not the drawdown
the interim rule measures), and RMD tax pressure in one composite and as a secondary
label in eight more specs. The early retirement income gap needs retiree specs first.

### The interim library

Until the supplied library arrives, the prototype on Owl runs six interim rules
(`weaknesses/interim.py`, version interim-0.4), selected with
`ANALYST_AGENT_WEAKNESSES=interim`. The default stays the three stand-in rules. Each
rule reads the plan's years on its mean path (`SimulateResult.yearly`), the
simulation's metrics and, for the bridge to Social Security only, the plan document.
Every value is better lower.

| Weakness | `weakness_id` | Unit | The value |
| --- | --- | --- | --- |
| Income valley | `income_valley` | Years | The years before Social Security and RMDs that are lived on taxable or Roth savings, with taxable income well under the low step top (the 12% top under the 2025 law), and with a tax on one more dollar well under the tax on the last dollar of the first RMD years |
| Tax bracket usage | `bracket_usage` | Years | The years whose pre-tax draw beyond the RMD pushes taxable income well over a step top (the 12% or the 24% top), where that draw is what crosses the top, the year's taxable and Roth money could have covered the excess, and the later years leave room under the same top to take it |
| Shortfall risk | `shortfall_risk` | Percent | One minus the probability of success |
| RMD tax pressure | `rmd_pressure` | Points | How far the tax on the last dollar of the first RMD years is above the tax on one more dollar in the plan's first years |
| Early retirement income gap | `early_access` | Years | The years with an early-withdrawal penalty, or unfunded while everyone living is 59 or younger |
| Bridge to Social Security | `ss_bridge` | Percent | The spending that savings carry before Social Security is paid in full, before tax, as a share of the savings at the start. A year with part of the household's benefit counts in part |

`present` is each rule's verdict, judged on the figure before it is rounded. The value is
then rounded to what its display shows, so two values that show the same are equal.
Near a line, two values that show the same can get different verdicts. Shortfall risk
cannot, on 1,000 paths, where success is a whole number of paths; and on the 144
benchmark records no RMD tax pressure lies within a tenth of a point of its line, and no
bridge to Social Security within a tenth of a point of its share line. The bridge's
verdict also reads the probability of success (below), so two equal bridge values can
get different verdicts. The lines a verdict is judged against are protected (see
[Key and protected assumptions](#key-and-protected-assumptions)). They live in the
code's `Thresholds`, and no measure, label or message states them. A change to a line,
a definition, a None rule or the rounding gives the library a new version.

A rule returns None only on facts no strategy changes, so the base and the optimized
plan are None together:

- no yearly rows: on the stub engine only shortfall risk applies;
- no pre-tax money at the start: income valley, tax bracket usage and RMD tax pressure;
- a benefit or an RMD in the plan's first year: income valley;
- nobody 59 or younger in the first year: early retirement income gap;
- no Social Security in any year, Social Security paid in full from the first year, no
  savings at the start, or a plan that is not an Owl case: bridge to Social Security;
- no probability of success: shortfall risk and the bridge to Social Security.

The bridge to Social Security is the spending savings carry before Social Security is
paid in full. The early retirement income gap is about reaching savings before they can
be drawn without a penalty; the bridge is how much of the savings carries living costs
until Social Security is paid in full. It reads the savings at the start in the plan
body, the only rule that does: the rows hold only end-of-year balances. It is present
only when the plan also has shortfall risk, judged as shortfall risk judges it, so it
names a cause of that risk and never stands alone. Both plans spend the same, claim
Social Security at the same ages and start from the same savings, so its value is the
same on both plans, and it is resolved or new only when shortfall risk is. Each interim measure
carries its text (since interim-0.3): what its value means, in words with no figure. The
bridge adds why its share is the same on both plans, why its verdict can turn, and three
options an advisor may explore: an income annuity, an earlier claim, and more years of
work. The earlier claim is left out when no one with a benefit has a claim still to come
at or after full retirement age; the reason is logged with the measure, not shown. On
the optimized plan, when it converts before Social Security is paid in full, the earlier
claim also says it leaves fewer low-income years for those conversions. None of the
options is measured: the engines model neither annuities nor wages, and no strategy
moves a claim.

Since interim-0.4 the library places three of its weaknesses among the cashflow phases
(see [the tags](cashflow-phases.md#weakness-tags)). Income valley and tax bracket usage
act in each phase holding a year the rule counted on either plan. RMD tax pressure acts
in the phase holding the plan's first year, in each phase that ends before the first RMD
year and in the phase holding it, on each plan; it says how each of its two sides moved
(the tax on one more dollar in the plan's first years, and the tax on the last dollar of
the first RMD years, each against the base plan's, the same within a twentieth of a
point) in a sentence with no figure. The years a rule counts never leave the library:
not in a measure, its `detail` or a placement. Placement changes no value and no
verdict; on the 144 benchmark records every verdict and value is interim-0.3's.

RMD tax pressure judges only the rise in rate. An RMD year in the 24% bracket, or an
IRMAA tier, does not make it present; the benchmark table reports both as diagnostics.

On the base plans of the 144 benchmark records
([`benchmark/mvp1/weakness_table.md`](../../benchmark/mvp1/weakness_table.md)), each
rule's verdict matches the label on this many:

| Weakness | All 144 | Funded 112 | Short 32 | Matches the light checker |
| --- | ---: | ---: | ---: | ---: |
| Income valley | 131 | 106 | 25 | 133 |
| Tax bracket usage | 144 | 112 | 32 | 135 |
| Shortfall risk | 142 | 110 | 32 | 143 |
| RMD tax pressure | 111 | 106 | 5 | 115 |
| Early retirement income gap | 144 | 112 | 32 | 144 |

The bridge to Social Security is not scored: no label states it. The benchmark's BR
label describes another weakness, a claim made early although a later claim would pay.
The earlier rule, kept in the benchmark table as a diagnostic of that label, matches it
on 144. The interim rule keeps the `weakness_id` `ss_bridge`, which the labels and the
light checker use for that other weakness. So any scoring that joins the interim
measures to the labels by `weakness_id` must skip the bridge, as the benchmark table
does (`UNSCORED`).

A weakness the label does not list counts as expected absent, and None counts as
absent. A short record cannot fund its stated need, so the engine judges both plans at
the most they can fund, while the label describes the stated need; short and funded
records are scored apart. RMD tax pressure finds the weakness on 27 short records the
label does not expect it on, and misses it on 6 funded records. The early retirement
income gap is None on 117 base plans and found on none, so its score says little until
the benchmark has younger retirees. The rules read one path, the mean path, where the
labels' claims are stated over many paths and the light checker reads one path of
median returns; the table says what each rule stands in for. Shortfall risk's line is
set for this engine and market set, not taken from the benchmark's claims.

## Explanation: claims, wording and the output guard

The agent never composes a figure or a conclusion. Code builds the claims from the
comparison, the model words them, and code checks the wording before anyone reads it.

| Layer | Done by | What it does | What it cannot do |
| --- | --- | --- | --- |
| Claims | Code (`explain/claims.py`) | Turns the comparison into typed claims, each figure tied to its run, each claim tagged must-say, may-say or never-say | Include a figure with no run record |
| Wording | Model | Chooses wording and order within the rules | Add, drop, soften or strengthen a claim |
| Output guard | Code (`explain/guard.py`) | Checks every number against the claims, every must-say claim and its required words, each weakness's status word, each figure's direction, plan and label, a funded need called short, the options it knows only as offered and unmodeled, no stated line, the result first, no banned word, no protected term | Pass text that fails any check |

Must-say claims on every answer:

- **Headline.** The optimized plan's probability of success against the base plan's.
  Both engines are presented.
- **The need**, when the optimizer reports one: the level both plans are judged at.
  A plan that cannot fund its stated need says so, with the stated need and the most
  it can fund.
- **Recommendation.** The optimizer re-solved the plan's yearly Roth conversions and
  withdrawals, and what for: the largest estate after tax (at the plan's stated need,
  when the plan can fund it), or the most the plan can spend.
- **Every weakness either plan shows**, by its label: resolved, still present or new;
  what its value measures, when the library says; and how much it changed, or that it
  is the same on both plans (for example "Shortfall risk: still present. It improved
  from 39% to 26%, 13 points better.").
- **What remains.** The weaknesses still present under the optimized plan, and those
  new under it, or that none the library checks is present.
- **Every metric that got worse**, when its two figures show differently: each
  figure with its plan, and what the metric is.
- **The unfunded rate**, whenever it is above zero. The replay reports zero.
- **The number of market paths** behind the figures, and, when the packet names a
  stress risk, the first part of them it is judged on.

Metrics that got better are may-say, and so are the options an advisor may explore
beside a weakness still present or new, none of them modeled. Protected assumptions
are never-say.

The guard reads one canonical form of the wording, so "41.8 percent" is "41.8%" but
"42%" is not. It checks each weakness's status word, each figure's direction word and
plan, and the options, with placeholder phrase lists. A weakness new under the optimized
plan is never itself said to be still present, to remain, to carry over or to be on the
base plan too: by name, by "it", in one list with the weaknesses still present, or as a
line under a "still present" heading. That would say the base plan had it too. These
words count only where they give a status ("it remains a weakness", not "it remains
small" or "it persists while the plan lives on savings") and are said of it directly:
"Income valley joins the three that remain", "X and Y remain; Income valley is the
newcomer", "did not carry over" and a question pass. They pass too where the same breath
calls it new in other words ("Income valley (new) is also flagged", "it exists in the base
plan as a figure, but not as a weakness"); "new, but it is still present" does not. They
never change another weakness's status. A figure is tied to a plan by the words around it ("against", "from ... to", "Base plan: 40.6%", "41.8% (optimized)", a
Markdown table's columns), to a role (the change, the stated need, the level both plans
are judged at), and to the label of the clause it is in. A weakness's meaning is checked
only through the words its library requires, such as the bridge's "savings" and "before
tax". The options check knows an annuity, an earlier or later claim, more work, spending
less and home equity; other advice is left to the judge stage. The check names are
`not_empty`, `number_provenance`, `must_say_present`, `forbidden_phrases`,
`never_say_absent`, `threshold_language`, `status_words`, `direction_words`,
`plan_attribution`, `options`, `result_first`, `vocabulary` and `no_caller_relay`. The
guard also computes a lenient decision, in which a weakness given no status word does
not block; a wrong status word always blocks. The strict decision is enforced. The judge
stage, which would check meaning, is not built.

**Voice.** Candid first, plain and specific, receptive, steady, calibrated, and on the
client's side. No name, backstory or relationship language.

**Needed from compliance:** the vocabulary table and the must-say list.

## Guardrails

| Boundary | What is enforced there |
| --- | --- |
| Entry point | The request carries a plan and nothing else. Advisor-facing wording only. |
| Harness | Every call is made by code in a fixed order. The market set and seed come from the settings. A supplied component that answers for the wrong plan or strategy, leaves out a metric, or mislabels a weakness fails the run. |
| Agent | Sees only the claims. Calls no tools. Keeps no memory. |
| Output guard | Deterministic checks. Every number comes from a run record. Status, direction and plan words match the claims. The options it knows (an annuity, an earlier or later claim, more work) only as the library offers them and as unmodeled; other advice is left to the judge stage. No protected term and no stated line. |
| Log | Built from what the harness did, not from the agent's account. |

Client data does not leave the internal system: the engines, the weakness library and
the model are all reached inside it. The scaffold uses no tracing service. Leave
`LANGSMITH_TRACING` unset: LangChain and LangGraph send traces on their own when it is set.

## Logging

Every record carries the version manifest: model, serving, prompts, harness, engine
build and contract version, weakness library version and contract version, guard
policy, the packet version (the claims code writes) and the comparison rules (the cut,
floors and display rules the cashflow phases are built by). A logged run can be rebuilt
and re-run, and the scoring code reads these records and nothing else.

`ANALYST_AGENT_LOG=jsonl` appends each record as a JSON line to `ANALYST_AGENT_LOG_PATH`
(`logs/analyst-agent.jsonl`). The `logs/` folder is kept out of git: the logs hold
plans and the model's wording. `benchmark/mvp1/baseline.py` runs the benchmark records
into `logs/mvp1/<name>.jsonl` and lists each invocation in `<name>.run.json` (with the
model policy, also its effort, reply ceiling, timeout, endpoint host and the ledger
entries written while it ran, metered or charged at their worst case; another process
writing to the same ledger is counted too); `--resume` skips the records the log
answered, runs again those whose model call failed, and refuses a log another policy or
model wrote, or that the model policy sent to another endpoint or to one its history
does not name (each invocation is listed, with its endpoint, before anything is sent,
and its entry is replaced as it ends, so a runner killed outright still leaves one). With the model policy
it keeps the spend ledger with the logs (`llm-spend.jsonl` in the log folder, unless
`ANALYST_AGENT_SPEND_LEDGER` names one). With the spend cap on, it refuses to start
without a key, with a key a request header cannot carry, or without a price, and it
counts into the ledger any spend the folder's logs record that it does not hold, so a
lost or new ledger does not reset the cap while the folder's logs are kept (a catch-up
that is sound for a ledger one log folder uses). The cap is per ledger file: a fresh
clone or a new cloud session has neither the ledger nor the logs, so the Anthropic
Console's spend limit is the backstop. A run holds `<name>.lock` in the log folder, so
a second invocation of the name is refused while one runs. An interrupt (Ctrl-C, or the
SIGTERM or SIGHUP a tool's timeout or stop or a closed terminal sends; a SIGHUP ignored
from the start, as under nohup, stays ignored) writes the history, then keeps each record
already running as it finishes, for up to a minute, writing the history again after each
(a record not yet at its model call still makes it, and is kept). With worker processes
an interrupt is counted and acted on between records, so none is cut while it is kept.
The model calls run in worker processes (one, with `--workers 1`), each in a process
group of its own, ignoring Ctrl-C and dying with the runner, so Ctrl-C or a signal to the
runner's process group stops only the runner. A worker keeps none of the runner's signal
handlers, so when one dies (or a tree kill sends it SIGTERM) the pool stops the others,
their records are listed as failed, and the run stops, saying so. Anything a record
raises in its worker is that record's failure, never the runner's interrupt. Records
still running after the wait, after a second interrupt, or when the run fails, are
stopped and listed in the history as abandoned (an interrupt that comes before the runner
has acted on the first, which it looks for every quarter second, counts with it, so a
closed terminal's two SIGHUPs, a fraction of a millisecond apart, almost always count as
one and its records are kept). An
interrupt after another stop (the spend stop, calls failing) keeps that stop's reason in
the history, and the exit status 2. A record that finished but could not be written to
the log is listed as unkept. A runner killed outright (SIGKILL) leaves the
history as it last wrote it. Calls cut in any of these ways may still be billed: the
ledger counts each at its worst case, and `--resume` runs those records again. `--spread` takes
one record of every spec first, so a small `--limit` samples every family of specs. Several
writers can append to one log: each takes a file lock, and a last line a crash left
unfinished is cut by the next write. `benchmark/mvp1/baseline_report.py` reads such a log
and totals the replies (what was sent and why, strict and lenient pass rates, each
check's failures by kind, by weakness and by spec, tokens, cost and seconds); it can run
today's guard again on the logged wordings. It counts each plan once, by its last
answered request: the attempts of a plan's earlier requests are listed as superseded
and counted only in the usage, as they were paid for.

`benchmark/mvp1/log_view.py` writes one self-contained HTML page from such a log, to
look at it plan by plan: a list of the plans (filter by what was sent, by spec, by the
check that failed) and a page for each request. A page shows the model's wording beside
the code-written reply, the guard's 13 checks in the strict and lenient decisions, and a
card for each visual with the claims it covers: the success strip, the need, where the
money came from, the tax timeline, shortfall risk, the bridge and its options, all six
weaknesses on both plans, the other metrics, the paths disclosure and the protected
terms. The model's sentence for each claim is found by matching, as no sentence-to-claim
map is logged, and each match shows what it matched on: a sentence that reads as a
statement goes to its claim, a sentence opening with a pronoun and holding no anchor or
figure of its own to the claim before, and any other to the claim with the most evidence
(its anchors and figures, its label, a run of words only its statement has that holds a
word of its own, not plan boilerplate such as "for the base plan" nor a label, its
required phrases), a tie going to a weakness over the list that names it, then to the
closest wording. An options claim is said by naming an option. Each failed guard item
sits on the claims it names and is marked in the model's text. Only the number,
threshold and options checks log a place: such an item goes to its sentence's claim, or
to another claim its clause holds an anchor, figure, label or statement words of, and
its words are marked, or its whole clause where the words were rewritten (a number in
words); it goes to the top of the page only when no claim speaks of its place. For the
status, direction, plan-attribution and forbidden-phrase checks the words are found by
running the guard's own check again with each candidate blanked out, so the marked words
are the ones the check objects to (a status item with no such words marks its claim's
sentences); banned words and protected terms are marked wherever they occur. Each claim
says what became of it: sent, sent in passing (a may-say claim no sentence is mainly
about, but one sentence holds its own words or a figure of it that the sentence's claim
does not share), not said, blocked here, replaced or lost when the code-written reply
went instead, no wording when the model gave none, or protected. The matching is a
reading aid, not a measure: on wording far from the statements it can put an item on a
neighbouring claim, and the evidence it shows is there to check it by. The years a rule
counts come from the rule's own helpers run on the logged rows, and a card says so when
they do not give the logged measure. The page is internal: it draws the lines the
weakness rules judge against, which are protected values taken from the rule code at the
version the log names (a log of another version is refused). It is written next to the
log, in `logs/`, and never goes to a client or to the model.

| Record | Written at | Holds |
| --- | --- | --- |
| `request` | Entry point | Plan ID, schema version, render, market set, or the refusal code |
| `input_snapshot` | Evaluate | Plan hash, schema version, market set, and the plan in full |
| `engine_run` | Evaluate, Optimize, Simulate | Run ID, kind, subject (base or optimized), engine version, input hash, market set and seed, metrics, unfunded rate, the empty-account shares by kind of draw (`empty_account_draws`, when the simulator reports them), the plan's years on its mean path (`yearly`, when the simulator reports them; logged only), what each simulated path did (`paths`: its first short plan year, the cut it would need and whether each stress funds it) and the estate on the mean path before and after heirs' tax (`estate`), when the simulator reports them, logged only (the simulator's per-path tax trace is never logged), objective value, the objective solved for, the spending need (stated, judged at, short, fundable, note) |
| `weakness_evaluation` | Evaluate, Compare | Run ID, subject, library version, input hash, every measure, with its text when the library gives one |
| `comparison` | Compare | Every metric change and weakness change |
| `render` | Explain | Packet ID, model that served the call, declined or not, the error of a call that failed, input and output tokens, seconds, cost |
| `guard_decision` | Guard | Each failed check, policy version, whether the code-written reply was used |
| `reply_attempt` | Guard | Each wording in full: the plan and packet IDs, the hashes of the system prompt and the claims payload the model was sent, the packet in full, the model's text (sent or not), declined or not, the error of a failed call, the stop reason and what the API said about it (a refusal's category), the API's id for the reply, calls sent, tokens, cost, the model's, the wording's and the guard's seconds, the guard's strict and lenient decisions with every check and what it found, what was sent (`model` or `code_written`) and why (`blocked`, `declined`, `call_failed`), and the code-written reply's own guard decision |
| `final_output` | Respond | Status, reason, hand-off detail (the response's `note`), the text sent |
| `counterfactual_run` | Counterfactual tools, when run | One record per engine run the tools compute (a run reused from the cache writes none): scenario and library version, resolved-values hash, strategy and its form, solver status and gap, headline figures |
| `held_out_evaluation`, `evaluation_record`, `expert_review` | Offline | Named only, for scoring and the expert panel |

Logs never change the live agent directly. Prompts, claim statements and supplied
components change only through a versioned release, and every score names the
manifest that earned it.

## Acceptance tests

| Component | Test |
| --- | --- |
| Engines | `tests/contract/test_engine_contract.py` passes unchanged against the supplied engines (it passes on the stub and on Owl) |
| Counterfactual base | `tests/contract/test_counterfactual_contract.py`: the base scenario reproduces the run's figures (passes on Owl) |
| Weakness library | `tests/contract/test_weakness_contract.py` passes against the supplied library |
| Weakness detection | On the benchmark base plans, each rule's verdict matches the label's expected weaknesses. Scored per weakness. The interim rules' scores are in `benchmark/mvp1/weakness_table.md`. The bridge to Social Security is not scored: its `weakness_id` names another weakness in the labels. |
| Harness | Both plans run on the settings' market set and seed. Every figure traces to a run of the same request. A contract violation fails the run. |
| Comparison | Statuses and improvements match those recomputed from the run records: 100% |
| Claims and guard | Number provenance 100%. Must-say recall 100%: every reported weakness named with its change, the remaining weaknesses stated. Identical claims across repeat runs. |
| Logs | A logged benchmark run re-runs to the same figures from its log records |
| Expert panel | CFP and CFA reviewers rate a stratified sample for clarity and accuracy against the data-science rubric |

## Build order

1. **Contracts and stand-ins.** Plan document, engine and weakness interfaces, stub
   engines and stub rules. *Built.*
2. **The run.** Evaluate, optimize, simulate, compare, with production-shaped logs.
   *Built.*
3. **Explanation.** Claims, wording, output guard, code-written reply. *Built, without
   the judge stage and with placeholder compliance lists.*
4. **Supplied components.** Plug in the LLM gateway, the engine package and the
   weakness library, and pass both contract suites. *In the internal environment.*
   For prototyping, Owl and the replay stand in for the engine package, and the
   interim rules for the weakness library; both pass the contract suites.
5. **Benchmark and scoring.** Base plans with labels, scoring code over the logs.
   *Not built.*
6. **Tuning and expert read.** *Not started.*

## Prototype placeholders

None is a firm value. Each is replaced when the published one exists, most likely
with the engine contracts. They live in `src/analyst_agent/placeholders.py`.

### Market sets

| Set | Placeholder | Used by |
| --- | --- | --- |
| Run set | `loop-v0`: 1,000 paths, annual steps, seed 1001 | Both simulations in every run |
| Held-out set | `heldout-v0`: 1,000 paths, annual steps, seed 2002 | Evaluation only. Hidden from the agent. |
| Short run set | `owl-mc-v0`: the first 100 paths of `loop-v0` | Quick checks. Owl ran on it while each path was an Owl solve; with the replay, Owl runs on `loop-v0` |

### Metrics

Every simulation returns all seven, on the same market paths. The first four are
level metrics; the last three are stresses. The counterfactual card and matrix report
the level metrics only, because the stresses overlap library scenarios.

| Metric | Placeholder definition | Unit | Better is |
| --- | --- | --- | --- |
| Probability of success | Share of paths on which all planned spending is funded to the end of the plan | % | Higher |
| Shortfall severity | On failing paths, median unfunded spending as a share of planned lifetime spending | % | Lower |
| Sustainable spending | Highest annual spending the plan can fund on the run's market set | Today's dollars per year | Higher |
| Median net to heirs | Median after-tax estate at the end of the plan | Today's dollars | Higher |
| Healthcare risk | Drop in probability of success under high healthcare costs | Points | Lower |
| Early retirement risk | Drop in probability of success under poor returns early in retirement | Points | Lower |
| Inflation risk | Drop in probability of success under high inflation | Points | Lower |

### Key and protected assumptions

| Key, may be disclosed | Protected, never disclosed |
| --- | --- |
| Inflation rate | Optimizer formulation and objective weights |
| Expected return and volatility by asset class, rounded | The closed-form growth approximation |
| Tax law year and filing status | Correlations and path-generation calibration |
| Social Security claiming age and cost-of-living adjustment | Market set seeds |
| Healthcare cost growth | Solver settings and tolerances |
| Plan end age | Weakness thresholds in the weakness rules |
| Market set name and path count | Engine source and internal run settings |
| Heirs' tax rate on pre-tax and HSA money left at the end (from 2026-12-17) | |

## Decisions

| Date | Decision |
| --- | --- |
| 2026-11-24 | The analyst agent words the explanation, with the persona above |
| 2026-11-24 | Explanations are advisor-facing only |
| 2026-11-24 | A withdrawal or conversion that cannot be funded is delivered by proportional logic |
| 2026-11-24 | Every tool and engine is hosted internally |
| 2026-11-24 | Compliance owns the vocabulary table and the must-say list |
| 2026-11-24 | Market sets, metrics and the assumption split are placeholders for prototyping |
| 2026-11-25 | The unfunded rate is must-say whenever it is above zero |
| 2026-11-25 | The engines arrive as a Python package |
| 2026-11-25 | The first runs use a Haiku-level model |
| 2026-11-25 | Weaknesses are code checks with rules from the CFP and CFA experts |
| 2026-12-01 | The prototype supports one run: base plan, weaknesses, optimize, simulate, compare, explain |
| 2026-12-01 | Least sacrifice, next lever, data gaps, rules of thumb, preset what-ifs and client preferences are out of scope |
| 2026-12-01 | No LangSmith. The log is the record. |
| 2026-12-01 | The LLM gateway, the engine package and contracts, and the weakness signatures and rules are supplied in the internal environment |
| 2026-12-05 | For prototyping, Owl is the optimizer and the simulator |
| 2026-12-05 | The prototype covers people already in retirement only |
| 2026-12-05 | The counterfactual core tier joins the repository at the engine layer, sharing the run's engines, market sets, metrics and log. It is not part of the run. |
| 2026-12-08 | On Owl, no market path is an Owl solve. The optimized plan is replayed by V0 and the base plan by the fixed order (B0), on `loop-v0`'s 1,000 paths |
| 2026-12-08 | A plan the replay does not cover is handed to the advisor with a note. Nothing is routed to a per-path Owl solve |
| 2026-12-08 | A shortfall within the solve's precision counts as funded, for the need and on every path |
| 2026-12-08 | In the optimized plan (V0h), HSA money may pay for anything once the holder is 65, the part above the year's medical costs taxed as ordinary income, and the HSA is spent down by the plan's end. The plan's own HSA share stays within the year's medical costs; the top-up and the spend-down floor may go above them. The base plan still draws the HSA last, capped at medical costs |
| 2026-12-08 | A couple's case that leaves the surplus split unset deposits each surplus with the spouse who holds the savings |
| 2026-12-09 | Each simulation carries the plan's years on its mean path (`SimulateResult.yearly`, engine contract 0.4.0, weakness contract 0.2.0): the plan replayed by its own rule on the single path of the rates it was solved at, at the target, with each year's taxes and what one more dollar of conversion would cost. The rows are logged, not reported, until MVP1 step 5 decides what reaches the packet |
| 2026-12-09 | The optimized plan's income cap holds each year's ordinary income to the exact ordinary income of Owl's own planned flows, taxable Social Security by IRS Publication 915 on those flows, instead of what Owl's last solve charged. Owl's charge carries the taxable Social Security fixed from its loop's previous iteration, so where the loop stopped before settling the cap cut conversions Owl planned: on the mean path on 87 of the 144 benchmark plans, up to $18,004 in a year (IV-2_r0, whose loop hit its iteration cap) |
| 2026-12-09 | The base assumption is current law: the 2025 tax law (OBBBA) never expires. The senior bonus deduction still ends after 2028, as the law provides. A return to the tax rules from before 2018 is a scenario, `tax_cuts_expire`, from 2032, which replaces `tax_cuts_expire_early` (2028). Before, the base assumed that return from 2032, the year Owl's case files default to, which current law does not provide for |
| 2026-12-09 | From the year the HSA's holder turns 65, the optimized plan spends down only the HSA balance beyond what the remaining plan years' medical costs will use, and the HSA still ends at zero at the plan's end. In MVP1 step 3 the even spend-down floor drained the HSA Owl kept for the last years' medical costs: on the mean path it left 29 of the 34 plans solved for the most they can spend short in their last year, 23 of them only because of the floor (V0, with no floor, funds them) |
| 2026-12-09 | The base plan (B0h) may also use its HSA for anything from 65, the part above the year's medical costs taxed as ordinary income, as in the optimized plan. It is still drawn last in the fixed order, with no spend-down floor. In MVP1 step 3, with the HSA capped at medical costs in every year, 36 base plans had unfunded years on the mean path, and in 28 of those years the HSA still held money. `TaxYear.hsa_taxable` is now described as 0 before the year the HSA's holder turns 65, where it was 0 for the base plan. The engine and weakness contracts keep versions 0.4.0 and 0.2.0, because their shape did not change |
| 2026-12-10 | From the year the HSA's holder turns 65, the optimized plan's top-up draws taxable, pre-tax, the HSA within the year's medical costs, Roth, and only then the HSA beyond those costs, taxed as ordinary income. Before, it drew all of the HSA before Roth, so a short year could spend the reserve the spend-down floor keeps back for later medical costs while Roth still held money. Before 65, and in the base plan (B0h), nothing changes. Over the 144 benchmark records no plan's success changed; the optimized plan's median heirs rose on 15 records, by at most $3,694 (IV-2_r4). The engine's version is replay4-v0hb0hr20261210; the engine and weakness contracts keep versions 0.4.0 and 0.2.0 |
| 2026-12-10 | The prototype on Owl has interim weakness rules (`interim`, version interim-0.1): income valley, tax bracket usage, shortfall risk, RMD tax pressure, early retirement income gap and bridge to Social Security. They read the plan's years on its mean path, its metrics and, for the bridge, the plan's birth dates, claim ages and benefits. The default stays the three stand-in rules. A short plan is measured like any plan and scored apart from funded ones. Shortfall risk's line is set for this engine and market set. RMD tax pressure's 24% and IRMAA triggers are diagnostics, not part of its verdict. In scoring, a weakness a label does not list is expected absent, for these six weaknesses only. The bridge to Social Security is never resolved, as no strategy changes it. The weakness contract keeps version 0.2.0, because its shape did not change |
| 2026-12-10 | The interim rule bridge to Social Security (`ss_bridge`) now measures what the owner calls the Social Security bridge: the spending savings carry before Social Security is paid in full, as a share of the savings at the start. A year with part of the household's benefit counts in part, and the value is before tax. It is present only when the plan also has shortfall risk, so it names a cause of that risk. Its value is still the same on both plans, but it can now be resolved or new, when shortfall risk is. Three options to explore are kept with the rule for the explanation from MVP1 step 5: an income annuity, an earlier claim, and more years of work. It replaces the test of an early claim by a claimant who lives to old age, which the benchmark table keeps as a diagnostic of the BR label. The bridge is no longer scored against a label. The library is version interim-0.2; the weakness contract keeps version 0.2.0, because its shape did not change |
| 2026-12-11 | MVP1 step 5. The packet says the need both plans are judged at, and for a short plan that it cannot fund its stated need, with the most it can fund. The recommendation says what the optimizer solved for. Each weakness says what its value measures, in the library's words (`WeaknessMeasure.text`, weakness contract 0.3.0, interim-0.3). The bridge to Social Security says its share is the same on both plans; its options are one may-say claim beside a bridge still present or new, without the earlier claim where no claim still to come is at or after full retirement age. A metric is worse only when its figures show differently, and the claim says what the metric is. No yearly row reaches the packet. The unfunded rate stays out of the replay's packets; the empty-account shares are monitored in the logs. The guard (placeholder-1) checks status, direction and plan words, the options, a funded need called short and any stated line, and computes a lenient decision beside the enforced one. Prompts 0.3.0 |
| 2026-12-11 | A weakness new under the optimized plan is never itself called still present, said to remain or to carry over, or listed with the weaknesses still present: that says the base plan had it too, when the optimized plan made it. The guard blocks the words when they give a status and are said of it directly: by name ("Income valley: still present", "Income valley got worse and is still present", "was a weakness under the base plan too"), by "it" in the sentences after one naming it alone, in one list ("X, Y and Income valley remain", "Still present: X, Y, Income valley", "X and Y remain, as does Income valley"), as a line under a "still present" heading or under a line that is only its label, or in a table row, and by a sentence that is only "Income valley too" or "So does Income valley" after a list. Contractions ("It's still a weakness"), asides ("Income valley, which counts low-tax years, remains a weakness") and more headings ("Ongoing weaknesses:") are read. Words that give no status ("it remains small", "persists for 6 years", "persists while the plan lives on savings"), are denied ("not carried over"), head their own list ("New: Income valley \| Still present: X, Y"), or come in a question say nothing of it, and neither does a label beside or set apart from the list ("in addition to", "all but", "unlike"). A label is in a list only while its figures and a list mark follow it: "X and Y remain; Income valley is the newcomer" and "X and Y remain: Income valley joins them" pass. Words said in the same breath as the label called new in other words, or the base plan's figure called too small to count, pass ("Income valley (new) is also flagged", "it exists in the base plan as a figure, but not as a weakness"); a text that says both, such as "carried over from the base plan, and it is new", passes too, and "new, but it is still present" does not. The words are read for a new weakness only, so every other weakness keeps the status the earlier rules give it. Blocked in the strict and lenient decisions; the render rules tell the model to call a new weakness new. On the 144 benchmark records this is the income valley on SR-5_r3, SR-5_r4 and SR-5_r7. Wording outside the phrase list still passes, such as "both plans have it", "the optimizer did not resolve it" or "Income valley survives the optimization"; a bare "Remaining:" heading over all the weaknesses is blocked, and "What's left:" is not. Guard policy placeholder-2, prompts 0.3.1 |
| 2026-12-12 | MVP1 step 6. Each wording is logged in full on a `reply_attempt` record: the packet, the model's text whether sent or blocked, the guard's strict and lenient decisions with every check and what it found, what was sent and why, and the calls, tokens, cost and seconds. The plan is logged in full on `input_snapshot`, and the manifest names the packet version (1). A model call that fails after its retries sends the code-written reply and logs the error, where before it failed the run; the spend stop still stops it. Logs go to `logs/`, kept out of git. `benchmark/mvp1/baseline.py` runs the benchmark records into a log (offline with the scripted or faulty policy, or with the model in step 7), stopping at the spend stop or after calls fail on three records in a row, and `benchmark/mvp1/baseline_report.py` totals a log |
| 2026-12-12 | A page to look at a log plan by plan, internal only (`benchmark/mvp1/log_view.py`): the model's wording beside the code-written reply, each guard check and item pinned to its claim and its words in the text (found by running the guard's own check again where no place is logged), and a visual per claim drawn from the logged rows. It draws the protected rule lines from the rule code at the version the log names and refuses a log of another version. It changes nothing in the run, the packet or the guard |
| 2026-12-13 | Before the step 7 model run. A reply that came without usage, or text counted as no output tokens, is charged its worst case, as documented (LangChain had filled the usage with zeros, so it was charged nothing). The model policy refuses to start without an API key, or with one a request header cannot carry, where before each attempt failed as a connection error and was retried and charged; a request the client cannot build is not tried again, and is settled at nothing. Each hold in the ledger names its plan, and `reply_attempt` keeps the stop details and the reply's id (the report tallies refusal categories; the viewer shows them and the id). The baseline runner keeps the ledger with its logs and counts in spend they record that the ledger lacks, records the model's settings and the ledger entries of the run in `<name>.run.json`, refuses (before anything is counted or sent) to resume a log another policy or model wrote or that was sent to another endpoint or to one its history does not name, lists each invocation in the history before its first record, holds a lock so one name runs once at a time, and takes `--spread`. SIGTERM and SIGHUP stop it as an interrupt does: the history is written, each record already running is kept as it finishes for up to a minute, and those still running after are stopped and listed as abandoned; the model calls run in worker processes, each in a process group of its own, that ignore Ctrl-C, keep none of the runner's signal handlers (so a worker that dies stops the run instead of hanging it) and die with the runner. The calls go to the Anthropic API unless `ANALYST_AGENT_LLM_BASE_URL` names another endpoint: `ANTHROPIC_BASE_URL` and `ANTHROPIC_API_URL`, which a cloud session sets for its own calls, are no longer read, `ANTHROPIC_PROXY` is not read either, and the model policy refuses to start while `ANTHROPIC_CUSTOM_HEADERS` is set (the client would add those headers to every call) |
| 2026-12-16 | Cashflow phases, build step 1. A simulation now returns each path's outcome (`SimulateResult.paths`: the plan year the path first falls short, none on a path counted as funded, including one funded only within the success tolerance; the cut it would need; whether it is funded under each stress) and the estate on the mean path before and after heirs' tax (`SimulateResult.estate`: the sum of the last row's balances to the cent, and that less the heirs' tax rounded to the cent, so equal when heirs owe nothing); both are optional and logged on `engine_run`. Each yearly row says whether its year is funded within the success tolerance (`TaxYear.funded_within_tolerance`) and reserves `wages`, `contributions` and `pretax_penalty_applies` for later steps. While `ANALYST_AGENT_PATH_TAX_DETAIL` is on (the default), the Owl simulator keeps each path's tax paid to date and savings at the start of each year, in today's dollars, in memory only (`PathTrace`, read with `path_trace_of`); it is never logged or put in the run state. Engine contract 0.5.0, weakness contract 0.4.0, Owl adapter 8 with replay5. No figure changed: the replay table's 288 plans are as committed before, and the new path table's 504 match the figures the design was measured on (a run of the same records kept outside the repository; the 288 plans the two tables share are also checked by `benchmark/mvp1/test_mvp1_reports.py`). `benchmark/mvp1/path_table.py` over the 252 records: the path outcomes reproduce success, shortfall severity and the three stress risks exactly for both plans of every record; the result is the same with the switch on and off; a simulation takes the same time either way (in all, 0.4% less with it on, within the run-to-run noise); on each spec's first record (36 simulations) the switch adds about 0.5 MB to a simulation's peak memory; the logged path outcomes take 16 to 26 KB a simulation (median about 20 KB), more than the spec's first estimate |
| 2026-12-16 | Cashflow phases, build step 2. The comparison holds the two plans' cashflow phases when both simulations have yearly rows (`Comparison.phases`, `changes`, `rollup`, under `comparison_rules` `phases-0.1`, also on the manifest), built by code from the rows, the path outcomes and the mean-path estate (`analyst_agent.phases`: `cut`, `figures`, `rules`); nothing in the packet reads them yet. The harness fails the run when the plans' rows disagree on the year, the ages or the need. A dollar line has moved when the plans differ by more than $500 (a yearly line on its yearly average), the effective rate by more than half a point and paths funded by more than 0.5% of the paths (the owner kept those two after the step). `benchmark/mvp1/phase_table.py` over the 252 records: the identities hold on every record (taxable income within a cent, total tax within 0.0201 of its parts, the phases' tax within a cent of lifetime tax, the phases partition the years); every count no floor decides is the design's (1,055 phases, 64 merged one-year partial-benefit phases, no marker that differs, 69 swaps); the spec's three worked examples are reproduced figure for figure. Under the $500 floor 965 phases changed (936 under the outline's floors) and 998 are told in the prose (986); lifetime tax is lower on 216 plans, higher on 35 and about the same on 1 (211, 24 and 17); the estate after heirs' tax is higher on 195 and about the same on 57, as before. The owner kept the tax-detail switch on |
| 2026-12-17 | Cashflow phases, build step 3. The comparison names a weakness in a phase (`Comparison.tags`, `phases.tags`) only where it moved, the library places it there, and the decision it responds to moved the matching way there above its floor; never in a one-year phase, and never shortfall risk, the bridge to Social Security or the early retirement income gap. Placement is the library's (weakness contract 0.5.0: `place`, `WeaknessPlacement`, published with the phase schemas): interim-0.4 places income valley and tax bracket usage in each phase holding a year the rule counted, and RMD tax pressure by its parts, with a sentence saying which of its two sides moved; no counted year leaves the library, and no verdict or value changes (`weakness_table` and `packet_table` rerun: only the versions moved). `Comparison.links` holds the `pretax_balance` link, which the RMD tags need, and `Comparison.placements` what the library placed. `benchmark/mvp1/tag_table.py` over the 252 records: 469 tags on 378 of 965 changed phases, on 212 plans (480 on 391 of 936, on 214, at design time); every difference traced to the link (16 RMD tags on the phase holding the first RMD year, whose RMDs are not lower there) or the $500 floor (5 new tags). The check of what a reader could work out passes on the 229 plans where a reader can form a bound; the owner accepted the residual. `log_view.py` loads logs of either library version |
| 2026-12-17 | Cashflow phases, build step 4. `Comparison.links` holds every link of the spec's Causes with its terms, whether it passed and whether "because" may be written, and `Comparison.path_evidence` the path tests, read from each path's tax and savings (never logged); `phases.readings` says what each metric reading is said as: success and median net to heirs as they show, shortfall severity "larger" or "smaller" and never worse, sustainable spending lower or higher only beyond $500 a year, a stress "larger" or "smaller" as it shows and worse only when fewer paths are funded under it. Comparison rules `phases-0.2` (`phase_table` and `tag_table` rerun: only the version moved). `benchmark/mvp1/worse_table.py` over the 252 records: 399 readings show worse or larger on 189 plans and 368 must be said, on 179; each has an exact link, a pattern with its count, or the no-cause sentence; every count no floor decides is the design's, and the spec's three worked examples are reproduced figure for figure. Under the $500 floor sustainable spending reads lower on one plan (BR-7_r3) and about the same on the other 34 that show worse; the paths-only-the-optimized-plan-funds statement holds on 2,728 of 2,865 paths (the design's 2,733 took any amount and summed Medicare premiums in). `Comparison.path_traces` records whether the path tests read the traces (`read`, `off` or `missing`) |
| 2026-12-17 | Cashflow phases: RMD tax pressure keeps its tag on the phase holding the first RMD year only where the `pretax_balance` link passes there (the owner's choice after build step 4). The weakness table names the first RMD years the RMD rule reads without saying how many |
| 2026-12-17 | Cashflow phases, build step 5. Packet 2 is built beside packet 1 and not served: `explain.packet2.build_packet2` adds a claim per phase (its span, lead decision, the base plan's order for those years, impact, the causes code tested, the lines that moved and the weaknesses tagged there), the roll-up, a stress claim for each stress reading said, what reads worse with its cause or the no-cause sentence, and each weakness's closing; every line in one shape, "{Noun} is higher: {optimized}, against {base} under the base plan." (`explain.lines`). `explain.table.phase_table` prints every line of every phase, and `render.code_written_reply` is the must-say claims in code's words followed by that table. `Claim` gains optional `phase_id`, `span`, `lines`, `links` and `tags`, which packet 1's claims leave out of their JSON when unset, and `Line` is new; packet 1 is unchanged on every record, and the harness, prompts and guard `placeholder-2` are as they were. The base plan's order and the HSA rule are the replay's words (`RuleWords`), and a comparison with phases needs them. No single year's figure is printed in a tagged phase. `benchmark/mvp1/packet2_table.py` over the 252 records: 1,001 must-say phase claims (the design's 998 and three where only years short or paths funded moved); the prose must hold a median of 43 numbers (90th percentile 62, most 72) against packet 1's 11 (16, 22), the phases and the roll-up adding 28 (35, 40), a little more than designed, and the stress claims' funded counts most of the rest; the payload a model would be sent grows from a median of 2,500 characters to 11,138; the code-written prose passes `placeholder-2` on 251 plans (IV-5_r4 fails on a value coincidence, step 6's work); no protected term, rule's line or single-year figure in a tagged phase leaks. An adversarial review found 23 issues, all confirmed; 19 are fixed (among them: a larger severity or stress forbids "worse" and "better" both, pronouns and negation included; the counts each plan alone funds carry the plan's role, so a swap is caught; a one-year phase is worded as one year; the base plan's RMD-first order is required once; heirs' tax on the average-return path's estate is its own pair of dollar figures, with no rate while the owner's decision is open), 2 in part, and the rest are step 6's (`docs/agent-spec/cashflow-phases-plan.md`) |
| 2026-12-17 | Cashflow phases: the owner's three additions are designed as build steps 5b and 5c in `cashflow-phases.md` and its plan, and nothing runs differently. In each changed phase, a most impactful label: the change (the Roth conversions, or the withdrawal mix) whose removal from those years, with every other year left to the optimized plan's rules, lowers the plan's goal on the average-return path the most, by more than $500 (644 of the 965 changed phases). Where the optimized plan leaves heirs less, path by path, on the 100 of the 1,000 paths with the highest returns on its own mix (75 plans), a claim that says so path by path and, on 64, names the change that costs heirs the most there, never called a risk. And four account lines under Savings held at each phase end, which wait for the owner's ruling on the heirs' tax rate because they let a reader work it out (packet 2 as built already lets a reader do so on about 38 plans, a residual put to the owner). A third grade of cause, `replay`, is proposed for the first two; the decisions they need are listed in the design |
| 2026-12-17 | The owner ruled the heirs' tax rate a key assumption the disclosure may state, so savings by account prints at every phase end (the cashflow-phases spec's decision L1 a), and adopted the `replay` grade for the most impactful label, worded as a replay that leaves every other year to the optimized plan's rules (L2 a). On the word to start build step 5b, the recommended options of L3 to L7, L13 and L14 were taken and stay open to change |
| 2026-12-17 | Cashflow phases, build step 5b. In each changed phase whose Roth conversions or withdrawal mix moved, the optimized plan is replayed on the average-return path with each change taken out of the phase's years and every other year left to its rules (`engines.base.UndoReplays`, Owl's `undo-1`, behind `ANALYST_AGENT_UNDO_REPLAYS`); the change that lowers the plan's goal the most, by more than $500 (a year, on a spending plan), is the phase's most impactful, a link of grade `replay` (`undo_effect`, terms keyed by change) that packet 2 says and the phase table prints in its own row, with a near tie, a no-label sentence and a once-per-plan disclosure; the method and the tax status are may-say. Each phase end prints the four accounts under Savings held, which must add to it to the cent (the owner's ruling L1 a). Engine contract 0.6.0 (no shape changed), comparison rules `phases-0.3`, packet 2's claims at version 3 (`PACKET2_VERSION`); `simulate` and every figure it reports are unchanged, and the phase, tag, worse and packet tables moved only where lines were added. `benchmark/mvp1/label_table.py` over the 252 records: 965 phases tested, 643 labelled, the one near tie among them (404 conversions, 239 withdrawal mixes, against 644 designed: one spending effect lies at the floor itself), none on 322; every plan passed the self-check; the account lines match the design cell for cell; the labels add 3 / 9 / 11 numbers and 3 / 5 / 5 phrases the prose must hold (median, 90th percentile, most) and take packet 2's claims payload to a median 13,059 characters; the replay takes a median 0.3 seconds a need plan and 1.9 a spending plan; guard `placeholder-2` passes the code-written and the plain prose on 251 of 252, as before; on the code-written reply with the table it passes 147, against 155 at step 5's commit, the 8 new failures being the table's label row: on 7 plans whose own line is $500, the "$500" of "None adds more than $500" read as the optimized plan's, and on the near tie the row's name read as a rank; step 6's work. `tag_table`'s reader check gained two routes, both passing. An adversarial review found 21 issues; 20 were confirmed and fixed, among them that the method and tax status were must-say and that the label's phrase did not check what it ranked; one was refuted |
| 2026-12-18 | Cashflow phases, build step 6. The harness serves packet 2 to engines that name their replay rules (`Engines.replay_rules`; Owl's `owl_replay`), and packet 1, with no table, to the others; the manifest's packet is `2.4` (packet 2 with its own version) or `1`. With phase claims the model's prose is guarded alone, the phase table is appended after, and the fallback is the code-written prose and the table. Guard `placeholder-3` (`explain/guard_phases.py`): a packet with phases reads the reply by section (a phase's section runs from its opening sentence to the next phase or the sentence that ends it) and adds six checks, `phase_scope`, `cause_words`, `valence_words`, `tag_scope`, `measure_binding` and `label_words`, to the thirteen of `placeholder-2`, which a packet without phases still gets, unchanged but for `plan_attribution`, which now ties a figure to the plan named before it across a comma but not across a joining word ("though") or onto a count of years. A span line's noun names its span ("Pre-tax withdrawals through 2042"), and its figures keep a year of that span. Prompts 0.4.0: the phase claims in time order, higher or lower in the statement's word, no cause, share, sum or ratio the claims do not give, the label in its claim's words and scope, and the table not reproduced. The payload the model is sent, now with each claim's lines, is a median of 18,273 characters (packet 1: 2,500). On the 252 records the code-written prose and the plain prose pass all nineteen checks; each of the 46 planted errors (`benchmark/mvp1/guard_seeds.py`) is caught by a check meant for it on every plan it fits (`packet2_table.md`, section Canary), and six truthful rewordings (`guard_seeds.REWORDINGS`) pass on every plan. `packet_table` is retired as packet 1's last record. An adversarial review of the switch and the guard confirmed its findings on the code as it then stood; all are fixed except four the plan leaves to the judge stage or records as known: a cause in words no list holds, a phase opened mid-sentence or in brackets, a status named before a colon in other words, and a yearly figure said as a total in words the lists do not hold (`docs/agent-spec/cashflow-phases-plan.md`) |

### Still open

- The plan schema, the engine contracts and the weakness rules, as supplied.
- Whether the LLM gateway can fall back to another model, and if so whether it reports
  the model that served the call.
- The published market sets, metric definitions and assumption split.
- Whether a metric that got worse needs a size before it is must-say. Today any
  worsening whose figures show differently is must-say; decide after the step 7
  baseline.
- The must-say list and vocabulary table from compliance, and the phrase lists the
  guard reads.
- The judge stage of the guard, which would check meaning.
- Whether the guard enforces its strict or its lenient status check; decide from the
  step 7 baseline's logs.
- When people still working come into scope.
- Whether Owl's licence (GPL-3.0) allows the way the prototype uses it, and how far
  the replay's figures can stand in for the product simulator's.
- The interim weakness rules' open questions, taken at their recommended answers on
  2026-12-10: how short plans are scored, shortfall risk's line, whether RMD tax
  pressure's 24% and IRMAA triggers join its verdict, and what a weakness a label does
  not list means.
- The bridge to Social Security's open questions, taken at their recommended answers on
  2026-12-10: whether it needs shortfall risk to be present, its share line, whether a
  year with part of the benefit counts in part, whether taxes count, whether the base
  Medicare premium counts, whether "resolved" may stand beside an unchanged share, and
  the options' wording.
- Whether to test on this engine that the bridge to Social Security raises the shortfall
  risk, by running each plan it is present on again with an earlier claim. Not done for
  interim-0.4.
- Whether an interim rule's verdict should be judged on its value as shown, so that two
  values that show the same always get the same verdict. Proposed in the build; the
  rules judge the figure before rounding, as designed. On the 144 benchmark records the
  two give the same verdicts.
- Why the optimized plan's success is below the base plan's on 8 of the 144 benchmark
  records, by at most 0.004 (see Owl, figures and limits).
