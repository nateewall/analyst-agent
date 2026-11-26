# analyst-agent

A LangGraph scaffold for the analyst agent described in
[Build Playbook Part 8: Analyst agent spec](https://claude.ai/artifact/CHaVGqGn9TmbTin6AYZLxF).

The agent is a stateless model that follows team-written skills over typed tools. The
engines do the math, code makes every pass-or-fail decision, and the agent's wording is
rendered from a locked list of engine-verified claims.

This is a scaffold. It runs end to end over **stub engines** and an in-memory
workspace, so the harness, the tool contracts and the guard can be built and tested
before the real engines are connected.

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
| `src/analyst_agent/engines/` | Engine interfaces and the closed-form stub |
| `src/analyst_agent/workspace.py` | The session workspace: three plans as immutable versions, run records |
| `src/analyst_agent/logs.py` | Append-only log records, each with the version manifest |
| `src/analyst_agent/placeholders.py` | Prototype placeholders: market sets, the seven dimensions, key and protected assumptions |
| `src/analyst_agent/libraries.py` | Placeholder finding, data-gap and rule-of-thumb libraries |
| `src/analyst_agent/fixtures.py` | The job-loss-at-58 example used by the demo and the tests |
| `src/analyst_agent/graph.py`, `langgraph.json` | The graph LangGraph Studio loads |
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

## Running with a model

The model-backed policy uses `langchain-anthropic`. One model is shared by both
profiles; the default is `claude-opus-5-5`.

```bash
cp .env.example .env
```

Add `ANTHROPIC_API_KEY` to `.env`, then:

```bash
uv run --env-file .env analyst-agent demo --live --log
```

The model only proposes tool calls. They run through the same gate as the scripted
policy, so the allowlist, the schemas and the scope checks apply whatever it asks for.
If it declines a request, the harness hands off to the advisor. If its wording fails
the guard, the reader gets the code-written reply instead.

This path is covered by tests against a fake chat model. It has not been run against
the live API.

## LangGraph Studio

```bash
uv run --group studio langgraph dev
```

Studio loads `analyst_agent.graph:graph`, which runs over the demo workspace. The graph
input is a request envelope, as the gateway would hand it over, so the gateway is
bypassed. Print one to paste in:

```bash
uv run analyst-agent envelope --skill least_sacrifice_change
```

Set `ANALYST_AGENT_POLICY=llm` to drive the Studio graph with the chat model.

## Replacing the stubs

| Stub | Replace with | Interface |
| --- | --- | --- |
| `engines/stub.py` | The real optimizer and simulator, hosted internally | `Optimizer`, `Simulator` in `engines/base.py` |
| `InMemoryWorkspaceStore` | A store with expiry and saved versions | `WorkspaceStore` in `workspace.py` |
| `MemoryLog` | The production log | `LogSink` in `logs.py` (`JsonlLog` is included) |
| `gateway.Token` | Real token verification | `Gateway.handle` |
| `placeholders.py`, `libraries.py` | Published market sets, dimension definitions, assumption split, finding and rule libraries | Same module-level names |
| `PlanModel` | The Part 3 plan schema | `contracts/plans.py` |

Build the harness once with `Deps(workspaces=..., engines=..., policy=..., log=...)` and
pass it to `Gateway` or `build_graph`.

## Status against the spec

Built: the request and response envelopes, all eleven tool contracts, the six-step
loop, both checks, the run budget and stop rule, the claims contract, the deterministic
half of the output guard, the gateway's internal profile, nine log record kinds, and
nine of the eleven skills.

Not built yet:

- **Return-path skills.** `respond_to_a_challenge` and `handle_a_preference` have
  contract files and are refused with `skill_not_built` (build order step 7).
- **External profile.** Outside callers are refused uniformly. It comes after Phase 1.
- **The guard's judge stage**, the vocabulary table and the must-say list from
  compliance. The lists in `explain/guard.py` are placeholders.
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
  withdrawal rate is may-say until that open decision is answered (`UNFUNDED_TAG`).
- **Blocked wording is replaced by the must-say claims as code wrote them.** The spec
  says "the standard honest reply"; change `explain/render.py` if Part 7 defines it
  differently.
- **Loop skills carry extra contract fields** (`check`, `stop_on_met`, `edit_base`,
  `edit_source`, `edit_reason`, `report_versions`) so the harness can run any loop
  skill from its file.
- **The harness creates the optimal version.** Every other version comes through
  `edit_model`.
- **Server-side model fallbacks are off.** The manifest pins one model per record, and
  a silent fallback to another model would break that. A refusal from the model is
  handed to the advisor instead.
- **Sacrifice weights per lever step** (`LeverBound.sacrifice_per_step`) are
  placeholders so levers in different units can be ranked.
