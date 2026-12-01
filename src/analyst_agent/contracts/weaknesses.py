"""Weakness measures, and the code-owned comparison of the base and optimized plans."""

from typing import Literal

from .common import Frozen

Unit = Literal["percent", "points", "dollars", "dollars_per_year", "years", "count", "ratio"]
Better = Literal["lower", "higher"]


class WeaknessMeasure(Frozen):
    """What one weakness rule found on one plan.

    ``value`` is the rule's measure of the weakness (its signature), in ``unit``.
    ``present`` is the rule's verdict. The rule's threshold is protected and never
    appears here.
    """

    weakness_id: str
    label: str
    rule_version: str
    present: bool
    value: float
    unit: Unit
    better: Better


WeaknessStatus = Literal["resolved", "remaining", "new", "absent"]


class WeaknessChange(Frozen):
    weakness_id: str
    label: str
    unit: Unit
    better: Better
    status: WeaknessStatus
    base: WeaknessMeasure | None
    optimized: WeaknessMeasure | None
    # Positive means the optimized plan is better on this weakness.
    improvement: float | None
    # The improvement as a share of the base value, when the base value is not zero.
    relative_improvement: float | None
    base_run_id: str
    optimized_run_id: str


class MetricChange(Frozen):
    metric: str
    label: str
    unit: Unit
    better: Better
    base: float
    optimized: float
    # Positive means the optimized plan is better on this metric.
    improvement: float
    base_run_id: str
    optimized_run_id: str

    @property
    def direction(self) -> Literal["better", "worse", "same"]:
        if abs(self.improvement) < 1e-9:
            return "same"
        return "better" if self.improvement > 0 else "worse"


class Comparison(Frozen):
    """The optimized plan against the base plan, on the same market paths."""

    plan_id: str
    primary_metric: str
    metrics: tuple[MetricChange, ...]
    weaknesses: tuple[WeaknessChange, ...]
    unfunded_rate: float
    unfunded_run_id: str

    def metric(self, name: str) -> MetricChange:
        return next(m for m in self.metrics if m.metric == name)

    def with_status(self, *statuses: WeaknessStatus) -> tuple[WeaknessChange, ...]:
        return tuple(w for w in self.weaknesses if w.status in statuses)
