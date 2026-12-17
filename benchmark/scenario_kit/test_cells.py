"""Checks for the base cell templates and candidate writing. Run with:
python3 -m pytest benchmark/scenario_kit/test_cells.py -q
"""

import importlib.util
from pathlib import Path

import pytest
import yaml

from benchmark.mccheck_lite.sampler import sample
from benchmark.mccheck_lite.signatures import Ctx, run_all
from benchmark.scenario_kit import cells

CHECK_OUTPUT = (
    Path(__file__).resolve().parents[1]
    / "skills"
    / "retirement-scenario-synth"
    / "scripts"
    / "check_output.py"
)
_spec = importlib.util.spec_from_file_location("check_output", CHECK_OUTPUT)
check_output = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_output)

CAUSES = [
    "low_savings_rate",
    "elevated_spending",
    "low_balance",
    "underfunded_bridge",
    "underfunded_early_retirement",
]
LS_DIAL = {"_dial_save": {"uniform": [0.03, 0.09]}}
SELECTOR = "median_depletion_year() <= birth_year + 90"


def screen_values(params, n=20, seed=1):
    recs, attempts, _ = sample(params, n, seed)
    return recs, len(recs) / attempts


@pytest.mark.parametrize("cell", cells.CELLS)
def test_template_is_a_full_record_params(cell):
    params = cells.load_template(cell)
    assert params["permutation"] == f"TEMPLATE-{cell}"
    assert params["claim"] == "template"
    assert params["persona"] == cells.CELL_PERSONA[cell]
    assert str(params["as_of"]) == "2026-01" and params["record_version"] == "0.1.0"
    assert list(params["fields"]) == check_output.FIELDS
    rep = check_output.Report()
    check_output.check_params(params, rep)
    # only the template's own permutation name is not a spec id
    assert [e for e in rep.errors if not e.startswith("record_params.permutation")] == []
    assert rep.warnings == []


@pytest.mark.parametrize("cell", cells.CELLS)
def test_template_samples_healthy_and_dials_set_the_metrics(cell):
    recs, acceptance = screen_values(cells.load_template(cell))
    assert len(recs) == 20 and acceptance >= 0.3
    for values, hidden in recs[:8]:
        ctx = Ctx(values, hidden)
        s = ctx.screen
        assert s.savings_rate() == pytest.approx(hidden["_dial_save"])
        assert s.balance_ratio() == pytest.approx(hidden["_dial_bal"])
        assert s.spending_ratio() == pytest.approx(hidden["_dial_spend"])
        assert s.retirement_age() == hidden["_dial_ret_age"]
        assert 2026 <= values["retirement_year"] and s.bridge_years() <= 1
        out = run_all(ctx)
        assert [t for t in CAUSES if out[t][0] is True] == []


@pytest.mark.parametrize("cell", cells.CELLS)
def test_dial_table_matches_the_helpers(cell):
    helpers = cells.load_template(cell)["helpers"]
    dials = cells.list_dials(cell)
    names = [d["name"] for d in dials]
    assert sorted(names) == sorted(h for h in helpers if h.startswith(cells.DIAL_PREFIX))
    want = {"_dial_save", "_dial_spend", "_dial_bal", "_dial_ret_age"}
    if cell in ("PS", "PM"):
        want.add("_dial_claim_gap")
    assert want <= set(names)
    constraints = cells.load_template(cell)["constraints"]
    for d in dials:
        assert d["default"] == helpers[d["name"]]
        assert d["controls"] and d["healthy"] and d["moves"] and d["guards"]
        assert set(d["guards"]) <= set(constraints)


def test_persona_map_covers_the_four_cells():
    assert set(cells.PERSONA_TO_CELL.values()) == set(cells.CELLS)
    assert all(cells.PERSONA_TO_CELL[p] == c for c, p in cells.CELL_PERSONA.items())
    assert cells.cells_for_personas(["pre_retiree", "working_single", "early_career_saver"]) == [
        "PM",
        "WS",
    ]
    assert cells.base_cell("PS-H") == "PS"
    with pytest.raises(KeyError):
        cells.base_cell("XX")
    plan = cells.slot_plan(["WS", "WM"], p5_cell="WS", p7_cell="WS")
    assert [s for c, s in plan if c == "WS"] == ["P1", "P2", "P3", "P5", "P7", "P8"]
    assert [s for c, s in plan if c == "WM"] == ["P1", "P2", "P3", "P8"]


@pytest.mark.parametrize("cell", cells.CELLS)
def test_candidate_without_changes_is_the_template(cell):
    assert cells.make_candidate(cell) == cells.template_text(cell)


def test_make_candidate_replaces_a_dial_and_keeps_the_fields():
    text = cells.make_candidate(
        "WS",
        LS_DIAL,
        extra_constraints=["savings_rate() < 0.15", SELECTOR],
        header_lines=["LS-1-WS  low_savings_rate, working single, P1.", "# second line"],
        permutation="LS-1-WS",
        claim="low_savings_rate",
    )
    tpl, cand = cells.load_template("WS"), yaml.safe_load(text)
    assert cand["permutation"] == "LS-1-WS" and cand["claim"] == "low_savings_rate"
    assert cand["persona"] == tpl["persona"]
    assert list(cand["fields"]) == check_output.FIELDS and cand["fields"] == tpl["fields"]
    assert cand["helpers"] == {**tpl["helpers"], **LS_DIAL}
    want = [c for c in tpl["constraints"] if c != "savings_rate() >= 0.165"]
    assert cand["constraints"] == want + ["savings_rate() < 0.15", SELECTOR]

    lines = text.splitlines()
    assert lines[:3] == ["# LS-1-WS  low_savings_rate, working single, P1.", "# second line", "#"]
    assert lines[3].startswith("# Dials:")
    dial_line = next(x for x in lines if x.lstrip().startswith("_dial_save:"))
    assert dial_line.startswith("  _dial_save: {uniform: [0.03, 0.09]}")
    assert dial_line.endswith("# total saving / salary, match and HSA included (LS line 0.15)")
    # every other body line is the template's own, in order
    body = cells.template_text("WS").splitlines()
    body = body[body.index("permutation: TEMPLATE-WS") :]
    kept = [
        x
        for x in body
        if not x.startswith(("permutation:", "claim:", "  _dial_save:"))
        and "savings_rate() >= 0.165" not in x
    ]
    assert [x for x in lines if x in set(kept)] == kept

    rep = check_output.Report()
    check_output.check_params(cand, rep)
    assert rep.errors == [] and rep.warnings == []
    recs, _ = screen_values(yaml.safe_load(cells.make_candidate("WS", LS_DIAL)), n=5)
    assert all(Ctx(v, h).screen.savings_rate() < 0.15 for v, h in recs)


def test_make_candidate_drops_only_the_overridden_dials_guards():
    text = cells.make_candidate(
        "PM",
        {"_dial_ret_age": "{choice: [56, 57, 58]}", "_dial_claim_gap": {"uniform": [12.0, 13.0]}},
    )
    cons = yaml.safe_load(text)["constraints"]
    assert "bridge_years() <= 1" not in cons and "retirement_age() >= 55" not in cons
    assert "balance_ratio() >= 0.80" in cons and "savings_rate() >= 0.165" in cons
    recs, _ = screen_values(yaml.safe_load(text), n=5)
    for values, _hidden in recs:
        age = 2026 - values["birth_year"]
        assert 55 <= age <= 58 and values["ss_age"] >= 69


def test_make_candidate_rejects_unknown_dials_and_bad_leaves():
    with pytest.raises(KeyError):
        cells.make_candidate("WS", {"_dial_claim_gap": {"uniform": [3.0, 4.0]}})
    with pytest.raises(ValueError):
        cells.make_candidate("WS", {"_dial_save": 0.05})
    with pytest.raises(TypeError):
        cells.make_candidate("WS", extra_constraints=[0.15])


@pytest.mark.parametrize(
    "leaf",
    [
        {"uniform": [0.03, 0.09]},
        {"uniform_int": [50, 54]},
        {"choice": ["TX", "yes", "N"], "weights": [0.5, 0.25, 0.25]},
        {"fixed": None},
        {"fixed": 1e-05},
        {"expr": 'max(0.0, 66 - _x) if state == "TX" else 1'},
    ],
)
def test_flow_leaf_round_trips(leaf):
    text = cells.flow_leaf(leaf)
    assert "\n" not in text and yaml.safe_load(text) == leaf
