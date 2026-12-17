"""Checks for autotune, the tuning loop in code (DESIGN.md, "Autotune"): EX's two cells from
plan pass P1 to P3 with the rounds recorded, an unpacked committed cell takes 0 rounds and keeps
its files, ES-2-PS-H's leak is fixed in a copy, a definition change ends a slot as not_built
with its stop rule, max_rounds is respected and a later call carries on, two runs write the
same files and rows, the stop rules and the or-rule read as SKILL.md says, and the quoted move
texts of references/tuning.md ("Hand repair") are the harness's. Every run is in a temporary
workspace. Run with: python3 -m pytest benchmark/scenario_kit/test_autotune.py
"""

import hashlib
import json
import re
import shutil
from pathlib import Path

import pytest
import yaml

from benchmark.scenario_kit import autotune as A
from benchmark.scenario_kit import cli, edits, tools
from benchmark.scenario_kit import definition as D
from benchmark.scenario_kit.engine import ENV_VAR

SKILL = D.SKILL_DIR.parent / "scenario-spec-builder"
EX_YAML = SKILL / "examples" / "EX.yaml"
KIT = Path(tools.__file__).parent

# EX from plan, per cell: rounds per slot (P1, P2, P3) and P1's round line.
EX_ROUNDS = {"WS": [1, 0, 0], "WM": [1, 0, 0]}
EX_ROUND_LINE = {
    "WS": "# Round 1 (P1): fire_rate 0.667 vs min 0.8: set _dial_ret_age to 55-58 (was 58-61).",
}


def shas(folder: Path) -> dict:
    return {
        str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(folder.rglob("*.yaml"))
    }


def rows_without_seconds(out: dict) -> dict:
    return {k: v for k, v in out.items() if k != "seconds"}


def header(text: str) -> list[str]:
    """A file's header lines with autotune's wrapped lines joined."""
    return [A._joined(g) for g in A._groups(A._split(text)[0])]


@pytest.fixture(scope="module")
def scen(tmp_path_factory):
    """The scenarios folder with the EX example added."""
    out = tmp_path_factory.mktemp("scenarios")
    for p in D.SCENARIO_DIR.glob("*.yaml"):
        shutil.copy(p, out / p.name)
    shutil.copy(EX_YAML, out / "EX.yaml")
    return out


def planned(tmp_path_factory, scen, name="work") -> Path:
    root = tmp_path_factory.mktemp(name)
    assert tools.plan("EX", work=str(root), scenarios=str(scen))["ok"]
    return root


@pytest.fixture(scope="module")
def ex(tmp_path_factory, scen):
    """EX planned, then autotune once per cell."""
    root = planned(tmp_path_factory, scen)
    outs = {c: tools.autotune("EX", c, work=str(root), scenarios=str(scen)) for c in EX_ROUNDS}
    return root, outs


def test_ex_from_plan_passes_p1_to_p3(ex):
    root, outs = ex
    for cell, out in outs.items():
        assert list(out)[0] == "ok" and list(out)[-1] == "next"
        assert json.loads(json.dumps(out)) == out
        assert out["ok"], out
        rows = out["rows"]
        assert [r["slot"] for r in rows] == ["P1", "P2", "P3"]
        assert [r["status"] for r in rows] == ["pass"] * 3
        assert [r["rounds"] for r in rows] == EX_ROUNDS[cell]
        for r in rows:
            assert set(r) >= {"fire", "outcome", "acceptance", "leaks", "rides_along", "report"}
            assert (root / r["report"]).exists()
        assert out["prose"] == [f"EX/{cell}_P1.yaml: the Household line (TODO prose)"]
        assert out["next"].startswith("write the header lines prose names in words (SKILL")
        assert out["log"] == f"EX/reports/{cell}_autotune.json"
    for cell in EX_ROUNDS:  # every line autotune writes is wrapped at 96
        for n in (1, 2, 3):
            raw = (root / f"EX/{cell}_P{n}.yaml").read_text().split("permutation:")[0]
            for line in raw.splitlines():
                if line.startswith(A._OWNED + ("# Isolation:", "# Round", A._CONT)):
                    assert len(line) <= A.WIDTH, line
    head = header((root / "EX/WS_P1.yaml").read_text())
    assert head[0] == "# EX-1-WS  early_exit, working single, P1 textbook."
    assert head[1].startswith("# Household: TODO prose")
    assert head[2] == "# Key dial: _dial_ret_age 55-58 (retirement_age() under 62)."
    assert head[3] == "# Selector: none."
    assert head[4].startswith("# Isolation: the WS template's other guards kept; ")
    deleted = '"bridge_years() <= 1" (guard _dial_ret_age) deleted after sample: it rejected'
    assert deleted in head[4]
    assert head[5].startswith("# Measured (measure, mccheck_lite 2, 80 draws x 3 seeds): fire ")
    assert "twin outcome" in head[5] and head[6].startswith("# Leaks: shortfall_risk 1 (listed)")
    assert head[7].startswith("# Limitation: ") and head[-1] == EX_ROUND_LINE["WS"]
    assert "Dials:" not in "\n".join(head)  # plan's lines are replaced
    p2 = (root / "EX/WS_P2.yaml").read_text().split("permutation:")[0]
    assert p2.startswith("# EX-2-WS  early_exit, P2 borderline, derived from WS_P1.yaml by derive.")
    assert "\n# Measured (measure, " in p2 and "twin" not in p2 and "\n# Leaks: " in p2
    assert "# Leaks: shortfall_risk 0.996 (listed)" in p2
    # P3's label does not list P1's secondaries; measure allows them through P1 (defect: P3
    # Leaks said "(listed)").
    p3 = header((root / "EX/WS_P3.yaml").read_text())
    leaks = next(x for x in p3 if x.startswith("# Leaks: "))
    assert leaks.startswith("# Leaks: shortfall_risk 0.692 (P1 lists it; not on this slot's label)")
    log = json.loads((root / outs["WS"]["log"]).read_text())
    p1 = log["entries"][0]
    assert p1["start"] == "plan" and p1["step6"][0]["name"] == "_dial_ret_age"
    assert p1["step7"][0]["ops"] == [{"op": "delete_constraint", "expr": "bridge_years() <= 1"}]
    one = p1["rounds"][0]
    assert (one["check"], one["value"], one["option"], one["after"]) == (
        "fire_rate",
        0.667,
        0,
        0.988,
    )
    assert one["ops"] == [{"op": "set", "name": "_dial_ret_age", "spec": {"uniform_int": [55, 58]}}]
    assert [e["start"] for e in log["entries"][1:]] == ["derived", "derived"]
    assert log["rows"] == outs["WS"]["rows"]
    assert set(log["files"]) == {f"EX/WS_P{n}.yaml" for n in (1, 2, 3)}


def test_two_runs_write_the_same_files_and_rows(ex, tmp_path_factory, scen):
    root, outs = ex
    again = planned(tmp_path_factory, scen, "again")
    out = tools.autotune("EX", "WS", work=str(again), scenarios=str(scen))
    assert rows_without_seconds(out) == rows_without_seconds(outs["WS"])
    first = {k: v for k, v in shas(root / "EX").items() if k.startswith("WS")}
    assert {k: v for k, v in shas(again / "EX").items() if k.startswith("WS")} == first
    log = "reports/WS_autotune.json"
    assert (again / "EX" / log).read_text() == (root / "EX" / log).read_text()


def test_a_second_call_on_tuned_files_changes_nothing(ex, scen):
    root, outs = ex
    before = shas(root / "EX")
    out = tools.autotune("EX", "WM", work=str(root), scenarios=str(scen))
    assert out["ok"] and "prose" not in out
    assert [r["rounds"] for r in out["rows"]] == EX_ROUNDS["WM"]  # the header's round lines
    assert shas(root / "EX") == before
    log = json.loads((root / "EX/reports/WM_autotune.json").read_text())
    assert [e["start"] for e in log["entries"]] == ["existing"] * 3
    assert all(e["rounds"] == [] for e in log["entries"])


def test_an_unpacked_committed_cell_takes_no_round(tmp_path):
    assert tools.unpack("LB", work=str(tmp_path))["ok"]
    before = shas(tmp_path / "LB")
    out = tools.autotune("LB", "WS", work=str(tmp_path))
    assert out["ok"] and [r["rounds"] for r in out["rows"]] == [0, 0, 0], out
    assert [r["status"] for r in out["rows"]] == ["pass"] * 3 and "prose" not in out
    assert shas(tmp_path / "LB") == before  # an unpacked file it did not edit stays as it is


def test_es_ps_h_p2_leak_is_repaired_in_a_copy(tmp_path):
    """ES-2-PS-H (committed) fails on income_floor_gap 0.304 vs max 0.3; autotune fixes it in a
    scratch copy in one round and writes its notes, or stops with the leak in its reason."""
    assert tools.unpack("ES", work=str(tmp_path))["ok"]
    out = tools.autotune("ES", "PS-H", slots="P2", work=str(tmp_path))
    (row,) = out["rows"]
    text = (tmp_path / "ES/PS-H_P2.yaml").read_text()
    if row["status"] == "pass":
        assert row["rounds"] == 1 and row["leaks"]["income_floor_gap"] < 0.3
        said = "# Round 1 (P2): leak:income_floor_gap 0.304 at or over max 0.3: set annuity_ok to "
        assert said in text
        assert "\n# Measured (measure, " in text and out["prose"][0].startswith("ES/PS-H_P2.yaml")
    else:
        assert row["status"] == "not_built" and "income_floor_gap" in row["reason"]
        assert f"# NOT BUILT: {row['reason']}" in text


@pytest.fixture(scope="module")
def no_secondary(tmp_path_factory, scen):
    """EX without its shortfall_risk secondary: the leak can only be listed (a definition
    change), so the move is a stop."""
    out = tmp_path_factory.mktemp("scen_variant")
    for p in scen.glob("*.yaml"):
        shutil.copy(p, out / p.name)
    text = (out / "EX.yaml").read_text()
    (out / "EX.yaml").write_text(text.replace("  - {id: shortfall_risk, expected: present}\n", ""))
    return out


def test_a_definition_change_ends_the_slot_with_stop_rule_3(tmp_path_factory, no_secondary):
    root = planned(tmp_path_factory, no_secondary, "variant")
    out = tools.autotune("EX", "WS", work=str(root), scenarios=str(no_secondary))
    assert not out["ok"]
    p1, p2, p3 = out["rows"]
    assert p1["status"] == "not_built" and p1["rounds"] == 1
    assert p1["reason"].startswith("stop rule 3: shortfall_risk fires 100% (max 30%): ")
    assert p1["rule"] == 3
    assert "stop rule 3, report shortfall_risk 100% to the owner" in p1["reason"]
    assert p1["report"] == "EX/reports/WS_P1.json" and p1["leaks"]["shortfall_risk"] == 1.0
    assert p2 == {"cell": "WS", "slot": "P2", "status": "not_reached", "reason": "P1 is not built"}
    assert p3["status"] == "not_reached" and not (root / "EX/WS_P2.yaml").exists()
    text = (root / "EX/WS_P1.yaml").read_text()
    head = [x for x in header(text) if x]
    assert head[-1] == f"# NOT BUILT: {p1['reason']}" and head[-2].startswith("# Round 1 (P1)")
    assert A.not_built_reason(text) == p1["reason"]
    assert out["next"].startswith("report WS P1's reason to the owner and mark EX WS NOT BUILT")
    log = json.loads((root / out["log"]).read_text())
    assert log["entries"][0]["rule"] == 3 and log["entries"][0]["status"] == "not_built"
    # Validation: a second call tuned past the NOT BUILT line. It is not_built again, with the
    # same reason and no round, and the log keeps both calls.
    before = shas(root / "EX")
    again = tools.autotune("EX", "WS", work=str(root), scenarios=str(no_secondary))
    p1_again = again["rows"][0]
    assert p1_again["status"] == "not_built" and p1_again["reason"] == p1["reason"]
    assert p1_again["rule"] == 3 and p1_again["rounds"] == 1
    assert p1_again["leaks"] == p1["leaks"] and shas(root / "EX") == before
    log = json.loads((root / out["log"]).read_text())
    assert log["entries"][0]["earlier"] is True and log["entries"][0]["rounds"] == []
    assert [c["rows"] for c in log["earlier"]] == [out["rows"]]


def test_max_rounds_is_respected_and_a_later_call_carries_on(tmp_path_factory, scen):
    root = planned(tmp_path_factory, scen, "limit")
    out = tools.autotune("EX", "WS", slots="P1", max_rounds=0, work=str(root), scenarios=str(scen))
    (row,) = out["rows"]
    assert row["status"] == "not_built" and row["rounds"] == 0
    assert row["reason"].startswith("stop rule 1: 0 rounds without a pass (the limit is 0); ")
    text = (root / "EX/WS_P1.yaml").read_text()
    assert "# Round" not in text and "_dial_ret_age: {uniform_int: [58, 61]}" in text  # step 6
    assert "# NOT BUILT: stop rule 1" in text
    # Validation: step H1 was done again when the key helper had no "key dial" comment (a
    # definition helper the template lacks), and a plan header lost its stated lines. Here the
    # comment is gone and the agent states a narrowing before the next call.
    text = text.replace("  # EX key dial (line 62)", "")
    stated = "# Narrowing, stated: _dial_spend 0.64-0.74 because the template draws it there."
    lines = text.splitlines()
    lines.insert(1, stated)
    (root / "EX/WS_P1.yaml").write_text("\n".join(lines) + "\n")
    # The default limit: step 6 is not done again, the round is round 1, NOT BUILT goes.
    out = tools.autotune("EX", "WS", slots=["P1"], work=str(root), scenarios=str(scen))
    assert out["ok"] and out["rows"][0]["rounds"] == 1
    text = (root / "EX/WS_P1.yaml").read_text()
    assert EX_ROUND_LINE["WS"] in text and "NOT BUILT" not in text
    assert text.startswith("# EX-1-WS  early_exit, working single, P1 textbook.\n")
    head = header(text)
    assert stated in head and head.index(stated) == head.index("# Selector: none.") + 2
    log = json.loads((root / out["log"]).read_text())
    assert "step6" not in log["entries"][0] and log["entries"][0]["start"] == "plan"
    assert len(log["earlier"]) == 1 and log["earlier"][0]["entries"][0]["step6"]


def test_slots_and_errors(ex, scen):
    root, _outs = ex
    kw = dict(work=str(root), scenarios=str(scen))
    bad = tools.autotune("EX", "WS", slots="P5", **kw)
    assert bad["ok"] is False and "not P5" in bad["error"] and "P1" in bad["next"]
    p7 = tools.autotune("EX", "WS", slots="P7", **kw)
    assert p7["ok"] is False and "no composite" in p7["error"]
    assert tools.autotune("EX", "XX", **kw)["ok"] is False
    assert A._slots(tools._definition("ES", None)[0], "PS", None) == ["P1", "P2", "P3", "P7"]
    assert A._slots(tools._definition("ES", None)[0], "PS", "3,p2") == ["P2", "P3"]


def test_the_cli_runs_autotune(ex, scen, monkeypatch, capsys):
    root, outs = ex
    monkeypatch.setenv(tools.WORK_ENV, str(root))
    monkeypatch.setenv(tools.SCENARIOS_ENV, str(scen))
    code = cli.main(["autotune", "EX", "WS", "--slots", "P2,P3", "--max-rounds", "8"])
    out = json.loads(capsys.readouterr().out)
    assert code == 0 and out["rows"] == outs["WS"]["rows"][1:]
    assert cli.main(["autotune", "EX", "WS", "--slots", "P8"]) == 1


# ---------------------------------------------------------------- the rules, one by one


def failed(check: str, value: float, **bound) -> dict:
    return {"check": check, "value": value, **(bound or {"min": 0.8})}


TWO = [
    [{"op": "set", "name": "_dial_x", "spec": {"uniform": [1, 2]}}],
    [{"op": "add_constraint", "expr": "a >= 1"}],
]
ONE = [[{"op": "shift", "name": "_dial_y", "by": 1}]]


def rules(report, history, tried=(), applied=(), spent=None, options=TWO):
    """Run the stop rules with ``tried`` and ``applied`` keyed on ``options``' move."""
    key = A._move_key(options)
    check = report["failed"][0]["check"]
    tried = A.defaultdict(set, {(check, key): set(tried)} if tried else {})
    applied = A.defaultdict(list, {(check, key): list(applied)} if applied else {})
    A._Cell._stop_rules(report, history, tried, applied, spent or A.Counter(), key, options)


def test_stop_rule_2_needs_three_rounds_and_both_options_of_one_move():
    report = {"failed": [failed("fire_rate", 0.5)]}
    history = [{"fire_rate": v} for v in (0.4, 0.45, 0.5)]
    rules(report, history, tried={0}, applied=[1, 2, 3])  # one option tried: carry on
    with pytest.raises(A._Stop) as e:
        rules(report, history, tried={0, 1}, applied=[2, 3])
    assert e.value.rule == 2 and e.value.reason == (
        "stop rule 2: fire_rate failed 3 rounds in a row (0.4, 0.45, 0.5 vs min 0.8) and both "
        "options of its move were tried (rounds 2, 3)"
    )
    # a move with one option: tried once is all its options (and the grammar is singular)
    with pytest.raises(A._Stop) as e:
        rules(report, history, tried={0}, applied=[3], options=ONE)
    assert e.value.reason.endswith("and the only option of its move was tried (round 3)")
    # two rounds in a row only: carry on
    rules(report, history[:2], tried={0, 1}, applied=[1, 2])


def test_stop_rule_2_counts_one_move_not_the_check():
    """Defect: options of different moves for the same check were counted together (EC PS
    round 4 claimed "its only option of its move were tried" after two other moves)."""
    report = {"failed": [failed("fire_rate", 0.5)]}
    history = [{"fire_rate": v} for v in (0.4, 0.45, 0.5)]
    key_two, key_one = A._move_key(TWO), A._move_key(ONE)
    assert key_two != key_one
    tried = A.defaultdict(set, {("fire_rate", key_two): {0, 1}})
    applied = A.defaultdict(list, {("fire_rate", key_two): [1, 2]})
    # the next move is ONE's, never applied: carry on
    A._Cell._stop_rules(report, history, tried, applied, A.Counter(), key_one, ONE)
    # numbers in a move do not make it another move
    moved = [[{"op": "set", "name": "_dial_x", "spec": {"uniform": [3, 4]}}], TWO[1]]
    assert A._move_key(moved) == key_two
    shifted = [[{"op": "replace_constraint", "old": "x <= 70", "new": "x <= 72"}]]
    assert A._move_key(shifted) == A._move_key(
        [[{"op": "replace_constraint", "old": "x <= 72", "new": "x <= 74"}]]
    )


def test_stop_rule_4_comes_before_stop_rule_2():
    """Defect: rule 2 was checked first and named the wrong rule for acceptance."""
    acc = {"failed": [failed("acceptance", 0.01, min=0.05)]}
    history = [{"acceptance": v} for v in (0.03, 0.02, 0.01)]
    rules(acc, history[:1], spent=A.Counter(acceptance=1))
    with pytest.raises(A._Stop) as e:
        rules(acc, history, tried={0, 1}, applied=[1, 2], spent=A.Counter(acceptance=2))
    assert e.value.rule == 4 and e.value.reason == (
        "stop rule 4: acceptance 0.01 vs min 0.05 after 2 rounds of its moves"
    )


def test_the_level_rule_and_leak_wording():
    level = {"failed": [failed("level:depletion_age.p50", 70, max=60)]}
    with pytest.raises(A._Stop) as e:
        rules(level, [{}] * 2, spent=A.Counter({"level:depletion_age.p50": 2}))
    assert e.value.rule == 3 and "still outside after 2 rounds of its moves" in e.value.reason
    assert e.value.reason.startswith("stop rule 3: ")
    leak = {"failed": [failed("leak:shortfall_risk", 0.3, max=0.3)]}
    with pytest.raises(A._Stop) as e:
        rules(leak, [{"leak:shortfall_risk": 0.3}] * 3, tried={0}, applied=[3], options=ONE)
    assert "(0.3, 0.3, 0.3 at or over max 0.3)" in e.value.reason  # never reads like a pass
    assert A._said(leak["failed"][0]) == "leak:shortfall_risk 0.3 at or over max 0.3"
    assert A._said(failed("fire_rate", 0.5)) == "fire_rate 0.5 vs min 0.8"


def test_rule_3_reasons_start_with_the_rule():
    assert A._rule3("x: stop rule 3, report it") == "stop rule 3: x: stop rule 3, report it"
    assert A._rule3("stop rule 3: x") == "stop rule 3: x"


def test_the_or_rule_is_per_move():
    """Defect: the or-rule was applied per check, so it alternated between moves (LB PS
    swung _dial_bal and never reached the depletion window)."""
    stalled = {"stalled": [{"check": "fire_rate", "was": 0.5, "now": 0.52}]}
    key = A._move_key(TWO)
    assert A.or_rule(TWO, ("fire_rate", key, 0), "fire_rate", stalled) == 1
    assert A.or_rule(TWO, ("fire_rate", key, 0), "fire_rate", {}) == 0  # it moved: first again
    assert A.or_rule(TWO, ("fire_rate", key, 1), "fire_rate", stalled) == 0
    assert A.or_rule(TWO, ("acceptance", key, 0), "fire_rate", stalled) == 0
    assert A.or_rule(TWO[:1], ("fire_rate", A._move_key(TWO[:1]), 0), "fire_rate", stalled) == 0
    assert A.or_rule(TWO, None, "fire_rate", stalled) == 0
    other = [[{"op": "shift", "name": "_dial_bal", "by": 0.1}], TWO[1]]
    assert A.or_rule(other, ("fire_rate", key, 0), "fire_rate", stalled) == 0  # another move


def test_a_stop_option_gives_way_to_an_edit():
    """Rebuild after the validation (LB PM, round 9): the move was "_dial_bal already draws
    0-0.15, from balance_ratio()'s floor 0: stop rule 3 ...; or add the constraint ...", and
    autotune stopped on the first option. A stop is the only move left only when no option
    edits the file."""
    stop = [{"op": "stop", "rule": 3, "reason": "x"}]
    add = [{"op": "add_constraint", "expr": "a >= 1"}]
    assert A._not_a_stop([stop, add], 0) == 1
    assert A._not_a_stop([add, stop], 0) == 0
    assert A._not_a_stop([stop], 0) == 0
    assert A._not_a_stop([stop, stop], 1) == 1


def ex_cell(scen, root: Path, cell="WS", code="EX") -> "A._Cell":
    defn, defs = tools._definition(code, str(scen) if scen else None)
    return A._Cell(defn, defs, cell, root, 80, 8, str(root), str(scen) if scen else None, False)


def test_a_widening_past_the_template_is_stated(ex, scen, tmp_path):
    """Validation: "draw target_asset_mix from 5-6" (the WS template draws 3-5) was applied
    with no Widening line and no prose item."""
    root, _outs = ex
    path = tmp_path / "EX" / "WS_P1.yaml"
    path.parent.mkdir()
    path.write_text((root / "EX/WS_P1.yaml").read_text())
    cell = ex_cell(scen, tmp_path)
    option = [{"op": "set", "name": "target_asset_mix", "spec": {"uniform_int": [5, 6]}}]
    new = edits.apply_ops(path, option, work=tmp_path)
    out = cell._widening("P1", path, option, new, 2, "leak:income_floor_gap")
    line = (
        "# Widening, stated: target_asset_mix 5-6, past the WS template's 3-5, because round "
        "2's leak:income_floor_gap move draws it there."
    )
    assert line in out.splitlines() and option[-1] == {"op": "header", "line": line}
    assert cell.prose == [
        "EX/WS_P1.yaml: round 2 draws target_asset_mix from 5-6, past the WS template's 3-5: "
        "say so in a sentence of notes.md's prose (SKILL step 9)"
    ]
    # stated once; a key dial or a draw inside the template's range is not a widening
    path.write_text(out)
    again = [{"op": "set", "name": "target_asset_mix", "spec": {"uniform_int": [5, 7]}}]
    new = edits.apply_ops(path, again, work=tmp_path)
    assert cell._widening("P1", path, again, new, 3, "fire_rate") == new and len(again) == 1
    inside = [{"op": "set", "name": "target_asset_mix", "spec": {"uniform_int": [3, 4]}}]
    new = edits.apply_ops(path, inside, work=tmp_path)
    assert cell._widening("P1", path, inside, new, 4, "fire_rate") == new
    dial = [{"op": "set", "name": "_dial_ret_age", "spec": {"uniform_int": [40, 45]}}]
    new = edits.apply_ops(path, dial, work=tmp_path)
    assert cell._widening("P1", path, dial, new, 5, "fire_rate") == new and len(cell.prose) == 1


def test_a_derive_that_stops_is_stop_rule_3():
    """Validation: a derive error whose next is "stop rule 3" was reported as a hand repair."""
    out = {"ok": False, "error": "no P2 band", "next": "stop rule 3: report it to the owner"}
    with pytest.raises(A._Stop) as e:
        A._Cell._derived(None, "P2", out, "derive EX WS P2")
    assert e.value.rule == 3 and e.value.reason == (
        "stop rule 3: derive EX WS P2 wrote nothing (no P2 band); stop rule 3: report it to the "
        "owner"
    )
    with pytest.raises(A._Stop) as e:
        A._Cell._derived(None, "P2", {"ok": False, "error": "x", "next": "fix P1"}, "derive")
    assert e.value.rule is None and e.value.reason.startswith("hand repair: derive wrote nothing")
    A._Cell._derived(None, "P2", {"ok": True}, "derive")


def test_p1_comments_do_not_derive_p2_and_p3_again(ex, scen, tmp_path):
    """Validation: P1's sha covered its comments, so writing the Household prose derived P2
    and P3 again (and copied P7 again). ``from`` is P1's content: a header edit keeps them."""
    root, _outs = ex
    text = (root / "EX/WS_P1.yaml").read_text()
    prose = text.replace(
        "# Household: TODO prose: what the WS cell draws, in words, with its ranges.",
        "# Household: a working single, 30 to 50, retiring at 55 to 58.",
    )
    assert prose != text and A._content_sha(prose) == A._content_sha(text)
    assert A._sha(prose) != A._sha(text)
    work = tmp_path / "w"
    shutil.copytree(root, work)
    (work / "EX/WS_P1.yaml").write_text(prose)
    before = shas(work / "EX")
    out = tools.autotune("EX", "WS", slots="P2,P3", work=str(work), scenarios=str(scen))
    assert out["ok"] and [r["rounds"] for r in out["rows"]] == [0, 0]
    log = json.loads((work / out["log"]).read_text())
    assert [e["start"] for e in log["entries"]] == ["existing", "existing"]
    assert shas(work / "EX") == before


def test_dial_words_say_the_line_is_included():
    """Validation: the P7 header said "bridge_years() above 3" for a line that is bad."""
    defs = tools._definition("UB", None)[1]
    assert A._dial_words(defs["UB"].key_dial) == "bridge_years() above 3 (3 included)"
    assert A._dial_words(defs["LB"].key_dial) == "balance_ratio() below 0.75"


def test_derive_lines_a_round_changed_are_named_for_prose(ex, scen):
    """Validation: derive's header lines went stale after P2/P3 rounds and nothing said so."""
    root, _outs = ex
    cell = ex_cell(scen, root)
    cell.key = "_dial_ret_age"
    mine = [
        {"round": 1, "ops": [{"op": "set", "name": "_dial_ret_age"}]},
        {"round": 2, "ops": [{"op": "add_constraint", "expr": "x >= 1"}]},
    ]
    assert cell._derive_stale(root / "EX/WS_P2.yaml", mine) == (
        "EX/WS_P2.yaml: derive's Key dial and Constraints lines were written before rounds 1, "
        "2: say in words what the file now draws (SKILL step 8)"
    )
    assert cell._derive_stale(root / "EX/WS_P2.yaml", mine[1:]).startswith(
        "EX/WS_P2.yaml: derive's Constraints lines were written before round 2: "
    )


def test_p7_deletes_what_keeps_the_partner_healthy(tmp_path, monkeypatch):
    """Validation (ES-7-PS): the copy kept UB's guard ("bridge_years() <= 1 # guard ...: not
    UB"). Every constraint that keeps the partner healthy is deleted before its key helper
    moves; ES's own causes stay."""
    assert tools.unpack("ES", work=str(tmp_path))["ok"]
    p1 = tmp_path / "ES/PS_P1.yaml"
    text = p1.read_text().replace(
        '  - "retirement_age() >= 55"',
        '  - "retirement_age() >= 55"\n  - "valley_years() <= 9"  # guard _x: not UB (line 3)',
    )
    p1.write_text(text)
    seen = {}

    def step6(defn, defs, cell, params, far=None):
        seen["constraints"] = list(params["constraints"])
        return [[{"op": "set", "name": "_claim_frac", "spec": {"uniform": [0.0, 0.5]}}]]

    monkeypatch.setattr(tools, "step6_options", step6)
    cell = ex_cell(None, tmp_path, "PS", "ES")
    monkeypatch.setattr(cell, "_step7", lambda *a, **k: None)
    entry: dict = {}
    cell._p7(text, tmp_path / "ES/PS_P7.yaml", A._content_sha(text), entry)
    dropped = [op["expr"] for op in entry["step6"] if op["op"] == "delete_constraint"]
    assert dropped == ["bridge_years() <= 2", "valley_years() <= 9"]
    held = yaml.safe_load((tmp_path / "ES/PS_P7.yaml").read_text())["constraints"]
    assert not set(dropped) & set(held) and set(held) == set(seen["constraints"])
    es = tools._definition("ES", None)[0]
    assert all(c in held for c in es.cause)
    head = (tmp_path / "ES/PS_P7.yaml").read_text().split("permutation:")[0]
    assert "(bridge_years() above 3 (3 included))" in " ".join(head.split())


def test_an_engine_fault_is_not_a_hand_repair(ex, scen, tmp_path, monkeypatch):
    """Validation: with an engine whose end_balances are empty, the row blamed the candidate
    ("hand repair: ..."). It names the engine, and a later call is not blocked by it."""
    root, _outs = ex
    work = tmp_path / "w"
    shutil.copytree(root, work)
    monkeypatch.setenv(ENV_VAR, "benchmark.scenario_kit.test_engine:make_fake_engine")
    out = tools.autotune("EX", "WS", slots="P1", work=str(work), scenarios=str(scen))
    (row,) = out["rows"]
    assert row["status"] == "not_built" and "rule" not in row
    assert row["reason"].startswith("the engine fake 0 returned an Evaluation whose end_balances")
    assert "the candidate is not at fault" in row["reason"]
    text = (work / "EX/WS_P1.yaml").read_text()
    assert A.not_built_reason(text) == row["reason"]
    monkeypatch.delenv(ENV_VAR)
    out = tools.autotune("EX", "WS", slots="P1", work=str(work), scenarios=str(scen))
    assert out["ok"] and "NOT BUILT" not in (work / "EX/WS_P1.yaml").read_text()


# ---------------------------------------------------------------- the hand repair's move table


def test_the_hand_repair_table_quotes_the_harness():
    """Every quoted move in references/tuning.md's "Hand repair" table is the harness's text:
    each literal piece between placeholders occurs in harness.py or tools.py."""
    text = (SKILL / "references" / "tuning.md").read_text()
    table = text.split("| The move says | You edit |")[1].split("\n\n")[0]
    source = (KIT / "harness.py").read_text() + (KIT / "tools.py").read_text()
    flat = " ".join(source.split())
    rows = table.splitlines()[2:]
    assert len(rows) >= 12
    pieces = 0
    for row in rows:
        for span in re.findall(r"`([^`]+)`", row.split(" | ")[0]):
            for piece in re.split(r"<[^>]+>|\.\.\.|\"", span):
                piece = piece.strip(" ,;()")
                if len(piece) >= 4:
                    pieces += 1
                    assert piece in source or piece in flat, (piece, span)
    assert pieces >= 25
