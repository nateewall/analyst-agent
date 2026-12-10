"""The MVP1 reports (need_table, replay_table, tax_check, decision_effects,
weakness_table) against the code that writes them.

Each report's markdown is written again from its committed JSON and compared with the
committed markdown. tax_check is solved again on two records, and decision_effects'
Owl solves and mean path and weakness_table's measures on one each, and each is
compared with its committed JSON row, so a change to the engine or the weakness rules
that moves them fails here until the reports are run again. The tests that solve are
skipped unless owlplanner is installed.
"""

import dataclasses
import json
from pathlib import Path

import numpy as np
import pytest

from analyst_agent.config import Settings
from analyst_agent.placeholders import MarketSet
from analyst_agent.weaknesses import INTERIM_LIBRARY_VERSION
from benchmark.mvp1 import (
    decision_effects,
    need_table,
    replay_table,
    study,
    tax_check,
    weakness_table,
)

HERE = Path(__file__).resolve().parent
TABLES = {
    "need_table": need_table,
    "replay_table": replay_table,
    "tax_check": tax_check,
    "weakness_table": weakness_table,
}
# A record on whose mean path each decision of 2026-12-09 shows: Owl solves it
# differently under each law; the cap at Owl's charged target cuts $591 of its
# conversions and the exact target none; the even floor leaves its last year $1,820 short
# and the floor beyond medical costs $54; B0 ends two unfunded years with HSA money left
# and B0h none. Decision 5 (2026-12-10) leaves its mean path as it was, as it does every
# record's.
EVERY_DECISION = "SR-7_r5"


def _saved(name: str) -> dict:
    return json.loads((HERE / f"{name}.json").read_text())


def _row(name: str, rid: str) -> dict:
    return next(r for r in _saved(name)["rows"] if r["record_id"] == rid)


@pytest.fixture
def pinned():
    """Owl's today at the planning date, as the reports ran."""
    pytest.importorskip("owlplanner")
    from analyst_agent.engines.owl import clock

    with clock.pinned(Settings().planning_day):
        yield


# the markdown ------------------------------------------------------------------------


@pytest.mark.parametrize("name", sorted(TABLES))
def test_a_tables_markdown_is_its_json(name):
    saved = _saved(name)
    text = TABLES[name]._markdown(saved["rows"], saved["planning_date"], saved.get("versions"))
    assert text == (HERE / f"{name}.md").read_text()


def test_the_decision_effects_markdown_is_its_json():
    text = decision_effects._markdown(_saved("decision_effects"))
    assert text == (HERE / "decision_effects.md").read_text()


def test_the_replay_tables_tolerance_line_shows_tolerances_above_a_tenth_of_a_percent():
    # Two records' tolerances are just above 0.1% (0.146% and 0.149%); at three decimal
    # places of a fraction they printed as 0.001, inside the range the same line gave.
    rows = [r for r in _saved("replay_table")["rows"] if r["status"] == "answered"]
    tolerance = [r["tolerance"] for r in rows]
    above = sum(t > 1e-3 for t in tolerance)
    assert above == 2
    line = next(
        line
        for line in (HERE / "replay_table.md").read_text().splitlines()
        if line.startswith("- Tolerance:")
    )
    assert f"range {min(tolerance):.3%} to {max(tolerance):.3%}; above 0.1% on {above}" in line
    assert f"{max(tolerance):.3%}" == "0.149%"


# what the outputs record about their settings ----------------------------------------


def test_a_table_names_the_scenario_library_in_use(pinned, monkeypatch):
    from analyst_agent.engines.owl import market

    assert replay_table.engine_versions()["library"] == market.LIBRARY_VERSION
    study.apply(monkeypatch)
    assert replay_table.engine_versions()["library"] == study.LIBRARY_VERSION
    assert study.LIBRARY_VERSION != market.LIBRARY_VERSION


def test_each_step_of_decision_effects_changes_one_setting():
    # The settings, in order: the law, the optimized plan's income target, V0h's HSA
    # floor, the base plan's rule, V0h's top-up order. Each step changes the one its
    # decision names.
    steps = list(decision_effects.STEPS.values())
    changed = [
        [k for k in range(1, 6) if before[k] != after[k]]
        for before, after in zip(steps, steps[1:], strict=False)
    ]
    assert changed == [[1], [2], [3], [4], [5]]
    assert [label.split(":")[0] for label, *_ in steps[1:]] == [
        "Decision 2",
        "Decision 1",
        "Decision 3",
        "Decision 4",
        "Decision 5",
    ]
    law, target = decision_effects.STEPS["law"], decision_effects.STEPS["target"]
    assert decision_effects.FLOOR_FIRST == (law[1], law[2], "beyond_medical", law[5])
    final = decision_effects.STEPS[decision_effects.FINAL]
    assert (target[2], final[4], final[5]) == ("exact", "B0h", "after_roth")


def test_decision_effects_v0h_is_the_engines_rule_at_the_engines_settings():
    # Decisions 1 to 4 are measured with the top-up order of their day; the last step
    # runs the engine's own V0h, and the first study.V0H_EVEN's settings.
    from analyst_agent.engines.owl.replay import rule

    def named(variant, like):
        return dataclasses.replace(variant, name=like.name, label=like.label)

    assert decision_effects.v0h("beyond_medical", "after_roth") is rule.V0H
    old = decision_effects.v0h("beyond_medical", "before_roth")
    assert not old.hsa_beyond_medical_after_roth
    assert dataclasses.replace(named(old, rule.V0H), hsa_beyond_medical_after_roth=True) == (
        rule.V0H
    )
    even = decision_effects.v0h("even", "before_roth")
    assert named(even, study.V0H_EVEN) == study.V0H_EVEN


def test_decision_effects_records_what_each_step_ran_under(pinned):
    # The first step is MVP1 step 3's settings (`study`), the last the engine's, and the
    # output says so, with where the step-3 table it is checked against came from.
    from analyst_agent.engines.owl import market, replay
    from analyst_agent.engines.owl.core import OwlCore
    from analyst_agent.engines.owl.replay import rule

    settings = decision_effects.settings()
    top_up = {after: name for name, after in decision_effects.TOP_UPS.items()}
    assert settings["steps"]["step3"] == {
        "library": study.LIBRARY_VERSION,
        "income_target": study.INCOME_TARGET,
        "hsa_floor": study.V0H_EVEN.hsa_spend_down,
        "hsa_top_up": top_up[study.V0H_EVEN.hsa_beyond_medical_after_roth],
        "base_rule": study.variant_for(None).name,
    }
    assert settings["steps"][decision_effects.FINAL] == {
        "library": market.LIBRARY_VERSION,
        "income_target": OwlCore.income_target,
        "hsa_floor": rule.V0H.hsa_spend_down,
        "hsa_top_up": top_up[rule.V0H.hsa_beyond_medical_after_roth],
        "base_rule": replay.variant_for(None).name,
    }
    assert settings["step3_table"]["rules_revision"] == study.RULE_REVISION
    saved = _saved("decision_effects")
    assert saved["settings"] == settings
    assert saved["versions"]["library"] == market.LIBRARY_VERSION
    assert saved["checks"]["step3"] == {"same": 144, "differ": []}
    text = (HERE / "decision_effects.md").read_text()
    for value in (study.LIBRARY_VERSION, decision_effects.STEP3_COMMIT, "adapter6"):
        assert value in text


def test_a_change_of_half_a_cent_or_less_is_no_change():
    # Two orders of float operations leave dollars about 1e-11 apart: BU-2_r3's median
    # heirs under decision 5, and a few paths' draws on SR-1_r0. That is no change.
    assert decision_effects._moved([5.0, 7.0], [5.0 - 1e-10, 7.0 + 1e-11], money=True) == (
        "unchanged on every record"
    )
    moved = decision_effects._moved([100.0, 5.0], [101.0, 5.0 - 1e-10], money=True)
    assert moved == "up on 1 record (most +$1.00), mean change over all records +$0.50"
    figures = {"median_net_to_heirs": 433_447.88848000776, "probability_of_success": 0.86}
    same = decision_effects.figures_same
    assert same(figures, figures | {"median_net_to_heirs": 433_447.88848000765})
    assert not same(figures, figures | {"median_net_to_heirs": 433_447.9})
    assert not same(figures, figures | {"probability_of_success": 0.861})
    draws = np.zeros((3, 4, 2))  # paths, accounts, years
    other = draws.copy()
    other[1, 2, 0] = 4.8e-12
    other[2, 3, 1] = 0.01
    assert decision_effects.paths_differ(draws, other).tolist() == [False, False, True]


def test_decision_5_reports_no_float_noise_as_a_change():
    text = (HERE / "decision_effects.md").read_text()
    assert "(most -$0.00)" not in text and "(most +$0.00)" not in text
    heirs = next(
        line for line in text.splitlines() if line.startswith("- Records whose median heirs")
    )
    assert "$0.00" not in heirs


# solved again ------------------------------------------------------------------------


@pytest.mark.parametrize("rid", ["IV-2_r0", EVERY_DECISION])
def test_tax_check_solves_a_record_as_committed(rid, pinned):
    row = json.loads(json.dumps(tax_check._one(rid)))
    assert row == _row("tax_check", rid)
    # The income cap cuts conversions at Owl's charged target and none at the exact one.
    assert row["v0h"]["income_cap_owl_target"]["conversions_cut"] > 500.0
    assert row["v0h"]["income_cap"]["conversions_cut"] == 0.0
    if rid == EVERY_DECISION:
        # B0 leaves unfunded years with HSA money in them; B0h draws it, taxed.
        b0, b0h = row["base"]["B0"], row["base"]["B0h"]
        assert b0["unfunded_years_with_hsa_left"] == 2
        assert b0h["unfunded_years_with_hsa_left"] == 0 and b0h["hsa_taxable"] > 1000.0


def test_decision_effects_solves_a_records_mean_path_as_committed(pinned, monkeypatch):
    # The paths are a few, not the run's 1,000: what is compared is what does not
    # depend on them, Owl's solves under each law and every mean-path measure.
    from analyst_agent import placeholders

    tiny = MarketSet("mvp1-reports-test", 6, 1001, "run")
    monkeypatch.setitem(placeholders.MARKET_SETS, tiny.name, tiny)
    monkeypatch.setattr(decision_effects, "MARKET_SET", tiny.name)
    row = json.loads(json.dumps(decision_effects._one(EVERY_DECISION)))
    saved = _row("decision_effects", EVERY_DECISION)
    for key in ("status", "owl", "reaches_65", "mean_path"):
        assert row[key] == saved[key], key
    mean = row["mean_path"]
    federal = mean["federal"]
    assert federal["never"]["base"]["plan"] < federal["2032"]["base"]["plan"] - 10_000.0
    cap = mean["income_cap"]["beyond_medical"]
    assert cap["owl"]["conversions_cut"] > 500.0 and cap["exact"]["conversions_cut"] == 0.0
    floors = mean["floors"]
    assert floors["even"]["last_year"]["shortfall"] > 1000.0
    assert floors["beyond_medical"]["last_year"]["shortfall"] < 100.0
    assert mean["base"]["B0"]["unfunded_years_with_hsa_left"] == 2
    assert mean["base"]["B0h"]["unfunded_years_with_hsa_left"] == 0
    assert mean["top_up"]["before_roth"] == mean["top_up"]["after_roth"]


# the weakness table -------------------------------------------------------------------


AGENT_SPEC = HERE.parents[1] / "docs" / "agent-spec" / "README.md"
# The optimized plan's statuses per rule (resolved, remaining, new, absent), pinned here:
# weakness_table.md shows them, and a change to the rules or the engine that moves one
# fails here until the docs are checked.
WEAKNESS_STATUSES = {
    "income_valley": (42, 7, 3, 92),
    "bracket_usage": (32, 0, 0, 112),
    "shortfall_risk": (0, 38, 0, 106),
    "rmd_pressure": (59, 34, 0, 51),
    "early_access": (0, 0, 0, 144),
    "ss_bridge": (0, 16, 0, 128),
}


def _interim_section() -> str:
    """The agent spec's section on the interim library."""
    text = AGENT_SPEC.read_text()
    return text.split("### The interim library\n", 1)[1].split("\n## ", 1)[0]


def _agreement_table(section: str) -> tuple[list[str], dict[str, tuple[int, ...]]]:
    """The section's agreement table: its header cells, and each weakness's counts."""
    lines = [line for line in section.splitlines() if line.startswith("| ")]
    start = next(i for i, line in enumerate(lines) if line.startswith("| Weakness | All "))
    cells = [[c.strip() for c in line.strip("|").split("|")] for line in lines[start:]]
    header, rows = cells[0], cells[2:]
    return header, {row[0]: tuple(int(c) for c in row[1:]) for row in rows}


def test_the_weakness_tables_scores_are_its_rows():
    saved = _saved("weakness_table")
    scores = {wid: weakness_table.scores(saved["rows"], wid) for wid in weakness_table.RULE_IDS}
    assert saved["scores"] == json.loads(json.dumps(scores))


def test_the_weakness_tables_headline_is_the_one_the_agent_spec_cites():
    from analyst_agent.weaknesses.interim import LABELS

    scores = _saved("weakness_table")["scores"]
    assert list(scores) == list(WEAKNESS_STATUSES) == list(LABELS)
    section = _interim_section()
    header, table = _agreement_table(section)
    n, funded = scores["income_valley"]["records"], scores["income_valley"]["funded"]
    assert (n, funded) == (144, 112)
    assert header == [
        "Weakness",
        f"All {n}",
        f"Funded {funded}",
        f"Short {n - funded}",
        "Matches the light checker",
    ]
    assert list(table) == [LABELS[wid] for wid in scores]
    for wid, s in scores.items():
        assert (s["records"], s["funded"], s["none_one_plan_only"]) == (n, funded, 0), wid
        cited = (s["label"], s["label_funded"], s["label_short"], s["checker"])
        assert table[LABELS[wid]] == cited, wid
        statuses = tuple(s["statuses"][k] for k in weakness_table.STATUSES)
        assert statuses == WEAKNESS_STATUSES[wid], wid
    # The section's other figures: RMD tax pressure's disagreements on short and funded
    # records, and how often the early retirement income gap is None.
    text = " ".join(section.split())
    rm = scores["rmd_pressure"]["disagree_label"]
    extra = sum(e["rule"] and e["need"] == "short" for e in rm)
    missed = sum(not e["rule"] and e["need"] == "funded" for e in rm)
    assert (
        f"finds the weakness on {extra} short records the label does not expect it on, and "
        f"misses it on {missed} funded records"
    ) in text
    assert f"None on {scores['early_access']['none_base']} base plans" in text


def test_the_weakness_table_ran_the_codes_versions(pinned):
    saved = _saved("weakness_table")
    assert saved["versions"] == weakness_table.table_versions()
    assert saved["versions"]["weaknesses"] == INTERIM_LIBRARY_VERSION
    # The same engine as the replay table, and the same probability of success.
    assert saved["replay_table"] == {
        "engine": _saved("replay_table")["versions"]["engine"],
        "differ": [],
    }
    assert saved["versions"]["engine"] == saved["replay_table"]["engine"]


def test_the_weakness_table_measures_a_record_as_committed(pinned, monkeypatch):
    # The paths are a few, not the run's 1,000: what is compared is what does not depend
    # on them, every rule but shortfall risk, and every label and checker verdict. The
    # record's optimized plan fires both of RMD tax pressure's other triggers.
    from analyst_agent import placeholders

    rid = "IV-4_r0"
    tiny = MarketSet("mvp1-reports-test", 6, 1001, "run")
    monkeypatch.setitem(placeholders.MARKET_SETS, tiny.name, tiny)
    monkeypatch.setattr(weakness_table, "MARKET_SET", tiny.name)
    row = json.loads(json.dumps(weakness_table._one(rid)))
    saved = _row("weakness_table", rid)
    for key in ("status", "objective", "need", "years"):
        assert row[key] == saved[key], key
    paths = ("base", "optimized", "status", "base_detail", "optimized_detail")
    for wid in weakness_table.RULE_IDS:
        got, want = row["rules"][wid], saved["rules"][wid]
        if wid == "shortfall_risk":
            got, want = ({k: v for k, v in rule.items() if k not in paths} for rule in (got, want))
        assert got == want, wid
    detail = row["rules"]["rmd_pressure"]["optimized_detail"]
    assert detail["in_24"] and detail["irmaa"]
    assert row["rules"]["rmd_pressure"]["status"] == "resolved"
