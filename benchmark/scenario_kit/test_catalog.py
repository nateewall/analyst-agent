"""Checks for the catalog writer: unpack and assemble round-trip shortfall.md, sizes are measured
and kept per candidate, blocks are parse-checked, and build.py reads blocks from any references
file. Run with: python3 -m pytest benchmark/scenario_kit/test_catalog.py -q
"""

import csv
import json
import re
import shutil
from pathlib import Path

import pytest
import yaml

from benchmark.ranges import build
from benchmark.scenario_kit import catalog as C
from benchmark.scenario_kit import definition as D

REFERENCES = D.SKILL_DIR / "references"
SHORTFALL_MD = REFERENCES / "shortfall.md"
MANIFEST = Path(__file__).resolve().parents[1] / "ranges" / "manifest.csv"


@pytest.fixture(scope="module")
def unpacked(tmp_path_factory):
    """shortfall.md unpacked once: (workspace, template)."""
    ws = tmp_path_factory.mktemp("unpacked")
    return ws, C.unpack(SHORTFALL_MD, ws)


@pytest.fixture
def ws(unpacked, tmp_path):
    """A private copy of the unpacked workspace, to edit."""
    dest = tmp_path / "ws"
    shutil.copytree(unpacked[0], dest)
    return dest


@pytest.fixture
def no_sampling(monkeypatch):
    """Fail on any size measurement: every size must come from sizes.json."""

    def refuse(cand, n=C.SIZE_DRAWS):
        raise AssertionError(f"sampled {cand['permutation']}")

    monkeypatch.setattr(C, "drawn_records", refuse)


def block_text(catalog_text, code, cell):
    """The fenced block under ``### CODE CELL`` in a catalog."""
    m = re.search(rf"^### {code} {cell}\n\n(```yaml\n.*?```)", catalog_text, re.M | re.S)
    return m.group(1)


def block_text_composite(code):
    """The body of ``code``'s composite block in shortfall.md."""
    for body in C.FENCE.findall(SHORTFALL_MD.read_text()):
        d = yaml.safe_load(body)
        if isinstance(d, dict) and d.get("claim") == code and "partner" in d:
            return body
    raise KeyError(code)


# ---------------------------------------------------------------- round trip


def test_unpack_then_assemble_gives_shortfall_md_back(unpacked, tmp_path, no_sampling):
    ws, template = unpacked
    want = SHORTFALL_MD.read_text()
    assert len(C.BLOCK.findall(template)) == 18
    assert C.COMPOSITE.findall(template) == [("LS", ""), ("ES", ""), ("UE", "")]
    assert "```yaml\n- savings_rate() >= 0.165" in template  # other YAML blocks stay
    out = tmp_path / "out.md"
    assert C.assemble(template, ws, out_path=out) == want
    assert out.read_text() == want


def test_unpacked_candidates_are_full_record_params(unpacked):
    ws, _ = unpacked
    files = sorted(p.relative_to(ws).as_posix() for p in ws.rglob("*.yaml"))
    assert len(files) == 18 * 3 + 3 and "LS/WS_P7.yaml" in files
    p1 = yaml.safe_load((ws / "LS/PS_P1.yaml").read_text())
    p2 = yaml.safe_load((ws / "LS/PS_P2.yaml").read_text())
    assert list(p1) == [
        "permutation",
        "claim",
        "persona",
        "as_of",
        "record_version",
        "helpers",
        "fields",
        "constraints",
    ]
    assert p2["permutation"] == "LS-2-PS" and p2["claim"] == "low_savings_rate"
    assert p2["as_of"] == "2026-01" and p2["persona"] == "pre_retiree_single"
    assert len(p1["fields"]) == 30
    # P2 is P1 with the P2 set applied, the helpers in P1's order
    assert [k for k in p1["helpers"] if p1["helpers"][k] != p2["helpers"][k]] == ["_sr"]
    assert list(p1["helpers"]) == list(p2["helpers"])
    assert p2["fields"] == p1["fields"] and p2["constraints"] == p1["constraints"]
    text2 = (ws / "LS/PS_P2.yaml").read_text()
    assert text2.startswith("# LS-2-PS  low_savings_rate (primary, marginal)")
    # P3 lists its own constraints in place of P1's
    p3 = yaml.safe_load((ws / "LS/PS_P3.yaml").read_text())
    assert p3["constraints"][0] == "savings_rate() >= 0.165"
    assert p3["constraints"][1:] == p1["constraints"][1:]
    # the composite: P1, the set applied, dropped constraints out, added ones in
    p7 = yaml.safe_load((ws / "LS/WS_P7.yaml").read_text())
    block = yaml.safe_load(block_text_composite("LS"))
    ws_p1 = yaml.safe_load((ws / "LS/WS_P1.yaml").read_text())
    assert p7["permutation"] == "LS-7-WS"
    assert not set(block["drop_constraints"]) & set(p7["constraints"])
    assert set(block["add_constraints"]) <= set(p7["constraints"])
    assert set(p7["constraints"]) == (
        set(ws_p1["constraints"]) - set(block["drop_constraints"]) | set(block["add_constraints"])
    )


def test_unpack_records_the_catalog_sizes_with_each_candidate_seed(unpacked):
    ws, _ = unpacked
    sizes = json.loads((ws / C.SIZES_FILE).read_text())
    entry = sizes["LS/PS_P1.yaml"]
    cand = yaml.safe_load((ws / "LS/PS_P1.yaml").read_text())
    assert entry["seed"] == C.sampling_seed(cand)
    assert entry["sizes"] == {"(0.15 - savings_rate()) * salary": [9000, 14000]}
    # only sized opportunities are kept: UB and UE size none of their own; UE-7-WS sizes LS's
    assert sorted(k for k in sizes if k.startswith(("UB/", "UE/"))) == ["UE/WS_P7.yaml"]
    assert list(sizes["UE/WS_P7.yaml"]["sizes"]) == ["(0.15 - savings_rate()) * salary"]


# ---------------------------------------------------------------- measuring sizes


def test_assemble_measures_sizes_on_one_unpacked_cell(ws):
    """ES PS unpacks to exactly the original candidates, so measuring afresh gives the
    catalog's own sizes (300 draws per candidate, seeded by the candidate)."""
    (ws / C.SIZES_FILE).unlink()
    got = C.assemble("<!-- BLOCK ES PS -->", ws)
    assert got == block_text(SHORTFALL_MD.read_text(), "ES", "PS")
    kept = json.loads((ws / C.SIZES_FILE).read_text())
    assert sorted(kept) == ["ES/PS_P1.yaml", "ES/PS_P2.yaml"]


def test_sizes_are_reused_until_the_candidate_changes(ws, monkeypatch):
    calls = []
    monkeypatch.setattr(C, "drawn_records", lambda cand, n=300: calls.append(cand) or [])
    monkeypatch.setattr(C, "size_range", lambda records, expr: [1000, 2000])
    want = block_text(SHORTFALL_MD.read_text(), "LS", "PS")
    assert C.assemble("<!-- BLOCK LS PS -->", ws) == want
    assert calls == []
    p2 = ws / "LS/PS_P2.yaml"
    p2.write_text(p2.read_text().replace("[0.065, 0.09]", "[0.07, 0.09]"))
    got = C.assemble("<!-- BLOCK LS PS -->", ws)
    assert [c["permutation"] for c in calls] == ["LS-2-PS"]
    assert "_sr: {uniform: [0.07, 0.09]}" in got
    assert got.count("size_per_year: [1000, 2000]") == 1  # P2's; P1 keeps [9000, 14000]
    assert "size_per_year: [9000, 14000]" in got
    # without keep_sizes every size is measured and sizes.json is left alone
    before = (ws / C.SIZES_FILE).read_text()
    calls.clear()
    C.assemble("<!-- BLOCK LS PS -->", ws, keep_sizes=False)
    assert [c["permutation"] for c in calls] == ["LS-1-PS", "LS-2-PS"]
    assert (ws / C.SIZES_FILE).read_text() == before


def test_size_range_rounds_the_positive_tail():
    recs = [{"salary": 1000.0 * x} for x in range(-50, 201)]  # 200 positive: 1,000 to 200,000
    # exclusive quantiles: the 10th is the 20.1th of 200 values, the 90th the 180.9th
    assert C.size_range(recs, "salary") == [20000, 181000]
    assert C.size_range(recs, "50000 - salary") == [10000, 91000]  # 1,000 to 100,000
    assert C.size_range(recs[:5], "salary") == [0, 1000]  # nothing positive


# ---------------------------------------------------------------- checks and markers


def test_assemble_rejects_unknown_markers_and_missing_candidates(ws, no_sampling):
    with pytest.raises(C.CatalogError, match="no scenario definition for ZZ"):
        C.assemble("<!-- BLOCK ZZ WS -->", ws)
    with pytest.raises(C.CatalogError, match="WS is not one of UB's cells"):
        C.assemble("<!-- BLOCK UB WS -->", ws)
    (ws / "UB/PM_P3.yaml").unlink()
    with pytest.raises(C.CatalogError, match="missing candidate .*UB/PM_P3.yaml"):
        C.assemble("<!-- BLOCK UB PM -->", ws)
    with pytest.raises(C.CatalogError, match="UB has no composite on PS"):
        C.assemble("<!-- COMPOSITE UB PS -->", ws)


def test_composite_marker_names_the_cell_when_there_are_several(ws, no_sampling):
    defs = D.load_all()
    ls = defs["LS"]
    defs["LS"] = ls.model_copy(update={"composites": ls.composites + [ls.composites[0]]})
    with pytest.raises(C.CatalogError, match="LS has 2 composites; name the cell"):
        C.assemble("<!-- COMPOSITE LS -->", ws, defs)
    want = block_text_composite("LS")
    assert C.assemble("<!-- COMPOSITE LS WS -->", ws, defs) == "```yaml\n" + want + "```"


def test_a_block_that_does_not_parse_back_fails(ws, no_sampling):
    # a P2 that drops a field cannot be written as P1 plus a set
    p2 = ws / "UB/PS_P2.yaml"
    p2.write_text(re.sub(r"(?m)^  basis_balance: .*\n", "", p2.read_text()))
    with pytest.raises(C.CatalogError, match=r"BLOCK UB PS: p2 fields differ .*basis_balance"):
        C.assemble("<!-- BLOCK UB PS -->", ws)


def test_set_entries_keep_their_order_when_unpacked():
    secs = {
        "helpers": [["_a", ["  _a: 1"]], ["_b", ["  _b: 2"]], ["_c", ["  _c: 3"]]],
        "fields": [],
        "constraints": [],
    }
    changes = [["_new", ["  _new: 0"]], ["_c", ["  _c: 30"]], ["_a", ["  _a: 10"]]]
    out = C._with_set(secs, changes)
    names = [n for n, _ in out["helpers"]]
    assert names == ["_b", "_new", "_c", "_a"]  # changed entries in set order, _b in place
    assert out["helpers"][2][1] == ["  _c: 30"]


# ---------------------------------------------------------------- build.py


def test_build_plans_the_definitions_in_the_manifest_order():
    cat, comp = build.load_catalog(D.SKILL_DIR)
    perms = []
    for code, slot, cell in build.plan(cat, comp):
        if cell:
            perms.append(f"{code}-{slot}-{cell}")
    with MANIFEST.open() as fh:
        rows = [r["permutation"] for r in csv.DictReader(fh)]
    assert perms == [r for r in rows if r[:2] in build.SHORTFALL]
    assert len(perms) == 80 and build.unbuilt(cat, comp) == []
    meta = build.SHORTFALL["ES"]
    assert (meta["test"], meta["p5"], meta["p8"]) == ("elevated_spending", "WS", "expenses")
    assert meta["p8_cell"] == {"PS-H": "health_expenses", "PM-H": "health_expenses"}


def test_build_reads_blocks_from_every_references_file(tmp_path):
    refs = tmp_path / "references"
    refs.mkdir()
    for name in ("claims.md", "composites.md"):
        shutil.copy(REFERENCES / name, refs / name)
    text = SHORTFALL_MD.read_text()
    cut = text.index("## LB: low_balance")
    (refs / "a.md").write_text(text[:cut])
    (refs / "b.md").write_text(text[cut:])
    want_cat, want_comp = build.load_catalog(D.SKILL_DIR)
    cat, comp = build.load_catalog(tmp_path)
    assert cat.keys() == want_cat.keys() and comp.keys() == want_comp.keys()
    assert cat[("LS", "WS")]["_file"] == "a.md" and cat[("UE", "WS")]["_file"] == "b.md"
    assert comp[("UE", "WS")]["_file"] == "b.md"
    (refs / "c.md").write_text(text[cut : text.index("### LB WM")])
    with pytest.raises(ValueError, match=r"cell block \('LB', 'WS'\) is also in b.md"):
        build.load_catalog(tmp_path)
