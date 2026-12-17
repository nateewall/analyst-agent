"""Checks for the typed tools and the CLI, in a temporary workspace (SCENARIO_KIT_WORK): plan
writes a skeleton without overwriting, unpack and measure pass on the shortfall catalog and
measure's next follows SKILL order, derive moves the key dial into the slot's band, drops only
what it must and never overwrites, assemble gives shortfall.md back unchanged and refuses to
drop a committed block silently, build --only leaves the committed specs as they are,
check_output.py accepts a code from its definition file, check summarizes the light checker,
and the CLI prints JSON with exit 1 on errors. Run with:
python3 -m pytest benchmark/scenario_kit/test_tools.py
"""

import hashlib
import inspect
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from benchmark.mccheck_lite import sampler
from benchmark.scenario_kit import catalog, cells, cli, rules, tools
from benchmark.scenario_kit import definition as D

SHORTFALL = D.SKILL_DIR / "references" / "shortfall.md"
REPO = tools.REPO
EX_YAML = REPO / "benchmark" / "skills" / "scenario-spec-builder" / "examples" / "EX.yaml"


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    return tmp_path_factory.mktemp("work")


@pytest.fixture(scope="module")
def tiny(tmp_path_factory):
    """A definitions folder holding one tiny scenario: LB restricted to WS, as code TB, whose
    key dial names the template helper _dial_bal."""
    folder = tmp_path_factory.mktemp("scenarios")
    data = yaml.safe_load((D.SCENARIO_DIR / "LB.yaml").read_text())
    data.pop("catalog")
    data.update(code="TB", id="tiny_balance", title="Tiny balance", cell_options={})
    data.update(personas=["working_single"], cells=["WS"])
    data["key_dial"]["helper"] = "_dial_bal"
    (folder / "TB.yaml").write_text(yaml.safe_dump(data, sort_keys=False))
    return folder


@pytest.fixture(autouse=True)
def env(root, monkeypatch):
    monkeypatch.setenv(tools.WORK_ENV, str(root))
    monkeypatch.delenv(tools.SCENARIOS_ENV, raising=False)


@pytest.fixture(scope="module")
def tb(root, tiny):
    """TB planned in the shared workspace: WS_P1.yaml is the healthy WS template."""
    assert tools.plan("TB", work=str(root), scenarios=str(tiny))["ok"]
    return root / "TB"


@pytest.fixture(scope="module")
def unpacked(root):
    """LB and LS unpacked into the shared workspace once."""
    tools.workspace(root).mkdir(exist_ok=True)
    out = {code: tools.unpack(code, work=str(root)) for code in ("LB", "LS")}
    assert all(r["ok"] for r in out.values()), out
    return out


def json_safe(result: dict) -> dict:
    assert json.loads(json.dumps(result)) == result
    assert list(result)[0] == "ok"
    return result


# ---------------------------------------------------------------- lint and plan


def test_lint_definition_by_code_and_path(tiny):
    ok = json_safe(tools.lint_definition("LB"))
    assert ok["ok"] and ok["errors"] == [] and ok["code"] == "LB"
    assert ok["definition"] == "benchmark/scenarios/LB.yaml"
    by_path = tools.lint_definition(str(tiny / "TB.yaml"), scenarios=str(tiny))
    assert by_path["ok"] and by_path["code"] == "TB"
    assert any("check_output.py does not list TB" in w for w in by_path["warnings"])
    assert any("accepts TB as tiny_balance from this definition" in w for w in by_path["warnings"])
    missing = json_safe(tools.lint_definition("QQ"))
    assert not missing["ok"] and "no definition file" in missing["error"]


def test_lint_errors_when_a_definition_disagrees_with_check_output(tmp_path):
    """check_output.py's hard-coded claims stay authoritative: another id for LB, or LB's id
    under another code, is an error."""
    data = yaml.safe_load((D.SCENARIO_DIR / "LB.yaml").read_text())
    (tmp_path / "LB.yaml").write_text(yaml.safe_dump({**data, "id": "other_balance"}))
    out = tools.lint_definition("LB", scenarios=str(tmp_path))
    assert not out["ok"]
    assert any("hard-codes LB as low_balance, not other_balance" in e for e in out["errors"])
    (tmp_path / "LB.yaml").unlink()
    (tmp_path / "QB.yaml").write_text(yaml.safe_dump({**data, "code": "QB", "catalog": "qb.md"}))
    out = tools.lint_definition("QB", scenarios=str(tmp_path))
    assert not out["ok"] and any("hard-codes low_balance as LB" in e for e in out["errors"])


def test_lint_definition_reports_errors(tiny, tmp_path):
    data = yaml.safe_load((tiny / "TB.yaml").read_text())
    data["cause"] = ["balance_ratio < 0.75"]
    data["catalog"] = "claims.md"
    (tmp_path / "TB.yaml").write_text(yaml.safe_dump(data))
    out = json_safe(tools.lint_definition(str(tmp_path / "TB.yaml"), scenarios=str(tmp_path)))
    assert not out["ok"]
    assert any("write balance_ratio()" in e for e in out["errors"])
    assert any(e.startswith("catalog:") for e in out["errors"])


def test_plan_writes_a_skeleton_and_never_overwrites(tiny, monkeypatch, tmp_path):
    root = tmp_path
    monkeypatch.setenv(tools.WORK_ENV, str(root))
    monkeypatch.setenv(tools.SCENARIOS_ENV, str(tiny))
    out = json_safe(tools.plan("TB"))
    assert out["ok"] and out["plan"] == {"WS": ["P1", "P2", "P3", "P5", "P8"]}
    assert out["written"] == ["TB/WS_P1.yaml", "TB/notes.md"] and out["kept"] == []
    assert out["catalog"].endswith("references/tiny_balance.md")
    assert out["next"].startswith("autotune TB WS (SKILL step 5, one call per cell): ")
    # autotune's own order: the key dial, sample's guard deletes, then measure (hand repair H1-H3)
    assert out["next"].index("samples the file") < out["next"].index("then measures it")
    p1 = root / "TB" / "WS_P1.yaml"
    params = yaml.safe_load(p1.read_text())
    assert (params["permutation"], params["claim"], params["persona"]) == (
        "TB-1-WS",
        "tiny_balance",
        "working_single",
    )
    header = p1.read_text().split("\npermutation:")[0]
    assert "KEY DIAL: balance_ratio() below 0.75" in header and "# Dials:" in header
    assert params["fields"] == cells.load_template("WS")["fields"]  # every dial healthy
    notes = (root / "TB" / "notes.md").read_text()
    assert notes.startswith("# Tiny balance") and "## TB: tiny_balance" in notes
    assert "<!-- BLOCK TB WS -->" in notes and "COMPOSITE" not in notes
    # a second plan keeps the agent's edits
    p1.write_text(p1.read_text().replace("# Dials:", "# Dials (edited):"))
    again = tools.plan("TB")
    assert again["written"] == [] and again["kept"] == ["TB/WS_P1.yaml", "TB/notes.md"]
    assert "# Dials (edited):" in p1.read_text()


def test_plan_markers_for_composites_and_unknown_code(root):
    defs = D.load_all()
    section = tools._notes_section(defs["LS"], defs)
    assert "<!-- BLOCK LS PM -->" in section and "<!-- COMPOSITE LS -->" in section
    held = tools.plan("LB", work=str(root / "plan-lb"))
    assert held["ok"] and "unpack LB" in held["notes"]  # shortfall.md already holds LB
    assert held["written"] == [] and not (root / "plan-lb").exists()
    unknown = json_safe(tools.plan("QQ"))
    assert not unknown["ok"] and "no definition QQ" in unknown["error"]
    draft = (
        "draft QQ/definition.yaml in the workspace from references/definition.md and "
        "examples/EX.yaml, lint_definition QQ/definition.yaml, then stop and report the path "
        "and the lint result (SKILL step 1)"
    )
    assert unknown["next"] == draft  # SKILL step 1, never benchmark/scenarios
    assert json_safe(tools.derive("QQ", "WS", "P2"))["next"] == draft
    assert json_safe(tools.lint_definition("QQ"))["next"] == draft


# ---------------------------------------------------------------- derive


def test_derive_p3_and_p2_move_the_key_dial_into_their_bands(tiny, tb, monkeypatch, root):
    monkeypatch.setenv(tools.SCENARIOS_ENV, str(tiny))
    defn = D.load_definition(tiny / "TB.yaml")
    p3 = json_safe(tools.derive("TB", "WS", "P3", overwrite=True))
    assert p3["ok"] and p3["file"] == "TB/WS_P3.yaml" and p3["band"] == [0.83, 0.97]
    assert p3["dropped"] == ["balance_ratio() >= 0.80"]  # the template's guard on the dial
    assert p3["added"] == ["balance_ratio() >= 0.75"] and p3["outcome_selectors"] == "none"
    params = yaml.safe_load((root / "TB" / "WS_P3.yaml").read_text())
    assert params["permutation"] == "TB-3-WS"
    assert params["helpers"]["_dial_bal"] == {"uniform": [0.83, 0.97]}
    lo, hi = defn.key_dial.near_miss
    sampled = tools.sample("TB/WS_P3.yaml", n=8)
    assert sampled["ok"] and len(sampled["records"]) == 8
    for rec in sampled["records"]:
        assert lo - 1e-6 <= rec["screen"]["balance_ratio()"] <= hi + 1e-6
        assert rec["fired"] is False and rec["causes"] == [False]
    p2 = tools.derive("TB", "WS", "P2", overwrite=True)
    assert p2["ok"] and p2["band"] == [0.7125, 0.75] and p2["added"] == ["balance_ratio() < 0.75"]
    for rec in tools.sample("TB/WS_P2.yaml", n=5)["records"]:
        assert 0.7125 - 1e-6 <= rec["screen"]["balance_ratio()"] < 0.75
    before = (root / "TB" / "WS_P3.yaml").read_bytes()
    again = json_safe(tools.derive("TB", "WS", "P3"))  # never overwrites unless asked
    assert again["ok"] and again["status"] == "kept" and "kept it as it is" in again["note"]
    assert again["next"] == "measure TB/WS_P3.yaml"
    assert (root / "TB" / "WS_P3.yaml").read_bytes() == before
    assert tools.derive("TB", "WS", "P3", overwrite=True)["status"] == "written"


def _with_dial(tiny, **key_dial) -> D.Definition:
    data = D.load_definition(tiny / "TB.yaml").model_dump(exclude_none=True)
    data["key_dial"].update(key_dial)
    return D.Definition.model_validate(data)


def _band(defn, slot, tb, helper, leaf) -> dict:
    params = yaml.safe_load((tb / "WS_P1.yaml").read_text())
    params["helpers"][helper] = leaf
    return tools._derive_band(defn, slot, params, helper, leaf, True)


def test_derive_band_p2_sits_just_past_the_line(tiny, tb):
    """P2: an integer helper gets the one whole number next to the line (never P1's band); a
    ratio about 5% of the line, held one resolution step clear of P1's range."""
    ret = dict(expr="retirement_age()", line=62, healthy=64, near_miss=[62, 63])
    ex = _with_dial(tiny, helper="_dial_ret_age", **ret)
    band = _band(ex, "P2", tb, "_dial_ret_age", {"uniform_int": [59, 61]})
    assert band["leaf"] == {"fixed": 61} and band["band"] == [61, 61]
    assert band["notes"] == ["the whole number next to the line, not P1's 59-61"]
    same = _band(ex, "P2", tb, "_dial_ret_age", {"fixed": 61})
    assert same["leaf"] == {"fixed": 61} and "already draws only 61" in same["notes"][0]
    assert _band(ex, "P3", tb, "_dial_ret_age", {"uniform_int": [59, 61]})["leaf"] == {
        "uniform_int": [62, 63]
    }
    ue = _with_dial(tiny, helper="_dial_ret_age", **{**ret, "line": 55, "near_miss": [56, 58]})
    assert _band(ue, "P2", tb, "_dial_ret_age", {"uniform_int": [50, 54]})["leaf"] == {"fixed": 54}
    tbd = D.load_definition(tiny / "TB.yaml")  # balance_ratio() below 0.75, P2 0.7125-0.75
    clear = _band(tbd, "P2", tb, "_dial_bal", {"uniform": [0.55, 0.70]})
    assert clear["band"] == [0.7125, 0.75]  # P1 ends a step (0.01) short of 0.7125 already
    held = _band(tbd, "P2", tb, "_dial_bal", {"uniform": [0.60, 0.715]})
    assert held["band"] == [0.73, 0.75] and "held one step (0.01)" in held["notes"][1]
    healthy = _band(tbd, "P2", tb, "_dial_bal", {"uniform": [0.85, 1.1]})
    assert healthy["band"] == [0.7125, 0.75] and len(healthy["notes"]) == 1


def test_derive_keeps_p1_lines(tiny, tb):
    defn = _with_dial(tiny, expr="retirement_age()", line=55, healthy=60, near_miss=[60, 64])
    assert tools._side_constraint(defn, "P3") == "retirement_age() >= 55"
    text = (tb / "WS_P1.yaml").read_text()
    leaf = {"fixed": 54}
    out = tools._write_slot(text, ["new"], "TB-2-WS", "_dial_ret_age", leaf, set(), ["x > 1"])
    old_lines, new_lines = text.splitlines(), out.splitlines()
    changed = [x for x in new_lines if x not in old_lines]
    assert changed[0] == "# new" and changed[-1] == '  - "x > 1"'
    assert any(x.startswith("  _dial_ret_age: {fixed: 54}") for x in changed)
    assert len(changed) == 4  # header, permutation, helper, added constraint


def test_derive_constraints_drop_only_guards_causes_and_its_own_side():
    """derive drops a guard of the key helper, the scenario's own cause bounds (P3; on P2 only
    those past the cause's line) and the other slot's side; it keeps every other scenario's
    isolation, even one on the key dial or tagged as the helper's guard."""
    defs = D.load_all()
    ex = D.load_definition(EX_YAML)
    defs = {**defs, "EX": ex}
    sel = "median_depletion_year() <= birth_year + 88"
    params = {
        "constraints": [
            "retirement_age() >= 55",
            "bridge_years() <= 1",
            "x_guard() > 1",
            "retirement_age() < 62",
            sel,
            "savings_rate() >= 0.10",
        ]
    }
    guards = {c: {"_dial_ret_age"} for c in params["constraints"][:3]}
    p2 = tools._derive_constraints(ex, defs, "WS", "P2", params, guards, "_dial_ret_age")
    assert p2["drop"] == {"x_guard() > 1": "guard _dial_ret_age"}
    assert p2["isolation"] == {"retirement_age() >= 55": "UE", "bridge_years() <= 1": "UB"}
    assert p2["add"] == [] and p2["selectors"] == "raised"  # the cause is P2's side already
    assert p2["raise"] == {sel: "median_depletion_year() <= birth_year + 92"}
    p3 = tools._derive_constraints(ex, defs, "WS", "P3", params, guards, "_dial_ret_age")
    assert set(p3["drop"]) == {"x_guard() > 1", "retirement_age() < 62", sel}
    assert p3["isolation"] == p2["isolation"] and p3["raise"] == {}
    assert p3["add"] == ["retirement_age() >= 62"] and p3["selectors"] == "dropped"
    es = defs["ES"]  # a second cause off the key dial: savings_need_ratio() > 0.45
    need = {"constraints": ["savings_need_ratio() > 0.45", "savings_need_ratio() >= 0.55"]}
    p2 = tools._derive_constraints(es, defs, "WS", "P2", need, {}, "_spend")
    assert list(p2["drop"]) == ["savings_need_ratio() >= 0.55"] and p2["selectors"] == "none"
    p3 = tools._derive_constraints(es, defs, "WS", "P3", need, {}, "_spend")
    assert set(p3["drop"]) == set(need["constraints"])


def test_derive_on_ex_keeps_ue_isolation_and_raises_the_selector(tmp_path):
    """The worked example end to end: plan EX, tune WS P1 as the example does, derive P2/P3."""
    folder, work = tmp_path / "scenarios", tmp_path / "work"
    folder.mkdir()
    for path in [*D.SCENARIO_DIR.glob("*.yaml"), EX_YAML]:
        shutil.copy(path, folder)
    assert tools.plan("EX", work=str(work), scenarios=str(folder))["ok"]
    p1 = work / "EX" / "WS_P1.yaml"
    text = p1.read_text().replace(
        "_dial_ret_age: {uniform_int: [64, 67]}", "_dial_ret_age: {uniform_int: [57, 59]}"
    )
    text = text.replace('  - "bridge_years() <= 1"', "  # deleted by the agent after sample")
    sel = "median_depletion_year() <= birth_year + 88"
    p1.write_text(text + f'  - "retirement_age() < 62"  # EX cause\n  - "{sel}"\n')
    kw = dict(work=str(work), scenarios=str(folder))
    p2 = json_safe(tools.derive("EX", "WS", "P2", **kw))
    assert p2["source"] == "definition" and p2["band"] == [61, 61] and p2["added"] == []
    assert p2["kept_isolation"] == ["retirement_age() >= 55"]
    assert p2["raised"] == ["median_depletion_year() <= birth_year + 92"]
    p2_text = (work / "EX" / "WS_P2.yaml").read_text()
    assert "# Outcome selector raised by 4 years so the outcome stays marginal" in p2_text
    assert "_dial_ret_age: {fixed: 61}" in p2_text and '"retirement_age() >= 55"' in p2_text
    p3 = json_safe(tools.derive("EX", "WS", "P3", **kw))
    assert p3["band"] == [62, 63] and p3["added"] == ["retirement_age() >= 62"]
    assert p3["dropped"] == ["retirement_age() < 62", sel]
    assert p3["kept_isolation"] == ["retirement_age() >= 55"]
    assert '"retirement_age() >= 55"' in (work / "EX" / "WS_P3.yaml").read_text()
    # review gap 14: without a selector 61 fires in about 3 draws of 10, at P2's floor; derive
    # takes the whole year deeper, whose quick estimate sits near the band's middle
    p1.write_text(text + '  - "retirement_age() < 62"\n')
    p2 = json_safe(tools.derive("EX", "WS", "P2", overwrite=True, **kw))
    assert p2["band"] == [60, 60] and p2["deeper"] == 1 and "raised" not in p2
    assert 0.45 <= p2["fire_estimate"] <= 0.75, p2


@pytest.fixture(scope="module")
def no_helper(tmp_path_factory):
    """The definitions folder with LB's key_dial.helper map removed."""
    folder = tmp_path_factory.mktemp("no_helper")
    for path in D.SCENARIO_DIR.glob("*.yaml"):
        data = yaml.safe_load(path.read_text())
        if data["code"] == "LB":
            data["key_dial"].pop("helper")
        (folder / path.name).write_text(yaml.safe_dump(data, sort_keys=False))
    return folder


def test_derive_without_a_helper_infers_one_or_names_the_one_to_edit(
    unpacked, no_helper, root, tmp_path
):
    ws = tmp_path / "ws"
    shutil.copytree(root / "LB", ws / "LB")
    kw = dict(work=str(ws), scenarios=str(no_helper), overwrite=True)
    out = json_safe(tools.derive("LB", "WS", "P3", **kw))  # P1's _bal tracks balance_ratio()
    assert out["ok"] and (out["helper"], out["source"]) == ("_bal", "inferred")
    p1 = ws / "LB" / "WS_P1.yaml"
    p1.write_text(p1.read_text().replace("_bal: {uniform: [0.05, 0.45]}", "_bal: {fixed: 0.6}"))
    out = json_safe(tools.derive("LB", "WS", "P3", **kw))
    assert not out["ok"] and "names no helper for WS" in out["error"]
    assert "edit _bal by hand" in out["next"] and "0.83 to 0.97" in out["next"]
    assert json_safe(tools.derive("LB", "WS", "P5"))["ok"] is False


def test_derive_works_for_every_definition(unpacked, root, tmp_path):
    """Each ported definition derives P2 and P3 through its per-cell helper, named or
    inferred; the unpacked files are kept unless overwrite."""
    before = (root / "LB" / "WS_P2.yaml").read_bytes()
    kept = json_safe(tools.derive("LB", "WS", "P2"))
    assert kept["status"] == "kept" and (root / "LB" / "WS_P2.yaml").read_bytes() == before
    ws = tmp_path / "ws"
    shutil.copytree(root, ws)
    for code in ("ES", "UB", "UE"):
        assert tools.unpack(code, work=str(ws))["ok"]
    cases = {
        ("LB", "WS"): ("_bal", "definition"),
        ("LS", "PM"): ("_sr", "definition"),
        ("ES", "WS"): ("_spend", "definition"),
        ("ES", "PS-H"): ("_over", "inferred"),
        ("UE", "WM"): ("_ret_age", "definition"),
    }
    outs = {}
    for (code, cell), want in cases.items():
        for slot in ("P2", "P3"):
            out = tools.derive(code, cell, slot, work=str(ws), overwrite=True)
            assert out["ok"] and out["status"] == "written", (code, cell, slot, out)
            assert (out["helper"], out["source"]) == want, (code, cell, slot)
            params = yaml.safe_load((ws / out["file"]).read_text())
            assert params["permutation"] == f"{code}-{slot[1]}-{cell}"
            assert 0 < out["acceptance_estimate"] <= 1 and out["fire_estimate"] is not None
            outs[code, cell, slot] = out
    # review gap 13: next to the line LB's P2 barely fires; derive goes deeper (up to 3 band
    # widths) and raises the selector by at most the planning age, aiming inside the band
    lb = outs["LB", "WS", "P2"]
    assert lb["band"] == [0.6, 0.6375] and lb["deeper"] == 3
    assert lb["raised"] == ["median_depletion_year() <= birth_year + 95"]
    assert 0.3 <= lb["fire_estimate"] <= 0.85 and lb["acceptance_estimate"] >= 0.05
    lb_text = (ws / "LB" / "WS_P2.yaml").read_text()
    assert "(capped at the planning age)" in lb_text and "Fire estimate (derive's quick" in lb_text
    # review gap 9: a P1 comment that quotes P1's numbers is rewritten to the new range; one
    # that quotes only the line is kept
    assert "_bal: {uniform: [0.6, 0.6375]}  # KEY DIAL: balance against the age multiple" in (
        lb_text.replace("   #", "  #")
    )
    es = (ws / "ES" / "PS-H_P2.yaml").read_text()
    line = next(x for x in es.splitlines() if x.strip().startswith("_over:"))
    assert line.endswith("# KEY DIAL (ES P2): spending_ratio() 0.8-0.84 (line 0.8)"), line
    assert "_over: {uniform: [-0.01, 0.04]}" in line
    ue = yaml.safe_load((ws / "UE" / "WM_P2.yaml").read_text())
    assert ue["helpers"]["_ret_age"] == {"fixed": 54}  # the whole year under 55
    # review gap 9: UB's inferred _ret_age fits to a whole age that no draw passes; derive
    # says so, writes nothing, and names P1's KEY DIAL helper with its band
    where = {
        "P2": "within 5% of it on P1's side",
        "P3": "10% to 30% past it on the other side",
    }
    for slot, band in (("P2", "0.936-0.985"), ("P3", "1.084-1.28")):
        before = (ws / "UB" / f"PS_{slot}.yaml").read_bytes()
        out = tools.derive("UB", "PS", slot, work=str(ws), overwrite=True)
        assert not out["ok"] and f"no draw of the derived {slot}" in out["error"], out
        assert "_ret_age {fixed: " in out["error"] and "nothing was written" in out["error"]
        assert out["next"] == (
            f"copy UB/PS_P1.yaml to UB/PS_{slot}.yaml, set permutation UB-{slot[1]}-PS, set "
            f"_fund to {band} (P1's KEY DIAL helper, line 0.985; {slot}: {where[slot]}), then "
            f"measure UB/PS_{slot}.yaml"
        )
        assert (ws / "UB" / f"PS_{slot}.yaml").read_bytes() == before


# ---------------------------------------------------------------- unpack, measure, assemble


def test_unpack_writes_one_code_and_keeps_existing_files(unpacked, root):
    lb = unpacked["LB"]
    assert lb["catalog"].endswith("references/shortfall.md")
    assert "LB/WS_P1.yaml" in lb["written"] and "LB/notes.md" in lb["written"]
    assert "LS/WS_P7.yaml" in unpacked["LS"]["written"]
    assert not (root / "ES").exists()  # only the code asked for
    notes = (root / "LB" / "notes.md").read_text()
    assert notes.count("<!-- BLOCK LB") == 4 and "<!-- BLOCK LS" not in notes
    assert "code: LS" in notes  # other codes' blocks stay as written
    sizes = json.loads((root / catalog.SIZES_FILE).read_text())
    assert "LB/WS_P1.yaml" in sizes and "LS/WS_P7.yaml" in sizes
    again = tools.unpack("LB")
    assert again["written"] == [] and "LB/WS_P1.yaml" in again["kept"]


def test_measure_lb_ws_p1_passes_and_saves_its_report(unpacked, root):
    out = json_safe(tools.measure("LB/WS_P1.yaml"))
    assert out["ok"] and out["status"] == "pass", out
    assert (out["code"], out["cell"], out["slot"]) == ("LB", "WS", "P1")
    assert out["saved"] == "LB/reports/WS_P1.json"
    saved = json.loads((root / out["saved"]).read_text())
    assert saved == {k: v for k, v in out.items() if k not in ("ok", "saved", "next")}
    assert out["next"] == "measure LB/WS_P2.yaml"  # unpack wrote P2: measure it, never derive


def test_measure_next_follows_skill_order(unpacked, root, tmp_path):
    defs = D.load_all()
    lb, ls = defs["LB"], defs["LS"]
    ws = tmp_path / "ws"
    for code in ("LB", "LS"):
        shutil.copytree(root / code, ws / code, ignore=shutil.ignore_patterns("reports"))

    def after(defn, slot, cell="WS"):
        return tools._after_pass(defn, defs, cell, slot, ws)

    assert after(lb, "P1") == "measure LB/WS_P2.yaml"
    assert after(lb, "P2") == "measure LB/WS_P3.yaml"
    (ws / "LB" / "WS_P2.yaml").unlink()
    assert after(lb, "P1") == "derive LB WS P2, then measure LB/WS_P2.yaml"
    assert after(lb, "P3") == "measure LB/WS_P1.yaml (no passing report yet)"
    (ws / "LB" / tools.REPORTS).mkdir()
    for slot in ("P1", "P2"):
        (ws / "LB" / tools.REPORTS / f"WS_{slot}.json").write_text('{"status": "pass"}')
    done = after(lb, "P3")
    assert done.startswith("WS's P1, P2, P3 pass: autotune LB WS --slots ")
    assert "returns the cell's rows (SKILL step 7)" in done
    # Trial A: the last pass said to assemble, skipping notes.md (step 9)
    assert done.index("(SKILL step 7)") < done.index("(step 9)") < done.index("assemble LB")
    assert after(ls, "P3") == "measure LS/WS_P7.yaml"  # LS's composite sits on WS
    assert "assemble LB --no-write" in after(lb, "P8")


def test_measure_and_sample_errors_are_results(unpacked, root):
    missing = json_safe(tools.measure("LB/XX_P1.yaml"))
    assert not missing["ok"] and "no candidate file" in missing["error"]
    loose = root / "loose.yaml"
    params = yaml.safe_load((root / "LB" / "WS_P1.yaml").read_text())
    params.pop("permutation")
    loose.write_text(yaml.safe_dump(params))
    out = json_safe(tools.sample(str(loose)))
    assert not out["ok"] and "permutation" in out["next"]


def test_sample_next_applies_hand_repair_step_h2(unpacked, root, tmp_path):
    """Zero acceptance: a guard of the moved key helper is to be deleted; any other rejecting
    constraint is named with its kind and feeder, and measure gives the edit."""
    ws = tmp_path / "ws"
    shutil.copytree(root / "LB", ws / "LB")
    p1 = ws / "LB" / "WS_P1.yaml"
    p1.write_text(p1.read_text() + '  - "salary >= 149000"\n')
    out = json_safe(tools.sample("LB/WS_P1.yaml", work=str(ws)))
    assert out["next"] == (
        'acceptance 0.003 < 0.05: "salary >= 149000" rejects 99% (household constraint; salary '
        "feeds it most). Delete nothing here (hand repair step H2): measure LB/WS_P1.yaml, whose "
        "next_moves[0] names the edit"
    )
    text = cells.make_candidate("WS", permutation="LS-1-WS", claim="low_savings_rate")
    (ws / "LS").mkdir()
    moved = text.replace(
        "_dial_save: {uniform: [0.165, 0.2]}", "_dial_save: {uniform: [0.03, 0.09]}"
    )
    (ws / "LS" / "WS_P1.yaml").write_text(moved)
    out = json_safe(tools.sample("LS/WS_P1.yaml", work=str(ws)))
    assert out["next"] == (
        'delete the constraint "savings_rate() >= 0.165" (its comment says guard _dial_save, '
        "the key dial helper you moved; hand repair step H2) and no other line of rejected_by, "
        "then sample LS/WS_P1.yaml again"
    )


def test_negative_ranges_are_written_with_to():
    assert tools._range(-0.01, 0.04) == "-0.01 to 0.04"
    assert tools._range(0.1, 0.2) == "0.1-0.2"


def test_sample_shows_the_test_steps(unpacked):
    out = json_safe(tools.sample("LB/WS_P1.yaml", n=3))
    assert out["ok"] and 0 < out["acceptance"] <= 1 and len(out["records"]) == 3
    rec = out["records"][0]
    assert list(rec["screen"])[0] == "balance_ratio()"
    assert set(tools.SCREEN_VALUES) <= set(rec["screen"])
    assert {"fired", "detail", "gate", "causes", "outcome", "depletion_age"} <= set(rec)


def test_assemble_round_trips_shortfall_md(unpacked):
    before = SHORTFALL.read_bytes()
    for code in ("LB", "LS"):
        preview = json_safe(tools.assemble(code, write=False))
        assert preview["status"] == "unchanged" and preview["blocks_changed"] == [], preview
        out = tools.assemble(code)
        assert out["ok"] and out["status"] == "unchanged" and out["written"] is False
        assert out["next"] == f"build {code}"
    assert SHORTFALL.read_bytes() == before


def test_assemble_refreshes_other_codes_and_reports_changes(unpacked, root, tmp_path):
    ws = tmp_path / "ws"
    shutil.copytree(root, ws)
    notes = ws / "LB" / "notes.md"
    # an older copy of LS's WS block in LB's notes is taken from the catalog, not written back
    stale = notes.read_text().replace("code: LS\ncell: WS", "code: LS\ncell: WS\n# stale", 1)
    notes.write_text(stale)
    p2 = ws / "LB" / "WS_P2.yaml"
    p2.write_text(p2.read_text().replace("{uniform: [0.65, 0.745]}", "{uniform: [0.66, 0.745]}"))
    out = json_safe(tools.assemble("LB", work=str(ws), write=False))
    assert out["status"] == "changed" and out["blocks_changed"] == ["LB WS"]
    assert out["refreshed"] == ["LS WS"] and out["prose_changed"] is False
    assert out["next"] == "assemble LB with write to save it"
    notes.write_text(notes.read_text().replace("<!-- BLOCK LB PM -->", ""))
    lost = json_safe(tools.assemble("LB", work=str(ws), write=False))  # never drops silently
    assert not lost["ok"] and "LB PM (notes.md has no marker for it)" in lost["error"]
    assert "LB-1-PM" in lost["error"] and "--drop LB:PM" in lost["next"]
    out = tools.assemble("LB", work=str(ws), write=False, drop=["LB:PM"])
    assert out["ok"] and out["blocks_changed"] == ["LB PM", "LB WS"]
    assert out["dropped"] == ["LB PM"]
    assert out["next"] == (
        'assemble LB with write and drop ["LB:PM"] to save it (CLI: --drop LB:PM)'
    )
    marked = notes.read_text().replace("<!-- BLOCK LB WM -->", "<!-- NOT BUILT LB WM: fire 0.2 -->")
    notes.write_text(marked)
    lost = tools.assemble("LB", work=str(ws), write=False, drop="LB:PM")
    assert not lost["ok"] and "LB WM (notes.md marks it NOT BUILT: fire 0.2)" in lost["error"]
    out = tools.assemble("LB", work=str(ws), write=False, drop="LB:PM,LB WM,LB:XX")
    assert out["ok"] and out["dropped"] == ["LB PM", "LB WM"]
    assert out["drop_unused"] == ["LB XX"]
    junk = json_safe(tools.assemble("LB", work=str(ws), write=False, drop=["LB/WS!"]))
    assert not junk["ok"] and "not a block name" in junk["error"]
    (ws / "LB" / "WS_P3.yaml").unlink()
    broken = json_safe(tools.assemble("LB", work=str(ws), write=False, drop="LB:PM,LB:WM"))
    assert not broken["ok"] and "WS_P3.yaml" in broken["error"]


def test_assemble_previews_a_new_catalog(tiny, tb, monkeypatch):
    monkeypatch.setenv(tools.SCENARIOS_ENV, str(tiny))
    for slot in ("P2", "P3"):
        tools.derive("TB", "WS", slot, overwrite=True)
    out = json_safe(tools.assemble("TB", write=False))
    assert out["ok"] and out["status"] == "new" and out["written"] is False
    assert out["blocks_changed"] == ["TB WS"]
    assert out["prose_changed"] is True  # trial: a new catalog's prose was reported unchanged
    assert not (D.SKILL_DIR / "references" / "tiny_balance.md").exists()


def test_assemble_with_every_cell_not_built_says_stop(tiny, tmp_path):
    """Trial (EC): with every cell not built, step 17 leaves notes.md with NOT BUILT markers
    only; assemble said "no BLOCK marker: add one marker per cell", which undoes step 17. It
    now says there is nothing to assemble or build and sends the agent to the report."""
    assert tools.plan("TB", work=str(tmp_path), scenarios=str(tiny))["ok"]
    notes = tmp_path / "TB" / "notes.md"
    marker = "<!-- NOT BUILT TB WS: stop rule 3 (fire_rate 0.0 vs min 0.8); last report r -->"
    notes.write_text(notes.read_text().replace("<!-- BLOCK TB WS -->", marker))
    out = json_safe(tools.assemble("TB", work=str(tmp_path), scenarios=str(tiny), write=False))
    assert not out["ok"]
    assert out["error"] == (
        "TB/notes.md marks every TB cell NOT BUILT (WS): there is no block to assemble and no "
        "spec to build"
    )
    assert out["next"].startswith("stop: skip assemble, build and check (steps 11-13)")
    notes.write_text(notes.read_text().replace(marker, ""))  # no marker at all: as before
    out = json_safe(tools.assemble("TB", work=str(tmp_path), scenarios=str(tiny), write=False))
    assert out["next"] == "add one marker per cell, as plan writes them"


def test_measure_lists_checks_that_stalled_since_the_last_report(tiny, tmp_path):
    """Trial (EC): the repair loop's "did not move toward its bound" had no threshold (fire
    0.058 to 0.092 to 0.096 against 0.8). measure compares with the file's previous report
    and lists a failed check that closed less than a fifth of its gap as stalled."""
    assert tools.plan("TB", work=str(tmp_path), scenarios=str(tiny))["ok"]
    first = json_safe(tools.measure("TB/WS_P1.yaml", work=str(tmp_path), scenarios=str(tiny)))
    assert not first["ok"] and "stalled" not in first  # no previous report
    again = json_safe(tools.measure("TB/WS_P1.yaml", work=str(tmp_path), scenarios=str(tiny)))
    failed = {f["check"]: f["value"] for f in first["failed"]}
    assert again["stalled"] == [{"check": c, "was": v, "now": v} for c, v in failed.items()]
    saved = tmp_path / "prev.json"
    fire = {"check": "fire_rate", "min": 0.8}
    saved.write_text(json.dumps({"failed": [{**fire, "value": 0.058}]}))
    assert tools._stalled(saved, {"failed": [{**fire, "value": 0.092}]}) == [
        {"check": "fire_rate", "was": 0.058, "now": 0.092}
    ]
    assert tools._stalled(saved, {"failed": [{**fire, "value": 0.3}]}) == []  # closed 33%
    leak = {"check": "leak:x", "value": 0.5, "max": 0.3}
    assert tools._stalled(saved, {"failed": [leak]}) == []  # not failed before
    assert tools._stalled(tmp_path / "none.json", {"failed": [leak]}) == []


# ---------------------------------------------------------------- build and check


def _git_status() -> str | None:
    try:
        r = subprocess.run(
            ["git", "status", "--porcelain", "benchmark/ranges", "benchmark/skills"],
            cwd=REPO,
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return r.stdout


def _digest(code: str) -> dict:
    files = sorted(tools.SPECS.glob(f"{code}-*")) + [tools.MANIFEST]
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def test_build_only_lb_leaves_the_committed_specs_unchanged():
    status, digest = _git_status(), _digest("LB")
    out = json_safe(tools.build("LB"))
    assert out["ok"] and out["built"] == 17 and set(out["specs"].values()) == {"pass"}, out
    assert list(out["specs"])[:3] == ["LB-1-WS", "LB-2-WS", "LB-3-WS"]
    # Trial: build named spec ids only; the folder says where each id's three files are.
    assert out["folder"] == "benchmark/ranges/specs"
    for spec in out["specs"]:
        for end in (".md", "_record_params.yaml", "_label.yaml"):
            assert (tools.SPECS / f"{spec}{end}").exists()
    assert _digest("LB") == digest
    assert _git_status() == status
    bad = json_safe(tools.build("QQ"))
    assert not bad["ok"] and "not a claim code" in bad["error"]


def _validate(spec, *scenarios) -> tuple[int, str]:
    script = D.CHECK_OUTPUT
    args = [str(spec)] + (["--scenarios", str(scenarios[0])] if scenarios else [])
    r = subprocess.run([sys.executable, "-B", str(script), *args], capture_output=True, text=True)
    return r.returncode, r.stdout


def test_check_output_accepts_a_code_from_its_definition(tmp_path, monkeypatch):
    """A code check_output.py does not hard-code is read from its definition file (id, cells);
    the hard-coded claims win over a definition that disagrees."""
    monkeypatch.delenv(tools.SCENARIOS_ENV, raising=False)
    spec = tmp_path / "ZZ-1-WS.md"
    text = (tools.SPECS / "LB-1-WS.md").read_text()
    spec.write_text(text.replace("LB-1-WS", "ZZ-1-WS").replace("low_balance", "zz_balance"))
    folder = tmp_path / "scenarios"
    folder.mkdir()
    code, out = _validate(spec)  # benchmark/scenarios has no ZZ
    assert code == 1 and "'ZZ-1-WS' must be a claim code" in out
    (folder / "ZZ.yaml").write_text("code: ZZ\nid: zz_balance\ncells: [WS, WM]\n")
    assert _validate(spec, folder) == (0, "OK: ZZ-1-WS passes structure checks\n")
    (folder / "ZZ.yaml").write_text("code: ZZ\nid: zz_balance\ncells: [WM]\n")
    code, out = _validate(spec, folder)
    assert code == 1 and "ZZ has no cell WS (its definition lists WM)" in out
    (folder / "ZZ.yaml").write_text("code: ZZ\nid: low_balance\npersonas: [working_single]\n")
    (folder / "LB.yaml").write_text("code: LB\nid: other_balance\ncells: [WS]\n")
    assert _validate(spec, folder)[0] == 1  # low_balance stays LB's: ZZ is not added
    assert _validate(tools.SPECS / "LB-1-WS.md", folder)[0] == 0


def test_check_summarizes_the_light_checker_per_spec():
    out = json_safe(tools.check("UB", draws=4))
    assert out["engine"] == "mccheck_lite 1" and out["summary"]["specs"] == 9
    first = out["specs"][0]
    assert first["spec"] == "UB-1-PS" and list(first)[:4] == ["spec", "verdict", "fire", "notes"]
    assert {"success_p50", "net_to_heir_p50"} <= set(first)
    p8 = next(r for r in out["specs"] if r["spec"] == "UB-8-PS")
    assert p8["needs_data"] == 1.0
    assert out["ok"] == (out["summary"]["not_ok"] == [])
    assert json_safe(tools.check("QQ"))["ok"] is False


# ---------------------------------------------------------------- CLI


def _cli(*args) -> tuple[int, dict]:
    r = subprocess.run(
        [sys.executable, "-B", "-m", "benchmark.scenario_kit", *args],
        cwd=REPO,
        capture_output=True,
        text=True,
    )
    return r.returncode, json.loads(r.stdout)


def test_cli_lint_definition_round_trip(tiny):
    code, out = _cli("lint_definition", "LB")
    assert code == 0 and out == tools.lint_definition("LB")
    code, out = _cli("lint-definition", "QQ")
    assert code == 1 and out["ok"] is False and "error" in out
    code, out = _cli("lint_definition", "TB", "--scenarios", str(tiny))
    assert code == 0 and out["code"] == "TB"


def test_cli_maps_every_tool_and_its_options():
    ap = cli.parser()
    args = ap.parse_args(["measure", "LB/WS_P1.yaml", "--draws", "40", "--slot", "P1"])
    assert (args.fn, args.path, args.draws, args.slot) == (tools.measure, "LB/WS_P1.yaml", 40, "P1")
    args = ap.parse_args(["assemble", "LB", "--no-write"])
    assert args.write is False
    args = ap.parse_args(["derive", "LB", "WS", "P3", "--overwrite"])
    assert (args.cell, args.slot, args.overwrite) == ("WS", "P3", True)
    args = ap.parse_args(["assemble", "LB", "--drop", "LB:WS", "--drop", "LB:PM"])
    assert args.drop == ["LB:WS", "LB:PM"]
    for name in tools.TOOLS:
        assert ap.parse_args([name, *(["X"] * _positional(name))]).fn is tools.TOOLS[name]


def _positional(name: str) -> int:
    params = inspect.signature(tools.TOOLS[name]).parameters.values()
    return sum(1 for p in params if p.default is inspect.Parameter.empty)


def test_sample_matches_rules_on_a_derived_near_miss(tiny, tb, monkeypatch):
    """sample reports the definition's key dial exactly as rules computes it."""
    monkeypatch.setenv(tools.SCENARIOS_ENV, str(tiny))
    assert tools.derive("TB", "WS", "P3", overwrite=True)["ok"]
    out = tools.sample("TB/WS_P3.yaml", n=1)
    params = yaml.safe_load((tb / "WS_P3.yaml").read_text())
    (values, hidden), *_ = sampler.sample(params, 1, 1)[0]
    rec = tools._filled(values, hidden)
    want = round(rules.expression_value("balance_ratio()", rec), 3)
    assert out["records"][0]["screen"]["balance_ratio()"] == want


# ---------------------------------------------------------------- trial findings


def ec_data():
    """The early-claim scenario a trial drafted: its key dial is the field ss_age, which the
    cell templates read from _dial_claim_age, and its second cause repeats the templates' UB
    guard."""
    data = yaml.safe_load(EX_YAML.read_text())
    data.update(code="EC", id="early_claim", title="Early claim", catalog="early_claim.md")
    data.update(personas=["pre_retiree_single"], cells=["PS"], isolation="ss_age >= 66")
    data.update(cause=["ss_age < 64", "bridge_years() <= 1"], slots={"P5": "PS", "P8": "ss_age"})
    data["fixes"] = [{"kind": "claim_age", "amount": 67}]
    data["key_dial"] = {
        "expr": "ss_age",
        "line": 64,
        "bad_side": "below",
        "healthy": 66,
        "near_miss": [64, 65],
    }
    data["opportunities"] = [{"action": "delay_claim", "years": ["claim_year", "birth_year + 67"]}]
    return data


def pinned_text(cell: str) -> str:
    """A cell template as they were before _dial_claim_age: ss_age is the field expression
    min(70.0, max(66.0, ...)) itself, which no drawn helper moves under 66."""
    text = cells._read(cells.base_cell(cell))
    expr = yaml.safe_load(text)["helpers"]["_dial_claim_age"]["expr"]
    lines = [x for x in text.splitlines() if not x.lstrip("# ").startswith("_dial_claim_age")]
    old = 'ss_age: {expr: "_dial_claim_age"}'
    return "\n".join(lines).replace(old, f'ss_age: {{expr: "{expr}"}}') + "\n"


def ec_workspace(tmp_path, monkeypatch) -> tuple[dict, Path, Path]:
    """The committed definitions plus an EC draft in the workspace: (kwargs, work, draft)."""
    folder, work = tmp_path / "scenarios", tmp_path / "work"
    folder.mkdir()
    for path in D.SCENARIO_DIR.glob("*.yaml"):
        shutil.copy(path, folder)
    monkeypatch.setenv(tools.WORK_ENV, str(work))
    draft = work / "EC" / "definition.yaml"
    draft.parent.mkdir(parents=True)
    draft.write_text(yaml.safe_dump(ec_data(), sort_keys=False))
    return dict(scenarios=str(folder)), work, draft


def test_an_early_claim_is_planned_on_the_claim_age_dial(tmp_path, monkeypatch):
    """EC's key dial ss_age < 64 is in reach since the templates have _dial_claim_age: a draft
    lints to a stop for the owner, the committed copy lints with no reach warning, and plan
    writes PS's P1 with the dial as its inferred helper and names it in next."""
    kw, work, draft = ec_workspace(tmp_path, monkeypatch)
    out = json_safe(tools.lint_definition(str(draft), **kw))
    assert out["ok"] and out["next"].startswith("stop and report (SKILL step 1)")
    assert "the owner copies it to" in out["next"]
    assert out["next"].endswith("plan EC works only after that")
    (Path(kw["scenarios"]) / "EC.yaml").write_text(draft.read_text())
    lint = json_safe(tools.lint_definition("EC", **kw))
    assert lint["ok"] and not [w for w in lint["warnings"] if w.startswith("PS: ")]
    assert tools._plan_helper(D.Definition.model_validate(ec_data()), "PS") == (
        "_dial_claim_age",
        "inferred",
    )
    out = json_safe(tools.plan("EC", work=str(work), **kw))
    assert "out_of_reach" not in out and out["written"][0] == "EC/PS_P1.yaml"
    assert out["next"].startswith(
        "autotune EC PS (SKILL step 5, one call per cell): in each new P1 it sets "
        "_dial_claim_age so ss_age sits below 64"
    )
    header = (work / "EC" / "PS_P1.yaml").read_text().split("permutation:")[0]
    assert "helper _dial_claim_age (inferred)." in header and "OUT OF REACH" not in header


def test_derive_holds_the_claim_age_inside_ss_ages_range(tmp_path, monkeypatch):
    """EC P1 claims at 62-63 (_dial_claim_age, ss_age's units): P2's band within 5% of the 64
    line (60.8-64) is held inside the record schema's 62-70 for ss_age, then one step past
    P1; P3 is the near-miss band itself."""
    kw, work, draft = ec_workspace(tmp_path, monkeypatch)
    (Path(kw["scenarios"]) / "EC.yaml").write_text(draft.read_text())
    text = cells.make_candidate(
        "PS",
        {"_dial_claim_age": {"uniform": [62.0, 63.0]}},
        ["ss_age < 64", "bridge_years() <= 1"],
        permutation="EC-1-PS",
        claim="early_claim",
    )
    (work / "EC" / "PS_P1.yaml").write_text(text)
    p2 = json_safe(tools.derive("EC", "PS", "P2", work=str(work), **kw))
    assert p2["ok"] and p2["helper"] == "_dial_claim_age" and p2["band"] == [63.1, 64.0]
    head = (work / "EC" / "PS_P2.yaml").read_text().split("permutation:")[0]
    assert "held inside ss_age's record-schema range 62-70" in " ".join(head.split())
    p3 = json_safe(tools.derive("EC", "PS", "P3", work=str(work), **kw))
    assert p3["ok"] and p3["band"] == [64.0, 65.0]
    drawn = yaml.safe_load((work / "EC" / "PS_P2.yaml").read_text())["helpers"]
    assert drawn["_dial_claim_age"] == {"uniform": [63.1, 64.0]}


def test_a_cell_no_template_dial_reaches_is_out_of_reach(tmp_path, monkeypatch):
    """Trial B, on a PS template whose ss_age is pinned within 66-70 by a field expression (as
    every template was before _dial_claim_age): lint warns, plan marks the cell out_of_reach
    with a stop in its header and next (no helper moves ss_age below 64)."""
    kw, work, draft = ec_workspace(tmp_path, monkeypatch)
    monkeypatch.setattr(cells, "template_text", pinned_text)
    (Path(kw["scenarios"]) / "EC.yaml").write_text(draft.read_text())
    lint = json_safe(tools.lint_definition("EC", **kw))
    assert lint["ok"] and lint["next"].startswith("plan EC")
    (reach,) = [w for w in lint["warnings"] if w.startswith("PS: ")]
    assert "ss_age cannot get below 64 in the PS cell template" in reach
    assert "plan marks PS out_of_reach and it cannot be built" in reach
    out = json_safe(tools.plan("EC", work=str(work), **kw))
    assert list(out["out_of_reach"]) == ["PS"] and out["written"][0] == "EC/PS_P1.yaml"
    assert out["next"].startswith("stop rule 3 for PS: the cell template cannot put ss_age below")
    assert "report its rows as not_built with that reason" in out["next"]
    header = (work / "EC" / "PS_P1.yaml").read_text().split("permutation:")[0]
    assert "# OUT OF REACH: ss_age cannot get below 64" in header
    assert "Do not tune this cell" in header and "Move the key dial" not in header


def test_plan_names_a_cause_a_template_already_holds_once():
    """Trial B: a cause with a template guard's text is kept once, never added again."""
    defn = D.Definition.model_validate(ec_data())
    both = {"constraints": ["bridge_years() <= 1"]}
    assert tools._cause_steps(defn, {"PS": both}) == (
        'add the cause constraint "ss_age < 64" and keep "bridge_years() <= 1": already a '
        "constraint there (a cause), so do not add it again or delete it"
    )
    some = tools._cause_steps(defn, {"PS": both, "PM": {"constraints": []}})
    assert some == (
        'add the cause constraints "ss_age < 64"; "bridge_years() <= 1" (not in PS: its P1 '
        "already has that line)"
    )


def test_derive_p2_keeps_a_cause_that_repeats_a_guard():
    """A P1 constraint that is both a cause and a guard of the key helper stays on P2."""
    defs = D.load_all()
    ex = D.load_definition(EX_YAML)
    ex = ex.model_copy(update={"cause": [*ex.cause, "bridge_years() <= 1"]})
    params = {"constraints": ["bridge_years() <= 1", "retirement_age() < 62"]}
    guards = {"bridge_years() <= 1": {"_dial_ret_age"}}
    p2 = tools._derive_constraints(
        ex, {**defs, "EX": ex}, "WS", "P2", params, guards, "_dial_ret_age"
    )
    assert "bridge_years() <= 1" not in p2["drop"]
