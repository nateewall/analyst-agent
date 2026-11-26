"""Adapter for the internal engine package (``ANALYST_AGENT_ENGINES=package``).

The optimizer and the simulator arrive as a Python package installed into the
environment. This module holds the wire contract between the harness and that
package, and one adapter that implements both `Optimizer` and `Simulator` over it.

DRAFT CONTRACT. TODO(engines): agree these shapes with the engine team, then bump
``ENGINE_CONTRACT_VERSION``. Print them as JSON schema with
``analyst-agent contracts engines``. The package side needs one object, the
`EngineClient`, with two methods that take and return plain JSON-shaped dicts:

    optimize(request: OptimizeRequest-as-dict) -> OptimizeResult-as-dict
    simulate(request: SimulateRequest-as-dict) -> SimulateResult-as-dict

If the package's own API differs, write a thin client that maps it, and name that
client's factory in ``ANALYST_AGENT_ENGINE_CLIENT=package.module:factory``. The
factory is called with the `Settings`.

TODO(engines): the plan inside each request is today's three-lever `PlanModel`.
When the full plan schema is adopted, replace it here and in `contracts/plans.py`.
"""

from typing import Any, Protocol

from ..contracts import Frozen, OptimizeResult, PlanModel, PlanVersion, SimulateResult, Strategy
from ..placeholders import MarketSet
from .base import ENGINE_CONTRACT_VERSION, CannotRepresent, Engines


class MarketSetRef(Frozen):
    """The market set the harness chose. The engine runs exactly these paths."""

    name: str
    paths: int
    seed: int


class OptimizeRequest(Frozen):
    contract_version: str = ENGINE_CONTRACT_VERSION
    strategy_id: str
    version_id: str
    plan: PlanModel


class SimulateRequest(Frozen):
    contract_version: str = ENGINE_CONTRACT_VERSION
    strategy_id: str
    version_id: str
    plan: PlanModel
    # False: simulate the plan as it stands (the current-plan baseline).
    # True: simulate the optimizer's strategy, given in `solution`.
    optimized: bool
    solution: OptimizeResult | None = None
    market_set: MarketSetRef


class EngineClient(Protocol):
    """What the engine package (or a thin shim over it) exposes."""

    optimizer_version: str
    simulator_version: str

    def optimize(self, request: dict[str, Any]) -> dict[str, Any]: ...

    def simulate(self, request: dict[str, Any]) -> dict[str, Any]: ...


class _Side:
    """Gives the optimizer and the simulator their own version on the manifest."""

    def __init__(self, engine: "PackageEngine", version: str) -> None:
        self._engine = engine
        self.version = version

    def solve(self, version: PlanVersion, strategy_id: str) -> OptimizeResult:
        return self._engine.solve(version, strategy_id)

    def run(
        self, strategy: Strategy, market_set: MarketSet, solution: OptimizeResult | None = None
    ) -> SimulateResult:
        return self._engine.run(strategy, market_set, solution)


class PackageEngine:
    """Implements `Optimizer` and `Simulator` over an `EngineClient`."""

    def __init__(
        self,
        client: EngineClient,
        *,
        cannot_represent: tuple[type[BaseException], ...] = (),
    ) -> None:
        self.client = client
        # The package's own exception types that mean "cannot represent this".
        self.cannot_represent = (CannotRepresent, *cannot_represent)
        self.version = f"{client.optimizer_version}+{client.simulator_version}"

    def _call(self, method, request: Frozen) -> dict[str, Any]:
        try:
            return method(request.model_dump(mode="json"))
        except self.cannot_represent as error:
            raise CannotRepresent(str(error)) from error

    def solve(self, version: PlanVersion, strategy_id: str) -> OptimizeResult:
        request = OptimizeRequest(
            strategy_id=strategy_id, version_id=version.version_id, plan=version.model
        )
        result = OptimizeResult.model_validate(self._call(self.client.optimize, request))
        if (result.strategy_id, result.version_id) != (strategy_id, version.version_id):
            raise RuntimeError("the optimizer answered for a different strategy or version")
        return result

    def run(
        self, strategy: Strategy, market_set: MarketSet, solution: OptimizeResult | None = None
    ) -> SimulateResult:
        request = SimulateRequest(
            strategy_id=strategy.strategy_id,
            version_id=strategy.version_id,
            plan=strategy.model,
            optimized=strategy.optimized,
            solution=solution,
            market_set=MarketSetRef(
                name=market_set.name, paths=market_set.paths, seed=market_set.seed
            ),
        )
        result = SimulateResult.model_validate(self._call(self.client.simulate, request))
        if result.strategy_id != strategy.strategy_id:
            raise RuntimeError("the simulator answered for a different strategy")
        return result

    def engines(self) -> Engines:
        return Engines(
            optimizer=_Side(self, self.client.optimizer_version),
            simulator=_Side(self, self.client.simulator_version),
        )


def build_package_engines(settings) -> Engines:
    """The factory ``ANALYST_AGENT_ENGINES=package`` resolves to."""
    from ..plugins import PluginError, load_factory

    if not settings.engine_client:
        raise PluginError(
            "ANALYST_AGENT_ENGINES=package needs ANALYST_AGENT_ENGINE_CLIENT="
            "'package.module:factory', a factory that returns an EngineClient"
        )
    client = load_factory(settings.engine_client)(settings)
    return PackageEngine(client).engines()
