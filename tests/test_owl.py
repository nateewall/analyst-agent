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
    Carry,
    SolveFailed,
    StrategyForm,
    counterfactual_card,
    evaluate_fixed,
    regret_matrix,
    resolve_under,
    simulate_under,
    strategy_from_optimize,
    workbench_for,
)
from analyst_agent.engines import CannotRepresent, OutOfScope  # noqa: E402
from analyst_agent.engines.owl import clock, owl_engines  # noqa: E402
from analyst_agent.engines.owl.case import OwlCase  # noqa: E402
from analyst_agent.fixtures import job_loss_at_58, job_loss_at_58_owl  # noqa: E402
from analyst_agent.logs import MemoryLog  # noqa: E402
from analyst_agent.placeholders import METRICS, MarketSet  # noqa: E402

TINY = MarketSet("owl-test", 6, 1001, "run")
DEFAULT_DAY = date(2026, 12, 6)


@pytest.fixture(scope="module", autouse=True)
def _default_planning_date():
    """These tests check the default planning date, whatever the environment sets."""
    assert Settings().planning_day == DEFAULT_DAY
    with clock.pinned(DEFAULT_DAY):
        yield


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
        (_with("solver_options", withLTCG="Optimize"), "not supported in the prototype"),
        (_with("basic_info", start_date="today"), "start_date"),
        (_with("basic_info", start_date="Today"), "start_date"),
        (_with("basic_info", start_date="02-29"), "every year has"),
        (_with("basic_info", start_date="13-01"), "every year has"),
        (_with("solver_options", withSSAges="optimize"), "claiming-age"),
        (_with("solver_options", withSSAges=["Alex"]), "claiming-age"),
        (_with("solver_options", mipStrategy="local-search"), "local search"),
        (_with("solver_options", breakpointMethod="branch-and-bound"), "breakpoint"),
        (_with("solver_options", withdrawalOrder="Taxable_First"), "taxable-first"),
        (_with("solver_options", withdrawalOrder="newest_first"), "withdrawalOrder"),
        (_with("solver_options", spendingSlack=10), "spendingSlack"),
        (_with("solver_options", spendingSlack="10%"), "must be a number"),
        (_with("solver_options", partialBequestWeight=1), "partialBequestWeight"),
        (_with("solver_options", epsilon=1e-3), "epsilon"),
    ],
    ids=[
        "schema", "typo", "rates", "ss-cut", "option-typo", "slow-option", "hfp-file",
        "mixed-integer-mode", "start-today", "start-Today", "start-leap-day", "start-month",
        "claiming-search", "claiming-search-named", "local-search", "breakpoint-preset",
        "taxable-first-any-case", "unknown-order", "spending-slack", "slack-not-a-number",
        "partial-bequest-weight", "epsilon",
    ],
)  # fmt: skip
def test_a_case_owl_would_misread_is_refused(plan, message):
    with pytest.raises(CannotRepresent, match=message):
        OwlCase.from_document(plan)


@pytest.mark.parametrize(
    ("section", "values"),
    [
        ("solver_options", {"withSSAges": "fixed"}),  # what Owl's own export writes
        ("solver_options", {"withSSAges": "none"}),
        ("solver_options", {"withSSAges": []}),
        ("solver_options", {"withdrawalOrder": "optimal", "breakpointMethod": "loop"}),
        ("solver_options", {"withdrawalOrder": " Optimal "}),  # Owl ignores case and spaces
        ("solver_options", {"mipStrategy": "branch-and-bound"}),
        ("solver_options", {"withLTCG": "loop", "withMedicare": "none"}),
        ("solver_options", {"spendingSlack": 0, "partialBequestWeight": 0.01, "epsilon": 0}),
        ("basic_info", {"start_date": "2024-03-01"}),
    ],
)
def test_owls_own_defaults_are_accepted(section, values):
    OwlCase.from_document(_with(section, **values))


def test_a_missing_birth_date_is_refused_not_defaulted():
    plan = job_loss_at_58_owl()
    case = dict(plan.body["case"])
    case["basic_info"] = {k: v for k, v in case["basic_info"].items() if k != "date_of_birth"}
    with pytest.raises(CannotRepresent, match="date_of_birth"):
        OwlCase.from_document(plan.model_copy(update={"body": {"case": case}}))


def _with_timeseries(years=None, **columns) -> PlanDocument:
    plan = job_loss_at_58_owl()
    year = clock.today().year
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
    two_years_ago = clock.today().year - 2
    plan = _with_timeseries(
        years=[two_years_ago], **{"anticipated wages": [60_000], "Roth IRA ctrb": [7_000]}
    )
    owl_plan = OwlCase.from_document(plan).build(
        owl_engines().counterfactual.library().resolve(BASE).assumptions
    )
    assert owl_plan.omegaPast_in[0, 3] == 60_000  # the lead-in rows run from 5 years back


@pytest.mark.parametrize("offset", [-6, 92 - 58 + 1])
def test_a_year_outside_the_case_is_malformed_not_out_of_scope(offset):
    plan = _with_timeseries(years=[clock.today().year + offset], **{"anticipated wages": [1]})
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


def test_balances_are_as_of_1_january_unless_the_case_says():
    # Owl's default is the day of the run, which would change the figures daily. Owl
    # reads a null start_date as that default and refuses a blank one; the adapter gives
    # both 1 January.
    assumptions = owl_engines().counterfactual.library().resolve(BASE).assumptions
    assert OwlCase.from_document(job_loss_at_58_owl()).build(assumptions).yearFracLeft == 1
    for unset in (None, "", " "):
        case = OwlCase.from_document(_with("basic_info", start_date=unset))
        assert case.build(assumptions).yearFracLeft == 1
    june = OwlCase.from_document(_with("basic_info", start_date="07-02")).build(assumptions)
    assert 0.49 < june.yearFracLeft < 0.51


# the engine ------------------------------------------------------------------------


def test_spending_is_first_year_spending_on_a_smile_profile():
    # netSpending sets first-year spending (Owl's g_n[0]), not Owl's profile-neutral
    # basis; on a smile profile the two differ by about 8%.
    from analyst_agent.engines.owl.core import OwlCore

    plan = job_loss_at_58_owl(
        optimization_parameters={"spending_profile": "smile", "objective": "maxSpending"}
    )
    core = OwlCore(OwlCase.from_document(plan), "test")
    solved = core.solve(core.build_base())
    most = solved.objective_value
    assert solved.plan.xi_n[0] > 1.05  # a smile starts above its average
    assert most == pytest.approx(float(solved.plan.g_n[0]))
    unit = core.case.unit
    core.solve(core.build_base(), objective="maxBequest", netSpending=0.99 * most / unit)
    with pytest.raises(SolveFailed):
        core.solve(core.build_base(), objective="maxBequest", netSpending=1.02 * most / unit)


def test_a_person_excluded_from_conversions_is_not_pinned():
    plan = job_loss_at_58_owl(solver_options={"noRothConversions": "Alex"})
    engines = owl_engines()
    solution = engines.optimizer.optimize(plan, "s1")
    assert not any(solution.decisions["roth_conversion:Alex"])
    result = engines.simulator.simulate(plan, solution, TINY)
    assert 0 <= result.metrics["probability_of_success"] <= 1


def test_a_strategy_pinned_whole_holds_no_conversion_in_a_longer_life(plan):
    from analyst_agent.counterfactual import Carry, StrategyForm
    from analyst_agent.engines.owl.core import OwlCore

    core = OwlCore(OwlCase.from_document(plan), "test")
    longer = core.build(owl_engines().counterfactual.library().resolve("longer_life"))
    core.pins(core.as_it_stands(), Carry(StrategyForm.SCHEDULE))(longer)
    years = int(longer.horizons[0])
    assert years == core.horizon() + 3
    assert longer.rothXfixed_in[0, :years].all() and not longer.myRothX_in[0, :years].any()


def test_the_gap_follows_owls_stopping_rule():
    from analyst_agent.engines.owl.core import OwlCore

    gap = OwlCore.loop_gap
    assert gap({}, 1_000_000.0) == pytest.approx(1e-3)  # 0.1%
    assert gap({}, 50_000.0) == pytest.approx(100 / 50_000)  # at least $100
    assert gap({}, 0.0) == pytest.approx(100.0)  # $100 on a zero objective
    assert gap({"relTol": 0.02}, 1_000_000.0) == pytest.approx(0.02)  # Owl stops at 2%
    assert gap({"gap": 0.6}, 1_000_000.0) == pytest.approx(0.6)
    assert gap({"absTol": 5_000}, 1_000_000.0) == pytest.approx(5e-3)


def test_owls_absolute_tolerance_is_on_lifetime_spending_for_max_spending():
    # Owl's $100 is on its own objective, lifetime spending over the profile's first-year
    # factor, so on a first-year figure near $60,000 the 0.1% floor is what binds.
    from analyst_agent.engines.owl.core import OwlCore, _owl_objective

    plan = job_loss_at_58_owl(optimization_parameters={"objective": "maxSpending"})
    core = OwlCore(OwlCase.from_document(plan), "test")
    solved = core.solve(core.build_base())
    assert solved.objective_value < 100_000
    assert _owl_objective(solved.plan, "maxSpending", {}) > 20 * solved.objective_value
    oscillation = float(getattr(solved.plan, "oscillationRel", 0.0) or 0.0)
    assert solved.gap == pytest.approx(max(1e-3, oscillation))


def test_a_schedule_never_beats_a_settled_optimum(engines, plan, solution):
    # Owl's loop can settle at points about 0.4% apart under longer_life. The optimum is
    # the better of two solves, so the recommendation pinned as a schedule does not beat
    # it on this case.
    bench = workbench_for(engines, plan, TINY)
    report = regret_matrix(
        bench,
        (BASE, "longer_life"),
        recommended=strategy_from_optimize(solution),
        carry=Carry(StrategyForm.SCHEDULE),
    )
    assert (report.optimizer.values >= 0).all()
    assert not report.optimizer.flags


def _couple() -> PlanDocument:
    year = clock.today().year
    return job_loss_at_58_owl(
        basic_info={
            "names": ["Alex", "Sam"],
            "sexes": ["F", "M"],
            "date_of_birth": [f"{year - 62}-03-15", f"{year - 66}-08-01"],
            "life_expectancy": [92, 88],
            "state": "MN",
        },
        savings_assets={
            "taxable_savings_balances": [150.0, 80.0],
            "tax_deferred_savings_balances": [900.0, 600.0],
            "tax_free_savings_balances": [130.0, 60.0],
        },
        fixed_income={
            "social_security_pia_amounts": [2600, 2200],
            "social_security_ages": [67.0, 67.0],
        },
        asset_allocation={
            "interpolation_method": "linear",
            "type": "individual",
            "generic": [[[60, 40, 0, 0], [40, 60, 0, 0]], [[60, 40, 0, 0], [40, 60, 0, 0]]],
        },
        solver_options={"netSpending": 90.0, "maxRothConversion": 100.0},
    )


def test_a_strategy_that_beats_owls_optimum_is_flagged_and_becomes_the_reference():
    # On a couple, the base recommendation pinned as a schedule leads Owl's loop to a
    # point about 0.7% above its own optimum under lower_returns. Owl is not exact, so
    # that is zero regret and a flag, not RegretInvariantError.
    plan = _couple()
    engines = owl_engines()
    solution = engines.optimizer.optimize(plan, "s1")
    report = regret_matrix(
        workbench_for(engines, plan, TINY),
        (BASE, "lower_returns"),
        recommended=strategy_from_optimize(solution),
        carry=Carry(StrategyForm.SCHEDULE),
    )
    layer = report.optimizer
    assert (layer.values >= 0).all()
    assert any("'lower_returns'" in flag and "not exact" in flag for flag in layer.flags)


def test_a_loop_that_did_not_settle_is_not_an_optimum(monkeypatch, plan):
    from analyst_agent.engines.owl import core as owl_core

    real = owl_core._owl_solve

    def unsettled(owl_plan, objective, options):
        real(owl_plan, objective, options)
        owl_plan.convergenceType = "unsolvable iterate"

    monkeypatch.setattr(owl_core, "_owl_solve", unsettled)
    engines = owl_engines()
    with pytest.raises(CannotRepresent, match="did not settle"):
        engines.optimizer.optimize(plan, "s1")
    bench = workbench_for(engines, plan, TINY)
    with pytest.raises(owl_core.NotSettled):
        evaluate_fixed(bench, bench.optimizer.core.as_it_stands(), BASE)


# the single run --------------------------------------------------------------------


def test_the_optimizer_returns_the_strategy_by_person_and_year(solution):
    assert solution.objective == "maxBequest" and solution.objective_value > 0
    assert solution.first_year == clock.today().year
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
    assert Analyst(deps).manifest.planning_date == "2026-12-06"
    snapshot = deps.log.of("input_snapshot")[0]
    assert snapshot.manifest.planning_date == "2026-12-06"


def test_a_strategy_from_another_year_is_refused(engines, plan, solution):
    stale = solution.model_copy(update={"first_year": solution.first_year - 1})
    with pytest.raises(CannotRepresent, match="planning year"):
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
    # Six paths are too few for a median; the 10th percentile of spending is steadier.
    spending = next(r for r in card.simulated if r.name == "sustainable_spending")
    assert spending.damage > 0


# the planning date -------------------------------------------------------------------


def test_the_pin_reaches_every_owl_module_that_reads_the_date():
    import pathlib
    import re

    import owlplanner

    def imports_date(text: str) -> bool:
        names = re.findall(r"^from datetime import (.+)$", text, flags=re.MULTILINE)
        return any("date" in [n.strip() for n in line.split(",")] for line in names)

    root = pathlib.Path(owlplanner.__file__).parent
    readers = {
        "owlplanner." + ".".join(path.relative_to(root).with_suffix("").parts)
        for path in root.rglob("*.py")
        if imports_date(path.read_text("utf-8"))
        and path.relative_to(root).parts[0] not in ("assistant", "cli")
    }
    assert "owlplanner.plan" in readers
    assert readers <= set(clock.OWL_DATE_MODULES)
    import importlib

    for name in clock.OWL_DATE_MODULES:
        assert importlib.import_module(name).date.today() == DEFAULT_DAY, name


def test_owl_plans_start_in_the_pinned_year_not_the_real_one():
    assumptions = owl_engines().counterfactual.library().resolve(BASE).assumptions
    with clock.pinned(date(2031, 6, 1)):
        plan = job_loss_at_58_owl()
        built = OwlCase.from_document(plan).build(assumptions)
        assert int(built.year_n[0]) == 2031
        assert plan.body["case"]["basic_info"]["date_of_birth"] == ["1973-03-15"]
        assert isinstance(date(2020, 1, 1), __import__("owlplanner").plan.date)
    assert clock.current_pin() == DEFAULT_DAY
    assert int(OwlCase.from_document(job_loss_at_58_owl()).build(assumptions).year_n[0]) == 2026


def test_a_second_planning_date_in_one_process_is_refused():
    with pytest.raises(clock.PinConflict, match="2026-12-06"):
        owl_engines(Settings(planning_date="2030-01-01"))
    with pytest.raises(clock.PinConflict):
        clock.pin(None)
    owl_engines(Settings())  # the date already in place is fine
    assert owl_engines().planning_date == "2026-12-06"
