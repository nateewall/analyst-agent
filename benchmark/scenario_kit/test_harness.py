"""Checks for the harness (``harness.measure``): the unpacked shortfall candidates pass their
slots, a broken candidate fails with a move that names the key dial, leaks and the healthy
twin are judged, and reports are deterministic, JSON-safe and short. Fewer draws than the
default keep the file fast. Run with: python3 -m pytest benchmark/scenario_kit/test_harness.py -q
"""

import json

import pytest
import yaml

from benchmark.ranges import build
from benchmark.scenario_kit import catalog, cells, harness
from benchmark.scenario_kit import definition as D
from benchmark.scenario_kit.engine import ENV_VAR
from benchmark.scenario_kit.engines.mccheck_lite import MccheckLiteEngine, make_engine

SHORTFALL = D.SKILL_DIR / "references" / "shortfall.md"
FAST = dict(draws=30, seeds=(1, 2))


@pytest.fixture(scope="module")
def ws(tmp_path_factory):
    out = tmp_path_factory.mktemp("work")
    catalog.unpack(SHORTFALL, out)
    return out


@pytest.fixture(scope="module")
def defs():
    return D.load_all()


@pytest.fixture(scope="module")
def engine():
    return make_engine()


def with_helper(defs, code="LS", helper="_dial_save", **changes):
    """The definitions with one of them naming its key dial's template helper."""
    data = defs[code].model_dump()
    data["key_dial"]["helper"] = helper
    data.update(changes)
    return {**defs, code: D.Definition.model_validate(data)}


def ls_candidate(dials, extra=()):
    """An LS P1 candidate from the WS template."""
    text = cells.make_candidate(
        "WS", dials, list(extra), permutation="LS-1-WS", claim="low_savings_rate"
    )
    return yaml.safe_load(text)


LOW_SAVE = {"_dial_save": {"uniform": [0.03, 0.09]}}
SELECT_90 = ["median_depletion_year() <= birth_year + 90"]


# ---------------------------------------------------------------- the shortfall catalog passes


@pytest.mark.parametrize(
    "rel, slot",
    [
        ("LB/WS_P1.yaml", "P1"),
        ("LB/WS_P2.yaml", "P2"),
        ("LB/WS_P3.yaml", "P3"),
        ("UB/PS_P1.yaml", "P1"),
        ("ES/PS_P7.yaml", "P7"),
    ],
)
def test_unpacked_shortfall_candidates_pass(ws, engine, rel, slot):
    report = harness.measure(ws / rel, slot, engine=engine, **FAST)
    assert report["status"] == "pass", report
    assert report["failed"] == [] and report["next_moves"] == []  # moves only for failures
    code, cell = rel.split("/")[0], rel.split("/")[1].split("_")[0]
    assert (report["code"], report["cell"], report["slot"]) == (code, cell, slot)
    if slot == "P2":
        assert 0.30 <= report["fire_rate"] <= 0.90
    elif slot == "P3":
        assert report["fire_rate"] <= 0.30 and report["outcome_rate"] <= 0.30
    else:
        assert report["fire_rate"] >= 0.80
    if slot == "P7":
        assert report["partner"] == "UB" and report["partner_fire_rate"] >= 0.80
        assert "underfunded_bridge" not in report["leaks"]


def test_a_p8_built_by_build_py_passes(engine):
    cat, comp = build.load_catalog(D.SKILL_DIR)
    params, _label = build.build("ES", 8, cat, comp, "PS").finish()
    assert params["fields"]["expenses"] == {"missing": True}
    report = harness.measure(params, "P8", engine=engine, **FAST)
    assert report["status"] == "pass", report
    assert report["needs_data_rate"] == 1.0 and report["hidden_fire_rate"] >= 0.80
    assert report["fire_rate"] == 0.0
    # leaks are judged as the checker sees the spec: tests that read expenses are needs_data
    assert "rmd_pressure" not in report["leaks"]


def test_p1_reports_alternatives_but_not_the_definitions_own_fix_kinds(ws, engine):
    report = harness.measure(ws / "LB/WS_P1.yaml", "P1", engine=engine, **FAST)
    # LB's own fixes include retire_later, so only the spending cut is an alternative
    assert set(report["alternatives"]) == {"spend_cut_5pct", "either"}
    assert "twin" not in report  # LB names no key-dial helper
    assert report["key_dial"]["expr"] == "balance_ratio()" and report["key_dial"]["p90"] < 0.75
    assert report["metrics"]["median_shortfall"]["rate"] == report["outcome_rate"]


# ---------------------------------------------------------------- broken candidates


def test_key_dial_on_the_healthy_side_fails_with_a_move_naming_it(defs, engine):
    healthy = ls_candidate({"_dial_save": {"uniform": [0.17, 0.2]}})
    report = harness.measure(healthy, "P1", engine=engine, definitions=with_helper(defs), **FAST)
    assert report["status"] == "fail"
    assert report["failed"][0] == {"check": "fire_rate", "value": 0.0, "min": 0.8}
    assert report["misses"]["cause"] == [1.0]
    move = report["next_moves"][0]
    assert "savings_rate()" in move and "_dial_save" in move and "below 0.15" in move
    assert "lower it by about" in move


def test_p1_measured_as_p2_or_p3_fails_the_other_way(ws, engine):
    p2 = harness.measure(ws / "LB/WS_P1.yaml", "P2", engine=engine, **FAST)
    assert p2["failed"][0]["check"] == "fire_rate" and p2["failed"][0]["max"] == 0.9
    assert "back toward 0.75" in p2["next_moves"][0]
    p3 = harness.measure(ws / "LB/WS_P1.yaml", "P3", engine=engine, **FAST)
    assert [f["check"] for f in p3["failed"]] == ["fire_rate", "outcome_rate"]
    assert "near-miss band 0.83-0.97" in p3["next_moves"][0]
    assert "median_depletion_year() > planning_year" in p3["next_moves"][1]


def test_low_acceptance_names_the_constraint_that_rejects_most_draws(ws, engine):
    params = yaml.safe_load((ws / "LB/WS_P1.yaml").read_text())
    params["constraints"].append("salary > 145000")
    report = harness.measure(params, "P1", engine=engine, **FAST)
    assert {"check": "acceptance", "value": report["acceptance"], "min": 0.05} in report["failed"]
    assert any('"salary > 145000" rejects' in m for m in report["next_moves"])


def test_a_candidate_that_cannot_be_sampled_is_a_failed_report(ws, engine):
    params = yaml.safe_load((ws / "LB/WS_P1.yaml").read_text())
    params["fields"]["salary"] = {"expr": "no_such_name * 2"}
    report = harness.measure(params, "P1", engine=engine, **FAST)
    assert report["status"] == "fail" and report["failed"][0]["check"] == "sample"
    assert "no_such_name" in report["next_moves"][0]


# ---------------------------------------------------------------- leaks and the healthy twin


def test_healthy_twin_of_a_clean_candidate_lasts(defs, engine):
    good = ls_candidate(LOW_SAVE, SELECT_90)
    report = harness.measure(good, "P1", engine=engine, definitions=with_helper(defs), **FAST)
    assert report["status"] == "pass", report
    twin = report["twin"]
    assert twin["helper"] == "_dial_save" and twin["band"] == [0.165, 0.195]
    assert twin["dropped"] == 1  # the depletion selector
    assert twin["outcome_rate"] <= 0.30


def test_a_candidate_that_crosses_another_line_leaks(defs, engine):
    both = ls_candidate({**LOW_SAVE, "_dial_bal": {"uniform": [0.05, 0.45]}}, SELECT_90)
    report = harness.measure(both, "P1", engine=engine, definitions=with_helper(defs), **FAST)
    assert report["status"] == "fail"
    leak = next(f for f in report["failed"] if f["check"] == "leak:low_balance")
    assert leak["value"] >= 0.30 and leak["max"] == 0.30
    assert report["leaks"]["low_balance"] == leak["value"]
    assert any(
        "low_balance fires" in m and '"balance_ratio() >= 0.80"' in m for m in report["next_moves"]
    )
    # shortfall_risk fires too, but every LS cell lists it as a secondary
    assert "leak:shortfall_risk" not in [f["check"] for f in report["failed"]]


def test_a_twin_that_still_runs_short_names_the_other_cause(defs, engine):
    both = ls_candidate({**LOW_SAVE, "_dial_spend": {"uniform": [0.93, 1.0]}})
    report = harness.measure(both, "P1", engine=engine, definitions=with_helper(defs), **FAST)
    twin = next(f for f in report["failed"] if f["check"] == "twin_outcome_rate")
    assert twin["value"] > 0.30
    move = next(m for m in report["next_moves"] if m.startswith("the healthy twin"))
    assert "ES's cause holds there too" in move and "spending_ratio() <= 0.76" in move


def test_allowed_leaks_and_targets(defs):
    ls = defs["LS"]
    # two-cause pre-retiree cells list low_balance; P3's absent median_shortfall is dropped
    assert {"low_balance", "shortfall_risk"} <= harness.allowed_leaks(ls, "PS", "P1", defs)
    assert "median_shortfall" not in harness.allowed_leaks(ls, "WS", "P3", defs)
    assert "low_balance" in harness.allowed_leaks(ls, "WS", "P7", defs)
    assert harness.targets(ls, "WS", "P3")["outcome_max"] == 0.30
    assert "outcome_max" not in harness.targets(ls, "PS", "P3")  # P3 lists it present
    assert harness.targets(ls, "WS", "P2") == {
        "acceptance_min": 0.05,
        "leak_max": 0.30,
        "fire_min": 0.30,
        "fire_max": 0.90,
    }
    tuned = with_helper(defs, targets={"P1": {"fire_min": 0.9, "leak_max": 0.5}})["LS"]
    assert harness.targets(tuned, "WS", "P1")["fire_min"] == 0.9
    assert harness.targets(tuned, "WS", "P1")["leak_max"] == 0.5


def test_metric_levels_are_checks(ws, defs, engine):
    data = defs["LB"].model_dump()
    data["levels"] = [
        {"metric": "net_to_heir", "stat": "p50", "min": 50000},
        {"metric": "depletion_age", "stat": "p50", "max": 99, "slots": ["P1"]},
        {"metric": "depletion_age", "stat": "p50", "max": 50, "slots": ["P2"]},
    ]
    mine = {**defs, "LB": D.Definition.model_validate(data)}
    report = harness.measure(ws / "LB/WS_P1.yaml", "P1", engine=engine, definitions=mine, **FAST)
    assert [f["check"] for f in report["failed"]] == ["level:net_to_heir.p50"]
    assert "raise it" in report["next_moves"][0] and "50,000" in report["next_moves"][0]


# ---------------------------------------------------------------- engine, inputs, reports


class RenamedEngine(MccheckLiteEngine):
    """The default engine under another name, counting evaluations."""

    name, version = "renamed", "7"

    def __init__(self):
        super().__init__()
        self.calls = 0

    def evaluate(self, record, fix=None):
        self.calls += 1
        return super().evaluate(record, fix)


def make_renamed_engine():
    return RenamedEngine()


def test_the_engine_comes_through_the_protocol(ws, monkeypatch):
    mine = RenamedEngine()
    report = harness.measure(ws / "UB/PS_P1.yaml", "P1", engine=mine, **FAST)
    assert report["engine"] == "renamed 7" and mine.calls >= report["draws"]
    monkeypatch.setenv(ENV_VAR, "benchmark.scenario_kit.test_harness:make_renamed_engine")
    assert harness.measure(ws / "UB/PS_P1.yaml", "P1", draws=10, seeds=(5,))["engine"] == (
        "renamed 7"
    )


def test_code_and_cell_come_from_the_permutation_or_the_path(ws, engine, tmp_path):
    params = yaml.safe_load((ws / "UB/PS_P1.yaml").read_text())
    params["permutation"] = "draft"
    (tmp_path / "UB").mkdir()
    path = tmp_path / "UB" / "PS_P1.yaml"
    path.write_text(yaml.safe_dump(params, sort_keys=False))
    report = harness.measure(path, 1, engine=engine, draws=10, seeds=(1,))
    assert (report["code"], report["cell"], report["slot"]) == ("UB", "PS", "P1")
    with pytest.raises(ValueError, match="pass code and cell"):
        harness.measure(params, "P1", engine=engine)
    assert harness.measure(params, "p1", "UB", "PS", engine=engine, draws=10, seeds=(1,))
    with pytest.raises(ValueError, match="measures P1, P2, P3, P5, P7, P8"):
        harness.measure(params, "P4", "UB", "PS", engine=engine)
    with pytest.raises(ValueError, match="has no cell 'WS'"):
        harness.measure(params, "P1", "UB", "WS", engine=engine)
    with pytest.raises(ValueError, match="lists no P7 composite on PS"):
        harness.measure(params, "P7", "UB", "PS", engine=engine)


def test_reports_are_deterministic_json_and_short(ws, defs, engine):
    noisy = ls_candidate({**LOW_SAVE, "_dial_spend": {"uniform": [0.93, 1.0]}})
    mine = with_helper(defs)
    first = harness.measure(noisy, "P1", engine=engine, definitions=mine, **FAST)
    assert len(first["failed"]) >= 3  # fire, ES leak, twin: a long report
    harness._REPORTS.clear()
    harness._SAMPLES.clear()
    again = harness.measure(noisy, "P1", engine=make_engine(), definitions=mine, **FAST)
    assert again == first
    reports = [first]
    for rel, slot in (("LS/WS_P2.yaml", "P2"), ("LB/WS_P1.yaml", "P3"), ("ES/WS_P1.yaml", "P8")):
        reports.append(harness.measure(ws / rel, slot, engine=engine, **FAST))
    for report in reports:
        text = json.dumps(report)
        assert len(text) < harness.MAX_CHARS, text
        assert json.loads(text) == report
        assert list(report)[:9] == [
            "candidate",
            "code",
            "cell",
            "slot",
            "engine",
            "status",
            "failed",
            "warnings",
            "next_moves",
        ]


def test_every_check_has_a_move():
    checks = {
        "sample",
        "errors",
        "acceptance",
        "fire_rate",
        "hidden_fire_rate",
        "needs_data_rate",
        "outcome_rate",
        "partner_fire_rate",
        "leak",
        "level",
        "twin_outcome_rate",
    }
    assert set(harness.MOVES) == checks


# ---------------------------------------------------------------- definition settings it reads


def test_lint_rejects_two_composites_on_one_cell_and_a_bad_helper(defs):
    data = defs["LS"].model_dump()
    data["composites"] = [{"partner": "LB", "cell": "WS"}, {"partner": "UE", "cell": "WS"}]
    data["key_dial"]["helper"] = "dial_save"
    errors = D.lint(D.Definition.model_validate(data), defs.values())["errors"]
    assert any("composites[1].cell" in e and "LS-7-WS" in e for e in errors), errors
    assert any(e.startswith("key_dial.helper:") for e in errors), errors
    others = [d for c, d in defs.items() if c != "LS"]
    assert D.lint(with_helper(defs)["LS"], others)["errors"] == []
