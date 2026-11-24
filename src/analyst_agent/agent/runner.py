"""Runs one skill: the agent proposes tool calls, the gate decides and executes them."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal

from ..skills import SkillContract
from ..tools import Rejection, ToolGate, ToolSpec
from .policy import AgentPolicy, ModelDeclined

# How many model turns one Adjust step may take before the harness calls it stuck.
MAX_SKILL_TURNS = 6


@dataclass(frozen=True)
class SkillOutcome:
    reason: Literal["edited", "no_move", "declined", "turn_limit"]
    version_id: str | None = None
    edit: dict[str, Any] | None = None


def run_skill(
    skill: SkillContract,
    policy: AgentPolicy,
    gate: ToolGate,
    tools: Mapping[str, ToolSpec],
    brief: dict[str, Any],
) -> SkillOutcome:
    """Run a loop skill until it makes one typed edit, or has no move left.

    The skill's tool set is fixed here, before the agent reads anything. A call to any
    other tool comes back as a typed rejection.
    """
    visible = [tools[name] for name in skill.tools]
    session = policy.start(skill, visible, brief)
    menu: dict[str, Any] | None = None

    for _ in range(MAX_SKILL_TURNS):
        try:
            calls = session.next_calls()
        except ModelDeclined:
            return SkillOutcome("declined")
        if not calls:
            return SkillOutcome("no_move")
        for call in calls:
            result = gate.call(
                call.name, call.args, actor="agent", skill=skill.name, allowed=skill.tools
            )
            payload = result.model_dump(mode="json")
            session.observe(call, payload)
            if isinstance(result, Rejection):
                continue
            if call.name == "edit_model":
                # L2: the options, their ranks, and the one chosen.
                gate.log.write(
                    "agent_step",
                    gate.ctx.request_id,
                    gate.manifest,
                    step="choice",
                    skill=skill.name,
                    options=menu,
                    chosen=call.args.get("edit"),
                    version_id=result.version_id,
                )
                return SkillOutcome("edited", result.version_id, call.args.get("edit"))
            menu = payload
    return SkillOutcome("turn_limit")
