"""The undo replays behind each phase's most impactful change (cashflow phases, build
step 5b): `engines.base.UndoReplays`, Owl's reader (`engines.owl.undo`) and the switch.

The optimized plan is replayed on its average-return path with one change, its Roth
conversions or its withdrawal mix, taken out of a phase's years and every other year
left to its rules. The replay must reproduce the published estate with nothing taken
out, must change the rule inputs in those years only, and must leave `simulate` and its
caches as they were.

The first tests need no engine. The rest are skipped unless owlplanner is installed and
run MVP1 benchmark records at the pinned planning date, about a minute.
"""

import dataclasses
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from analyst_agent import Analyst
from analyst_agent.bootstrap import build_deps
from analyst_agent.config import Settings
from analyst_agent.engines.base import ENGINE_CONTRACT_VERSION, Engines, undo_replays_of
from analyst_agent.engines.stub import stub_engines
from analyst_agent.fixtures import job_loss_at_58
from analyst_agent.harness import run as harness
from analyst_agent.logs import MemoryLog
from analyst_agent.phases import effects, rules
from analyst_agent.placeholders import MARKET_SETS

ROOT = Path(__file__).resolve().parent.parent
DAY = date(2026, 12, 6)
LOOP = MARKET_SETS["loop-v0"]


# the seam --------------------------------------------------------------------------------


def test_the_engine_contract_is_0_6_0():
    assert ENGINE_CONTRACT_VERSION == "0.6.0"


def test_a_simulator_without_a_reader_has_no_undo_replays():
    engines = stub_engines()
    plan = job_loss_at_58()
    solution = engines.optimizer.optimize(plan, "s1")
    assert not hasattr(engines.simulator, "undo_reader")
    assert undo_replays_of(engines.simulator, plan, solution, LOOP) is None


def test_a_comparison_without_a_reader_says_missing_and_has_no_label():
    from test_phases import _RowsEngine

    class Converting(_RowsEngine):
        def simulate(self, plan_doc, solution, market_set):
            result = super().simulate(plan_doc, solution, market_set)
            if solution is None:
                return result
            rows = [
                r.model_copy(update={"roth_conversion": 40_000.0}) if r.plan_year < 2 else r
                for r in result.yearly
            ]
            return result.model_copy(update={"yearly": tuple(rows)})

    engine = Converting()
    log = MemoryLog()
    deps = build_deps(Settings(), engines=Engines(optimizer=engine, simulator=engine), log=log)
    comparison = Analyst(deps).run(job_loss_at_58()).comparison
    assert any(effects.tested(c) for c in comparison.changes)
    assert comparison.undo == "missing"
    assert not [k for k in comparison.links if k.link_id == effects.LINK_ID]
    assert log.of("comparison")[0].body["undo"] == "missing"


def test_a_simulator_with_the_switch_off_says_off_and_is_never_asked():
    asked = []

    class Off:
        undo_replays = False

        def undo_reader(self, *args):
            asked.append(args)

    out = harness._undo(Off(), None, None, None, None, None)
    assert out == ((), "off") and asked == []


def test_the_switch_is_on_unless_turned_off():
    assert Settings().undo_replays is True
    assert Settings.from_env({}).undo_replays is True
    for text, value in (("off", False), ("0", False), ("FALSE", False), ("on", True), ("1", True)):
        assert Settings.from_env({"ANALYST_AGENT_UNDO_REPLAYS": text}).undo_replays is value
    with pytest.raises(ValueError):
        Settings.from_env({"ANALYST_AGENT_UNDO_REPLAYS": "sometimes"})


# Owl -------------------------------------------------------------------------------------

# A plan judged at its need, and a plan judged at the most it can spend.
NEED_PLAN, SPENDING_PLAN = "IV-1_r0", "SR-5_r10"
_CACHE: dict[str, SimpleNamespace] = {}


@pytest.fixture(scope="module")
def owl():
    pytest.importorskip("owlplanner")
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from analyst_agent.engines.owl import clock, owl_engines

    assert Settings().planning_day == DAY
    with clock.pinned(DAY):
        yield SimpleNamespace(engines=owl_engines(Settings()), owl_engines=owl_engines)


def _record(owl, rid: str) -> SimpleNamespace:
    """A record's plan, solution, simulation and undo replays."""
    if rid not in _CACHE:
        from benchmark.mvp1 import records
        from benchmark.mvp1.convert import record_to_plan

        spec, _ = records.split_id(rid)
        plan = record_to_plan(records.record(rid), rid, spec=spec).plan
        solution = owl.engines.optimizer.optimize(plan, "s1")
        sim = owl.engines.simulator.simulate(plan, solution, LOOP)
        handle = undo_replays_of(owl.engines.simulator, plan, solution, LOOP)
        _CACHE[rid] = SimpleNamespace(plan=plan, solution=solution, sim=sim, handle=handle)
    return _CACHE[rid]


def test_the_owl_reader_is_switched_off_by_settings(owl):
    r = _record(owl, NEED_PLAN)
    off = owl.owl_engines(Settings(undo_replays=False)).simulator
    assert off.undo_replays is False
    assert off.undo_reader(r.plan, r.solution, LOOP) is None


@pytest.mark.parametrize("rid", [NEED_PLAN, SPENDING_PLAN])
def test_nothing_taken_out_reproduces_the_published_estate_to_the_cent(owl, rid):
    r = _record(owl, rid)
    h = r.handle
    assert h.version == "undo-1"
    assert h.goal == ("estate" if rid == NEED_PLAN else "spending")
    assert abs(h.mean_estate(None) - r.sim.estate.after_heirs_tax) <= rules.CENT
    assert h.mean_funds_at(None)
    if h.goal == "estate":
        assert abs(h.mean_goal(None) - r.sim.estate.after_heirs_tax) <= rules.CENT


@pytest.mark.parametrize("change", ["conversions", "withdrawals"])
def test_a_change_is_taken_out_of_its_years_only(owl, change):
    h = _record(owl, NEED_PLAN).handle
    own = h.params(None)
    before = {f.name: np.copy(getattr(own, f.name)) for f in dataclasses.fields(own)}
    a, n = 7, 6
    undone = h.params((a, n, change))
    for f in dataclasses.fields(own):
        new, old = getattr(undone, f.name), getattr(own, f.name)
        if f.name == {"conversions": "fx", "withdrawals": "fw"}[change]:
            continue
        assert np.array_equal(np.asarray(new), np.asarray(old)), f.name
    if change == "conversions":
        assert np.all(undone.fx[a : a + n] == 0.0)
        assert np.array_equal(
            np.delete(undone.fx, range(a, a + n)), np.delete(own.fx, range(a, a + n))
        )
    else:
        assert np.all(undone.fw[:3, a : a + n] == 0.0)
        # The HSA's planned share stays.
        assert np.array_equal(undone.fw[3], own.fw[3])
        keep = [y for y in range(own.fw.shape[1]) if not a <= y < a + n]
        assert np.array_equal(undone.fw[:, keep], own.fw[:, keep])
    # The core's own inputs are never edited.
    for f in dataclasses.fields(own):
        assert np.array_equal(np.asarray(getattr(own, f.name)), np.asarray(before[f.name]))


def test_years_outside_the_plan_and_unknown_changes_are_refused(owl):
    h = _record(owl, NEED_PLAN).handle
    with pytest.raises(ValueError):
        h.params((30, 40, "conversions"))
    with pytest.raises(ValueError):
        h.params((0, 3, "spending"))


def test_the_conversions_before_social_security_are_worth_the_spec_figure(owl):
    """cashflow-phases.md: IV-1_r0's conversions before Social Security are worth
    $232,163 by the rule; its withdrawal mix there, $3,398."""
    h = _record(owl, NEED_PLAN).handle
    goal = h.mean_goal(None)
    assert rules.show_dollars(goal - h.mean_goal((0, 7, "conversions"))) == "$232,163"
    assert rules.show_dollars(goal - h.mean_goal((0, 7, "withdrawals"))) == "$3,398"


def test_without_the_withdrawal_mix_the_span_is_drawn_in_the_fallback_order(owl):
    """With the mix taken out of IV-1_r0's years before Social Security, the taxable
    account, first in the fallback order, carries more of the span and the Roth account,
    after pre-tax, no more."""
    h = _record(owl, NEED_PLAN).handle
    own, undone = h.span_draws(None, 0, 7), h.span_draws((0, 7, "withdrawals"), 0, 7)
    assert undone["taxable"] >= own["taxable"] - rules.CENT
    assert undone["roth"] <= own["roth"] + rules.CENT
    # The conversions' own years are untouched by a withdrawal undo elsewhere.
    later = h.later_dollars((0, 7, "withdrawals"), 7)
    assert set(later) == {"conversions", "taxable", "pretax", "roth", "hsa"}


def test_without_the_mix_a_later_account_is_drawn_only_once_taxable_is_spent(owl):
    """Year by year in the span: while the taxable account, first in the fallback order
    after the RMD, still holds money at the year's end, neither pre-tax nor Roth
    accounts are drawn."""
    h = _record(owl, NEED_PLAN).handle
    out = h._run((0, 7, "withdrawals"))
    w, held = out["w_n"][0], out["bal_n"][0]
    checked = 0
    for year in range(7):
        if held[0, year + 1] > 1_000.0:
            assert w[1, year] <= 1.0 and w[2, year] <= 1.0, year
            checked += 1
    assert checked  # the taxable account lasts into the span on this plan


@pytest.mark.parametrize("change", ["conversions", "withdrawals"])
def test_the_replay_before_the_span_is_the_plans_own_to_the_cent(owl, change):
    """Taking a change out of a mid-plan span leaves every year before it as the plan
    replays it: the conversions, the withdrawals and the balances entering the span."""
    h = _record(owl, NEED_PLAN).handle
    a, n = 7, 6
    own, undone = h._run(None), h._run((a, n, change))
    for key in ("x_n", "w_n"):
        assert np.allclose(undone[key][0][..., :a], own[key][0][..., :a], rtol=0.0, atol=0.01), key
    assert np.allclose(
        undone["bal_n"][0][:, : a + 1], own["bal_n"][0][:, : a + 1], rtol=0.0, atol=0.01
    )
    if change == "conversions":
        assert np.all(undone["x_n"][0][a : a + n] <= 0.01)
        assert np.any(own["x_n"][0][a : a + n] > 1_000.0)


def test_without_the_mix_the_rmd_comes_first_then_taxable_pre_tax_and_roth(owl):
    """In IV-1_r0's RMD years, with the withdrawal mix taken out: pre-tax gives at least
    the year's RMD; it gives more only once the taxable account is spent, and Roth gives
    anything only once taxable and pre-tax are both spent."""
    h = _record(owl, NEED_PLAN).handle
    rho = h.params(None).P.rho
    seen = {"rmd": 0, "pretax_beyond": 0, "roth": 0}
    for a, n in ((13, 11), (24, 10)):
        out = h._run((a, n, "withdrawals"))
        w, held = out["w_n"][0], out["bal_n"][0]
        for year in range(a, a + n):
            rmd = min(rho[year] * held[1, year], held[1, year])
            assert w[1, year] >= rmd - 1.0, year
            seen["rmd"] += rmd > 1.0
            if w[1, year] > rmd + 1.0:
                assert held[0, year + 1] <= 1_000.0, year
                seen["pretax_beyond"] += 1
            if w[2, year] > 1.0:
                assert held[0, year + 1] <= 1_000.0 and held[1, year + 1] <= 1_000.0, year
                seen["roth"] += 1
    # Each step of the order is reached on this plan.
    assert all(seen.values()), seen


def test_the_spending_goal_is_the_most_the_average_path_funds(owl):
    """On SR-5_r10, with nothing taken out and with the mix taken out before Social
    Security: the average-return path funds the goal the search returns and fails one
    bisection step above it, a step under a dollar."""
    from analyst_agent.engines.owl import replay

    h = _record(owl, SPENDING_PLAN).handle
    step = 2.0 * h._target / 2**replay.PRIMARY.bisect
    assert step < 1.0
    for undo in (None, (0, 5, "withdrawals")):
        goal = h.mean_goal(undo)
        assert h.mean_funds_at(undo, goal)
        assert not h.mean_funds_at(undo, goal + 1.01 * step)


def test_without_the_mix_the_fallback_order_can_draw_more_from_the_hsa(owl):
    """BU-1_r1's early RMD years: with the mix taken out, the HSA's planned share stays,
    and the fallback order draws more from the HSA than the plan does: the span's HSA
    dollars may move, which the link logs."""
    h = _record(owl, "BU-1_r1").handle
    undo = (6, 13, "withdrawals")
    assert np.array_equal(h.params(undo).fw[3], h.params(None).fw[3])
    own, undone = h.span_draws(None, 6, 13), h.span_draws(undo, 6, 13)
    assert undone["hsa"] - own["hsa"] > rules.EFFECT_FLOOR


def test_two_handles_give_the_same_figures(owl):
    r = _record(owl, SPENDING_PLAN)
    again = undo_replays_of(owl.engines.simulator, r.plan, r.solution, LOOP)
    for undo in ((0, 5, "withdrawals"), (5, 2, "withdrawals")):
        assert again.mean_goal(undo) == r.handle.mean_goal(undo)
        assert again.span_draws(undo, 0, 5) == r.handle.span_draws(undo, 0, 5)


def test_taking_the_early_conversions_out_removes_the_later_ones(owl):
    """The spec's example: with no conversions before Social Security, IV-1_r0's later
    conversions are all gone (the pre-tax account's larger withdrawals fill the income
    the plan targets)."""
    r = _record(owl, NEED_PLAN)
    own = r.handle.later_dollars(None, 7)["conversions"]
    undone = r.handle.later_dollars((0, 7, "conversions"), 7)["conversions"]
    assert rules.show_dollars(own) == "$217,228"
    assert undone <= rules.CENT


def test_the_quicker_spending_test_agrees_with_the_full_search(owl):
    """On SR-5_r10, before Social Security the mix adds $516 a year and the conversions
    $180; in the other phases every change is within the floor (cashflow-phases.md). The
    quicker test finds the same, and a full search confirms each change it calls
    within the floor."""
    r = _record(owl, SPENDING_PLAN)
    h = r.handle
    goal = h.mean_goal(None)
    first = effects._spending_effect(h, (0, 5, "withdrawals"), goal)
    assert rules.show_dollars(first) == "$516"
    assert effects._spending_effect(h, (0, 5, "conversions"), goal) is None
    assert abs(goal - h.mean_goal((0, 5, "conversions")) - 179.90) < 1.0
    for a, n, change in ((5, 2, "withdrawals"), (7, 6, "conversions")):
        assert effects._spending_effect(h, (a, n, change), goal) is None
        assert abs(goal - h.mean_goal((a, n, change))) <= rules.EFFECT_FLOOR


def test_the_replays_leave_simulate_as_it_was(owl):
    r = _record(owl, NEED_PLAN)
    for undo in ((0, 7, "conversions"), (0, 7, "withdrawals"), (7, 6, "conversions")):
        r.handle.mean_goal(undo)
        r.handle.mean_estate(undo)
    fresh = owl.owl_engines(Settings())
    solution = fresh.optimizer.optimize(r.plan, "s1")
    assert fresh.simulator.simulate(r.plan, solution, LOOP) == owl.engines.simulator.simulate(
        r.plan, r.solution, LOOP
    )


def test_a_run_says_its_reader_and_links_each_tested_phase(owl):
    from benchmark.mvp1 import records
    from benchmark.mvp1.convert import record_to_plan

    spec, _ = records.split_id(NEED_PLAN)
    plan = record_to_plan(records.record(NEED_PLAN), NEED_PLAN, spec=spec).plan
    settings = Settings(
        engines="owl", weaknesses="interim", policy="scripted", market_set="loop-v0"
    )
    log = MemoryLog()
    comparison = Analyst(build_deps(settings, engines=owl.engines, log=log)).run(plan).comparison
    assert comparison.undo == "undo-1"
    linked = [k for k in comparison.links if k.link_id == effects.LINK_ID]
    assert [k.phase_id for k in linked] == [
        p.phase_id
        for p, c in zip(comparison.phases, comparison.changes, strict=True)
        if effects.tested(c)
    ]
    assert all(k.grade == "replay" for k in linked)
    logged = log.of("comparison")[0].body
    assert logged["undo"] == "undo-1"
    assert sum(k["link_id"] == effects.LINK_ID for k in logged["links"]) == len(linked)
    # No term is an undone plan's balance or its estate before heirs' tax.
    for k in linked:
        assert not [t for t in k.terms if "before" in t or "balance" in t or "estate" in t]


# label_table's held dollars --------------------------------------------------------------


@pytest.mark.parametrize("rid", [NEED_PLAN, SPENDING_PLAN])
def test_later_years_held_at_the_plans_own_dollars_change_nothing_taken_out(owl, rid):
    """label_table's robustness replay: holding every year from some year at the
    optimized plan's own dollars, with nothing taken out, gives back the plan's own goal;
    and the replay's yearly step is restored after."""
    from benchmark.mvp1.label_table import Replays

    from analyst_agent.engines.owl.replay import rule

    year = rule.Year
    replays = Replays(_record(owl, rid).handle)
    for first in (0, 7, 40):
        assert abs(replays.held_effect(None, first)) <= 1.0, first
    assert rule.Year is year


def test_the_spec_figure_held_at_the_plans_dollars(owl):
    """cashflow-phases.md: held at the optimized plan's dollars in later years, IV-1_r0's
    conversions before Social Security are worth $198,410."""
    from benchmark.mvp1.label_table import Replays

    replays = Replays(_record(owl, NEED_PLAN).handle)
    assert rules.show_dollars(replays.held_effect((0, 7, "conversions"), 7)) == "$198,410"
