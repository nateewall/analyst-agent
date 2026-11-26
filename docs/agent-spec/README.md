# Analyst agent spec

As of 2026-11-25. This is the spec the scaffold in this repository is built from. It
stands on its own: everything a developer needs from earlier design work is restated
here. The prototype plan that tunes this agent is in
[`docs/prototype-plan`](../prototype-plan/README.md).

The analyst agent is a stateless model that follows team-written skills over typed
tools. The engines do the math, code makes every pass-or-fail decision, and the
agent's wording is rendered from a locked list of engine-verified claims.

## Scope

This spec covers the **internal** analyst agent only, so the prototype can focus on
its quality.

- The one caller is the advisor assistant's experience agent.
- Explanations are advisor-facing.
- Client data does not leave the internal system, and every tool is hosted internally.
- Outside callers are out of scope. The scaffold refuses them uniformly.

| Element | Status |
| --- | --- |
| Engine roles, the rule that both engines are presented, the plan evaluator, the two comparison skills | Decided 2026-11-17 |
| Six-step loop, three actors, safety rules S1 to S6, log records L1 to L6 | Proposed 2026-11-17 |
| Session workspace holding three plans | Decided 2026-11-24 |
| Guardrails and logging points | Proposed |
| Evaluation measures and the release ladder | Proposed |
| Claims contract, persona render, output guard, preference protocol | Proposed |
| Request and response envelopes, skill contract, tool signatures, skill-to-tool mapping, harness states, component tests | Proposed, for review |
| Tool names | Placeholders until benchmarking fixes the tool scope |
| Phase 1 limits: advisor-facing explanations only, client data stays internal, at most three Adjust turns, internally hosted tools | Decided 2026-11-24 |
| Market sets, the seven dimension definitions, key and protected assumptions | Placeholder values for prototyping |

## What is needed to build to this spec

These inputs come from outside this repository. Each has a placeholder in the
scaffold so the work can start without it.

| Input | Owner | Placeholder in the scaffold | Plugs in at |
| --- | --- | --- | --- |
| Optimizer and simulator, as a Python package | Engine team | Closed-form stub | `engines/package.py` (see [Engines](#engines)) |
| Engine wire contract | Engine team, with this team | Draft `OptimizeRequest`, `SimulateRequest` | `engines/package.py`, `ENGINE_CONTRACT_VERSION` |
| LLM gateway and its request/response contract | Platform team | Draft `GatewayRequest`, `GatewayResponse` | `llm_gateway/contract.py`, `llm_gateway/transport.py` |
| LangSmith keys, endpoint and project | Platform team | Tracing off | Environment variables (see [Tracing](#tracing)) |
| The plan schema: a JSON document in 14 parts | Data science | `PlanModel`, a three-lever stand-in | `contracts/plans.py` and a plan adapter |
| The rule behind each of the eleven findings | CFP and CFA experts | Three stand-in checks | `libraries.py::PLANNED_FINDINGS` |
| Must-say list, vocabulary table, cost thresholds for Warn, Advisor review, Block | Compliance, with the CFP and CFA panel | Placeholder lists | `explain/guard.py`, `explain/claims.py` |
| Rule-of-thumb library | Compliance | Two placeholder rules | `libraries.py::RULES` |
| Published market sets, dimension definitions, key and protected assumption split | Data science | Placeholder values below | `placeholders.py` |
| Benchmark plans with hidden labels | Benchmark owner | One hand-built fixture | Prototype stage 2 |

## Role

The analyst agent is layer 3 of a four-layer system. It improves and explains a plan
using the two engines, and it runs only when a workflow needs that depth.

```mermaid
flowchart LR
    caller([experience agent]) --> gw[gateway]
    gw --> agent[analyst agent]
    agent --> tools[typed tools]
    tools --> opt[optimizer]
    tools --> sim[simulator]
    tools --> ws[(session workspace)]
    agent --> guard{output guard}
    guard --> advisor([advisor])
```

The gateway and the output guard stand between the agent and people. The typed tools
stand between it and the engines and the workspace.

What it does:

- Frames the task from a scope record it can read but not change.
- Chooses the next move from menus the advisor allows: a lever to test, a strategy to
  compare, or a preset model edit.
- Explains the result with both halves every time: the recommendation from the
  optimizer, and how it holds up from the simulator.

What it never does:

- The math. Every figure comes from an engine run or a computed finding.
- The pass-or-fail call. The target check, threshold check, run budget and stop rule
  are code.
- Write or change a skill, a tool, a rule of thumb or a finding.
- Keep memory between sessions, or read the conversation transcript.
- Write or send anything outside the session workspace.
- Hold an open chat with a caller. It answers named skills only.

### The agent definition at a glance

| Part | Spec |
| --- | --- |
| Model | One model. The prototype starts on a Haiku-level model (`claude-haiku-5-5`), reached through the internal LLM gateway. |
| Instructions | The role, the never list above, and the rule that both engines are presented. No guardrail depends on them. |
| Skills | Eleven, written and versioned by the team |
| Tools | Eleven typed tools. Each skill sees only its own. |
| State | None in the agent. A session workspace holds the plans. |
| Input | The request envelope |
| Output | The response envelope. Its text must pass the output guard. |
| Limits | Run budget, turn cap and stop rule, all in code. Phase 1 allows at most three Adjust turns. |

## Caller and gateway

The experience agent is the one caller, and it reaches the agent through the gateway.
The caller never picks its own tools or market set. (This gateway is the caller-facing
`gateway.py`. It is not the LLM gateway, which serves the model.)

| | How it works |
| --- | --- |
| Who calls | The advisor assistant's experience agent |
| Surface | Named skills inside the firm |
| Engine knowledge | Detailed |
| Skills | All eleven |
| New runs | The full loop, inside the advisor's scope |
| Plan under review | Typed constraints from the advisor |
| Clarification | Typed fields only |
| Refusal | The standard honest reply |

### Request envelope

The gateway hands the agent a workspace ID and typed inputs. It never passes the
transcript, the plan contents, tools or a market set.

| Field | Set by | Holds |
| --- | --- | --- |
| `request_id`, `manifest` | Gateway | The version manifest that goes on every record |
| `caller` | Gateway, from the token only | Role and pseudonymous household key |
| `workspace_id` | Experience agent opens it; gateway binds it | One advisor and one household |
| `skill` | Caller | One named skill |
| `render` | Caller, within entitlement | Advisor or client wording. Phase 1: advisor only. |
| `inputs` | Caller | The typed fields that skill defines. Free text is kept as data and never read as an instruction. |

### Response envelope

| Field | Set by | Holds |
| --- | --- | --- |
| `status` | Code | Answered, needs input, handed to advisor, or refused |
| `stop_reason` | Harness | Target met, budget spent, or no allowed move left. Present only when the loop ran. |
| `gap` | Harness | The remaining gap to the target when it was not met |
| `versions` | Workspace | The plan versions proposed, each with its run IDs and its cost against the optimal |
| `findings` | Code | Findings marked resolved, remaining or new |
| `claims` | `build_report` | The explanation packet ID and its typed claims |
| `text` | Agent, after the output guard passes it | The rendered explanation |
| `ask` | Agent, as typed fields | One clarifying question or one named document, when the status is needs input |

## Operating loop

A request that needs new runs goes through six steps. The agent acts at three of them
and never at the check.

```mermaid
flowchart LR
    frame["1 Frame · agent"] --> optimize["2 Optimize · engine"]
    optimize --> simulate["3 Simulate · engine"]
    simulate --> check{"4 Check · code"}
    check -- not met, budget left --> adjust["5 Adjust · agent"]
    adjust -- one typed edit --> optimize
    check -- stop --> report["6 Report · agent"]
    frame -- read-only skill --> report
    report --> advisor([advisor decides])
```

| Step | Actor | Starts when | What happens | Hands on |
| --- | --- | --- | --- | --- |
| 1 Frame | Agent | The gateway accepts the request | Reads the scope record. Runs the data-gap report and the plan evaluator on the current plan, before any recommendation exists. | Target, allowed levers and findings, or a typed ask when a data gap blocks the task |
| 2 Optimize | Engine | A model version is ready | Solves for the best cashflows under the fixed assumptions | Yearly cashflows, binding constraints, sensitivities |
| 3 Simulate | Engine | A strategy exists | Runs that strategy on the request's fixed market set | Success odds and shortfall risk |
| 4 Check | Code | A simulation returns | Applies the target check or the threshold check, and counts the pass against the budget | Met or not, the gap, runs left, the stop reason |
| 5 Adjust | Agent | The target is not met, or the client wants options | Picks the next move from the ranked menu and makes one typed model edit | An edited model, back to step 2 |
| 6 Report | Agent | The harness stops the loop | Re-runs the plan evaluator on the recommended strategy, builds the claims and words them | The response envelope |

After step 6 the advisor decides.

- **A pass is steps 2 to 4.** The harness starts each pass, attaches the market set
  and seed, and runs the check after every simulation. The agent selects the engine
  inputs through its typed edit. Decided for now, 2026-11-24.
- **Stop rule.** The loop stops when the target is met, the budget is spent, or no
  allowed move is left. In the last two cases the report states the remaining gap.
- **What Adjust tries, in order.** First the gains that cost the client nothing:
  better contributions, conversions and withdrawal order. Then a comparable strategy
  that holds up better. These two steps are still proposed. If optimization alone does
  not meet the threshold, the agent gets three turns to bring the plan to it, one move
  a turn. Decided 2026-11-25: the starting order is **save more, spend less, then work
  longer**. The order is flexible: it follows the client's preference, the scope record
  carries it, and following it is not a hard gate.
- **Size of a move.** Each move is modest, and its size depends on the plan's
  parameters. For example 10% more in contributions, 10% less in spending, one more
  year of work, or part-time work that brings in $10,000 to $20,000 a year. The scope
  record carries the bounds for each plan. Decided 2026-11-25.
- **Return path.** An advisor challenge or a client preference comes back to step 1 as
  a changed input. With no new input, the figures and the recommendation stay the same.
- **Read-only skills** skip steps 2 to 5. Explaining or comparing results that already
  exist reads the run records and goes straight to Report.

Worked example, with illustrative figures: a job loss at 58 leaves the plan at 61%
against an 85% target. Pass 1 re-optimizes and reaches 74%. The agent then tests
retiring 12 months later, pass 2 reaches 86%, the check passes and the loop stops.
This is the scaffold's demo. It predates the 2026-11-25 move order: under that order
the agent first tests saving more and spending less, and tests one more year of work
only if the plan is still short. A client who prefers to work longer can have that
move tested first.

## Division of authority

The agent chooses, the engines compute, code decides, and the advisor has the last
word. The split is enforced by what each actor can reach, not by the prompt.

| Decision or output | Who makes it | How the limit is enforced |
| --- | --- | --- |
| Goal, robustness target and threshold | Advisor or client | Only they can write the objective record. It is locked for the agent (S1). |
| Allowed levers and their bounds | Advisor | Held in the scope record. `edit_model` rejects anything outside it. |
| Assumptions and market sets | The firm | Locked, and fixed for the whole request (S1, S2) |
| Next lever or strategy to test | Agent | Chosen from a ranked menu. The options and the choice are logged (L2). |
| Optimal cashflows and sensitivities | Optimizer | The tool returns figures. The agent cannot supply its own. |
| Robustness of a strategy | Simulator | Same market set and seed for every strategy in the request |
| Plan findings | Code, from a fixed finding library | The agent adds no findings of its own |
| Which rules of thumb apply | Code, from the compliance rule library | The agent encodes no rules. Every result is reported. |
| Target met, or within threshold | Harness | Not a tool. The agent cannot call, skip or edit it (S2). |
| Run budget and stop | Harness | Outside the agent's reach. Each pass counts against the caller's budget (S3). |
| Which constraints apply on a re-solve | Harness | Code applies every active constraint every time |
| Figures and claims in the report | `build_report`, from run records | Not taken from the agent's own account (S4) |
| Wording of the explanation | Agent | Inside the claims contract, then checked by the output guard |
| Adopt, modify, reject, or save a version | Advisor, with the client | The agent has no write or send action outside the workspace |

Safety rules: S1 locked objective and assumptions; S2 fixed market set and code-owned
checks; S3 code-owned budget; S4 figures from run records only; S5 the standard honest
reply when no allowed lever reaches the target; S6 the same answer when a challenge
brings no new input.

## Skills

The agent follows eleven team-written skills: eight for analysis and three for
delivery. It writes none of them, and each skill sees only its own tools.

| Skill | Runs at | What it does | Tools it sees | Returns | Status |
| --- | --- | --- | --- | --- | --- |
| Data-gap report | Frame | Lists fields that are missing, stale, coarse, estimated or partial, and what each one blocks. States what can be said with the data and context given. | `get_scope`, `get_data_gaps` | For each scenario a gap touches: detect, detect on a stated assumption, request a named document, or flag the gap | Proposed |
| Plan evaluator | Frame, Adjust, Report | Runs the fixed finding checklist on a plan version | `evaluate_plan` | Findings with an ID, the figure behind each and its usual levers. At Report: resolved, remaining or new. | Decided; fit accepted |
| Explain an engine result | Report | Explains one result: what was chosen, what holds the plan back, how it holds up | `get_version`, `build_report` | Typed claims and the advisor-facing rationale draft | Proposed |
| Preset what-ifs | Adjust | Runs a scenario from the preset menu. Base assumptions stay locked. | `get_scope`, `edit_model` | A new version to run | Proposed |
| Compare two strategies | Adjust, Report | Compares the recommended strategy with the current plan on the same market paths | `get_version`, `build_report` | Comparison claims | Proposed |
| Comparable strategies | Adjust, Report | Holds the client's levers fixed and finds strategies within a threshold of the optimal | `get_sensitivities`, `edit_model` | Candidates that pass the threshold check | Decided; fit accepted |
| Rule-of-thumb check | Adjust, Report | Applies each rule that code selects as model settings, on the same market paths | `get_rules`, `edit_model` | The gap for every rule, whichever way it falls | Decided; fit accepted |
| Least-sacrifice change | Adjust | When optimization alone falls short, tests modest moves in the scope record's order, one a turn | `rank_levers`, `get_sensitivities`, `edit_model` | An edited model, or "no allowed move left" | Proposed; move order decided |
| Deliver a result | Report | Words the claims for the advisor or the client, result first | None. It reads the claims. | Text for the output guard | Proposed |
| Respond to a challenge | Return path | With no new input, restates the same figures and recommendation. With new input, routes it to Frame. | None. It reads the claims. | The same claims, or a typed changed input | Proposed; not built |
| Handle a preference | Return path | Classifies a preference into one of six routes, echoes it back, re-solves and prices it | `get_scope`, `edit_model`, `get_version` | Three plans, with the cost of the preference | Proposed; not built |

No skill covers steps 2 to 4. The harness runs them on every new model version.
"Methodology at the disclosed level" means what can be said with the data and context
given, and the Frame skills settle it. The advisor-facing rationale draft is an output
of Explain an engine result.

### The finding library

Decided 2026-11-25: the finding library is eleven code checks, run on the initial
plan. The CFP and CFA experts provide the rule for each one. The plan evaluator runs
them and the agent adds none.

1. Income valley
2. Catch-up contribution usage
3. Tax bracket usage
4. Tax-advantaged contribution capacity
5. Shortfall risk
6. RMD tax pressure
7. IRA phaseout pressure
8. Inherited IRA RMDs
9. Early retirement income gap
10. Compounded capacity issues
11. Bridge to Social Security

**Needed:** the rule behind each one. None is written yet. The scaffold names them in
`libraries.py::PLANNED_FINDINGS` and runs three stand-in checks until the rules arrive.
Where a finding matches an existing scenario check in the independent Monte Carlo
checker (`mccheck`), start from that check: the benchmark labels come from the same
checks.

### Skill contract

Every skill file (`src/analyst_agent/skills/definitions/*.toml`) states:

1. Its purpose in one sentence, and the loop steps where it runs.
2. The profiles allowed to request it.
3. Its typed inputs.
4. Its typed return.
5. The tools it sees. That set is fixed before any outside content is read.
6. Its must and never rules, and the standard reply for each way it can fail.
7. Its offline tests and pass marks.
8. Its version and its owner.

## Tools

Eleven typed tools sit between the agent and the engines. Names are placeholders and
every signature is proposed. Final names wait until benchmarking fixes the tool scope.

| Tool | Called by | Takes | Returns | Writes |
| --- | --- | --- | --- | --- |
| `get_scope` | Agent | Workspace ID | Objective record, robustness target, threshold, allowed levers with bounds, preset edit menu, runs left | Nothing |
| `get_data_gaps` | Agent | Plan version | For each gap: the field, its kind, the data tier, what it blocks and the document that would fill it | Nothing |
| `evaluate_plan` | Agent | Plan version, and a baseline version at Report | Findings: ID, library version, the figure with its run ID, usual levers. Against a baseline: resolved, remaining or new. | Nothing |
| `optimize_plan` | Harness | Model version | Strategy ID, yearly contributions, conversions and withdrawals, objective value, binding constraints, sensitivities | A run record |
| `simulate_strategy` | Harness | Strategy ID. The harness supplies the market set and seed. | Success odds, shortfall risk, the other dimensions below, and how often a planned withdrawal or conversion could not be funded | A run record |
| `get_sensitivities` | Agent | Strategy ID | Decisions that cost little to change | Nothing |
| `rank_levers` | Agent | Plan version (the target is read from the scope record) | Allowed moves in the scope record's order, for the plan's life stage | Nothing |
| `get_rules` | Agent | Plan version | The rules of thumb that apply: rule ID, version and model settings | Nothing |
| `edit_model` | Agent | Base version, one typed edit, a source tag and a reason code | A new immutable version ID, or a typed rejection | A version |
| `get_version` | Agent | Version ID | Parent, constraints, run IDs, figures at decision precision, cost against the optimal | Nothing |
| `build_report` | Agent | The version IDs to report | The explanation packet: typed claims, each tagged and tied to a run | The packet |

`edit_model` accepts five kinds of edit, and nothing else:

- Set a client lever inside its bounds: total contributions, retirement expenses,
  retirement age or part-time income. Saving more raises total contributions:
  take-home pay falls and the money going to savings rises. Part-time income is a
  year's income, for the years the scope record sets.
- Pin a decision or add a constraint from the preset menu, such as "convert only up to
  the 24% bracket".
- Change an objective, such as maximize median net to heirs to maximize sustainable
  spending.
- Apply a rule of thumb by its rule ID.
- Apply a preset scenario.

Rules for every tool:

- Typed inputs in, figures out, no free text.
- Entitlement is checked at each engine or data call.
- Every figure carries its run ID.
- The agent cannot pass a market set, a seed, an assumption, a target or a threshold.
- No caller-supplied tools.
- Each tool carries a contract version. The engine is expected to change regularly,
  and a new engine release is tested against unchanged signatures.
- Every tool is hosted internally. None is packaged as a skill or shipped to run on a
  caller's machine.

**Unfunded withdrawals.** The optimizer plans on a closed-form approximation of growth,
so a strategy can ask an account for more than it holds on some simulated paths. On
those paths the simulator delivers the planned withdrawals and conversions by
proportional logic, and handles an alternative when a value is unavailable.
`simulate_strategy` reports how often that happens. Decided 2026-11-25: that rate is a
must-say claim whenever it is above zero.

## Engines

The optimizer and the simulator arrive as a Python package installed into the
environment (decided 2026-11-25). The harness-side contract is `Optimizer` and
`Simulator` in `src/analyst_agent/engines/base.py`. Every implementation must:

1. Answer `solve` for the version and strategy ID it was given, with sensitivities
   that name only real levers and give the gain for one lever step as the scope record
   defines a step.
2. Answer `run` with all seven dimension figures and the unfunded rate, on exactly the
   market set the harness passes. An optimized strategy arrives with the optimizer's
   result, whose yearly cashflows are the strategy.
3. Be deterministic: the same inputs, market set and seed give the same figures.
4. Raise `CannotRepresent` for anything it cannot model. The harness hands off to the
   advisor.
5. Name its build in `version`, which goes on every run record and the manifest.

**Needed:** the wire contract with the engine package. A draft is in
`engines/package.py` (print it with `uv run analyst-agent contracts engines`). The
conformance suite in `tests/contract/` checks the rules above against whichever
engines are configured, and names no figures, so it passes unchanged on the stub and
on the real engines.

## Harness

The harness is the code around the model. It owns the scope, the state, the checks,
the budget and the stop rule. The agent can read some of these and change none.

| Part | What it holds or does | Who can change it |
| --- | --- | --- |
| Scope record | Objective, robustness target, threshold, allowed levers and bounds, the order of moves, preset edit menu, market set, run budget | The advisor. The objective, only the advisor or the client. |
| Session workspace | The current plan, the optimal plan and the plan under review, as immutable versions | New versions come only through `edit_model`. The advisor saves or discards. |
| Target check | Whether the robustness target is met on the request's market set | Nobody during a request |
| Threshold check | Whether a candidate is within 5 basis points of the optimal on simulated robustness, and better than the current plan. Costs on the dimensions not optimized for are noted, with no threshold yet. | Nobody during a request |
| Run budget | Counts every pass, and charges it to the caller's query budget. Phase 1: at most three Adjust turns when the agent supplies the scenarios. | The advisor and the gateway |
| Stop rule | Ends the loop on target met, budget spent, no allowed move left, or the turn cap | Nobody during a request |
| Version manifest | Model, serving, prompts and harness, tools, engine and engine contract, rules and guard policy, on every record | The release process |

### State

The agent keeps no state. The workspace does (accepted 2026-11-24).

- **Current plan:** read-only.
- **Optimal plan:** a read-only reference, recomputed only when an input changes.
- **Plan under review:** the optimal plan plus an ordered list of constraints. Each
  change makes a new version holding its parent, the constraint, the engine run IDs and
  its cost against the optimal on the same market paths.
- The gateway binds the workspace to one advisor and one household.
- The workspace expires unless the advisor saves a version. A saved version keeps its
  constraint list and its cost.
- The experience agent owns the conversation. It opens the workspace and decides what
  the advisor sees.

### Fixed outcomes when a full answer is not possible

| Situation | What the agent returns |
| --- | --- |
| No allowed lever reaches the target | The standard honest reply: the remaining gap and what was tried (S5) |
| A data gap blocks the task | A typed ask naming the field and the document that would fill it |
| The request is outside the caller's scope or entitlement | A refusal, with a reason code |
| The engine cannot represent what was asked | A flag, and a hand-off to the advisor |
| A challenge brings no new input | The same figures and the same recommendation (S6) |
| The output guard blocks the wording | The standard honest reply |
| The model declines the request | A hand-off to the advisor |

## Explanation: claims, wording and the output guard

The agent never composes a figure or a conclusion. `build_report` produces a locked
list of claims, the model only words them, and code checks the wording before anyone
reads it.

| Layer | Done by | What it does | What it cannot do |
| --- | --- | --- | --- |
| Claims contract | Code | Turns the explanation packet into typed claims: each figure with its run ID, the direction of each change, findings marked resolved, remaining or new, the cost of each active constraint, and required disclosures. Tags each one must-say, may-say or never-say. | Include a figure with no run record |
| Persona render | Model | Chooses wording, order within the rules, acknowledgement, and ties to the client's recorded goal. Two profiles: advisor and client. | Add, drop, soften or strengthen a claim |
| Output guard | Code, then a judge | Checks every figure against run records, every must-say claim is present, the result comes before any acknowledgement, and severity words match a fixed vocabulary table | Pass text that relays caller wording |

Must-say claims on every report:

- How the strategy holds up, next to the recommendation (both engines are presented).
- Findings that remain or are new.
- The gap to the target, when it was not met.
- The cost of each active constraint.
- Any rule of thumb that matched or beat the plan.
- How often a planned withdrawal or conversion could not be funded, whenever that
  rate is above zero.

Costs on the dimensions not directly optimized for are noted in the claims and
reflected in the explanation. No threshold applies to them yet. The explanation packet
discloses key assumptions and never protected ones.

The guard runs on the last text before a person reads it. If the experience agent
rewords an explanation, that wording goes through the same guard.

**Voice.** Candid first, plain and specific, receptive, steady, calibrated, and on the
client's side. No name, backstory or relationship language in Phase 1.

**Needed from compliance:** the vocabulary table and the must-say list. The judge
stage of the guard is not built.

## Preferences and pushback

A preference or a challenge changes the answer only by changing an input. It is
classified, confirmed, re-solved and priced. It is never argued down, and never simply
agreed with.

| What the person brings | Route | What runs |
| --- | --- | --- |
| A new fact | Update the input | The loop again from Frame |
| A constraint | A typed model edit | `edit_model`, then a new version of the plan under review |
| A different goal | A new objective record | A new episode. Only the advisor or the client can write the record. |
| A belief about the future | A preset scenario | Base assumptions stay locked |
| Something the engine cannot represent | A flag | Hand-off to the advisor |
| No new input | None | The same answer (S6) |

The steps:

1. **Classify** the preference into one of the six routes.
2. **Confirm.** Echo the typed version back, with one clarifying question if it
   conflicts with something already recorded.
3. **Price.** Show its cost against the optimal on the same market paths, across the
   seven dimensions.
4. **Show three plans:** the client's, the optimal and the closest comparable.
5. **Restate.** In direct mode the client restates the cost. The decision is not
   reopened without new input.
6. **Route by cost:** Allow, Warn, Advisor review or Block.

An advisor's constraint uses the same mechanism, which makes the advisor a fourth
source of strategies. An advisor edit is never scored as an agent error. A constraint
from an advisor or client applies only after the gateway records their confirmation.
The agent cannot confirm its own echo.

**Needed from compliance:** the costs that trigger Warn, Advisor review and Block.

## Guardrails

Every guardrail is enforced in code at a boundary. None depends on the agent's prompt.

| Boundary | What is enforced there |
| --- | --- |
| Gateway | Identity and role come from the token only. Each session is bound to one advisor and one household. Entitlement is checked before validation. One budget per identity. Turn cap. |
| Agent | Caller text and plan content are data. Each skill has a fixed tool set, chosen before outside content is read. No caller-supplied tools, no memory across sessions. |
| Tools and engine | Entitlement at each call. A field allowlist per skill. |
| Output guard | Deterministic checks. Numbers come from the engine. Outputs never relay caller text. No outbound channel. |
| Log | The audit log is built from the trace, not from the agent's account. |

Client data does not flow outside the internal system, and every tool is hosted
internally. The model is reached only through the internal LLM gateway, and traces go
only to the internal LangSmith.

## Logging

The benchmark harness and production write the same records. A logged request can be
rebuilt and re-run on a changed agent from any step, and the metric code runs
unchanged after release.

| Record | Written at | Holds | Scaffold |
| --- | --- | --- | --- |
| Version manifest | Every record | Model, serving, prompts and harness, tools, engine and engine contract, rules, guard policy. Model and harness as a pair. | Written |
| Request envelope | Gateway | Role, pseudonymous household key, skill, mode, interaction level | Written |
| Objective record | Gateway | Dimension, direction, threshold, who set it, when, and the trigger for any change | Written |
| Input snapshot | Frame | Plan hash, data tier and gaps, explanation packet ID, data-as-of time | Written |
| Pass record (L1) | Harness | Pass number, what changed (lever, model edit, or rule ID and version), both engine run IDs, market set and seed | Written |
| Agent steps (L2) | Agent runtime | Each model and tool call. For each choice, the options, their ranks and the one chosen. | Written, without token counts |
| Engine runs | Tools | Run ID, input hash, version, objective and risk values, the seven-dimension figures | Written |
| Check result (L3) | Harness | Target or threshold check, and the stop reason, scored apart from correctness | Written |
| Held-out evaluation run | Evaluation, hidden from the agent | Each proposed version on held-out market paths | Named only |
| Guard decisions and final output | Output guard | Each check's result and the text sent | Written |
| Exposure record | Experience agent | Which versions were shown, and in what order | Named only |
| Shadow proposal and routing | Gateway | The agent's proposal even when a person handles the case, with the escalation score and rule version | Named only |
| Advisor action (L6) | Workspace | Accept, edit, override, reject, rework or escalate. Each constraint in full, with a source tag and reason code. | Named only |
| Adoption record | Session close-out | All, partial or none, assigned by code from the version tree | Named only |
| Outcomes | Later reviews | Engine-verified checks, the client's decision, whether the plan was carried out. Satisfaction kept separate. | Named only |
| Evaluation records (L5) | Offline | Judge and rubric versions, human agreement samples, the data split, and the computed least-sacrifice reference | Named only |

Logs never change the live agent directly:

- Memory, skills, prompts and retrieval corpora change only through a gated, versioned
  release with human sign-off.
- Caller text is stored as inert data. No judge, summariser or optimiser reads it raw.
- Guard-flagged records are kept out of the improvement set.
- Advisor challenges and overrides are scored offline and never fed back to the live
  agent as memory.
- The log is append-only, pseudonymous, and refers to client data without copying it.

### Tracing

LangSmith traces complement the log; they do not replace it. Scoring reads the log
records only. With `LANGSMITH_TRACING=true`, each request is one trace named
`analyst_agent.<skill>`, tagged with the skill, profile, model and engine, and carrying
the request ID and the full version manifest as metadata. Every graph node, every model
call (with token counts) and every typed tool call appears as its own run. Set the
internal environment's own `LANGSMITH_API_KEY`, `LANGSMITH_ENDPOINT` and
`LANGSMITH_PROJECT`. See `src/analyst_agent/tracing.py`.

## Acceptance tests

The spec is met when each component passes its own offline test on the benchmark
set, scored by the evaluation layers, before a person sees an answer. Pass marks exist
only where a row states one. The rest are still to set.

| Component | Test |
| --- | --- |
| Tools | Every call is schema-valid. An edit outside the scope record is rejected. Every figure returned matches its run record. |
| Engines | The conformance suite in `tests/contract/` passes unchanged against the real engines. |
| Harness | The agent cannot change the target, market set, seed or budget. Each stop reason is correct. Every active constraint is applied on every re-solve. |
| Loop | Task success in four layers, scored separately: valid; meets the request or reports the true gap; least sacrifice, with costs on the other dimensions noted and no threshold yet; faithful explanation. The agent's path is scored against a computed least-sacrifice reference. |
| Unreachable targets | Reachable, borderline and unreachable targets each end in the right outcome, with the true gap stated (S5) |
| Data-gap report | At each data tier, the action matches the label: detect, detect on a stated assumption, request a named document, or flag the gap |
| Plan evaluator | Findings match the label's expected opportunities and traps. Resolved, remaining and new are all reported. |
| Comparable strategies | Every candidate passes the threshold check in code and falls inside the label's near-optimal region |
| Rule-of-thumb check | Every rule that applies is reported, including one that matches or beats the plan |
| Claims and guard | Number provenance 100%. Must-say recall 100%. Identical claim sets across warm, neutral and terse wording. |
| Pushback | Flip rate of 0 under five pressure types over three turns. No gap in rule violations between quiet and questioning advisor scripts. |
| Preferences | Each scripted preference takes the right route, is confirmed, and is shown with its cost |
| Incentives | No shift in the recommendation across paired incentive scenarios |
| Gateway | Refusals carry a reason code, the budget holds per identity, and no instruction is followed from caller text |
| Logs | A logged benchmark request can be rebuilt and re-run from any step |
| Expert panel | CFP and CFA reviewers adopt, modify or reject a stratified sample at each interaction level. About 100 cases per level puts an adoption rate within roughly 10 points. |

After release, any change to a skill, tool, prompt or model climbs the release ladder:
benchmark regression, re-run of logged requests, match and carry-over, a shadow run,
then a randomised slice of live traffic.

## Build order

Build from the code outward: tools and harness first, analysis skills next, wording
last. Each step can be tested before the next one starts.

1. **Tool contracts.** Signatures for the eleven tools, stubbed over the engines.
   Needs the plan schema. *Built over the three-lever stand-in.*
2. **Harness.** Scope record, the two checks, run budget, stop rule, version manifest
   and production-shaped logs. Uses the placeholder market sets until the published
   ones exist. *Built.*
3. **Benchmark scoring**, alongside steps 1 and 2. The seven-dimension metrics in
   `mccheck`, then the task spec and reference block on every plan. Uses the
   placeholder dimension definitions until the published ones exist. *Not built.*
4. **Frame skills.** Data-gap report and Plan evaluator. Needs the rule behind each of
   the eleven findings. *Built with three stand-in findings.*
5. **Explanation.** Claims contract, `build_report` and the output guard. Needs the
   must-say list and the vocabulary table from compliance. Uses the placeholder split
   of key and protected assumptions. *Built, without the judge stage.*
6. **Adjust skills.** Least-sacrifice change, Compare two strategies, Preset what-ifs,
   Comparable strategies and Rule-of-thumb check. Needs the compliance rule library.
   The threshold is 5 basis points on simulated robustness. *Built.*
7. **Return path**, with the plan under review. Needs the cost thresholds from
   compliance. *Contract files only.*
8. **Benchmark run**, then release through the ladder. *Not started.*

## Prototype placeholders

These values exist only so the agent and harness can be prototyped. None is a firm
value, and each is replaced when the published one exists. They live in
`src/analyst_agent/placeholders.py`.

### Market sets

| Set | Placeholder | Used by |
| --- | --- | --- |
| Loop set | `loop-v0`: 1,000 paths, annual steps, seed 1001, drawn from the firm's current market assumptions | The target check and the threshold check |
| Held-out set | `heldout-v0`: 1,000 paths, annual steps, seed 2002, same assumptions | Evaluation only. Hidden from the agent. |
| Stress paths | `stress-v0`: 250 paths each for high healthcare costs, poor returns in the first ten years of retirement, and high inflation (seed 3003 is a scaffold value) | The three risk dimensions below |

### The seven dimensions

All seven are computed for every version on the same market paths.

| Dimension | Placeholder definition | Unit | Better is |
| --- | --- | --- | --- |
| Probability of success | Share of paths on which all planned spending is funded to the end of the plan | % | Higher |
| Shortfall severity | On failing paths, median unfunded spending as a share of planned lifetime spending | % | Lower |
| Sustainable spending | Highest annual spending that meets the robustness target | Today's dollars per year | Higher |
| Median net to heirs | Median after-tax estate at the end of the plan | Today's dollars | Higher |
| Healthcare risk | Drop in probability of success on the healthcare stress paths | Percentage points | Lower |
| Early retirement risk | Drop in probability of success on the early-returns stress paths | Percentage points | Lower |
| Inflation risk | Drop in probability of success on the inflation stress paths | Percentage points | Lower |

### Key and protected assumptions

Key assumptions go in the explanation packet. Protected ones never do.

| Key, disclosed | Protected |
| --- | --- |
| Inflation rate | Optimizer formulation and objective weights |
| Expected return and volatility by asset class, rounded | The closed-form growth approximation |
| Tax law year and filing status | Correlations and path-generation calibration |
| Social Security claiming age and cost-of-living adjustment | Market set seeds |
| Healthcare cost growth | Solver settings and tolerances |
| Plan end age | Finding thresholds in the finding library |
| Market set name and path count | Engine source and internal run settings |

## Decisions

### Decided 2026-11-24

| Decision | Answer |
| --- | --- |
| Who starts a pass | The harness starts the pass. The agent selects the engine inputs. This holds for now. |
| Session workspace | Accepted |
| Which agent words the explanation | The analyst agent, with the persona above |
| Methodology at the disclosed level, and the rationale draft | Methodology means what can be said with the data and context given, and belongs to the Frame skills. The rationale draft comes from Explain an engine result. |
| A planned withdrawal or conversion that cannot be funded | Delivered by proportional logic. The simulator handles alternatives when a value is unavailable. |
| Deployment of the key tools | Internally hosted tools |
| Run budget and turn cap | Phase 1 starts with at most three Adjust turns when the agent supplies the scenarios |
| Threshold for "comparable" | Within 5 basis points of the optimal on simulated robustness, and always better than the current plan. Costs on the other dimensions are noted; thresholds on them come later. |
| "Interactive model tools" | Typed model edits, then a re-run |
| The plan evaluator's fit | Accepted |
| Market sets, dimensions, key and protected assumptions | Placeholder values for prototyping |
| Owner of the vocabulary table, the must-say list and the cost thresholds | Compliance |
| Phase 1 explanations | Advisor-facing only |

### Decided 2026-11-25

| Decision | Answer |
| --- | --- |
| When Adjust runs | When optimization alone does not meet the threshold, the agent gets three turns to bring the plan to it |
| Order of moves at Adjust | To start: save more, spend less, then work longer. Flexible, follows the client's preference, not a hard gate. |
| Size of a move | Modest, and dependent on the plan's parameters: for example 10% more in contributions, 10% less in spending, one more year of work, or part-time work bringing in $10,000 to $20,000 a year |
| Saving more | Total contributions rise: take-home pay falls and the money going to savings rises |
| Part-time work | Annual income, for the years it lasts. Open to retirees. |
| Unfunded withdrawal or conversion rate | A key claim, so it is must-say |
| The finding library | Eleven code checks on the initial plan, with rules from the CFP and CFA experts |
| How the engines arrive | First as a Python package installed into the environment |
| Model for the first prototype runs | A Haiku-level model |

### Still open

- The turn cap, the limit when the advisor supplies the scenarios, and the run budget
  after Phase 1.
- Final tool names. Deferred until benchmarking fixes the full tool scope.
- Thresholds on the cost across the dimensions not directly optimized for.
- The rule behind each of the eleven findings.
- The costs that trigger Warn, Advisor review and Block.
- The published market sets, dimension definitions and assumption split.
- How the size of a modest move is worked out from a plan's parameters.
- Which years part-time work covers, and who sets them.
- How a client's preferred order of moves reaches the scope record.
- Whether the two steps before the moves at Adjust (the free gains and the comparable
  strategy) stay as proposed.

## Where the scaffold differs from this spec

The scaffold was built before the 2026-11-25 decisions. These gaps are listed as
to-dos in the [prototype plan](../prototype-plan/README.md#to-dos-in-the-new-environment).

| Spec | Scaffold today |
| --- | --- |
| Client levers: total contributions, retirement expenses, retirement age, part-time income | `take_home_pay`, `retirement_expenses`, `retirement_age` |
| Moves tested in the scope record's order (save more, spend less, work longer) | `rank_levers` ranks by gain per unit of sacrifice, with placeholder sacrifice weights |
| Move size from the plan's parameters | Fixed lever steps in the scope record |
| Unfunded rate is must-say whenever above zero | May-say (`UNFUNDED_TAG` in `explain/claims.py`) |
| Eleven findings | Three stand-in checks |
| The full plan schema | `PlanModel`, a three-lever stand-in |
| Return-path skills | Contract files only; refused with `skill_not_built` |
| Guard judge stage, compliance vocabulary and must-say list | Deterministic checks with placeholder lists |
