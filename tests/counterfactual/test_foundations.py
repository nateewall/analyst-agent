"""F1 to F4: scenario library, strategy forms, shock bank, run record and cache."""

import numpy as np
import pytest

from analyst_agent.counterfactual import (
    Assumption,
    Carry,
    Change,
    MarketSetSpec,
    RunRecord,
    RunStore,
    Scenario,
    ScenarioError,
    ScenarioLibrary,
    ShockBank,
    Strategy,
    StrategyForm,
    evaluate_fixed,
    plan_version,
)
from analyst_agent.counterfactual.toy import (
    ToyOptimizer,
    conversion,
    toy_bank,
    toy_library,
    toy_workbench,
)

# F1 --------------------------------------------------------------------------


def test_resolve_applies_each_kind_of_change():
    library = ScenarioLibrary(
        "v0",
        [Assumption("a", 2.0, "coefficient", "x"), Assumption("b", 10.0, None, "x")],
        [
            Scenario("s", "v0", "s", (Change("a", 5.0), Change("b", -1.0, "shift"))),
            Scenario("t", "v0", "t", (Change("b", 1.5, "scale"),)),
        ],
    )
    assert library.resolve("base").assumptions == {"a": 2.0, "b": 10.0}
    assert library.resolve("s").assumptions == {"a": 5.0, "b": 9.0}
    assert library.resolve("t").assumptions == {"a": 2.0, "b": 15.0}
    assert library.resolve("s").delta("b") == -1.0
    assert library.ids() == ("base", "s", "t")


def test_library_rejects_unknown_assumptions_and_duplicates():
    a = Assumption("a", 1.0, "coefficient", "x")
    with pytest.raises(ScenarioError):
        ScenarioLibrary("v0", [a], [Scenario("s", "v0", "s", (Change("missing", 1.0),))])
    with pytest.raises(ScenarioError):
        ScenarioLibrary("v0", [a], [Scenario("s", "v0", "s"), Scenario("s", "v0", "again")])
    with pytest.raises(ScenarioError):
        toy_library().get("not_in_the_library")


def test_cost_class_is_the_most_expensive_change():
    library = toy_library()
    assert library.cost_class("higher_later_rate") == "objective_bound_rhs"
    assert library.cost_class("lower_returns") == "coefficient"
    assert library.cost_class("resampled_history") is None


def test_draw_mode_is_an_assumption():
    library = toy_library()
    assert library.resolve("base").draw_mode == "parametric"
    assert library.resolve("resampled_history").draw_mode == "resampled"


def test_probabilities_are_all_or_nothing_and_must_sum_to_one():
    a = Assumption("a", 1.0, "coefficient", "x")
    assert toy_library().probabilities(("base", "lower_returns")) is None
    library = ScenarioLibrary(
        "v0", [a], [Scenario("s", "v0", "s", probability=0.4)], base_probability=0.6
    )
    assert library.probabilities(("base", "s")) == {"base": 0.6, "s": 0.4}
    with pytest.raises(ScenarioError):
        library.probabilities(("s",))


# F2 --------------------------------------------------------------------------


def test_carry_key_names_the_form():
    assert Carry().key == "commit_and_recourse:1"
    assert Carry(StrategyForm.COMMIT_AND_RECOURSE, 3).key == "commit_and_recourse:3"
    assert Carry(StrategyForm.SCHEDULE).key == "schedule"
    assert Carry(StrategyForm.RULE).key == Carry("rule").key == "rule"


def test_the_toy_optimizer_refuses_a_strategy_carried_as_a_rule():
    # Only a simulator carries a strategy as a rule (the Owl engine's replay). An
    # optimizer fixes decisions, so it refuses the form rather than label a run with it.
    strategy, rule = conversion(100_000.0, "x"), Carry(StrategyForm.RULE)
    with pytest.raises(ValueError, match="cannot carry a rule"):
        ToyOptimizer().evaluate_fixed(strategy, toy_library().resolve("base"), rule)
    bench = toy_workbench(10)
    with pytest.raises(ValueError, match="cannot carry a rule"):
        evaluate_fixed(bench, strategy, "base", rule)
    assert not bench.store.records  # no run is recorded under the rule form


def test_equal_decisions_share_a_fingerprint():
    assert conversion(1.0, "a").fingerprint == conversion(1.0, "b").fingerprint
    assert conversion(1.0, "a").fingerprint != conversion(2.0, "a").fingerprint


def test_the_plan_as_it_stands_never_shares_a_fingerprint():
    # An engine may apply a standing rule in every year (Owl does), so the cache and
    # the matrix rows must keep it apart from a strategy with the same decisions.
    current = Strategy("as it stands", "current", {"conversion": (0.0, 0.0)}, "base")
    other = Strategy("zero", "candidate", {"conversion": (0.0, 0.0)}, "base")
    assert current.fingerprint != other.fingerprint


# F3 --------------------------------------------------------------------------


def test_same_seed_gives_identical_draws_in_both_modes():
    a, b = toy_bank(200), toy_bank(200)
    assert np.array_equal(a.z, b.z)
    assert np.array_equal(a.indices, b.indices)
    assert not np.array_equal(a.z, toy_bank(200, seed=5).z)


def test_parametric_returns_match_their_parameters():
    bank = ShockBank(MarketSetSpec("t", 4_000, 30, 11))
    returns = bank.parametric(0.05, 0.12)
    n = returns.size
    assert returns.mean() == pytest.approx(0.05, abs=4 * 0.12 / np.sqrt(n))
    assert returns.std() == pytest.approx(0.12, rel=0.02)


def test_a_scenario_is_a_fixed_transform_of_the_same_shocks():
    bank = toy_bank(200)
    shifted = bank.parametric(0.04, 0.12) - bank.parametric(0.05, 0.12)
    assert np.allclose(shifted, -0.01)


def test_correlation_is_applied_to_the_shocks():
    bank = ShockBank(MarketSetSpec("t", 4_000, 30, 11, factors=("stocks", "bonds")))
    corr = np.array([[1.0, 0.5], [0.5, 1.0]])
    returns = bank.parametric(0.0, 1.0, corr).reshape(-1, 2)
    assert np.corrcoef(returns.T)[0, 1] == pytest.approx(0.5, abs=0.02)


def test_resampled_returns_come_from_history_in_blocks():
    bank = toy_bank(200)
    history = bank.history[:, 0]
    drawn = bank.resampled()[:, :, 0]
    assert np.isin(drawn, history).all()
    # Inside a block of three, consecutive years are consecutive rows of the history.
    rows = bank.indices
    assert np.all((rows[:, 1] - rows[:, 0]) % len(history) == 1)
    assert np.allclose(bank.resampled(shift=0.01) - bank.resampled(), 0.01)
    assert bank.resampled(scale=2.0).std() == pytest.approx(2 * bank.resampled().std())


def test_resampling_needs_a_history():
    with pytest.raises(ValueError):
        _ = ShockBank(MarketSetSpec("t", 10, 5, 1)).indices


# F4 --------------------------------------------------------------------------


def _record(result, run_id):
    return RunRecord(run_id, "solve", "e1", "p1", "base", "v0", summary={"value": result})


def test_store_reuses_a_run_and_ids_are_reproducible():
    calls = []
    store = RunStore("p1")

    def compute():
        calls.append(1)
        return 42.0

    first = store.run("solve", ("e1", "base"), compute, _record)
    again = store.run("solve", ("e1", "base"), compute, _record)
    assert first == again and len(calls) == 1
    assert (store.hits, store.misses) == (1, 1)

    other = RunStore("p1").run("solve", ("e1", "base"), compute, _record)
    assert other[1].run_id == first[1].run_id
    different_plan = RunStore("p2").run("solve", ("e1", "base"), compute, _record)
    assert different_plan[1].run_id != first[1].run_id


def test_store_writes_each_new_run_to_the_log_with_the_manifest():
    from analyst_agent import Analyst
    from analyst_agent.fixtures import demo_deps, job_loss_at_58
    from analyst_agent.logs import MemoryLog

    log = MemoryLog()
    manifest = Analyst(demo_deps()).manifest
    store = RunStore.for_plan(job_loss_at_58(), log=log, manifest=manifest, request_id="req-x")
    store.run("solve", ("e1", "base"), lambda: float("nan"), _record)
    store.run("solve", ("e1", "base"), lambda: 1.0, _record)  # cached: no second record
    (record,) = log.of("counterfactual_run")
    assert (record.request_id, record.manifest) == ("req-x", manifest)
    assert record.body["plan_id"] == "demo-job-loss-58"
    assert record.body["summary"] == {"value": None}  # NaN is not JSON
    assert store.plan_version == plan_version(job_loss_at_58())


def test_a_store_that_logs_needs_the_manifest():
    from analyst_agent.logs import MemoryLog

    with pytest.raises(ValueError, match="manifest"):
        RunStore("p1", log=MemoryLog())


def test_scenario_identity_covers_base_values_and_library_version():
    library = toy_library()
    moved = ScenarioLibrary(
        "toy-1",
        [
            Assumption(
                a.name, a.base + (0.01 if a.name == "expected_return" else 0), a.cost_class, a.owner
            )
            for a in library.assumptions
        ],
        library.scenarios,
    )
    # Same scenario ID and version string, different values: different identity.
    assert library.resolve("lower_returns").version == moved.resolve("lower_returns").version
    assert (
        library.resolve("lower_returns").values_hash != moved.resolve("lower_returns").values_hash
    )


def test_bank_fingerprint_covers_history_and_block():
    a = toy_bank(paths=50, years=5)
    b = ShockBank(a.spec, history=a.history[:-1], block=a.block)
    c = ShockBank(a.spec, history=a.history, block=a.block + 1)
    assert len({a.fingerprint, b.fingerprint, c.fingerprint}) == 3
