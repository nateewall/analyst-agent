"""Engine tools. Only the harness calls these: the agent cannot start a pass."""

from ..contracts import Frozen, OptimizeResult, SimulateResult
from ..engines import CannotRepresent
from .base import ToolContext, ToolRejected
from .frame import VersionIn


class OptimizeOut(Frozen):
    run_id: str
    result: OptimizeResult


def optimize_plan(ctx: ToolContext, args: VersionIn) -> OptimizeOut:
    workspace = ctx.workspace
    version = workspace.version(args.version_id)
    if version.slot == "current":
        raise ToolRejected("read_only", "the current plan is not re-solved in place")
    strategy = workspace.new_strategy(version.version_id, optimized=True)
    try:
        result = ctx.engines.optimizer.solve(version, strategy.strategy_id)
    except CannotRepresent as error:
        raise ToolRejected("cannot_represent", str(error)) from None
    run = workspace.record_run(
        strategy=strategy, engine_version=ctx.engines.optimizer.version, result=result
    )
    return OptimizeOut(run_id=run.run_id, result=result)


class SimulateIn(Frozen):
    # No market set and no seed: the harness supplies both through the context.
    strategy_id: str


class SimulateOut(Frozen):
    run_id: str
    market_set: str
    result: SimulateResult


def simulate_strategy(ctx: ToolContext, args: SimulateIn) -> SimulateOut:
    workspace = ctx.workspace
    strategy = workspace.strategy(args.strategy_id)
    solution = None
    if strategy.optimized:
        solved = workspace.run_for_strategy(strategy.strategy_id, "optimize")
        if solved is None:
            raise ToolRejected("no_run", f"{strategy.strategy_id} has no optimizer run")
        solution = solved.optimize
    try:
        result = ctx.engines.simulator.run(strategy, ctx.market_set, solution)
    except CannotRepresent as error:
        raise ToolRejected("cannot_represent", str(error)) from None
    run = workspace.record_run(
        strategy=strategy,
        engine_version=ctx.engines.simulator.version,
        result=result,
        market_set=ctx.market_set.name,
        seed=ctx.market_set.seed,
    )
    return SimulateOut(run_id=run.run_id, market_set=ctx.market_set.name, result=result)
