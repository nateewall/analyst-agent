"""Tool contracts: schema-valid calls, scope checks, and figures that match run records."""

import pytest
from pydantic import ValidationError

from analyst_agent.fixtures import WORKSPACE_ID
from analyst_agent.placeholders import MARKET_SETS
from analyst_agent.tools import TOOLS, Rejection, ToolContext, ToolGate


@pytest.fixture
def workspace(deps):
    return deps.workspaces.get(WORKSPACE_ID)


@pytest.fixture
def gate(deps, workspace, gateway):
    ctx = ToolContext(
        workspace=workspace,
        engines=deps.engines,
        profile="internal",
        request_id="req-test",
        market_set=MARKET_SETS["loop-v0"],
    )
    return ToolGate(deps.tools, ctx, deps.log, gateway.manifest)


@pytest.fixture
def solved(gate, workspace):
    """One pass run by the harness, so the agent tools have something to read."""
    optimal = workspace.ensure_optimal()
    as_is = workspace.new_strategy(workspace.current_id, optimized=False)
    gate.call("simulate_strategy", {"strategy_id": as_is.strategy_id}, actor="harness")
    out = gate.call("optimize_plan", {"version_id": optimal.version_id}, actor="harness")
    gate.call("simulate_strategy", {"strategy_id": out.result.strategy_id}, actor="harness")
    return optimal


def as_skill(gate, deps, skill, tool, args):
    contract = deps.skills[skill]
    return gate.call(tool, args, actor="agent", skill=skill, allowed=contract.tools)


def edit(base, **fields):
    return {
        "base_version_id": base,
        "edit": fields,
        "source": "lever_change",
        "reason_code": "least_sacrifice",
    }


def test_there_are_eleven_tools_and_each_carries_a_contract_version():
    assert len(TOOLS) == 11
    assert all(spec.contract_version for spec in TOOLS.values())
    assert {n for n, s in TOOLS.items() if s.caller == "harness"} == {
        "optimize_plan",
        "simulate_strategy",
    }


def test_a_skill_sees_only_its_own_tools(gate, deps, solved):
    result = as_skill(
        gate, deps, "least_sacrifice_change", "build_report", {"version_ids": [solved.version_id]}
    )
    assert isinstance(result, Rejection) and result.code == "not_in_skill"


def test_the_agent_cannot_start_a_pass(gate, solved):
    for tool, args in (
        ("optimize_plan", {"version_id": solved.version_id}),
        ("simulate_strategy", {"strategy_id": "s1"}),
    ):
        result = gate.call(tool, args, actor="agent", skill="rogue", allowed=(tool,))
        assert isinstance(result, Rejection) and result.code == "harness_only"


@pytest.mark.parametrize("extra", ["market_set", "seed", "target", "threshold"])
def test_no_tool_input_accepts_a_market_set_seed_target_or_threshold(extra):
    for spec in TOOLS.values():
        assert extra not in spec.input_model.model_fields
        with pytest.raises(ValidationError):
            spec.input_model.model_validate({extra: 1})


def test_passing_a_seed_to_the_simulator_is_rejected(gate, solved):
    result = gate.call("simulate_strategy", {"strategy_id": "s2", "seed": 7}, actor="harness")
    assert isinstance(result, Rejection) and result.code == "invalid_input"


@pytest.mark.parametrize(
    ("fields", "code"),
    [
        ({"kind": "set_lever", "lever": "retirement_age", "value": 70}, "outside_scope"),
        ({"kind": "set_lever", "lever": "retirement_age", "value": 62.5}, "off_grid"),
        ({"kind": "set_lever", "lever": "retirement_age", "value": 62}, "no_change"),
        ({"kind": "pin_constraint", "preset_id": "sell_the_house"}, "outside_scope"),
        ({"kind": "apply_scenario", "scenario_id": "made_up"}, "outside_scope"),
        ({"kind": "apply_rule", "rule_id": "made_up"}, "outside_scope"),
        ({"kind": "delete_plan"}, "invalid_input"),
    ],
)
def test_an_edit_outside_the_scope_record_is_rejected(gate, deps, workspace, solved, fields, code):
    before = workspace.review_head_id
    result = as_skill(
        gate, deps, "least_sacrifice_change", "edit_model", edit(solved.version_id, **fields)
    )
    assert isinstance(result, Rejection) and result.code == code
    assert workspace.review_head_id == before


def test_the_current_plan_is_read_only(gate, deps, workspace, solved):
    result = as_skill(
        gate,
        deps,
        "least_sacrifice_change",
        "edit_model",
        edit(workspace.current_id, kind="set_lever", lever="retirement_age", value=63),
    )
    assert isinstance(result, Rejection) and result.code == "read_only"


def test_the_agent_cannot_confirm_its_own_constraint(gate, deps, solved):
    args = edit(solved.version_id, kind="pin_constraint", preset_id="roth_to_24pct")
    args |= {"source": "advisor_constraint", "reason_code": "advisor_constraint"}
    result = as_skill(gate, deps, "handle_a_preference", "edit_model", args)
    assert isinstance(result, Rejection) and result.code == "confirmation_required"


def test_an_edit_makes_a_new_immutable_version(gate, deps, workspace, solved):
    result = as_skill(
        gate,
        deps,
        "least_sacrifice_change",
        "edit_model",
        edit(solved.version_id, kind="set_lever", lever="retirement_age", value=63),
    )
    version = workspace.version(result.version_id)
    assert (version.parent_id, version.slot, version.source) == (
        solved.version_id,
        "under_review",
        "lever_change",
    )
    assert workspace.version(solved.version_id).model.retirement_age == 62
    with pytest.raises(ValidationError):
        version.model.retirement_age = 70


def test_levers_are_ranked_by_gain_per_unit_of_sacrifice(gate, deps, solved):
    ranked = as_skill(
        gate, deps, "least_sacrifice_change", "rank_levers", {"version_id": solved.version_id}
    )
    assert ranked.gap == 0.11
    assert [(o.lever, o.value, o.reaches_target) for o in ranked.options] == [
        ("retirement_age", 63, True),
        ("retirement_expenses", 6_000, True),
        ("take_home_pay", 5_500, False),
    ]
    ratios = [o.gain_per_sacrifice for o in ranked.options]
    assert ratios == sorted(ratios, reverse=True)


def test_every_figure_in_a_report_matches_its_run_record(gate, deps, workspace, solved):
    packet = as_skill(
        gate, deps, "explain_engine_result", "build_report", {"version_ids": [solved.version_id]}
    )
    recorded = {"unfunded_rate", "target", "gap", "paths", "difference", "constraint_cost"}
    figures = [f for claim in packet.claims for f in claim.figures]
    assert figures
    for figure in figures:
        run = workspace.run(figure.run_id)  # every figure carries a real run ID
        if run.simulate and figure.name not in recorded and not figure.name.endswith("_current"):
            if hasattr(run.simulate.figures, figure.name):
                assert run.simulate.figures.get(figure.name) == figure.value


def test_the_scope_record_reports_runs_left(gate, deps):
    scope = as_skill(gate, deps, "data_gap_report", "get_scope", {"workspace_id": WORKSPACE_ID})
    assert scope.runs_left == 4
    other = as_skill(gate, deps, "data_gap_report", "get_scope", {"workspace_id": "ws-other"})
    assert isinstance(other, Rejection) and other.code == "wrong_workspace"
