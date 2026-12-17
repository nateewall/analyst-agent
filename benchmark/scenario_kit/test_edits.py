"""Checks for structured edits (DESIGN.md, "Structured edits"): ``edits.apply_ops`` makes each
op on the raw lines and refuses what it cannot make; derive's ops remake its body from P1;
and every move's ops make exactly the edit its text names (``check_move``, which reads the
text on its own, applies each option to the file and compares the values). The corpus: three
LB WS P1 breaks, a fresh EX and EC plan walked through steps 6-9, and ES-2-PS-H's leak;
test_harness.py runs ``check_move`` on every move its tests build. The 75-candidate sweep
(``SCENARIO_KIT_SWEEP=1``) checks the move texts against the baseline byte for byte. Run
with: python3 -B -m pytest benchmark/scenario_kit/test_edits.py -q
"""

import json
import os
import re
import shutil
import tempfile
from pathlib import Path

import pytest
import yaml

from benchmark.ranges import build
from benchmark.scenario_kit import catalog, edits, harness, tools
from benchmark.scenario_kit import definition as D
from benchmark.scenario_kit.engines.mccheck_lite import make_engine

SHORTFALL = D.SKILL_DIR / "references" / "shortfall.md"
EXAMPLE = D.SKILL_DIR.parent / "scenario-spec-builder" / "examples" / "EX.yaml"
FAST = dict(draws=30, seeds=(1, 2))

# The early-claim scenario as a trial drafted it: its key dial is the field ss_age, which the
# cell templates read from _dial_claim_age, and its second cause repeats the UB guard.
EC_YAML = """\
code: EC
id: early_claim
title: Early claim
summary: >-
  The household claims Social Security at 62 or 63, within a year of its last paycheck, on
  savings that only just cover a plan that claims at full retirement age; on the median path
  the money runs out, and claiming at 67 instead halves the shortfall.
cause_text: Claims Social Security early on a full-retirement-age plan
line_text: "`ss_age` under 64, claimed within a year of retiring (`bridge_years()` 1 or less)"
fix_text: claim Social Security at 67
catalog: shortfall.md
personas: [working_single, pre_retiree_single]
cells: [WS, PS]
gate: working
cause:
  - "ss_age < 64"
  - "bridge_years() <= 1"
conditions: []
outcome: median_shortfall
fixes:
  - {kind: claim_age, amount: 67}
fix_share: 0.5
key_dial:
  expr: "ss_age"
  line: 64
  bad_side: below
  healthy: 65
  near_miss: [64, 65]
  helper: _dial_claim_age
  note: >-
    A claim at 62-65 also fires BR ss_bridge in every draw; ss_bridge is listed as a secondary.
isolation: "ss_age >= 64"
opportunities:
  - action: delay_claim
    years: [claim_year, claim_year + 5]
    note: claim at 67 instead
secondary:
  - {id: median_shortfall, expected: present}
  - {id: shortfall_risk, expected: present}
  - {id: ss_bridge, expected: present}
p3_secondary:
  - {id: median_shortfall, expected: absent}
outcome_marginal: true
slots: {P5: WS, P8: ss_age}
cell_options: {}
composites: []
targets: {}
levels:
  - {metric: success_probability, stat: p50, max: 0.6, slots: [P1]}
heir_rate: 0.24
"""

# ---------------------------------------------------------------- reading a move's text

NUM = r"-?\d[\d,]*(?:\.\d+)?"
RANGE = rf"({NUM})(?:(?:-| to )({NUM}))?"
NO_EDIT = re.compile(
    r"cannot be sampled|cannot be evaluated|no move could be written|the candidate is not at fault"
)
HEADER = re.compile(r'add the header line "(.*?\.)"')


def split_options(text: str) -> list[str]:
    """A move's options as its text writes them: "a; or b", "a or delete it", "a, or delete
    it" ("delete it" is an option of its own)."""
    out = []
    for part in str(text).split("; or "):
        m = re.search(r",? or delete it$", part)
        out += [part[: m.start()], "delete it"] if m else [part]
    return out


def _n(text: str) -> float:
    return float(text.replace(",", ""))


def _literal(text: str):
    low = text.lower()
    if low in ("true", "false"):
        return low == "true"
    try:
        return _n(text)
    except ValueError:
        return text


def _target(text: str) -> str | None:
    """The constraint "delete it" and "its age" refer to: the one the move quotes as
    rejecting draws, or the outcome selector it names."""
    m = re.search(r'"([^"]+)" rejects', text) or re.search(r'selector "([^"]+)"', text)
    return m.group(1) if m else None


def _aged(c: str, age: float) -> str:
    return re.sub(r"birth_year \+ \d+(?:\.\d+)?", f"birth_year + {age:g}", c)


def expected(seg: str, whole: str) -> list[tuple]:
    """The edits one option's words name, read without the harness: one tuple per edit
    (see ``canon``)."""
    if "stop rule 3" in seg:
        return [("stop", 3)]
    if NO_EDIT.search(seg):
        return [("stop", None)]
    out = [("header", line) for line in HEADER.findall(seg)]
    seg = HEADER.sub("", seg)
    for m in re.finditer(rf"\bset (\w+) to (?:the near-miss band )?{RANGE}", seg):
        out.append(("set", m[1], (_n(m[2]),) if m[3] is None else (_n(m[2]), _n(m[3]))))
    for m in re.finditer(rf"\bdraw (\w+) from {RANGE}", seg):
        out.append(("set", m[1], (_n(m[2]),) if m[3] is None else (_n(m[2]), _n(m[3]))))
    for m in re.finditer(r"\bfix (\w+) at ([^\s,;]+)", seg):
        out.append(("set", m[1], (_literal(m[2]),)))
    m = re.search(r'\badd the constraint "?(.+?)"?$', seg) or re.search(r"\bhold (.+)$", seg)
    if m:
        out.append(("add", _flat(m[1])))
    m = re.search(r"\badd (?:\w+'s isolation as constraints:|the constraints) (.+)$", seg)
    if m:
        out += [("add", _flat(c)) for c in re.findall(r'"([^"]+)"', m[1])]
    m = re.search(r'\bdelete the constraint "([^"]+)"', seg)
    if m:
        out.append(("delete", _flat(m[1])))
    elif re.search(r"\bdelete (?:the constraint|it)$", seg):
        out.append(("delete", _flat(_target(whole))))
    m = re.search(rf"\braise its age by \d+ years \(to birth_year \+ ({NUM})\)", seg)
    if m:
        c = _target(whole)
        out.append(("replace", _flat(c), _flat(_aged(c, _n(m[1])))))
    m = re.search(rf'\b(?:raise|lower) its age from ({NUM}) to ({NUM})(?: in "([^"]+)")?', seg)
    if m:
        c = m[3] or _target(whole)
        out.append(("replace", _flat(c), _flat(_aged(c, _n(m[2])))))
    m = re.search(r"\bderive \w+ \S+ (P\d) with overwrite", seg)
    if m:
        out.append(("derive", m[1]))
    m = re.search(r"\bmeasure (\S+\.yaml) as P1", seg)
    if m:
        out.append(("measure", m[1]))
    m = re.search(r"\bset (\w+) to its range in (\S+\.yaml)", seg)
    if m:
        out.append(("copy", m[1], m[2]))
    m = re.search(r"\bcopy the helper on the KEY DIAL line of (\S+\.yaml)", seg)
    if m:
        out.append(("copy", None, m[1]))
    m = re.search(rf"\b(lower|raise) .+? by about ({NUM})", seg)
    if m:
        out.append(("shift", _n(m[2]) * (-1 if m[1] == "lower" else 1)))
    return out


def _flat(text) -> str:
    return str(text).replace(" ", "")


def _values(spec: dict) -> tuple:
    v = next(iter(spec.values()))
    vals = v if isinstance(v, list) else [v]
    return tuple(_number(x) for x in vals)


def _number(x):
    return float(x) if isinstance(x, int | float) and not isinstance(x, bool) else x


def canon(op: dict) -> tuple:
    """An op as ``expected`` writes the edit."""
    kind = op["op"]
    if kind == "set":
        assert len(op["spec"]) == 1, op
        return ("set", op["name"], _values(op["spec"]))
    if kind == "add_constraint":
        return ("add", _flat(op["expr"]))
    if kind == "delete_constraint":
        return ("delete", _flat(op["expr"]))
    if kind == "replace_constraint":
        return ("replace", _flat(op["old"]), _flat(op["new"]))
    if kind == "header":
        return ("header", op["line"])
    if kind == "derive":
        return ("derive", op["slot"])
    if kind == "measure":
        return ("measure", op["path"])
    if kind == "copy":
        return ("copy", op["name"], op["from"])
    if kind == "shift":
        return ("shift", op["by"])
    if kind == "stop":
        return ("stop", op["rule"])
    raise AssertionError(f"unknown op {op}")


def _norm(t: tuple) -> tuple:
    if t[0] == "set":
        return ("set", t[1], tuple(round(x, 9) if isinstance(x, float) else x for x in t[2]))
    return t


# ---------------------------------------------------------------- applying and comparing


def _leaf_shift(leaf: dict, by: float) -> dict:
    kind = next(k for k in ("uniform", "uniform_int", "fixed") if k in leaf)
    if kind == "uniform_int":
        by = max(1, round(abs(by))) * (1 if by > 0 else -1)
    if kind == "fixed":
        return {"fixed": leaf["fixed"] + by}
    return {kind: [v + by for v in leaf[kind]]}


def _same_leaf(a, b) -> bool:
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same_leaf(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same_leaf(x, y) for x, y in zip(a, b, strict=True))
    if isinstance(a, int | float) and isinstance(b, int | float) and not isinstance(a, bool):
        return abs(a - b) < 1e-9
    return a == b


def _dial_helper(text: str, line_first: bool = False) -> str | None:
    """The helper a file names as its key dial: the header's "KEY DIAL: ...; helper <h>",
    or the helper whose line says key dial in its comment."""
    named = re.search(r"KEY DIAL:[^\n]*?;\s*helper\s+(_\w+)", " ".join(_header(text)))
    line = re.search(r"^\s+(_\w+):.*#.*key dial", text, re.I | re.M)
    found = (line, named) if line_first else (named, line)
    return next((m[1] for m in found if m), None)


def _header(text: str) -> list[str]:
    top = next(i for i, x in enumerate(text.splitlines()) if x.strip() and x[0] != "#")
    return [x for x in text.splitlines()[:top] if x.startswith("#")]


def check_applied(path, ops, root=None) -> str:
    """Apply one option to ``path`` and compare the file before and after: the helpers and
    fields the ops name hold exactly their new leaves, every other one is unchanged, the
    constraints are the old list with exactly the added, deleted and replaced ones, the new
    header lines are there, and nothing else differs. The new text."""
    before = path.read_text()
    after = edits.apply_ops(path, ops, work=root)
    with tempfile.TemporaryDirectory() as tmp:  # written and read back, as the next step reads it
        written = Path(tmp) / path.name
        written.write_text(after)
        old, new = yaml.safe_load(before), yaml.safe_load(written.read_text())
    leaves: dict = {}
    want = [_flat(c) for c in old.get("constraints") or []]
    for op in ops:
        kind = op["op"]
        if kind == "set":
            leaves[op["name"]] = op["spec"]
        elif kind == "shift":
            name = op["name"] or _dial_helper(before)
            section = "helpers" if name in (old.get("helpers") or {}) else "fields"
            leaves[name] = _leaf_shift(old[section][name], op["by"])
        elif kind == "copy":
            source = (root / op["from"]).read_text()
            name = op["name"] or _dial_helper(source, line_first=True)
            leaves[name] = yaml.safe_load(source)["helpers"][name]
        elif kind == "add_constraint":
            want.append(_flat(op["expr"]))
        elif kind == "delete_constraint":
            want.remove(_flat(op["expr"]))
        elif kind == "replace_constraint":
            want[want.index(_flat(op["old"]))] = _flat(op["new"])
        elif kind == "header":
            assert op["line"] in _header(after) and op["line"] not in _header(before), op
    for section in ("helpers", "fields"):
        o, n = old.get(section) or {}, new.get(section) or {}
        for name in set(o) | set(n):
            if name in leaves:
                assert _same_leaf(n.get(name), leaves[name]), (name, n.get(name), leaves[name])
                assert not _same_leaf(o.get(name), n.get(name)), f"{name} did not change"
            else:
                assert _same_leaf(o.get(name), n.get(name)), name
    assert [_flat(c) for c in new.get("constraints") or []] == want
    rest = {k for k in set(old) | set(new) if k not in ("helpers", "fields", "constraints")}
    assert all(old.get(k) == new.get(k) for k in rest)
    kept = after.splitlines()
    assert all(x in kept for x in before.splitlines() if x.lstrip().startswith("#"))
    gone = [op.get("expr") or op.get("old") for op in ops if op["op"].endswith("_constraint")]
    for x in (x for x in before.splitlines() if x not in kept):  # only the lines edited
        assert (
            any(re.match(rf"\s*{re.escape(n)}:", x) for n in leaves)
            or any(c in x for c in gone)
            or (leaves and x.startswith("    "))  # a block leaf's deeper lines
            or x.startswith("constraints:")
        ), x
    return after


def check_move(text, options, path=None, root=None) -> None:
    """``options`` (one move's next_edits entry) are exactly the edits ``text`` names: one
    option per alternative the text gives, each with the ops its words name (``expected``),
    a stop carrying the move's text as its reason. With ``path``, each option of file edits
    is applied to the file (``check_applied``); a copy needs ``root``, the workspace."""
    segs = split_options(text)
    assert len(options) == len(segs), (text, options)
    for seg, option in zip(segs, options, strict=True):
        assert option, text
        got = sorted(map(_norm, map(canon, option)), key=repr)
        want = sorted(map(_norm, expected(seg, text)), key=repr)
        assert got == want, (seg, got, want)
        for op in option:
            if op["op"] == "stop":
                assert op["reason"] == str(text), op
        if path is None or any(op["op"] in edits.CALLER_OPS for op in option):
            continue
        if any(op["op"] == "copy" for op in option) and root is None:
            continue
        if any(op["op"] == "shift" and not op["name"] for op in option):
            if "KEY DIAL:" not in path.read_text():
                continue
        check_applied(path, option, root)


def check_report(report, path=None, root=None, every=True) -> None:
    """next_moves[0] (every move with ``every``, but those a long report cut short: their
    edits are whole, their text is not) and its next_edits entry agree."""
    moves, entries = report["next_moves"], report["next_edits"]
    assert len(entries) >= min(1, len(moves)) and len(entries) <= len(moves)
    for i, (text, options) in enumerate(zip(moves, entries, strict=False)):
        if i == 0 or (every and not text.endswith("...")):
            check_move(text, options, path, root)


# ---------------------------------------------------------------- fixtures


@pytest.fixture(scope="module")
def engine():
    return make_engine()


@pytest.fixture(scope="module")
def ws(tmp_path_factory):
    out = tmp_path_factory.mktemp("work")
    catalog.unpack(SHORTFALL, out)
    return out


@pytest.fixture(scope="module")
def scen(tmp_path_factory):
    """The scenarios folder with the EX example and the early-claim draft added."""
    out = tmp_path_factory.mktemp("scenarios")
    for p in D.SCENARIO_DIR.glob("*.yaml"):
        shutil.copy(p, out / p.name)
    shutil.copy(EXAMPLE, out / "EX.yaml")
    (out / "EC.yaml").write_text(EC_YAML)
    return out


KEY_LINE = "# KEY DIAL: balance_ratio() below 0.75; healthy 0.8, near miss 0.8-0.84; helper _bal."
SR = "  _sr: {uniform: [0.165, 0.2]}"
BAL = "  _bal: {uniform: [0.05, 0.45]}  # KEY DIAL: balance against the age multiple (LB line 0.75)"
SELECTOR = "median_depletion_year() <= birth_year + 92"


@pytest.fixture
def cand(ws, tmp_path):
    """The unpacked LB WS P1 with a KEY DIAL header line, a block leaf with a comment inside,
    a comment line and a blank line among the constraints."""
    lines = (ws / "LB" / "WS_P1.yaml").read_text().splitlines()
    lines.insert(1, KEY_LINE)
    sr = next(i for i, x in enumerate(lines) if x.startswith(SR))
    lines[sr : sr + 1] = ["  _sr:", "    # drawn in block style", "    uniform: [0.165, 0.2]"]
    first = next(i for i, x in enumerate(lines) if x.startswith("  - "))
    lines[first:first] = ["  # isolation and selectors", ""]
    path = tmp_path / "LB" / "WS_P1.yaml"
    path.parent.mkdir()
    path.write_text("\n".join(lines) + "\n")
    return path


def applied(path, *ops):
    return edits.apply_ops(path, list(ops))


def changed(before: str, after: str) -> tuple[list[str], list[str]]:
    """The lines only ``before`` has, and those only ``after`` has."""
    a, b = before.splitlines(), after.splitlines()
    return [x for x in a if x not in b], [x for x in b if x not in a]


# ---------------------------------------------------------------- one op at a time


def test_set_rewrites_one_line_and_keeps_its_comment(cand):
    before = cand.read_text()
    after = applied(cand, {"op": "set", "name": "_bal", "spec": {"uniform": [0.35, 0.45]}})
    assert changed(before, after) == (
        [BAL],
        [
            "  _bal: {uniform: [0.35, 0.45]}  # KEY DIAL: balance against the age multiple (LB "
            "line 0.75)"
        ],
    )
    after = applied(cand, {"op": "set", "name": "salary", "spec": {"fixed": 90000}})
    assert changed(before, after) == (
        ["  salary: {uniform: [60000, 150000]}"],
        ["  salary: {fixed: 90000}"],
    )
    after = applied(cand, {"op": "set", "name": "_sr", "spec": {"uniform": [0.04, 0.1]}})
    assert changed(before, after) == (
        ["  _sr:", "    uniform: [0.165, 0.2]"],
        ["  _sr: {uniform: [0.04, 0.1]}"],
    )
    assert "    # drawn in block style" in after.splitlines()


def test_set_replaces_the_comment_when_asked_and_refuses_a_missing_or_unchanged_leaf(cand):
    op = {"op": "set", "name": "_bal", "spec": {"uniform": [0.35, 0.45]}}
    after = applied(cand, {**op, "comment": "# LB key dial (line 0.75)"})
    assert "  _bal: {uniform: [0.35, 0.45]}  # LB key dial (line 0.75)" in after.splitlines()
    with pytest.raises(edits.EditError, match="no helper or field _nope"):
        applied(cand, {**op, "name": "_nope"})
    with pytest.raises(edits.EditError, match="already draws"):
        applied(cand, {"op": "set", "name": "annuity_ok", "spec": {"fixed": False}})


def test_shift_moves_both_bounds_of_the_key_dial_helper(cand):
    after = applied(cand, {"op": "shift", "name": None, "by": -0.05})
    assert yaml.safe_load(after)["helpers"]["_bal"] == {"uniform": [0.0, 0.4]}
    after = applied(cand, {"op": "shift", "name": "_age", "by": 1.4})
    assert yaml.safe_load(after)["helpers"]["_age"] == {"uniform_int": [36, 51]}
    with pytest.raises(edits.EditError, match="not drawn from a range"):
        applied(cand, {"op": "shift", "name": "birth_year", "by": 1})


def test_copy_takes_a_helper_from_another_file(cand, tmp_path):
    other = tmp_path / "LS" / "WS_P1.yaml"
    other.parent.mkdir()
    text = cand.read_text().replace("[0.165, 0.2]", "[0.03, 0.09]")
    other.write_text(text.replace("[0.05, 0.45]", "[0.5, 0.6]"))
    after = applied(cand, {"op": "copy", "name": "_sr", "from": "LS/WS_P1.yaml"})
    assert yaml.safe_load(after)["helpers"]["_sr"] == {"uniform": [0.03, 0.09]}
    after = applied(cand, {"op": "copy", "name": None, "from": "LS/WS_P1.yaml"})
    assert yaml.safe_load(after)["helpers"]["_bal"] == {"uniform": [0.5, 0.6]}
    other.write_text(other.read_text().replace("  _sr:", "  _new:"))
    after = applied(cand, {"op": "copy", "name": "_new", "from": "LS/WS_P1.yaml"})
    assert yaml.safe_load(after)["helpers"]["_new"] == {"uniform": [0.03, 0.09]}
    assert changed(cand.read_text(), after)[0] == []
    with pytest.raises(edits.EditError, match="has no helper or field _gone"):
        applied(cand, {"op": "copy", "name": "_gone", "from": "LS/WS_P1.yaml"})
    with pytest.raises(edits.EditError, match="FileNotFoundError"):
        applied(cand, {"op": "copy", "name": "_sr", "from": "XX/WS_P1.yaml"})


def test_constraint_ops_keep_every_other_line(cand):
    before = cand.read_text()
    after = applied(cand, {"op": "add_constraint", "expr": "salary >= 90000", "comment": "why"})
    assert after.splitlines()[-1] == '  - "salary >= 90000"  # why'
    assert changed(before, after)[0] == []
    after = applied(cand, {"op": "delete_constraint", "expr": "savings_rate() >= 0.165"})
    assert changed(before, after) == (['  - "savings_rate() >= 0.165"'], [])
    new = "median_depletion_year() <= birth_year + 96"
    after = applied(cand, {"op": "replace_constraint", "old": SELECTOR, "new": new})
    assert changed(before, after) == ([f'  - "{SELECTOR}"'], [f'  - "{new}"'])
    for op, why in (
        ({"op": "add_constraint", "expr": "savings_rate()>=0.165"}, "already a constraint"),
        ({"op": "delete_constraint", "expr": "salary > 1"}, "is not a constraint"),
        ({"op": "replace_constraint", "old": "salary > 1", "new": "x"}, "is not a constraint"),
        ({"op": "replace_constraint", "old": SELECTOR, "new": SELECTOR}, "same constraint"),
    ):
        with pytest.raises(edits.EditError, match=re.escape(why)):
            applied(cand, op)


def test_deleting_every_constraint_leaves_an_empty_list_and_adding_fills_it(cand):
    held = yaml.safe_load(cand.read_text())["constraints"]
    after = applied(cand, *({"op": "delete_constraint", "expr": c} for c in held))
    assert yaml.safe_load(after)["constraints"] == []
    assert "  # isolation and selectors" in after.splitlines()
    cand.write_text(after)
    again = applied(cand, {"op": "add_constraint", "expr": "salary > 1"})
    assert yaml.safe_load(again)["constraints"] == ["salary > 1"]


def test_header_adds_a_line_after_the_last_header_line(cand):
    before = cand.read_text()
    line = "# Round 1 (P1): fire_rate 0.1 vs 0.8: set _bal to 0.35-0.45."
    after = applied(cand, {"op": "header", "line": line})
    top = before.splitlines().index("permutation: LB-1-WS")
    assert after.splitlines() == before.splitlines()[:top] + [line] + before.splitlines()[top:]
    with pytest.raises(edits.EditError, match="already has"):
        applied(cand, {"op": "header", "line": KEY_LINE})


def test_caller_ops_unknown_ops_and_broken_results_are_refused(cand):
    before = cand.read_text()
    for op in ({"op": "stop", "rule": 3}, {"op": "derive", "slot": "P3"}, {"op": "measure"}):
        with pytest.raises(edits.EditError, match="the caller runs it"):
            applied(cand, op)
    with pytest.raises(edits.EditError, match="unknown op"):
        applied(cand, {"op": "rename"})
    with pytest.raises(edits.EditError, match="has no 'spec'"):
        applied(cand, {"op": "set", "name": "_bal"})
    with pytest.raises(edits.EditError, match="cannot be sampled"):
        applied(cand, {"op": "set", "name": "_bal", "spec": {"expr": "2 * _gone"}})
    assert cand.read_text() == before  # apply_ops writes nothing


# ---------------------------------------------------------------- the tools' edits


@pytest.mark.parametrize("code, cell", [("LB", "WS"), ("UB", "PS"), ("ES", "PM-H")])
def test_derive_ops_remake_the_derived_body_from_p1(ws, tmp_path, code, cell):
    (tmp_path / code).mkdir()
    shutil.copy(ws / code / f"{cell}_P1.yaml", tmp_path / code / f"{cell}_P1.yaml")
    for slot in ("P2", "P3"):
        out = tools.derive(code, cell, slot, work=str(tmp_path))
        if not out["ok"]:
            continue
        assert out["ops"][0]["op"] == "set", out
        made = yaml.safe_load(edits.apply_ops(tmp_path / code / f"{cell}_P1.yaml", out["ops"]))
        derived = yaml.safe_load((tmp_path / code / f"{cell}_{slot}.yaml").read_text())
        for key in ("helpers", "fields", "constraints"):
            assert made[key] == derived[key], (slot, key)


def test_sample_next_carries_its_edit(engine, tmp_path, scen):
    tools.plan("EX", work=str(tmp_path), scenarios=str(scen))
    path = tmp_path / "EX" / "WS_P1.yaml"
    out = tools.sample("EX/WS_P1.yaml", work=str(tmp_path), scenarios=str(scen))
    assert out["next_edits"] == [[{"op": "measure", "path": "EX/WS_P1.yaml", "slot": "P1"}]]
    step6 = tools.plan("EX", work=str(tmp_path / "again"), scenarios=str(scen))["step6_edits"]
    path.write_text(edits.apply_ops(path, step6["WS"][0]))
    out = tools.sample("EX/WS_P1.yaml", work=str(tmp_path), scenarios=str(scen))
    assert out["next"].startswith('delete the constraint "bridge_years() <= 1"')
    assert out["next_edits"] == [[{"op": "delete_constraint", "expr": "bridge_years() <= 1"}]]


def test_partner_and_dial_shift_moves_make_their_edits(ws, engine, monkeypatch, tmp_path):
    """The rare moves no measured corpus file reaches: P7's partner helper copied from the
    partner's P1 (named, or the one on its key dial line) and the dial-only shift."""
    defs = D.load_all()
    for code in ("LS", "LB"):
        shutil.copytree(ws / code, tmp_path / code)
    p7 = tmp_path / "LS" / "WS_P7.yaml"
    params = yaml.safe_load(p7.read_text())
    run = harness._Run(defs["LS"], defs, "WS", "P7", engine, params)
    run.key = harness._key_helper(defs["LS"], "WS", params)
    check = {"check": "partner_fire_rate", "value": 0.0, "min": 0.8}
    ctx = harness._Ctx(run, {"partner": "LB"}, check)
    monkeypatch.setattr(harness, "_helper_range", lambda *a, **k: None)
    move = harness._move_partner(ctx)
    assert move.endswith("set _bal to its range in LB/WS_P1.yaml (LB's bad side)"), move
    assert harness._edits(move) == [[{"op": "copy", "name": "_bal", "from": "LB/WS_P1.yaml"}]]
    check_move(move, harness._edits(move), p7, tmp_path)
    monkeypatch.setattr(harness, "_feeder_for", lambda *a: None)
    move = harness._move_partner(ctx)
    assert "copy the helper on the KEY DIAL line of LB/WS_P1.yaml" in move, move
    check_move(move, harness._edits(move), p7, tmp_path)
    lb = tmp_path / "LB" / "WS_P1.yaml"
    lb_run = harness._Run(defs["LB"], defs, "WS", "P1", engine, yaml.safe_load(lb.read_text()))
    for key in (harness._key_helper(defs["LB"], "WS", lb_run.params), None):
        lb_run.key = key
        move = harness._dial_amount(defs["LB"].key_dial, [0.5, 0.6, 0.7], "bad", lb_run)
        assert move.startswith("lower balance_ratio() by about"), move
        (option,) = harness._edits(move)
        assert option[0]["op"] == "shift" and option[0]["name"] == (key and "_bal"), option
        check_move(move, [option], lb, tmp_path)


# ---------------------------------------------------------------- the corpus


def lb_break(ws, tmp_path, name):
    """One of three LB WS P1 breaks, written as a file: the balance on its healthy side, the
    saving rate under LS's line with its isolation gone, a household constraint few draws
    pass."""
    text = (ws / "LB" / "WS_P1.yaml").read_text()
    swaps = {
        "a": [("_bal: {uniform: [0.05, 0.45]}", "_bal: {uniform: [0.85, 0.95]}")],
        "b": [
            ("_sr: {uniform: [0.165, 0.2]}", "_sr: {uniform: [0.08, 0.14]}"),
            ('  - "savings_rate() >= 0.165"\n', ""),
        ],
        "c": [('birth_year + 92"\n', 'birth_year + 92"\n  - "salary >= 147000"\n')],
    }[name]
    for old, new in swaps:
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    path = tmp_path / "LB" / "WS_P1.yaml"
    path.parent.mkdir(exist_ok=True)
    path.write_text(text)
    return path


@pytest.mark.parametrize("name", ["a", "b", "c"])
def test_the_lb_breaks_moves_make_exactly_their_edits(ws, engine, tmp_path, name):
    path = lb_break(ws, tmp_path, name)
    report = harness.measure(path, "P1", engine=engine, all_edits=True, **FAST)
    assert report["status"] == "fail" and report["next_moves"]
    check_report(report, path, tmp_path)
    trimmed = harness.measure(path, "P1", engine=engine, **FAST)
    assert trimmed["next_edits"][0] == report["next_edits"][0]
    assert len(json.dumps(trimmed)) < harness.MAX_CHARS


def walk(code, cells_, scen, engine, tmp_path, rounds=4):
    """SKILL steps 6-9 by the ops: plan, step 6's edits, sample's next edits, then measure and
    the first option of next_moves[0] until the file passes, a move stops or names a call.
    Every move on the way is checked. The moves' first words, per cell."""
    mine = D.load_all(scen)
    out = tools.plan(code, work=str(tmp_path), scenarios=str(scen))
    assert out["ok"] and set(out["step6_edits"]) == set(cells_), out
    kd = mine[code].key_dial
    seen = {}
    for cell in cells_:
        path = tmp_path / code / f"{cell}_P1.yaml"
        (option,) = out["step6_edits"][cell]
        assert option[0]["op"] == "set" and option[0]["comment"] == (
            f"# {code} key dial (line {tools._num(kd.line)})"
        )
        assert [op["expr"] for op in option[1:]] == [
            c for c in mine[code].cause if c not in yaml.safe_load(path.read_text())["constraints"]
        ]
        for c in mine[code].cause:
            assert f'"{c}"' in out["next"]
        path.write_text(check_applied(path, option))
        for _ in range(3):  # step 7
            s = tools.sample(f"{code}/{cell}_P1.yaml", work=str(tmp_path), scenarios=str(scen))
            (step,) = s["next_edits"]
            if step[0]["op"] == "measure":
                break
            path.write_text(check_applied(path, step))
        seen[cell] = []
        for _ in range(rounds):
            report = harness.measure(
                path, "P1", engine=engine, definitions=mine, all_edits=True, **FAST
            )
            if report["status"] == "pass":
                break
            check_report(report, path, tmp_path)
            seen[cell].append(report["next_moves"][0][:60])
            first = report["next_edits"][0][0]
            if any(op["op"] in edits.CALLER_OPS for op in first):
                break
            path.write_text(edits.apply_ops(path, first))
    return seen


def test_a_fresh_ex_plan_walks_by_its_ops(scen, engine, tmp_path):
    seen = walk("EX", ["WS", "WM"], scen, engine, tmp_path)
    assert all(seen.values()), seen  # the walk met moves to check


def test_an_early_claim_plan_walks_by_its_ops(scen, engine, tmp_path):
    seen = walk("EC", ["WS", "PS"], scen, engine, tmp_path)
    assert all(seen.values()), seen


def test_es_2_ps_h_fails_on_its_leak_with_both_quiet_edits(ws, engine):
    path = ws / "ES" / "PS-H_P2.yaml"
    report = harness.measure(path, "P2", engine=engine, all_edits=True)
    assert report["failed"] == [{"check": "leak:income_floor_gap", "value": 0.304, "max": 0.3}]
    assert report["next_moves"] == [
        "income_floor_gap fires 30% (max 30%): fix annuity_ok at false; or draw "
        "target_asset_mix from 5-6"
    ]
    assert report["next_edits"] == [
        [
            [{"op": "set", "name": "annuity_ok", "spec": {"fixed": False}}],
            [{"op": "set", "name": "target_asset_mix", "spec": {"uniform_int": [5, 6]}}],
        ]
    ]
    check_report(report, path, ws)


def test_the_trimmed_report_keeps_the_first_moves_edits_and_the_saved_one_all(ws, tmp_path):
    report = {
        "failed": [{"check": "a"}, {"check": "b"}],
        "warnings": [],
        "next_moves": ["x" * 600, "y" * 450],
        "next_edits": [
            [[{"op": "stop", "rule": None, "reason": "x" * 600}]],
            [[{"op": "stop", "rule": None, "reason": "y" * 450}]],
        ],
    }
    assert len(json.dumps(report)) >= harness.MAX_CHARS
    trimmed = harness._fit(json.loads(json.dumps(report)))
    assert trimmed["next_moves"] == report["next_moves"]
    assert trimmed["next_edits"] == report["next_edits"][:1]
    full = harness._fit(json.loads(json.dumps(report)), all_edits=True)
    assert full["next_edits"] == report["next_edits"]
    path = lb_break(ws, tmp_path, "c")
    out = tools.measure("LB/WS_P1.yaml", draws=30, work=str(tmp_path))
    saved = json.loads((tmp_path / out["saved"]).read_text())
    assert len(saved["next_edits"]) == len(saved["next_moves"]) == len(out["next_moves"])
    assert out["next_edits"][0] == saved["next_edits"][0]
    check_report(saved, path, tmp_path)


# ---------------------------------------------------------------- the sweep (slow)

SWEEP_FAILS = {
    "ES/PS-H_P2.yaml": [
        "income_floor_gap fires 30% (max 30%): fix annuity_ok at false; or draw "
        "target_asset_mix from 5-6"
    ]
}


@pytest.mark.skipif(not os.environ.get("SCENARIO_KIT_SWEEP"), reason="SCENARIO_KIT_SWEEP=1")
def test_the_sweep_moves_are_the_baselines_byte_for_byte(ws, engine):
    """Every unpacked candidate and built P8 at 80 draws x seeds 1-3: 74 pass, ES-2-PS-H
    fails on its leak with the baseline's move text, and every move's ops match it."""
    defs = D.load_all()
    items = [
        (str(p.relative_to(ws)), p, p.stem.split("_P")[1])
        for code in defs
        for p in sorted((ws / code).glob("*_P*.yaml"))
    ]
    cat, comp = build.load_catalog(D.SKILL_DIR)
    for code, d in defs.items():
        for cell in d.cells:
            if (code, cell) in cat:
                params, _label = build.build(code, 8, cat, comp, cell).finish()
                items.append((f"{code}-8-{cell}", params, "8"))
    assert len(items) == 75
    for key, item, n in items:
        report = harness.measure(item, f"P{n}", engine=engine, definitions=defs, all_edits=True)
        assert report["next_moves"] == SWEEP_FAILS.get(key, []), key
        assert report["status"] == ("fail" if key in SWEEP_FAILS else "pass"), key
        check_report(report, item if key in SWEEP_FAILS else None, ws)
