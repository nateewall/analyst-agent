"""Checks for scenario definitions: loading, lint and the port of the five shortfall drivers.
Run with: python3 -m pytest benchmark/scenario_kit/test_definition.py -q
"""

import copy
from pathlib import Path

import pytest
import yaml

from benchmark.scenario_kit import definition as D

SPECS = Path(__file__).resolve().parents[1] / "ranges" / "specs"
CODES = ("LS", "ES", "LB", "UB", "UE")


@pytest.fixture(scope="module")
def defs():
    return D.load_all()


@pytest.fixture
def ls_data():
    """The LS definition file as a plain dict, to modify per test."""
    return yaml.safe_load((D.SCENARIO_DIR / "LS.yaml").read_text())


def lint_data(data, others=None):
    """Lint a modified LS against the other real definitions (LS's partner LB among them)."""
    if others is None:
        others = [d for c, d in D.load_all().items() if c != "LS"]
    return D.lint(D.Definition.model_validate(data), others)


def has(messages, *parts):
    return any(all(p in m for p in parts) for m in messages)


# ---------------------------------------------------------------- loading


def test_the_five_definitions_load_and_lint_clean(defs):
    assert list(defs) == sorted(CODES)
    for code, defn in defs.items():
        assert defn.code == code and defn.source.endswith(f"{code}.yaml")
        assert D.lint(defn, defs.values()) == {"errors": [], "warnings": []}, code


def test_load_definition_reports_the_file_and_the_problem(tmp_path, ls_data):
    bad = tmp_path / "XX.yaml"
    bad.write_text("code: [unclosed\n")
    with pytest.raises(D.DefinitionError, match="XX.yaml: cannot read"):
        D.load_definition(bad)
    bad.write_text("- a list\n")
    with pytest.raises(D.DefinitionError, match="expected a mapping"):
        D.load_definition(bad)
    bad.write_text(yaml.safe_dump({**ls_data, "code": "ls", "colour": 1}))
    with pytest.raises(D.DefinitionError) as e:
        D.load_definition(bad)
    assert "code:" in str(e.value) and "colour: Extra inputs are not permitted" in str(e.value)
    bad.write_text(yaml.safe_dump({**ls_data, "fixes": [{"kind": "retire_later", "x": 1}]}))
    with pytest.raises(D.DefinitionError, match=r"fixes\.0\.x"):
        D.load_definition(bad)


def test_load_all_rejects_a_code_defined_twice(tmp_path, ls_data):
    (tmp_path / "A1.yaml").write_text(yaml.safe_dump(ls_data))
    (tmp_path / "A2.yaml").write_text(yaml.safe_dump(ls_data))
    with pytest.raises(D.DefinitionError, match="code LS is also defined in"):
        D.load_all(tmp_path)


def test_lint_path_turns_load_errors_into_lint_errors(tmp_path, ls_data):
    path = tmp_path / "LS.yaml"
    path.write_text(yaml.safe_dump({**ls_data, "gate": "sometimes"}))
    out = D.lint_path(path)
    assert out["warnings"] == [] and len(out["errors"]) == 1 and "gate" in out["errors"][0]
    # a copy linted against the real definitions duplicates LS; the real file is clean
    path.write_text(yaml.safe_dump(ls_data))
    assert has(D.lint_path(path, D.SCENARIO_DIR)["errors"], "code: LS is also defined in")
    assert D.lint_path(D.SCENARIO_DIR / "LS.yaml") == {"errors": [], "warnings": []}


def test_cells_follow_the_personas_when_omitted(ls_data):
    ls_data.pop("cells")
    ls_data["personas"] = ["pre_retiree", "working_single", "early_career_saver"]
    ls_data["cell_options"] = {}
    assert D.Definition.model_validate(ls_data).cells == ["PM", "WS"]


def test_isolation_takes_one_expression_or_a_list(ls_data):
    assert D.Definition.model_validate(ls_data).isolation == ["savings_rate() >= 0.165"]
    ls_data["isolation"] = ["savings_rate() >= 0.165", "balance_ratio() >= 0.8"]
    assert len(D.Definition.model_validate(ls_data).isolation) == 2


def test_cause_line_reads_the_compared_constant(defs):
    assert defs["LS"].cause_line("savings_rate") == 0.15
    assert defs["ES"].cause_line("spending_ratio") == 0.80
    assert defs["ES"].cause_line("savings_need_ratio") == 0.45
    assert defs["LB"].cause_line("balance_ratio") == 0.75
    assert defs["UB"].cause_line("bridge_years") == 3
    assert defs["UE"].cause_line("retirement_age") == 55
    assert defs["LS"].cause_line("balance_ratio") is None


def test_validator_claims_keep_the_validator_order():
    assert list(D.validator_claims())[-5:] == list(CODES)


# ---------------------------------------------------------------- lint: one test per error class


def test_lint_expression_errors(ls_data):
    ls_data["cause"] = [
        "savings_rat() < 0.15",  # unknown name
        "savings_rate( < 0.15",  # syntax
        "savings_rate < 0.15",  # screen function not called
        "shortfall > 0",  # path fact outside conditions and fix amounts
        "_sr < 0.15",  # range-spec helper
        "salary.real > 0",  # attribute access
        "salary() > 0",  # a field called as a function
        "[x for x in (1, 2)]",  # comprehension
    ]
    errors = lint_data(ls_data)["errors"]
    assert has(errors, "cause[0]", "unknown name 'savings_rat'")
    assert has(errors, "cause[1]", "cannot parse")
    assert has(errors, "cause[2]", "write savings_rate()")
    assert has(errors, "cause[3]", "path fact shortfall")
    assert has(errors, "cause[4]", "range-spec helper")
    assert has(errors, "cause[5]", "attribute access")
    assert has(errors, "cause[6]", "salary is a value, not a function")
    assert has(errors, "cause[7]", "comprehensions")


def test_lint_allows_path_facts_in_conditions_and_fix_amounts(ls_data):
    ls_data["conditions"] = ["depletion_year <= claim_year() + 5", "penalized_years > 0"]
    ls_data["fixes"] = [{"kind": "claim_age", "amount": "max(62, first_retired_age)"}]
    ls_data["opportunities"][0]["size"] = "shortfall / 10"
    errors = lint_data(ls_data)["errors"]
    assert errors == [
        "opportunities[0].size: path fact shortfall is only allowed in conditions and fix amounts"
    ]


def test_lint_fix_errors(ls_data):
    ls_data["fixes"] = [
        {"kind": "sell_the_house"},
        {"kind": "annuity_income", "amount": 10000},
        {"kind": "retire_later", "amount": 2, "year": 2030},
    ]
    ls_data["fix_share"] = 1.5
    out = lint_data(ls_data)
    assert has(out["errors"], "fixes[0].kind", "unknown kind 'sell_the_house'")
    assert has(out["errors"], "fixes[1].year", "needs a purchase year")
    assert has(out["warnings"], "fixes[2].year", "ignored for retire_later")
    assert has(out["errors"], "fix_share", "not in (0, 1]")


def test_lint_key_dial_sides(ls_data):
    ls_data["key_dial"].update(healthy=0.10, near_miss=[0.20, 0.14])
    errors = lint_data(ls_data)["errors"]
    assert has(errors, "key_dial.healthy", "bad side")
    assert has(errors, "key_dial.near_miss", "0.2 is above 0.14")
    assert has(errors, "key_dial.near_miss", "0.14 sits on the bad side")


def test_lint_warns_on_a_cause_copied_from_another_scenarios_isolation(defs):
    """Trial (EC): "claims within a year of retiring" became the cause bridge_years() <= 1,
    which is UB's isolation, held by every cell template as a guard, and 0 for a claim before
    retiring. lint warns and names the expression for a gap either way."""
    data = yaml.safe_load(
        (D.SKILL_DIR.parent / "scenario-spec-builder" / "examples" / "EX.yaml").read_text()
    )
    data.update(code="EC", id="early_claim", cause=["ss_age < 64", "bridge_years() <= 1"])
    data["key_dial"] = {"expr": "ss_age", "line": 64, "bad_side": "below", "healthy": 65}
    data["key_dial"].update(near_miss=[64, 65], helper="_dial_claim_age")
    data.update(isolation="ss_age >= 64", fixes=[{"kind": "claim_age", "amount": 67}])
    warnings = D.lint(D.Definition.model_validate(data), defs.values())["warnings"]
    assert (
        "cause[1]: 'bridge_years() <= 1' is UB's isolation (it keeps UB quiet), which the WS, "
        "WM, PS, PM cell templates already hold as a guard; it tests nothing of EC's own. "
        "bridge_years() counts the years from the first retired year to a later claim and is "
        "0 for a claim before retiring; a claim within N years of retiring, either way, is "
        "abs(claim_year() - first_retired_year()) <= N"
    ) in warnings
    assert not has(warnings, "cause[0]")
    data["cause"] = ["ss_age < 64", "abs(claim_year() - first_retired_year()) <= 1"]
    linted = D.lint(D.Definition.model_validate(data), defs.values())
    assert linted["errors"] == [] and not has(linted["warnings"], "isolation (it keeps")


def test_lint_key_dial_line_counts_as_bad_when_marked(defs):
    others = [d for c, d in defs.items() if c != "UB"]
    data = defs["UB"].model_dump()
    data["key_dial"].update(healthy=3)
    assert has(lint_data(data, others)["errors"], "key_dial.healthy", "the line included")
    data["key_dial"].update(healthy=1, line_is_bad=False, near_miss=[2, 3])
    assert lint_data(data, others)["errors"] == []


def test_key_dial_helper_is_one_name_or_a_cell_map(defs, ls_data):
    kd = defs["LB"].key_dial
    assert kd.helper == {"WS": "_bal", "WM": "_bal", "PS": "_bal", "PM": "_bal"}
    assert kd.helper_for("WS") == "_bal" and kd.helper_for("WS-H") is None
    assert kd.helper_for(None) is None
    assert kd.margin() == pytest.approx(0.05)  # healthy 0.80 against the line 0.75
    # the maps checked by hand: each helper draws the dial in its own units on P1
    assert defs["LS"].key_dial.helper_for("PM") == "_sr"
    assert defs["UE"].key_dial.helper == {"WS": "_ret_age", "WM": "_ret_age"}
    assert set(defs["ES"].key_dial.helper) == {"WS", "WM", "PS", "PM"}  # not the -H cells
    assert defs["UB"].key_dial.helper is None  # bridge_years() is derived: inferred per candidate
    one = D.KeyDial.model_validate({**defs["LS"].key_dial.model_dump(), "helper": "_dial_save"})
    assert one.helper_for("WS") == one.helper_for(None) == "_dial_save"
    ls_data["key_dial"]["helper"] = {"WS": "_dial_save"}
    assert lint_data(ls_data)["errors"] == []


def test_lint_per_cell_helper_map(ls_data):
    ls_data["key_dial"]["helper"] = {"WS": "dial_save", "XY": "_sr", "PS": "_sr"}
    out = lint_data(ls_data)
    assert has(out["errors"], "key_dial.helper.WS: 'dial_save' is not a range-spec helper name")
    # an entry for a cell the definition does not list is unused (a copy narrowed to fewer cells)
    assert has(out["warnings"], "key_dial.helper.XY: ignored, XY is not in cells")
    assert not has(out["errors"], "key_dial.helper.XY") and not has(out["errors"], "helper.PS")
    ls_data["key_dial"]["helper"] = "dial_save"
    assert has(lint_data(ls_data)["errors"], "key_dial.helper: 'dial_save' is not")


def test_lint_identity_errors(defs, ls_data):
    other = defs["ES"].model_copy(update={"code": "LS", "id": "low_savings_rate", "source": "x"})
    errors = lint_data(ls_data, [other])["errors"]
    assert has(errors, "code: LS is also defined in x")
    assert has(errors, "id: low_savings_rate is also used by LS")
    errors = lint_data({**ls_data, "code": "IV"})["errors"]
    assert has(errors, "IV is a claims.md claim")
    errors = lint_data({**ls_data, "id": "ss_bridge"})["errors"]
    assert has(errors, "id: ss_bridge is already a checker test")
    warnings = lint_data({**ls_data, "code": "QQ", "id": "quiet_quitting"})["warnings"]
    assert has(warnings, "check_output.py does not list QQ")


def test_lint_persona_and_cell_errors(ls_data):
    ls_data["personas"] = ["working_single", "astronaut"]
    ls_data["cells"] = ["WS", "WS", "XY", "PM"]
    ls_data["cell_options"] = {"WM": {}}
    out = lint_data(ls_data)
    assert has(out["errors"], "personas", "'astronaut' has no cell")
    assert has(out["errors"], "cells: a cell is listed twice")
    assert has(out["errors"], "cells: 'XY' is not a cell")
    assert has(out["warnings"], "cells: PM has no persona")
    assert has(out["errors"], "cell_options.WM: WM is not in cells")


def test_lint_outcome_needs_its_line(ls_data):
    assert has(lint_data({**ls_data, "outcome": "success_below"})["errors"], "outcome_line")
    warnings = lint_data({**ls_data, "outcome_line": 0.5})["warnings"]
    assert has(warnings, "outcome_line: ignored")


def test_lint_opportunity_years_and_label_entries(ls_data):
    ls_data["opportunities"][0]["years"] = [2026, "retirement_year + 1.5"]
    ls_data["secondary"].append({"id": "low_savings_rate"})
    ls_data["p3_secondary"].append({"id": "made_up_test"})
    out = lint_data(ls_data)
    assert has(out["errors"], "opportunities[0].years", "'retirement_year + 1.5'")
    assert has(out["errors"], "secondary: lists the scenario itself")
    assert has(out["warnings"], "p3_secondary: made_up_test is not a known scenario id")
    # Trial B: a drafted year called the symbol like a screen function
    ls_data["opportunities"][0]["years"] = ["claim_year()", "claim_year() + 1"]
    out = lint_data(ls_data)
    assert has(out["errors"], "'claim_year()' calls a year symbol: write 'claim_year'")
    assert has(out["errors"], "'claim_year() + 1' calls a year symbol: write 'claim_year + 1'")


def test_lint_slot_partner_and_composite_errors(ls_data):
    ls_data["slots"] = {"P5": "PS-H", "P8": "contribution_pre_tax"}
    ls_data["cell_options"]["PS"]["partner"] = "ZZ"
    ls_data["cell_options"]["PM"]["partner"] = "LS"
    ls_data["cell_options"]["PM"]["p8"] = "salary"
    ls_data["composites"] = [{"partner": "QQ", "cell": "PS-H"}]
    errors = lint_data(ls_data)["errors"]
    assert has(errors, "slots.P5: PS-H is not in cells")
    assert has(errors, "slots.P8: 'contribution_pre_tax' is not a record field")
    assert has(errors, "cell_options.PS.partner: ZZ is not a defined scenario")
    assert has(errors, "cell_options.PM.partner: a scenario cannot partner itself")
    assert has(errors, "composites[0].cell: PS-H is not in cells")
    assert has(errors, "composites[0].partner: QQ is not a defined scenario")
    assert not has(errors, "cell_options.PM.p8")


def test_lint_targets_levels_and_heir_rate(ls_data):
    ls_data["targets"] = {"P9": {"fire_min": 0.8}, "P1": {"fire_low": 0.8, "fire_max": 1.2}}
    ls_data["levels"] = [
        {"metric": "wealth", "stat": "p50", "min": 1},
        {"metric": "net_to_heir", "stat": "p99", "min": 1},
        {"metric": "net_to_heir", "stat": "p50", "min": 5, "max": 1},
        {"metric": "net_to_heir", "stat": "p50", "slots": ["P0"], "max": 1},
        {"metric": "net_to_heir", "stat": "p50"},
    ]
    ls_data["heir_rate"] = 1.2
    out = lint_data(ls_data)
    assert has(out["errors"], "targets.P9: not a slot")
    assert has(out["errors"], "targets.P1.fire_low: unknown")
    assert has(out["errors"], "targets.P1.fire_max: 1.2 is not a share")
    assert has(out["errors"], "levels[0].metric: unknown 'wealth'")
    assert has(out["errors"], "levels[1].stat: unknown 'p99'")
    assert has(out["errors"], "levels[2]: min 5 is above max 1")
    assert has(out["errors"], "levels[3].slots: 'P0' is not a slot")
    assert has(out["warnings"], "levels[4]: no min or max")
    assert has(out["errors"], "heir_rate")


def test_targets_side_tests(defs, ls_data):
    assert defs["LS"].side_tests() is None  # the harness's default list
    ls_data["targets"] = {"side_tests": ["tax_torpedo", "niit"], "P1": {"leak_max": 0.04}}
    assert lint_data(ls_data)["errors"] == []
    assert D.Definition.model_validate(ls_data).side_tests() == ["tax_torpedo", "niit"]
    ls_data["targets"] = {"side_tests": ["tax_torpedo", "no_such_test"]}
    assert has(lint_data(ls_data)["errors"], "targets.side_tests: 'no_such_test' is not")
    ls_data["targets"] = {"side_tests": {"P1": 0.5}}
    assert has(lint_data(ls_data)["errors"], "targets.side_tests: expected a list")
    ls_data["targets"] = {"P1": ["tax_torpedo"]}
    assert has(lint_data(ls_data)["errors"], "targets.P1: expected a mapping")


# ---------------------------------------------------------------- port: the built specs


def _ids():
    out = sorted({p.name.split("_")[0] for p in SPECS.glob("*_label.yaml")})
    return [i for i in out if i[:2] in CODES and len(i.split("-")) > 2]


def _opps(defn, cell, partner=None):
    out = [
        dict(scenario=defn.id, action=o.action, years=o.years, note=o.note, sized=bool(o.size))
        for o in defn.cell_opportunities(cell)
    ]
    if partner is not None:
        out += [
            dict(
                scenario=partner.id, action=o.action, years=o.years, note=o.note, sized=bool(o.size)
            )
            for o in partner.as_partner_opportunities()
        ]
    return out


def _built_opps(label):
    return [
        dict(
            scenario=o["scenario"],
            action=o["action"],
            years=o["years"],
            note=o.get("note"),
            sized="size_per_year" in o,
        )
        for o in label["opportunities"]
    ]


def test_every_shortfall_spec_is_covered():
    assert len(_ids()) == 80


@pytest.mark.parametrize("pid", _ids())
def test_definitions_reproduce_the_built_specs(pid, defs):
    """Each committed shortfall spec's label settings and P8 field follow from its definition:
    secondaries (ride-alongs the checker added are left out), P2's outcome strength,
    opportunities (all but the measured sizes), interactions, P5 cell, P7 composite."""
    code, slot, cell = pid[:2], int(pid.split("-")[1]), pid.split("-", 2)[2]
    defn = defs[code]
    label = yaml.safe_load((SPECS / f"{pid}_label.yaml").read_text())
    params = yaml.safe_load((SPECS / f"{pid}_record_params.yaml").read_text())
    assert cell in defn.cells
    opts = defn.options(cell)
    built = [
        s
        for s in label["scenarios"]
        if not str(s.get("note", "")).startswith("confirm with checker")
    ]
    prim = [s["id"] for s in built if s["role"] == "primary"]
    second = [{k: v for k, v in s.items()} for s in built if s["role"] == "secondary"]
    partner = defs[opts.partner] if opts.partner else None
    interactions = (
        [dict(a=defn.id, b=partner.id, type=opts.interaction)] if partner is not None else []
    )
    if slot == 7:
        (comp,) = [c for c in defn.composites if c.cell == cell]
        partner = defs[comp.partner]
        assert prim == [defn.id, partner.id]
        assert second == [s.label() for s in defn.secondary + comp.secondary]
        assert _built_opps(label) == _opps(defn, cell, partner)
        assert label["interactions"] == [dict(a=defn.id, b=partner.id, type=comp.interaction)]
        return
    assert prim == [defn.id]
    want = defn.label_secondary(cell, "P3" if slot == 3 else "P1")
    if slot == 2 and defn.p2_outcome_marginal(cell):
        want = [dict(s, strength="marginal") if s["id"] == "median_shortfall" else s for s in want]
    assert second == want
    if slot in (3, 8):
        assert label["opportunities"] == []
    else:
        assert _built_opps(label) == _opps(defn, cell, partner)
    assert label["interactions"] == ([] if slot == 3 else interactions)
    if slot == 5:
        assert defn.slots.P5 == cell
    if slot == 8:
        hidden = [k for k, v in params["fields"].items() if v == {"missing": True}]
        assert hidden == [defn.p8_field(cell)]


@pytest.mark.parametrize("code", CODES)
def test_p5_and_p7_specs_exist_exactly_where_defined(code, defs):
    defn = defs[code]
    ids = [i for i in _ids() if i.startswith(code)]
    assert sorted({i.split("-", 2)[2] for i in ids if i[3] == "1"}) == sorted(defn.cells)
    assert [i for i in ids if i[3] == "5"] == [f"{code}-5-{defn.slots.P5}"]
    assert [i for i in ids if i[3] == "7"] == [f"{code}-7-{c.cell}" for c in defn.composites]


def test_isolation_margins_match_the_catalog(defs):
    """The isolation block in references/shortfall.md lists each cause's healthy margin."""
    want = {
        "LS": ["savings_rate() >= 0.165"],
        "ES": ["spending_ratio() <= 0.76", "savings_need_ratio() <= 0.42"],
        "LB": ["balance_ratio() >= 0.80"],
        "UB": ["bridge_years() <= 1"],
        "UE": ["retirement_age() >= 55"],
    }
    assert {c: d.isolation for c, d in defs.items()} == want
    for code, defn in defs.items():
        assert not defn.key_dial.is_bad(defn.key_dial.healthy), code


def test_model_dump_round_trips(defs):
    for defn in defs.values():
        data = copy.deepcopy(defn.model_dump())
        assert D.Definition.model_validate(data) == defn.model_copy(update={"source": None})
