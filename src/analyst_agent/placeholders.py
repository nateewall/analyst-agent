"""Prototype placeholders from the spec. None is a firm value.

These exist so the agent and harness layers can be prototyped. Each one is replaced
when the published market sets, dimension definitions and assumption split exist.
"""

from dataclasses import dataclass
from typing import Literal

PLACEHOLDER_VERSION = "placeholder-0"


@dataclass(frozen=True)
class MarketSet:
    name: str
    paths: int
    seed: int
    used_by: str


MARKET_SETS: dict[str, MarketSet] = {
    # The target check and the threshold check run on the loop set.
    "loop-v0": MarketSet("loop-v0", 1_000, 1001, "loop"),
    # Evaluation only. Hidden from the agent.
    "heldout-v0": MarketSet("heldout-v0", 1_000, 2002, "evaluation"),
    # 250 paths per stress: healthcare costs, early-retirement returns, inflation.
    # The spec gives no seed for this set; 3003 is a scaffold value.
    "stress-v0": MarketSet("stress-v0", 250, 3003, "stress"),
}


@dataclass(frozen=True)
class DimensionSpec:
    name: str
    label: str
    definition: str
    unit: Literal["percent", "dollars_per_year", "dollars", "points"]
    better: Literal["higher", "lower"]


DIMENSIONS: dict[str, DimensionSpec] = {
    d.name: d
    for d in (
        DimensionSpec(
            "probability_of_success",
            "probability of success",
            "Share of paths on which all planned spending is funded to the end of the plan",
            "percent",
            "higher",
        ),
        DimensionSpec(
            "shortfall_severity",
            "shortfall severity",
            "On failing paths, median unfunded spending as a share of planned lifetime spending",
            "percent",
            "lower",
        ),
        DimensionSpec(
            "sustainable_spending",
            "sustainable spending",
            "Highest annual spending that meets the robustness target",
            "dollars_per_year",
            "higher",
        ),
        DimensionSpec(
            "median_net_to_heirs",
            "median net to heirs",
            "Median after-tax estate at the end of the plan",
            "dollars",
            "higher",
        ),
        DimensionSpec(
            "healthcare_risk",
            "healthcare risk",
            "Drop in probability of success on the healthcare stress paths",
            "points",
            "lower",
        ),
        DimensionSpec(
            "early_retirement_risk",
            "early retirement risk",
            "Drop in probability of success on the early-returns stress paths",
            "points",
            "lower",
        ),
        DimensionSpec(
            "inflation_risk",
            "inflation risk",
            "Drop in probability of success on the inflation stress paths",
            "points",
            "lower",
        ),
    )
}

# Key assumptions go in the explanation packet. Protected ones never do.
KEY_ASSUMPTIONS: tuple[str, ...] = (
    "Inflation rate",
    "Expected return and volatility by asset class, rounded",
    "Tax law year and filing status",
    "Social Security claiming age and cost-of-living adjustment",
    "Healthcare cost growth",
    "Plan end age",
    "Market set name and path count",
)
PROTECTED_ASSUMPTIONS: tuple[str, ...] = (
    "Optimizer formulation and objective weights",
    "The closed-form growth approximation",
    "Correlations and path-generation calibration",
    "Market set seeds",
    "Solver settings and tolerances",
    "Finding thresholds in the finding library",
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
)
