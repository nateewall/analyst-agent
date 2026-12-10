"""Weaknesses: the supplied library measures them, code compares the two plans.

``ANALYST_AGENT_WEAKNESSES`` picks the library: ``stub`` for three stand-in rules (the
default), ``interim`` for the six interim rules of MVP1 step 4 (`interim`), which read
the yearly rows and metrics an engine such as Owl reports, or a
``package.module:factory`` that wraps the supplied signatures and rules and returns a
`WeaknessLibrary`.
"""

from .base import (
    WEAKNESS_CONTRACT_VERSION,
    PlanSubject,
    WeaknessLibrary,
    WeaknessLibraryError,
    WeaknessRule,
)
from .compare import compare, compare_weaknesses
from .interim import INTERIM_LIBRARY_VERSION, interim_weaknesses
from .stub import STUB_LIBRARY_VERSION, stub_weaknesses

__all__ = [
    "INTERIM_LIBRARY_VERSION",
    "STUB_LIBRARY_VERSION",
    "WEAKNESS_CONTRACT_VERSION",
    "PlanSubject",
    "WeaknessLibrary",
    "WeaknessLibraryError",
    "WeaknessRule",
    "compare",
    "compare_weaknesses",
    "interim_weaknesses",
    "stub_weaknesses",
]
