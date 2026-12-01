"""The two engines. The optimizer recommends; the simulator says how a plan holds up.

``ANALYST_AGENT_ENGINES`` picks the implementation: ``stub`` for the closed-form toy,
or a ``package.module:factory`` that wraps the engine package and returns `Engines`.
"""

from .base import ENGINE_CONTRACT_VERSION, CannotRepresent, Engines, Optimizer, Simulator
from .stub import StubEngine, stub_engines

__all__ = [
    "ENGINE_CONTRACT_VERSION",
    "CannotRepresent",
    "Engines",
    "Optimizer",
    "Simulator",
    "StubEngine",
    "stub_engines",
]
