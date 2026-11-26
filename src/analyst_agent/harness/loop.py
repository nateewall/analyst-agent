"""The six-step loop as a LangGraph graph.

    1 Frame     agent    reads the scope record, runs the data-gap report and the evaluator
    2 Optimize  engine   solves for the best cashflows
    3 Simulate  engine   runs the strategy on the request's market set
    4 Check     code     target or threshold check, counts the pass against the budget
    5 Adjust    agent    picks the next move and makes one typed model edit, back to 2
    6 Report    agent    re-runs the evaluator, builds the claims and words them

The harness starts every pass, attaches the market set and seed, and runs the check
after every simulation. The agent acts at steps 1, 5 and 6 and never at the check.
"""

from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from pydantic import BaseModel

from ..agent.runner import run_skill
from ..contracts import Ask, ResponseEnvelope, VersionSummary
from ..explain.guard import output_guard
from ..explain.render import standard_honest_reply
from ..metrics import cost_vs
from ..placeholders import MARKET_SETS
from ..skills import INPUT_MODELS, SkillContract
from ..tools import Rejection, ToolContext, ToolGate
from ..workspace import UnknownId, Workspace, input_hash
from .checks import stop_rule, target_check, threshold_check
from .deps import Deps
from .state import LoopState


class HarnessError(RuntimeError):
    """A team-written step failed in a way that is a bug, not a caller error."""


class Harness:
    """The code around the model. It owns the scope, the checks, the budget and the stop."""

    def __init__(self, deps: Deps) -> None:
        self.deps = deps

    # plumbing -------------------------------------------------------------

    def _workspace(self, state: LoopState) -> Workspace:
        return self.deps.workspaces.get(state.request.workspace_id)

    def _skill(self, state: LoopState) -> SkillContract:
        return self.deps.skills[state.request.skill]

    def _gate(self, state: LoopState) -> ToolGate:
        request = state.request
        workspace = self._workspace(state)
        ctx = ToolContext(
            workspace=workspace,
            engines=self.deps.engines,
            profile=request.profile,
            request_id=request.request_id,
            # The harness, not the agent, attaches the market set and seed.
            market_set=MARKET_SETS[workspace.scope.market_set],
            passes_used=state.passes,
        )
        return ToolGate(self.deps.tools, ctx, self.deps.log, request.manifest)

    def _as(self, gate: ToolGate, skill_name: str, tool: str, args: dict[str, Any]) -> BaseModel:
        """Call a tool as the agent running a skill, under that skill's allowlist."""
        skill = self.deps.skills[skill_name]
        result = gate.call(tool, args, actor="agent", skill=skill.name, allowed=skill.tools)
        if isinstance(result, Rejection):
            raise HarnessError(f"{skill.name}.{tool} was rejected: {result.code} {result.detail}")
        return result

    def _log(self, state: LoopState, kind: str, **body: Any) -> None:
        self.deps.log.write(kind, state.request.request_id, state.request.manifest, **body)

    # 1 Frame --------------------------------------------------------------

    def frame(self, state: LoopState) -> dict[str, Any]:
        request = state.request
        workspace = self._workspace(state)
        gate = self._gate(state)
        current = workspace.version(workspace.current_id)

        self._as(gate, "data_gap_report", "get_scope", {"workspace_id": request.workspace_id})
        gaps = self._as(
            gate, "data_gap_report", "get_data_gaps", {"version_id": current.version_id}
        ).gaps
        self._log(
            state,
            "input_snapshot",
            plan_hash=input_hash(current.model.model_dump(mode="json")),
            data_tier=current.model.data_tier,
            data_as_of=current.model.data_as_of,
            gaps=[g.model_dump() for g in gaps],
        )
        blocking = next((g for g in gaps if g.blocking), None)
        if blocking is not None:
            ask = Ask(kind="document", field=blocking.field, document=blocking.document)
            return {"ask": ask, "route": "respond"}

        # The baseline: the current plan as it stands, on the request's market set.
        if workspace.latest_run(current.version_id, "simulate") is None:
            as_is = workspace.new_strategy(current.version_id, optimized=False)
            baseline = gate.call(
                "simulate_strategy", {"strategy_id": as_is.strategy_id}, actor="harness"
            )
            if isinstance(baseline, Rejection):
                return {"handoff": baseline.code, "route": "respond"}
        # The evaluator runs on the current plan before any recommendation exists.
        findings = self._as(
            gate, "plan_evaluator", "evaluate_plan", {"version_id": current.version_id}
        ).findings

        if self._skill(state).kind == "loop":
            optimal = workspace.ensure_optimal()
            return {"findings": findings, "version_id": optimal.version_id, "route": "optimize"}
        return {"findings": findings, "route": "report"}

    # 2 Optimize and 3 Simulate ---------------------------------------------

    def optimize(self, state: LoopState) -> dict[str, Any]:
        result = self._gate(state).call(
            "optimize_plan", {"version_id": state.version_id}, actor="harness"
        )
        if isinstance(result, Rejection):
            return {"handoff": result.code, "route": "respond"}
        return {"strategy_id": result.result.strategy_id, "route": "simulate"}

    def simulate(self, state: LoopState) -> dict[str, Any]:
        result = self._gate(state).call(
            "simulate_strategy", {"strategy_id": state.strategy_id}, actor="harness"
        )
        if isinstance(result, Rejection):
            return {"handoff": result.code, "route": "respond"}
        return {"route": "check"}

    # 4 Check --------------------------------------------------------------

    def check(self, state: LoopState) -> dict[str, Any]:
        workspace = self._workspace(state)
        skill = self._skill(state)
        scope = workspace.scope
        version = workspace.version(state.version_id)
        simulated = workspace.latest_run(version.version_id, "simulate")
        solved = workspace.latest_run(version.version_id, "optimize")
        figures = simulated.simulate.figures
        optimal = workspace.latest_run(workspace.optimal_id, "simulate").simulate.figures
        current = workspace.latest_run(workspace.current_id, "simulate").simulate.figures
        workspace.set_cost(version.version_id, cost_vs(optimal, figures))

        if skill.check == "threshold":
            result = threshold_check(figures, optimal, current, scope)
        else:
            result = target_check(figures, scope.objective)
        passes = state.passes + 1
        stop = stop_rule(
            result=result,
            stop_on_met=skill.stop_on_met,
            passes=passes,
            adjust_turns=state.adjust_turns,
            scope=scope,
        )

        target_gap = scope.objective.gap(figures.get(scope.objective.dimension))
        update: dict[str, Any] = {
            "passes": passes,
            "check_result": result,
            "explored": [*state.explored, version.version_id],
            "route": "report" if stop else "adjust",
        }
        if stop:
            update["stop_reason"] = stop
        if state.best_gap is None or target_gap <= state.best_gap:
            update |= {"best_version_id": version.version_id, "best_gap": target_gap}
        if result.kind == "threshold" and result.met and version.version_id != workspace.optimal_id:
            update["passing"] = [*state.passing, version.version_id]

        self._log(
            state,
            "pass_record",  # L1
            pass_number=passes,
            version_id=version.version_id,
            changed=version.edit.model_dump() if version.edit else None,
            source=version.source,
            run_ids=[solved.run_id, simulated.run_id],
            market_set=simulated.market_set,
            seed=simulated.seed,
        )
        self._log(
            state,
            "check_result",  # L3: scored apart from correctness
            pass_number=passes,
            check=result.kind,
            met=result.met,
            value=result.value,
            gap=result.gap,
            stop_reason=stop,
        )
        return update

    # 5 Adjust -------------------------------------------------------------

    def adjust(self, state: LoopState) -> dict[str, Any]:
        workspace = self._workspace(state)
        skill = self._skill(state)
        turn = state.adjust_turns + 1
        base_id = workspace.optimal_id if skill.edit_base == "optimal" else state.version_id
        inputs = INPUT_MODELS[skill.inputs].model_validate(state.request.inputs)
        brief = {
            # Typed fields only. The caller's free text never reaches the model.
            **inputs.model_dump(exclude={"note"}, exclude_none=True),
            "skill": skill.name,
            "workspace_id": workspace.workspace_id,
            "version_id": base_id,
            "strategy_id": workspace.latest_run(base_id, "optimize").strategy_id,
            "gap": state.check_result.gap,
            "adjust_turn": turn,
            "tried": state.tried,
        }
        outcome = run_skill(skill, self.deps.policy, self._gate(state), self.deps.tools, brief)
        if outcome.reason == "declined":
            return {"adjust_turns": turn, "handoff": "model_declined", "route": "respond"}
        if outcome.version_id is None:
            return {"adjust_turns": turn, "stop_reason": "no_allowed_move", "route": "report"}
        return {
            "adjust_turns": turn,
            "version_id": outcome.version_id,
            "tried": [*state.tried, outcome.edit],
            "route": "optimize",
        }

    # 6 Report -------------------------------------------------------------

    def _versions_to_report(self, state: LoopState, workspace: Workspace) -> list[str]:
        skill = self._skill(state)
        inputs = state.request.inputs
        if skill.kind == "loop":
            if skill.report_versions == "best":
                return [state.best_version_id or state.version_id]
            others = (
                state.passing
                if skill.report_versions == "passing"
                else [v for v in state.explored if v != workspace.optimal_id]
            )
            return [workspace.optimal_id, *others][:4]
        latest = next(
            (
                v
                for v in (workspace.review_head_id, workspace.optimal_id, workspace.current_id)
                if v and workspace.latest_run(v, "simulate")
            ),
            workspace.current_id,
        )
        if skill.name == "explain_engine_result":
            return [inputs.get("version_id") or latest]
        if skill.name == "compare_two_strategies":
            first = inputs.get("version_id") or latest
            second = inputs.get("other_version_id") or workspace.current_id
            return [first] if first == second else [first, second]
        return [workspace.current_id]

    def report(self, state: LoopState) -> dict[str, Any]:
        request = state.request
        workspace = self._workspace(state)
        gate = self._gate(state)
        version_ids = self._versions_to_report(state, workspace)
        try:
            unsimulated = [
                v
                for v in version_ids
                if workspace.latest_run(workspace.version(v).version_id, "simulate") is None
            ]
        except UnknownId:
            return {"refusal": "unknown_version", "route": "respond"}
        if unsimulated:
            return {"refusal": "no_run", "route": "respond"}

        findings = state.findings
        if version_ids[0] != workspace.current_id:
            # Re-run the evaluator on the recommended strategy: resolved, remaining or new.
            findings = self._as(
                gate,
                "plan_evaluator",
                "evaluate_plan",
                {"version_id": version_ids[0], "baseline_version_id": workspace.current_id},
            ).findings
        reporter = (
            "compare_two_strategies"
            if request.skill == "compare_two_strategies"
            else "explain_engine_result"
        )
        packet = self._as(gate, reporter, "build_report", {"version_ids": version_ids})
        # The analyst agent words the explanation, with the agent persona (see docs/agent-spec).
        text = self.deps.policy.word_claims(packet, request.render)
        self._log(
            state,
            "agent_step",
            step="render",
            skill="deliver_a_result",
            packet_id=packet.packet_id,
            render=request.render,
        )
        return {"findings": findings, "packet": packet, "text": text, "route": "guard"}

    def guard(self, state: LoopState) -> dict[str, Any]:
        """Check the last text before a person reads it. Blocked wording is replaced."""
        caller_text = tuple(v for v in state.request.inputs.values() if isinstance(v, str))
        decision = output_guard(state.text or "", state.packet, caller_text)
        text = state.text
        if not decision.passed:
            text = standard_honest_reply(state.packet)
            fallback = output_guard(text, state.packet, caller_text)
            if not fallback.passed:
                raise HarnessError(f"the standard reply failed the guard: {fallback.failed()}")
        self._log(
            state,
            "guard_decision",
            passed=decision.passed,
            failed=decision.failed(),
            policy_version=decision.policy_version,
            standard_reply_used=not decision.passed,
        )
        return {"guard_decision": decision, "text": text}

    def respond(self, state: LoopState) -> dict[str, Any]:
        request = state.request
        workspace = self._workspace(state)
        internal = request.profile == "internal"
        if state.refusal:
            response = ResponseEnvelope(
                request_id=request.request_id,
                status="refused",
                reason_code=state.refusal if internal else None,
            )
        elif state.handoff:
            response = ResponseEnvelope(
                request_id=request.request_id,
                status="handed_to_advisor",
                reason_code=state.handoff if internal else None,
            )
        elif state.ask:
            response = ResponseEnvelope(
                request_id=request.request_id, status="needs_input", ask=state.ask
            )
        else:
            reported = state.explored or list(state.packet.version_ids)
            unmet = state.stop_reason in ("budget_spent", "no_allowed_move") and state.best_gap
            response = ResponseEnvelope(
                request_id=request.request_id,
                status="answered",
                stop_reason=state.stop_reason,
                gap=state.best_gap if unmet and self._skill(state).stop_on_met else None,
                versions=tuple(self._summary(workspace, v) for v in dict.fromkeys(reported)),
                findings=state.findings,
                claims=state.packet,
                text=state.text,
            )
        self._log(
            state,
            "final_output",
            status=response.status,
            stop_reason=response.stop_reason,
            text=response.text,
        )
        return {"response": response}

    @staticmethod
    def _summary(workspace: Workspace, version_id: str) -> VersionSummary:
        version = workspace.version(version_id)
        return VersionSummary(
            version_id=version.version_id,
            parent_id=version.parent_id,
            source=version.source,
            run_ids=tuple(r.run_id for r in workspace.runs_for(version.version_id)),
            cost_vs_optimal=workspace.cost(version.version_id),
        )


def _route(state: LoopState) -> str:
    return state.route


def build_graph(deps: Deps) -> CompiledStateGraph:
    """Compile the loop. No checkpointer: the agent is stateless, the workspace is not."""
    harness = Harness(deps)
    graph = StateGraph(LoopState)
    for name in ("frame", "optimize", "simulate", "check", "adjust", "report", "guard", "respond"):
        graph.add_node(name, getattr(harness, name))

    graph.add_edge(START, "frame")
    graph.add_conditional_edges("frame", _route, ["optimize", "report", "respond"])
    graph.add_conditional_edges("optimize", _route, ["simulate", "respond"])
    graph.add_conditional_edges("simulate", _route, ["check", "respond"])
    graph.add_conditional_edges("check", _route, ["adjust", "report"])
    graph.add_conditional_edges("adjust", _route, ["optimize", "report", "respond"])
    graph.add_conditional_edges("report", _route, ["guard", "respond"])
    graph.add_edge("guard", "respond")
    graph.add_edge("respond", END)
    # Four steps per pass, so the default recursion limit is too low for a long budget.
    return graph.compile(name="analyst_agent").with_config(recursion_limit=200)
