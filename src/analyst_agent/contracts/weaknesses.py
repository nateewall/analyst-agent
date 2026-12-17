"""Weakness measures, and the code-owned comparison of the base and optimized plans."""

from typing import Literal

from .common import Frozen
from .phases import Link, Moved, PathEvidence, Phase, PhaseChange, PhaseId, Rollup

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


# The part a phase plays in a rule: it holds a year the rule counted on either plan; it
# holds the plan's first year; it holds the first RMD year; it ends before that year.
PlaceRole = Literal["counted", "first_years", "rmd_years", "before_rmd"]
# The two sides of a measure that is one figure less another.
SideId = Literal["first_years", "rmd_years"]
Relation = Literal["addresses", "adds_to"]


class PhasePlace(Frozen):
    phase_id: PhaseId
    role: PlaceRole


class MeasureSide(Frozen):
    """How one side of a two-sided measure moved, optimized plan against base plan."""

    side: SideId
    moved: Moved


class WeaknessPlacement(Frozen):
    """Where a weakness library places one weakness among the cashflow phases (weakness
    contract 0.5.0), returned by `WeaknessLibrary.place`.

    ``acts_in`` names each phase the rule reads, with the part it plays (`PlaceRole`).
    ``sides`` says how each side of a two-sided measure moved, and ``sides_text`` says
    it in the library's words, with no figure. A placement holds no year and no number:
    a list of the years a rule counted would give away how many years it reads.
    """

    weakness_id: str
    acts_in: tuple[PhasePlace, ...] = ()
    sides: tuple[MeasureSide, ...] = ()
    sides_text: str | None = None


class WeaknessTag(Frozen):
    """A weakness named in a phase: the weakness moved, the library places it there, and
    the decision line ``line_id`` moved there the way the rule responds to. ``relation``
    is ``addresses`` where the measure fell and ``adds_to`` where it grew or is new. A
    tag carries no figure."""

    weakness_id: str
    label: str
    status: WeaknessStatus
    relation: Relation
    phase_id: PhaseId
    line_id: str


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
    empty, and ``comparison_rules`` None, otherwise. ``links`` are the causes code has
    tested on them and on the path outcomes; ``path_evidence`` the path tests' results,
    read from the simulator's per-path detail where it kept some (counts alone where it
    did not), and ``path_traces`` whether that detail was ``read``, ``off`` (the switch)
    or ``missing`` (the simulator keeps none, or no longer held it; None without path
    outcomes); ``placements`` where the weakness library places each weakness among the
    phases; ``tags`` the weaknesses named in a phase. ``undo`` is whether each changed
    phase's most impactful change was sized by replaying the optimized plan with that
    change taken out (the `replay` links): the undo reader's version where it was,
    ``off`` (the switch) or ``missing`` (the simulator has no reader, could not replay
    the plan, or its replay did not reproduce the published estate); None without
    phases. They are logged; packet 2 reads them.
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
    links: tuple[Link, ...] = ()
    path_evidence: tuple[PathEvidence, ...] = ()
    path_traces: Literal["read", "off", "missing"] | None = None
    placements: tuple[WeaknessPlacement, ...] = ()
    tags: tuple[WeaknessTag, ...] = ()
    comparison_rules: str | None = None
    # Not in any published shape; a log written before step 5b loads with None.
    undo: str | None = None

    def metric(self, name: str) -> MetricChange:
        return next(m for m in self.metrics if m.metric == name)

    def with_status(self, *statuses: WeaknessStatus) -> tuple[WeaknessChange, ...]:
        return tuple(w for w in self.weaknesses if w.status in statuses)
