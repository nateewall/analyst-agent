"""Engine interfaces: the harness-side contract the real engines plug in behind.

The optimizer recommends a strategy, and the simulator says how it holds up. The
harness calls both through the two harness-only tools, ``optimize_plan`` and
``simulate_strategy``. The agent never calls an engine.

What every implementation must do (checked by ``tests/contract/test_engine_contract.py``,
which runs against whatever ``ANALYST_AGENT_ENGINES`` selects):

1. ``Optimizer.solve`` returns an `OptimizeResult` for the version and strategy ID it
   was given. Its sensitivities name only levers that exist (`LeverName`), and give
   the gain on the named dimension for one lever step as the scope record defines a
   step (``LeverBound.step``). ``rank_levers`` builds the Adjust menu from them.
2. ``Simulator.run`` receives the optimizer's `OptimizeResult` for an optimized
   strategy, and returns a `SimulateResult` with all seven dimension figures and
   the unfunded rate, for exactly the market set the harness passes. It never picks
   its own paths or seed.
3. Both are deterministic: the same inputs, market set and seed give the same
   figures, so a logged request re-runs to the same answer.
4. Anything the engine cannot represent raises `CannotRepresent`, and the harness
   hands off to the advisor. Any other exception is a bug and fails the request.
5. ``version`` names the engine build. It goes on every run record and on the
   version manifest, so every figure can be traced to the engine that produced it.

The contract changes only through ``ENGINE_CONTRACT_VERSION``. A new engine release
is tested against unchanged signatures.
"""

from dataclasses import dataclass
from typing import Protocol

from ..contracts import OptimizeResult, PlanVersion, SimulateResult, Strategy
from ..placeholders import MarketSet

ENGINE_CONTRACT_VERSION = "0.1.0"


class CannotRepresent(Exception):
    """The engine cannot represent what was asked. The harness hands off to the advisor."""


class Optimizer(Protocol):
    version: str

    def solve(self, version: PlanVersion, strategy_id: str) -> OptimizeResult:
        """Solve for the best cashflows under the fixed assumptions."""
        ...


class Simulator(Protocol):
    version: str

    def run(
        self, strategy: Strategy, market_set: MarketSet, solution: OptimizeResult | None = None
    ) -> SimulateResult:
        """Run a strategy on a market set. The harness chooses the set and the seed.

        ``solution`` is the optimizer's result for an optimized strategy (its yearly
        cashflows are the strategy), and None for the current plan as it stands.
        """
        ...


@dataclass(frozen=True)
class Engines:
    optimizer: Optimizer
    simulator: Simulator
    contract_version: str = ENGINE_CONTRACT_VERSION

    @property
    def version(self) -> str:
        return f"{self.optimizer.version}+{self.simulator.version}"
