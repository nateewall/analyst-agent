"""The scope record: what the advisor allows for one workspace. Read-only to the agent."""

from typing import Literal

from .common import Frozen

Dimension = Literal[
    "probability_of_success",
    "shortfall_severity",
    "sustainable_spending",
    "median_net_to_heirs",
    "healthcare_risk",
    "early_retirement_risk",
    "inflation_risk",
]
LeverName = Literal["take_home_pay", "retirement_age", "retirement_expenses"]
OptimizerObjective = Literal["median_net_to_heirs", "sustainable_spending"]


class ObjectiveRecord(Frozen):
    """The robustness target. Only the advisor or the client can write it (S1)."""

    dimension: Dimension
    direction: Literal["at_least", "at_most"]
    threshold: float
    set_by: Literal["advisor", "client"]
    set_at: str
    change_trigger: str | None = None

    def gap(self, value: float) -> float:
        """How far a value is from the target. Zero when the target is met."""
        short = self.threshold - value if self.direction == "at_least" else value - self.threshold
        return round(max(0.0, short), 6)

    def met(self, value: float) -> bool:
        return self.gap(value) == 0.0


class LeverBound(Frozen):
    lever: LeverName
    minimum: float
    maximum: float
    step: float
    helpful_direction: Literal["up", "down"]
    # Placeholder weight for "sacrifice" so levers in different units can be ranked.
    sacrifice_per_step: float


class PresetEdit(Frozen):
    """One entry on the preset edit menu."""

    preset_id: str
    kind: Literal["constraint", "scenario", "objective"]
    label: str


class ScopeRecord(Frozen):
    workspace_id: str
    objective: ObjectiveRecord
    # Comparable means within this many basis points of the optimal on simulated
    # robustness, and better than the current plan (decided 2026-11-24).
    comparable_threshold_bp: float = 5.0
    levers: tuple[LeverBound, ...]
    preset_menu: tuple[PresetEdit, ...] = ()
    market_set: str = "loop-v0"
    # Run budget. Phase 1 starts with at most three Adjust turns per request.
    max_passes: int = 4
    max_adjust_turns: int = 3

    def lever(self, name: str) -> LeverBound | None:
        return next((b for b in self.levers if b.lever == name), None)

    def presets(self, kind: str) -> tuple[PresetEdit, ...]:
        return tuple(p for p in self.preset_menu if p.kind == kind)
