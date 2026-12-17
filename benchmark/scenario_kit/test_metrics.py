"""Checks for per-record metrics, summaries and level checks. Run with:
python3 -m pytest benchmark/scenario_kit -q
"""

import pytest

from benchmark.mccheck_lite.test_shortfall import BASE, SHORT
from benchmark.scenario_kit.engine import Evaluation
from benchmark.scenario_kit.engines.mccheck_lite import make_engine
from benchmark.scenario_kit.metrics import (
    METRICS,
    check_levels,
    net_to_heir,
    record_metrics,
    summarize,
)


class ConstantEngine:
    name = "constant"
    version = "0"
    fields_read = frozenset()

    def success_probability(self, record):
        return 0.6


def evaluation(depletion_year=None, **balances):
    end = dict(pre=0.0, roth=0.0, taxable=0.0, hsa=0.0, inherited=0.0) | balances
    return Evaluation(
        rows=[],
        shortfall=0.0 if depletion_year is None else 5000.0,
        depletion_year=depletion_year,
        end_balances=end,
        engine="constant 0",
    )


def test_net_to_heir_taxes_pre_tax_inherited_and_hsa_money():
    ev = evaluation(pre=100000, roth=50000, taxable=30000, hsa=10000, inherited=20000)
    # 30,000 + 50,000 untaxed; 130,000 taxed at 24%
    assert net_to_heir(ev) == pytest.approx(30000 + 50000 + 0.76 * 130000)
    assert net_to_heir(ev, heir_rate=0.0) == pytest.approx(210000)
    assert net_to_heir(ev, heir_rate=0.5) == pytest.approx(80000 + 65000)


def test_net_to_heir_is_floored_at_zero():
    assert net_to_heir(evaluation(pre=100000), heir_rate=1.5) == 0.0
    assert net_to_heir(evaluation()) == 0.0


def test_record_metrics_on_a_hand_built_evaluation():
    rec = {**BASE, "birth_year": 1980, "salary": 120000}
    ev = evaluation(depletion_year=2061, pre=100000, roth=50000, taxable=30000, hsa=10000)
    m = record_metrics(rec, ev, ConstantEngine(), heir_rate=0.3)
    heir = 30000 + 50000 + 0.7 * 110000
    assert m == {
        "median_shortfall": True,
        "shortfall_amount": 5000.0,
        "depletion_age": 81,
        "success_probability": 0.6,
        "net_to_heir": pytest.approx(heir),
        "net_to_heir_x_salary": pytest.approx(heir / 120000),
    }
    assert tuple(m) == METRICS
    lasts = record_metrics({**rec, "salary": 0}, evaluation(), ConstantEngine())
    assert lasts["median_shortfall"] is False and lasts["depletion_age"] is None
    assert lasts["net_to_heir_x_salary"] is None  # no salary to scale by


def test_record_metrics_through_the_default_engine():
    engine = make_engine()
    short = record_metrics(SHORT, engine.evaluate(SHORT), engine)
    assert short["median_shortfall"] and short["shortfall_amount"] > 0
    assert short["depletion_age"] == engine.evaluate(SHORT).depletion_year - SHORT["birth_year"]
    assert short["success_probability"] == engine.success_probability(SHORT)
    lasts = record_metrics(BASE, engine.evaluate(BASE), engine)
    assert not lasts["median_shortfall"] and lasts["net_to_heir"] > short["net_to_heir"]


def test_summarize_rates_and_percentiles():
    rows = [
        {"median_shortfall": i < 3, "depletion_age": 80 + i if i < 3 else None, "net_to_heir": i}
        for i in range(11)
    ]
    s = summarize(rows)
    assert s["median_shortfall"] == {"rate": pytest.approx(3 / 11)}
    assert s["net_to_heir"] == {"p10": 1.0, "p50": 5.0, "p90": 9.0}
    assert s["depletion_age"] == pytest.approx({"p10": 80.2, "p50": 81.0, "p90": 81.8})
    assert list(s) == ["median_shortfall", "depletion_age", "net_to_heir"]
    empty = summarize([{"median_shortfall": False, "depletion_age": None}])
    assert empty == {
        "median_shortfall": {"rate": 0.0},
        "depletion_age": {"p10": None, "p50": None, "p90": None},
    }
    assert summarize([]) == {}


def test_check_levels():
    summary = {
        "median_shortfall": {"rate": 0.85},
        "net_to_heir_x_salary": {"p10": 0.2, "p50": 1.5, "p90": 4.0},
        "depletion_age": {"p10": None, "p50": None, "p90": None},
    }
    levels = [
        {"metric": "median_shortfall", "stat": "rate", "min": 0.8},
        {"metric": "net_to_heir_x_salary", "stat": "p50", "min": 1.0, "max": 1.4},
        {"metric": "net_to_heir_x_salary", "stat": "p90", "max": 4.0},
        {"metric": "depletion_age", "stat": "p50", "min": 60},
        {"metric": "success_probability", "stat": "p50", "max": 0.5},
    ]
    out = check_levels(summary, levels)
    assert [r["ok"] for r in out] == [True, False, True, False, False]
    assert out[0] == dict(
        metric="median_shortfall", stat="rate", value=0.85, min=0.8, max=None, ok=True
    )
    assert out[1]["value"] == 1.5 and out[1]["max"] == 1.4
    assert out[4]["value"] is None  # metric missing from the summary


def test_check_levels_rejects_unknown_names():
    with pytest.raises(ValueError, match="unknown stat"):
        check_levels({}, [{"metric": "net_to_heir", "stat": "mean"}])
    with pytest.raises(ValueError, match="unknown metric"):
        check_levels({}, [{"metric": "wealth", "stat": "p50"}])
