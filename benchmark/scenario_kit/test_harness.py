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
from benchmark.scenario_kit.test_edits import check_move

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


# The move functions these tests call directly (the others they reach through measure).
CALLED = ("_move_leak", "_move_level", "_dial_amount", "_band_on_helper")


@pytest.fixture(autouse=True)
def moves_make_their_edits(monkeypatch, tmp_path):
    """Every move a test here builds carries the ops its text names, and they make exactly
    that edit on the candidate (``test_edits.check_move``): each measured report's moves and
    the move functions the tests call directly (also where the harness calls them inside a
    move). Copies are checked by their words only (no workspace here)."""
    path = tmp_path / "moved" / "candidate.yaml"

    def check(text, params) -> None:
        if not text:
            return
        if params is not None:
            path.parent.mkdir(exist_ok=True)
            path.write_text(yaml.safe_dump(params, sort_keys=False, width=1000))
        check_move(text, harness._edits(text), path if params is not None else None)

    measured = harness._moves

    def moves(run, report, checks):
        texts, entries = measured(run, report, checks)
        assert all(type(t) is str for t in texts) and len(entries) == len(texts)
        for text, options in zip(texts, entries, strict=True):
            path.parent.mkdir(exist_ok=True)
            path.write_text(yaml.safe_dump(run.params, sort_keys=False, width=1000))
            check_move(text, options, path)
        return texts, entries

    monkeypatch.setattr(harness, "_moves", moves)
    for name in CALLED:
        fn = getattr(harness, name)

        def called(*args, _fn=fn, **kwargs):
            out = _fn(*args, **kwargs)
            run = next(
                (getattr(a, "run", a) for a in args if hasattr(a, "params") or hasattr(a, "run")),
                None,
            )
            check(out, getattr(run, "params", None))
            return out

        monkeypatch.setattr(harness, name, called)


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
    """Verifier break (c): salary >= 147000 on LB WS P1. The passing slice is 3% of salary's
    range (under NARROW_SLICE), so deleting the constraint comes first; narrowing, the second
    option, comes with the header line the SKILL's editing rule asks for (review gap 12)."""
    report = harness.measure(lb_p1(ws, add=["salary >= 147000"]), "P1", engine=engine, **FAST)
    assert report["failed"][0]["check"] == "acceptance"
    assert report["next_moves"][0].endswith(
        '"salary >= 147000" rejects 97% (household constraint): salary draws 60,000-150,000 '
        "and passes it only at 147,000-150,000 (3% of its range): delete the constraint; or "
        'draw salary from 147,000-150,000 and add the header line "# Narrowing, stated: '
        "salary 147,000-150,000 because 'salary >= 147000' rejects the rest.\""
    )
    # a wider passing slice (a third of the range; a stricter acceptance_min makes it fail):
    # narrowing first, stated, and deleting second
    data = D.load_all()["LB"].model_dump()
    data["targets"] = {"P1": {"acceptance_min": 0.6}}
    mine = {**D.load_all(), "LB": D.Definition.model_validate(data)}
    params = lb_p1(ws, add=["salary >= 120000"])
    wide = harness.measure(params, "P1", engine=engine, definitions=mine, **FAST)
    move = next(m for m in wide["next_moves"] if '"salary >= 120000" rejects' in m)
    assert ": draw salary from 1" in move and "# Narrowing, stated: salary 1" in move
    assert move.endswith("; or delete it")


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
        "balance_pre: measure LB/WS_P1.yaml as P1 instead"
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
        "read backdoor_roth_available (slots.P8 or cell_options.p8): stop rule 3, report it to "
        "the owner"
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


# ---------------------------------------------------------------- concrete moves (review gaps)


def _moves(report) -> dict:
    return {f["check"]: m for f, m in zip(report["failed"], report["next_moves"], strict=True)}


def test_p3_moves_map_the_band_onto_a_helper_in_other_units(ws, engine):
    """UB's _ret_age does not draw bridge_years() in its units, nor ES -H's _over
    spending_ratio(): P3's move maps the near-miss band through a fit onto the helper's own
    range (a negative bound written "A to B"), never the dial's band onto the helper."""
    ub = harness.measure(ws / "UB/PS_P1.yaml", "P3", engine=engine, **FAST)
    assert ub["key_helper"]["helper"] == "_ret_age"
    moves = _moves(ub)
    assert moves["fire_rate"].endswith(
        "set _ret_age to 66 (now 56-58), which puts bridge_years() in the near-miss band 2 "
        "(a fit over the candidate's draws)"
    )
    assert moves["outcome_rate"].endswith(
        "add the constraint median_depletion_year() > planning_year; or set _ret_age to 57-59 "
        "(now 56-58), further on the healthy side"
    )
    es = harness.measure(ws / "ES/PS-H_P1.yaml", "P3", engine=engine, **FAST)
    moves = _moves(es)
    assert moves["fire_rate"].endswith(
        "set _over to -0.26 to -0.1 (now 0.12-0.24), which puts spending_ratio() in the "
        "near-miss band 0.6-0.72 (a fit over the candidate's draws)"
    )
    assert moves["outcome_rate"].endswith(
        "or set _over to 0.1-0.22 (now 0.12-0.24), further on the healthy side"
    )


def test_negative_ranges_are_written_with_to():
    assert harness._span(-0.01, 0.04, 0.01) == "-0.01 to 0.04"
    assert harness._span(-0.26, -0.1) == "-0.26 to -0.1"
    assert harness._span(0.1, 0.22) == "0.1-0.22"
    assert harness._span(66, 66) == "66"


def ex_candidate(dial, extra, perm="EX-2-WS"):
    text = cells.make_candidate(
        "WS", {"_dial_ret_age": dial}, list(extra), permutation=perm, claim="early_exit"
    )
    return yaml.safe_load(text)


def test_p2_too_clear_at_a_fixed_whole_number_moves_by_whole_steps(defs, engine):
    """EX's P2 at {fixed: 57} under the 62 line fires in nearly every draw: the move sets a
    whole number closer to the line (still under it), and the second option has numbers."""
    mine = {**defs, "EX": D.load_definition(EXAMPLE)}
    cand = ex_candidate({"fixed": 57}, ["retirement_age() < 62"])
    report = harness.measure(cand, "P2", engine=engine, definitions=mine, **FAST)
    move = _moves(report)["fire_rate"]
    assert move.startswith("fire_rate 0.983 > 0.9: P2 must be borderline; ")
    assert "set _dial_ret_age to 60 (now 57), closer to 62; or set _age to 20-40 (now 30-50)" in (
        move
    )
    assert "by about" not in move


def test_p2_at_the_line_moves_the_helper_that_drives_the_shortfall(ws, engine):
    """UE's P2 at {fixed: 54}, the whole number next to the 55 line, fires in every draw: the
    move widens the drawn helper that tracks the shortfall, stated as a widening."""
    params = yaml.safe_load((ws / "UE/WS_P1.yaml").read_text())
    params["permutation"] = "UE-2-WS"
    params["helpers"]["_ret_age"] = {"fixed": 54}
    report = harness.measure(params, "P2", engine=engine, **FAST)
    assert _moves(report)["fire_rate"] == (
        "fire_rate 1 > 0.9: P2 must be borderline and _ret_age cannot get closer to 55; set _q "
        "to 0.1-0.6 (now 0.35-0.85), which shrinks the shortfall (rho +0.59), and add the "
        'header line "# Widening, stated: _q 0.1-0.6 because P2 fires in every draw at '
        '0.35-0.85."'
    )


def lb_p2(ws, age):
    """LB's WS P1 moved to P2's band (0.7125-0.75) with its selector at ``age``."""
    params = lb_p1(
        ws,
        {"_bal": {"uniform": [0.7125, 0.75]}},
        drop=["balance_ratio() <= 0.45"],
        add=["balance_ratio() < 0.75"],
    )
    params["permutation"] = "LB-2-WS"
    params["constraints"] = [c.replace("+ 92", f"+ {age}") for c in params["constraints"]]
    return params


def test_p2_selector_at_the_planning_age_is_lowered_and_a_raise_is_capped(ws, engine):
    """A selector at 96 holds for every draw (a household that lasts counts as running out at
    the planning age + 1), so P2 barely fires: the move lowers it. At 94 the raise stops at
    95, and the narrowing it offers first carries its header line."""
    report = harness.measure(lb_p2(ws, 96), "P2", engine=engine, **FAST)
    assert _moves(report)["fire_rate"].endswith(
        'lower its age from 96 to 94 in "median_depletion_year() <= birth_year + 96" (at 96 it '
        "holds for every draw: a household that lasts counts as running out at 96); or set "
        "_bal to 0.662-0.7 (now 0.7125-0.75), so balance_ratio() sits below 0.75"
    )
    report = harness.measure(lb_p2(ws, 94), "P2", engine=engine, **FAST)
    move = _moves(report)["acceptance"]
    assert '"# Narrowing, stated: _need ' in move
    assert move.endswith(
        "or raise its age from 94 to 95 (the planning age: at 96 every draw counts as running "
        "out), or delete it"
    )


def test_a_fixed_helper_that_rejects_every_draw_is_named_not_the_constraint(ws, engine):
    """UB P2 with _ret_age fixed at 65: the household constraint rejects every draw because of
    the fixed helper, which the feeders cannot see; the move names the helper and derive."""
    params = yaml.safe_load((ws / "UB/PS_P1.yaml").read_text())
    params["permutation"] = "UB-2-PS"
    params["helpers"]["_ret_age"] = {"fixed": 65}
    report = harness.measure(params, "P2", engine=engine, **FAST)
    assert report["failed"][0]["check"] == "acceptance"
    assert report["next_moves"][0].endswith(
        '"_spend_ref <= 0.78 * salary" rejects 100% (household constraint): _ret_age is fixed '
        "at 65, where no draw passes it; it passes at 55-58, which moves the key dial off the "
        "P2 band: derive UB PS P2 with overwrite names the alternative"
    )


def test_checker_leak_moves_skip_edits_the_candidate_holds(defs, engine):
    """income_floor_gap's catalog edits that the candidate already holds are skipped; with all
    held the move is a stop the agent can copy."""
    text = cells.make_candidate("WS", permutation="LB-1-WS", claim="low_balance")
    params = yaml.safe_load(text)
    run = harness._Run(defs["LB"], defs, "WS", "P1", engine, params)
    todo, done = harness._quiet_options(run, "income_floor_gap")
    assert done == [] and todo[0] == "fix annuity_ok at false"
    params["fields"]["annuity_ok"] = {"fixed": False}
    params["fields"]["target_asset_mix"] = {"uniform_int": [5, 6]}
    todo, done = harness._quiet_options(run, "income_floor_gap")
    assert done == ["fix annuity_ok at false", "draw target_asset_mix from 5-6"]
    assert todo == ["add the constraint guaranteed_coverage() >= 0.5"]
    check = {"check": "leak:income_floor_gap", "value": 0.35, "max": 0.3}
    move = harness._move_leak(harness._Ctx(run, {}, check))
    assert move == (
        "income_floor_gap fires 35% (max 30%): add the constraint guaranteed_coverage() >= 0.5"
    )
    params["constraints"].append("guaranteed_coverage() >= 0.6")
    move = harness._move_leak(harness._Ctx(run, {}, check))
    assert move == (
        "income_floor_gap fires 35% (max 30%): the candidate already holds fix annuity_ok at "
        "false; draw target_asset_mix from 5-6; add the constraint guaranteed_coverage() >= "
        "0.5: stop rule 3, report income_floor_gap 35% to the owner"
    )
    params["fields"]["filing_status"] = {"fixed": "married"}
    assert sum(harness._quiet_options(run, "roth_phaseout"), []) == [
        "add the constraint magi_2026() <= 222000"
    ]


def test_move_texts_name_concrete_edits():
    """No move text leaves the amount or the edit to the agent's judgment."""
    import inspect

    source = inspect.getsource(harness)
    for vague in (
        "add a constraint that holds it",
        "widen its range across the line",
        "on its quiet side with a constraint",
        "change the dials so some draws do",
        "check the sampler's attempts",
        "delete it if you added it",
        "ease the plan",
        "hold less pre-tax money",
        "keep ss_age at 66 or later",
        "retire at 59 or later",
        "fill the base deferral room",
    ):
        assert vague not in source, vague
    kd = D.load_all()["LB"].key_dial
    stop = harness._dial_amount(kd, [], "bad", None)
    assert stop == (
        "balance_ratio() cannot be computed on any draw: stop rule 3, report it to the owner"
    )


def test_measure_counts_fires_as_the_light_checker_does(engine):
    """The harness's fire rate on a built P2 equals the light checker's run_all on the same
    draws (same sampler, same seeds): measure and check differ only by their draws."""
    from benchmark.mccheck_lite import sampler

    cat, comp = build.load_catalog(D.SKILL_DIR)
    spec, _label = build.build("LB", 2, cat, comp, "WS").finish()
    report = harness.measure(spec, "P2", engine=engine, **FAST)
    fired = total = 0
    for seed in FAST["seeds"]:
        records, _attempts, _fails = sampler.sample(spec, FAST["draws"], seed)
        for values, hidden in records:
            fired += signatures.run_all(signatures.Ctx(values, hidden))["low_balance"][0] is True
            total += 1
    assert total == report["draws"] and report["fire_rate"] == round(fired / total, 3)


def test_trimming_a_long_report_keeps_the_first_move_whole():
    first = "draw salary from 105,000-150,000 (now 60,000-150,000), and add the header line " + (
        '"# Narrowing, stated: ' + "x" * 300 + '."'
    )
    report = {
        "failed": [{"check": "leak:a"}, {"check": "leak:b"}],
        "warnings": ["w" * 400] * 2,
        "next_moves": [first, "y" * 900, "z" * 900],
        "metrics": {"m": {"p10": 1, "p50": 2, "p90": 3}},
    }
    out = harness._fit(report)
    assert out["next_moves"][0] == first and len(json.dumps(out)) < harness.MAX_CHARS


# ---------------------------------------------------------------- trial findings


def ec_defs(defs, helper=None, healthy=66):
    """The early-claim scenario a trial drafted (claims Social Security at 62 or 63, within a
    year of retiring): its key dial is the field ss_age, which the cell templates read from
    _dial_claim_age (66-70 by default), and its second cause repeats the templates' UB guard
    bridge_years() <= 1."""
    data = yaml.safe_load(EXAMPLE.read_text())
    data.update(code="EC", id="early_claim", title="Early claim", catalog="early_claim.md")
    data.update(personas=["pre_retiree_single"], cells=["PS"], isolation="ss_age >= 66")
    data.update(cause=["ss_age < 64", "bridge_years() <= 1"], slots={"P5": "PS", "P8": "ss_age"})
    data["fixes"] = [{"kind": "claim_age", "amount": 67}]
    kd = {"expr": "ss_age", "line": 64, "bad_side": "below", "healthy": healthy}
    kd["near_miss"] = [64, 65]
    data["key_dial"] = {**kd, **({"helper": helper} if helper else {})}
    data["opportunities"] = [{"action": "delay_claim", "years": ["claim_year", "birth_year + 67"]}]
    return {**defs, "EC": D.Definition.model_validate(data)}


def pinned(params: dict) -> dict:
    """A candidate as the cell templates were before _dial_claim_age: ss_age is the field
    expression min(70.0, max(66.0, ...)) itself, which no drawn helper moves under 66."""
    params["fields"]["ss_age"] = params["helpers"].pop("_dial_claim_age")
    return params


def ec_candidate(ret_age, floor=66.0, pin=False):
    """EC's PS P1 as the trial edited it: _dial_ret_age on its bad side and the two causes
    added (the second one twice: the template's guard and the cause), the claim-age dial's
    expression floored at ``floor``; with ``pin``, ss_age holds that expression itself."""
    text = cells.make_candidate(
        "PS",
        {"_dial_ret_age": ret_age},
        ["ss_age < 64", "bridge_years() <= 1"],
        permutation="EC-1-PS",
        claim="early_claim",
    )
    params = yaml.safe_load(text)
    params["constraints"].insert(0, "bridge_years() <= 1")  # make_candidate dropped the guard
    expr = params["helpers"]["_dial_claim_age"]["expr"]
    params["helpers"]["_dial_claim_age"]["expr"] = expr.replace("max(66.0,", f"max({floor},")
    return pinned(params) if pin else params


def test_count_once_divides_a_constraint_written_twice():
    params = {"constraints": ["a > 1", "b > 1", "a > 1"]}
    assert harness.count_once(params, {"a > 1": 8, "b > 1": 3}) == {"a > 1": 4, "b > 1": 3}


def test_a_key_dial_no_helper_can_reach_is_a_stop(defs, engine):
    """Trial: EC's ss_age was min(70.0, max(66.0, ...)) in the PS template (before
    _dial_claim_age), so no helper put it under 64. The acceptance move says so and stops (not
    "lower ss_age by about 4", which the trial applied to _dial_ret_age twice to no effect),
    and a constraint written twice rejects 100%, not 200%."""
    mine = ec_defs(defs)
    report = harness.measure(
        ec_candidate({"uniform_int": [58, 59]}, pin=True),
        "P1",
        engine=engine,
        definitions=mine,
        **FAST,
    )
    assert [f["check"] for f in report["failed"]] == ["acceptance"]
    assert report["next_moves"] == [
        'acceptance 0 < 0.05: "bridge_years() <= 1" rejects 100% (EC cause): ss_age cannot get '
        "below 64 (now 66): no drawn helper or field, drawn up to 10 whole numbers or twice its "
        "size past its range, puts it there in 200 unconstrained draws; ss_age is the field "
        "expression min(70.0, max(66.0, _dial_ret_age + 1 + _dial_claim_gap)): stop rule 3, "
        "report it to the owner"
    ]
    template = pinned(cells.load_template("PS"))
    assert harness.reach(template, mine["EC"].key_dial, first=("_dial_ret_age",)) is None
    assert harness.reach(template, defs["UB"].key_dial)["helper"] == "_dial_ret_age"


@pytest.mark.parametrize("cell", cells.CELLS)
def test_the_claim_age_dial_puts_an_early_claim_in_reach_of_every_template(defs, cell):
    """ss_age reads _dial_claim_age, so an early claim (ss_age < 64) is in reach of every cell
    template: helper inference picks the dial (an expression helper that equals ss_age, rho
    1), and the reach probe draws it inside ss_age's record-schema range (62-70) and finds it
    under 64. UB's bridge_years() still infers _dial_ret_age."""
    ec = ec_defs(defs)["EC"]
    template = cells.load_template(cell)
    key = harness._key_helper(ec, cell, template)
    assert key == {
        "helper": "_dial_claim_age",
        "source": "inferred",
        "rho": 1.0,
        "range": [66.0, 68.9],
    }
    assert harness._in_units(template, ec.key_dial, "_dial_claim_age")
    assert harness._domain(template, ec.key_dial, "_dial_claim_age") == (62.0, 70.0)
    assert harness._domain(template, ec.key_dial, "_dial_ret_age") is None
    found = harness.reach(template, ec.key_dial)
    assert found["helper"] == "_dial_claim_age" and found["window"] == [62.0, 66.0]
    assert found["info"] == {"kind": "expr", "lo": 66.0, "hi": 68.9, "integer": False}
    assert 62.0 <= found["band"][0] < found["band"][1] <= 64.0 and found["share"] > 0.3
    assert harness.reach(template, ec.key_dial, first=("_dial_ret_age",)) is not None
    if cell in ("PS", "PM"):
        assert harness._key_helper(defs["UB"], cell, template)["helper"] == "_dial_ret_age"


def test_a_move_on_an_ss_age_key_dial_sets_the_claim_age_dial_in_ss_age_units(defs, engine):
    """EC's P1 straight from the PS template (every dial healthy, its cause added): measure's
    move names _dial_claim_age with a range in ss_age's units, held inside the record
    schema's 62-70 (P1 sits past the line by the margin: 64 - 2 = 62, or 63 with healthy 65),
    and says the dial is now its expression. Once the range is set, the near-miss move puts
    the dial on the band itself."""
    cand = cells.make_candidate(
        "PS", None, ["ss_age < 64"], permutation="EC-1-PS", claim="early_claim"
    )
    for healthy, setting in ((66, "62"), (65, "62-63")):
        mine = ec_defs(defs, healthy=healthy)
        report = harness.measure(
            yaml.safe_load(cand), "P1", engine=engine, definitions=mine, **FAST
        )
        assert report["key_helper"]["helper"] == "_dial_claim_age"
        assert _moves(report)["acceptance"] == (
            'acceptance 0 < 0.05: "ss_age < 64" rejects 100% (EC cause) because ss_age sits on '
            f"the healthy side (p50 66.2; bad below 64): first set _dial_claim_age to {setting} "
            "(now 66-68.9 from its expression), so ss_age sits below 64"
        )
    set_ = cells.make_candidate(
        "PS",
        {"_dial_claim_age": {"uniform": [62.0, 63.9]}},
        ["ss_age < 64"],
        permutation="EC-3-PS",
        claim="early_claim",
    )
    run = harness._Run(mine["EC"], mine, "PS", "P3", engine, yaml.safe_load(set_))
    assert harness._band_on_helper(run, mine["EC"].key_dial, "_dial_claim_age", [64, 65]) == (
        "set _dial_claim_age to the near-miss band 64-65 (now 62-63.9)"
    )


def test_a_dial_no_draw_reaches_names_the_helper_a_probe_moves(defs, engine):
    """No key helper (EX without one, its last working age fixed at 64) and no draw under the
    62 line: the probe finds the helper that puts the dial there and names its range."""
    data = D.load_definition(EXAMPLE).model_dump()
    data["key_dial"]["helper"] = None
    mine = {**defs, "EX": D.Definition.model_validate(data)}
    cand = ex_candidate({"fixed": 64}, ["retirement_age() < 62"], perm="EX-1-WS")
    report = harness.measure(cand, "P1", engine=engine, definitions=mine, **FAST)
    assert "key_helper" not in report
    move = _moves(report)["acceptance"]
    assert move.endswith(
        "first set _dial_ret_age to 54-61 (now 64), where retirement_age() sits below 62 in 76% "
        "of 200 unconstrained draws"
    ), move


def test_a_cause_that_repeats_a_guard_is_a_cause_not_a_guard(defs, engine):
    """EC's cause bridge_years() <= 1 is also the template's guard of _dial_ret_age: with
    _dial_ret_age as EC's helper, it is classified as the cause, never as a guard to delete."""
    mine = ec_defs(defs, helper="_dial_ret_age")
    params = ec_candidate({"uniform_int": [61, 62]}, floor=62.0)
    run = harness._Run(mine["EC"], mine, "PS", "P1", engine, params)
    run.key = {"helper": "_dial_ret_age", "source": "definition"}
    run.guards = {
        "bridge_years() <= 1": ["_dial_ret_age", "_dial_claim_gap"],
        "retirement_age() >= 55": ["_dial_ret_age"],
    }
    assert harness._classify(run, "bridge_years() <= 1") == ("cause", None)
    assert harness._classify(run, "retirement_age() >= 55")[0] == "guard"


def test_a_leak_whose_quiet_rule_contradicts_a_cause_is_a_stop(defs, engine):
    """With the claim-age dial floored at 62, EC fires on claims at 62-63, and the light
    checker's ss_bridge fires in every draw. Its catalog rule ss_age >= 66 contradicts
    EC's cause ss_age < 64: the move stops instead of naming it."""
    mine = ec_defs(defs)
    report = harness.measure(
        ec_candidate({"uniform_int": [61, 62]}, floor=62.0),
        "P1",
        engine=engine,
        definitions=mine,
        **FAST,
    )
    assert report["leaks"]["ss_bridge"] == 1.0
    assert report["key_helper"]["helper"] == "_dial_claim_age"
    # the twin (the dial in 64-65) fails too; the report keeps the first moves that fit
    assert [f["check"] for f in report["failed"]][1] == "leak:ss_bridge"
    assert report["next_moves"][1] == (
        'ss_bridge fires 100% (max 30%): its quiet rule ss_age >= 66 contradicts "ss_age < '
        '64": stop rule 3, report ss_bridge 100% to the owner'
    )
    assert harness._contradicts(["ss_age < 64"], "ss_age >= 64") == "ss_age < 64"
    assert harness._contradicts(["ss_age <= 64"], "ss_age >= 64") is None
    assert harness._contradicts(["savings_rate() < 0.15"], "ss_age >= 66") is None


def ec_on_floor(defs, cell="PS"):
    """EC with a P1 success level, on one cell, and its P1 from the cell template with the
    claim-age dial fixed at 62, the floor of ss_age's 62-70 (the trial's PS round 3), its
    cause added and every template guard kept."""
    data = ec_defs(defs, helper="_dial_claim_age", healthy=65)["EC"].model_dump()
    data["levels"] = [{"metric": "success_probability", "stat": "p50", "max": 0.6, "slots": ["P1"]}]
    data.update(cells=[cell], slots={"P5": cell, "P8": "ss_age"})
    data["personas"] = [{"PS": "pre_retiree_single", "WS": "working_single"}[cell]]
    params = cells.load_template(cell)
    params.update(permutation=f"EC-1-{cell}", claim="early_claim")
    params["helpers"]["_dial_claim_age"] = {"fixed": 62}
    params["constraints"].append("ss_age < 64")
    return {**defs, "EC": D.Definition.model_validate(data)}, params


FLOOR = (
    "_dial_claim_age already draws ss_age at 62, the floor of its 62-70 in the record schema, "
    "so ss_age can go no further below 64"
)


def test_a_key_dial_at_its_fields_floor_gets_a_selector_never_a_move_past_it(defs, engine):
    """Trial (EC): with _dial_claim_age at 62 the fire and acceptance moves said "lower ss_age
    by about 1" (to 61, under the record schema's 62), and the level move "no key helper moves
    it". The fire move now names the outcome selector, the level move the stop, and no move
    leaves the field's range."""
    mine, params = ec_on_floor(defs)
    report = harness.measure(params, "P1", engine=engine, definitions=mine, **FAST)
    assert report["failed"][0]["check"] == "fire_rate"
    assert report["next_moves"][0] == (
        f"fire_rate 0.017 < 0.8; 100% of misses last to planning_year, and {FLOOR}: add the "
        "constraint median_depletion_year() <= birth_year + 94"
    )
    assert not any("lower ss_age" in m or "to 61" in m for m in report["next_moves"])
    run = harness._Run(mine["EC"], mine, "PS", "P1", engine, params)
    run.key = harness._key_helper(mine["EC"], "PS", params)
    assert harness._pinned(run, mine["EC"].key_dial, "_dial_claim_age") == FLOOR
    level = {"check": "level:success_probability.p50", "value": 0.71, "max": 0.6}
    assert harness._move_level(harness._Ctx(run, report, level)) == (
        f"success_probability.p50 = 0.71 is outside its level, and {FLOOR}: stop rule 3"
    )
    params["helpers"]["_dial_claim_age"] = {"uniform": [62.5, 63.5]}  # off the floor
    run = harness._Run(mine["EC"], mine, "PS", "P1", engine, params)
    assert harness._pinned(run, mine["EC"].key_dial, "_dial_claim_age") is None


def test_a_selector_the_floored_dial_cannot_meet_narrows_the_household(defs, engine):
    """Trial (EC WS): the selector at birth_year + 94 rejected 99% with the claim at 62, and
    the move asked for ss_age 61. It now names the household slice where the selector passes
    (stated, as on P2); the second isolation line it then trips (ES's savings_need_ratio(),
    not ES's key dial) names its feeder's passing band, or a stop when that band is a sliver,
    never _dial_spend moved up toward ES's line."""
    mine, params = ec_on_floor(defs, "WS")
    params["constraints"].append("median_depletion_year() <= birth_year + 94")
    report = harness.measure(params, "P1", engine=engine, definitions=mine, **FAST)
    assert report["next_moves"] == [
        'acceptance 0 < 0.05: "median_depletion_year() <= birth_year + 94" rejects 99% (outcome '
        f"selector): the draws with ss_age below 64 last, and {FLOOR}; it passes 2.9x as often "
        "at _dial_spend 0.71-0.74: draw _dial_spend from 0.71-0.74 (now 0.64-0.74) and add the "
        "header line \"# Narrowing, stated: _dial_spend 0.71-0.74 because 'median_depletion_year"
        "() <= birth_year + 94' passes there.\""
    ]
    params["helpers"]["_dial_spend"] = {"uniform": [0.71, 0.74]}
    report = harness.measure(params, "P1", engine=engine, definitions=mine, **FAST)
    move = report["next_moves"][0]
    assert '"savings_need_ratio() <= 0.42" rejects' in move and "(ES isolation): " in move
    assert "salary feeds it" in move and "set _dial_spend" not in move
    run = harness._Run(mine["EC"], mine, "WS", "P1", engine, params)
    es = defs["ES"].key_dial
    assert not harness._goes(run, es, "_dial_spend", (0.73, 0.76), "healthy")
    assert harness._goes(run, es, "_dial_spend", (0.65, 0.68), "healthy")


def test_a_catalog_quiet_edit_that_does_not_quiet_the_leak_is_not_offered(
    ws, defs, engine, monkeypatch
):
    """Trial (EC): income_floor_gap fired in 63-100% of early claims and the move said "fix
    annuity_ok at false", but that test's fix delays the claim to 70 first, so the draws with
    annuity_ok false fire it as often. A catalog edit whose draws fire at least 0.8 times the
    leak rate is dropped, and so is a constraint almost no draw holds (it would reject nearly
    all of them); with none left the move is a stop. Since the light checker credits
    earnings-test withholding back at FRA, the claimers who work to 65-67 fire it far less, so
    the move here narrows that household slice; with no slice left it is the stop. ES-2-PS-H,
    where annuity_ok false halves the leak, keeps that edit (the sweep's one failing
    candidate)."""
    mine, params = ec_on_floor(defs)
    params["helpers"]["_dial_claim_age"] = {"uniform": [62.0, 63.9]}
    run = harness._Run(mine["EC"], mine, "PS", "P1", engine, params)
    records, run.attempts, run.failures = harness._draw(params, 30, (1, 2))
    run.key = harness._key_helper(mine["EC"], "PS", params)
    harness._measure_records(run, records)
    rate = sum("income_floor_gap" in r["leaks"] for r in run.rows) / len(run.rows)
    idle, n = harness._quiet_share(run, "income_floor_gap", "fix annuity_ok at false")
    assert n >= harness.QUIET_ROWS and idle >= harness.QUIET_KEEP * rate
    assert harness._quiet_share(run, "income_floor_gap", "draw salary from 1-2") == (None, 0)
    check = {"check": "leak:income_floor_gap", "value": round(rate, 3), "max": 0.3}
    move = harness._move_leak(harness._Ctx(run, {}, check))
    assert "fix annuity_ok at false" not in move.split("leave it firing here")[0], move
    assert move.startswith(
        f"income_floor_gap fires {harness._pct(rate)} (max 30%): draw _dial_ret_age from 65-67 "
    )
    with monkeypatch.context() as m:
        m.setattr(harness, "_quiet_slice", lambda *a: None)
        move = harness._move_leak(harness._Ctx(run, {}, check))
    assert "the catalog's edits leave it firing here: fix annuity_ok at false" in move, move
    assert move.endswith(f"stop rule 3, report income_floor_gap {harness._pct(rate)} to the owner")
    es = yaml.safe_load((ws / "ES/PS-H_P2.yaml").read_text())
    es_run = harness._Run(defs["ES"], defs, "PS-H", "P2", engine, es)
    records, es_run.attempts, es_run.failures = harness._draw(es, 80, (1, 2, 3))
    harness._measure_records(es_run, records)
    most = sum("income_floor_gap" in r["leaks"] for r in es_run.rows) / len(es_run.rows)
    kept, n = harness._quiet_share(es_run, "income_floor_gap", "fix annuity_ok at false")
    assert n >= harness.QUIET_ROWS and kept < harness.QUIET_KEEP * most


# ---------------------------------------------------------------- autotune's scale validation


def ub_from_template(dial, extra=(), drop=("bridge_years() <= 1",)) -> dict:
    """UB's P1 from the PS cell template, as plan writes it, with the key helper ``dial``,
    ``extra`` constraints added and the guard ``drop`` deleted (hand repair step H2)."""
    ub = D.load_all()["UB"]
    text = cells.make_candidate(
        "PS", {"_dial_ret_age": dial}, [*ub.cause, *extra], permutation="UB-1-PS", claim=ub.id
    )
    params = yaml.safe_load(text)
    params["constraints"] = [c for c in params["constraints"] if c not in drop]
    return params


def test_cell_bounds_are_the_templates_own_age_and_year_bounds():
    params = ub_from_template({"uniform_int": [55, 58]})
    bounds = harness.cell_bounds("PS", params["constraints"])
    assert "age(2026) >= 55 and age(2026) <= 63" in bounds
    assert "retirement_year >= 2026 and retirement_year <= 2031" in bounds
    assert not any("guard" in c or c.startswith("retirement_age()") for c in bounds)
    assert harness.cell_bounds("PS", ["bridge_years() >= 3"]) == []  # only bounds it holds
    assert harness.cell_bounds("XX", params["constraints"]) == []


def test_step_h1_keeps_the_household_in_its_cell(defs):
    """Validation (UB from the PS template): step H1 set _dial_ret_age to 51-54, which puts
    every household under the PS cell's age 55; it now moves the dial only as far as the cell
    allows (55-58)."""
    from benchmark.scenario_kit import tools

    params = ub_from_template({"choice": [64, 65, 66, 67]}, drop=())
    (option,) = tools.step6_options(defs["UB"], defs, "PS", params)
    assert option == [
        {
            "op": "set",
            "name": "_dial_ret_age",
            "spec": {"uniform_int": [55, 58]},
            "comment": "# UB key dial (line 3)",
        }
    ]


def test_a_cell_bound_is_never_deleted(engine):
    """Validation (UB): with the dial under the cell's ages, the acceptance move deleted "age
    (2026) >= 55 and age(2026) <= 63". The cell's own bound is never deleted: here the key
    helper feeds it, so the move is a stop."""
    params = ub_from_template({"uniform_int": [51, 54]})
    report = harness.measure(params, "P1", engine=engine, **FAST)
    (move,) = report["next_moves"][:1]
    assert '"age(2026) >= 55 and age(2026) <= 63" rejects 100%' in move
    assert "the PS cell's own bound, which no move deletes" in move
    assert move.endswith("stop rule 3, report it to the owner")
    assert report["next_edits"][0] == [[{"op": "stop", "rule": 3, "reason": move}]]


def test_a_dial_at_the_cells_edge_is_a_stop_not_a_shift_in_the_dials_units(engine):
    """Validation (UB round 5): with _dial_ret_age at the cell's edge (55-58) the selector's
    acceptance move said "raise bridge_years() by about 2" and shifted _dial_ret_age up by 2,
    the wrong way and in bridge_years() units; rounds 5 and 6 then swung it back and forth. A
    helper that cannot take the dial further inside the cell is a stop."""
    sel = [
        "median_depletion_year() <= claim_year() + 4",
        "median_depletion_year() >= birth_year + 72",
    ]
    params = ub_from_template({"uniform_int": [55, 58]}, sel)
    report = harness.measure(params, "P1", engine=engine, **FAST)
    move = report["next_moves"][0]
    assert move.startswith('acceptance 0 < 0.05: "median_depletion_year() <= claim_year() + 4"')
    assert "_dial_ret_age already draws 55-58, the edge of where it keeps " in move
    assert move.endswith(
        "the household would leave its PS cell: stop rule 3, report it to the owner"
    )
    assert "raise bridge_years()" not in " ".join(report["next_moves"])


def test_a_lower_depletion_bound_is_raised_and_a_held_screen_form_tightened():
    """Validation (UB): the fire move added a new lower bound each round (+66, +67, +63, +68)
    and re-added a screen form the candidate held. The binding lower bound is raised in place,
    and a held screen form is tightened by how far the engine's depletion lies past it."""
    held = [
        "median_depletion_year() >= birth_year + 66",
        "median_depletion_year() > birth_year + 70",
        "median_depletion_year() <= birth_year + 90",
    ]
    assert harness._lower_selector(held) == (held[1], 70.0)
    assert harness._lower_selector(held[2:]) is None

    def row(year):
        return {"rec": {"birth_year": 1960, "planning_year": 2055}, "base": Year(year)}

    rows = [row(y) for y in (2052, 2053, 2054, None, 2049)]
    assert harness._tighten(held[2], rows) == ("median_depletion_year() <= birth_year + 86", 3.5)
    assert harness._tighten(held[0], [row(2020)]) == (
        "median_depletion_year() >= birth_year + 72",
        6.0,
    )
    assert harness._tighten("retirement_age() >= 55", rows) is None
    assert harness._tighten(held[2], [row(2040)]) is None  # nothing fails it
    # Validation (UB PM): once tightened, the screen form is still held, so the move tightens
    # it again rather than adding the original form back.
    screen = "median_depletion_year() <= claim_year() + 5"
    tightened = ["retirement_age() >= 55", "median_depletion_year() <= claim_year() + 4"]
    assert harness._held_screen(tightened, screen) == tightened[1]
    assert harness._held_screen([*tightened, screen], screen) == screen
    assert harness._held_screen(tightened[:1], screen) is None
    assert harness._held_screen(tightened, None) is None


class Year:
    def __init__(self, year):
        self.depletion_year = year


def test_an_engine_that_breaks_the_protocol_is_not_the_candidates_fault(ws):
    """Validation: with an engine whose end_balances are empty, the move blamed the candidate.
    It now names the engine and is a stop that is not a hand repair."""
    from benchmark.scenario_kit.test_engine import FakeEngine

    params = yaml.safe_load((ws / "LB/WS_P1.yaml").read_text())
    report = harness.measure(params, "P1", engine=FakeEngine(), **FAST)
    assert report["failed"] == [{"check": "errors", "value": 60, "max": 0}]
    (move,) = report["next_moves"]
    assert move.startswith(
        "the engine fake 0 returned an Evaluation whose end_balances lack 'pre', 'roth', "
        "'taxable', 'hsa', 'inherited' on 60 draws: the candidate is not at fault"
    )
    assert report["next_edits"] == [[[{"op": "stop", "rule": None, "reason": move}]]]


def test_the_partners_isolation_in_a_p7_is_deleted(ws, defs, engine):
    """Validation (ES-7-PS from P1): P7 kept UB's guard "bridge_years() <= 1" and the
    acceptance move called it a UB cause. A constraint that keeps the composite's partner
    healthy is deleted."""
    params = yaml.safe_load((ws / "ES/PS_P7.yaml").read_text())
    params["constraints"].append("bridge_years() <= 1")
    report = harness.measure(params, "P7", engine=engine, **FAST)
    assert report["next_moves"][0] == (
        'acceptance 0 < 0.05: "bridge_years() <= 1" rejects 100% (UB isolation): the composite '
        "needs UB's cause: delete it"
    )
    assert report["next_edits"][0] == [[{"op": "delete_constraint", "expr": "bridge_years() <= 1"}]]
    ub = defs["UB"]
    assert harness._keeps_healthy(ub, "bridge_years() <= 2")
    assert not harness._keeps_healthy(ub, "bridge_years() <= 4")
    assert not harness._keeps_healthy(ub, "bridge_years() >= 3")


def test_a_ratio_key_helper_never_goes_below_zero(ws, defs, engine):
    """Rebuild after the validation (LB PM from the template, max_rounds 10): the fire move set
    _dial_bal to -0.114 to 0.036, a negative balance. A helper in the units of a dial that is
    never negative stops at 0: it moves down to 0 once, then the move is a stop."""
    lb = defs["LB"]
    kd = lb.key_dial
    params = lb_p1(ws, {"_bal": {"uniform": [0.05, 0.2]}})
    run = harness._Run(lb, defs, "WS", "P1", engine, params)
    moved = harness._helper_range(run, kd, "_bal", "bad", None, "P1", shift=-0.2)
    assert moved is not None and moved[1] == (0.0, 0.15), moved
    params = lb_p1(ws, {"_bal": {"uniform": [0.0, 0.15]}})
    run = harness._Run(lb, defs, "WS", "P1", engine, params)
    run.key = {"helper": "_bal"}
    assert harness._helper_range(run, kd, "_bal", "bad", None, "P1", shift=-0.2) is None
    assert run.blocked == "_bal already draws 0-0.15, from balance_ratio()'s floor 0"
    ctx = harness._Ctx(run, {}, {"check": "fire_rate", "value": 0.5, "min": 0.8})
    move = harness._key_to_bad(ctx, shift=-0.2)
    assert move == f"{run.blocked}: stop rule 3, report it to the owner"
