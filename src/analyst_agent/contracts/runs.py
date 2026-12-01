"""Engine results and run records. Every figure carries the ID of the run behind it."""

from typing import Literal

from pydantic import Field

from .common import Frozen
from .weaknesses import WeaknessMeasure

Subject = Literal["base", "optimized"]


class YearCashflow(Frozen):
    age: int
    contribution: float
    conversion: float
    withdrawal: float


class OptimizeResult(Frozen):
    """The optimizer's recommendation: a strategy of yearly cashflows."""

    strategy_id: str
    plan_id: str
    yearly: tuple[YearCashflow, ...]
    objective: str
    objective_value: float
    binding_constraints: tuple[str, ...] = ()


class SimulateResult(Frozen):
    """How a strategy holds up on one market set.

    ``metrics`` holds at least every metric in `placeholders.METRICS`, keyed by name.
    ``strategy_id`` is None when the base plan was simulated as it stands.
    """

    plan_id: str
    strategy_id: str | None
    metrics: dict[str, float]
    # How often a planned withdrawal or conversion could not be funded as planned.
    unfunded_rate: float = 0.0


class RunRecord(Frozen):
    """One engine run or one weakness evaluation, as the harness recorded it."""

    run_id: str
    kind: Literal["optimize", "simulate", "weakness"]
    subject: Subject
    plan_id: str
    input_hash: str
    # The engine build, or the weakness library version.
    version: str
    market_set: str | None = None
    seed: int | None = None
    optimize: OptimizeResult | None = None
    simulate: SimulateResult | None = None
    weaknesses: tuple[WeaknessMeasure, ...] = Field(default_factory=tuple)


class Figure(Frozen):
    """One number in a claim, tied to the run that produced it."""

    name: str
    value: float
    unit: str
    display: str
    run_id: str
