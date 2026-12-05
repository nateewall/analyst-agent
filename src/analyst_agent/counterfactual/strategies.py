"""F2. Strategies, and the form in which one is carried into another scenario.

A strategy built for one scenario has to be carried into another, and how that is
done changes every regret figure. So every figure is stored with its `Carry`, and
figures computed under different forms are never compared.
"""

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from ..contracts import OptimizeResult

Source = Literal["recommended", "current", "scenario_optimum", "rule_of_thumb", "advisor", "other"]


class StrategyForm(StrEnum):
    # Dollar amounts for every year. Can call for money an account does not have.
    SCHEDULE = "schedule"
    # Decisions for the first N years are held; the rest are re-optimized.
    COMMIT_AND_RECOURSE = "commit_and_recourse"
    # A rule of state ("convert to the top of the 22% bracket"). Not in the core tier.
    RULE = "rule"


@dataclass(frozen=True)
class Strategy:
    """Yearly decisions by name, in dollars. Year 0 is the decision made now."""

    label: str
    source: Source
    decisions: Mapping[str, tuple[float, ...]]
    built_under: str | None = None
    # Calendar year of decisions[name][0], when the engine dates its plans. A strategy
    # is never applied to a plan whose first year differs.
    first_year: int | None = None

    @property
    def fingerprint(self) -> str:
        """Identifies the decisions themselves, so equal strategies share cached runs.

        Values are rounded to the cent, so solver noise below a cent does not split two
        equal strategies. The plan as it stands (source "current") is a standing rule,
        which an engine may apply in every year, so it never shares a key with a
        strategy that has the same decisions.
        """
        decisions = sorted(
            (name, tuple(round(float(v), 2) for v in values))
            for name, values in self.decisions.items()
        )
        text = repr((self.first_year, self.source == "current", decisions))
        return hashlib.sha1(text.encode()).hexdigest()[:12]

    def first_years(self, years: int) -> dict[str, tuple[float, ...]]:
        return {name: tuple(values[:years]) for name, values in self.decisions.items()}


@dataclass(frozen=True)
class Carry:
    """How a strategy is carried into a scenario it was not built for."""

    form: StrategyForm = StrategyForm.COMMIT_AND_RECOURSE
    committed_years: int = 1

    def __post_init__(self) -> None:
        # Accept the form's string value, and reject anything else up front.
        object.__setattr__(self, "form", StrategyForm(self.form))
        if not isinstance(self.committed_years, int) or isinstance(self.committed_years, bool):
            raise TypeError("committed_years must be an int")
        if self.form is StrategyForm.RULE:
            raise NotImplementedError("the rule form is outside the core tier")
        if self.form is StrategyForm.COMMIT_AND_RECOURSE and self.committed_years < 1:
            raise ValueError("commit and recourse needs at least one committed year")

    @property
    def key(self) -> str:
        if self.form is StrategyForm.SCHEDULE:
            return self.form.value
        return f"{self.form.value}:{self.committed_years}"


# Proposed defaults, to be settled by experiment Z4.
OPTIMIZER_DEFAULT = Carry(StrategyForm.COMMIT_AND_RECOURSE, 1)
SIMULATOR_DEFAULT = Carry(StrategyForm.SCHEDULE)


def strategy_from_optimize(
    result: "OptimizeResult",
    label: str = "Recommended",
    source: Source = "recommended",
    built_under: str | None = "base",
) -> Strategy:
    """The single run's optimized strategy, as the counterfactual tools carry it.

    This is how the card and the matrix use the strategy the run recommended, rather
    than re-solving their own.
    """
    if not result.decisions:
        raise ValueError(
            f"optimizer result {result.strategy_id!r} carries no decisions; the engine must "
            "fill OptimizeResult.decisions for the counterfactual tools to use its strategy"
        )
    return Strategy(
        label=label,
        source=source,
        decisions={
            name: tuple(float(v) for v in values) for name, values in result.decisions.items()
        },
        built_under=built_under,
        first_year=result.first_year,
    )
