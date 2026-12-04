# analyst-agent

A LangGraph scaffold for the internal analyst agent.

- [`docs/agent-spec`](docs/agent-spec/README.md): the spec the scaffold is built from.
- [`docs/prototype-plan`](docs/prototype-plan/README.md): the plan to run and tune it on
  a live model, with the [to-dos for the internal environment](docs/prototype-plan/README.md#to-dos-in-the-new-environment).
- [`docs/counterfactual-tools`](docs/counterfactual-tools/README.md): Build Playbook
  Part 9, the counterfactual analysis tools and their experimentation plan. A scaffold
  of its core tier is in [`counterfactual/`](counterfactual/README.md).

The agent is a stateless model that follows team-written skills over typed tools. The
engines do the math, code makes every pass-or-fail decision, and the agent's wording is
rendered from a locked list of engine-verified claims.

This is a scaffold. It runs end to end over **stub engines** and an in-memory
workspace, so the harness, the tool contracts and the guard can be built and tested
before the real engines are connected. The internal LLM gateway, the internal engine
package and LangSmith tracing each plug in from the environment, with no edits to the
code: see [Plugging in internal components](#plugging-in-internal-components).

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

The demo runs the spec's example with no API key: a job loss at 58 leaves the plan at
61% against an 85% target, pass 1 re-optimizes to 74%, the agent tests retiring 12
months later, pass 2 reaches 86%, the check passes and the loop stops.

Other things to try:

```bash
uv run analyst-agent demo --skill comparable_strategies
```

```bash
uv run analyst-agent demo --skill preset_what_ifs --inputs '{"scenario_id": "high_inflation"}'
```

```bash
uv run analyst-agent skills
```

## How a request flows

```mermaid
flowchart LR
    caller([caller]) --> gateway
    gateway --> frame
    subgraph graph [LangGraph loop]
        frame["1 Frame · agent"] --> optimize["2 Optimize · engine"]
        optimize --> simulate["3 Simulate · engine"]
        simulate --> check{"4 Check · code"}
        check -- not met, budget left --> adjust["5 Adjust · agent"]
        adjust -- one typed edit --> optimize
        check -- stop --> report["6 Report · agent"]
        adjust -- no allowed move --> report
        frame -- read-only skill --> report
        report --> guard{"output guard · code"}
        guard --> respond
    end
    respond --> advisor([advisor])
```

The harness starts every pass, attaches the market set and seed, and runs the check
after every simulation. The agent acts at Frame, Adjust and Report, and never at the
check. `frame`, `optimize`, `simulate` and `adjust` can also leave straight to
`respond` with a typed ask, a hand-off to the advisor, or a refusal.

## Layout

| Path | What it holds |
| --- | --- |
| `src/analyst_agent/contracts/` | Typed records: request and response envelopes, scope record, plan versions, the five typed edits, run records, findings, claims |
| `src/analyst_agent/gateway.py` | Profile assignment, entitlement, workspace binding, budget, uniform refusals |
| `src/analyst_agent/harness/` | The LangGraph loop (`loop.py`), the target and threshold checks and the stop rule (`checks.py`), request state |
| `src/analyst_agent/tools/` | The eleven typed tools and the gate every call passes through |
| `src/analyst_agent/skills/` | The skill contract, typed skill inputs, and one TOML file per skill in `definitions/` |
| `src/analyst_agent/agent/` | The agent's two powers behind one interface: `ScriptedPolicy` (no model) and `LLMPolicy` (chat model), plus the prompts |
| `src/analyst_agent/explain/` | The claims contract, the output guard and the code-written fallback reply |
| `src/analyst_agent/engines/` | Engine contract (`base.py`), the closed-form stub, and the adapter for the internal engine package (`package.py`) |
| `src/analyst_agent/llm_gateway/` | Adapter for the internal LLM gateway: a draft wire contract, a transport, and a LangChain chat model over them |
| `src/analyst_agent/config.py`, `bootstrap.py`, `plugins.py` | Settings from the environment, and the one place every plug-in is resolved |
| `src/analyst_agent/tracing.py` | LangSmith run names, tags and manifest metadata, and a span per tool call |
| `src/analyst_agent/workspace.py` | The session workspace: three plans as immutable versions, run records |
| `src/analyst_agent/logs.py` | Append-only log records, each with the version manifest |
| `src/analyst_agent/placeholders.py` | Prototype placeholders: market sets, the seven dimensions, key and protected assumptions |
| `src/analyst_agent/libraries.py` | Placeholder finding, data-gap and rule-of-thumb libraries |
| `src/analyst_agent/fixtures.py` | The job-loss-at-58 example used by the demo and the tests |
| `src/analyst_agent/graph.py`, `langgraph.json` | The graph LangGraph Studio loads |
| `tests/contract/` | Engine conformance suite: runs against whichever engines are configured |
| `tests/live/` | Live smoke tests against the configured model; skipped unless `ANALYST_AGENT_LIVE=1` |
| `counterfactual/` | Core tier of the counterfactual tools: scenario library, shock bank, run records, the counterfactual card and the regret matrix, over toy engines. Separate from the agent package |
| `benchmark/` | The `retirement-scenario-synth` skill and the 78 synthetic benchmark range specs it produces for the mccheck checker |

## Where each rule is enforced

The spec's limits are enforced by what each actor can reach, not by the prompt.

| Rule | Enforced in | Tested in |
| --- | --- | --- |
| The agent cannot pass a market set, seed, target or threshold | Closed input models: no tool input has those fields (`contracts/common.py`) | `test_tools.py` |
| Each skill sees only its own tools | `tools/gate.py`, from the skill's `tools` list | `test_tools.py`, `test_llm_policy.py` |
| The agent cannot start, skip or edit a pass | `optimize_plan` and `simulate_strategy` are harness-only; the check is a graph node, not a tool | `test_tools.py`, `test_graph.py` |
| An edit outside the scope record is rejected | `tools/versions.py::apply_edit` | `test_tools.py` |
| The agent cannot confirm its own constraint | `edit_model` requires a gateway-recorded confirmation | `test_tools.py` |
| Same market set and seed for every pass | `harness/loop.py::_gate` reads them from the scope record | `test_loop.py` |
| Run budget: at most three Adjust turns in Phase 1 | `harness/checks.py::stop_rule` | `test_loop.py` |
| Comparable: within 5 basis points of the optimal on simulated robustness, and better than the current plan | `harness/checks.py::threshold_check` | `test_loop.py` |
| Every figure comes from a run record | `explain/claims.py`, checked by `explain/guard.py` | `test_explain.py`, `test_tools.py` |
| Must-say claims are present; blocked wording is replaced | `explain/guard.py`, `harness/loop.py::guard` | `test_explain.py`, `test_llm_policy.py` |
| Caller free text is data, never an instruction | `harness/loop.py::adjust` drops `note` from the brief; the guard blocks relayed wording | `test_gateway.py`, `test_explain.py` |
| Outside callers get a uniform refusal with no reason code | `gateway.py` | `test_gateway.py` |
| The version manifest is on every record | `logs.py`, `manifest.py` | `test_loop.py` |

## Plugging in internal components

Every component is chosen by an environment variable, and has a default that needs no
key. An internal package can supply any component as a `package.module:factory`
import string; the factory is called with the `Settings` and returns the component.

| Component | Variable | Built-in choices | Contract |
| --- | --- | --- | --- |
| Agent policy | `ANALYST_AGENT_POLICY` | `scripted` (default), `llm` | `AgentPolicy` in `agent/policy.py` |
| Chat model route | `ANALYST_AGENT_LLM_PROVIDER` | `anthropic` (default), `llm_gateway`, or a factory returning a LangChain `BaseChatModel` | Docstring of `llm_gateway/contract.py` |
| Model | `ANALYST_AGENT_MODEL`, `ANALYST_AGENT_EFFORT` | `claude-haiku-5-5`, `medium` | |
| Engines | `ANALYST_AGENT_ENGINES`, `ANALYST_AGENT_ENGINE_CLIENT` | `stub` (default), `package`, or a factory returning `Engines` | `engines/base.py`, `engines/package.py` |
| Log | `ANALYST_AGENT_LOG`, `ANALYST_AGENT_LOG_PATH` | `memory` (default), `jsonl`, or a factory returning a `LogSink` | `LogSink` in `logs.py` |
| Tracing | `LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, `LANGSMITH_ENDPOINT`, `LANGSMITH_PROJECT` | off | `tracing.py` |

```bash
cp .env.example .env
```

Fill in what the environment provides, then check what is picked up:

```bash
uv run --env-file .env analyst-agent doctor --live
```

Print the draft wire contracts for the LLM gateway and the engine package as JSON
schema, to agree them with their owners:

```bash
uv run analyst-agent contracts
```

### LLM gateway

`ANALYST_AGENT_LLM_PROVIDER=llm_gateway` routes every model call through
`src/analyst_agent/llm_gateway/`. The adapter converts LangChain messages and tool
schemas into a `GatewayRequest`, sends it with a `GatewayTransport`, and turns the
`GatewayResponse` back into an `AIMessage`. The contract is a **draft**: replace the
models in `contract.py` with the gateway's own, and set the path and auth in
`transport.py`. If the gateway ships a client library, wrap it in a transport. If the
gateway speaks the Anthropic API, use `ANALYST_AGENT_LLM_PROVIDER=anthropic` with
`ANALYST_AGENT_LLM_BASE_URL` instead.

The model only ever proposes tool calls. They run through the same gate as the
scripted policy, so the allowlist, the schemas and the scope checks apply whatever it
asks for. If it declines a request (`stop_reason == "refusal"`), the harness hands off
to the advisor. If its wording fails the guard, the reader gets the code-written reply
instead. The prototype starts on `claude-haiku-5-5`.

```bash
uv run --env-file .env analyst-agent demo --live --log
```

This path is covered by tests against a fake chat model and a fake gateway transport.
It has not been run against a live model.

### Engines

`ANALYST_AGENT_ENGINES=package` wraps the internal engine package with
`engines/package.py::PackageEngine`. Point `ANALYST_AGENT_ENGINE_CLIENT` at a factory
that returns an `EngineClient`: an object with `optimizer_version`,
`simulator_version`, `optimize(dict) -> dict` and `simulate(dict) -> dict` over the
draft `OptimizeRequest` and `SimulateRequest`. The harness always supplies the market
set and seed, and sends the optimizer's result with every optimized strategy.

Check any engines against the contract with the conformance suite, which names no
figures:

```bash
ANALYST_AGENT_ENGINES=package uv run --env-file .env pytest tests/contract
```

The rest of the test suite pins the stub's figures and keeps running on the stub.

### LangSmith

LangGraph and LangChain trace themselves once `LANGSMITH_TRACING=true` and the
environment's own `LANGSMITH_API_KEY` (and `LANGSMITH_ENDPOINT`, for a self-hosted
LangSmith) are set. Each request is one trace named `analyst_agent.<skill>`, tagged
with the skill, profile, model and engine, with the request ID and version manifest as
metadata. Every graph node, model call and typed tool call appears inside it. Set
`LANGSMITH_HIDE_INPUTS` and `LANGSMITH_HIDE_OUTPUTS` if plan figures must stay out of
traces.

## LangGraph Studio

```bash
uv run --group studio langgraph dev
```

Studio loads `analyst_agent.graph:graph`, which runs over the demo workspace with
every other component taken from the environment. The graph input is a request
envelope, as the gateway would hand it over, so the gateway is bypassed. Print one to
paste in:

```bash
uv run analyst-agent envelope --skill least_sacrifice_change
```

Set `ANALYST_AGENT_POLICY=llm` to drive the Studio graph with the chat model.

## Replacing the stubs

| Stub | Replace with | Interface |
| --- | --- | --- |
| `engines/stub.py` | The real optimizer and simulator, as an internal package | `Optimizer`, `Simulator` in `engines/base.py`; `EngineClient` in `engines/package.py` |
| `llm_gateway/contract.py` | The internal LLM gateway's contract | `GatewayRequest`, `GatewayResponse`, `GatewayTransport` |
| `InMemoryWorkspaceStore` | A store with expiry and saved versions, and one that loads benchmark plans | `WorkspaceStore` in `workspace.py` |
| `MemoryLog` | The production log | `LogSink` in `logs.py` (`JsonlLog` is included) |
| `gateway.Token` | Real token verification | `Gateway.handle` |
| `placeholders.py`, `libraries.py` | Published market sets, dimension definitions, assumption split, finding and rule libraries | Same module-level names |
| `PlanModel` | The full plan schema (a JSON document in 14 parts) | `contracts/plans.py` |

Build the harness with `bootstrap.build_deps(settings, workspaces=...)`, or by hand
with `Deps(workspaces=..., engines=..., policy=..., log=...)`, and pass it to `Gateway`
or `build_graph`.

## Status against the spec

Built: the request and response envelopes, all eleven tool contracts, the six-step
loop, both checks, the run budget and stop rule, the claims contract, the deterministic
half of the output guard, the gateway's internal profile, nine log record kinds, nine
of the eleven skills, and the plug-in points for the LLM gateway, the engine package,
the log and LangSmith.

The scaffold predates the 2026-11-25 decisions on levers, move order and move size.
The gaps are listed at the end of the [agent spec](docs/agent-spec/README.md#where-the-scaffold-differs-from-this-spec).

Not built yet:

- **Return-path skills.** `respond_to_a_challenge` and `handle_a_preference` have
  contract files and are refused with `skill_not_built` (build order step 7).
- **External profile.** Outside callers are refused uniformly. It comes after Phase 1.
- **The guard's judge stage**, the vocabulary table and the must-say list from
  compliance. The lists in `explain/guard.py` are placeholders.
- **The eleven finding checks.** Three stand-ins run until the experts' rules arrive.
- **Token counts on the log records.** LangSmith records them; the log does not yet.
- **Benchmark scoring**, the held-out evaluation run, and the seven log record kinds
  written outside a request (they are named in `logs.py`).
- **Workspace expiry**, and the advisor's save and discard actions beyond
  `Workspace.save`.

## Choices this scaffold makes

These go beyond what the spec states. Each is easy to change.

- **`rank_levers` takes a plan version only.** The spec's tool table lists "plan
  version and target", but its rules say the agent cannot pass a target. The tool reads
  the target from the scope record.
- **Frame runs its two skills as fixed steps**, with no model call. The data-gap report
  and the plan evaluator return what the libraries return, so there is no choice for
  the model to make there. The calls still go through the gate under each skill's
  allowlist.
- **Reason codes are an enum**, because tools take no free text.
- **A cost on another dimension is must-say** when that dimension is worse than under
  the current plan (`OTHER_DIMENSION_COST_TAG` in `explain/claims.py`). The unfunded
  withdrawal rate is still may-say (`UNFUNDED_TAG`). The spec made it must-say on
  2026-11-25; changing the tag is a stage 2 to-do in the prototype plan.
- **Blocked wording is replaced by the must-say claims as code wrote them.** The spec
  says "the standard honest reply"; change `explain/render.py` if the persona work
  defines it differently.
- **Loop skills carry extra contract fields** (`check`, `stop_on_met`, `edit_base`,
  `edit_source`, `edit_reason`, `report_versions`) so the harness can run any loop
  skill from its file.
- **The harness creates the optimal version.** Every other version comes through
  `edit_model`.
- **Server-side model fallbacks are off.** The manifest pins one model per record, and
  a silent fallback to another model would break that. A refusal from the model is
  handed to the advisor instead. The LLM gateway must not fall back silently either.
- **The simulator receives the optimizer's result.** `Simulator.run` takes the
  `OptimizeResult` for an optimized strategy, because its yearly cashflows are the
  strategy. The stub ignores it.
- **Sacrifice weights per lever step** (`LeverBound.sacrifice_per_step`) are
  placeholders so levers in different units can be ranked.
