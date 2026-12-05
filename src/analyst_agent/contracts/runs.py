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
    """The optimizer's recommendation: a strategy of yearly cashflows.

    ``yearly`` is for reading: totals by age. ``decisions`` is the strategy itself, as
    the engine would apply it again: each named decision (for example
    ``roth_conversion:Ann``) has one value per plan year, year 0 being the plan's first
    year, in nominal dollars. The counterfactual tools carry a strategy into a scenario
    through ``decisions`` (`counterfactual.strategy_from_optimize`).
    """

    strategy_id: str
    plan_id: str
    yearly: tuple[YearCashflow, ...]
    objective: str
    objective_value: float
    binding_constraints: tuple[str, ...] = ()
    decisions: dict[str, tuple[float, ...]] = Field(default_factory=dict)
    # Calendar year of decisions[...][0], when the engine dates its plans.
    first_year: int | None = None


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
