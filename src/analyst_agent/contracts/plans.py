"""Plan models, the five typed edits, and immutable plan versions."""

from typing import Annotated, Literal

from pydantic import Field

from .common import Frozen
from .scope import LeverName, OptimizerObjective

FieldStatus = Literal["ok", "missing", "stale", "coarse", "estimated", "partial"]
Slot = Literal["current", "optimal", "under_review"]
SourceTag = Literal[
    "current",
    "optimal",
    "lever_change",
    "comparable",
    "rule_of_thumb",
    "preset_scenario",
    "advisor_constraint",
    "client_preference",
]
# Reason codes are an enum, not free text: tools take typed inputs only.
ReasonCode = Literal[
    "least_sacrifice",
    "comparable_candidate",
    "rule_check",
    "what_if",
    "advisor_constraint",
    "client_preference",
]


class PlanModel(Frozen):
    """The engine inputs for one plan version.

    Stands in for the full plan schema, a JSON document in 14 parts.
    """

    retirement_age: float
    take_home_pay: float
    retirement_expenses: float
    optimizer_objective: OptimizerObjective = "median_net_to_heirs"
    constraints: tuple[str, ...] = ()
    rule_id: str | None = None
    scenario_id: str | None = None
    field_status: dict[str, FieldStatus] = Field(default_factory=dict)
    data_tier: int = 1
    data_as_of: str = "2026-11-24"


class SetLever(Frozen):
    """Set a client lever inside its bounds."""

    kind: Literal["set_lever"] = "set_lever"
    lever: LeverName
    value: float


class PinConstraint(Frozen):
    """Pin a decision or add a constraint from the preset menu."""

    kind: Literal["pin_constraint"] = "pin_constraint"
    preset_id: str


class ChangeObjective(Frozen):
    """Change what the optimizer maximizes. The objective record stays locked."""

    kind: Literal["change_objective"] = "change_objective"
    objective: OptimizerObjective


class ApplyRule(Frozen):
    """Apply a rule of thumb by its rule ID."""

    kind: Literal["apply_rule"] = "apply_rule"
    rule_id: str


class ApplyScenario(Frozen):
    """Apply a preset scenario."""

    kind: Literal["apply_scenario"] = "apply_scenario"
    scenario_id: str


# edit_model accepts these five kinds of edit, and nothing else.
ModelEdit = Annotated[
    SetLever | PinConstraint | ChangeObjective | ApplyRule | ApplyScenario,
    Field(discriminator="kind"),
]


class PlanVersion(Frozen):
    version_id: str
    parent_id: str | None
    slot: Slot
    model: PlanModel
    edit: ModelEdit | None = None
    source: SourceTag
    reason_code: ReasonCode | None = None


class Strategy(Frozen):
    """What the simulator runs: a plan version, optimized or taken as it stands."""

    strategy_id: str
    version_id: str
    model: PlanModel
    optimized: bool
