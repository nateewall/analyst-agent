"""Owl as the prototype optimizer and simulator (``ANALYST_AGENT_ENGINES=owl``).

Owl (https://github.com/mdlacasse/Owl, package ``owlplanner``) is an open-source US
retirement planner that optimizes withdrawals, Roth conversions and spending with
linear programming. It is GPL-3.0 licensed, so it is an optional dependency group:

    uv sync --group owl

One `owl_engines` factory serves both seams: the single run's `Optimizer` and
`Simulator`, and the counterfactual tools' scenario-aware engines
(`Engines.counterfactual`). Both run on `core.OwlCore`, so the counterfactual base
column reproduces the single run's figures exactly on the same market set.

Owl optimizes; it does not simulate. The simulator is the replay (`replay/`): the
optimized plan's own rule, V0h, and the fixed order for the base plan, B0h, played
forward on every market path with no Owl solve and no hindsight. V0h is the study's V0
with the HSA paying for anything from 65 (since MVP1 step 2b) and spent down by the
plan's end, beyond what later years' medical costs will use (since 2026-12-09); its
top-up draws the HSA beyond the year's medical costs only after Roth (since
2026-12-10). B0h is the study's B0 with the HSA paying for anything from 65, still
drawn last, with no spend-down (since 2026-12-09). A plan the replay does not cover is
handed to the advisor with a note (`replay.gate`).

Plans are Owl cases (`case.OWL_SCHEMA`); see `case.py` for the body, `market.py` for
the assumptions and scenario library, `core.py` for how Owl's figures are made and
what they mean, and `replay/` for the two rules. Read core.py before quoting a figure.
"""

import threading
from collections import OrderedDict

from ...contracts import (
    OptimizeResult,
    PlanDocument,
    SimulatedPaths,
    SimulateResult,
    SpendingNeed,
    YearCashflow,
)
from ...counterfactual import (
    BASE,
    OPTIMIZER_DEFAULT,
    Carry,
    FixedEvaluation,
    ResolvedScenario,
    Sensitivity,
    SolveFailed,
    SolveResult,
    Strategy,
    StrategyForm,
    strategy_from_optimize,
)
from ...counterfactual.records import plan_version
from ...placeholders import MarketSet
from ..base import ENGINE_CONTRACT_VERSION, CannotRepresent, Engines, PathTrace
from . import clock, market
from .case import OWL_SCHEMA, OwlCase
from .core import NotSettled, OwlCore
from .undo import OwlUndo

OWL_VERSION_PIN = "2026.11.19"
# The adapter's own version: it decides how Owl's output becomes figures, so a change
# here changes the figures as much as a new Owl release. Bump it with any such change.
# 3: Owl's today is pinned to the planning date (clock.py). 4: a plan that cannot fund
# its stated need is judged at the most it can fund (core.OwlCore.need). 5: the
# simulator is the replay: V0 for the optimized plan, the fixed order B0 for the base
# plan (replay/). 6: a couple's case that leaves the surplus split unset deposits each
# surplus with the spouse who holds the savings (case.py), where Owl would split it.
# 7 (2026-12-09): Owl solves under the 2025 tax law with no end date (scenario library 1,
# market.py), and the replay holds a strategy's ordinary income to the exact ordinary
# income of its own flows, not to Owl's charged value (replay.params.plan_inputs).
# 8 (cashflow phases, step 1): a simulation also reports what each path did
# (SimulatedPaths) and the estate on the mean path, each yearly row says whether its year
# is funded within the success tolerance, and the simulator keeps each path's tax to date
# and savings behind the tax-detail switch (path_trace). No figure changes.
# (Cashflow phases, step 5b: the simulator also replays the optimized plan with one change
# taken out of some years, behind its own switch (undo_reader, undo.py, version
# undo.UNDO_VERSION). No figure changes, so the adapter's version stays.)
ADAPTER_VERSION = "8"
# The replay's own version, on the simulator's: the rules revision (replay.RULE_REVISION),
# with the base plan's fixed order and the rescue of a path within the solve's precision.
# replay2 (MVP1 step 2b): a strategy is replayed by V0h, V0 with the HSA for any use from
# 65 and spent down by the plan's end; the base plan's B0 is unchanged.
# replay3 (2026-12-09): V0h spends down only the HSA balance beyond what later years'
# medical costs will use, and the base plan is replayed by B0h, B0 with the HSA for any
# use from 65 and no spend-down.
# replay4 (2026-12-10): V0h's top-up draws the HSA beyond the year's medical costs only
# after Roth; the base plan's B0h is unchanged.
# replay5 (cashflow phases, step 1): the replay also reports, when asked, each path's tax
# to date and savings; the mean path gives the estate before and after heirs' tax and
# judges each year against the tolerance. Both rules are unchanged.
REPLAY_VERSION = "replay5-v0hb0hr20261210"

__all__ = ["OWL_SCHEMA", "OwlCore", "OwlCase", "owl_engines", "owl_library"]

owl_library = market.owl_library


def _owl_version() -> str:
    from importlib.metadata import version

    return version("owlplanner")


class _Cores:
    """One OwlCore per plan content, kept for a few plans so the spending need, the
    validated case and the solved plans the replay reads are not rebuilt on every call.
    A core that drops out is rebuilt; it recovers the base optimum (core.solved_for)."""

    def __init__(self, version: str, size: int = 8) -> None:
        self._cores: OrderedDict[str, OwlCore] = OrderedDict()
        self._lock = threading.Lock()
        self._size = size
        self.version = version  # the optimizer's, which the core's solves come from

    def get(self, plan: PlanDocument) -> OwlCore:
        key = plan_version(plan)
        with self._lock:
            core = self._cores.get(key)
            if core is None:
                core = OwlCore(OwlCase.from_document(plan), self.version)
                self._cores[key] = core
                if len(self._cores) > self._size:
                    self._cores.popitem(last=False)
            self._cores.move_to_end(key)
            return core


# the single run ---------------------------------------------------------------


class OwlOptimizer:
    def __init__(self, cores: _Cores, version: str) -> None:
        self._cores, self.version = cores, version

    def optimize(self, plan: PlanDocument, strategy_id: str) -> OptimizeResult:
        core = self._cores.get(plan)
        need = None
        try:
            if core.case.objective == "maxBequest":
                need = core.need()
                solved, objective = need.optimum, need.objective
            else:
                solved, objective = core.optimum(), core.case.objective
        except SolveFailed as error:
            raise CannotRepresent(f"Owl could not solve the plan: {error}") from None
        strategy = core.strategy(solved, "Recommended", "recommended", BASE)
        owl = solved.plan
        n = int(owl.N_n)
        first_age = int(owl.year_n[0]) - int(
            str(core.case.case["basic_info"]["date_of_birth"][0])[:4]
        )
        yearly = tuple(
            YearCashflow(
                age=first_age + k,
                contribution=float(owl.kappa_ijn[:, :, k].sum()),
                conversion=float(owl.x_in[:, k].sum()),
                withdrawal=float(owl.w_ijn[:, :, k].sum()),
            )
            for k in range(n)
        )
        return OptimizeResult(
            strategy_id=strategy_id,
            plan_id=plan.plan_id,
            yearly=yearly,
            objective=objective,
            objective_value=solved.objective_value,
            decisions=dict(strategy.decisions),
            first_year=strategy.first_year,
            need=None
            if need is None
            else SpendingNeed(
                stated=need.stated,
                judged_at=need.judged_at,
                short=need.short,
                fundable=need.fundable,
                note=need.note,
            ),
        )


class OwlSimulator:
    """The single run's simulator. With ``path_tax_detail`` (the settings' switch, on by
    default) it also keeps, for the last few simulations, each path's tax paid to date
    and savings held (`PathTrace`), read back by `path_trace`; never on the result. A
    run simulates both its plans once, so it finds its own traces unless other runs on
    the same simulator have since simulated more than two plans, and then
    `path_trace` returns None."""

    # Simulations whose trace is kept: a run simulates both plans once.
    TRACES = 4

    def __init__(
        self,
        cores: _Cores,
        version: str,
        path_tax_detail: bool = True,
        undo_replays: bool = True,
    ) -> None:
        self._cores, self.version = cores, version
        self.path_tax_detail = path_tax_detail
        self.undo_replays = undo_replays
        self._traces: OrderedDict[tuple, PathTrace] = OrderedDict()
        self._lock = threading.Lock()

    def _strategy(self, core: OwlCore, solution: OptimizeResult | None):
        return core.as_it_stands() if solution is None else strategy_from_optimize(solution)

    def simulate(
        self, plan: PlanDocument, solution: OptimizeResult | None, market_set: MarketSet
    ) -> SimulateResult:
        """The base plan (``solution=None``) replayed by the fixed order, or the
        optimizer's strategy replayed by its own rule, on the market set's paths, with
        what each path did (`SimulatedPaths`), and the plan's years and estate on its
        mean path (`core.OwlCore.mean_path`)."""
        core = self._cores.get(plan)
        strategy = self._strategy(core, solution)
        bank = market.bank_for(market_set, core.horizon())
        scenario = market.replay_library().resolve(BASE)
        try:
            outcome = core.outcome(
                strategy, scenario, bank, REPLAY_CARRY, trace=self.path_tax_detail
            )
            outcomes = core.path_outcomes(outcome, strategy, scenario, bank)
            mean = core.mean_path(strategy)
        except SolveFailed as error:
            raise CannotRepresent(str(error)) from None
        if outcome.trace is not None:
            key = (plan_version(plan), strategy.fingerprint, bank.fingerprint)
            trace = PathTrace(
                tax_to_date=outcome.trace["tax_to_date"], savings=outcome.trace["savings"]
            )
            with self._lock:
                self._traces[key] = trace
                self._traces.move_to_end(key)
                while len(self._traces) > self.TRACES:
                    self._traces.popitem(last=False)
        return SimulateResult(
            plan_id=plan.plan_id,
            strategy_id=solution.strategy_id if solution else None,
            metrics=dict(outcomes.figures),
            unfunded_rate=outcomes.unfunded_rate,
            empty_account_draws=dict(outcomes.empty_account_draws),
            yearly=mean.rows,
            paths=_simulated_paths(outcome),
            estate=mean.estate,
        )

    def path_trace(
        self, plan: PlanDocument, solution: OptimizeResult | None, market_set: MarketSet
    ) -> PathTrace | None:
        """The trace kept when this plan and strategy were last simulated on this market
        set; None when the switch is off or they have not been (or have dropped out)."""
        if not self.path_tax_detail:
            return None
        core = self._cores.get(plan)
        strategy = self._strategy(core, solution)
        bank = market.bank_for(market_set, core.horizon())
        with self._lock:
            return self._traces.get((plan_version(plan), strategy.fingerprint, bank.fingerprint))

    def undo_reader(
        self, plan: PlanDocument, solution: OptimizeResult, market_set: MarketSet
    ) -> OwlUndo | None:
        """The optimized plan's undo replays (`undo.OwlUndo`); None when the switch is
        off or the replay cannot carry this strategy. ``market_set`` is not read: the
        replays are on the average-return path."""
        if not self.undo_replays:
            return None
        core = self._cores.get(plan)
        try:
            strategy = self._strategy(core, solution)
            core.check_first_year(strategy)
            return OwlUndo(core, strategy, solution.objective)
        except (CannotRepresent, SolveFailed):
            return None


def _simulated_paths(outcome) -> SimulatedPaths:
    """What each path did, from the replay's outcome: the main replay's first failing
    year on a path that is not funded (a path funded only within the tolerance has none),
    the cut it would need, and whether each stress funds it on the stress paths."""
    first = [
        None if funded else int(year)
        for funded, year in zip(outcome.success.tolist(), outcome.first_fail.tolist(), strict=True)
    ]
    return SimulatedPaths(
        first_short_plan_year=tuple(first),
        shortfall=tuple(float(v) for v in outcome.shortfall),
        stress_paths=int(outcome.stress_paths),
        stress_funded={
            stress: tuple(bool(v) for v in funded)
            for stress, funded in outcome.stress_success.items()
        },
    )


# the counterfactual tools -------------------------------------------------------

# The replay carries a strategy as its rule on every path: the solved plan's shares of
# each balance (V0h), or the fixed order (B0h). Nothing is re-planned along a path.
REPLAY_CARRY = Carry(StrategyForm.RULE)


class OwlScenarioOptimizer:
    """G1 to G3 on Owl, for one plan."""

    sense = "max"
    # Owl's self-consistent loop finds a good fixed point, not a proven optimum: another
    # strategy's conversions can lead it to one up to about 1% higher on a couple's case.
    exact = False

    def __init__(self, core: OwlCore, version: str) -> None:
        self.core = core
        self.version = version

    def resolve_under(self, scenario: ResolvedScenario) -> SolveResult:
        objective, options = self.core.optimum_objective()
        solved = self.core.settle(lambda: self.core.build(scenario), objective=objective, **options)
        base = scenario.scenario_id == BASE
        strategy = self.core.strategy(
            solved,
            "Recommended" if base else f"Best under {scenario.scenario_id}",
            "recommended" if base else "scenario_optimum",
            scenario.scenario_id,
        )
        return SolveResult(
            scenario.scenario_id, strategy, solved.objective_value, "optimal", solved.gap
        )

    def evaluate_fixed(
        self, strategy: Strategy, scenario: ResolvedScenario, carry: Carry
    ) -> FixedEvaluation:
        pins = self.core.pins(strategy, carry)
        whole = self.core.pinned_whole(strategy, carry)
        # Outside the try: a plan whose need cannot be resolved is not evidence that the
        # strategy is infeasible.
        objective, options = self.core.optimum_objective()
        try:
            solved = self.core.settle(
                lambda: self.core.build(scenario),
                pins=pins,
                whole=whole,
                objective=objective,
                **options,
            )
        except NotSettled:
            raise  # not evidence that the strategy is infeasible
        except SolveFailed:
            return FixedEvaluation(scenario.scenario_id, float("nan"), 0.0, False, 0.0)
        return FixedEvaluation(scenario.scenario_id, solved.objective_value, 0.0, True, solved.gap)

    def sensitivities(self, scenario: ResolvedScenario) -> tuple[Sensitivity, ...]:
        """Central differences by re-solving: Owl's duals price no return, inflation or
        tax assumption, because those are coefficients of its model."""
        objective, options = self.core.optimum_objective()
        library = market.owl_library()
        rows = []
        for name in scenario.assumptions:
            spec = library.assumption(name)
            if spec.step is None or spec.cost_class is None:
                continue
            at = scenario.assumptions[name]
            low = market.LOWER_BOUNDS.get(name)
            # Central difference, or forward from a lower bound such as "no cut".
            points = (
                (at + spec.step, at)
                if low is not None and at - spec.step < low
                else (at + spec.step, at - spec.step)
            )
            values = []
            for point in points:
                moved = dict(scenario.assumptions)
                moved[name] = point
                solved = self.core.settle(
                    lambda moved=moved: self.core.case.build(moved), objective=objective, **options
                )
                values.append(solved.objective_value)
            rows.append(
                Sensitivity(
                    assumption=name,
                    marginal_value=(values[0] - values[1]) / (points[0] - points[1]),
                    valid_low=None,
                    valid_high=None,
                    unique=None,
                    method="finite_difference",
                )
            )
        return tuple(rows)


class OwlScenarioSimulator:
    """M1 on Owl, for one plan: the replay, as the single run's simulator."""

    carry = REPLAY_CARRY

    def __init__(self, core: OwlCore, version: str) -> None:
        self.core = core
        self.version = version

    def simulate_under(self, strategy: Strategy, scenario: ResolvedScenario, bank):
        return self.core.simulate(strategy, scenario, bank, self.carry)


class OwlCounterfactualEngines:
    def __init__(self, cores: _Cores, optimizer_version: str, simulator_version: str) -> None:
        self._cores = cores
        self.optimizer_version, self.simulator_version = optimizer_version, simulator_version
        self.version = f"{optimizer_version}+{simulator_version}"

    def library(self):
        """The scenario library without the scenarios the replay refuses (longer_life)."""
        return market.replay_library()

    def for_plan(self, plan: PlanDocument):
        core = self._cores.get(plan)
        return (
            OwlScenarioOptimizer(core, self.optimizer_version),
            OwlScenarioSimulator(core, self.simulator_version),
        )

    def bank(self, plan: PlanDocument, market_set: MarketSet):
        core = self._cores.get(plan)
        return market.bank_for(market_set, core.horizon())


def owl_engines(settings: object | None = None) -> Engines:
    """The factory ``ANALYST_AGENT_ENGINES=owl`` resolves to.

    Pins Owl's today to the settings' planning date (2026-12-06 by default) for the
    whole process; see clock.py. Without settings, the default planning date is used.
    """
    from ...config import Settings

    try:
        version = f"owl-{_owl_version()}+adapter{ADAPTER_VERSION}"
    except Exception as error:  # PackageNotFoundError, or a broken install
        raise ImportError(
            "ANALYST_AGENT_ENGINES=owl needs owlplanner: uv sync --group owl"
        ) from error
    simulator_version = f"{version}+{REPLAY_VERSION}"
    settings = settings if isinstance(settings, Settings) else Settings()
    day = settings.planning_day
    clock.pin(day)
    cores = _Cores(version)
    return Engines(
        optimizer=OwlOptimizer(cores, version),
        simulator=OwlSimulator(
            cores, simulator_version, settings.path_tax_detail, settings.undo_replays
        ),
        contract_version=ENGINE_CONTRACT_VERSION,
        counterfactual=OwlCounterfactualEngines(cores, version, simulator_version),
        planning_date=day.isoformat() if day else None,
        replay_rules="owl_replay",
    )


__all__ += [
    "ADAPTER_VERSION",
    "OPTIMIZER_DEFAULT",
    "REPLAY_CARRY",
    "REPLAY_VERSION",
    "OwlCounterfactualEngines",
    "OWL_VERSION_PIN",
]
