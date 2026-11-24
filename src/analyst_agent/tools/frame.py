"""Frame tools: the scope record, data gaps and the plan evaluator. All read-only."""

from ..contracts import (
    DataGap,
    Finding,
    Frozen,
    LeverBound,
    ObjectiveRecord,
    PresetEdit,
    RunRecord,
)
from ..libraries import (
    FINDING_LIBRARY_VERSION,
    GAP_LIBRARY_VERSION,
    diff_findings,
    gaps_for,
    run_findings,
)
from ..workspace import Workspace
from .base import ToolContext, ToolRejected


class VersionIn(Frozen):
    version_id: str


def simulated(workspace: Workspace, version_id: str) -> RunRecord:
    run = workspace.latest_run(workspace.version(version_id).version_id, "simulate")
    if run is None:
        raise ToolRejected("no_run", f"{version_id} has not been simulated")
    return run


class GetScopeIn(Frozen):
    workspace_id: str


class ScopeOut(Frozen):
    objective: ObjectiveRecord
    comparable_threshold_bp: float
    levers: tuple[LeverBound, ...]
    preset_menu: tuple[PresetEdit, ...]
    runs_left: int


def get_scope(ctx: ToolContext, args: GetScopeIn) -> ScopeOut:
    workspace = ctx.workspace
    if args.workspace_id != workspace.workspace_id:
        raise ToolRejected("wrong_workspace", "the session is bound to another workspace")
    scope = workspace.scope
    return ScopeOut(
        objective=scope.objective,
        comparable_threshold_bp=scope.comparable_threshold_bp,
        levers=scope.levers,
        preset_menu=scope.preset_menu,
        runs_left=max(0, scope.max_passes - ctx.passes_used),
    )


class DataGapsOut(Frozen):
    library_version: str
    gaps: tuple[DataGap, ...]


def get_data_gaps(ctx: ToolContext, args: VersionIn) -> DataGapsOut:
    model = ctx.workspace.version(args.version_id).model
    return DataGapsOut(library_version=GAP_LIBRARY_VERSION, gaps=gaps_for(model))


class EvaluatePlanIn(Frozen):
    version_id: str
    baseline_version_id: str | None = None


class FindingsOut(Frozen):
    library_version: str
    findings: tuple[Finding, ...]


def findings_for(
    workspace: Workspace, version_id: str, baseline_version_id: str | None = None
) -> tuple[Finding, ...]:
    objective = workspace.scope.objective
    found = run_findings(simulated(workspace, version_id), objective)
    if baseline_version_id is None or baseline_version_id == version_id:
        return found
    return diff_findings(found, run_findings(simulated(workspace, baseline_version_id), objective))


def evaluate_plan(ctx: ToolContext, args: EvaluatePlanIn) -> FindingsOut:
    return FindingsOut(
        library_version=FINDING_LIBRARY_VERSION,
        findings=findings_for(ctx.workspace, args.version_id, args.baseline_version_id),
    )
