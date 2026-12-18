# analyst-agent

A LangGraph scaffold for the analyst agent's single run: one base plan in, one
guarded explanation of how optimization improved it out.

- [`docs/agent-spec`](docs/agent-spec/README.md): the spec the scaffold is built from.
- [`docs/prototype-plan`](docs/prototype-plan/README.md): the plan to run and tune it
  on a live model, with the
  [to-dos for the internal environment](docs/prototype-plan/README.md#to-dos-in-the-new-environment).
- [`docs/counterfactual-tools`](docs/counterfactual-tools/README.md): Build Playbook
  Part 9, the counterfactual analysis tools and their experimentation plan. Its core
  tier is scaffolded in `src/analyst_agent/counterfactual/`
  ([scaffold.md](docs/counterfactual-tools/scaffold.md)), and
  [single-run-fit.md](docs/counterfactual-tools/single-run-fit.md) says how it fits
  the single run.

A run takes a base plan, finds its weaknesses, optimizes it, simulates the result,
compares the optimized plan with the base plan, and explains the improvement: how much
each weakness changed, and which weaknesses remain. The engines do the math, a
weakness library measures the weaknesses, code compares the plans and writes the
claims, and the model only words them.

This is a scaffold. It runs end to end over a **stub engine**, **three stand-in
weakness rules** and scripted wording, so nothing needs a key or a network. For
prototyping, the optimizer is **Owl**, an open-source retirement planner
([mdlacasse/Owl](https://github.com/mdlacasse/Owl), package `owlplanner`), and the
simulator replays Owl's plans on every market path; both are selected with
`ANALYST_AGENT_ENGINES=owl`: see [Owl as the engine](#owl-as-the-engine).
On Owl, six **interim weakness rules** read each plan's years
(`ANALYST_AGENT_WEAKNESSES=interim`).
The LLM gateway, the engine package and contracts, and the weakness signatures and
rules are supplied in the internal environment, and each plugs in from the environment
with no edit to the code: see [Plugging in the supplied components](#plugging-in-the-supplied-components).

## Quick start

```bash
uv sync
```

```bash
uv run pytest
```

```bash
uv run analyst-agent demo --log
```

The demo runs a job loss at 58. On the stubs, the base plan's probability of success
is 61% and the optimized plan's is 74%. Shortfall risk improves by 13 points but is
still present, severe shortfalls are resolved, and the early retirement income gap is
unchanged. Median net to heirs gets worse, and the explanation says so.

Run your own plan, as a JSON `PlanDocument` (`plan_id`, `schema_version`, `body`):

```bash
uv run analyst-agent run path/to/plan.json
```

## How a run flows

```mermaid
flowchart LR
    plan([base plan]) --> evaluate["1 Evaluate<br/>simulate base · find weaknesses"]
    evaluate --> optimize["2 Optimize"]
    optimize --> simulate["3 Simulate"]
    simulate --> compare["4 Compare<br/>find weaknesses · compare"]
    compare --> explain["5 Explain<br/>claims · agent words them"]
    explain --> guard{"6 Guard"}
    guard --> advisor([advisor])
```

The harness makes every engine and library call in this order, and attaches the market
set and seed. The agent calls no tools: it words a locked list of claims that code
built from the comparison, and the output guard checks the wording before anyone reads
it. A plan the engine cannot represent is handed to the advisor.

## Layout

| Path | What it holds |
| --- | --- |
| `src/analyst_agent/analyst.py` | `Analyst.run(plan)`: the entry point |
| `src/analyst_agent/harness/` | The run as a LangGraph graph (`run.py`), its state and dependencies |
| `src/analyst_agent/engines/` | The engine contract (`base.py`) and the closed-form stub |
| `src/analyst_agent/engines/owl/` | Owl as the prototype optimizer, and the replay as its simulator: the case schema (`case.py`), the market model and scenario library (`market.py`), one core serving the run and the counterfactual tools (`core.py`), and the replay's rules and coverage checks (`replay/`) |
| `src/analyst_agent/counterfactual/` | Core tier of the counterfactual tools: scenario library, strategy forms, shock bank, run records, the workbench, the counterfactual card and the regret matrix. Toy engines for the tests, and a Gurobi adapter |
| `src/analyst_agent/weaknesses/` | The weakness library contract (`base.py`), three stand-in rules (`stub.py`), six interim rules for Owl (`interim.py`), and the comparison (`compare.py`) |
| `src/analyst_agent/explain/` | The claims built from the comparison, the output guard, and the code-written reply |
| `src/analyst_agent/agent/` | The wording policy: `ScriptedPolicy` (no model) and `LLMPolicy` (chat model), and the prompts |
| `src/analyst_agent/llm_gateway/` | A draft HTTPS adapter for the LLM gateway, if it has no LangChain client |
| `src/analyst_agent/contracts/` | Typed records: the plan document, engine results, run records, weakness measures, the comparison, claims, request and response |
| `src/analyst_agent/config.py`, `bootstrap.py`, `plugins.py` | Settings from the environment, and the one place every plug-in is resolved |
| `src/analyst_agent/logs.py` | Append-only log records, each with the version manifest |
| `src/analyst_agent/placeholders.py` | Placeholder market sets, metric registry, and key and protected assumptions |
| `src/analyst_agent/fixtures.py` | The job-loss-at-58 demo plan, in the stub's schema and as an Owl case |
| `src/analyst_agent/graph.py`, `langgraph.json` | The graph LangGraph Studio loads |
| `tests/contract/` | Conformance suites for the engines (and their counterfactual base), and the weakness library |
| `tests/counterfactual/`, `tests/test_owl.py`, `tests/test_replay.py`, `tests/test_yearly.py` | The counterfactual tools; Owl, the replay and its yearly rows, skipped unless `owlplanner` is installed |
| `tests/live/` | Live smoke test against the configured model; skipped unless `ANALYST_AGENT_LIVE=1` |
| `benchmark/` | The `retirement-scenario-synth` skill and the 77 synthetic benchmark range specs it produces for the mccheck checker; `ranges/retirees.py` lists the 18 the prototype draws from |

## Plugging in the supplied components

Each component is chosen by an environment variable, and has a default that needs no
key. A supplied package plugs in as a `package.module:factory` import string; the
factory is called with the `Settings` and returns the component.

| Component | Variable | Default | Factory returns | Contract |
| --- | --- | --- | --- | --- |
| LLM gateway | `ANALYST_AGENT_LLM_PROVIDER` | `anthropic` | A LangChain `BaseChatModel` | Docstring of `llm_gateway/contract.py` |
| Wording | `ANALYST_AGENT_POLICY` | `scripted` | | `scripted` or `llm` |
| Model | `ANALYST_AGENT_MODEL`, `ANALYST_AGENT_EFFORT` | `claude-haiku-5-5`, `medium` | | |
| Engines | `ANALYST_AGENT_ENGINES` | `stub`; or `owl` | `Engines` | `engines/base.py` |
| Weakness library | `ANALYST_AGENT_WEAKNESSES` | `stub`; or `interim` | `WeaknessLibrary` | `weaknesses/base.py` |
| Market set | `ANALYST_AGENT_MARKET_SET` | `loop-v0` | | `placeholders.py` |
| Log | `ANALYST_AGENT_LOG` | `memory` | A `LogSink` (or use `jsonl`) | `logs.py` |
| Planning date | `ANALYST_AGENT_PLANNING_DATE` | `2026-12-06`; `today` for the real date | | `engines/owl/clock.py` |
| Spend cap | `ANALYST_AGENT_SPEND_CAP_USD`, `ANALYST_AGENT_SPEND_LEDGER` | `25`, `~/.analyst-agent/llm-spend.jsonl`; `off` | | `agent/spend.py` |
| Path tax detail | `ANALYST_AGENT_PATH_TAX_DETAIL` | `on`; `off` | | `engines/base.py` (`PathTrace`) |
| Undo replays | `ANALYST_AGENT_UNDO_REPLAYS` | `on`; `off` | | `engines/base.py` (`UndoReplays`) |

The planning date is the day the engines treat as today. Owl starts every plan in that
year, so it is pinned: without the pin, the same plan gives different figures after
1 January. It is recorded on every log record's manifest.

The path tax detail switch says whether the simulator keeps each simulated path's tax
paid to date and savings held, for the comparison by cashflow phase that is being built
(see `docs/agent-spec/cashflow-phases.md`). Those values are never logged. Turning it off
changes no engine figure, but the comparison's path tests then hold counts only, with no dollar
amounts, and the comparison says so (`path_traces`).

The spend cap stops the model-backed policy (`ANALYST_AGENT_POLICY=llm`) before a call
to the Anthropic API that could take the total past the cap. The total is kept in a
ledger file that persists across runs; `analyst-agent spend` shows it. The cap is per
ledger file and holds only while the file is kept: a new or lost ledger has spent
nothing. The MVP1 baseline runner keeps its own ledger in its log folder, which is not
in git (see below); to see it, point the command at it:
`ANALYST_AGENT_SPEND_LEDGER=logs/mvp1/llm-spend.jsonl analyst-agent spend`. The policy makes
its own retries, and each attempt holds its worst case first, then settles at the price
of the tokens reported (a timeout or dropped connection is charged its hold), so the
ledger overstates rather than understates. A ledger line it cannot read stops every
call until it is fixed. The default model's prices are built in; another model, or a
provider other than the Anthropic API, needs `ANALYST_AGENT_PRICE_INPUT_PER_MTOK` and
`ANALYST_AGENT_PRICE_OUTPUT_PER_MTOK` (USD per million tokens) to be metered. A spend
limit in the Anthropic Console is the backstop.

```bash
cp .env.example .env
```

Fill in what the environment provides, then check what is picked up:

```bash
uv run --env-file .env analyst-agent doctor --live
```

Print, as JSON schema, the plan document, what the engines must return, what the
weakness rules work on and return, and the draft gateway contract:

```bash
uv run analyst-agent contracts
```

Check the supplied engines and weakness library against their contracts, with a plan
in their schema:

```bash
ANALYST_AGENT_CONTRACT_PLAN=path/to/plan.json uv run --env-file .env pytest tests/contract
```

Then run a plan with the model wording the claims:

```bash
uv run --env-file .env analyst-agent run path/to/plan.json --live --log
```

The model makes one call per run. If it declines, its wording fails the guard, or the
call fails, the reader gets the code-written reply instead, and the log records why.
With the Owl engines the claims are the explanation by cashflow phase
([cashflow phases](docs/agent-spec/cashflow-phases.md)): the model words them, and code
prints the phase table after the wording, outside the guard and the model.
Each wording is logged in full on the `reply_attempt` record: the packet, the text, every
guard check, what was sent, tokens, cost and latency. The scaffold uses no tracing service; leave
`LANGSMITH_TRACING` unset, since LangChain traces on its own when it is set.

## Owl as the engine

```bash
uv sync --group owl
```

```bash
ANALYST_AGENT_ENGINES=owl uv run analyst-agent demo
```

The run simulates on `loop-v0` (1,000 paths), as on the stub. `uv sync` installs exactly
the groups it names, so install Owl and Gurobi together with
`uv sync --group owl --group gurobi`.

The demo client becomes an Owl case, treated as retired since the job loss at 58 (the
stub version retires at 62). Owl optimizes the Roth conversions and withdrawals year by
year, once. The simulator then replays each plan on the 1,000 paths without Owl
(`engines/owl/replay/`, from the replay study in `benchmark/owl_replay/`): the
optimized plan by its own rule, drawing and converting the solved plan's share of each
balance, with any shortfall topped up from taxable, pre-tax, the HSA and Roth last
(from the HSA holder's 65, the HSA beyond the year's medical costs after Roth); the
base plan as it stands by a fixed order, with no Roth conversion. The optimized plan
holds each year's ordinary income to the exact ordinary income of its own planned
flows. In both plans the HSA pays for anything once its holder is 65, above the year's
medical costs as ordinary income. The optimized plan spends down the HSA balance beyond
what the later years' medical costs will use, so the HSA is empty at the plan's end;
the base plan draws the HSA last, with no spend-down. Owl solves under current law, the
2025 tax law with no end date; a return to the rates from before 2018 in 2032 is a
scenario (`tax_cuts_expire`). Each simulation takes a few seconds: a median of 3.6 s
over both plans of the 144 benchmark records (`benchmark/mvp1/replay_table.md`; what
each decision of 2026-12-09 and 2026-12-10 changed is in
`benchmark/mvp1/decision_effects.md`).
Each simulation also carries the plan's years on its mean path, the single path of the
average rates the plan was solved at: each year's income, draws, conversion, taxes,
Medicare premiums, brackets, what one more dollar of conversion would cost, and balances
(`SimulateResult.yearly`). The run logs them, and the interim weakness rules read
them; `benchmark/mvp1/tax_check.py` checks them against Owl.

```bash
ANALYST_AGENT_ENGINES=owl ANALYST_AGENT_WEAKNESSES=interim uv run analyst-agent demo
```

The interim rules (`weaknesses/interim.py`, version interim-0.4) measure six
weaknesses on each plan: income valley, tax bracket usage, shortfall risk, RMD tax
pressure, early retirement income gap and bridge to Social Security. Their definitions
are in the [spec](docs/agent-spec/README.md#the-interim-library); their lines are
protected and live in the code. Each measure carries what it means in words, which the
explanation uses. The library also places income valley, tax bracket usage and RMD tax
pressure among the plan's cashflow phases, and the comparison names a weakness in a phase
only where the decision it responds to moved there
([cashflow phases](docs/agent-spec/cashflow-phases.md#weakness-tags));
`benchmark/mvp1/tag_table.md` counts those tags on the 252 benchmark plans. On the demo client, the base plan has an income valley
of 3 years and 34.8 points of RMD tax pressure, and the optimized plan resolves both.
`benchmark/mvp1/weakness_table.md` scores each rule on the 144 benchmark records
against the labels and the light checker, all but the bridge to Social Security, which
no label states.
A plan the replay does not cover, such as one with a pension or savings held by both
spouses, is handed to the advisor as `out_of_scope`, with a note that names what is not
covered (`PlanResponse.note`). A plan for Owl is a
`PlanDocument` with `schema_version` `owl-case-1` and a body of `{"case": {...}}` in
Owl's case schema (see `fixtures.job_loss_at_58_owl`); the adapter refuses any key Owl
would silently ignore, and any assumption the scenario library owns.

**The prototype covers people already in retirement.** A case with wages, months
worked or a contribution to any account in a plan year is handed to the advisor as
`out_of_scope`; pay for part-time or consulting work counts as wages. The stub engine,
a wiring stand-in, does not check. Owl also never chooses contributions: it takes them
as fixed inputs, so it cannot choose a saving change for anyone; it can only price one
written into its inputs. What Owl can and
cannot support from the original plan is in
[Owl coverage and speed](docs/owl-coverage/README.md). Of the benchmark's 77 range specs, 18 describe
retirees Owl can model with no data gap:

```bash
uv run python -m benchmark.ranges.retirees
```

What the figures mean, and their limits, are in the agent spec under
[Owl, the prototype engine](docs/agent-spec/README.md#owl-the-prototype-engine). In
short: the replay follows each plan's rule along a path with no hindsight, so a plan is
judged as it would be followed; Owl's plans start in the planning date's year (above);
and Owl is GPL-3.0, so check its licence before using it in the internal environment.
It is an optional dependency group, imported only when selected.

The counterfactual tools run on Owl too:

```bash
ANALYST_AGENT_ENGINES=owl uv run analyst-agent counterfactual --scenario social_security_cut --matrix higher_inflation
```

## LangGraph Studio

```bash
uv run --group studio langgraph dev
```

Studio loads `analyst_agent.graph:graph` with every component taken from the
environment. The graph input is a run envelope, as `Analyst.run` would hand it over.
Print one to paste in:

```bash
uv run analyst-agent envelope
```

## Where each rule is enforced

| Rule | Enforced in | Tested in |
| --- | --- | --- |
| The caller supplies a plan and nothing else | Closed request model (`contracts/envelopes.py`) | `test_run.py` |
| Both plans run on the settings' market set and seed | `harness/run.py::_simulate` | `test_run.py` |
| A supplied component that breaks its contract fails the run | `harness/run.py`, `weaknesses/base.py` | `test_run.py`, `test_compare.py` |
| Code, not the model, decides what improved and what remains | `weaknesses/compare.py` | `test_compare.py` |
| Every weakness either plan shows is said, with how much it changed | `explain/claims.py` | `test_explain.py` |
| Every figure comes from a run of the same request | `explain/claims.py`, checked by `explain/guard.py` | `test_run.py`, `test_explain.py` |
| Must-say claims are present; invented figures and protected terms are blocked | `explain/guard.py`, `harness/run.py::guard` | `test_explain.py`, `test_llm_policy.py` |
| A short plan is said to be short, with its stated need and the level it is judged at | `explain/claims.py`, `explain/guard.py` | `test_explain.py`, `test_guard.py` |
| Status, direction and plan words, and options, match the claims | `explain/guard.py` | `test_guard.py` |
| The version manifest is on every record | `logs.py`, `manifest.py` | `test_run.py` |

## Status

Built: the single run over the stub engine or Owl and the stand-in or interim weakness
rules, the comparison, the claims, the deterministic output guard and its code-written
reply, the scripted and model-backed wording, the draft gateway adapter, the plug-in
points, production-shaped logs with token counts, and conformance suites for the
supplied engines and weakness library. The counterfactual core tier (card, regret matrix,
sensitivities) runs on the toy engines and Owl, beside the run but not in it.

Not built:

- **The guard's judge stage**, and the vocabulary table and must-say list from
  compliance. The guard checks status, direction and plan words with placeholder
  phrase lists, not meaning.
- **Scoring code over the run's logs.** Stage 2 of the prototype plan. `benchmark/mvp1/`
  has the converter from the retiree benchmark records to Owl cases, reports over the
  144 records, among them the interim weakness rules' scores (`weakness_table.md`) and
  packet 1 and its guard on each record (`packet_table.md`, kept as packet 1's last
  record), over the 252 records the path outcomes (`path_table.md`), the cashflow phases
  of each record (`phase_table.md`), the weaknesses named in them (`tag_table.md`), what
  reads worse or larger with its basis (`worse_table.md`), each phase's most impactful
  change (`label_table.md`) and packet 2, the packet the Owl engines are served, with its
  guard and the guard's canary (`packet2_table.md`), and a runner
  that runs the records into a log (`baseline.py`, logs in `logs/`, kept out of git)
  with a reader that totals the guard's decisions from it (`baseline_report.py`), and
  an internal page to look at a log plan by plan (`log_view.py`).
- **The counterfactual card inside the run.** The conditions are in
  [single-run-fit.md](docs/counterfactual-tools/single-run-fit.md).

Out of scope for now: people still working, least-sacrifice changes, the next lever,
data gaps, rules of thumb, comparable strategies, preset what-ifs, client preferences
and challenges, multi-pass loops, client-facing wording, and LangSmith.

## Choices this scaffold makes

These go beyond what the spec states. Each is easy to change.

- **The plan body is opaque.** The scaffold passes `PlanDocument.body` to the engines
  and the weakness rules and never reads it, so the supplied plan schema needs no
  change here. The interim weakness rules are the one exception: the bridge to Social
  Security reads an Owl case's savings at the start, and its birth years, claim ages
  and benefits to choose its options.
- **Metrics are a registry, not fixed fields.** `placeholders.METRICS` names the
  metrics every simulation must return and the comparison reports. Replace it with the
  published definitions.
- **A weakness found on either plan is reported**, including one that appears only
  under the optimized plan, as new.
- **Every metric whose two figures show it worse is must-say,** with no size yet.
  Metrics that got better are may-say.
- **Blocked wording is replaced by the must-say claims as code wrote them.**
- **Server-side model fallbacks are off.** The manifest pins one model per record; a
  silent fallback to another model would break that.
