"""Fixed libraries the tools read: findings, data gaps and rules of thumb.

All three are placeholders. The finding library is eleven code checks on the initial
plan (decided 2026-11-25), each written from a rule the CFP and CFA experts provide;
none is written yet, so three stand-in checks run until the rules arrive. The rule
library belongs to compliance. The agent adds no findings and encodes no rules: it
only sees what these return.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from .contracts import DataGap, Figure, Finding, Frozen, ObjectiveRecord, PlanModel, RunRecord
from .formatting import pct

FINDING_LIBRARY_VERSION = "placeholder-0"
GAP_LIBRARY_VERSION = "placeholder-0"
RULE_LIBRARY_VERSION = "placeholder-0"

# Protected: finding thresholds are never disclosed in an explanation.
_SHORTFALL_LIMIT = 0.10
_UNFUNDED_LIMIT = 0.02


@dataclass(frozen=True)
class FindingCheck:
    finding_id: str
    label: str
    levers: tuple[str, ...]
    test: Callable[[RunRecord, ObjectiveRecord], Figure | None]


def _below_target(run: RunRecord, objective: ObjectiveRecord) -> Figure | None:
    value = run.simulate.figures.get(objective.dimension)
    if objective.met(value):
        return None
    return Figure(
        name=objective.dimension, value=value, unit="percent", display=pct(value), run_id=run.run_id
    )


def _shortfall(run: RunRecord, _: ObjectiveRecord) -> Figure | None:
    value = run.simulate.figures.shortfall_severity
    if value <= _SHORTFALL_LIMIT:
        return None
    return Figure(
        name="shortfall_severity",
        value=value,
        unit="percent",
        display=pct(value),
        run_id=run.run_id,
    )


def _unfunded(run: RunRecord, _: ObjectiveRecord) -> Figure | None:
    value = run.simulate.unfunded_rate
    if value <= _UNFUNDED_LIMIT:
        return None
    return Figure(
        name="unfunded_rate", value=value, unit="percent", display=pct(value), run_id=run.run_id
    )


# Three stand-in checks, kept until the eleven checks in PLANNED_FINDINGS are written.
FINDING_CHECKS: tuple[FindingCheck, ...] = (
    FindingCheck(
        "F-TARGET",
        "a plan below its target",
        ("retirement_age", "retirement_expenses", "take_home_pay"),
        _below_target,
    ),
    FindingCheck(
        "F-SHORTFALL",
        "severe shortfalls on failing paths",
        ("retirement_expenses",),
        _shortfall,
    ),
    FindingCheck(
        "F-UNFUNDED",
        "planned withdrawals or conversions that could not be funded",
        ("retirement_age",),
        _unfunded,
    ),
)


# The eleven checks the finding library will hold. TODO(findings): write each one as a
# FindingCheck from the experts' rule, then retire the stand-ins above.
PLANNED_FINDINGS: tuple[str, ...] = (
    "Income valley",
    "Catch-up contribution usage",
    "Tax bracket usage",
    "Tax-advantaged contribution capacity",
    "Shortfall risk",
    "RMD tax pressure",
    "IRA phaseout pressure",
    "Inherited IRA RMDs",
    "Early retirement income gap",
    "Compounded capacity issues",
    "Bridge to Social Security",
)


def run_findings(run: RunRecord, objective: ObjectiveRecord) -> tuple[Finding, ...]:
    """Run the fixed checklist on one simulated version."""
    found = []
    for check in FINDING_CHECKS:
        figure = check.test(run, objective)
        if figure is not None:
            found.append(
                Finding(
                    finding_id=check.finding_id,
                    library_version=FINDING_LIBRARY_VERSION,
                    label=check.label,
                    figure=figure,
                    levers=check.levers,
                )
            )
    return tuple(found)


def diff_findings(now: tuple[Finding, ...], baseline: tuple[Finding, ...]) -> tuple[Finding, ...]:
    """Mark each finding resolved, remaining or new against a baseline version."""
    current = {f.finding_id: f for f in now}
    before = {f.finding_id: f for f in baseline}
    marked = [
        (
            current[fid].model_copy(update={"status": "remaining"})
            if fid in current
            else old.model_copy(update={"status": "resolved"})
        )
        for fid, old in before.items()
    ]
    marked += [
        f.model_copy(update={"status": "new"}) for fid, f in current.items() if fid not in before
    ]
    return tuple(marked)


@dataclass(frozen=True)
class GapRule:
    blocks: str
    document: str
    blocking: bool
    action: Literal["detect", "detect_on_assumption", "request_document", "flag"]


# What each plan field blocks when it is missing, stale, coarse, estimated or partial.
GAP_RULES: dict[str, GapRule] = {
    "social_security_statement": GapRule(
        "claiming-age analysis", "Social Security statement", False, "detect_on_assumption"
    ),
    "account_balances": GapRule(
        "every engine run", "Current account statements", True, "request_document"
    ),
    "tax_return": GapRule(
        "Roth conversion sizing", "Most recent tax return", False, "request_document"
    ),
    "healthcare_costs": GapRule("healthcare risk", "Insurance and premium summary", False, "flag"),
}
_DEFAULT_GAP = GapRule("an unknown part of the plan", "Supporting document", False, "flag")


def gap_rule(field: str) -> GapRule:
    return GAP_RULES.get(field, _DEFAULT_GAP)


def gaps_for(model: PlanModel) -> tuple[DataGap, ...]:
    """Every plan field that is not usable as it stands, and what each one blocks."""
    gaps = []
    for name, status in sorted(model.field_status.items()):
        if status == "ok":
            continue
        rule = gap_rule(name)
        gaps.append(
            DataGap(
                field=name,
                kind=status,
                tier=model.data_tier,
                blocks=rule.blocks,
                document=rule.document,
                blocking=rule.blocking and status == "missing",
                action=rule.action,
            )
        )
    return tuple(gaps)


class Rule(Frozen):
    """A rule of thumb, expressed as model settings the engine can run."""

    rule_id: str
    version: str
    label: str
    settings: dict[str, str]


RULES: dict[str, Rule] = {
    r.rule_id: r
    for r in (
        Rule(
            rule_id="four_percent_withdrawal",
            version=RULE_LIBRARY_VERSION,
            label="the 4% withdrawal rule",
            settings={"withdrawal_policy": "fixed_real_4pct"},
        ),
        Rule(
            rule_id="taxable_first_order",
            version=RULE_LIBRARY_VERSION,
            label="spending taxable accounts first",
            settings={"withdrawal_order": "taxable,deferred,roth"},
        ),
    )
}


def rules_for(_model: object) -> tuple[Rule, ...]:
    """Which rules of thumb apply to a plan. Code decides; every result is reported."""
    return tuple(RULES.values())
