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
from analyst_agent.engines import CannotRepresent  # noqa: E402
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


def test_wages_go_in_the_timeseries():
    plan = job_loss_at_58_owl()
    year = date.today().year
    body = {**plan.body, "timeseries": {"Alex": {"years": [year], "anticipated wages": [40_000]}}}
    owl_plan = OwlCase.from_document(plan.model_copy(update={"body": body})).build(
        owl_engines().counterfactual.library().resolve(BASE).assumptions
    )
    assert owl_plan.omega_in[0, 0] == 40_000
    bad = {**plan.body, "timeseries": {"Alex": {"years": [year], "Roth conv": [1.0]}}}
    with pytest.raises(CannotRepresent, match="Roth conv"):
        OwlCase.from_document(plan.model_copy(update={"body": bad}))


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
