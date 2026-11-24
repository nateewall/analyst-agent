"""Menu tools: what the agent may choose from at Adjust. All read-only."""

import math

from ..contracts import CheapDecision, Frozen, LeverName
from ..libraries import RULE_LIBRARY_VERSION, Rule, rules_for
from .base import ToolContext, ToolRejected
from .frame import VersionIn, simulated


class StrategyIn(Frozen):
    strategy_id: str


class SensitivitiesOut(Frozen):
    run_id: str
    decisions: tuple[CheapDecision, ...]


def get_sensitivities(ctx: ToolContext, args: StrategyIn) -> SensitivitiesOut:
    run = ctx.workspace.run_for_strategy(
        ctx.workspace.strategy(args.strategy_id).strategy_id, "optimize"
    )
    if run is None:
        raise ToolRejected("no_run", f"{args.strategy_id} has no optimizer run")
    decisions = run.optimize.cheap_decisions
    if ctx.profile == "external":
        # Sensitivities are coarse for outside callers.
        decisions = tuple(
            d.model_copy(update={"cost_bp": float(5 * math.ceil(d.cost_bp / 5))}) for d in decisions
        )
    return SensitivitiesOut(
        run_id=run.run_id, decisions=tuple(sorted(decisions, key=lambda d: d.cost_bp))
    )


class LeverOption(Frozen):
    rank: int
    lever: LeverName
    value: float
    steps: int
    expected_gain: float
    sacrifice: float
    gain_per_sacrifice: float
    reaches_target: bool


class RankedLeversOut(Frozen):
    run_id: str
    gap: float
    options: tuple[LeverOption, ...]


def rank_levers(ctx: ToolContext, args: VersionIn) -> RankedLeversOut:
    """Rank allowed levers by gain per unit of sacrifice.

    The target is read from the scope record, not passed in: the agent cannot supply
    one. For each lever the option is the smallest change that reaches the target, or
    the largest the bounds allow.
    """
    workspace = ctx.workspace
    scope = workspace.scope
    version = workspace.version(args.version_id)
    optimized = workspace.latest_run(version.version_id, "optimize")
    if optimized is None:
        raise ToolRejected("no_run", f"{args.version_id} has no optimizer run")
    figures = simulated(workspace, version.version_id).simulate.figures
    gap = scope.objective.gap(figures.get(scope.objective.dimension))

    options = []
    for sensitivity in optimized.optimize.sensitivities:
        bound = scope.lever(sensitivity.lever)
        if bound is None or sensitivity.gain_per_step <= 0:
            continue
        current = getattr(version.model, sensitivity.lever)
        up = bound.helpful_direction == "up"
        room = (bound.maximum - current) if up else (current - bound.minimum)
        max_steps = math.floor(room / bound.step + 1e-9)
        if max_steps < 1:
            continue
        needed = max(1, math.ceil(gap / sensitivity.gain_per_step - 1e-9))
        steps = min(needed, max_steps)
        gain = round(steps * sensitivity.gain_per_step, 4)
        sacrifice = round(steps * bound.sacrifice_per_step, 4)
        options.append(
            {
                "lever": sensitivity.lever,
                "value": round(current + steps * bound.step * (1 if up else -1), 4),
                "steps": steps,
                "expected_gain": gain,
                "sacrifice": sacrifice,
                "gain_per_sacrifice": round(gain / sacrifice, 6) if sacrifice else math.inf,
                "reaches_target": gain + 1e-9 >= gap,
            }
        )
    options.sort(key=lambda o: (-o["gain_per_sacrifice"], o["sacrifice"]))
    return RankedLeversOut(
        run_id=optimized.run_id,
        gap=gap,
        options=tuple(LeverOption(rank=i + 1, **o) for i, o in enumerate(options)),
    )


class RulesOut(Frozen):
    library_version: str
    rules: tuple[Rule, ...]


def get_rules(ctx: ToolContext, args: VersionIn) -> RulesOut:
    model = ctx.workspace.version(args.version_id).model
    return RulesOut(library_version=RULE_LIBRARY_VERSION, rules=rules_for(model))
