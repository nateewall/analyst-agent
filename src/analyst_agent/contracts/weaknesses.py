"""Weakness measures, and the code-owned comparison of the base and optimized plans."""

from typing import Literal

from .common import Frozen
from .phases import Phase, PhaseChange, Rollup

Unit = Literal["percent", "points", "dollars", "dollars_per_year", "years", "count", "ratio"]
Better = Literal["lower", "higher"]


class WeaknessOption(Frozen):
    """Something an advisor may explore for this weakness on this plan. Not modeled."""

    option_id: str
    # One clause, its first word in lower case, with no digit.
    text: str


class DroppedOption(Frozen):
    """An option the library leaves out for this plan, and why. Logged, never shown."""

    option_id: str
    reason: str


class WeaknessText(Frozen):
    """What a library says about a measure, in words with no figure (contract 0.3.0).

    ``meaning`` says what the value measures; it may hold ``{value}`` once, where the
    claims code puts the value's display. ``same`` says why the value cannot differ
    between plans. ``turned`` is said when the verdict changed while the value shows
    the same on both plans, with ``{status}`` for the status word. ``requires`` lists
    phrase groups a wording must keep near the weakness's label or figure: one phrase of
    each group. ``options`` and ``dropped_options`` are for this plan. No part holds a
    digit or a protected term: `WeaknessLibrary.evaluate` refuses one that does.
    """

    meaning: str
    same: str | None = None
    turned: str | None = None
    requires: tuple[tuple[str, ...], ...] = ()
    options: tuple[WeaknessOption, ...] = ()
    dropped_options: tuple[DroppedOption, ...] = ()


class WeaknessMeasure(Frozen):
    """What one weakness rule found on one plan.

    ``value`` is the rule's measure of the weakness (its signature), in ``unit``.
    ``present`` is the rule's verdict. The rule's threshold is protected and never
    appears here. ``text``, when the library gives it, is what the value means in words
    (`WeaknessText`); the explanation uses it, and without it says only the figures.
    """

    weakness_id: str
    label: str
    rule_version: str
    present: bool
    value: float
    unit: Unit
    better: Better
    text: WeaknessText | None = None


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
    """The optimized plan against the base plan, on the same market paths.

    ``phases``, ``changes`` and ``rollup`` are the cashflow phases (`contracts.phases`):
    each plan's figures by phase, how each line moved, and how the phases add up. Code
    builds them from both simulations' yearly rows when the simulator computes them
    (`analyst_agent.phases`), under the rules named by ``comparison_rules``; they are
    empty, and ``comparison_rules`` None, otherwise. They are logged; nothing in the
    explanation packet or the model's prompt reads them yet.
    """

    plan_id: str
    primary_metric: str
    metrics: tuple[MetricChange, ...]
    weaknesses: tuple[WeaknessChange, ...]
    unfunded_rate: float
    unfunded_run_id: str
    phases: tuple[Phase, ...] = ()
    changes: tuple[PhaseChange, ...] = ()
    rollup: Rollup | None = None
    comparison_rules: str | None = None

    def metric(self, name: str) -> MetricChange:
        return next(m for m in self.metrics if m.metric == name)

    def with_status(self, *statuses: WeaknessStatus) -> tuple[WeaknessChange, ...]:
        return tuple(w for w in self.weaknesses if w.status in statuses)
