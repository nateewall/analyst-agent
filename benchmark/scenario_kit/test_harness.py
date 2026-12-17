"""Checks for the harness (``harness.measure``): the unpacked shortfall candidates pass their
slots, a broken candidate fails with a concrete move (which helper, which way, how far), leaks,
side tests and the healthy twin are judged, and reports are deterministic, JSON-safe and short.
Each verifier defect has a regression test here. Fewer draws than the default keep the file
fast. Run with: python3 -m pytest benchmark/scenario_kit/test_harness.py -q
"""

import json

import pytest
import yaml

from benchmark.mccheck_lite import signatures
from benchmark.ranges import build
from benchmark.scenario_kit import catalog, cells, harness
from benchmark.scenario_kit import definition as D
from benchmark.scenario_kit.engine import ENV_VAR
from benchmark.scenario_kit.engines.mccheck_lite import MccheckLiteEngine, make_engine

SHORTFALL = D.SKILL_DIR / "references" / "shortfall.md"
EXAMPLE = D.SKILL_DIR.parent / "scenario-spec-builder" / "examples" / "EX.yaml"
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


def lb_p1(ws, helpers=None, drop=(), add=()):
    """The unpacked LB WS P1 with some helpers replaced and constraints dropped or added."""
    params = yaml.safe_load((ws / "LB/WS_P1.yaml").read_text())
    params["helpers"].update(helpers or {})
    params["constraints"] = [c for c in params["constraints"] if c not in drop] + list(add)
    return params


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
        ("ES/WS_P2.yaml", "P2"),  # rmd_pressure rode along as a leak before side tests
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


def test_p1_reports_alternatives_the_key_helper_and_the_twin(ws, engine):
    report = harness.measure(ws / "LB/WS_P1.yaml", "P1", engine=engine, **FAST)
    # LB's own fixes include retire_later, so only the spending cut is an alternative
    assert set(report["alternatives"]) == {"spend_cut_5pct", "either"}
    assert report["key_dial"]["expr"] == "balance_ratio()" and report["key_dial"]["p90"] < 0.75
    assert report["metrics"]["median_shortfall"]["rate"] == report["outcome_rate"]
    # LB's key_dial.helper map names _bal for WS; the twin redraws it from the near miss
    assert report["key_helper"] == {"helper": "_bal", "source": "definition", "range": [0.05, 0.45]}
    twin = report["twin"]
    assert twin["helper"] == "_bal" and twin["band"] == [0.83, 0.97] and twin["status"] == "ok"
    assert twin["in_band"] >= 0.80 and twin["outcome_rate"] <= 0.30


def test_the_key_helper_is_inferred_when_the_definition_names_none_for_the_cell(ws, engine):
    report = harness.measure(ws / "UB/PS_P1.yaml", "P1", engine=engine, **FAST)
    kh = report["key_helper"]
    assert kh["helper"] == "_ret_age" and kh["source"] == "inferred" and abs(kh["rho"]) >= 0.5
    # ES's P2 computes _spend from _over, so the definition's helper is not used there
    p2 = harness.measure(ws / "ES/WS_P2.yaml", "P2", engine=engine, **FAST)
    assert p2["key_helper"]["helper"] == "_over" and p2["key_helper"]["source"] == "inferred"


# ---------------------------------------------------------------- broken candidates


def test_key_dial_on_the_healthy_side_fails_with_a_move_naming_it(defs, engine):
    healthy = ls_candidate({"_dial_save": {"uniform": [0.17, 0.2]}})
    report = harness.measure(healthy, "P1", engine=engine, definitions=with_helper(defs), **FAST)
    assert report["status"] == "fail"
    assert report["failed"][0] == {"check": "fire_rate", "value": 0.0, "min": 0.8}
    assert report["misses"]["cause"] == [1.0]
    # no hits: the helper lands past the line by LS's margin (0.15 - 0.015), width kept
    move = report["next_moves"][0]
    assert "savings_rate()" in move and "below 0.15" in move
    assert "set _dial_save to 0.105-0.135 (now 0.17-0.2)" in move


def test_an_integer_dial_moves_by_whole_years(defs, engine):
    """Defect 4: a whole-number helper moves by whole years, at least one, never 'by about 0'."""
    mine = with_helper(defs, "UE", {"WS": "_dial_ret_age"})
    cases = (([55, 57], "set _dial_ret_age to 52-54 (now 55-57)"), ([55, 55], "54 (now 55)"))
    for ages, want in cases:
        cand = yaml.safe_load(
            cells.make_candidate(
                "WS",
                {"_dial_ret_age": {"uniform_int": ages}},
                permutation="UE-1-WS",
                claim="underfunded_early_retirement",
            )
        )
        report = harness.measure(cand, "P1", engine=engine, definitions=mine, **FAST)
        move = report["next_moves"][0]
        assert report["failed"][0]["check"] == "fire_rate" and want in move, move
        assert "by about 0" not in " ".join(report["next_moves"])
    # the twin's move never moves the key helper itself to another scenario's healthy side
    assert not any("set _dial_ret_age to 6" in m for m in report["next_moves"])


def test_p1_measured_as_p2_or_p3_fails_the_other_way(ws, engine):
    p2 = harness.measure(ws / "LB/WS_P1.yaml", "P2", engine=engine, **FAST)
    assert p2["failed"][0]["check"] == "fire_rate" and p2["failed"][0]["max"] == 0.9
    assert "P2 must be borderline; set _bal to" in p2["next_moves"][0]
    assert "closer to 0.75" in p2["next_moves"][0]
    p3 = harness.measure(ws / "LB/WS_P1.yaml", "P3", engine=engine, **FAST)
    assert [f["check"] for f in p3["failed"]] == ["fire_rate", "outcome_rate"]
    assert "set _bal to the near-miss band 0.83-0.97 (now 0.05-0.45)" in p3["next_moves"][0]
    assert "median_depletion_year() > planning_year" in p3["next_moves"][1]


def test_a_too_high_fire_rate_on_p1_never_gets_another_slots_move(ws, defs, engine):
    data = defs["LB"].model_dump()
    data["targets"] = {"P1": {"fire_max": 0.5}}
    mine = {**defs, "LB": D.Definition.model_validate(data)}
    report = harness.measure(ws / "LB/WS_P1.yaml", "P1", engine=engine, definitions=mine, **FAST)
    assert report["failed"][0]["check"] == "fire_rate" and report["failed"][0]["max"] == 0.5
    assert "P2" not in report["next_moves"][0] and "near miss" not in report["next_moves"][0]


def test_p2_too_clear_with_a_selector_next_to_the_line_raises_the_selector(defs, engine):
    """EX's P2: retirement at 59-61 under 62 with a depletion selector fires in nearly every
    draw; the dial already sits next to the line, so the selector is what to change."""
    mine = {**defs, "EX": D.load_definition(EXAMPLE)}
    extra = ["retirement_age() < 62", "median_depletion_year() <= birth_year + 88"]
    cand = yaml.safe_load(
        cells.make_candidate(
            "WS",
            {"_dial_ret_age": {"uniform_int": [59, 61]}},
            extra,
            permutation="EX-2-WS",
            claim="early_exit",
        )
    )
    report = harness.measure(cand, "P2", engine=engine, definitions=mine, **FAST)
    assert report["failed"][0]["check"] == "fire_rate" and report["failed"][0]["max"] == 0.9
    move = report["next_moves"][0]
    assert 'outcome selector "median_depletion_year() <= birth_year + 88"' in move
    assert "raise its age by 4 years (to birth_year + 92) or delete it" in move


# ---------------------------------------------------------------- acceptance


def test_zero_acceptance_records_only_the_acceptance_failure(ws, engine):
    """Defect 1 and verifier break (a): LB's key helper on its healthy side, selectors and
    cause constraint kept. No draw is accepted: no fire or outcome check with a null value,
    and the move blames the cause constraint and moves _bal back first."""
    params = lb_p1(ws, {"_bal": {"uniform": [0.85, 0.95]}})
    report = harness.measure(params, "P1", engine=engine, **FAST)
    assert report["failed"] == [{"check": "acceptance", "value": 0.0, "min": 0.05}]
    assert len(report["next_moves"]) == 1 and report["draws"] == 0
    assert "fire_rate" not in report and "outcome_rate" not in report and "twin" not in report
    move = report["next_moves"][0]
    assert '"balance_ratio() <= 0.45" rejects 100% (LB cause)' in move
    assert "because balance_ratio() sits on the healthy side" in move
    assert "set _bal to 0.35-0.45 (now 0.85-0.95)" in move  # within the constraint's 0.45
    assert "P2" not in move and "relax" not in move


def test_a_selector_that_rejects_because_the_dial_is_healthy_blames_the_dial(ws, engine):
    params = lb_p1(ws, {"_bal": {"uniform": [0.85, 0.95]}}, drop=["balance_ratio() <= 0.45"])
    report = harness.measure(params, "P1", engine=engine, **FAST)
    assert [f["check"] for f in report["failed"]] == ["acceptance"]
    move = report["next_moves"][0]
    assert '"median_depletion_year() <= birth_year + 92" rejects 100% (outcome selector)' in move
    assert "because balance_ratio() sits on the healthy side" in move
    assert "set _bal to 0.6-0.7 (now 0.85-0.95)" in move  # past 0.75 by LB's margin


def test_a_guard_of_the_moved_helper_is_to_be_deleted(engine, tmp_path):
    """A template guard kept after its helper was moved by hand (the guard comment is read
    from the file)."""
    text = cells.make_candidate("WS", permutation="LS-1-WS", claim="low_savings_rate")
    old = "_dial_save: {uniform: [0.165, 0.2]}"
    assert old in text and "# guard _dial_save" in text
    (tmp_path / "LS").mkdir()
    path = tmp_path / "LS" / "WS_P1.yaml"
    path.write_text(text.replace(old, "_dial_save: {uniform: [0.03, 0.09]}"))
    report = harness.measure(path, "P1", engine=engine, **FAST)
    assert report["key_helper"]["helper"] == "_dial_save"  # LS names _sr for WS: inferred
    assert report["next_moves"][0] == (
        'acceptance 0 < 0.05: "savings_rate() >= 0.165" rejects 100%: it guards _dial_save, '
        "the key dial helper you moved: delete it"
    )


def test_another_definitions_isolation_moves_its_helper_first(defs, engine):
    """Defect 2: an isolation-like constraint of LB rejects most draws while LB still leaks on
    the rest. The first move puts the helper that feeds LB's dial on LB's healthy side; no
    move tells the agent to relax the isolation."""
    cand = ls_candidate(
        {**LOW_SAVE, "_dial_bal": {"uniform": [0.05, 0.72]}}, ["balance_ratio() >= 0.70"]
    )
    report = harness.measure(cand, "P1", engine=engine, definitions=with_helper(defs), **FAST)
    checks = [f["check"] for f in report["failed"]]
    assert checks[0] == "acceptance" and "leak:low_balance" in checks
    first = report["next_moves"][0]
    assert '"balance_ratio() >= 0.70" rejects' in first and "(LB isolation)" in first
    assert first.endswith("set _dial_bal to 0.8-1.47 (now 0.05-0.72), its healthy side")
    leak = next(m for m in report["next_moves"] if m.startswith("low_balance fires"))
    assert leak.split(": ", 1)[1].startswith("set _dial_bal to 0.8-1.47")
    assert not any("relax" in m for m in report["next_moves"])


def test_a_household_constraint_names_the_field_and_where_it_passes(ws, engine):
    """Verifier break (c): salary >= 147000 on LB WS P1."""
    report = harness.measure(lb_p1(ws, add=["salary >= 147000"]), "P1", engine=engine, **FAST)
    assert report["failed"][0]["check"] == "acceptance"
    assert report["next_moves"][0].endswith(
        '"salary >= 147000" rejects 97% (household constraint): salary draws 60,000-150,000 '
        "and passes it at 147,000-150,000: draw salary from 147,000-150,000, or delete the "
        "constraint"
    )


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


# ---------------------------------------------------------------- leaks, side tests, the twin


def test_healthy_twin_of_a_clean_candidate_lasts(defs, engine):
    good = ls_candidate(LOW_SAVE, SELECT_90)
    report = harness.measure(good, "P1", engine=engine, definitions=with_helper(defs), **FAST)
    assert report["status"] == "pass", report
    twin = report["twin"]
    assert twin["helper"] == "_dial_save" and twin["band"] == [0.165, 0.195]
    assert twin["dropped"] == 1  # the depletion selector
    assert twin["status"] == "ok" and twin["in_band"] == 1.0 and twin["outcome_rate"] <= 0.30


def test_the_twin_is_na_for_a_helper_not_in_the_dials_units(ws, engine):
    """UB's inferred _ret_age is an age, not bridge_years(): the twin is n/a and the
    candidate still passes."""
    report = harness.measure(ws / "UB/PS_P1.yaml", "P1", engine=engine, **FAST)
    assert report["status"] == "pass", report
    assert report["twin"] == {
        "helper": "_ret_age",
        "band": [2.0, 2.0],
        "status": "n/a",
        "reason": "_ret_age does not draw bridge_years() in its own units",
    }
    # a two-cause cell's partner is meant to hold too, so its twin cannot last
    ls = harness.measure(ws / "LS/PS_P1.yaml", "P1", engine=engine, **FAST)
    assert ls["status"] == "pass" and ls["twin"]["status"] == "n/a"
    assert ls["twin"]["reason"] == "two-cause cell: LB's cause is meant to hold too"


def test_leak_move_names_the_helper_and_its_healthy_band(ws, engine):
    """Defect 3 and verifier break (b): LS's savings helper on LB WS P1 set to 0.08-0.14 and
    LS's isolation deleted."""
    params = lb_p1(ws, {"_sr": {"uniform": [0.08, 0.14]}}, drop=["savings_rate() >= 0.165"])
    report = harness.measure(params, "P1", engine=engine, **FAST)
    leak = next(f for f in report["failed"] if f["check"] == "leak:low_savings_rate")
    assert leak["value"] >= 0.30
    move = next(m for m in report["next_moves"] if m.startswith("low_savings_rate fires"))
    assert move.split(": ", 1)[1] == (
        "set _sr to 0.165-0.225 (now 0.08-0.14), LS's healthy side (savings_rate() >= 0.165); "
        'or add LS\'s isolation as constraints: "savings_rate() >= 0.165"'
    )


def test_a_candidate_that_crosses_another_line_leaks(defs, engine):
    both = ls_candidate({**LOW_SAVE, "_dial_bal": {"uniform": [0.05, 0.45]}}, SELECT_90)
    report = harness.measure(both, "P1", engine=engine, definitions=with_helper(defs), **FAST)
    assert report["status"] == "fail"
    leak = next(f for f in report["failed"] if f["check"] == "leak:low_balance")
    assert leak["value"] >= 0.30 and leak["max"] == 0.30
    assert report["leaks"]["low_balance"] == leak["value"]
    move = next(m for m in report["next_moves"] if "low_balance fires" in m)
    assert "set _dial_bal to 0.8-1.2 (now 0.05-0.45), LB's healthy side" in move
    assert '"balance_ratio() >= 0.80"' in move  # the second option
    # shortfall_risk fires too, but every LS cell lists it as a secondary
    assert "leak:shortfall_risk" not in [f["check"] for f in report["failed"]]


def test_side_tests_ride_along_and_never_fail(ws, defs, engine):
    """Defect 4 of the policy: the catalog leaves tax side tests to the ride-along file."""
    report = harness.measure(ws / "ES/WS_P1.yaml", "P1", engine=engine, **FAST)
    assert report["status"] == "pass", report
    assert report["rides_along"]["rmd_pressure"] >= 0.30
    assert "rmd_pressure" not in report["leaks"]
    # a side test at 70%+ that the label does not list gets a warning, not a failure
    lb = harness.measure(ws / "LB/PS_P1.yaml", "P1", engine=engine, **FAST)
    assert lb["status"] == "pass" and lb["rides_along"]["tax_torpedo"] >= 0.70
    assert (
        f"tax_torpedo rides along in {lb['rides_along']['tax_torpedo']:.0%} of draws: build adds "
        "it as a secondary via ride_alongs.yaml; confirm with check"
    ) in lb["warnings"]
    # a definition's targets.side_tests replaces the list: rmd_pressure is then a leak
    data = defs["ES"].model_dump()
    data["targets"] = {"side_tests": ["tax_torpedo"]}
    mine = {**defs, "ES": D.Definition.model_validate(data)}
    strict = harness.measure(ws / "ES/WS_P1.yaml", "P1", engine=engine, definitions=mine, **FAST)
    assert "leak:rmd_pressure" in [f["check"] for f in strict["failed"]]
    assert strict["leaks"]["rmd_pressure"] == report["rides_along"]["rmd_pressure"]


def test_side_tests_are_the_catalogs_tax_tests_and_the_checkers_ride_alongs():
    assert harness.SIDE_TESTS == harness.TAX_SIDE_TESTS + tuple(
        t for t in signatures.RIDE_ALONG if t not in harness.TAX_SIDE_TESTS
    )
    for t in harness.SIDE_TESTS:
        assert t in signatures.TESTS
    assert harness.NEXT_TO_LINE == pytest.approx(0.05)  # tools.P2_WIDTH


def test_leak_max_under_the_report_threshold_is_enforced(ws, defs, engine):
    """Defect 14: a leak_max under LEAK_REPORT (0.10) still fails a leak at or over it; side
    tests still ride along."""
    data = defs["LS"].model_dump()
    data["targets"] = {"P1": {"leak_max": 0.04}}
    mine = {**defs, "LS": D.Definition.model_validate(data)}
    report = harness.measure(ws / "LS/WS_P1.yaml", "P1", engine=engine, definitions=mine, **FAST)
    leaks = {f["check"]: f["value"] for f in report["failed"] if f["check"].startswith("leak:")}
    assert leaks == {"leak:income_floor_gap": 0.05}
    assert report["leaks"]["income_floor_gap"] == 0.05  # reported under 0.10 too
    assert set(report["rides_along"]) >= {"tax_torpedo", "rmd_pressure"}


def test_a_twin_that_still_runs_short_names_the_other_cause(defs, engine):
    both = ls_candidate({**LOW_SAVE, "_dial_spend": {"uniform": [0.93, 1.0]}})
    report = harness.measure(both, "P1", engine=engine, definitions=with_helper(defs), **FAST)
    twin = next(f for f in report["failed"] if f["check"] == "twin_outcome_rate")
    assert twin["value"] > 0.30 and report["twin"]["status"] == "fail"
    move = next(m for m in report["next_moves"] if m.startswith("the healthy twin"))
    assert "ES's cause holds there too" in move and "spending_ratio() <= 0.76" in move
    assert "set _dial_spend to 0.69-0.76 (now 0.93-1)" in move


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
    assert harness.side_tests(ls) == harness.SIDE_TESTS
    side = with_helper(defs, targets={"side_tests": ["niit"]})["LS"]
    assert harness.side_tests(side) == ("niit",) and "side_tests" not in harness.targets(
        side, "WS", "P1"
    )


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


# ---------------------------------------------------------------- P8


def test_p8_moves_point_at_p1_and_never_ask_for_missing_fields(ws, defs, engine):
    """Defect 13: P8 is built by build from P1, so no move says to write {missing: true}."""
    as_p8 = harness.measure(ws / "LB/WS_P1.yaml", "P8", engine=engine, **FAST)
    move = as_p8["next_moves"][0]
    assert as_p8["failed"][0] == {"check": "needs_data_rate", "value": 0.0, "min": 0.99}
    assert move.endswith(
        "this is not a built P8; build LB makes LB-8-WS from WS_P1.yaml by hiding "
        "balance_pre: measure WS_P1.yaml as P1 instead"
    )
    # a hidden field the test does not read: the definition's owner decides
    cat, comp = build.load_catalog(D.SKILL_DIR)
    params, _label = build.build("LB", 8, cat, comp, "WS").finish()
    params["fields"]["balance_pre"] = yaml.safe_load((ws / "LB/WS_P1.yaml").read_text())["fields"][
        "balance_pre"
    ]
    params["fields"]["backdoor_roth_available"] = {"missing": True}
    params["helpers"]["_backdoor_roth_available"] = {"choice": [True, False]}
    data = defs["LB"].model_dump()
    data["slots"]["P8"] = "backdoor_roth_available"
    mine = {**defs, "LB": D.Definition.model_validate(data)}
    unread = harness.measure(params, "P8", engine=engine, definitions=mine, **FAST)
    assert unread["failed"][0]["check"] == "needs_data_rate"
    assert unread["next_moves"][0].endswith(
        "the hidden field backdoor_roth_available does not decide the claim: the cause must "
        "read backdoor_roth_available (slots.P8 or cell_options.p8); report to the owner"
    )
    for report in (as_p8, unread):
        assert not any("missing: true" in m for m in report["next_moves"])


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
    assert len(first["failed"]) >= 2  # ES leak, twin: a long report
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
