"""How the Owl engine resolves a benchmark record's spending need.

The optimized plan is the largest estate that funds the need. When Owl cannot fund it,
the plan is the one that spends the most, and both plans are judged at that level. The
replay study found the same levels (``max_spending_probe`` in its manifests), so the
figures here are checked against it, under the study's settings (`benchmark.mvp1.study`:
the 2025 tax law ending in 2032). The other tests run under the engine's own, where the
law never expires.
"""

import dataclasses
import json
from pathlib import Path

import pytest

pytest.importorskip("owlplanner")

from analyst_agent import Analyst  # noqa: E402
from analyst_agent.bootstrap import build_deps  # noqa: E402
from analyst_agent.config import Settings  # noqa: E402
from analyst_agent.counterfactual import BASE, Carry, StrategyForm  # noqa: E402
from analyst_agent.counterfactual.strategies import strategy_from_optimize  # noqa: E402
from analyst_agent.engines.owl import REPLAY_VERSION, owl_engines  # noqa: E402
from analyst_agent.logs import MemoryLog  # noqa: E402
from analyst_agent.placeholders import MarketSet  # noqa: E402
from benchmark.mvp1 import records, study  # noqa: E402
from benchmark.mvp1.convert import record_to_plan  # noqa: E402

STUDY = Path(__file__).resolve().parent.parent / "owl_replay"
TINY = MarketSet("mvp1-test", 4, 1001, "run")


def _plan(rid: str):
    return record_to_plan(records.record(rid), rid, spec=records.split_id(rid)[0]).plan


def _study_probe(rid: str) -> dict:
    """What the study's maxSpending probe found for a record Owl could not solve at the
    need."""
    for path in (
        STUDY / "broad" / "cases" / "manifest.json",
        STUDY / "married" / "cases" / "manifest.json",
    ):
        for case in json.loads(path.read_text())["cases"]:
            if case["id"] == rid and case.get("arm", "M1") == "M1":
                probe = case.get("max_spending_probe") or case.get("owl", {}).get(
                    "max_spending_probe"
                )
                if probe:
                    return probe
    raise KeyError(rid)


@pytest.fixture(scope="module")
def engines():
    return owl_engines(Settings())


@pytest.fixture
def study_engines(monkeypatch):
    """Engines of their own, solving under the replay study's settings for this test."""
    study.apply(monkeypatch)
    return owl_engines(Settings())


def test_a_funded_record_is_judged_at_its_need(engines):
    plan = _plan("BU-1_r0")
    result = engines.optimizer.optimize(plan, "s1")
    need = result.need
    stated = plan.body["case"]["solver_options"]["netSpending"] * 1000
    assert result.objective == "maxBequest" and result.objective_value > 0
    assert need.stated == pytest.approx(stated)
    assert (need.judged_at, need.short, need.fundable, need.note) == (
        need.stated,
        False,
        None,
        None,
    )


def _short(engines, rid: str):
    """A record short of its need: judged at what it can fund, by both plans."""
    plan = _plan(rid)
    result = engines.optimizer.optimize(plan, "s1")
    need = result.need
    assert need.short and result.objective == "maxSpending"
    assert need.judged_at == need.fundable == result.objective_value
    assert "cannot fund the stated need" in need.note and "infeasible" in need.note
    # The simulator judges both plans at the same level.
    assert engines.optimizer._cores.get(plan).target() == need.judged_at
    return need


@pytest.mark.parametrize("rid", ["SR-4_r0", "SR-1_r0"])
def test_a_record_short_of_its_need_is_judged_at_what_it_can_fund(engines, rid):
    _short(engines, rid)


@pytest.mark.parametrize("rid", ["SR-4_r0", "SR-1_r0"])
def test_what_a_short_record_can_fund_is_the_studys(study_engines, rid):
    need = _short(study_engines, rid)
    probe = _study_probe(rid)
    # The study's probe solved once; the engine settles (two solves, the better kept).
    assert need.fundable == pytest.approx(probe["first_year_spending_today"], rel=0.002)
    assert need.fundable / need.stated == pytest.approx(probe["share_of_need"], abs=0.002)


def test_a_need_owl_could_not_settle_at_but_can_fund_is_still_the_level_judged(study_engines):
    # Under the study's settings: its probe is the most SR-2_r0 can fund there.
    result = study_engines.optimizer.optimize(_plan("SR-2_r0"), "s1")
    need = result.need
    assert not need.short and result.objective == "maxSpending"
    assert need.judged_at == need.stated < need.fundable
    assert "could not settle" in need.note
    assert need.fundable == pytest.approx(
        _study_probe("SR-2_r0")["first_year_spending_today"], rel=0.002
    )


def test_a_shortfall_within_the_solves_precision_counts_as_funded(study_engines):
    # Under the study's settings, where SR-2_r4's need is short by less than the solve's
    # precision. Under the engine's own (the 2025 law never expiring) no benchmark record
    # is: each is funded at its need or short by more than 0.1% (2026-12-09).
    plan = _plan("SR-2_r4")
    result = study_engines.optimizer.optimize(plan, "s1")
    need = result.need
    solved = study_engines.optimizer._cores.get(plan).need().optimum
    assert result.objective == "maxSpending" and not need.short
    assert need.judged_at == need.stated
    # Short by about 0.07%, inside the solve's precision (at least 0.1%).
    assert need.stated * (1 - solved.gap) <= need.fundable < need.stated
    assert "within the solve's precision" in need.note


def _check_the_fallback_objective(engines, rid: str) -> None:
    """A plan judged with the maxSpending plan must be re-solved and re-scored the same way
    by the counterfactual tools; maxBequest at the need would fail or mean something else."""
    plan = _plan(rid)
    result = engines.optimizer.optimize(plan, "s1")
    assert result.objective == "maxSpending"
    optimizer, _ = engines.counterfactual.for_plan(plan)
    base = engines.counterfactual.library().resolve(BASE)
    resolved = optimizer.resolve_under(base)
    assert resolved.objective_value == pytest.approx(result.objective_value, rel=1e-3)
    own = optimizer.evaluate_fixed(
        strategy_from_optimize(result), base, Carry(StrategyForm.SCHEDULE)
    )
    assert own.feasible
    assert own.objective_value == pytest.approx(result.objective_value, rel=1e-3)


@pytest.mark.parametrize("rid", ["SR-4_r0", "SR-1_r0"])
def test_the_counterfactual_tools_solve_a_fallback_plan_for_the_same_objective(engines, rid):
    # Two records short of their need.
    _check_the_fallback_objective(engines, rid)


def test_a_need_owl_could_not_settle_at_keeps_the_fallback_objective(study_engines):
    # Under the study's settings, where Owl could not settle at SR-2_r0's need.
    _check_the_fallback_objective(study_engines, "SR-2_r0")


def test_the_need_reaches_the_run_log(monkeypatch):
    from analyst_agent import placeholders

    monkeypatch.setitem(placeholders.MARKET_SETS, TINY.name, TINY)
    settings = dataclasses.replace(Settings(), engines="owl", market_set=TINY.name)
    deps = build_deps(settings, log=MemoryLog())
    response = Analyst(deps).run(_plan("SR-4_r0"))
    assert response.status == "answered", response
    optimize = [r for r in deps.log.of("engine_run") if r.body["run_kind"] == "optimize"]
    body = optimize[0].body
    assert body["objective"] == "maxSpending" and body["need"]["short"] is True
    assert body["need"]["judged_at"] == pytest.approx(body["objective_value"])
    # Both plans are replayed (the fallback plan by its rule, the base by the fixed order).
    simulate = [r.body for r in deps.log.of("engine_run") if r.body["run_kind"] == "simulate"]
    assert [r["subject"] for r in simulate] == ["base", "optimized"]
    assert all(r["engine_version"].endswith(REPLAY_VERSION) for r in simulate)
