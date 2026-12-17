"""Checks for helper discovery (``feeders``): it draws as the light checker's sampler does,
ranks drawn helpers by Spearman correlation, traces constraints that reject every draw, and is
deterministic and cached. Run with: python3 -m pytest benchmark/scenario_kit/test_feeders.py -q
"""

import math

import pytest
import yaml

from benchmark.mccheck_lite import sampler
from benchmark.scenario_kit import catalog, cells, feeders
from benchmark.scenario_kit import definition as D

SHORTFALL = D.SKILL_DIR / "references" / "shortfall.md"


@pytest.fixture(scope="module")
def lb(tmp_path_factory):
    """The unpacked LB WS P1: _bal is the key-dial helper (balance_ratio(), line 0.75)."""
    out = tmp_path_factory.mktemp("work")
    catalog.unpack(SHORTFALL, out)
    return yaml.safe_load((out / "LB/WS_P1.yaml").read_text())


def healthy(params):
    """LB WS P1 with _bal on its healthy side: its cause constraint rejects every draw."""
    out = {**params, "helpers": {**params["helpers"], "_bal": {"uniform": [0.85, 0.95]}}}
    return out


def test_drawn_lists_numeric_draws_and_fields_only_when_asked(lb):
    got = feeders.drawn(lb)
    assert got["_bal"] == {"kind": "uniform", "lo": 0.05, "hi": 0.45, "integer": False}
    assert got["_age"] == {"kind": "uniform_int", "lo": 35.0, "hi": 50.0, "integer": True}
    assert got["_hsa_on"] == {"kind": "choice", "lo": 0.0, "hi": 1.0, "integer": True}
    assert "_aime" not in got  # an expression helper is not drawn
    assert "salary" not in got
    with_fields = feeders.drawn(lb, fields=True)
    assert with_fields["salary"]["kind"] == "uniform" and with_fields["salary"]["hi"] == 150000
    assert "state" not in with_fields  # a choice of names is not numeric
    assert with_fields["target_asset_mix"]["integer"] is True


def test_draws_are_the_samplers_draws_before_its_constraint_check(lb):
    seed = 3
    unconstrained = feeders.draws(lb, 200, seed)
    kept = [(v, h) for v, h, s in unconstrained if not sampler.check_constraints(lb, v, h, s)]
    assert 0 < len(kept) < 200
    records, _attempts, _failures = sampler.sample(lb, len(kept), seed)
    assert records == kept


def test_the_key_dial_helper_ranks_first(lb):
    ranked = feeders.feeders(lb, "balance_ratio()")
    assert ranked[0] == {"helper": "_bal", "rho": 1.0, "lo": 0.05, "hi": 0.45, "kind": "uniform"}
    assert all(abs(f["rho"]) < 0.5 for f in ranked[1:])
    assert [abs(f["rho"]) for f in ranked] == sorted((abs(f["rho"]) for f in ranked), reverse=True)
    assert set(f["helper"] for f in ranked) == set(feeders.drawn(lb))
    assert "salary" in {f["helper"] for f in feeders.feeders(lb, "balance_ratio()", fields=True)}


@pytest.mark.parametrize("cell", cells.CELLS)
def test_a_computed_dial_ranks_with_the_drawn_helpers(cell):
    """The cell templates' _dial_claim_age is an expression (66-70 after the first retired
    age) that ss_age reads: it is no drawn helper, but as a computed dial it is ranked, spans
    the range its draws do and is the key helper of ss_age (rho 1). Other expression helpers
    stay out, and a drawn override of the dial is a drawn helper again."""
    template = cells.load_template(cell)
    assert "_dial_claim_age" not in feeders.drawn(template)
    dial = {"kind": "expr", "lo": 66.0, "hi": 68.9, "integer": False}
    assert feeders.computed_dials(template) == {"_dial_claim_age": dial}
    top = feeders.key_helper(template, "ss_age")
    assert top == {"helper": "_dial_claim_age", "rho": 1.0, "lo": 66.0, "hi": 68.9, "kind": "expr"}
    names = {f["helper"] for f in feeders.feeders(template, "ss_age")}
    assert names == set(feeders.drawn(template)) | {"_dial_claim_age"}
    moved = {**template, "helpers": {**template["helpers"]}}
    moved["helpers"]["_dial_claim_age"] = {"uniform": [62.0, 63.9]}
    assert feeders.computed_dials(moved) == {}
    assert feeders.drawn(moved)["_dial_claim_age"]["kind"] == "uniform"
    assert feeders.key_helper(moved, "ss_age")["helper"] == "_dial_claim_age"


def test_a_constraint_that_rejects_every_draw_can_still_be_traced(lb):
    params = healthy(lb)
    assert sampler.sample(params, 5, 1, max_attempts=300)[0] == []  # nothing is accepted
    # as a condition it is 0 on every draw; its numeric side still has a feeder
    assert set(feeders.series(params, "balance_ratio() <= 0.45")) == {0.0}
    top = feeders.feeders(params, "balance_ratio() - 0.45")[0]
    assert top["helper"] == "_bal" and top["rho"] == 1.0 and (top["lo"], top["hi"]) == (0.85, 0.95)


def test_feeders_is_deterministic_cached_and_returns_copies(lb):
    first = feeders.feeders(lb, "balance_ratio()", n=100, seed=7)
    first[0]["helper"] = "changed"
    again = feeders.feeders(lb, "balance_ratio()", n=100, seed=7)
    assert again[0]["helper"] == "_bal"
    for cache in (feeders._DRAWS, feeders._SERIES, feeders._FEEDERS):
        cache.clear()
    assert feeders.feeders(lb, "balance_ratio()", n=100, seed=7) == again
    assert feeders.draws(lb, 50, 2) is feeders.draws(lb, 50, 2)
    assert feeders.feeders(lb, "balance_ratio()", n=100, seed=8) != []


def test_value_counts_a_condition_as_one_or_zero(lb):
    values, hvals, screen = feeders.draws(lb, 10, 1)[0]
    assert feeders.value("salary > 0", values, hvals, screen) == 1.0
    assert feeders.value("salary < 0", values, hvals, screen) == 0.0
    assert feeders.value("_age", values, hvals, screen) == float(hvals["_age"])
    assert feeders.value("no_such_name + 1", values, hvals, screen) is None
    assert feeders.value("state", values, hvals, screen) is None  # not a number


def test_spearman_handles_ties_monotone_curves_and_no_variation():
    xs = [0.1, 0.4, 0.2, 0.9, 0.5]
    assert feeders.spearman(xs, [math.exp(x) for x in xs]) == pytest.approx(1.0)
    assert feeders.spearman(xs, [-x for x in xs]) == pytest.approx(-1.0)
    assert feeders.spearman([1, 2, 2, 3], [1, 2, 2, 3]) == pytest.approx(1.0)
    assert feeders.spearman([1, 1, 1, 1], [1, 2, 3, 4]) == 0.0
    assert feeders.spearman([1, 2], [1, 2]) == 0.0  # too few points


def test_key_helper_needs_a_strong_correlation(lb):
    assert feeders.key_helper(lb, "balance_ratio()")["helper"] == "_bal"
    assert feeders.KEY_RHO == 0.5
    assert feeders.key_helper(lb, "salary") is None  # no drawn helper feeds the salary field
    assert feeders.key_helper(lb, "salary", min_rho=0.0) is not None


def test_fit_and_bands_map_an_expression_band_onto_a_helper(lb):
    a, b = feeders.fit(lb, "_bal", "balance_ratio()")
    assert a == pytest.approx(0.0, abs=1e-9) and b == pytest.approx(1.0)
    assert feeders.helper_band(lb, "_bal", "balance_ratio()", 0.8, 0.9) == pytest.approx((0.8, 0.9))
    lo, hi = feeders.passing_band(lb, "_bal", "balance_ratio() <= 0.25")
    assert 0.05 <= lo < 0.1 and 0.2 < hi <= 0.25
    assert feeders.passing_band(healthy(lb), "_bal", "balance_ratio() <= 0.45") is None
    fixed = {**lb, "helpers": {**lb["helpers"], "_bal": {"uniform": [0.3, 0.3]}}}
    assert feeders.fit(fixed, "_bal", "balance_ratio()") is None
    assert feeders.helper_band(fixed, "_bal", "balance_ratio()", 0.8, 0.9) is None


def test_resolution_and_snap():
    assert feeders.resolution(0.05, 0.45, False) == 0.01
    assert feeders.resolution(60000, 150000, False) == 1000
    assert feeders.resolution(55, 57, True) == 1
    assert feeders.resolution(0.3, 0.3, False) == 0.01  # no width: the value's own order
    assert feeders.snap(0.1049999, 0.01) == 0.1
    assert feeders.snap(147321, 1000) == 147000
    assert feeders.snap(0.07 + 0.035, 0.005) == 0.105
    assert feeders.snap(0.1 + 0.2, 0.1) == 0.3
