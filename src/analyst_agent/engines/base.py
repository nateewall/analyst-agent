"""Engine interfaces: the harness-side contract the real engines plug in behind.

The optimizer recommends a strategy for the base plan, and the simulator says how a
plan holds up. The engine package and its contracts are supplied separately; a
factory named in ``ANALYST_AGENT_ENGINES`` wraps it behind these two interfaces.

What every implementation must do (checked by ``tests/contract/test_engine_contract.py``,
which runs against whatever ``ANALYST_AGENT_ENGINES`` selects):

1. ``Optimizer.optimize`` returns an `OptimizeResult` for the plan and strategy ID it
   was given, with the strategy's yearly cashflows.
2. ``Simulator.simulate`` returns a `SimulateResult` with every metric in
   `placeholders.METRICS` and the unfunded rate, on exactly the market set the
   harness passes. With ``solution=None`` it simulates the base plan as it stands;
   with the optimizer's result it simulates that strategy. It never picks its own
   paths or seed.
3. Both are deterministic: the same plan, strategy, market set and seed give the same
   figures, so a logged run re-runs to the same answer.
4. Anything the engine cannot represent raises `CannotRepresent`, and the run is handed
   to the advisor. Any other exception is a bug and fails the run.
5. ``version`` names the engine build. It goes on every run record and on the version
   manifest, so every figure can be traced to the engine that produced it.
"""

from dataclasses import dataclass
from typing import Protocol

from ..contracts import OptimizeResult, PlanDocument, SimulateResult
from ..placeholders import MarketSet

ENGINE_CONTRACT_VERSION = "0.2.0"


class CannotRepresent(Exception):
    """The engine cannot represent this plan. The run is handed to the advisor."""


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


@dataclass(frozen=True)
class Engines:
    optimizer: Optimizer
    simulator: Simulator
    contract_version: str = ENGINE_CONTRACT_VERSION

    @property
    def version(self) -> str:
        return f"{self.optimizer.version}+{self.simulator.version}"
