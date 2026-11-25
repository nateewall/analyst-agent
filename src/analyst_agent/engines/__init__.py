"""The two engines. The optimizer recommends; the simulator says how it holds up.

``ANALYST_AGENT_ENGINES`` picks the implementation (see `analyst_agent.bootstrap`):
``stub`` for the closed-form toy, ``package`` for the internal engine package through
`package.PackageEngine`, or a ``package.module:factory`` that returns `Engines`.
"""

from .base import ENGINE_CONTRACT_VERSION, CannotRepresent, Engines, Optimizer, Simulator
from .package import (
    EngineClient,
    MarketSetRef,
    OptimizeRequest,
    PackageEngine,
    SimulateRequest,
    build_package_engines,
)
from .stub import StubCalibration, StubEngine

__all__ = [
    "ENGINE_CONTRACT_VERSION",
    "CannotRepresent",
    "EngineClient",
    "Engines",
    "MarketSetRef",
    "OptimizeRequest",
    "Optimizer",
    "PackageEngine",
    "SimulateRequest",
    "Simulator",
    "StubCalibration",
    "StubEngine",
    "build_package_engines",
]
