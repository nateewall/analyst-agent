"""Engine interfaces: the harness-side contract the real engines plug in behind.

The optimizer recommends a strategy for the base plan, and the simulator says how a
plan holds up. The engine package and its contracts are supplied separately; a
factory named in ``ANALYST_AGENT_ENGINES`` wraps it behind these two interfaces.

What every implementation must do (checked by ``tests/contract/test_engine_contract.py``,
which runs against whatever ``ANALYST_AGENT_ENGINES`` selects):

1. ``Optimizer.optimize`` returns an `OptimizeResult` for the plan and strategy ID it
   was given, with the strategy's yearly cashflows, and its ``decisions``: each named
   decision with one value per plan year, year 0 being now, so the counterfactual tools
   can carry the strategy into a scenario.
2. ``Simulator.simulate`` returns a `SimulateResult` with every metric in
   `placeholders.METRICS` and the unfunded rate, on exactly the market set the
   harness passes. With ``solution=None`` it simulates the base plan as it stands;
   with the optimizer's result it simulates that strategy. It never picks its own
   paths or seed. It may also return ``yearly``, the plan's years on its mean path
   (`TaxYear`: spending, draws, conversions, income, taxes, brackets and balances,
   one row a year); these do not depend on the market set. Optional (since 0.4.0):
   empty means the simulator does not compute them. It may also return ``paths``,
   what each simulated path did (`SimulatedPaths`), and ``estate``, the estate on the
   mean path before and after heirs' tax (`MeanPathEstate`). Optional (since 0.5.0):
   None means the simulator does not report them. When present they must reproduce the
   simulator's own metrics by the definitions it states (for Owl, `SimulatedPaths`
   says which), and the estate before heirs' tax must equal the last row's balances
   and be no less than the estate after it.
   A simulator may also keep, for the simulations it ran last, each path's tax paid to
   date and savings held (`PathTrace`), read back by ``path_trace`` (see
   `path_trace_of`); it is never on a result, so it is never logged.
   And it may replay the optimized plan with one of its changes taken out of some
   years (`UndoReplays`), read through ``undo_reader`` (see `undo_replays_of`). Optional
   (since 0.6.0): a simulator without it is never asked, and no published shape changed.
3. Both are deterministic: the same plan, strategy, market set and seed give the same
   figures, so a logged run re-runs to the same answer.
4. Anything the engine cannot represent raises `CannotRepresent`, and the run is handed
   to the advisor. Any other exception is a bug and fails the run.
5. ``version`` names the engine build. It goes on every run record and on the version
   manifest, so every figure can be traced to the engine that produced it.

An engine package that supports scenarios also sets ``Engines.counterfactual``, a
`analyst_agent.counterfactual.CounterfactualEngines`, so the same plug-in serves the
counterfactual tools. Its base scenario must reproduce ``optimize`` and ``simulate``
exactly on the same market set (Part 9's stage-0 check, in tests/contract).
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal, Protocol

import numpy as np

from ..contracts import OptimizeResult, PlanDocument, SimulateResult
from ..placeholders import MarketSet

if TYPE_CHECKING:
    from ..counterfactual.engines import CounterfactualEngines

ENGINE_CONTRACT_VERSION = "0.6.0"


class CannotRepresent(Exception):
    """The engine cannot represent this plan. The run is handed to the advisor."""

    reason_code = "cannot_represent"


class OutOfScope(CannotRepresent):
    """The engine could represent this plan, but the prototype does not cover it (for
    Owl: a client still working). The run is handed to the advisor as out of scope."""

    reason_code = "out_of_scope"


class Optimizer(Protocol):
    version: str

    def optimize(self, plan: PlanDocument, strategy_id: str) -> OptimizeResult:
        """Solve for the best cashflows for the plan under the fixed assumptions."""
        ...


class Simulator(Protocol):
    version: str

    def simulate(
        self,
        plan: PlanDocument,
        solution: OptimizeResult | None,
        market_set: MarketSet,
    ) -> SimulateResult:
        """Run the plan as it stands (``solution=None``) or the optimizer's strategy."""
        ...


@dataclass(frozen=True, eq=False)
class PathTrace:
    """Each simulated path's tax paid before each plan year and savings held at its
    start, in today's dollars, shape (paths, plan years + 1): column n is before year
    n, and the last column is after the last year. Tax is the income taxes (federal,
    capital gains, NIIT, the early-withdrawal penalty and state), not Medicare
    premiums. Kept by the simulator behind its tax-detail switch, never on a contract
    or in a log."""

    tax_to_date: np.ndarray
    savings: np.ndarray


def path_trace_of(
    simulator: "Simulator",
    plan: PlanDocument,
    solution: OptimizeResult | None,
    market_set: MarketSet,
) -> PathTrace | None:
    """The trace the simulator kept when it simulated this plan and strategy on this
    market set, or None: when it keeps none (the switch is off, or the simulator has no
    ``path_trace``), has not simulated them, or no longer holds that trace."""
    reader = getattr(simulator, "path_trace", None)
    return None if reader is None else reader(plan, solution, market_set)


# One change taken out of some years of the optimized plan: (first plan year, number of
# years, which change). None is the plan itself.
Change = Literal["conversions", "withdrawals"]
Undo = tuple[int, int, Change] | None


class UndoReplays(Protocol):
    """The optimized plan replayed on its average-return path with one change taken out
    of some years, every other year left to its own rules. Held by the harness for one
    comparison and dropped after it; nothing it returns is on a result.

    Taking ``"conversions"`` out sets the plan's conversions to nothing in those years;
    taking ``"withdrawals"`` out sets its planned taxable, pre-tax and Roth withdrawals
    to nothing there, so the year is met by the rule's own fallback order (the HSA's
    planned share stays). ``goal`` is what the plan was judged on: ``"estate"``, the
    estate after heirs' tax, or ``"spending"``, what the path can spend a year. Every
    amount is in today's dollars, unrounded."""

    version: str
    goal: Literal["estate", "spending"]

    def mean_goal(self, undo: Undo) -> float:
        """The goal on the average-return path: the estate after heirs' tax, or the
        most it can spend a year, found by bisecting between nothing and twice the
        need."""
        ...

    def mean_funds_at(self, undo: Undo, need: float | None = None) -> bool:
        """Whether the average-return path funds every year's need at ``need`` a year
        (the plan's own need when None)."""
        ...

    def mean_estate(self, undo: Undo) -> float:
        """The estate after heirs' tax on the average-return path, to the cent, as the
        simulator reports it: the self-check against the published figure."""
        ...

    def span_draws(self, undo: Undo, first_year: int, years: int) -> dict[str, float]:
        """The withdrawals summed over ``years`` plan years from ``first_year``, by
        account: ``taxable``, ``pretax``, ``roth`` and ``hsa``."""
        ...

    def later_dollars(self, undo: Undo, first_year: int) -> dict[str, float]:
        """The conversions (``conversions``) and withdrawals by account summed over the
        plan years from ``first_year`` to the end."""
        ...


def undo_replays_of(
    simulator: "Simulator",
    plan: PlanDocument,
    solution: OptimizeResult,
    market_set: MarketSet,
) -> UndoReplays | None:
    """The simulator's undo replays of this optimized plan, or None: when it has none
    (no ``undo_reader``, as for the stub), its switch is off, or it cannot replay this
    strategy."""
    reader = getattr(simulator, "undo_reader", None)
    return None if reader is None else reader(plan, solution, market_set)


@dataclass(frozen=True)
class Engines:
    optimizer: Optimizer
    simulator: Simulator
    contract_version: str = ENGINE_CONTRACT_VERSION
    # Set by an engine package that supports scenarios; None otherwise.
    counterfactual: "CounterfactualEngines | None" = None
    # The date the engines treat as today (YYYY-MM-DD), when they read the calendar
    # and it is pinned; None otherwise. Recorded on the version manifest.
    planning_date: str | None = None
    # The rules that replay the base plan and the optimized plan's fallback, by name
    # (`explain.packet2.RULE_WORDS` gives their words): every phase states the base
    # plan's order. None for engines whose runs have no phases.
    replay_rules: str | None = None

    @property
    def version(self) -> str:
        return f"{self.optimizer.version}+{self.simulator.version}"
