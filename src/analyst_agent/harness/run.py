"""The single run as a LangGraph graph.

    1 Evaluate   engine + library  simulate the base plan as it stands, find its weaknesses
    2 Optimize   engine            solve for the best strategy for the base plan
    3 Simulate   engine            run that strategy on the same market set
    4 Compare    library + code    find the optimized plan's weaknesses, compare the two plans
                                   and, from their yearly rows, cut them into phases
    5 Explain    code + agent      build the locked claims (packet 2); the agent words them
    6 Guard      code              check the wording; send the code-written reply if it
                                   fails, the model declined, or the call failed; then
                                   append the phase table, which the guard does not read

The harness attaches the market set and seed and makes every call. The agent acts
only at step 5, and only to word claims that code wrote. Step 6 logs each wording in
full (`reply_attempt`): the packet, the text, the table, every guard check and what
was sent.
"""

import hashlib
import json
import time
from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from ..agent.llm import _claims_payload
from ..agent.policy import Wording, describe_error
from ..agent.prompts import render_prompt
from ..agent.spend import SpendStop
from ..contracts import OptimizeResult, PlanResponse, RunRecord, SimulateResult, Subject
from ..engines import CannotRepresent
from ..engines.base import path_trace_of, undo_replays_of
from ..explain.claims import build_packet
from ..explain.guard import GuardDecision, output_guard
from ..explain.packet2 import RULE_WORDS, build_packet2
from ..explain.render import code_written_prose, standard_honest_reply
from ..explain.table import phase_table
from ..phases import PhaseInputError, effects, from_runs, tags
from ..phases.rules import COMPARISON_RULES_VERSION
from ..placeholders import MARKET_SETS, METRICS
from ..weaknesses import PlanSubject, compare
from .deps import Deps
from .state import RunState

STRATEGY_ID = "s1"


def _path_traces(simulator, traces, base_sim: RunRecord, optimized_sim: RunRecord) -> str | None:
    """Whether the path tests read each path's tax and savings: ``read``, ``off`` (the
    simulator's switch is off) or ``missing`` (it keeps none, or no longer held them);
    None when either simulation reports no path outcomes, so there is nothing to test."""
    if any(r.simulate is None or r.simulate.paths is None for r in (base_sim, optimized_sim)):
        return None
    if all(t is not None for t in traces):
        return "read"
    return "off" if getattr(simulator, "path_tax_detail", None) is False else "missing"


def _undo(
    simulator, plan, solution: OptimizeResult, market, phases, optimized_sim: RunRecord
) -> tuple[tuple, str]:
    """The most impactful label's ``replay`` links and the comparison's ``undo``:
    ``off`` with no link where the simulator's switch is off; otherwise the links
    `phases.effects.undo_links` makes from the simulator's undo replays (``missing``
    where it has none). The replays are held for this call only."""
    if getattr(simulator, "undo_replays", None) is False:
        return (), "off"
    handle = undo_replays_of(simulator, plan, solution, market)
    estate = optimized_sim.simulate.estate
    return effects.undo_links(
        phases.phases,
        phases.changes,
        handle,
        estate_after=None if estate is None else estate.after_heirs_tax,
    )


def _handoff(error: CannotRepresent) -> dict[str, Any]:
    """Hand the run to the advisor: `cannot_represent`, or `out_of_scope` for a plan the
    prototype does not cover."""
    return {"handoff": error.reason_code, "handoff_detail": str(error), "route": "respond"}


class HarnessError(RuntimeError):
    """A supplied component broke its contract. A bug, not a plan finding."""


def input_hash(*parts: object) -> str:
    payload = json.dumps(parts, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


# The spend stop stops the run: a call it refused is not a failed call, and a ledger
# that cannot be read or written stops it too.
SPEND_STOPS = (SpendStop,)


def guard_record(decision: GuardDecision) -> dict[str, Any]:
    """A guard decision as the logs keep it: both decisions and every check in full."""
    return {
        "policy_version": decision.policy_version,
        "strict": decision.passed,
        "lenient": decision.lenient_passed,
        "failed": list(decision.failed()),
        "lenient_failed": list(decision.lenient_failed()),
        "rewrites": dict(decision.rewrites),
        "text_chars": decision.text_chars,
        "checks": [check.model_dump(mode="json") for check in decision.checks],
    }


class Harness:
    """The code around the model. It makes every engine and library call."""

    def __init__(self, deps: Deps) -> None:
        self.deps = deps

    # plumbing -------------------------------------------------------------

    def _log(self, state: RunState, kind: str, **body: Any) -> None:
        envelope = state.envelope
        self.deps.log.write(kind, envelope.request_id, envelope.manifest, **body)

    def _record(self, state: RunState, **fields: Any) -> tuple[RunRecord, dict[str, RunRecord]]:
        record = RunRecord(
            run_id=f"r{len(state.runs) + 1}", plan_id=state.envelope.plan.plan_id, **fields
        )
        if record.kind == "weakness":
            self._log(
                state,
                "weakness_evaluation",
                run_id=record.run_id,
                subject=record.subject,
                library_version=record.version,
                input_hash=record.input_hash,
                measures=[m.model_dump() for m in record.weaknesses],
            )
        else:
            self._log(
                state,
                "engine_run",
                run_id=record.run_id,
                run_kind=record.kind,
                subject=record.subject,
                engine_version=record.version,
                input_hash=record.input_hash,
                market_set=record.market_set,
                seed=record.seed,
                metrics=record.simulate.metrics if record.simulate else None,
                unfunded_rate=record.simulate.unfunded_rate if record.simulate else None,
                empty_account_draws=(
                    record.simulate.empty_account_draws if record.simulate else None
                ),
                # The plan's years on its mean path (MVP1 step 3), which the phases read.
                yearly=(
                    [year.model_dump(mode="json") for year in record.simulate.yearly]
                    if record.simulate
                    else None
                ),
                # What each path did and the estate on the mean path (cashflow phases,
                # step 1). The simulator's per-path tax trace is never on the result.
                paths=(
                    record.simulate.paths.model_dump(mode="json")
                    if record.simulate and record.simulate.paths
                    else None
                ),
                estate=(
                    record.simulate.estate.model_dump(mode="json")
                    if record.simulate and record.simulate.estate
                    else None
                ),
                objective_value=record.optimize.objective_value if record.optimize else None,
                objective=record.optimize.objective if record.optimize else None,
                need=(
                    record.optimize.need.model_dump(mode="json")
                    if record.optimize and record.optimize.need
                    else None
                ),
            )
        return record, {**state.runs, record.run_id: record}

    def _simulate(
        self, state: RunState, subject: Subject, solution: OptimizeResult | None
    ) -> tuple[RunRecord, dict[str, RunRecord]]:
        plan = state.envelope.plan
        # The harness, not the caller or the agent, attaches the market set and seed.
        market = MARKET_SETS[state.envelope.market_set]
        simulator = self.deps.engines.simulator
        result = simulator.simulate(plan, solution, market)
        self._check_simulation(result, plan.plan_id, solution)
        return self._record(
            state,
            kind="simulate",
            subject=subject,
            input_hash=input_hash(
                plan.model_dump(mode="json"),
                solution.model_dump(mode="json") if solution else None,
                market.name,
                market.seed,
            ),
            version=simulator.version,
            market_set=market.name,
            seed=market.seed,
            simulate=result,
        )

    @staticmethod
    def _check_simulation(
        result: SimulateResult, plan_id: str, solution: OptimizeResult | None
    ) -> None:
        expected = solution.strategy_id if solution else None
        if (result.plan_id, result.strategy_id) != (plan_id, expected):
            raise HarnessError("the simulator answered for a different plan or strategy")
        missing = sorted(set(METRICS) - set(result.metrics))
        if missing:
            raise HarnessError(f"the simulator did not return {', '.join(missing)}")

    def _weaknesses(
        self,
        state: RunState,
        subject: Subject,
        solution: OptimizeResult | None,
        simulation: RunRecord,
    ) -> tuple[RunRecord, dict[str, RunRecord]]:
        library = self.deps.weaknesses
        plan = state.envelope.plan
        measures = library.evaluate(
            PlanSubject(
                subject=subject, plan=plan, solution=solution, simulation=simulation.simulate
            )
        )
        return self._record(
            state,
            kind="weakness",
            subject=subject,
            input_hash=input_hash(plan.model_dump(mode="json"), simulation.run_id, library.version),
            version=library.version,
            weaknesses=measures,
        )

    # 1 Evaluate -----------------------------------------------------------

    def evaluate(self, state: RunState) -> dict[str, Any]:
        plan = state.envelope.plan
        self._log(
            state,
            "input_snapshot",
            plan_id=plan.plan_id,
            schema_version=plan.schema_version,
            plan_hash=input_hash(plan.model_dump(mode="json")),
            market_set=state.envelope.market_set,
            # The plan in full, so a logged run can be run again from its log.
            plan=plan.model_dump(mode="json"),
        )
        try:
            simulated, runs = self._simulate(state, "base", None)
        except CannotRepresent as error:
            return _handoff(error)
        state = state.model_copy(update={"runs": runs})
        found, runs = self._weaknesses(state, "base", None, simulated)
        return {
            "runs": runs,
            "base_simulation": simulated.run_id,
            "base_weaknesses": found.run_id,
            "route": "optimize",
        }

    # 2 Optimize and 3 Simulate ---------------------------------------------

    def optimize(self, state: RunState) -> dict[str, Any]:
        plan = state.envelope.plan
        optimizer = self.deps.engines.optimizer
        try:
            result = optimizer.optimize(plan, STRATEGY_ID)
        except CannotRepresent as error:
            return _handoff(error)
        if (result.plan_id, result.strategy_id) != (plan.plan_id, STRATEGY_ID):
            raise HarnessError("the optimizer answered for a different plan or strategy")
        solved, runs = self._record(
            state,
            kind="optimize",
            subject="optimized",
            input_hash=input_hash(plan.model_dump(mode="json"), STRATEGY_ID),
            version=optimizer.version,
            optimize=result,
        )
        return {"runs": runs, "optimization": solved.run_id, "route": "simulate"}

    def simulate(self, state: RunState) -> dict[str, Any]:
        solution = state.runs[state.optimization].optimize
        try:
            simulated, runs = self._simulate(state, "optimized", solution)
        except CannotRepresent as error:
            return _handoff(error)
        return {"runs": runs, "optimized_simulation": simulated.run_id, "route": "compare"}

    # 4 Compare ------------------------------------------------------------

    def compare(self, state: RunState) -> dict[str, Any]:
        solution = state.runs[state.optimization].optimize
        simulated = state.runs[state.optimized_simulation]
        found, runs = self._weaknesses(state, "optimized", solution, simulated)
        comparison = compare(
            base_sim=runs[state.base_simulation],
            optimized_sim=simulated,
            base_weaknesses=runs[state.base_weaknesses],
            optimized_weaknesses=found,
        )
        # The phases, when both simulations have yearly rows: judged at the need the
        # optimizer judged the plans at, else the first row's. Each path's tax and
        # savings, where the simulator kept them, feed the path evidence; the traces
        # themselves are never logged.
        plan = state.envelope.plan
        market = MARKET_SETS[state.envelope.market_set]
        simulator = self.deps.engines.simulator
        traces = (
            path_trace_of(simulator, plan, None, market),
            path_trace_of(simulator, plan, solution, market),
        )
        try:
            phases = from_runs(
                runs[state.base_simulation],
                simulated,
                need=solution.need.judged_at if solution.need is not None else None,
                traces=traces,
            )
        except PhaseInputError as error:
            raise HarnessError(f"the phases cannot be built: {error}") from error
        if phases is not None:
            # The library places its weaknesses among the phases; code names one in a
            # phase only where the tag table allows.
            placements = self.deps.weaknesses.place(
                PlanSubject(
                    subject="base",
                    plan=plan,
                    solution=None,
                    simulation=runs[state.base_simulation].simulate,
                ),
                PlanSubject(
                    subject="optimized", plan=plan, solution=solution, simulation=simulated.simulate
                ),
                phases.phases,
                phases.changes,
            )
            tagged = tags.judge(
                comparison.weaknesses, placements, phases.phases, phases.changes, phases.links
            )
            # Each changed phase's most impactful change, sized by replaying the
            # optimized plan with it taken out of the phase's years.
            replays, undo = _undo(simulator, plan, solution, market, phases, simulated)
            comparison = comparison.model_copy(
                update={
                    "phases": phases.phases,
                    "changes": phases.changes,
                    "rollup": phases.rollup,
                    "links": phases.links + replays,
                    "path_evidence": phases.path_evidence,
                    "path_traces": _path_traces(
                        simulator, traces, runs[state.base_simulation], simulated
                    ),
                    "placements": placements,
                    "tags": tagged.tags,
                    "comparison_rules": COMPARISON_RULES_VERSION,
                    "undo": undo,
                }
            )
        # Sums and year counts, never averages.
        self._log(state, "comparison", **comparison.model_dump(mode="json"))
        return {
            "runs": runs,
            "optimized_weaknesses": found.run_id,
            "comparison": comparison,
            "route": "explain",
        }

    # 5 Explain and 6 Guard -------------------------------------------------

    def explain(self, state: RunState) -> dict[str, Any]:
        envelope = state.envelope
        rules = self.deps.engines.replay_rules
        if rules is not None and rules not in RULE_WORDS:
            raise HarnessError(f"no words for the replay rules {rules!r}")
        # The optimize run says what the plan was solved for and the need it is judged at.
        # Packet 2 is packet 1 for a comparison without phases; engines that name no
        # replay rules (the stub) get packet 1, since a phase states the base plan's order.
        build = build_packet2 if rules is not None else build_packet
        packet = build(
            state.comparison,
            request_id=envelope.request_id,
            packet_id=f"{envelope.request_id}-p1",
            market_set=envelope.market_set,
            optimization=state.runs.get(state.optimization) if state.optimization else None,
            **({"rule_words": RULE_WORDS[rules]} if rules is not None else {}),
        )
        # The analyst agent words the explanation, with the agent persona. A call that
        # fails is a wording with its error and no text: the code-written reply is sent.
        started = time.monotonic()
        try:
            wording = self.deps.policy.word_claims(packet, envelope.render)
        except SPEND_STOPS:
            raise
        except Exception as error:
            wording = Wording(text="", model=self.deps.policy.model_id, error=describe_error(error))
        seconds = round(time.monotonic() - started, 3)
        self._log(
            state,
            "render",
            packet_id=packet.packet_id,
            render=envelope.render,
            model=wording.model,
            declined=wording.declined,
            error=wording.error,
            input_tokens=wording.input_tokens,
            output_tokens=wording.output_tokens,
            seconds=wording.seconds,
            cost_usd=wording.cost_usd,
        )
        return {
            "packet": packet,
            "wording": wording,
            "wording_seconds": seconds,
            "text": wording.text,
            "route": "guard",
        }

    def guard(self, state: RunState) -> dict[str, Any]:
        """Check the last text before a person reads it. Wording the strict decision
        blocks, a declined request and a failed call are replaced by the code-written
        reply, which must pass it. The phase table is appended after, unread by the
        guard: code prints it from the comparison."""
        packet, wording = state.packet, state.wording
        started = time.monotonic()
        decision = output_guard(state.text or "", packet)
        guard_seconds = round(time.monotonic() - started, 3)
        because = (
            "call_failed"
            if wording.error is not None
            else "declined"
            if wording.declined
            else "blocked"
            if not decision.passed
            else None
        )
        text, fallback = state.text, None
        # Packet 2's code-written prose is one paragraph a claim, then its table; packet
        # 1's is one paragraph, with no table.
        phased = any(c.kind == "phase" for c in packet.claims)
        if because is not None:
            text = code_written_prose(packet) if phased else standard_honest_reply(packet)
            fallback = output_guard(text, packet)
        table = phase_table(state.comparison) if phased else None
        self._log(
            state,
            "guard_decision",
            passed=decision.passed,
            failed=decision.failed(),
            policy_version=decision.policy_version,
            standard_reply_used=because is not None,
        )
        render = state.envelope.render
        self._log(
            state,
            "reply_attempt",
            attempt=1,
            plan_id=packet.plan_id,
            packet_id=packet.packet_id,
            render=render,
            # What the model was sent: the system prompt for this render and the claims
            # payload, by hash (the packet below rebuilds the payload).
            prompt_hash=text_hash(render_prompt(render)),
            payload_hash=text_hash(_claims_payload(packet)),
            packet=packet.model_dump(mode="json"),
            model=wording.model,
            # The model's text in full, sent or not, and the table appended to the prose
            # sent.
            text=wording.text,
            table=table,
            declined=wording.declined,
            declined_text=wording.declined_text,
            error=wording.error,
            stop_reason=wording.stop_reason,
            stop_details=wording.stop_details,
            message_id=wording.message_id,
            calls=wording.calls,
            input_tokens=wording.input_tokens,
            output_tokens=wording.output_tokens,
            cost_usd=wording.cost_usd,
            model_seconds=wording.seconds,
            wording_seconds=state.wording_seconds,
            guard_seconds=guard_seconds,
            guard=guard_record(decision),
            sent="model" if because is None else "code_written",
            code_written_because=because,
            code_written_guard=None if fallback is None else guard_record(fallback),
        )
        # Logged first: the wording the run failed on stays in the log.
        if fallback is not None and not fallback.passed:
            raise HarnessError(f"the standard reply failed the guard: {fallback.failed()}")
        return {
            "guard_decision": decision,
            "text": text,
            "table": table,
            "standard_reply_used": because is not None,
        }

    def respond(self, state: RunState) -> dict[str, Any]:
        envelope = state.envelope
        if state.handoff:
            response = PlanResponse(
                request_id=envelope.request_id,
                status="handed_to_advisor",
                reason_code=state.handoff,
                note=state.handoff_detail,
                plan_id=envelope.plan.plan_id,
                run_ids=tuple(state.runs),
            )
        else:
            response = PlanResponse(
                request_id=envelope.request_id,
                status="answered",
                plan_id=envelope.plan.plan_id,
                comparison=state.comparison,
                claims=state.packet,
                text=state.text if state.table is None else f"{state.text}\n\n{state.table}",
                table=state.table,
                standard_reply_used=state.standard_reply_used,
                run_ids=tuple(state.runs),
            )
        self._log(
            state,
            "final_output",
            status=response.status,
            reason_code=response.reason_code,
            detail=state.handoff_detail,
            text=response.text,
            standard_reply_used=response.standard_reply_used,
        )
        return {"response": response}


def _route(state: RunState) -> str:
    return state.route


def build_graph(deps: Deps) -> CompiledStateGraph:
    """Compile the run. No checkpointer: the agent is stateless and a run is one request."""
    harness = Harness(deps)
    graph = StateGraph(RunState)
    for name in ("evaluate", "optimize", "simulate", "compare", "explain", "guard", "respond"):
        graph.add_node(name, getattr(harness, name))
    graph.add_edge(START, "evaluate")
    graph.add_conditional_edges("evaluate", _route, ["optimize", "respond"])
    graph.add_conditional_edges("optimize", _route, ["simulate", "respond"])
    graph.add_conditional_edges("simulate", _route, ["compare", "respond"])
    graph.add_edge("compare", "explain")
    graph.add_edge("explain", "guard")
    graph.add_edge("guard", "respond")
    graph.add_edge("respond", END)
    return graph.compile(name="analyst_agent")
