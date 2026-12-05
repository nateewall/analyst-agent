"""Owl as the prototype optimizer and simulator. Skipped unless owlplanner is installed:

    uv sync --group owl && uv run pytest tests/test_owl.py

Tiny market sets keep it to about a minute: every simulated path is an Owl solve.
"""

import dataclasses
from datetime import date

import pytest

pytest.importorskip("owlplanner")

from analyst_agent import Analyst  # noqa: E402
from analyst_agent.bootstrap import build_deps  # noqa: E402
from analyst_agent.config import Settings  # noqa: E402
from analyst_agent.contracts import PlanDocument  # noqa: E402
from analyst_agent.counterfactual import (  # noqa: E402
    BASE,
    counterfactual_card,
    evaluate_fixed,
    resolve_under,
    simulate_under,
    strategy_from_optimize,
    workbench_for,
)
from analyst_agent.engines import CannotRepresent, OutOfScope  # noqa: E402
from analyst_agent.engines.owl import owl_engines  # noqa: E402
from analyst_agent.engines.owl.case import OwlCase  # noqa: E402
from analyst_agent.fixtures import job_loss_at_58, job_loss_at_58_owl  # noqa: E402
from analyst_agent.logs import MemoryLog  # noqa: E402
from analyst_agent.placeholders import METRICS, MarketSet  # noqa: E402

TINY = MarketSet("owl-test", 6, 1001, "run")


@pytest.fixture(scope="module")
def engines():
    return owl_engines()


@pytest.fixture(scope="module")
def plan():
    return job_loss_at_58_owl()


@pytest.fixture(scope="module")
def solution(engines, plan):
    return engines.optimizer.optimize(plan, "s1")


# the case ------------------------------------------------------------------------


def _with(section: str, **values) -> PlanDocument:
    plan = job_loss_at_58_owl()
    case = dict(plan.body["case"])
    case[section] = {**case.get(section, {}), **values}
    return plan.model_copy(update={"body": {"case": case}})


@pytest.mark.parametrize(
    ("plan", "message"),
    [
        (job_loss_at_58(), "schema"),
        (_with("basic_info", date_of_brith=["1968-01-01"]), "unknown keys in \\[basic_info\\]"),
        (_with("rates_selection", method="historical"), "the scenario library sets"),
        (_with("fixed_income", social_security_trim_pct=20), "the scenario library sets"),
        (_with("solver_options", maxRothConverson=0), "unknown solver options"),
        (
            _with("solver_options", withdrawalOrder="taxable_first"),
            "not supported in the prototype",
        ),
        (_with("household_financial_profile", HFP_file_name="wages.xlsx"), "timeseries"),
    ],
    ids=["schema", "typo", "rates", "ss-cut", "option-typo", "slow-option", "hfp-file"],
)
def test_a_case_owl_would_misread_is_refused(plan, message):
    with pytest.raises(CannotRepresent, match=message):
        OwlCase.from_document(plan)


def test_a_missing_birth_date_is_refused_not_defaulted():
    plan = job_loss_at_58_owl()
    case = dict(plan.body["case"])
    case["basic_info"] = {k: v for k, v in case["basic_info"].items() if k != "date_of_birth"}
    with pytest.raises(CannotRepresent, match="date_of_birth"):
        OwlCase.from_document(plan.model_copy(update={"body": {"case": case}}))


def _with_timeseries(years=None, **columns) -> PlanDocument:
    plan = job_loss_at_58_owl()
    year = date.today().year
    series = {"years": years or [year, year + 1], **columns}
    return plan.model_copy(update={"body": {**plan.body, "timeseries": {"Alex": series}}})


def test_other_income_goes_in_the_timeseries():
    plan = _with_timeseries(**{"other inc": [12_000, 12_000]})
    owl_plan = OwlCase.from_document(plan).build(
        owl_engines().counterfactual.library().resolve(BASE).assumptions
    )
    assert owl_plan.other_inc_in[0, 0] == 12_000
    with pytest.raises(CannotRepresent, match="Roth conv"):
        OwlCase.from_document(_with_timeseries(**{"Roth conv": [1.0, 1.0]}))


@pytest.mark.parametrize(
    "column", ["anticipated wages", "months worked", "401k ctrb", "IRA ctrb", "HSA ctrb"]
)
def test_a_client_still_working_is_out_of_scope(column):
    # The prototype covers people in retirement only.
    plan = _with_timeseries(**{column: [0, 5]})
    with pytest.raises(OutOfScope, match="people in retirement"):
        OwlCase.from_document(plan)


def test_a_working_column_at_zero_is_retired():
    OwlCase.from_document(_with_timeseries(**{"anticipated wages": [0, 0]}))


def test_wages_and_contributions_before_the_plan_are_history_not_work():
    # Owl reads the five years before the plan: past wages for the Social Security
    # earnings test, Roth contributions for the five-year rule.
    two_years_ago = date.today().year - 2
    plan = _with_timeseries(
        years=[two_years_ago], **{"anticipated wages": [60_000], "Roth IRA ctrb": [7_000]}
    )
    owl_plan = OwlCase.from_document(plan).build(
        owl_engines().counterfactual.library().resolve(BASE).assumptions
    )
    assert owl_plan.omegaPast_in[0, 3] == 60_000  # the lead-in rows run from 5 years back


@pytest.mark.parametrize("offset", [-6, 92 - 58 + 1])
def test_a_year_outside_the_case_is_malformed_not_out_of_scope(offset):
    plan = _with_timeseries(years=[date.today().year + offset], **{"anticipated wages": [1]})
    with pytest.raises(CannotRepresent, match="outside") as refused:
        OwlCase.from_document(plan)
    assert not isinstance(refused.value, OutOfScope)


def test_a_client_still_working_is_handed_to_the_advisor_as_out_of_scope(monkeypatch):
    from analyst_agent import placeholders

    monkeypatch.setitem(placeholders.MARKET_SETS, TINY.name, TINY)
    settings = dataclasses.replace(Settings(), engines="owl", market_set=TINY.name)
    response = Analyst(build_deps(settings, log=MemoryLog())).run(
        _with_timeseries(**{"anticipated wages": [80_000, 80_000]})
    )
    assert (response.status, response.reason_code) == ("handed_to_advisor", "out_of_scope")


# the single run --------------------------------------------------------------------


def test_the_optimizer_returns_the_strategy_by_person_and_year(solution):
    assert solution.objective == "maxBequest" and solution.objective_value > 0
    assert solution.first_year == date.today().year
    conversions = solution.decisions["roth_conversion:Alex"]
    assert len(conversions) == len(solution.yearly) and conversions[0] > 0
    assert solution.yearly[0].age == 58
    assert {"withdrawal:tax_deferred:Alex", "withdrawal:taxable:Alex"} <= set(solution.decisions)


def test_the_simulator_returns_every_metric(engines, plan, solution):
    result = engines.simulator.simulate(plan, solution, TINY)
    assert set(METRICS) <= set(result.metrics)
    assert 0 <= result.metrics["probability_of_success"] <= 1
    assert result.unfunded_rate == 0.0  # Owl re-plans a path rather than leave a gap


def test_a_full_run_on_owl_is_answered(monkeypatch):
    from analyst_agent import placeholders

    monkeypatch.setitem(placeholders.MARKET_SETS, TINY.name, TINY)
    settings = dataclasses.replace(Settings(), engines="owl", market_set=TINY.name)
    deps = build_deps(settings, log=MemoryLog())
    response = Analyst(deps).run(job_loss_at_58_owl())
    assert response.status == "answered", response
    assert response.text.startswith("The optimized plan's probability of success is")
    assert Analyst(deps).manifest.engine.startswith("owl-")


def test_a_strategy_from_another_year_is_refused(engines, plan, solution):
    stale = solution.model_copy(update={"first_year": solution.first_year - 1})
    with pytest.raises(CannotRepresent, match="current year"):
        engines.simulator.simulate(plan, stale, TINY)


# the counterfactual tools ------------------------------------------------------------


def test_the_counterfactual_base_reproduces_the_single_run(engines, plan, solution):
    # Part 9's stage-0 check: same strategy, base assumptions, same draws.
    bench = workbench_for(engines, plan, TINY)
    single = engines.simulator.simulate(plan, solution, TINY)
    counterfactual, _ = simulate_under(bench, strategy_from_optimize(solution), BASE)
    assert dict(counterfactual.figures) == dict(single.metrics)


def test_the_optimum_evaluated_with_its_own_strategy_has_no_regret(engines, plan, solution):
    bench = workbench_for(engines, plan, TINY)
    optimum, _ = resolve_under(bench, BASE)
    own, _ = evaluate_fixed(bench, strategy_from_optimize(solution), BASE)
    assert own.feasible
    assert abs(optimum.objective_value - own.objective_value) <= 1e-3 * optimum.objective_value


def test_a_card_runs_on_owl_and_labels_its_forms(engines, plan, solution):
    bench = workbench_for(engines, plan, TINY)
    card = counterfactual_card(bench, "lower_returns", recommended=strategy_from_optimize(solution))
    assert card.hypothetical and card.regret >= 0
    assert card.optimizer.damage > 0  # lower returns cost bequest
    assert card.simulated_carry == "commit_and_recourse:1"
    heirs = next(r for r in card.simulated if r.name == "median_net_to_heirs")
    assert heirs.damage > 0
