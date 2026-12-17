"""Prototype placeholders. None is a firm value.

They exist so the run can be prototyped before the published market sets, metric
definitions and assumption split exist. Each is replaced when its published version
arrives, most likely with the engine contracts.
"""

from dataclasses import dataclass
from typing import Literal

from .contracts import Better, Unit

PLACEHOLDER_VERSION = "placeholder-0"


@dataclass(frozen=True)
class MarketSet:
    name: str
    paths: int
    seed: int
    used_by: str

    @property
    def stress_paths(self) -> int:
        """The paths the stress metrics are judged on: the first quarter of the set, at
        least 10 (the Owl replay's stress sets)."""
        return min(self.paths, max(10, self.paths // 4))


MARKET_SETS: dict[str, MarketSet] = {
    # Every run: the base plan and the optimized plan are simulated on these paths.
    "loop-v0": MarketSet("loop-v0", 1_000, 1001, "run"),
    # Evaluation only. Hidden from the agent.
    "heldout-v0": MarketSet("heldout-v0", 1_000, 2002, "evaluation"),
    # The first 100 paths of loop-v0 (same seed). Owl ran on it while each path was an
    # Owl solve; since MVP1 step 2 Owl replays its plans on loop-v0. Kept for quick runs
    # and for the replay study's 100-path tables.
    "owl-mc-v0": MarketSet("owl-mc-v0", 100, 1001, "run"),
}


@dataclass(frozen=True)
class MetricSpec:
    name: str
    label: str
    definition: str
    unit: Unit
    better: Better
    # "level": a figure about the plan on the run's market set. "stress": a drop under a
    # fixed stress. The counterfactual card and matrix report level metrics only, so a
    # stress figure is never set beside a library scenario that asks the same question.
    kind: Literal["level", "stress"] = "level"


# The metrics every simulation must return, and the comparison reports.
METRICS: dict[str, MetricSpec] = {
    m.name: m
    for m in (
        MetricSpec(
            "probability_of_success",
            "probability of success",
            "Share of paths on which all planned spending is funded to the end of the plan",
            "percent",
            "higher",
        ),
        MetricSpec(
            "shortfall_severity",
            "shortfall severity",
            "On failing paths, median unfunded spending as a share of planned lifetime spending",
            "percent",
            "lower",
        ),
        MetricSpec(
            "sustainable_spending",
            "sustainable spending",
            "Highest annual spending the plan can fund on the run's market set",
            "dollars_per_year",
            "higher",
        ),
        MetricSpec(
            "median_net_to_heirs",
            "median net to heirs",
            "Median after-tax estate at the end of the plan",
            "dollars",
            "higher",
        ),
        MetricSpec(
            "healthcare_risk",
            "healthcare risk",
            "Drop in probability of success under high healthcare costs",
            "points",
            "lower",
            "stress",
        ),
        MetricSpec(
            "early_retirement_risk",
            "early retirement risk",
            "Drop in probability of success under poor returns early in retirement",
            "points",
            "lower",
            "stress",
        ),
        MetricSpec(
            "inflation_risk",
            "inflation risk",
            "Drop in probability of success under high inflation",
            "points",
            "lower",
            "stress",
        ),
    )
}

# The metric the explanation leads with.
PRIMARY_METRIC = "probability_of_success"
LEVEL_METRICS: tuple[str, ...] = tuple(m.name for m in METRICS.values() if m.kind == "level")

# Key assumptions may be disclosed. Protected ones never are.
KEY_ASSUMPTIONS: tuple[str, ...] = (
    "Inflation rate",
    "Expected return and volatility by asset class, rounded",
    "Tax law year and filing status",
    "Social Security claiming age and cost-of-living adjustment",
    "Healthcare cost growth",
    "Plan end age",
    "Market set name and path count",
    "Heirs' tax rate on pre-tax and HSA money left at the end",
)
PROTECTED_ASSUMPTIONS: tuple[str, ...] = (
    "Optimizer formulation and objective weights",
    "The closed-form growth approximation",
    "Correlations and path-generation calibration",
    "Market set seeds",
    "Solver settings and tolerances",
    "Weakness thresholds in the weakness rules",
    "Engine source and internal run settings",
)
# Words the output guard treats as a leak of a protected assumption.
PROTECTED_TERMS: tuple[str, ...] = (
    "seed",
    "calibration",
    "closed-form",
    "objective weight",
    "solver",
    "correlation",
    "threshold",
)
