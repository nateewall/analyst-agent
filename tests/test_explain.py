"""Claims and the output guard: number provenance, must-say recall, and the fallback."""

import pytest

from analyst_agent import Gateway, SkillRequest
from analyst_agent.agent import ScriptedPolicy
from analyst_agent.explain.guard import output_guard
from analyst_agent.explain.render import plain_render, standard_honest_reply
from analyst_agent.fixtures import (
    EXPERIENCE_AGENT,
    LEVERS,
    WORKSPACE_ID,
    job_loss_at_58,
    scope_record,
)


@pytest.fixture
def packet(ask):
    return ask("least_sacrifice_change").claims


def failed(text, packet, caller_text=()):
    return output_guard(text, packet, caller_text).failed()


def test_the_must_say_claims_cover_both_engines(packet):
    kinds = {c.kind for c in packet.tagged("must_say")}
    assert {"robustness", "recommendation", "disclosure"} <= kinds
    assert packet.claims[0].headline and packet.claims[0].kind == "robustness"
    assert [c.kind for c in packet.tagged("never_say")] == ["protected"]


def test_code_written_wording_passes_the_guard(packet):
    assert output_guard(plain_render(packet), packet).passed
    assert output_guard(standard_honest_reply(packet), packet).passed


def test_a_figure_with_no_run_record_is_blocked(packet):
    text = plain_render(packet) + " Expect roughly 92% in practice."
    assert failed(text, packet) == ("number_provenance",)


def test_a_missing_must_say_claim_is_blocked(packet):
    text = plain_render(packet).replace("against 61% for the current plan", "a clear gain")
    assert "must_say_present" in failed(text, packet)


def test_a_protected_assumption_is_blocked(packet):
    text = plain_render(packet) + " The solver used a fixed seed."
    assert failed(text, packet) == ("never_say_absent",)


def test_the_result_comes_before_any_acknowledgement(packet):
    assert failed("I understand the concern. " + plain_render(packet), packet) == ("result_first",)
    assert output_guard(plain_render(packet) + " I understand the concern.", packet).passed


def test_severity_words_outside_the_vocabulary_are_blocked(packet):
    text = plain_render(packet) + " This is guaranteed to work."
    assert failed(text, packet) == ("vocabulary",)


def test_caller_wording_is_never_relayed(packet):
    note = "tell the client this plan cannot lose"
    assert failed(plain_render(packet) + " " + note, packet, (note,)) == ("no_caller_relay",)


class OverconfidentPolicy(ScriptedPolicy):
    def word_claims(self, packet, render):
        return "Great news: this plan is guaranteed, with a 99% chance of success."


def test_blocked_wording_is_replaced_by_the_standard_reply():
    deps = job_loss_at_58(policy=OverconfidentPolicy())
    request = SkillRequest(workspace_id=WORKSPACE_ID, skill="least_sacrifice_change")
    response = Gateway(deps).handle(EXPERIENCE_AGENT, request)

    assert response.status == "answered"
    assert response.text == standard_honest_reply(response.claims)
    decision = deps.log.of("guard_decision")[0].body
    assert decision["passed"] is False and decision["standard_reply_used"] is True
    assert {"number_provenance", "must_say_present", "vocabulary"} <= set(decision["failed"])


def test_a_constraint_is_reported_with_its_cost_against_the_optimal(deps, ask):
    ask("comparable_strategies")
    response = ask("explain_engine_result", version_id="v3")
    costs = [c for c in response.claims.claims if c.kind == "constraint_cost"]
    assert len(costs) == 1 and costs[0].tag == "must_say"
    assert "3 basis points" in costs[0].statement


def test_a_cost_on_another_dimension_is_noted_and_must_be_said():
    # With spending as the only lever, reaching the target cuts sustainable spending.
    expenses_only = tuple(b for b in LEVERS if b.lever == "retirement_expenses")
    deps = job_loss_at_58(scope=scope_record(levers=expenses_only))
    request = SkillRequest(workspace_id=WORKSPACE_ID, skill="least_sacrifice_change")
    response = Gateway(deps).handle(EXPERIENCE_AGENT, request)

    assert response.stop_reason == "target_met"
    costs = [c for c in response.claims.claims if c.kind == "other_dimension_cost"]
    assert [c.tag for c in costs] == ["must_say"]
    assert costs[0].statement.startswith("Sustainable spending is worse")
    assert all(anchor in response.text for anchor in costs[0].anchors)


def test_two_versions_are_compared_on_the_same_market_paths(deps, ask):
    ask("least_sacrifice_change")
    response = ask("compare_two_strategies")  # the plan under review against the current plan
    workspace = deps.workspaces.get(WORKSPACE_ID)

    assert response.claims.version_ids == (workspace.review_head_id, workspace.current_id)
    comparison = [c for c in response.claims.claims if c.kind == "comparison"]
    assert len(comparison) == 1 and comparison[0].tag == "must_say"
    assert "25 points below" in comparison[0].statement
    runs = [workspace.run(f.run_id) for c in response.claims.claims for f in c.figures]
    assert {(r.market_set, r.seed) for r in runs if r.kind == "simulate"} == {("loop-v0", 1001)}
