"""Path outcomes, the tax trace and the mean-path estate (cashflow phases, build step 1).

The Owl engine reports, beside the seven metrics, what each simulated path did
(`SimulatedPaths`: its first short plan year, the cut it would need, whether it is funded
under each stress) and the estate on the mean path before and after heirs' tax. Behind
the tax-detail switch the simulator also keeps, never logged, each path's tax paid to
date and savings held at the start of every year (`PathTrace`). Each row says whether
its year is funded within the path tolerance. None of it may change a figure.

Skipped unless owlplanner is installed. Plans are MVP1 benchmark records solved by Owl
at the pinned planning date; about a minute, most of it Owl solving.
"""

import json
import sys
import types
from datetime import date
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("owlplanner")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from benchmark.mvp1 import records, study  # noqa: E402
from benchmark.mvp1.convert import record_to_plan  # noqa: E402

from analyst_agent import Analyst  # noqa: E402
from analyst_agent.bootstrap import build_deps  # noqa: E402
from analyst_agent.config import Settings  # noqa: E402
from analyst_agent.contracts import RunEnvelope, SimulatedPaths, SimulateResult  # noqa: E402
from analyst_agent.counterfactual import BASE, strategy_from_optimize  # noqa: E402
from analyst_agent.engines.base import PathTrace, path_trace_of  # noqa: E402
from analyst_agent.engines.owl import (  # noqa: E402
    REPLAY_CARRY,
    clock,
    market,
    owl_engines,
    replay,
)
from analyst_agent.engines.owl.replay import rule  # noqa: E402
from analyst_agent.harness.state import RunState  # noqa: E402
from analyst_agent.logs import MemoryLog  # noqa: E402
from analyst_agent.placeholders import MARKET_SETS, MarketSet  # noqa: E402

DAY = date(2026, 12, 6)
# A couple with failing paths on both plans, and a couple who ask to spend more than they
# can fund, whose base plan is short on its mean path.
FUNDED, SHORT = "IV-1_r0", "SR-1_r0"
# Enough paths for failing ones and a stress set of 20.
PATHS = MarketSet("paths-test", 80, 1001, "run")
TRACE_KEYS = ("tax_to_date", "savings")


@pytest.fixture(scope="module", autouse=True)
def _planning_date():
    assert Settings().planning_day == DAY
    with clock.pinned(DAY):
        yield


_ENGINES: dict[tuple, object] = {}
_RECORDS: dict[tuple, types.SimpleNamespace] = {}


def _engines(detail: bool = True):
    key = (detail, *study.settings_key())
    if key not in _ENGINES:
        _ENGINES[key] = owl_engines(Settings(path_tax_detail=detail))
    return _ENGINES[key]


def _record(rid: str) -> types.SimpleNamespace:
    """A record's plan, solution, core and the replay's inputs for both plans."""
    key = (rid, *study.settings_key())
    if key not in _RECORDS:
        engines = _engines()
        spec, _ = records.split_id(rid)
        document = record_to_plan(records.record(rid), rid, spec=spec).plan
        solution = engines.optimizer.optimize(document, "s1")
        core = engines.counterfactual.for_plan(document)[1].core
        strategies = {"base": core.as_it_stands(), "optimized": strategy_from_optimize(solution)}
        scenario = market.replay_library().resolve(BASE)
        case = core.case_inputs(scenario)
        r = types.SimpleNamespace(
            document=document,
            solution=solution,
            core=core,
            strategies=strategies,
            case=case,
            target=core.target(),
            tolerance=core.success_tolerance(),
            rates=market.paths(scenario, market.bank_for(PATHS, core.horizon()), case.N),
            R={},
        )
        for subject, strategy in strategies.items():
            r.R[subject] = replay.rule_inputs(case, core.plan_inputs(strategy), r.target)
        _RECORDS[key] = r
    return _RECORDS[key]


def _solution(r, subject):
    return None if subject == "base" else r.solution


SUBJECTS = [(rid, s) for rid in (FUNDED, SHORT) for s in ("base", "optimized")]


# the replay ---------------------------------------------------------------------------


@pytest.mark.parametrize("rid, subject", SUBJECTS)
def test_the_trace_changes_no_figure(rid, subject):
    r = _record(rid)
    R, variant = r.R[subject], replay.variant_for(r.core.plan_inputs(r.strategies[subject]))
    plain = rule.replay_v(R, r.rates, variant, rule.PRIMARY, detail=True)
    traced = rule.replay_v(R, r.rates, variant, rule.PRIMARY, detail=True, trace=True)
    assert not set(TRACE_KEYS) & set(plain)
    assert set(traced) - set(plain) == set(TRACE_KEYS)
    for key, value in plain.items():
        if isinstance(value, dict):
            for part, values in value.items():
                assert np.array_equal(values, traced[key][part], equal_nan=True), (key, part)
        else:
            assert np.array_equal(value, traced[key], equal_nan=True), key
    shape = (len(r.rates), r.case.N + 1)
    assert traced["tax_to_date"].shape == shape and traced["savings"].shape == shape
    assert (traced["tax_to_date"][:, 0] == 0).all()
    assert (np.diff(traced["tax_to_date"], axis=1) >= 0).all()
    # The figures and every per-path result are the same with the trace kept.
    one = rule.figures_v(R, r.rates, variant, tolerance=r.tolerance)
    other = rule.figures_v(R, r.rates, variant, tolerance=r.tolerance, trace=True)
    assert one.trace is None and other.trace is not None
    assert one.figures == other.figures
    for field in ("success", "rescued", "first_fail", "spending", "shortfall", "heirs"):
        assert np.array_equal(getattr(one, field), getattr(other, field)), field
    for stress, funded in one.stress_success.items():
        assert np.array_equal(funded, other.stress_success[stress]), stress
    assert np.array_equal(other.trace["tax_to_date"], traced["tax_to_date"])
    assert np.array_equal(other.trace["savings"], traced["savings"])


@pytest.mark.parametrize("rid, subject", SUBJECTS)
def test_on_the_mean_path_the_trace_is_the_rows(rid, subject):
    r = _record(rid)
    R, variant = r.R[subject], replay.variant_for(r.core.plan_inputs(r.strategies[subject]))
    out = rule.replay_v(R, R.tau_exp[None], variant, rule.PRIMARY, detail=True, trace=True)
    rows = r.core.yearly(r.strategies[subject])
    paid = np.concatenate([[0.0], np.cumsum([row.total_tax for row in rows])])
    for n in range(r.case.N + 1):
        # Each row's tax is rounded to the cent.
        assert out["tax_to_date"][0, n] == pytest.approx(paid[n], abs=0.01 * n + 1e-9), n
    assert out["savings"][0, 0] == pytest.approx(out["bal_n"][0, :, 0].sum(), abs=1e-6)
    for n in range(1, r.case.N + 1):
        row = rows[n - 1]
        held = row.taxable_balance + row.tax_deferred_balance + row.roth_balance + row.hsa_balance
        assert out["savings"][0, n] == pytest.approx(held, abs=0.03), n


# the engine ---------------------------------------------------------------------------


def _simulated(rid: str, subject: str, detail: bool = True) -> SimulateResult:
    r = _record(rid)
    return _engines(detail).simulator.simulate(r.document, _solution(r, subject), PATHS)


@pytest.mark.parametrize("rid, subject", SUBJECTS)
def test_path_outcomes_reproduce_the_metrics(rid, subject):
    result = _simulated(rid, subject)
    paths, metrics = result.paths, result.metrics
    assert isinstance(paths, SimulatedPaths)
    n = PATHS.paths
    assert len(paths.first_short_plan_year) == len(paths.shortfall) == n
    funded = np.array([year is None for year in paths.first_short_plan_year])
    shortfall = np.array(paths.shortfall)
    assert float(funded.mean()) == metrics["probability_of_success"]
    failing = ~funded
    assert failing.any(), "pick a record with failing paths"
    assert float(np.median(shortfall[failing])) == metrics["shortfall_severity"]
    assert (shortfall[funded] == 0).all() and (shortfall[failing] > 0).all()
    years = [y for y in paths.first_short_plan_year if y is not None]
    assert all(0 <= y < _record(rid).case.N for y in years)
    k = paths.stress_paths
    assert k == PATHS.stress_paths
    base_rate = float(funded[:k].mean())
    risk = {"healthcare": "healthcare_risk", "early": "early_retirement_risk"}
    risk["inflation"] = "inflation_risk"
    assert set(paths.stress_funded) == set(risk)
    for stress, metric in risk.items():
        stressed = np.array(paths.stress_funded[stress])
        assert len(stressed) == k
        assert base_rate - float(stressed.mean()) == metrics[metric], stress


# Records the suite already solves, beyond the two above: a single filer, a plan with
# state tax, and the record on whose mean path each decision of 2026-12-09 shows.
# IV-5_r3 is solved below for its estate.
MORE = ("IV-4_r0", "IV-5_r0", "SR-7_r5", "IV-5_r3")


@pytest.mark.parametrize(
    "rid, subject", SUBJECTS + [(rid, s) for rid in MORE for s in ("base", "optimized")]
)
def test_the_metrics_are_the_replay_tables(rid, subject):
    # The run's own market set: the seven figures are the committed replay table's
    # (rerun at this step with every figure as before), so reporting the path outcomes
    # and the estate changed none of them.
    r = _record(rid)
    result = _engines().simulator.simulate(
        r.document, _solution(r, subject), MARKET_SETS["loop-v0"]
    )
    table = json.loads((ROOT / "benchmark" / "mvp1" / "replay_table.json").read_text())
    row = next(row for row in table["rows"] if row["record_id"] == rid)
    assert result.metrics == row[subject]["metrics"]


@pytest.mark.parametrize("rid, subject", SUBJECTS)
def test_on_the_run_set_a_rescued_path_has_no_short_year(rid, subject):
    # On the run's own 1,000 paths both records have paths funded only within the
    # tolerance (none falls among the first 80, so the tests above cannot see one).
    r = _record(rid)
    loop = MARKET_SETS["loop-v0"]
    result = _engines().simulator.simulate(r.document, _solution(r, subject), loop)
    scenario = market.replay_library().resolve(BASE)
    bank = market.bank_for(loop, r.core.horizon())
    outcome = r.core.outcome(r.strategies[subject], scenario, bank, REPLAY_CARRY)
    years = result.paths.first_short_plan_year
    assert outcome.rescued.any()
    for i in range(loop.paths):
        if outcome.success[i]:
            assert years[i] is None, i
        else:
            assert years[i] == int(outcome.first_fail[i]) >= 0, i
    funded = np.array([year is None for year in years])
    assert float(funded.mean()) == result.metrics["probability_of_success"]
    shortfall = np.array(result.paths.shortfall)
    assert float(np.median(shortfall[~funded])) == result.metrics["shortfall_severity"]


# Optimized plans that end with nothing in pre-tax or HSA savings, so heirs owe no tax:
# rounding each balance and rounding their total once had put what heirs keep a cent
# above the estate on these.
NO_HEIRS_TAX = ("SR-2_r9", "IV-5_r3")


@pytest.mark.parametrize("rid, subject", SUBJECTS + [(rid, "optimized") for rid in NO_HEIRS_TAX])
def test_the_estate_on_the_mean_path(rid, subject):
    r = _record(rid)
    result = _simulated(rid, subject)
    last = result.yearly[-1]
    held = last.taxable_balance + last.tax_deferred_balance + last.roth_balance + last.hsa_balance
    assert result.estate is not None
    before, after = result.estate.before_heirs_tax, result.estate.after_heirs_tax
    # To the cent: the estate is the sum of the four balances as the row rounds them.
    assert before == round(held, 2)
    R, variant = r.R[subject], replay.variant_for(r.core.plan_inputs(r.strategies[subject]))
    mean = rule.replay_v(R, R.tau_exp[None], variant, rule.PRIMARY, detail=True)
    end, g_end = mean["bal_n"][0, :, r.case.N], float(mean["gamma"][0, r.case.N])
    heirs_tax = float(end.sum()) / g_end - float(mean["bequest_real"][0])
    # The two differ by the heirs' tax to the cent, and are equal when heirs owe none.
    assert round(before - after, 2) == round(max(heirs_tax, 0.0), 2)
    assert after <= before
    if rid in NO_HEIRS_TAX:
        assert last.tax_deferred_balance == last.hsa_balance == 0.0
        assert after == before
    # What heirs keep is the replay's own estate on the mean path, within the cents the
    # four balances' rounding can move it.
    assert abs(after - float(mean["bequest_real"][0])) <= 0.025


# A year short at the simulator's precision but within the tolerance: the optimized plan's
# last year here (one of the four that make 23 records short at precision and 19 within it).
WITHIN = ("SR-7_r5", "optimized")


@pytest.mark.parametrize("rid, subject", SUBJECTS + [WITHIN])
def test_rows_say_whether_funded_within_the_tolerance(rid, subject):
    r = _record(rid)
    rows = r.core.yearly(r.strategies[subject])
    if (rid, subject) == WITHIN:
        assert any(not row.funded and row.funded_within_tolerance for row in rows)
    for row in rows:
        assert row.funded_within_tolerance is not None
        if row.funded:
            assert row.funded_within_tolerance
        else:
            assert row.funded_within_tolerance == (
                row.spending >= row.need * (1 - r.tolerance) - 0.01
            )
    # The flag reads the tolerance it is given: at 0 it is `funded`, and a loose one
    # counts a short year as funded.
    plan = r.core.plan_inputs(r.strategies[subject])
    variant = replay.variant_for(plan)
    strict = replay.yearly_rows(r.case, r.R[subject], variant, tolerance=0.0)
    assert [row["funded_within_tolerance"] for row in strict] == [row.funded for row in rows]
    loose = replay.yearly_rows(r.case, r.R[subject], variant, tolerance=0.99)
    assert all(row["funded_within_tolerance"] for row in loose if row["spending"] > 0)
    assert all(
        row["funded_within_tolerance"] is None
        for row in replay.yearly(r.case, plan, target=r.target)
    )


def test_a_short_mean_path_has_a_short_year_in_its_rows():
    rows = _record(SHORT).core.yearly(_record(SHORT).strategies["base"])
    assert not all(row.funded_within_tolerance for row in rows)


def test_the_trace_stays_on_the_simulator():
    r = _record(FUNDED)
    simulator = _engines().simulator
    scenario = market.replay_library().resolve(BASE)
    bank = market.bank_for(PATHS, r.core.horizon())
    for subject in ("base", "optimized"):
        result = simulator.simulate(r.document, _solution(r, subject), PATHS)
        trace = simulator.path_trace(r.document, _solution(r, subject), PATHS)
        assert isinstance(trace, PathTrace)
        assert path_trace_of(simulator, r.document, _solution(r, subject), PATHS) is trace
        assert trace.tax_to_date.shape == trace.savings.shape == (PATHS.paths, r.case.N + 1)
        # The trace is the main replay's, the one the figures come from.
        kept = r.core.outcome(r.strategies[subject], scenario, bank, REPLAY_CARRY, trace=True)
        assert np.array_equal(trace.tax_to_date, kept.trace["tax_to_date"])
        assert np.array_equal(trace.savings, kept.trace["savings"])
        assert not np.array_equal(trace.tax_to_date, trace.savings)
        dumped = json.dumps(result.model_dump(mode="json"))
        assert not any(key in dumped for key in TRACE_KEYS)
        # Another market set has no trace until it is simulated.
        other = MarketSet("paths-other", 20, 2002, "run")
        assert simulator.path_trace(r.document, _solution(r, subject), other) is None
    # Each plan finds its own trace: the base plan's, read after the optimized plan ran,
    # is still the base plan's replay and not the optimized plan's.
    base = path_trace_of(simulator, r.document, None, PATHS)
    optimized = path_trace_of(simulator, r.document, r.solution, PATHS)
    kept = r.core.outcome(r.strategies["base"], scenario, bank, REPLAY_CARRY, trace=True)
    assert np.array_equal(base.tax_to_date, kept.trace["tax_to_date"])
    assert np.array_equal(base.savings, kept.trace["savings"])
    assert not np.array_equal(base.tax_to_date, optimized.tax_to_date)
    # With the switch off the outcomes are the same and no trace is kept.
    off = _engines(detail=False).simulator
    for subject in ("base", "optimized"):
        result = off.simulate(r.document, _solution(r, subject), PATHS)
        assert result == _simulated(FUNDED, subject)
        assert off.path_trace(r.document, _solution(r, subject), PATHS) is None
        assert path_trace_of(off, r.document, _solution(r, subject), PATHS) is None
    # Nothing was stored either: turned on afterwards, the reader finds no trace.
    off.path_tax_detail = True
    try:
        for subject in ("base", "optimized"):
            assert off.path_trace(r.document, _solution(r, subject), PATHS) is None
    finally:
        off.path_tax_detail = False


def _run(engines, document) -> tuple[MemoryLog, RunState]:
    """A whole run through the harness's graph, as `Analyst.run` makes it, and its state."""
    log = MemoryLog()
    deps = build_deps(
        Settings(engines="owl", weaknesses="interim", market_set="owl-mc-v0"),
        engines=engines,
        log=log,
    )
    analyst = Analyst(deps)
    envelope = RunEnvelope(
        request_id="req-paths",
        manifest=analyst.manifest,
        plan=document,
        render="advisor",
        market_set=deps.market_set,
    )
    state = RunState(**analyst.graph.invoke({"envelope": envelope}))
    assert state.response is not None and state.response.status == "answered"
    return log, state


def test_the_log_and_the_state_hold_the_outcomes_and_no_trace():
    r = _record(FUNDED)
    log, state = _run(_engines(), r.document)
    simulations = [e.body for e in log.of("engine_run") if e.body["run_kind"] == "simulate"]
    assert len(simulations) == 2
    for body in simulations:
        assert len(body["paths"]["first_short_plan_year"]) == 100
        assert set(body["estate"]) == {"before_heirs_tax", "after_heirs_tax"}
    # No engine record or simulation result holds either array. ("savings" is also a
    # word the weakness library logs for its own figure, so it is looked for only there.)
    engine = [e.body for e in log.of("engine_run")]
    results = [run.simulate.model_dump(mode="json") for run in state.runs.values() if run.simulate]
    assert len(results) == 2
    for body in engine + results:
        assert not set(TRACE_KEYS) & _keys(body)
    everything = json.dumps([e.body for e in log.records], default=str)
    assert '"tax_to_date"' not in everything and '"tax_to_date"' not in state.model_dump_json()


def _keys(value) -> set[str]:
    """Every key in a JSON value, at any depth."""
    if isinstance(value, dict):
        return set(value).union(*(_keys(v) for v in value.values()))
    if isinstance(value, list):
        return set().union(*(_keys(v) for v in value))
    return set()
