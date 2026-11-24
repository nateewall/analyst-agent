"""Engine interfaces. Real engines are hosted internally and plug in here."""

from dataclasses import dataclass
from typing import Protocol

from ..contracts import OptimizeResult, PlanVersion, SimulateResult, Strategy
from ..placeholders import MarketSet


class CannotRepresent(Exception):
    """The engine cannot represent what was asked. The harness hands off to the advisor."""


class Optimizer(Protocol):
    version: str

    def solve(self, version: PlanVersion, strategy_id: str) -> OptimizeResult:
        """Solve for the best cashflows under the fixed assumptions."""
        ...


class Simulator(Protocol):
    version: str

    def run(self, strategy: Strategy, market_set: MarketSet) -> SimulateResult:
        """Run a strategy on a market set. The harness chooses the set and the seed."""
        ...


@dataclass(frozen=True)
class Engines:
    optimizer: Optimizer
    simulator: Simulator
