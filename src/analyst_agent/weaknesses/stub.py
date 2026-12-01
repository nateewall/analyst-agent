"""Three stand-in weakness rules, so a run works before the real library arrives.

They are placeholders, not the expert rules. Their thresholds are scaffold values.
The real library is supplied separately and plugs in through
``ANALYST_AGENT_WEAKNESSES=package.module:factory``.
"""

from dataclasses import dataclass

from ..contracts import Better, Unit, WeaknessMeasure
from .base import PlanSubject, WeaknessLibrary

STUB_LIBRARY_VERSION = "stub-0.1"


@dataclass(frozen=True)
class _Rule:
    weakness_id: str
    label: str
    unit: Unit
    better: Better
    limit: float  # protected: never leaves the rule

    def measure(self, value: float) -> WeaknessMeasure:
        present = value > self.limit if self.better == "lower" else value < self.limit
        return WeaknessMeasure(
            weakness_id=self.weakness_id,
            label=self.label,
            rule_version=STUB_LIBRARY_VERSION,
            present=present,
            value=round(value, 4),
            unit=self.unit,
            better=self.better,
        )


class ShortfallRisk(_Rule):
    def __init__(self) -> None:
        super().__init__("shortfall_risk", "Shortfall risk", "percent", "lower", 0.15)

    def evaluate(self, subject: PlanSubject) -> WeaknessMeasure:
        return self.measure(1 - subject.simulation.metrics["probability_of_success"])


class SevereShortfalls(_Rule):
    def __init__(self) -> None:
        super().__init__("severe_shortfalls", "Severe shortfalls", "percent", "lower", 0.12)

    def evaluate(self, subject: PlanSubject) -> WeaknessMeasure:
        return self.measure(subject.simulation.metrics["shortfall_severity"])


class EarlyRetirementIncomeGap(_Rule):
    def __init__(self) -> None:
        super().__init__(
            "early_retirement_income_gap", "Early retirement income gap", "years", "lower", 2
        )

    def evaluate(self, subject: PlanSubject) -> WeaknessMeasure | None:
        body = subject.plan.body
        if "guaranteed_income_age" not in body or "retirement_age" not in body:
            return None
        gap = float(body["guaranteed_income_age"]) - float(body["retirement_age"])
        return self.measure(max(0.0, gap))


def stub_weaknesses(settings: object | None = None) -> WeaknessLibrary:
    return WeaknessLibrary(
        version=STUB_LIBRARY_VERSION,
        rules=(ShortfallRisk(), SevereShortfalls(), EarlyRetirementIncomeGap()),
    )
