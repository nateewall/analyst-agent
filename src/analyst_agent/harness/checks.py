"""The pass-or-fail decisions. All of them are code; none is a tool the agent can call."""

from typing import Literal

from ..contracts import Figures, Frozen, ObjectiveRecord, ScopeRecord, StopReason
from ..metrics import worse_by

# "Comparable" is measured on simulated robustness (decided 2026-11-24).
ROBUSTNESS = "probability_of_success"


class CheckResult(Frozen):
    kind: Literal["target", "threshold"]
    met: bool
    value: float
    gap: float


def target_check(figures: Figures, objective: ObjectiveRecord) -> CheckResult:
    """Is the robustness target met on the request's market set?"""
    value = figures.get(objective.dimension)
    gap = objective.gap(value)
    return CheckResult(kind="target", met=gap == 0.0, value=value, gap=gap)


def threshold_check(
    candidate: Figures, optimal: Figures, current: Figures, scope: ScopeRecord
) -> CheckResult:
    """Is a candidate within the threshold of the optimal, and better than the current plan?"""
    value = candidate.get(ROBUSTNESS)
    behind = max(0.0, worse_by(ROBUSTNESS, optimal.get(ROBUSTNESS), value))
    within = behind <= scope.comparable_threshold_bp / 10_000 + 1e-12
    better = worse_by(ROBUSTNESS, current.get(ROBUSTNESS), value) < 0
    return CheckResult(kind="threshold", met=within and better, value=value, gap=round(behind, 6))


def stop_rule(
    *, result: CheckResult, stop_on_met: bool, passes: int, adjust_turns: int, scope: ScopeRecord
) -> StopReason | None:
    """Whether the loop ends after this pass. "No allowed move left" is decided at Adjust."""
    if stop_on_met and result.met:
        return "target_met"
    if passes >= scope.max_passes or adjust_turns >= scope.max_adjust_turns:
        return "budget_spent"
    return None
