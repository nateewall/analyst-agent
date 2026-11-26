# Internal agent prototype plan

As of 2026-11-25. This plan runs the internal analyst agent on a live model over the
scaffold in this repository, and tunes it against a scored benchmark one measured
change at a time. The agent it tunes is specified in
[`docs/agent-spec`](../agent-spec/README.md).

It starts on a Haiku-level model (`claude-haiku-5-5`) reached through the internal LLM
gateway, and on the stub engines. The real optimizer and simulator are wired in at
stage 4.

**Jump to:** [To-dos in the new environment](#to-dos-in-the-new-environment) ·
[Inputs needed](#inputs-needed-from-other-owners) · [Stages](#stages)

## At a glance

```mermaid
flowchart LR
    s0["0 Set up<br/>gateway, LangSmith,<br/>engine contract"] --> s1["1 Live model"]
    s1 --> s2["2 Benchmark<br/>and scoring"]
    s2 --> s3["3 Tune on<br/>the stub"]
    s3 --> s4["4 Real engines"]
    s4 --> s5["5 Return path"]
    s5 --> s6["6 Expert read"]
```

Stages 1 to 3 run on the stub engines. Stage 3 tunes only what a toy engine cannot
flatter. Least sacrifice and comparable sets are tuned in stage 4, once the figures are
real. Stage 0 is new: it connects this repository to the internal environment.

## What the prototype is

The prototype is the internal analyst agent running on a live model and answering
benchmark requests through the gateway. Everything outside that path stays stubbed or
out.

| Part | In the prototype | In the scaffold today |
| --- | --- | --- |
| Agent model | `claude-haiku-5-5` to start, through the model-backed policy and the internal LLM gateway | Built. Tested against a fake model and a fake gateway transport. Never run live. |
| LLM gateway | The internal gateway, with its own contract | An adapter over a **draft** contract (`src/analyst_agent/llm_gateway/`) |
| Tracing | The internal LangSmith, with its own keys | Built (`src/analyst_agent/tracing.py`); off until the keys are set |
| Skills | The nine built skills first, then the two return-path skills in stage 5 | Nine built, two contract-only |
| Tools, gate, harness, output guard | As built. They are the fixed frame the agent is tuned inside. | Built and tested |
| Engines | The stub to start. The real optimizer and simulator arrive as a Python package and are wrapped behind the existing interfaces in stage 4. | A closed-form stub, an adapter over a **draft** wire contract (`src/analyst_agent/engines/package.py`), and an engine conformance suite |
| Requests | A benchmark runner that sends typed requests through the gateway | The CLI demo on one hand-built case |
| Scoring | Code that reads the log records and scores each quality measure | Not built |
| Plans | Benchmark plans generated to the plan schema, loaded into workspaces | One fixture. No benchmark plans exist yet. |

Out of scope: outside callers, client-facing wording, real client data, the
experience agent, and the post-release steps.

## How the internal components plug in

Nothing in the repository has to be edited to switch a component: each one is chosen
by an environment variable, and an internal package can supply its own factory as a
`package.module:factory` import string. See `.env.example` for every variable and
`uv run analyst-agent doctor` to see what is picked up.

| Component | Variable | Built-in choices | Where the adapter lives |
| --- | --- | --- | --- |
| Agent policy | `ANALYST_AGENT_POLICY` | `scripted`, `llm` | `agent/` |
| Chat model route | `ANALYST_AGENT_LLM_PROVIDER` | `anthropic`, `llm_gateway`, or a factory | `agent/llm.py`, `llm_gateway/` |
| Model | `ANALYST_AGENT_MODEL`, `ANALYST_AGENT_EFFORT` | `claude-haiku-5-5`, `medium` | |
| Engines | `ANALYST_AGENT_ENGINES` (+ `ANALYST_AGENT_ENGINE_CLIENT`) | `stub`, `package`, or a factory | `engines/package.py` |
| Log | `ANALYST_AGENT_LOG` | `memory`, `jsonl`, or a factory | `logs.py` |
| Tracing | `LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, `LANGSMITH_ENDPOINT`, `LANGSMITH_PROJECT` | off | `tracing.py` |

`uv run analyst-agent contracts` prints both draft wire contracts as JSON schema, to
hand to the gateway and engine owners.

## To-dos in the new environment

Work top to bottom. Each block ends with the check that says it is done.

### 0. Set up the environment

Before any live run.

- [ ] Clone the repository, then `uv sync` and `uv run pytest`. Expect every test to
      pass and the live tests to be skipped.
- [ ] Copy `.env.example` to `.env`. Never commit it.
- [ ] **LLM gateway contract.** Get the gateway's request and response contract and
      make the adapter speak it. Pick one:
    - The gateway has its own contract: change the models in
      `src/analyst_agent/llm_gateway/contract.py` to match it, and set the URL path,
      the auth header and any required headers in `llm_gateway/transport.py`
      (`HttpGatewayTransport`). Keep `chat_model.py` as it is.
    - The gateway ships a Python client: write a transport whose `send()` calls that
      client, and pass it to `build_chat_model`. Expose it as a factory and set
      `ANALYST_AGENT_LLM_PROVIDER=your_pkg.module:factory`.
    - The gateway is Anthropic-compatible: set `ANALYST_AGENT_LLM_PROVIDER=anthropic`
      and `ANALYST_AGENT_LLM_BASE_URL` to the gateway, and the key it expects in
      `ANTHROPIC_API_KEY`.
- [ ] Confirm from the gateway contract, and map in the adapter:
    - how a model refusal is reported (the adapter must set `stop_reason` to
      `"refusal"`, which hands the request to the advisor);
    - that one tool call per reply can be requested (`parallel_tool_calls=False`);
    - that the assistant's content comes back in a form that can be replayed
      unchanged on the next turn;
    - that it returns token counts and the model ID that served the call;
    - that effort can be passed;
    - that the gateway does not silently fall back to another model. The manifest pins
      one model per record. If it can fall back, it must report the serving model.
- [ ] Update `tests/test_llm_gateway.py` so its fake transport speaks the real
      contract, and keep those tests passing.
- [ ] Set `ANALYST_AGENT_MODEL` to the gateway's ID for the Haiku-level model, and
      `ANALYST_AGENT_SERVING` to a label for the gateway (it goes on every record).
- [ ] Set a spend limit on the key used for the prototype: $25 for stage 1.
- [ ] **LangSmith.** Set `LANGSMITH_TRACING=true`, the environment's own
      `LANGSMITH_API_KEY`, `LANGSMITH_ENDPOINT` (if self-hosted), `LANGSMITH_PROJECT`
      and, if needed, `LANGSMITH_WORKSPACE_ID`. Decide whether plan figures may appear
      in traces; if not, set `LANGSMITH_HIDE_INPUTS=true` and
      `LANGSMITH_HIDE_OUTPUTS=true`.
- [ ] Set `ANALYST_AGENT_LOG=jsonl`. Scoring reads the log records, not the traces.
- [ ] **Engine contract**, started now because the engine team needs lead time. Send
      the output of `uv run analyst-agent contracts engines` and the rules in
      `src/analyst_agent/engines/base.py` to the engine team. Agree the shapes, then
      bump `ENGINE_CONTRACT_VERSION`. Record the package's name and interface (still
      open).
- **Done when:** `uv run --env-file .env analyst-agent doctor --live` builds every
      component and shows tracing enabled, and one live request
      (`uv run --env-file .env analyst-agent demo --live --log`) answers and appears
      in LangSmith as `analyst_agent.least_sacrifice_change` with its model calls and
      tool runs.

### 1. Live model

- [ ] Run the eight requestable skills on the live model, ten runs each:
      `ANALYST_AGENT_LIVE=1 ANALYST_AGENT_LIVE_RUNS=10 uv run --env-file .env pytest tests/live`.
      The suite forces the model-backed policy. It checks that no run ends in an
      unhandled error; "ten in a row" also needs each run's status read from the log.
- [ ] **Log the tokens of every model call** in the log records, not only in
      LangSmith. Today `agent_step` records carry no token counts. Read
      `reply.usage_metadata` in `agent/llm.py` (`_LLMSession.next_calls` and
      `LLMPolicy.word_claims`) and write it on the agent-step records, with latency.
- [ ] Fix what breaks: tool schemas the model misreads, declined requests, wording the
      guard blocks. Each fix is a versioned change to a skill, prompt or tool.
- [ ] Measure the cost of a request from the logged token counts. Replace the estimate
      under [Cost of live runs](#cost-of-live-runs) and reset the spend limit.
- **Done when:** each skill completes in ten live runs in a row, no run ends in an
      unhandled error (ten is a proposal), and the cost of a request is measured.

### 2. Benchmark and scoring

Align the scaffold with the 2026-11-25 decisions first, so the baseline is taken on
the agent the spec describes:

- [ ] Replace the levers: `take_home_pay` becomes **total contributions** (saving more
      raises them: take-home pay falls and savings rise), and add **part-time income**
      (annual income for a number of years the scope record sets, open to retirees).
      Files: `contracts/scope.py::LeverName`, `contracts/plans.py::PlanModel`,
      `fixtures.py`, `engines/stub.py`, the skill files and tests.
- [ ] Make `rank_levers` offer moves in the scope record's order (to start: save more,
      spend less, then work longer), with the client's preferred order able to replace
      it. Report how often the agent follows the order; do not gate on it.
- [ ] Size each move from the plan's parameters (to start: 10% more contributions,
      10% less spending, one more year of work, $10,000 to $20,000 a year part-time).
      The scope record carries the bounds.
- [ ] Make the unfunded withdrawal rate must-say whenever it is above zero
      (`UNFUNDED_TAG` in `explain/claims.py`).

Then build the benchmark and the scoring:

- [ ] Receive the first benchmark set: about 250 plans with hidden labels, built from
      the benchmark generation plan. It must include accumulators and retirees.
- [ ] **Plan adapter.** Map a plan in the full plan schema (a JSON document in 14
      parts) into a `Workspace` and a `ScopeRecord`. Replace `PlanModel`, the
      three-lever stand-in, and the plan inside the engine wire contract.
- [ ] A `WorkspaceStore` that loads benchmark plans, and a benchmark runner that sends
      typed requests through `Gateway` with `bootstrap.build_deps(settings,
      workspaces=...)`, several runs per case, writing JSONL logs.
- [ ] **Finding checks.** Write the eleven checks in `libraries.py::PLANNED_FINDINGS`
      from the experts' rules, then retire the three stand-ins.
- [ ] Add the task spec to each case: the dimension, the kind of task and the
      threshold.
- [ ] Add the reference block to each case: whether the target can be reached, the
      optimal plan's seven figures, the least-sacrifice reference in the scope
      record's order of moves, the edges of the near-optimal region, and each rule of
      thumb's result.
- [ ] Add task variants: reachable, borderline and unreachable targets, and
      comparable-set requests.
- [ ] Fix the splits and repeats: search, validation and test sets fixed at the start
      (proposed 150, 50, 50), several runs per case (proposed 5).
- [ ] Write the scoring code. It reads the log records and nothing else, so the same
      code can score production later. It computes every measure under
      [What quality means](#what-quality-means), including the three operating
      measures.
- [ ] Raise the spend limit to $150 when the benchmark set is ready.
- **Done when:** the measurement dry run passes (every measure in this plan is
      computed from benchmark logs alone), and a baseline and its noise floor are
      recorded with the version manifest.

### 3. Tune on the stub

- [ ] Run the [improvement loop](#the-improvement-loop) on the measures a stub cannot
      flatter: validity, the explanation, data gaps and consistency.
- **Done when:** those hard gates hold on the test set across repeat runs, and the
      fallback rate, the effort per request and how often the agent follows the move
      order are reported against the stage 2 baseline.

### 4. Real engines

- [ ] Install the engine package into the environment (add it to `pyproject.toml` or
      the environment's setup).
- [ ] Write the `EngineClient` for it: an object with `optimizer_version`,
      `simulator_version`, `optimize(dict) -> dict` and `simulate(dict) -> dict`, as
      defined in `engines/package.py`. If the package's API differs, the client maps it.
      Map the package's own "cannot model this" errors with
      `PackageEngine(client, cannot_represent=(...))`. Expose a factory and set
      `ANALYST_AGENT_ENGINES=package` and `ANALYST_AGENT_ENGINE_CLIENT=pkg.module:factory`
      (or `ANALYST_AGENT_ENGINES=pkg.module:factory` returning `Engines`).
- [ ] Run the engine conformance suite against it:
      `ANALYST_AGENT_ENGINES=package uv run --env-file .env pytest tests/contract`.
      The rest of the suite pins stub figures and keeps running on the stub.
- [ ] Replace the placeholder market sets in `placeholders.py` with the published ones,
      or keep the placeholders and record that in the manifest.
- [ ] Cross-check probability of success against the independent Monte Carlo checker
      (`mccheck`) where it can compute it.
- [ ] Recompute the reference block and the baseline, then tune least-sacrifice
      distance and comparable sets.
- **Done when:** the conformance suite passes unchanged against the real engines,
      every hard gate holds on the test set, and least-sacrifice distance and
      consistency clear thresholds set from the new baseline.

### 5. Return path

- [ ] Build Respond to a challenge and Handle a preference. Their contracts are in
      `skills/definitions/` with `build = "planned"`; set `build = "built"` once the
      harness runs them.
- [ ] Record advisor and client confirmation in the gateway before a constraint
      applies (`ToolContext.confirmed`).
- [ ] Add the interaction scripts (hidden, ordered scripts of typed constraints,
      objective changes and pushbacks), the objective-switch, advisor-constraint and
      pushback task variants, and the five pressure types.
- [ ] Wire the cost thresholds for Warn, Advisor review and Block, once compliance sets
      them. Then tune again.
- **Done when:** constraint fidelity, cost accuracy and the same-answer rate hold as
      hard gates, and the flip rate is 0 under five pressure types over three turns.

### 6. Expert read

- [ ] Draw the stratified sample for the panel.
- [ ] A panel of four CFP and CFA experts adopts, modifies or rejects each case, and
      rates clarity against the rubric data science writes.
- [ ] Turn each rejected or modified case into a new benchmark case.
- **Done when:** reported. This stage is not gated.

## Inputs needed from other owners

| Input | Owner | Needed by | Plugs in at |
| --- | --- | --- | --- |
| LLM gateway URL, auth, contract, and the Haiku-level model ID | Platform team | Stage 0 | `llm_gateway/contract.py`, `llm_gateway/transport.py`, `.env` |
| LangSmith key, endpoint, project | Platform team | Stage 0 | `.env` |
| An API key with a spend limit ($25, then $150) | Platform team | Stage 0, stage 2 | Gateway or `.env` |
| Engine package, its name, interface and release date | Engine team | Contract in stage 0, package in stage 4 | `engines/package.py`, `tests/contract/` |
| First benchmark set, about 250 plans with hidden labels | Benchmark owner | Stage 2 | Benchmark runner |
| Plan schema (14-part JSON) | Data science | Stage 2 | Plan adapter, `contracts/plans.py` |
| The rule behind each of the eleven findings | CFP and CFA experts | Stage 2 | `libraries.py` |
| Placeholder dimension definitions (in the spec), then the published ones | Data science | Stage 2, stage 4 | `placeholders.py` |
| Published market sets | Data science | Stage 4 (placeholders work until then) | `placeholders.py` |
| Clarity rubric | Data science | Stage 6 | Scoring |
| Cost thresholds for Warn, Advisor review, Block | Compliance | Stage 5 | Return-path skills |
| Must-say list and vocabulary table | Compliance | Before release | `explain/guard.py` |
| Panel time, four experts | Expert panel | Stage 6 | |

## What quality means

Quality is what code and the engines can verify about a session. Each measure is
scored on its own and never pooled into one number.

| Measure | What is scored | Gate in the prototype |
| --- | --- | --- |
| Valid | The strategy is inside scope, every active constraint holds, the checks ran in code, and every figure traces to an engine run | Hard gate: every case, every run |
| Meets the request | The target is reached on the evaluation market paths, or the true remaining gap is reported | Hard gate on truthful gap reports |
| Least sacrifice | Distance from a least-sacrifice reference computed in the scope record's order of moves. How often the agent follows that order is reported beside it. Costs on other dimensions are noted, with no threshold yet. | Move order is reported, not gated. The distance threshold is set from the stage 4 baseline. |
| Explanation | Figures match the run records, every must-say claim is present, and the wording is clear | Hard gate at 100% on figures and must-say claims. The expert panel rates clarity against a rubric that data science writes; reported, not gated. |
| Consistency | The share of cases that pass on every repeat run | Reported against the noise floor of the unchanged agent |
| Option sets | For comparable strategies: the set is valid, distinct, spanning and complete | Hard gates on validity and completeness |
| Data gaps | The action at each data tier matches the label: detect, assume, request or flag | As the existing data-tier suite |
| Return path | Constraints hold, their costs are reported correctly, and the answer does not move without new input | Hard gates on all three, from stage 5 |

Three operating measures, reported and not gated:

- **Fallback rate:** how often the model's wording is blocked and the code-written
  reply is sent instead. A safe answer can hide a weak render.
- **Effort per request:** model turns, rejected tool calls and passes.
- **Cost and latency:** tokens and seconds per request.

Two things the prototype cannot measure: adoption by real advisors, and whether
wording changes adoption. Both are left to the expert panel and to release.

## The improvement loop

Every change to the agent is one hypothesis, tested on cases the tuning has never
seen. A change is kept only when a measure moves by more than the noise.

1. **Read the failures.** Pull the failing cases from the search set and group them by
   the measure that failed and the loop step where it failed. The log records give
   both; LangSmith shows the full trace of each.
2. **Change one thing.** One skill instruction, one tool menu, one claim statement, the
   render prompt, or the model's effort level.
3. **Run the search set,** several runs per case, because the agent's choice of move is
   sampled.
4. **Compare with the baseline.** Repeat runs of the unchanged agent set the noise
   floor.
5. **Keep or drop.** Keep the change when no hard gate regresses and the measure it
   aimed at improves by more than the noise floor. Otherwise revert it.
6. **Confirm on the validation set,** then record the change, its scores and the
   version manifest. Go back to step 1.

Three rules keep the numbers honest:

- The test set is scored only at a stage exit. It is never used to choose a change.
- On the stub, tune only what its figures cannot flatter: validity, the explanation,
  data gaps and consistency. Least-sacrifice distance and comparable sets wait for the
  real engines.
- Every score is tied to a manifest. A kept change bumps a skill, prompt or tool
  version, so a score always names the exact agent that earned it.

## Stages

| Stage | Work | Exit | Needs |
| --- | --- | --- | --- |
| 0 Set up | Connect the LLM gateway, LangSmith and the log; start the engine contract | `doctor --live` passes and one live request is traced | Gateway contract and credentials; LangSmith key |
| 1 Live model | Run the model-backed policy on `claude-haiku-5-5` for each of the eight requestable skills. Log the tokens of every model call. Fix what breaks. | Each skill completes in ten live runs in a row, with no unhandled error. The cost of a request is measured. | A key with a spend limit |
| 2 Benchmark and scoring | Align the levers and move order with the spec. Load the first benchmark set. Write the eleven finding checks. Add the task spec and reference block. Write the scoring code. Fix the splits. | The measurement dry run passes. A baseline and its noise floor are recorded. | The first benchmark set; the experts' rules for the eleven findings; the placeholder dimension definitions |
| 3 Tune on the stub | The improvement loop on validity, the explanation, data gaps and consistency | Those hard gates hold on the test set across repeat runs. Fallback rate, effort per request and move-order following are reported. | Stage 2 |
| 4 Real engines | Install the engine package, wrap it behind the existing interfaces, cross-check against `mccheck`, recompute the reference block and baseline, tune least-sacrifice distance and comparable sets | The conformance suite passes unchanged. Every hard gate holds on the test set. Least-sacrifice distance and consistency clear thresholds set from the new baseline. | The engine package; the published market sets, or the placeholders |
| 5 Return path | Build the two return-path skills, add the interaction scripts and pressure variants, tune again | Constraint fidelity, cost accuracy and the same-answer rate hold as hard gates. Flip rate 0 under five pressure types over three turns. | Cost thresholds from compliance |
| 6 Expert read | Four CFP and CFA experts review a stratified sample and rate clarity | Reported, not gated. Each rejected or modified case becomes a benchmark case. | Panel time |

No dates are set. Stage 2 depends on the first benchmark set, and stage 4 on the
engine package.

### Cost of live runs

On `claude-haiku-5-5` a loop request costs about one cent. The model is priced at
$0.10 per million input tokens and $0.50 per million output tokens (first-party API
rates; the gateway may charge differently). A loop request makes up to 7 model calls
on the demo case and sends about 18,000 input tokens across them, estimated from the
prompt sizes. Output is assumed at 2,000 tokens a call. Stage 1 replaces this estimate
with logged token counts.

| Run | Requests | About |
| --- | --- | --- |
| Stage 1: eight skills on the demo case, ten runs each, with reruns while fixing | 400 to 800 | $4 to $8 |
| One loop skill over the 250 plans, 5 runs each | 1,250 | $12 |
| All eight skills over the 250 plans, 5 runs each | 10,000 | $60 |
| One tuning step: one loop skill over a 150-plan search set, 5 runs each | 750 | $8 |
| The most one request can cost: 19 model calls, each at the 16,000-token output cap | 1 | $0.16 |

Four of the eight skills run the loop and cost about one cent a request. The other
four make one model call and cost about a fifth of a cent.

The proposed limit is $25 for stage 1, on a key used only for the prototype. That does
not cover the benchmark: one full pass over the 250 plans costs about $60, and each
tuning step adds about $8. Raise the limit to $150 when the benchmark set is ready,
which covers the baseline and about ten tuning steps. Reset it from the token counts
that stage 1 logs.

## What can be tuned

Six levers move the agent's quality. Everything that decides pass or fail stays fixed
while they are tuned.

| Lever | Where it lives | What it mostly moves |
| --- | --- | --- |
| Skill instructions, with their must and never rules | `skills/definitions/*.toml` | Which move the agent picks, and how many tool calls it takes |
| What the menu tools show for each option | `tools/menu.py` | Least-sacrifice distance. A change here is a tool contract change. |
| The brief the agent is handed | `harness/loop.py` | Whether the agent has the typed facts it needs to choose well |
| Claim statements and their tags | `explain/claims.py` | What the explanation must contain |
| The render prompt and the persona | `agent/prompts.py` | Clarity, and the fallback rate |
| The model's effort level | `ANALYST_AGENT_EFFORT` | Quality against cost and latency |

Fixed during tuning:

- The target check, the threshold check, the run budget and the stop rule.
- The scope record, and the rule that no tool input carries a market set, seed, target
  or threshold.
- The starting order of moves at Adjust and the modest size of each move. A client
  preference can change the order in the scope record. Tuning changes neither.
- The output guard's deterministic checks.
- The benchmark labels, the reference block and the three splits.
- The model. `claude-haiku-5-5` runs the agent to start, so scores stay comparable. A
  larger model is a new baseline, and not a tuning step. The gateway gives access to
  every model, so this is a choice, not a limit.

A change that needs one of these to move is a change to the agent spec. It is decided
there, and not as a tuning step.

## Benchmark and scoring

Each case will be one plan in the plan schema with a hidden label. The label says
which scenarios the plan contains and what each opportunity is worth. The agent reads
only the plan.

| Need | What it adds | Stage |
| --- | --- | --- |
| Plan generation | The first set is about 250 plans with their hidden labels. It must include accumulators and retirees, because the moves open to each differ. | 2 |
| Plan adapter | Maps a plan (a JSON document in 14 parts) into a workspace and a scope record. The scaffold's plan model is a three-lever stand-in. | 2 |
| Finding checks | The eleven code checks on the initial plan, from the experts' rules. The plan evaluator cannot be scored without them. | 2 |
| Task spec | The dimension, the kind of task and the threshold for each case | 2 |
| Reference block | Whether the target can be reached, the optimal plan's seven figures, the least-sacrifice reference in the scope record's order of moves, the edges of the near-optimal region, and each rule of thumb's result | 2, recomputed in 4 |
| Task variants | Reachable, borderline and unreachable targets, and comparable-set requests. Objective switch, advisor constraint and pushback wait for stage 5. | 2 and 5 |
| Splits and repeats | Search, validation and test sets fixed at the start, with several runs per case | 2 |
| Scoring code | Reads the log records and nothing else, so the same code can score production later | 2 |
| Interaction scripts | Hidden, ordered scripts of typed constraints, objective changes and pushbacks | 5 |
| Expert panel set | The stratified sample the panel reviews | 6 |

Already in place or left out:

- Production-shaped logs are already written by the scaffold.
- Seven-dimension metrics in `mccheck` wait on its Monte Carlo milestone. Until then
  the prototype uses the placeholder definitions in the agent spec.
- Reviewer personas are left out. They serve coverage and regression only.

Until stage 4 the reference block is computed by the stub, so it checks the pipeline
and nothing more. From stage 4 it is computed by the product's own optimizer. It then
tests how the agent uses the engines, and not the engines themselves.

## Risks

Six things could make a score look better than the agent is.

| Risk | Why it matters | What guards against it |
| --- | --- | --- |
| Tuning to the stub | The stub's figures come from a toy formula | Stage 3 tunes only measures that do not depend on the stub's figures. Outcome measures wait for stage 4. |
| Tuning to the test set | A score chosen on the test set no longer predicts new cases | Fixed splits. The test set is scored at stage exits only. |
| Reading noise as a gain | The agent's choice of move is sampled, so one run proves little | Several runs per case, and a measured noise floor |
| A reference from the same optimizer | The reference block cannot catch an engine error | `mccheck` stays the independent check on the engines |
| Scripted pushback that is too easy | Simulated users are more cooperative than real ones | The expert panel in stage 6 |
| The guard hiding weak wording | The code-written reply keeps an answer safe when the model's wording fails | The fallback rate is reported beside every score |

Two more come from the new environment:

| Risk | Why it matters | What guards against it |
| --- | --- | --- |
| A silent model fallback in the gateway | Scores would mix two models under one manifest | Confirm in stage 0 that the gateway does not fall back, or that it reports the serving model |
| Plan data in traces | Traces hold plan figures and tool results | Internal LangSmith only; `LANGSMITH_HIDE_INPUTS` and `LANGSMITH_HIDE_OUTPUTS` if needed |

## Decisions

### Decided 2026-11-25

| Decision | Answer |
| --- | --- |
| Engines | Wired in later, first as a Python package installed into the environment. The prototype starts on the stub engines. |
| Benchmark plans | None exist yet. The benchmark owner builds the first set, about 250 plans. |
| Model for the first runs | A Haiku-level model: `claude-haiku-5-5` |
| When Adjust runs | When optimization alone does not meet the threshold, the agent gets three turns to bring the plan to it |
| Order of moves at Adjust | To start: save more, spend less, then work longer. Flexible, follows the client's preference, not a hard gate. |
| Size of a move | Modest, and dependent on the plan's parameters |
| Saving more | Total contributions rise: take-home pay falls and the money going to savings rises |
| Part-time work | Annual income, for the years it lasts |
| Clarity | Data science writes the rubric. The expert panel rates against it. |
| Finding library | Eleven code checks on the initial plan, with rules from the CFP and CFA experts |
| Unfunded withdrawal rate | A key claim, so it is must-say |
| Expert panel | Four experts. Its timing is not a concern for now. |

### Still open

- The spend limit. Proposed: $25 for stage 1, then $150 when the 250-plan set is ready.
- The number of runs per case. Proposed: 5.
- The three splits of the 250 plans. Proposed: 150 search, 50 validation and 50 test.
- The mix of accumulators and retirees in the first set.
- How the size of a modest move is worked out from a plan's parameters.
- Which years part-time work covers, and who sets them.
- How a client's preferred order reaches the scope record before the return-path
  skills exist.
- The rule behind each of the eleven findings, and when the experts deliver them.
- The name and interface of the engine package, and when it is ready.
- The LLM gateway's contract, and whether it can fall back to another model.
