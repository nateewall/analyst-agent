"""The eleven typed tools that sit between the agent and the engines.

Rules for every tool: typed inputs in, figures out, no free text; entitlement at each
call; every figure carries its run ID; no caller-supplied tools; each tool carries a
contract version; every tool is hosted internally. Names are placeholders until
benchmarking fixes the tool scope.
"""

from ..contracts import ExplanationPacket
from .base import CONTRACT_VERSION, Actor, Rejection, ToolContext, ToolRejected, ToolSpec
from .engine_tools import OptimizeOut, SimulateIn, SimulateOut, optimize_plan, simulate_strategy
from .frame import (
    DataGapsOut,
    EvaluatePlanIn,
    FindingsOut,
    GetScopeIn,
    ScopeOut,
    VersionIn,
    evaluate_plan,
    get_data_gaps,
    get_scope,
)
from .gate import ToolGate
from .menu import (
    RankedLeversOut,
    RulesOut,
    SensitivitiesOut,
    StrategyIn,
    get_rules,
    get_sensitivities,
    rank_levers,
)
from .report import BuildReportIn, build_report
from .versions import EditModelIn, EditModelOut, VersionOut, edit_model, get_version

_SPECS = (
    ToolSpec(
        "get_scope",
        "agent",
        "Read the scope record: objective, allowed levers and bounds, preset menu, runs left.",
        GetScopeIn,
        ScopeOut,
        get_scope,
    ),
    ToolSpec(
        "get_data_gaps",
        "agent",
        "List plan fields that are missing, stale, coarse, estimated or partial.",
        VersionIn,
        DataGapsOut,
        get_data_gaps,
    ),
    ToolSpec(
        "evaluate_plan",
        "agent",
        "Run the fixed finding checklist on a plan version, optionally against a baseline.",
        EvaluatePlanIn,
        FindingsOut,
        evaluate_plan,
    ),
    ToolSpec(
        "optimize_plan",
        "harness",
        "Solve for the best cashflows under the fixed assumptions.",
        VersionIn,
        OptimizeOut,
        optimize_plan,
        writes="run_record",
        profiles=("internal",),
    ),
    ToolSpec(
        "simulate_strategy",
        "harness",
        "Run a strategy on the request's market set.",
        SimulateIn,
        SimulateOut,
        simulate_strategy,
        writes="run_record",
        profiles=("internal",),
    ),
    ToolSpec(
        "get_sensitivities",
        "agent",
        "List the decisions in a strategy that cost little to change.",
        StrategyIn,
        SensitivitiesOut,
        get_sensitivities,
    ),
    ToolSpec(
        "rank_levers",
        "agent",
        "Rank the allowed levers for a plan version by gain per unit of sacrifice.",
        VersionIn,
        RankedLeversOut,
        rank_levers,
    ),
    ToolSpec(
        "get_rules",
        "agent",
        "List the rules of thumb that apply to a plan version.",
        VersionIn,
        RulesOut,
        get_rules,
    ),
    ToolSpec(
        "edit_model",
        "agent",
        "Make one typed edit to a plan version. Returns a new version or a typed rejection.",
        EditModelIn,
        EditModelOut,
        edit_model,
        writes="version",
    ),
    ToolSpec(
        "get_version",
        "agent",
        "Read a plan version: its parent, constraints, run IDs, figures and cost.",
        VersionIn,
        VersionOut,
        get_version,
    ),
    ToolSpec(
        "build_report",
        "agent",
        "Build the explanation packet for the versions being reported.",
        BuildReportIn,
        ExplanationPacket,
        build_report,
        writes="packet",
    ),
)

TOOLS: dict[str, ToolSpec] = {spec.name: spec for spec in _SPECS}

__all__ = [
    "CONTRACT_VERSION",
    "TOOLS",
    "Actor",
    "Rejection",
    "ToolContext",
    "ToolGate",
    "ToolRejected",
    "ToolSpec",
]
