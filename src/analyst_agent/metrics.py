"""Comparisons between two sets of figures on the same market paths."""

from .contracts import Figures
from .placeholders import DIMENSIONS


def worse_by(dimension: str, reference: float, value: float) -> float:
    """How much worse `value` is than `reference`. Positive means worse."""
    delta = reference - value if DIMENSIONS[dimension].better == "higher" else value - reference
    return round(delta, 6)


def cost_vs(reference: Figures, candidate: Figures) -> dict[str, float]:
    """The cost of a candidate against a reference, per dimension. Positive means worse."""
    return {d: worse_by(d, reference.get(d), candidate.get(d)) for d in DIMENSIONS}
