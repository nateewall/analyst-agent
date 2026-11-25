"""Engine outputs, run records, findings and data gaps. Every figure carries a run ID."""

from typing import Literal

from .common import Frozen
from .plans import FieldStatus
from .scope import Dimension, LeverName, OptimizerObjective


class Figures(Frozen):
    """The seven evaluation dimensions for one strategy on one market set."""

    probability_of_success: float
    shortfall_severity: float
    sustainable_spending: float
    median_net_to_heirs: float
    healthcare_risk: float
    early_retirement_risk: float
    inflation_risk: float

    def get(self, dimension: Dimension) -> float:
        return getattr(self, dimension)


class Sensitivity(Frozen):
    lever: LeverName
    dimension: Dimension
    gain_per_step: float


class CheapDecision(Frozen):
    """A decision that costs little to change."""

    preset_id: str
    label: str
    cost_bp: float


class YearCashflow(Frozen):
    age: int
    contribution: float
    conversion: float
    withdrawal: float


class OptimizeResult(Frozen):
    strategy_id: str
    version_id: str
    yearly: tuple[YearCashflow, ...]
    objective: OptimizerObjective
    objective_value: float
    binding_constraints: tuple[str, ...]
    sensitivities: tuple[Sensitivity, ...]
    cheap_decisions: tuple[CheapDecision, ...]


class SimulateResult(Frozen):
    strategy_id: str
    version_id: str
    figures: Figures
    # How often a planned withdrawal or conversion could not be funded as planned.
    unfunded_rate: float


class RunRecord(Frozen):
    run_id: str
    kind: Literal["optimize", "simulate"]
    version_id: str
    strategy_id: str
    input_hash: str
    engine_version: str
    market_set: str | None = None
    seed: int | None = None
    optimize: OptimizeResult | None = None
    simulate: SimulateResult | None = None


class Figure(Frozen):
    """One number in a finding or a claim, tied to the run that produced it."""

    name: str
    value: float
    unit: str
    display: str
    run_id: str


class DataGap(Frozen):
    field: str
    kind: FieldStatus
    tier: int
    blocks: str
    document: str
    blocking: bool
    action: Literal["detect", "detect_on_assumption", "request_document", "flag"]


class Finding(Frozen):
    finding_id: str
    library_version: str
    label: str
    figure: Figure
    levers: tuple[LeverName, ...]
    status: Literal["resolved", "remaining", "new"] | None = None
