"""Owl as the prototype optimizer, with the replay as its simulator. Skipped unless
owlplanner is installed:

    uv sync --group owl && uv run pytest tests/test_owl.py

Owl solves each plan once; the replay runs it on the paths, so small market sets keep
this to about a minute. tests/test_replay.py checks the replay's own figures.
"""

import dataclasses
from datetime import date

import numpy as np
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
from analyst_agent.engines.owl import (  # noqa: E402
    ADAPTER_VERSION,
    REPLAY_VERSION,
    clock,
    market,
    owl_engines,
    replay,
)
from analyst_agent.engines.owl.case import OwlCase  # noqa: E402
from analyst_agent.fixtures import job_loss_at_58, job_loss_at_58_owl  # noqa: E402
from analyst_agent.logs import MemoryLog  # noqa: E402
from analyst_agent.placeholders import MARKET_SETS, METRICS, MarketSet  # noqa: E402

TINY = MarketSet("owl-test", 6, 1001, "run")
# The first 100 paths of loop-v0: enough for a figure's sign to be steady.
SMALL = MARKET_SETS["owl-mc-v0"]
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
    # The full library: the counterfactual tools are not offered longer_life (the replay
    # refuses it), but the optimizer's pins still hold for a longer plan.
    longer = core.build(market.owl_library().resolve("longer_life"))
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
    # Owl's loop can settle at points apart (about 0.4% under longer_life, which the
    # counterfactual tools no longer offer). The optimum is the better of two solves, so
    # the recommendation pinned as a schedule does not beat it on this case.
    bench = workbench_for(engines, plan, TINY)
    report = regret_matrix(
        bench,
        (BASE, "higher_inflation"),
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


class _FlatSimulator:
    """Stands in for the replay where only the optimizer layer is under test."""

    version, carry = "flat", Carry(StrategyForm.RULE)

    def simulate_under(self, strategy, scenario, bank):
        from analyst_agent.counterfactual import PathOutcomes

        return PathOutcomes(
            scenario.scenario_id, strategy.fingerprint, bank.fingerprint, scenario.draw_mode,
            {}, dict.fromkeys(METRICS, 0.0), 0.0,
        )  # fmt: skip


def test_a_strategy_that_beats_owls_optimum_is_flagged_and_becomes_the_reference():
    # On a couple, the base recommendation pinned as a schedule leads Owl's loop to an
    # estate $4,531 above its own optimum under higher_inflation. Owl is not exact, so
    # that is zero regret and a flag, not RegretInvariantError. The replay does not
    # cover this couple (savings on both spouses), so its simulated layer is a stand-in.
    plan = _couple()
    engines = owl_engines()
    solution = engines.optimizer.optimize(plan, "s1")
    bench = workbench_for(engines, plan, TINY)
    with pytest.raises(OutOfScope, match="savings held by both spouses"):
        simulate_under(bench, strategy_from_optimize(solution), BASE)
    bench.simulator = _FlatSimulator()
    report = regret_matrix(
        bench,
        (BASE, "higher_inflation"),
        recommended=strategy_from_optimize(solution),
        carry=Carry(StrategyForm.SCHEDULE),
    )
    layer = report.optimizer
    assert (layer.values >= 0).all()
    assert any("'higher_inflation'" in flag and "not exact" in flag for flag in layer.flags)
    # By about 0.6% of the optimum's estate, as the spec and OwlCore's docstring say.
    (flag,) = [flag for flag in layer.flags if "'higher_inflation'" in flag]
    margin = float(flag.split(" by ")[1].split(":")[0])
    best = float(layer.best[list(layer.columns).index("higher_inflation")])
    assert margin == pytest.approx(4_531, abs=1.0)
    assert margin / best == pytest.approx(0.006, abs=0.0005)


def test_a_couple_the_replay_does_not_cover_is_handed_off_with_a_note(monkeypatch):
    from analyst_agent import placeholders

    monkeypatch.setitem(placeholders.MARKET_SETS, TINY.name, TINY)
    settings = dataclasses.replace(Settings(), engines="owl", market_set=TINY.name)
    deps = build_deps(settings, log=MemoryLog())
    response = Analyst(deps).run(_couple())
    note = (
        "The fast simulator does not yet cover a couple with savings held by both spouses, "
        "so this plan needs an advisor's review."
    )
    assert (response.status, response.reason_code, response.note) == (
        "handed_to_advisor",
        "out_of_scope",
        note,
    )
    # Handed off at step 1, before any solve: no engine run was recorded.
    assert response.run_ids == ()
    assert deps.log.of("final_output")[0].body["detail"] == note


def test_the_command_line_prints_the_note_of_a_plan_handed_off(monkeypatch, tmp_path, capsys):
    from analyst_agent import cli

    path = tmp_path / "couple.json"
    path.write_text(_couple().model_dump_json(), "utf-8")
    for name, value in {
        "ANALYST_AGENT_ENGINES": "owl",
        "ANALYST_AGENT_MARKET_SET": SMALL.name,
        "ANALYST_AGENT_POLICY": "scripted",
        "ANALYST_AGENT_LOG": "memory",
    }.items():
        monkeypatch.setenv(name, value)
    assert cli.main(["run", str(path)]) == 1
    out = capsys.readouterr().out
    assert "status       handed_to_advisor\nreason       out_of_scope\n" in out
    assert (
        "note         The fast simulator does not yet cover a couple with savings held by "
        "both spouses, so this plan needs an advisor's review.\n"
    ) in out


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
    # Not yet defined for the replay; the empty-account shares are reported instead.
    assert result.unfunded_rate == 0.0
    kinds = {"taxable", "tax_deferred", "tax_free", "hsa", "roth_conversion", "any"}
    assert set(result.empty_account_draws) == kinds
    assert all(0 <= share <= 1 for share in result.empty_account_draws.values())
    # The base plan plans no draw, so no planned draw meets an empty account.
    base = engines.simulator.simulate(plan, None, TINY)
    assert set(base.empty_account_draws) == kinds
    assert not any(base.empty_account_draws.values())


def test_a_full_run_on_owl_is_answered(monkeypatch):
    from analyst_agent import placeholders

    monkeypatch.setitem(placeholders.MARKET_SETS, TINY.name, TINY)
    settings = dataclasses.replace(Settings(), engines="owl", market_set=TINY.name)
    deps = build_deps(settings, log=MemoryLog())
    response = Analyst(deps).run(job_loss_at_58_owl())
    assert response.status == "answered", response
    assert response.note is None
    assert response.text.startswith("The optimized plan's probability of success is")
    assert Analyst(deps).manifest.engine.startswith("owl-")
    assert Analyst(deps).manifest.planning_date == "2026-12-06"
    snapshot = deps.log.of("input_snapshot")[0]
    assert snapshot.manifest.planning_date == "2026-12-06"
    # The empty-account shares go on each simulation's engine_run record.
    runs = [r.body for r in deps.log.of("engine_run") if r.body["run_kind"] == "simulate"]
    assert [r["subject"] for r in runs] == ["base", "optimized"]
    assert not any(runs[0]["empty_account_draws"].values())
    assert set(runs[1]["empty_account_draws"]) >= {"tax_deferred", "roth_conversion", "any"}
    # So do both plans' years on the mean path (logged, not reported).
    years = [run["yearly"] for run in runs]
    assert len(years[0]) == len(years[1]) > 0
    assert years[0][0]["year"] == 2026 and years[0][0]["plan_year"] == 0
    assert not any(y["roth_conversion"] for y in years[0])
    assert any(y["roth_conversion"] > 0 for y in years[1])

    # ... and reach only the phases: the same run on a simulator that drops them compares
    # the same (with Owl's figures, an unfunded rate of zero among them). The comparison's
    # phases are built from the rows (build step 2), and since step 6 packet 2 words them,
    # so without the rows the reply opens the same but has no phase claims.
    class WithoutYears:
        def __init__(self, inner):
            self.inner, self.version = inner, inner.version

        def simulate(self, plan, solution, market_set):
            result = self.inner.simulate(plan, solution, market_set)
            return result.model_copy(update={"yearly": ()})

    engines = dataclasses.replace(deps.engines, simulator=WithoutYears(deps.engines.simulator))
    plain_deps = build_deps(settings, engines=engines, log=MemoryLog())
    plain = Analyst(plain_deps).run(job_loss_at_58_owl())
    assert plain.status == "answered"
    phase_fields = {
        "phases",
        "changes",
        "rollup",
        "links",
        "path_evidence",
        "path_traces",
        "placements",
        "tags",
        "comparison_rules",
        "undo",
    }
    assert plain.comparison.model_dump(exclude=phase_fields) == response.comparison.model_dump(
        exclude=phase_fields
    )
    assert response.comparison.phases and not plain.comparison.phases
    opening = ("headline", "need", "recommendation")
    first = [c.model_dump(exclude={"claim_id"}) for c in plain.claims.claims[:3]]
    assert [c["kind"] for c in first] == list(opening)
    assert first == [c.model_dump(exclude={"claim_id"}) for c in response.claims.claims[:3]]
    kinds = [c.kind for c in response.claims.claims]
    assert "phase" in kinds and "phase" not in {c.kind for c in plain.claims.claims}
    lead = " ".join(c["statement"] for c in first)
    assert plain.text.startswith(lead) and response.text.startswith(lead)
    stripped = [r.body for r in plain_deps.log.of("engine_run") if r.body["run_kind"] == "simulate"]
    assert [run["yearly"] for run in stripped] == [[], []]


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
    bench = workbench_for(engines, plan, SMALL)
    card = counterfactual_card(bench, "lower_returns", recommended=strategy_from_optimize(solution))
    assert card.hypothetical and card.regret >= 0
    assert card.optimizer.damage > 0  # lower returns cost bequest
    assert card.optimizer_carry == "commit_and_recourse:1"
    assert card.simulated_carry == "rule"  # the replay carries the plan's rule
    # Lower returns cost spending and success on the same 100 paths.
    for name in ("sustainable_spending", "probability_of_success"):
        assert next(r for r in card.simulated if r.name == name).damage > 0


# the replay in the engine ------------------------------------------------------------


def test_the_simulator_names_the_replay_in_its_version(plan):
    engines = owl_engines()
    owl = engines.optimizer.version
    assert owl.endswith(f"+adapter{ADAPTER_VERSION}") and ADAPTER_VERSION == "8"
    assert engines.simulator.version == f"{owl}+{REPLAY_VERSION}"
    assert replay.RULE_REVISION == "2026-12-10"
    assert REPLAY_VERSION == "replay5-v0hb0hr20261210"
    assert replay.RULE_REVISION.replace("-", "") in REPLAY_VERSION
    # It names both of the engine's rules: V0h for a strategy, B0h for the plan as it stands.
    assert replay.variant_for(None).name == "B0h" and "b0h" in REPLAY_VERSION
    assert "v0h" in REPLAY_VERSION
    # Each scenario engine carries its own seam's version, whichever seam built the core.
    engines.simulator.simulate(plan, None, TINY)
    optimizer, simulator = engines.counterfactual.for_plan(plan)
    assert (optimizer.version, simulator.version) == (owl, engines.simulator.version)


def test_the_replay_carries_only_a_strategy_this_engine_solved(engines, plan, solution):
    decisions = dict(solution.decisions)
    decisions["roth_conversion:Alex"] = tuple(0.5 * v for v in decisions["roth_conversion:Alex"])
    other = solution.model_copy(update={"decisions": decisions})
    with pytest.raises(CannotRepresent, match="only a strategy this engine solved"):
        engines.simulator.simulate(plan, other, TINY)


def test_a_rebuilt_core_recovers_the_base_optimum_and_nothing_else(plan):
    engines = owl_engines()
    solution = engines.optimizer.optimize(plan, "s1")
    first = engines.simulator.simulate(plan, solution, TINY)
    bench = workbench_for(engines, plan, TINY)
    adapted = resolve_under(bench, "lower_returns")[0].strategy
    engines.simulator._cores._cores.clear()  # as if the core dropped out of the cache
    assert engines.simulator.simulate(plan, solution, TINY) == first
    _, simulator = engines.counterfactual.for_plan(plan)
    with pytest.raises(CannotRepresent, match="only a strategy this engine solved"):
        simulator.simulate_under(adapted, bench.library.resolve("lower_returns"), bench.bank)


def test_the_plan_as_it_stands_converts_nothing_in_the_replay(engines, plan):
    _, simulator = engines.counterfactual.for_plan(plan)
    stands = simulator.core.as_it_stands()
    bank = engines.counterfactual.bank(plan, TINY)
    base = engines.counterfactual.library().resolve(BASE)
    converting = dataclasses.replace(
        stands, decisions={name: (1000.0,) * len(v) for name, v in stands.decisions.items()}
    )
    with pytest.raises(CannotRepresent, match="as it stands with Roth conversions"):
        simulator.simulate_under(converting, base, bank)
    with pytest.raises(ValueError, match="as a rule"):
        simulator.core.simulate(stands, base, bank, Carry(StrategyForm.SCHEDULE))


def test_owls_optimizer_does_not_carry_a_strategy_as_a_rule(engines, plan, solution):
    bench = workbench_for(engines, plan, TINY)
    with pytest.raises(CannotRepresent, match="rule"):
        evaluate_fixed(bench, strategy_from_optimize(solution), BASE, Carry(StrategyForm.RULE))


def test_the_counterfactual_tools_are_not_offered_a_longer_life(engines, plan, solution):
    assert "longer_life" not in engines.counterfactual.library().ids()
    assert "longer_life" in market.owl_library().ids()
    # If one arrives anyway, the replay refuses it.
    _, simulator = engines.counterfactual.for_plan(plan)
    longer = market.owl_library().resolve("longer_life")
    bank = engines.counterfactual.bank(plan, TINY)
    with pytest.raises(OutOfScope, match="changes how long the plan runs"):
        simulator.simulate_under(strategy_from_optimize(solution), longer, bank)


def test_a_strategy_is_replayed_in_the_case_of_the_scenario_simulated(engines, plan):
    # The social_security_cut optimum, simulated under the base assumptions, draws the
    # base plan's Social Security: the case comes from the scenario simulated, the
    # decisions from the strategy's own solve.
    bench = workbench_for(engines, plan, SMALL)
    core = bench.simulator.core
    strategy = resolve_under(bench, "social_security_cut")[0].strategy
    base, cut = bench.library.resolve(BASE), bench.library.resolve("social_security_cut")
    base_case, cut_case = core.case_inputs(base), core.case_inputs(cut)
    assert cut_case.zeta.sum() < base_case.zeta.sum()
    under_base, _ = simulate_under(bench, strategy, BASE)
    under_cut, _ = simulate_under(bench, strategy, "social_security_cut")
    expected = replay.simulate(
        base_case,
        core.plan_inputs(strategy),
        target=core.target(),
        rates=market.paths(base, bench.bank, base_case.N),
        tolerance=core.success_tolerance(),
    )
    assert dict(under_base.figures) == expected.figures
    success = "probability_of_success"
    assert under_base.figures[success] > under_cut.figures[success]


def test_a_strategy_solved_under_higher_inflation_funds_its_own_mean_path(engines, plan):
    bench = workbench_for(engines, plan, TINY)
    core = bench.simulator.core
    strategy = resolve_under(bench, "higher_inflation")[0].strategy
    case = core.case_inputs(bench.library.resolve("higher_inflation"))
    assert case.tau[0, 3] == pytest.approx(0.038)
    out = replay.simulate(
        case, core.plan_inputs(strategy), target=core.target(), rates=case.tau[None]
    )
    assert out.success[0] and not out.rescued[0]


def test_a_max_spending_case_is_solved_once_and_replayed():
    plan = job_loss_at_58_owl(optimization_parameters={"objective": "maxSpending"})
    engines = owl_engines()
    solution = engines.optimizer.optimize(plan, "s1")
    core = engines.optimizer._cores.get(plan)
    assert core.optimum() is core.optimum()
    assert engines.optimizer.optimize(plan, "s1") == solution
    result = engines.simulator.simulate(plan, solution, TINY)
    assert 0 <= result.metrics["probability_of_success"] <= 1


def test_the_largest_estate_is_judged_within_the_loops_precision_on_spending():
    # Near the most the demo can fund, the largest estate is a few thousand dollars, so
    # its solve's gap (Owl's $100 stopping rule on the estate) is a few percent of the
    # estate. That solve holds spending at the need, so a path may still miss the need
    # by only 0.1%. (At 99.8% of the most: at 99.9%, under the 2025 law with no end
    # date, Owl's loop does not settle and the engine falls back to the most it can spend.)
    from analyst_agent.engines.owl.core import OwlCore

    demo = OwlCore(OwlCase.from_document(job_loss_at_58_owl()), "test")
    most = demo.solve(
        demo.build_base(), objective="maxSpending", **demo._spending_options()
    ).objective_value
    near = job_loss_at_58_owl(solver_options={"netSpending": 0.998 * most / demo.case.unit})
    core = OwlCore(OwlCase.from_document(near), "test")
    need = core.need()
    assert need.objective == "maxBequest" and not need.short
    assert need.optimum.objective_value < 10_000
    assert need.optimum.gap > 0.01
    assert core.success_tolerance() == 1e-3
    # A need whose plan is the most the plan can spend keeps that solve's gap, which is
    # on spending.
    core._need = dataclasses.replace(
        need, objective="maxSpending", optimum=dataclasses.replace(need.optimum, gap=0.004)
    )
    core._target = None
    assert core.success_tolerance() == 0.004


def test_a_max_spending_case_is_judged_within_its_target_solves_gap(monkeypatch):
    from analyst_agent.engines.owl.core import OwlCore

    plan = job_loss_at_58_owl(optimization_parameters={"objective": "maxSpending"})
    core = OwlCore(OwlCase.from_document(plan), "test")
    monkeypatch.setattr(OwlCore, "loop_gap", staticmethod(lambda *args, **kwargs: 0.004))
    assert core.success_tolerance() == 0.004


# the tax law ---------------------------------------------------------------------------


def test_the_base_assumes_the_2025_tax_law_never_expires():
    # Current law: the 2025 law has no end date. The library sets Owl's own year for that,
    # mirrored rather than imported since owlplanner is an optional dependency.
    from owlplanner import tax_federal

    assert market.OBBBA_NEVER_EXPIRES == tax_federal._YEAR_FAR_FUTURE
    library = market.owl_library()
    assert library.version == market.LIBRARY_VERSION == "owl-placeholder-1"
    base = library.resolve(BASE).assumptions
    assert base["obbba_expiration_year"] == market.OBBBA_NEVER_EXPIRES
    built = OwlCase.from_document(job_loss_at_58_owl()).build(base)
    assert built.yOBBBA == tax_federal._YEAR_FAR_FUTURE
    N = int(built.N_n)
    assert int(built.year_n[N - 1]) < built.yOBBBA
    rates = tax_federal.taxParams(
        built.yobs_tax, built.i_d, built.n_d, N, np.ones(N + 1), np.full(N, np.inf), built.yOBBBA
    )[1]
    assert (rates == tax_federal.rates_OBBBA[:, None]).all()


# Alex at 68 in the planning year: the senior bonus applies until it ends after 2028.
def _retiree():
    return job_loss_at_58_owl(basic_info={"date_of_birth": ["1958-03-15"]})


def test_the_tax_rise_is_a_scenario_from_2032():
    # The rates and standard deduction from before 2018 coming back is a counterfactual,
    # from 2032; every other scenario keeps the 2025 law. The replay's tables follow each
    # scenario's build, and the senior bonus ends after 2028 in all of them.
    from owlplanner import tax_federal

    engines = owl_engines()
    for library in (market.owl_library(), engines.counterfactual.library()):
        assert "tax_cuts_expire" in library.ids()
        assert "tax_cuts_expire_early" not in library.ids()
        resolved = library.resolve("tax_cuts_expire")
        assert resolved.assumptions["obbba_expiration_year"] == market.OBBBA_SUNSET_YEAR == 2032
        assert library.cost_class("tax_cuts_expire") == "structure"
    library = engines.counterfactual.library()
    case = OwlCase.from_document(_retiree())
    switched = 0
    for scenario_id in library.ids():
        inputs = replay.case_inputs(case.build(library.resolve(scenario_id).assumptions))
        years = inputs.year0 + np.arange(inputs.N)
        before = (years < 2032) | (scenario_id != "tax_cuts_expire")
        switched += int((~before).sum())
        rates = np.where(
            before[None, :],
            tax_federal.rates_OBBBA[:, None],
            tax_federal.rates_preTCJA[:, None],
        )
        assert np.array_equal(inputs.theta, rates), scenario_id
        deduction = np.where(
            before, tax_federal.stdDeduction_OBBBA[0], tax_federal.stdDeduction_preTCJA[0]
        )
        assert np.array_equal(inputs.sigma_unit, deduction + tax_federal.extra65Deduction[0])
        assert inputs.bonus_count[years <= 2028].all()
        assert not inputs.bonus_count[years > 2028].any()
    assert switched == inputs.N - (2032 - inputs.year0)  # every year from 2032, once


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
