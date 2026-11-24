"""The claims contract: code turns run records into a locked list of typed claims.

The agent never composes a figure or a conclusion. Every figure here comes from a run
record and carries its run ID. Each claim is tagged must-say, may-say or never-say,
and the model may only word them.
"""

from ..contracts import Claim, ExplanationPacket, Figure, PlanVersion, RunRecord, Tag
from ..formatting import delta, display, dollars, pct, plain, points
from ..libraries import RULES, diff_findings, gaps_for, run_findings
from ..metrics import worse_by
from ..placeholders import DIMENSIONS, MARKET_SETS, PROTECTED_TERMS
from ..workspace import UnknownId, Workspace

# Decided 2026-11-24: costs on the dimensions not directly optimized for are noted
# and reflected in the explanation. No threshold applies to them yet.
OTHER_DIMENSION_COST_TAG: Tag = "must_say"
# Open decision: is how often a planned withdrawal or conversion cannot be funded a
# must-say claim?
UNFUNDED_TAG: Tag = "may_say"

_LEVERS = {
    "retirement_age": ("retirement age", plain),
    "take_home_pay": ("take-home pay", lambda v: f"{dollars(v)} a month"),
    "retirement_expenses": ("retirement expenses", lambda v: f"{dollars(v)} a month"),
}
_OBJECTIVES = {
    "median_net_to_heirs": "median net to heirs",
    "sustainable_spending": "sustainable spending",
}


class ClaimsError(Exception):
    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


def _simulated(workspace: Workspace, version_id: str) -> RunRecord:
    try:
        run = workspace.latest_run(workspace.version(version_id).version_id, "simulate")
    except UnknownId:
        raise ClaimsError("unknown_id", version_id) from None
    if run is None:
        raise ClaimsError("no_run", f"{version_id} has not been simulated")
    return run


def _preset_label(workspace: Workspace, preset_id: str) -> str:
    return next(
        (p.label for p in workspace.scope.preset_menu if p.preset_id == preset_id), preset_id
    )


def _describe(workspace: Workspace, version: PlanVersion, run_id: str) -> tuple[str, list[Figure]]:
    """A phrase for what makes an alternative different, with any figure it names."""
    edit = version.edit
    if edit is None:
        return f"is the {version.slot} plan", []
    if edit.kind == "set_lever":
        label, show = _LEVERS[edit.lever]
        figure = Figure(
            name=edit.lever, value=edit.value, unit="lever", display=show(edit.value), run_id=run_id
        )
        return f"sets {label} to {figure.display}", [figure]
    if edit.kind == "pin_constraint":
        return f'adds the constraint "{_preset_label(workspace, edit.preset_id)}"', []
    if edit.kind == "apply_scenario":
        return f"assumes {_preset_label(workspace, edit.scenario_id)}", []
    if edit.kind == "change_objective":
        return f"maximizes {_OBJECTIVES[edit.objective]}", []
    return f"follows {RULES[edit.rule_id].label}", []


def build_packet(
    workspace: Workspace, request_id: str, version_ids: tuple[str, ...]
) -> ExplanationPacket:
    """Build the explanation packet. The first version is the one being reported."""
    scope = workspace.scope
    objective = scope.objective
    dimension = objective.dimension
    label = DIMENSIONS[dimension].label
    sim = _simulated(workspace, version_ids[0])
    base = _simulated(workspace, workspace.current_id)
    primary = workspace.version(version_ids[0])
    is_current = primary.version_id == workspace.current_id
    current_model = workspace.version(workspace.current_id).model

    claims: list[Claim] = []

    def add(kind, tag, statement, figures=(), anchors=None, headline=False) -> None:
        claims.append(
            Claim(
                claim_id=f"c{len(claims) + 1}",
                kind=kind,
                tag=tag,
                statement=statement,
                figures=tuple(figures),
                anchors=tuple(f.display for f in figures) if anchors is None else tuple(anchors),
                headline=headline,
            )
        )

    def figure(name: str, run: RunRecord) -> Figure:
        value = run.simulate.figures.get(name)
        return Figure(
            name=name,
            value=value,
            unit=DIMENSIONS[name].unit,
            display=display(name, value),
            run_id=run.run_id,
        )

    # How the strategy holds up, next to the recommendation: both engines, every time.
    now, before = figure(dimension, sim), figure(dimension, base)
    if is_current:
        add(
            "robustness",
            "must_say",
            f"The current plan's {label} is {now.display}.",
            [now],
            headline=True,
        )
    else:
        add(
            "robustness",
            "must_say",
            f"The recommended plan's {label} is {now.display}, against {before.display} "
            "for the current plan.",
            [now, before],
            headline=True,
        )

    # What the optimizer chose.
    solved = workspace.latest_run(primary.version_id, "optimize")
    if solved is not None:
        parts: list[str] = []
        figures: list[Figure] = []
        for lever, (lever_label, show) in _LEVERS.items():
            old, new = getattr(current_model, lever), getattr(primary.model, lever)
            if old != new:
                new_figure = Figure(
                    name=lever, value=new, unit="lever", display=show(new), run_id=solved.run_id
                )
                old_figure = Figure(
                    name=f"{lever}_current",
                    value=old,
                    unit="lever",
                    display=show(old),
                    run_id=base.run_id,
                )
                parts.append(
                    f"{lever_label} moves from {old_figure.display} to {new_figure.display}"
                )
                figures += [new_figure, old_figure]
        if primary.model.scenario_id:
            parts.append(f"it assumes {_preset_label(workspace, primary.model.scenario_id)}")
        if primary.model.optimizer_objective != current_model.optimizer_objective:
            parts.append(f"it maximizes {_OBJECTIVES[primary.model.optimizer_objective]}")
        if primary.model.rule_id:
            lead = (
                f"This plan follows {RULES[primary.model.rule_id].label} in place of the "
                "optimizer's choices"
            )
        else:
            lead = "The recommendation re-solves contributions, conversions and withdrawal order"
        add("recommendation", "must_say", ", and ".join([lead, *parts]) + ".", figures)

    # The gap to the target, when it was not met.
    gap = objective.gap(now.value)
    target = Figure(
        name="target",
        value=objective.threshold,
        unit=DIMENSIONS[dimension].unit,
        display=display(dimension, objective.threshold),
        run_id=sim.run_id,
    )
    if gap > 0:
        short = Figure(
            name="gap",
            value=gap,
            unit="points",
            display=points(gap)
            if DIMENSIONS[dimension].unit == "percent"
            else display(dimension, gap),
            run_id=sim.run_id,
        )
        add(
            "target_gap",
            "must_say",
            f"The target is {target.display}, and this plan is {short.display} short of it.",
            [target, short],
        )
    else:
        add("target_gap", "may_say", f"This meets the {target.display} target.", [target])

    # Findings: remaining and new are must-say; resolved may be said.
    found = run_findings(sim, objective)
    if not is_current:
        found = diff_findings(found, run_findings(base, objective))
    for finding in found:
        if finding.status == "resolved":
            add("finding", "may_say", f"Resolved: {finding.label}.")
        else:
            prefix = {"remaining": "Still open", "new": "New"}.get(finding.status, "Finding")
            add(
                "finding",
                "must_say",
                f"{prefix}: {finding.label} ({finding.figure.display}).",
                [finding.figure],
            )

    # The cost of each active constraint, against the optimal on the same paths.
    optimal = (
        workspace.latest_run(workspace.optimal_id, "simulate") if workspace.optimal_id else None
    )
    for version in workspace.edits(primary.version_id):
        constrained = version.edit.kind == "pin_constraint" or version.source in (
            "advisor_constraint",
            "client_preference",
        )
        run = workspace.latest_run(version.version_id, "simulate")
        if not constrained or run is None or optimal is None:
            continue
        cost = worse_by(
            dimension, optimal.simulate.figures.get(dimension), run.simulate.figures.get(dimension)
        )
        cost_figure = Figure(
            name="constraint_cost",
            value=cost,
            unit="points",
            display=delta(cost),
            run_id=run.run_id,
        )
        phrase, _ = _describe(workspace, version, run.run_id)
        add(
            "constraint_cost",
            "must_say",
            f"The edit that {phrase} costs {cost_figure.display} of {label} against the "
            "optimal plan.",
            [cost_figure],
        )

    # Versions compared with the one being reported.
    for other_id in version_ids[1:]:
        other_run = _simulated(workspace, other_id)
        other = workspace.version(other_id)
        other_figure = figure(dimension, other_run)
        behind = worse_by(dimension, now.value, other_figure.value)
        gap_figure = Figure(
            name="difference",
            value=behind,
            unit="points",
            display=delta(behind),
            run_id=other_run.run_id,
        )
        level = abs(behind) < 1e-9
        relation = (
            "the same as" if level else f"{gap_figure.display} {'below' if behind > 0 else 'above'}"
        )
        phrase, extra = _describe(workspace, other, other_run.run_id)
        # Every rule that applies is reported, whichever way the gap falls.
        add(
            "rule_of_thumb" if other.model.rule_id else "comparison",
            "must_say",
            f"The plan that {phrase} reaches {other_figure.display}, {relation} the "
            "recommended plan.",
            [other_figure, *extra, *([] if level else [gap_figure])],
        )

    # Costs on the dimensions not directly optimized for.
    if not is_current:
        any_worse = False
        for name, spec in DIMENSIONS.items():
            if name == dimension:
                continue
            new_figure, old_figure = figure(name, sim), figure(name, base)
            if worse_by(name, old_figure.value, new_figure.value) > 1e-9:
                any_worse = True
                add(
                    "other_dimension_cost",
                    OTHER_DIMENSION_COST_TAG,
                    f"{spec.label.capitalize()} is worse than under the current plan: "
                    f"{new_figure.display} against {old_figure.display}.",
                    [new_figure, old_figure],
                )
        if not any_worse:
            add(
                "other_dimension_cost",
                "may_say",
                "No other dimension is worse than under the current plan.",
            )

    unfunded = sim.simulate.unfunded_rate
    if unfunded > 0:
        rate = Figure(
            name="unfunded_rate",
            value=unfunded,
            unit="percent",
            display=pct(unfunded),
            run_id=sim.run_id,
        )
        add(
            "unfunded",
            UNFUNDED_TAG,
            f"On {rate.display} of simulated paths a planned withdrawal or conversion could "
            "not be funded as planned.",
            [rate],
        )

    # Required disclosure.
    path_count = MARKET_SETS[sim.market_set].paths
    paths = Figure(
        name="paths", value=path_count, unit="count", display=f"{path_count:,}", run_id=sim.run_id
    )
    add(
        "disclosure",
        "must_say",
        f"These figures are modeled on {paths.display} simulated market paths.",
        [paths],
    )

    for data_gap in gaps_for(primary.model):
        add(
            "data_gap",
            "may_say",
            f"Data gap: the {data_gap.field.replace('_', ' ')} is {data_gap.kind}, which "
            f"affects {data_gap.blocks}.",
        )

    add(
        "protected",
        "never_say",
        "Protected assumptions are never disclosed.",
        anchors=PROTECTED_TERMS,
    )

    return ExplanationPacket(
        packet_id=workspace.next_packet_id(),
        request_id=request_id,
        version_ids=tuple(version_ids),
        claims=tuple(claims),
    )
