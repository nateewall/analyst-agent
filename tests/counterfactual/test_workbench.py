"""G1 to G3 and M1, M2 on the toy engines. Covers experiments X2 and Y1 in small."""

import numpy as np
import pytest

from analyst_agent.counterfactual import (
    NotPaired,
    Workbench,
    compare_paired,
    evaluate_fixed,
    get_sensitivities,
    resolve_under,
    simulate_under,
)
from analyst_agent.counterfactual.toy import conversion, toy_bank, toy_workbench
from analyst_agent.counterfactual.workbench import _exact_sign_test


@pytest.fixture
def bench() -> Workbench:
    return toy_workbench(paths=1_000)


def test_resolve_under_follows_the_later_rate(bench):
    amounts = {
        s: resolve_under(bench, s)[0].strategy.decisions["conversion"][0]
        for s in ("lower_later_rate", "base", "higher_later_rate")
    }
    assert amounts == {"lower_later_rate": 50_000, "base": 150_000, "higher_later_rate": 300_000}


def test_an_optimum_evaluated_in_its_own_scenario_gives_the_optimum(bench):
    # Experiment X2.
    for scenario_id in bench.library.ids():
        optimum, _ = resolve_under(bench, scenario_id)
        fixed, _ = evaluate_fixed(bench, optimum.strategy, scenario_id)
        assert fixed.objective_value == pytest.approx(optimum.objective_value)
        assert fixed.unfunded == 0.0


def test_an_unfundable_schedule_is_measured_not_failed(bench):
    fixed, record = evaluate_fixed(bench, conversion(600_000.0, "too much"), "base")
    assert fixed.feasible and fixed.unfunded == 100_000.0
    assert record.summary["unfunded"] == 100_000.0
    sim, _ = simulate_under(bench, conversion(600_000.0, "too much"), "base")
    assert sim.unfunded_rate == 1.0


def test_sensitivity_matches_a_resolve_inside_its_range(bench):
    # Experiment X3, on the toy: a bump inside the valid range is predicted exactly.
    (row,), _ = get_sensitivities(bench, "base")
    assert (row.valid_low, row.valid_high) == (0.22, 0.24)
    assert row.unique
    optimizer = bench.optimizer
    bump = 0.005
    moved = optimizer._value(optimizer._best(0.23 + bump), 0.23 + bump)
    at_base = optimizer._value(optimizer._best(0.23), 0.23)
    assert moved - at_base == pytest.approx(row.marginal_value * bump)


def test_every_run_is_recorded_once_and_reused(bench):
    strategy = resolve_under(bench, "base")[0].strategy
    first = simulate_under(bench, strategy, "lower_returns")
    again = simulate_under(bench, strategy, "lower_returns")
    assert first[1].run_id == again[1].run_id
    assert first[1].market_set == bench.bank.fingerprint
    assert [r.kind for r in bench.store.records] == ["solve", "simulate"]


def test_simulation_is_deterministic():
    a, b = toy_workbench(500), toy_workbench(500)
    strategy = conversion(150_000.0, "x")
    assert simulate_under(a, strategy, "base")[0].figures == (
        simulate_under(b, strategy, "base")[0].figures
    )


def test_pairing_is_tighter_than_independent_runs(bench):
    # Experiment Y1, in small: the paired standard error against the unpaired one.
    a, _ = simulate_under(bench, conversion(150_000.0, "a"), "base")
    b, _ = simulate_under(bench, conversion(100_000.0, "b"), "base")
    paired = compare_paired(a, b, "terminal_wealth")
    n = paired.paths
    xa, xb = a.per_path["terminal_wealth"], b.per_path["terminal_wealth"]
    unpaired = np.sqrt(xa.var(ddof=1) / n + xb.var(ddof=1) / n)
    assert paired.standard_error < 0.2 * unpaired
    assert paired.interval[0] < paired.mean_difference < paired.interval[1]


def test_flips_are_counted_for_a_boolean_measure(bench):
    a, _ = simulate_under(bench, conversion(150_000.0, "a"), "higher_later_rate")
    b, _ = simulate_under(bench, conversion(300_000.0, "b"), "higher_later_rate")
    result = compare_paired(b, a)
    sa, sb = a.per_path["success"], b.per_path["success"]
    assert result.only_a == int(np.sum(sb & ~sa))
    assert result.only_b == int(np.sum(sa & ~sb))
    assert result.mean_difference == pytest.approx(sb.mean() - sa.mean())


def test_exact_sign_test_known_values():
    assert _exact_sign_test(0, 0) == 1.0
    assert _exact_sign_test(5, 0) == pytest.approx(2 / 32)
    assert _exact_sign_test(3, 3) == 1.0


def test_runs_on_different_draws_cannot_be_paired(bench):
    strategy = conversion(150_000.0, "a")
    a, _ = simulate_under(bench, strategy, "base")
    other = Workbench(
        bench.optimizer, bench.simulator, bench.library, toy_bank(1_000, seed=9), bench.store
    )
    with pytest.raises(NotPaired):
        compare_paired(a, simulate_under(other, strategy, "base")[0])
    with pytest.raises(NotPaired):
        compare_paired(a, simulate_under(bench, strategy, "resampled_history")[0])
