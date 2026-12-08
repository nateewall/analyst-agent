"""The single run, end to end on the stub engines and the stub weakness rules."""

import pytest

from analyst_agent import Analyst
from analyst_agent.contracts import OptimizeResult
from analyst_agent.engines import Engines, StubEngine
from analyst_agent.fixtures import demo_deps, job_loss_at_58
from analyst_agent.harness import HarnessError


def test_a_base_plan_is_evaluated_optimized_simulated_compared_and_explained(analyst, plan):
    response = analyst.run(plan)
    assert (response.status, response.standard_reply_used) == ("answered", False)
    comparison = response.comparison
    primary = comparison.metric("probability_of_success")
    assert (primary.base, primary.optimized) == (0.61, 0.74)
    statuses = {w.weakness_id: w.status for w in comparison.weaknesses}
    assert statuses == {
        "shortfall_risk": "remaining",
        "severe_shortfalls": "resolved",
        "early_retirement_income_gap": "remaining",
    }
    assert comparison.weaknesses[0].improvement == pytest.approx(0.13)


def test_the_explanation_cites_how_much_each_weakness_improved_and_what_remains(analyst, plan):
    text = analyst.run(plan).text
    assert text.startswith("The optimized plan's probability of success is 74%, against 61%")
    assert "Shortfall risk: still present. It improved from 39% to 26%, 13 points better." in text
    assert (
        "Severe shortfalls: resolved. It improved from 15.6% to 10.4%, 5.2 points better." in text
    )
    assert "Early retirement income gap: still present. It is unchanged at 5 years." in text
    assert (
        "Still present under the optimized plan: Shortfall risk, Early retirement income gap."
        in text
    )
    # A cost on another metric is said, not hidden.
    assert (
        "Median net to heirs is worse than under the base plan: $718,000 against $727,000." in text
    )


def test_every_figure_traces_to_a_run_of_this_request(analyst, plan):
    response = analyst.run(plan)
    assert len(response.run_ids) == 5
    for claim in response.claims.claims:
        for figure in claim.figures:
            assert figure.run_id in response.run_ids, (claim.claim_id, figure.name)


def test_both_plans_run_on_the_harness_market_set(deps, analyst, plan):
    analyst.run(plan)
    runs = [r.body for r in deps.log.of("engine_run") if r.body["run_kind"] == "simulate"]
    assert [(r["subject"], r["market_set"], r["seed"]) for r in runs] == [
        ("base", "loop-v0", 1001),
        ("optimized", "loop-v0", 1001),
    ]


def test_every_record_carries_the_manifest_in_order(deps, analyst, plan):
    analyst.run(plan)
    kinds = [r.kind for r in deps.log.records]
    assert kinds == [
        "request",
        "input_snapshot",
        "engine_run",
        "weakness_evaluation",
        "engine_run",
        "engine_run",
        "weakness_evaluation",
        "comparison",
        "render",
        "guard_decision",
        "final_output",
    ]
    manifest = deps.log.records[0].manifest
    assert (manifest.engine, manifest.weaknesses) == ("stub-0.3+stub-0.3", "stub-0.1")
    assert all(r.manifest == manifest for r in deps.log.records)
    assert len({r.request_id for r in deps.log.records}) == 1


def test_the_caller_cannot_choose_the_market_set(analyst, plan):
    response = analyst.run({"plan": plan.model_dump(), "market_set": "heldout-v0"})
    assert (response.status, response.reason_code) == ("refused", "invalid_request")


def test_explanations_are_advisor_facing_only(analyst, plan):
    response = analyst.run({"plan": plan.model_dump(), "render": "client"})
    assert (response.status, response.reason_code) == ("refused", "render_not_entitled")


def test_a_plan_the_engine_cannot_represent_is_handed_to_the_advisor(deps, analyst):
    body = job_loss_at_58().body
    del body["savings"]
    response = analyst.run(job_loss_at_58().model_copy(update={"body": body}))
    assert (response.status, response.reason_code) == ("handed_to_advisor", "cannot_represent")
    assert response.text is None
    # The engine's reason reaches the advisor on the response, and the log.
    assert "savings" in response.note
    assert response.note == deps.log.of("final_output")[0].body["detail"]


def test_an_answered_run_carries_no_note(analyst, plan):
    assert analyst.run(plan).note is None


def test_the_same_plan_gives_the_same_answer(plan):
    first, second = Analyst(demo_deps()).run(plan), Analyst(demo_deps()).run(plan)
    assert first.comparison == second.comparison
    assert first.text == second.text


def test_an_optimizer_that_answers_for_another_plan_is_a_bug():
    class Confused(StubEngine):
        def optimize(self, plan, strategy_id) -> OptimizeResult:
            return super().optimize(plan, strategy_id).model_copy(update={"plan_id": "other"})

    engines = Engines(optimizer=Confused(), simulator=StubEngine())
    with pytest.raises(HarnessError, match="different plan"):
        Analyst(demo_deps(engines=engines)).run(job_loss_at_58())


def test_a_simulator_that_leaves_out_a_metric_is_a_bug():
    class Partial(StubEngine):
        def simulate(self, plan, solution, market_set):
            result = super().simulate(plan, solution, market_set)
            metrics = {k: v for k, v in result.metrics.items() if k != "inflation_risk"}
            return result.model_copy(update={"metrics": metrics})

    engine = Partial()
    with pytest.raises(HarnessError, match="inflation_risk"):
        Analyst(demo_deps(engines=Engines(engine, engine))).run(job_loss_at_58())
