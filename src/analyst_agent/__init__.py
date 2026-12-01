"""Analyst agent scaffold: one base plan in, one guarded explanation out.

The engines optimize and simulate, a supplied weakness library measures the base and
optimized plans, code compares them, and the agent words a locked list of claims.
"""

from .analyst import Analyst
from .bootstrap import build_deps
from .config import Settings
from .contracts import PlanDocument, PlanRequest, PlanResponse
from .harness import Deps, build_graph

__all__ = [
    "Analyst",
    "Deps",
    "PlanDocument",
    "PlanRequest",
    "PlanResponse",
    "Settings",
    "build_deps",
    "build_graph",
]
