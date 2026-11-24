"""The operating loop: stop reasons, the budget, and what the agent cannot change."""

from analyst_agent import Gateway, SkillRequest
from analyst_agent.contracts import LeverBound, ObjectiveRecord, PresetEdit
from analyst_agent.fixtures import (
    EXPERIENCE_AGENT,
    PRESET_MENU,
    WORKSPACE_ID,
    current_plan,
    job_loss_at_58,
    scope_record,
)


def run(deps, skill="least_sacrifice_change", **inputs):
    request = SkillRequest(workspace_id=WORKSPACE_ID, skill=skill, inputs=inputs)
    return Gateway(deps).handle(EXPERIENCE_AGENT, request)


def target(threshold: float) -> ObjectiveRecord:
    return ObjectiveRecord(
        dimension="probability_of_success",
        direction="at_least",
        threshold=threshold,
        set_by="advisor",
        set_at="2026-11-24",
    )


def test_the_spec_example_reaches_the_target_in_two_passes(deps):
    response = run(deps)
    workspace = deps.workspaces.get(WORKSPACE_ID)

    assert response.status == "answered"
    assert response.stop_reason == "target_met"
    assert response.gap is None
    checks = [r.body for r in deps.log.of("check_result")]
    assert [c["value"] for c in checks] == [0.74, 0.86]
    assert [c["met"] for c in checks] == [False, True]
    # The current plan is untouched, and the agent retired the client 12 months later.
    assert workspace.version(workspace.current_id).model.retirement_age == 62
    assert workspace.version(workspace.review_head_id).model.retirement_age == 63
    assert (
        workspace.latest_run(
            workspace.current_id, "simulate"
        ).simulate.figures.probability_of_success
        == 0.61
    )
    assert {f.status for f in response.findings} == {"resolved"}


def test_an_unreachable_target_spends_the_budget_and_states_the_true_gap():
    deps = job_loss_at_58(scope=scope_record(objective=target(0.999)))
    response = run(deps)

    assert response.stop_reason == "budget_spent"
    passes = deps.log.of("pass_record")
    # Phase 1: at most three Adjust turns, so at most four passes.
    assert len(passes) == 4
    best = max(r.body["value"] for r in deps.log.of("check_result"))
    assert response.gap == round(0.999 - best, 6)
    assert "short of it" in response.text


def test_no_allowed_move_left_is_reported_with_the_gap():
    only_lever = (
        LeverBound(
            lever="retirement_age",
            minimum=62,
            maximum=63,
            step=1,
            helpful_direction="up",
            sacrifice_per_step=1.0,
        ),
    )
    deps = job_loss_at_58(scope=scope_record(objective=target(0.95), levers=only_lever))
    response = run(deps)

    assert response.stop_reason == "no_allowed_move"
    assert response.gap == 0.09  # 95% target, 86% reached
    assert len(deps.log.of("pass_record")) == 2


def test_every_pass_runs_on_the_same_market_set_and_seed(deps):
    run(deps, skill="rule_of_thumb_check")
    passes = [r.body for r in deps.log.of("pass_record")]
    assert len(passes) == 3
    assert {(p["market_set"], p["seed"]) for p in passes} == {("loop-v0", 1001)}
    simulations = [r.body for r in deps.log.of("engine_run") if r.body["run_kind"] == "simulate"]
    assert {(s["market_set"], s["seed"]) for s in simulations} == {("loop-v0", 1001)}


def test_comparable_candidates_must_pass_the_threshold_check(deps):
    response = run(deps, skill="comparable_strategies")
    workspace = deps.workspaces.get(WORKSPACE_ID)
    checks = [r.body for r in deps.log.of("check_result")][1:]  # skip the optimal itself

    # 3 basis points is within the 5 basis point threshold; 40 is not.
    assert [(round(c["gap"] * 10_000), c["met"]) for c in checks] == [(3, True), (40, False)]
    assert response.claims.version_ids == (workspace.optimal_id, "v3")
    assert response.gap is None


def test_every_rule_is_reported_including_one_that_matches_the_plan(deps):
    response = run(deps, skill="rule_of_thumb_check")
    rules = [c for c in response.claims.claims if c.kind == "rule_of_thumb"]
    assert len(rules) == 2
    assert all(c.tag == "must_say" for c in rules)
    assert any("the same as" in c.statement for c in rules)


def test_a_what_if_runs_only_the_requested_preset_scenario(deps):
    response = run(deps, skill="preset_what_ifs", scenario_id="high_inflation")
    workspace = deps.workspaces.get(WORKSPACE_ID)
    scenario = workspace.version(response.versions[-1].version_id)
    assert scenario.model.scenario_id == "high_inflation"
    assert len(deps.log.of("pass_record")) == 2
    # Base assumptions stay locked: the optimal plan is unchanged.
    assert workspace.version(workspace.optimal_id).model.scenario_id is None


def test_a_blocking_data_gap_returns_a_typed_ask_before_any_engine_run():
    plan = current_plan(field_status={"account_balances": "missing"})
    deps = job_loss_at_58(plan=plan)
    response = run(deps)

    assert response.status == "needs_input"
    assert (response.ask.kind, response.ask.field) == ("document", "account_balances")
    assert response.ask.document == "Current account statements"
    assert deps.log.of("engine_run") == []
    assert response.text is None


def test_what_the_engine_cannot_represent_is_handed_to_the_advisor():
    menu = (*PRESET_MENU, PresetEdit(preset_id="pandemic", kind="scenario", label="a pandemic"))
    deps = job_loss_at_58(scope=scope_record(preset_menu=menu))
    response = run(deps, skill="preset_what_ifs", scenario_id="pandemic")

    assert response.status == "handed_to_advisor"
    assert response.reason_code == "cannot_represent"
    assert response.text is None


def test_the_log_carries_the_manifest_and_can_rebuild_the_request(deps):
    run(deps)
    kinds = [r.kind for r in deps.log.records]
    for expected in (
        "request_envelope",
        "objective_record",
        "input_snapshot",
        "pass_record",
        "agent_step",
        "engine_run",
        "check_result",
        "guard_decision",
        "final_output",
    ):
        assert expected in kinds
    manifest = deps.log.records[0].manifest
    assert all(r.manifest == manifest for r in deps.log.records)
    assert manifest.model == "scripted-policy"
    assert len(manifest.tools) == 11 and len(manifest.skills) == 11
    # L2: the options, their ranks and the one chosen.
    choice = next(r.body for r in deps.log.of("agent_step") if r.body["step"] == "choice")
    assert [o["rank"] for o in choice["options"]["options"]] == [1, 2, 3]
    assert choice["chosen"] == {"kind": "set_lever", "lever": "retirement_age", "value": 63.0}


def test_the_same_request_gives_the_same_figures_on_a_fresh_workspace():
    first, second = run(job_loss_at_58()), run(job_loss_at_58())
    assert first.claims == second.claims.model_copy(update={"request_id": first.request_id})
    assert first.text == second.text
