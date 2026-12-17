"""Checks for the typed tools and the CLI, in a temporary workspace (SCENARIO_KIT_WORK): plan
writes a skeleton without overwriting, unpack and measure pass on the shortfall catalog, derive
moves the key dial into the slot's band, assemble gives shortfall.md back unchanged, build
--only leaves the committed specs as they are, check summarizes the light checker, and the CLI
prints JSON with exit 1 on errors. Run with: python3 -m pytest benchmark/scenario_kit/test_tools.py
"""

import hashlib
import inspect
import json
import shutil
import subprocess
import sys

import pytest
import yaml

from benchmark.mccheck_lite import sampler
from benchmark.scenario_kit import catalog, cells, cli, rules, tools
from benchmark.scenario_kit import definition as D

SHORTFALL = D.SKILL_DIR / "references" / "shortfall.md"
REPO = tools.REPO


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
    missing = json_safe(tools.lint_definition("QQ"))
    assert not missing["ok"] and "no definition file" in missing["error"]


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


# ---------------------------------------------------------------- derive


def test_derive_p3_and_p2_move_the_key_dial_into_their_bands(tiny, tb, monkeypatch, root):
    monkeypatch.setenv(tools.SCENARIOS_ENV, str(tiny))
    defn = D.load_definition(tiny / "TB.yaml")
    p3 = json_safe(tools.derive("TB", "WS", "P3", overwrite=True))
    assert p3["ok"] and p3["file"] == "TB/WS_P3.yaml" and p3["band"] == [0.83, 0.97]
    assert p3["dropped"] == ["balance_ratio() >= 0.80"]  # the template's guard on the dial
    assert p3["added"] == ["balance_ratio() >= 0.75"] and p3["outcome_selectors"] == "dropped"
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
    again = json_safe(tools.derive("TB", "WS", "P3"))
    assert not again["ok"] and "exists" in again["error"] and "overwrite" in again["next"]
    assert tools.derive("TB", "WS", "P3", overwrite=True)["ok"]


def test_derive_keeps_p1_lines_and_integer_helpers(tiny, tb):
    data = D.load_definition(tiny / "TB.yaml").model_dump(exclude_none=True)
    data["key_dial"].update(expr="retirement_age()", line=55, healthy=60, near_miss=[60, 64])
    data["key_dial"]["helper"] = "_dial_ret_age"
    defn = D.Definition.model_validate(data)
    leaf, band = tools._band_leaf(defn, "P2", integer=True)
    assert leaf == {"uniform_int": [53, 54]} and band == [53, 54]  # under 55, within 5%
    assert tools._band_leaf(defn, "P3", integer=True)[0] == {"uniform_int": [60, 64]}
    assert tools._side_constraint(defn, "P3") == "retirement_age() >= 55"
    text = (tb / "WS_P1.yaml").read_text()
    out = tools._write_slot(text, ["new"], "TB-2-WS", "_dial_ret_age", leaf, set(), ["x > 1"])
    old_lines, new_lines = text.splitlines(), out.splitlines()
    changed = [x for x in new_lines if x not in old_lines]
    assert changed[0] == "# new" and changed[-1] == '  - "x > 1"'
    assert any(x.startswith("  _dial_ret_age: {uniform_int: [53, 54]}") for x in changed)
    assert len(changed) == 4  # header, permutation, helper, added constraint


def test_derive_without_a_helper_names_the_one_to_edit(unpacked):
    out = json_safe(tools.derive("LB", "WS", "P3"))
    assert not out["ok"] and "names no helper" in out["error"]
    assert "edit _bal by hand" in out["next"] and "0.83 to 0.97" in out["next"]
    assert json_safe(tools.derive("LB", "WS", "P5"))["ok"] is False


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
    assert out["next"].startswith("write WS_P2.yaml and WS_P3.yaml")  # LB names no helper


def test_measure_and_sample_errors_are_results(unpacked, root):
    missing = json_safe(tools.measure("LB/XX_P1.yaml"))
    assert not missing["ok"] and "no candidate file" in missing["error"]
    loose = root / "loose.yaml"
    params = yaml.safe_load((root / "LB" / "WS_P1.yaml").read_text())
    params.pop("permutation")
    loose.write_text(yaml.safe_dump(params))
    out = json_safe(tools.sample(str(loose)))
    assert not out["ok"] and "permutation" in out["next"]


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
    assert tools.assemble("LB", work=str(ws), write=False)["blocks_changed"] == ["LB PM", "LB WS"]
    (ws / "LB" / "WS_P3.yaml").unlink()
    broken = json_safe(tools.assemble("LB", work=str(ws), write=False))
    assert not broken["ok"] and "WS_P3.yaml" in broken["error"]


def test_assemble_previews_a_new_catalog(tiny, tb, monkeypatch):
    monkeypatch.setenv(tools.SCENARIOS_ENV, str(tiny))
    for slot in ("P2", "P3"):
        tools.derive("TB", "WS", slot, overwrite=True)
    out = json_safe(tools.assemble("TB", write=False))
    assert out["ok"] and out["status"] == "new" and out["written"] is False
    assert out["blocks_changed"] == ["TB WS"]
    assert not (D.SKILL_DIR / "references" / "tiny_balance.md").exists()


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
    assert _digest("LB") == digest
    assert _git_status() == status
    bad = json_safe(tools.build("QQ"))
    assert not bad["ok"] and "not a claim code" in bad["error"]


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
