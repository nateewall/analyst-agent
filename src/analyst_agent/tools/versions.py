"""Version tools: the one tool that writes a plan version, and the one that reads it."""

from ..contracts import (
    ApplyRule,
    ApplyScenario,
    ChangeObjective,
    Figures,
    Frozen,
    ModelEdit,
    PinConstraint,
    PlanModel,
    ReasonCode,
    ScopeRecord,
    SetLever,
    Slot,
    SourceTag,
)
from ..libraries import RULES
from .base import ToolContext, ToolRejected
from .frame import VersionIn

_EPS = 1e-9


class EditModelIn(Frozen):
    base_version_id: str
    edit: ModelEdit
    source: SourceTag
    reason_code: ReasonCode


class EditModelOut(Frozen):
    version_id: str
    parent_id: str


def apply_edit(model: PlanModel, edit: ModelEdit, scope: ScopeRecord) -> PlanModel:
    """Apply one typed edit, or reject it. Anything outside the scope record is rejected."""
    match edit:
        case SetLever():
            bound = scope.lever(edit.lever)
            if bound is None:
                raise ToolRejected("outside_scope", f"{edit.lever} is not an allowed lever")
            if not bound.minimum - _EPS <= edit.value <= bound.maximum + _EPS:
                raise ToolRejected("outside_scope", f"{edit.lever} is outside its bounds")
            steps = (edit.value - bound.minimum) / bound.step
            if abs(steps - round(steps)) > 1e-6:
                raise ToolRejected("off_grid", f"{edit.lever} moves in steps of {bound.step}")
            if abs(getattr(model, edit.lever) - edit.value) < _EPS:
                raise ToolRejected("no_change", f"{edit.lever} already has that value")
            return model.model_copy(update={edit.lever: edit.value})
        case PinConstraint():
            if edit.preset_id not in {p.preset_id for p in scope.presets("constraint")}:
                raise ToolRejected("outside_scope", "that constraint is not on the preset menu")
            if edit.preset_id in model.constraints:
                raise ToolRejected("no_change", "that constraint is already pinned")
            return model.model_copy(update={"constraints": (*model.constraints, edit.preset_id)})
        case ChangeObjective():
            if edit.objective not in {p.preset_id for p in scope.presets("objective")}:
                raise ToolRejected("outside_scope", "that objective is not on the preset menu")
            if edit.objective == model.optimizer_objective:
                raise ToolRejected("no_change", "that is already the objective")
            return model.model_copy(update={"optimizer_objective": edit.objective})
        case ApplyRule():
            if edit.rule_id not in RULES:
                raise ToolRejected("outside_scope", "that rule is not in the rule library")
            if edit.rule_id == model.rule_id:
                raise ToolRejected("no_change", "that rule is already applied")
            return model.model_copy(update={"rule_id": edit.rule_id})
        case ApplyScenario():
            if edit.scenario_id not in {p.preset_id for p in scope.presets("scenario")}:
                raise ToolRejected("outside_scope", "that scenario is not on the preset menu")
            if edit.scenario_id == model.scenario_id:
                raise ToolRejected("no_change", "that scenario is already applied")
            return model.model_copy(update={"scenario_id": edit.scenario_id})
    raise ToolRejected("invalid_input", "unknown kind of edit")


def edit_model(ctx: ToolContext, args: EditModelIn) -> EditModelOut:
    workspace = ctx.workspace
    base = workspace.version(args.base_version_id)
    if base.slot == "current":
        raise ToolRejected("read_only", "edits start from the optimal plan, not the current plan")
    if args.source in ("current", "optimal"):
        raise ToolRejected("invalid_input", "that source tag is reserved for the harness")
    if args.source in ("advisor_constraint", "client_preference") and not ctx.confirmed:
        # The agent cannot confirm its own echo of a preference.
        raise ToolRejected("confirmation_required", "the gateway has recorded no confirmation")
    model = apply_edit(base.model, args.edit, workspace.scope)
    version = workspace.add_review_version(
        base.version_id, model, args.edit, args.source, args.reason_code
    )
    return EditModelOut(version_id=version.version_id, parent_id=base.version_id)


class ConstraintView(Frozen):
    version_id: str
    edit: ModelEdit
    source: SourceTag
    reason_code: ReasonCode | None


class VersionOut(Frozen):
    version_id: str
    parent_id: str | None
    slot: Slot
    source: SourceTag
    constraints: tuple[ConstraintView, ...]
    run_ids: tuple[str, ...]
    figures: Figures | None
    cost_vs_optimal: dict[str, float] | None


def decision_precision(figures: Figures) -> Figures:
    """Round figures to the precision a decision needs, and no finer."""
    values = figures.model_dump()
    return Figures(
        **{
            name: round(value, -3) if abs(value) >= 1_000 else round(value, 2)
            for name, value in values.items()
        }
    )


def get_version(ctx: ToolContext, args: VersionIn) -> VersionOut:
    workspace = ctx.workspace
    version = workspace.version(args.version_id)
    simulated_run = workspace.latest_run(version.version_id, "simulate")
    return VersionOut(
        version_id=version.version_id,
        parent_id=version.parent_id,
        slot=version.slot,
        source=version.source,
        constraints=tuple(
            ConstraintView(
                version_id=v.version_id, edit=v.edit, source=v.source, reason_code=v.reason_code
            )
            for v in workspace.edits(version.version_id)
        ),
        run_ids=tuple(r.run_id for r in workspace.runs_for(version.version_id)),
        figures=decision_precision(simulated_run.simulate.figures) if simulated_run else None,
        cost_vs_optimal=workspace.cost(version.version_id),
    )
