# Internal agent prototype plan

As of 2026-12-11. This plan runs the analyst agent's single run on a live model in
the internal environment, and tunes the explanation against a scored benchmark one
measured change at a time. The run is specified in
[`docs/agent-spec`](../agent-spec/README.md).

One run takes a base plan, finds its weaknesses, optimizes it, simulates the result,
compares the optimized plan with the base plan, and explains how the plan improved:
how much each weakness changed, and which weaknesses remain. It starts on a
Haiku-level model (`claude-haiku-5-5`), with Owl as the engine (Owl optimizes; since MVP1 step 2 the
replay simulates its plans), on plans for people already in retirement.

**Jump to:** [To-dos in the new environment](#to-dos-in-the-new-environment) ·
[Inputs needed](#inputs-needed) · [Stages](#stages)

## At a glance

```mermaid
flowchart LR
    s0["0 Plug in<br/>gateway, engines,<br/>weakness library"] --> s1["1 Live model"]
    s1 --> s2["2 Benchmark<br/>and scoring"]
    s2 --> s3["3 Tune the<br/>explanation"]
    s3 --> s4["4 Expert read"]
```

The LLM gateway and the weakness signatures and rules are supplied in the internal
environment, so they are plugged in first. For prototyping, the engine is Owl, an
open-source retirement planner the scaffold already wraps (`ANALYST_AGENT_ENGINES=owl`):
Owl optimizes, and since MVP1 step 2 the replay simulates its plans. The supplied engine package replaces it later through
the same plug-in. Until the weakness library is ready, six interim rules that read the
plan's years run in its place (`ANALYST_AGENT_WEAKNESSES=interim`, since MVP1 step 4),
so detection is scored against the interim rules, not the supplied ones.

**Who it covers.** People already in retirement: no wages and no contributions to any
account from the plan's first year on. They may still be waiting to claim Social
Security or a pension. Pay for part-time or consulting work counts as work. A plan for
someone still working is handed to the advisor as `out_of_scope`; the Owl adapter
checks this. Owl takes contributions as fixed inputs and never chooses them, so it
could not choose a saving change even for someone still working; it could only price
one written into its inputs.
[Owl coverage and speed](../owl-coverage/README.md) lists what Owl can and cannot
support from the original plan, and what each capability costs in time.

Out of scope: people still working, least-sacrifice changes, the next lever, data
gaps, rules of thumb, comparable strategies, preset what-ifs, client preferences and
challenges, multi-pass loops, client-facing wording, and LangSmith.

## What the prototype is

| Part | In the prototype | In the scaffold today |
| --- | --- | --- |
| Agent model | `claude-haiku-5-5` through the supplied LLM gateway; one call per run, to word the claims | Built. Tested against a fake chat model and a fake gateway transport. Never run live. |
| Engines | Owl (`owlplanner` 2026.11.19), then the supplied engine package | Owl adapter for the run and the counterfactual tools, a closed-form stub for tests, and a conformance suite |
| Weaknesses | The supplied signatures and rules; until then, the interim rules | Six interim rules for Owl (`weaknesses/interim.py`), scored on the 144 benchmark records in `benchmark/mvp1/weakness_table.md`, all but the bridge to Social Security, which no label states; three stand-in rules for tests; a conformance suite for the supplied library |
| The run, the comparison, the claims, the guard | As built. They are the fixed frame the wording is tuned inside. | Built and tested |
| Requests | A benchmark runner that sends base plans to `Analyst.run` | The CLI: `demo` and `run PLAN.json` |
| Scoring | Code that reads the log records and scores each measure | Not built |
| Plans | Benchmark base plans for people in retirement, as Owl cases (`owl-case-1`), with hidden labels | The demo plan in two schemas: an Owl case (retired after a job loss at 58) and the stub's. A selector for the retiree range specs in `benchmark/ranges/retirees.py` |

## How the supplied components plug in

Nothing in the repository is edited to plug a component in. Each is chosen by an
environment variable that names a factory in an installed package as
`package.module:factory`; the factory is called with the `Settings` and returns the
component. `.env.example` lists every variable, and `uv run analyst-agent doctor`
shows what is picked up.

| Component | Variable | Factory returns | Contract |
| --- | --- | --- | --- |
| LLM gateway | `ANALYST_AGENT_LLM_PROVIDER` | A LangChain `BaseChatModel` | Docstring of `llm_gateway/contract.py` |
| Engines | `ANALYST_AGENT_ENGINES` | `analyst_agent.engines.Engines`; or `owl`, built in | `engines/base.py` |
| Weakness library | `ANALYST_AGENT_WEAKNESSES` | `analyst_agent.weaknesses.WeaknessLibrary` | `weaknesses/base.py` |
| Log | `ANALYST_AGENT_LOG` | A `LogSink`, or use `jsonl` | `logs.py` |

`uv run analyst-agent contracts` prints, as JSON schema, the plan document, the
results the engines must return, the subject and measure the weakness rules work on,
and the draft gateway contract.

## To-dos in the new environment

Work top to bottom. Each block ends with the check that says it is done.

### 0. Plug in the supplied components

- [ ] Clone the repository, then `uv sync` and `uv run pytest`. Expect every test to
      pass and the live test to be skipped.
- [ ] Copy `.env.example` to `.env`. Never commit it.
- [ ] Install the supplied packages (LLM gateway client, engine package, weakness
      library) into the environment.
- [ ] **LLM gateway.** Write a factory that takes `Settings` and returns a LangChain
      `BaseChatModel` for the gateway, and set
      `ANALYST_AGENT_LLM_PROVIDER=your_pkg.module:factory`. Use `settings.model`,
      `settings.effort` and `settings.max_tokens`. If the gateway has no LangChain
      client, adapt the draft in `src/analyst_agent/llm_gateway/` instead: change
      `contract.py` to the gateway's contract, set the path and auth in
      `transport.py`, and set `ANALYST_AGENT_LLM_PROVIDER=llm_gateway`.
- [ ] Confirm the gateway client gives the agent what it needs:
    - a refusal sets `response_metadata["stop_reason"] = "refusal"`, so the
      code-written reply is sent;
    - `usage_metadata` carries input and output tokens, which go on the `render`
      log record;
    - `response_metadata["model_name"]` names the model that served the call;
    - no silent fallback to another model, or the fallback is reported.
- [ ] Set `ANALYST_AGENT_MODEL` to the gateway's ID for the Haiku-level model,
      `ANALYST_AGENT_SERVING` to a label for the gateway, and a spend limit on the
      key ($25 proposed; see [Cost of live runs](#cost-of-live-runs)).
- [ ] **Engines: Owl.** `uv sync --group owl`, then set `ANALYST_AGENT_ENGINES=owl`.
      Since MVP1 step 2 (2026-12-08) Owl optimizes and the replay simulates: the
      market set defaults to `loop-v0` (1,000 paths) and a simulation takes a few
      seconds. (Before step 2 every path was an Owl solve on `owl-mc-v0`, 100 paths,
      about 64 s a run on four cores; see
      [Owl coverage and speed](../owl-coverage/README.md#speed-options).) Before going further:
    - check that Owl's licence (GPL-3.0) allows this use; it is an optional group
      and is imported only when selected;
    - read "Owl, the prototype engine" in the agent spec. Before step 2 Owl re-planned
      each simulated path with hindsight, so its success rates were optimistic next to
      a fixed schedule; the replay follows a fixed rule instead. Owl's plans start in
      the year it treats as today, so that date is pinned
      (`ANALYST_AGENT_PLANNING_DATE`, 2026-12-06 by default) and recorded on each log.
- [ ] **A contract plan.** Write one retired client as an Owl case: a `PlanDocument` JSON file
      with `schema_version` `owl-case-1` and a body of `{"case": {...}}` in Owl's
      schema (see `fixtures.job_loss_at_58_owl` and `engines/owl/case.py`). Set
      `ANALYST_AGENT_CONTRACT_PLAN` to it. Without one, the contract suites use the
      demo case.
- [ ] Run the engine contract suites, including the counterfactual base check (the
      base scenario reproduces the run's figures):
      `uv run --env-file .env pytest tests/contract/test_engine_contract.py tests/contract/test_counterfactual_contract.py`.
- [ ] Later, when the supplied engine package arrives: write a factory that wraps it
      behind `Optimizer` and `Simulator` (`src/analyst_agent/engines/base.py`), maps its
      "cannot model this plan" errors to `CannotRepresent` and its metrics to
      `placeholders.METRICS`, and sets `Engines.counterfactual` if it supports
      scenarios. Point `ANALYST_AGENT_ENGINES` at it and re-run these suites. Scores
      taken on Owl are a new baseline once the engines change.
- [ ] **Weakness library.** Write a factory that wraps the supplied signatures and
      rules behind `WeaknessRule` (`src/analyst_agent/weaknesses/base.py`) and returns
      a `WeaknessLibrary` with the library's version. Each rule returns a
      `WeaknessMeasure` with a value in a declared unit and direction, and keeps its
      threshold to itself. Set `ANALYST_AGENT_WEAKNESSES=your_pkg.module:factory`.
- [ ] Run the weakness contract suite:
      `uv run --env-file .env pytest tests/contract/test_weakness_contract.py`.
- [ ] Replace the placeholder market set in `placeholders.MARKET_SETS` with the
      published one if it exists, and set `ANALYST_AGENT_MARKET_SET`.
- [ ] Set `ANALYST_AGENT_LOG=jsonl`. Scoring reads the log.
- **Done when:** `uv run --env-file .env analyst-agent doctor --live` builds every
      component and shows the supplied versions on the manifest, both contract
      suites pass, and
      `uv run --env-file .env analyst-agent run path/to/plan.json --live --log`
      (the contract plan's file)
      answers with the supplied engines and weakness library.

### 1. Live model

- [ ] Run the contract plan, and a handful of hand-picked plans, ten times each on the
      live model:
      `ANALYST_AGENT_LIVE=1 ANALYST_AGENT_LIVE_RUNS=10 uv run --env-file .env pytest tests/live`.
- [ ] Read the `guard_decision` records. For each wording the guard blocked, find why
      (a figure written differently, a weakness label reworded, a protected term) and
      fix the render prompt or the claim statement. Each fix bumps
      `PROMPTS_VERSION` or is a versioned change to `explain/claims.py`.
- [ ] Measure the cost and latency of a run from the `render` records (tokens and
      seconds). Replace the estimate under [Cost of live runs](#cost-of-live-runs) and
      reset the spend limit.
- **Done when:** every live run answers with no unhandled error, the fallback rate on
      these plans is recorded, and the cost of a run is measured.

### 2. Benchmark and scoring

- [ ] Receive the first benchmark set: about 250 base plans for people already in
      retirement, each with a hidden label naming the weaknesses it contains.
- [ ] Draw the set from the retiree range specs. `python3 -m benchmark.ranges.retirees`
      lists them: 18 of the 77 specs. Income valley is primary in 7 of them, shortfall
      risk in 6 and tax bracket usage in 5; bridge to Social Security is primary in two
      composites (BR-7, SR-7) (the benchmark's bridge: a claim made early although a
      later one would pay; the interim rule of that name measures the savings drawdown
      before Social Security) and RMD tax pressure in one (IV-7), and RMD tax pressure
      is a secondary label in 8 more. 250 plans is about 14 draws per spec. The P8
      data-gap specs are out, since the prototype reports no data gaps. To widen the
      set, ask the benchmark owner for standalone retiree specs for RMD tax pressure
      (the `retiree_large_ira` persona, with near misses: no spec labels it absent
      today), bridge to Social Security (the drawdown before Social Security, which no
      label states today) and the early retirement income gap, each with
      `retirement_year` before 2026. Catch-up usage, contribution capacity, compounded
      capacity and IRA phase-out pressure need wages, so they stay out until people
      still working are in scope.
- [ ] Write the converter from a benchmark record (29 fields) to an Owl case, and test
      it on the demo household. The records are retired, so there are no wages or
      contributions to carry. The mapping to settle:
    - birth years, filing status and state to `basic_info`, and `planning_year` to life
      expectancy;
    - `balance_pre`, `balance_roth`, `balance_hsa` and `balance_taxable` to Owl's four
      accounts, with the taxable cost basis at 70% of value;
    - `ss_income` at `ss_age` (a household figure) to each person's PIA and claiming
      age;
    - `expenses` plus `health_expenses` to the spending need (`netSpending`), checking
      that Owl's own Medicare premiums are not counted twice;
    - `target_asset_mix` to the allocation;
    - no Owl equivalent: `basis_balance` (after-tax basis inside the 401(k)) and an
      inherited IRA (which is why IN-7 is out);
    - the record's fixed withdrawal order (taxable, then pre-tax beyond RMDs, then
      Roth, HSA last) is close to Owl's `withdrawalOrder = "taxable_first"`, which does
      not hold the HSA back. The adapter refuses that option: it is a mixed-integer
      solve of about 54 s (measured on the demo retiree; the adapter's message says
      20-50 s), and every simulated path repeats it. So on Owl the
      base plan is "no Roth conversions" with withdrawals optimized, which can already
      fill brackets that the income valley and bracket usage labels count as unused.
      Decide before the baseline whether to accept the slower option for the base plan
      or to re-check those labels on Owl's base plan;
    - the records are in 2026 dollars and Owl plans start in the planning date's year,
      pinned to 2026-12-06, so the records line up; a later planning year would need
      the household aged and the balances restated.
- [ ] Compute the engine side once per plan. Every Owl run is deterministic for a
      given plan, market set and planning date. (Since step 2 a run's two simulations
      take a few seconds each; the times below are for the per-path Owl simulator.)
      It took about 64 s for a single
      retiree and about 100 s for a retired couple, so 250 plans with 5 repeats would
      take roughly 22-35 hours on four cores if repeated in full (roughly 4-6.6 hours
      with the safe speed changes, 2.4-5 hours with the damping change as well;
      estimates). Store each
      plan's optimize and simulate results keyed by the plan hash and the engine
      manifest, and re-run only the wording step for repeats and tuning.
- [ ] Write a benchmark runner: load each plan as a `PlanDocument`, call
      `Analyst(build_deps(settings)).run(plan)` several times per plan, and write the
      JSONL log. For MVP1, `benchmark/mvp1/baseline.py` runs each retiree record once
      into `logs/mvp1/<name>.jsonl`, and `benchmark/mvp1/baseline_report.py` totals it.
- [ ] Fix the splits and repeats at the start: search, validation and test sets
      (proposed 150, 50, 50), several runs per plan (proposed 5).
- [ ] Write the scoring code. It reads the log records and nothing else. It computes
      every measure under [What quality means](#what-quality-means).
- **Done when:** the measurement dry run passes (every measure is computed from
      benchmark logs alone), and a baseline and its noise floor are recorded with the
      version manifest.

### 3. Tune the explanation

- [ ] Run the [improvement loop](#the-improvement-loop) on the explanation measures:
      must-say recall, number provenance, the fallback rate and consistency.
- **Done when:** number provenance and must-say recall hold at 100% on the test set
      across repeat runs, and the fallback rate and cost per run are reported against
      the stage 2 baseline.

### 4. Expert read

- [ ] Draw a stratified sample of answered runs.
- [ ] A panel of four CFP and CFA experts rates each explanation for accuracy and
      clarity against the rubric data science writes.
- [ ] Turn each case the panel faults into a new benchmark case.
- **Done when:** reported. This stage is not gated.

## Inputs needed

| Input | Owner | Needed by | Plugs in at |
| --- | --- | --- | --- |
| LLM gateway client, model ID, key with a spend limit | Platform team | Stage 0 | `ANALYST_AGENT_LLM_PROVIDER` factory, `.env` |
| Owl, and a licence check (GPL-3.0) | Public package; legal | Stage 0 | `ANALYST_AGENT_ENGINES=owl` |
| One client as an Owl case, for the contract suites | Benchmark owner | Stage 0 | `ANALYST_AGENT_CONTRACT_PLAN` |
| Engine package and its contracts | Engine team | After the prototype | `ANALYST_AGENT_ENGINES` factory |
| Weakness signatures and rules | CFP and CFA experts, with data science | Stage 0 | `ANALYST_AGENT_WEAKNESSES` factory |
| Published market sets and metric definitions (placeholders work until then) | Data science | Stage 0 | `placeholders.py` |
| First benchmark set, about 250 base plans for people in retirement, with hidden labels | Benchmark owner | Stage 2 | Benchmark runner |
| Clarity rubric | Data science | Stage 4 | Scoring |
| Must-say list and vocabulary table | Compliance | Before release | `explain/guard.py`, `explain/claims.py` |
| Panel time, four experts | Expert panel | Stage 4 | |

## What quality means

Quality is what code can verify about a run. Each measure is scored on its own and
never pooled into one number.

| Measure | What is scored | Gate in the prototype |
| --- | --- | --- |
| Valid | Both plans ran on the settings' market set and seed, and every figure in the claims traces to a run of the same request | Hard gate: every run |
| Weakness detection | Each rule's verdict on the base plan matches the label's expected weaknesses. Scored per weakness. A label must state the weakness the rule measures: the interim bridge to Social Security shares its `weakness_id` with the benchmark's BR label but measures another weakness, so it is not scored. | Reported. This scores the supplied library; its owner sets the gate. |
| Comparison | Statuses and improvements match those recomputed from the run records | Hard gate at 100% |
| Explanation | Every number matches a claim; every must-say claim is present, so every reported weakness is named with how much it changed and the remaining weaknesses are stated; clarity | Hard gate at 100% on numbers and must-say claims. Clarity is rated by the panel and reported. |
| Consistency | The share of plans whose wording passes the guard on every repeat run | Reported against the noise floor of the unchanged agent |

Three operating measures, reported and not gated:

- **Fallback rate:** how often the model's wording is blocked and the code-written
  reply is sent. A safe answer can hide a weak wording.
- **Cost:** input and output tokens per run, from the `render` record.
- **Latency:** seconds per model call, from the `render` record.

## The improvement loop

Every change is one hypothesis, tested on plans the tuning has never seen. A change is
kept only when a measure moves by more than the noise.

1. **Read the failures.** Pull the failing runs from the search set and group them by
   the guard check that failed. The `guard_decision` and `render` records give both.
2. **Change one thing.** The render prompt, one claim statement, or the effort level.
3. **Run the search set,** several runs per plan, because the wording is sampled.
4. **Compare with the baseline.** Repeat runs of the unchanged agent set the noise
   floor.
5. **Keep or drop.** Keep the change when no hard gate regresses and the measure it
   aimed at improves by more than the noise floor. Otherwise revert it.
6. **Confirm on the validation set,** then record the change, its scores and the
   version manifest.

Three rules keep the numbers honest:

- The test set is scored only at a stage exit. It is never used to choose a change.
- Wording is tuned on the supplied engines and weakness library. Of the scores taken on
  a stand-in, only the wording scores carry over: a detection score taken on the interim
  rules scores those rules, not the supplied library.
- Every score is tied to a manifest. A kept change bumps `PROMPTS_VERSION` or the
  claims code, so a score always names the exact agent that earned it.

## What can be tuned

| Lever | Where it lives | What it mostly moves |
| --- | --- | --- |
| The render prompt and the persona | `agent/prompts.py` | Clarity and the fallback rate |
| Claim statements | `explain/claims.py` | How easily the model can word each claim faithfully |
| Which claims are must-say or may-say | `explain/claims.py` | Length and completeness. A change here is a spec change for must-say claims. |
| The model's effort level | `ANALYST_AGENT_EFFORT` | Quality against cost and latency |

Fixed during tuning:

- The supplied engines, weakness library and plan schema, at a named version.
- The market set, and the rule that the caller cannot choose it.
- The comparison logic and the output guard's checks.
- The benchmark labels and the three splits.
- The model. `claude-haiku-5-5` runs the agent to start, so scores stay comparable. A
  larger model is a new baseline, not a tuning step.

## Stages

| Stage | Work | Exit | Needs |
| --- | --- | --- | --- |
| 0 Plug in | Plug in the LLM gateway and the weakness library, select Owl; pass the contract suites | `doctor --live` passes, the contract suites pass, and a live run answers on Owl and the supplied components | The supplied components; one Owl case |
| 1 Live model | Ten live runs on a few plans; fix blocked wording; measure cost | No unhandled error; fallback rate recorded; cost per run measured | A key with a spend limit |
| 2 Benchmark and scoring | Draw the retiree base plans, convert them to Owl cases, compute the engine side once per plan, write the runner and the scoring code, fix the splits | The measurement dry run passes. A baseline and its noise floor are recorded. | The first benchmark set |
| 3 Tune the explanation | The improvement loop on the explanation measures | Number provenance and must-say recall hold at 100% on the test set across repeats | Stage 2 |
| 4 Expert read | Four CFP and CFA experts rate a stratified sample | Reported, not gated. Faulted cases become benchmark cases. | Panel time; the clarity rubric |

No dates are set. Stage 0 depends on the supplied components, and stage 2 on the
first benchmark set.

### Cost of live runs

A run makes one model call, to word the claims. On the demo plan the call sends about
1,200 input tokens (the render prompt and the claims) and the visible reply is about
250 tokens; 2,000 output tokens are assumed per call to allow for thinking. On
`claude-haiku-5-5` at $0.10 per million input tokens and $0.50 per million output
tokens (first-party API rates; the gateway may charge differently), a run costs about
a tenth of a cent. Stage 1 replaces this estimate with logged token counts.

| Run | Runs | About |
| --- | --- | --- |
| Stage 1: a few plans, ten runs each, with reruns while fixing | 100 to 200 | $0.25 |
| The 250 base plans, 5 runs each | 1,250 | $1.40 |
| One tuning step: a 150-plan search set, 5 runs each | 750 | $0.85 |
| The most one run can cost: one call at the 16,000-token output cap | 1 | $0.01 |

A $25 limit on a key used only for the prototype covers stage 1, the baseline and
more than twenty tuning steps.

## Risks

| Risk | Why it matters | What guards against it |
| --- | --- | --- |
| Tuning to the test set | A score chosen on the test set no longer predicts new plans | Fixed splits. The test set is scored at stage exits only. |
| Reading noise as a gain | The wording is sampled, so one run proves little | Several runs per plan, and a measured noise floor |
| The guard hiding weak wording | The code-written reply keeps an answer safe when the model's wording fails | The fallback rate is reported beside every score |
| A phrase-list check of the wording | The guard checks status, direction and plan words against placeholder lists, not meaning | The expert read in stage 4; the judge stage of the guard later |
| Weakness rules and labels from the same source | Detection scores cannot catch a rule error the label shares | The expert read, and the library owner's own tests |
| A silent model fallback in the gateway | Scores would mix two models under one manifest | Confirm in stage 0 that the gateway reports the model that served each call |
| Owl flatters the plans | Each simulated path is re-planned with hindsight, so success is higher than a fixed schedule would reach | Since MVP1 step 2 the replay simulates instead of Owl: no hindsight, but its own rule (V0h since MVP1 step 2b) and the fixed order (B0, B0h since 2026-12-09); the supplied simulator replaces it before any figure is pitched |
| The calendar year changes the figures | Owl plans start in the year it treats as today | The planning date is pinned (2026-12-06 by default) and recorded on every log record's manifest |
| Retirees only | Four of the eleven weaknesses need wages and are never exercised; scores say nothing about people still working | Report weakness detection only for the weaknesses the set contains; widen the scope after the prototype |

## Decisions and open points

| Date | Decision |
| --- | --- |
| 2026-11-25 | The first runs use a Haiku-level model: `claude-haiku-5-5` |
| 2026-11-25 | Data science writes the clarity rubric; the expert panel rates against it |
| 2026-11-25 | The expert panel is four experts |
| 2026-12-01 | The prototype supports one run: base plan, weaknesses, optimize, simulate, compare, explain |
| 2026-12-01 | No LangSmith. The log is the record, and token counts are on the `render` record. |
| 2026-12-01 | The LLM gateway, the engine package and contracts, and the weakness signatures and rules are supplied in the internal environment |
| 2026-12-05 | For prototyping, Owl is the optimizer and the simulator. The engine package replaces it later through the same plug-in. |
| 2026-12-05 | The prototype covers people already in retirement only. A plan with wages or contributions is handed to the advisor as `out_of_scope`. |
| 2026-12-08 | MVP1 step 2: Owl stays the optimizer; the replay is the simulator, on `loop-v0` (1,000 paths) by default. A plan the replay does not cover goes to the advisor as `out_of_scope` with a note. |
| 2026-12-10 | MVP1 step 4: until the supplied weakness library arrives, six interim rules take its place on Owl (`ANALYST_AGENT_WEAKNESSES=interim`). The default stays the three stand-in rules (`stub`). Their definitions and scores are in the [spec](../agent-spec/README.md#the-interim-library). |
| 2026-12-11 | MVP1 step 5: the packet carries the need, what the optimizer solved for, each weakness's meaning and the bridge's options, and the guard checks status, direction and plan words. `benchmark/mvp1/packet_table.md` shows both code-written texts pass on the 144 records. |

Still open:

- The spend limit. Proposed: $25.
- The number of runs per plan. Proposed: 5.
- The three splits of the 250 plans. Proposed: 150 search, 50 validation, 50 test.
- The mix of retiree claims in the first set, and whether standalone retiree specs for
  RMD tax pressure, bridge to Social Security (the drawdown before Social Security,
  which no label states today) and the early retirement income gap are written for it.
- Whether the base plan on Owl keeps the record's fixed withdrawal order (slower) or
  lets Owl optimize withdrawals.
- When people still working come into scope.
- The plan schema, the engine contracts and the weakness rules, as supplied.
- Whether Owl's licence (GPL-3.0) allows its use in the internal environment.
- How far scores taken on Owl carry over once the supplied engines replace it.
- Whether the gateway can fall back to another model.
