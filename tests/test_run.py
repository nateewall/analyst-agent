"""The single run, end to end on the stub engines and the stub weakness rules."""

import pytest

from analyst_agent import Analyst
from analyst_agent.agent import Wording
from analyst_agent.contracts import OptimizeResult, SpendingNeed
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
    # A cost on another metric is said, not hidden, with each figure's plan.
    assert (
        "Median net to heirs is worse under the optimized plan: $718,000, against $727,000 "
        "under the base plan." in text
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
        "reply_attempt",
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


def test_the_packet_says_the_need_the_optimizer_judged_both_plans_at():
    class Short(StubEngine):
        def optimize(self, plan, strategy_id) -> OptimizeResult:
            result = super().optimize(plan, strategy_id)
            need = SpendingNeed(stated=60_000.0, judged_at=48_000.0, short=True, fundable=48_000.0)
            return result.model_copy(update={"objective": "maxSpending", "need": need})

    engine = Short()
    deps = demo_deps(engines=Engines(engine, engine))
    response = Analyst(deps).run(job_loss_at_58())
    assert (response.status, response.standard_reply_used) == ("answered", False)
    need = response.claims.claims[1]
    assert need.kind == "need"
    assert need.statement.startswith(
        "The plan cannot fund its stated need of $60,000 a year in today's dollars"
    )
    optimize = next(r for r in deps.log.of("engine_run") if r.body["run_kind"] == "optimize")
    assert {f.run_id for f in need.figures} == {optimize.body["run_id"]}
    assert "for the most the plan can spend each year" in response.text


class FixedWording:
    model_id = "fixed"

    def __init__(self, text: str) -> None:
        self.text = text

    def word_claims(self, packet, render) -> Wording:
        return Wording(text=self.text, model=self.model_id)


def test_a_status_word_that_contradicts_the_comparison_sends_the_code_written_reply(plan):
    said = Analyst(demo_deps()).run(plan).text
    wrong = said.replace("Severe shortfalls: resolved.", "Severe shortfalls: still present.")
    assert wrong != said
    deps = demo_deps(policy=FixedWording(wrong))
    response = Analyst(deps).run(plan)
    assert response.standard_reply_used
    assert "Severe shortfalls: resolved." in response.text
    decision = deps.log.of("guard_decision")[0].body
    assert list(decision["failed"]) == ["status_words"]
    assert decision["policy_version"] == "placeholder-3"


# packet 2 served (cashflow phases, build step 6) -------------------------------------


def _phased_engines(rules="owl_replay"):
    """The stub with two yearly rows on each simulation, so the comparison has phases,
    and the Owl replay's rules named."""
    from test_llm_policy import _a_year

    class WithYears(StubEngine):
        def simulate(self, plan, solution, market_set):
            result = super().simulate(plan, solution, market_set)
            years = (_a_year(), _a_year(year=2027, plan_year=1, bracket_room=None))
            return result.model_copy(update={"yearly": years})

    engine = WithYears()
    return Engines(engine, engine, replay_rules=rules)


def test_with_phases_packet_two_is_served_and_the_table_follows_the_guarded_prose():
    deps = demo_deps(engines=_phased_engines())
    response = Analyst(deps).run(job_loss_at_58())
    assert (response.status, response.standard_reply_used) == ("answered", False)
    assert any(c.kind == "phase" for c in response.claims.claims)
    assert response.table is not None and response.table.startswith("| | Optimized | Base |")
    prose = response.text[: -len("\n\n" + response.table)]
    assert response.text == prose + "\n\n" + response.table
    # The guard read the prose alone, and passed it.
    attempt = deps.log.of("reply_attempt")[0].body
    assert attempt["text"] == prose and attempt["table"] == response.table
    assert attempt["guard"]["strict"] and attempt["guard"]["policy_version"] == "placeholder-3"
    assert attempt["guard"]["text_chars"] == len(prose)
    assert deps.log.of("final_output")[0].body["text"] == response.text
    # Packet 2 and its claims' version.
    assert deps.log.of("reply_attempt")[0].manifest.packet == "2.4"


def test_a_blocked_wording_of_packet_two_sends_the_code_written_prose_then_the_table():
    from analyst_agent.explain.render import code_written_reply

    deps = demo_deps(engines=_phased_engines(), policy=FixedWording("The plan is 99% better."))
    response = Analyst(deps).run(job_loss_at_58())
    assert response.standard_reply_used
    assert response.text == code_written_reply(response.claims, response.table)
    attempt = deps.log.of("reply_attempt")[0].body
    assert attempt["code_written_because"] == "blocked"
    assert attempt["code_written_guard"]["strict"]


def test_engines_that_name_no_replay_rules_are_served_packet_one():
    deps = demo_deps(engines=_phased_engines(rules=None))
    response = Analyst(deps).run(job_loss_at_58())
    assert response.status == "answered"
    assert not any(c.kind == "phase" for c in response.claims.claims)
    # Packet 1 has no phase claims, so no table follows, though the comparison has phases.
    assert response.comparison.phases and response.table is None
    assert deps.log.of("reply_attempt")[0].body["table"] is None
    # And the manifest says so.
    assert {r.manifest.packet for r in deps.log.records} == {"1"}


def test_replay_rules_with_no_words_stop_the_run():
    with pytest.raises(HarnessError, match="no words for the replay rules"):
        Analyst(demo_deps(engines=_phased_engines(rules="other"))).run(job_loss_at_58())
