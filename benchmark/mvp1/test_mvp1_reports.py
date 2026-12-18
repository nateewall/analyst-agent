"""The MVP1 reports (need_table, replay_table, tax_check, decision_effects,
weakness_table, packet_table, path_table, phase_table, tag_table, worse_table,
packet2_table, label_table) against the code that writes them.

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
from analyst_agent.contracts import TaxYear
from analyst_agent.placeholders import PROTECTED_TERMS, MarketSet
from analyst_agent.weaknesses import INTERIM_LIBRARY_VERSION
from analyst_agent.weaknesses.interim import Facts, RowsError
from benchmark.mvp1 import (
    decision_effects,
    guard_seeds,
    label_table,
    need_table,
    packet2_table,
    packet_table,
    path_table,
    phase_table,
    replay_table,
    study,
    tag_table,
    tax_check,
    weakness_table,
    worse_table,
)

HERE = Path(__file__).resolve().parent
TABLES = {
    "label_table": label_table,
    "need_table": need_table,
    "packet2_table": packet2_table,
    "packet_table": packet_table,
    "path_table": path_table,
    "phase_table": phase_table,
    "replay_table": replay_table,
    "tag_table": tag_table,
    "tax_check": tax_check,
    "weakness_table": weakness_table,
    "worse_table": worse_table,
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
    "ss_bridge": (0, 30, 0, 114),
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


def test_the_weakness_table_keeps_its_br_diagnostic():
    saved = _saved("weakness_table")
    assert saved["br_diagnostic"] == json.loads(
        json.dumps(weakness_table.br_diagnostic(saved["rows"]))
    )


def _timing_rows(ages: list[tuple]) -> list[TaxYear]:
    """Plan years from 2026 with ``ages[i]`` in year ``i``, for `claim_timing`, which reads
    the years and ages; the other fields are zero, on a two-step bracket schedule."""
    zero = {n: 0.0 for n, f in TaxYear.model_fields.items() if f.annotation is float}
    other = dict(funded=True, irmaa_tier=0, bracket_room=None, conversion_room=None)
    brackets = dict(bracket_rates=(0.10, 0.12), bracket_tops=(23_850.0, None))
    return [
        TaxYear(**zero | other | brackets, year=2026 + i, plan_year=i, ages=a)
        for i, a in enumerate(ages)
    ]


def _single(years: int = 30) -> list[TaxYear]:
    """A single of 62 in 2026 (born 1964), living ``years`` plan years."""
    return _timing_rows([(62 + i,) for i in range(years)])


def _facts(births: tuple, claims: tuple, pias: tuple | None = None) -> Facts:
    pias = pias or (2_500.0,) * len(births)
    return Facts(birth_years=births, claim_ages=claims, pia_monthly=pias, start_savings=None)


@pytest.mark.parametrize(("age", "present"), [(65.0, True), (65 + 1 / 12, False)])
def test_the_earlier_bridge_rule_reads_a_claim_at_65_or_earlier(age, present):
    got = weakness_table.claim_timing(_single(), _facts((1964,), (age,)))
    assert got == {"present": present, "claim_age": round(age, 6), "horizon_age": 91}


@pytest.mark.parametrize(("years", "present"), [(24, True), (23, False)], ids=["85", "84"])
def test_the_earlier_bridge_rule_needs_the_claimant_in_the_plan_to_85(years, present):
    got = weakness_table.claim_timing(_single(years), _facts((1964,), (62.0,)))
    assert (got["present"], got["horizon_age"]) == (present, 61 + years)


def test_the_earlier_bridge_rule_reads_a_couples_earliest_claim_still_to_come():
    rows = _timing_rows([(62 + i, 60 + i) for i in range(30)])
    got = weakness_table.claim_timing(rows, _facts((1964, 1966), (67.0, 62.0)))
    assert got == {"present": True, "claim_age": 62.0, "horizon_age": 89}
    # A claim made before the plan is not one still to come.
    got = weakness_table.claim_timing(rows, _facts((1955, 1966), (62.0, 67.0)))
    assert got == {"present": False, "claim_age": 67.0, "horizon_age": 89}


def test_the_earlier_bridge_rule_gives_a_tie_to_the_first_person():
    rows = _timing_rows([(62 + i if i < 18 else None, 62 + i) for i in range(30)])
    got = weakness_table.claim_timing(rows, _facts((1964, 1964), (64.0, 64.0)))
    assert got == {"present": False, "claim_age": 64.0, "horizon_age": 79}


@pytest.mark.parametrize(
    "facts",
    [_facts((1955,), (62.0,)), _facts((1964,), (62.0,), (0.0,)), None],
    ids=["claimed-before-the-plan", "no-benefit", "no-plan-facts"],
)
def test_the_earlier_bridge_rule_is_none_with_no_claim_still_to_come(facts):
    assert weakness_table.claim_timing(_single(), facts) is None
    assert weakness_table.claim_timing([], _facts((1964,), (62.0,))) is None


def test_the_earlier_bridge_rule_raises_on_facts_for_another_number_of_people():
    with pytest.raises(RowsError):
        weakness_table.claim_timing(_single(), _facts((1964, 1966), (67.0, 62.0)))


def test_the_weakness_tables_headline_is_the_one_the_agent_spec_cites():
    from analyst_agent.weaknesses.interim import LABELS

    saved = _saved("weakness_table")
    scores = saved["scores"]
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
    # The agreement table lists the scored rules; an unscored rule has no score to cite.
    assert weakness_table.UNSCORED == ("ss_bridge",)
    assert list(table) == [LABELS[w] for w in scores if w not in weakness_table.UNSCORED]
    for wid, s in scores.items():
        assert (s["records"], s["funded"], s["none_one_plan_only"]) == (n, funded, 0), wid
        statuses = tuple(s["statuses"][k] for k in weakness_table.STATUSES)
        assert statuses == WEAKNESS_STATUSES[wid], wid
        cited = (s["label"], s["label_funded"], s["label_short"], s["checker"])
        if wid in weakness_table.UNSCORED:
            assert cited == (None, None, None, None), wid
            continue
        assert table[LABELS[wid]] == cited, wid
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
    # The earlier bridge rule, kept as a diagnostic of the benchmark's BR label.
    br = saved["br_diagnostic"]
    assert (br["label"], br["checker"]) == (n, n)
    assert f"matches it on {br['label']}" in text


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
    # on them, every rule but shortfall risk, the bridge's value and window, and every
    # label and checker verdict. The bridge's verdict, status and the success it read
    # depend on the paths, as shortfall risk's do: the record's share is over its line.
    # The record's optimized plan fires both of RMD tax pressure's other triggers.
    from analyst_agent import placeholders

    rid = "IV-4_r0"
    tiny = MarketSet("mvp1-reports-test", 6, 1001, "run")
    monkeypatch.setitem(placeholders.MARKET_SETS, tiny.name, tiny)
    monkeypatch.setattr(weakness_table, "MARKET_SET", tiny.name)
    row = json.loads(json.dumps(weakness_table._one(rid)))
    saved = _row("weakness_table", rid)
    for key in ("status", "objective", "need", "years"):
        assert row[key] == saved[key], key
    bridge = row["rules"]["ss_bridge"]
    assert bridge["base"]["value"] > 0.3 and bridge["claim_timing"]["claim_age"] == 70.0
    paths = ("base", "optimized", "status", "base_detail", "optimized_detail")
    for wid in weakness_table.RULE_IDS:
        got, want = row["rules"][wid], saved["rules"][wid]
        if wid == "shortfall_risk":
            got, want = ({k: v for k, v in rule.items() if k not in paths} for rule in (got, want))
        if wid == "ss_bridge":
            # Its value and window; not its verdict, status or the success it read.
            for rule in (got, want):
                for plan in weakness_table.PLANS:
                    rule[plan] = rule[plan]["value"]
                    del rule[f"{plan}_detail"]["success"]
                del rule["status"]
        assert got == want, wid
    detail = row["rules"]["rmd_pressure"]["optimized_detail"]
    assert detail["in_24"] and detail["irmaa"]
    assert row["rules"]["rmd_pressure"]["status"] == "resolved"


# the packet table ----------------------------------------------------------------------


def test_the_packet_tables_totals_are_its_rows():
    saved = _saved("packet_table")
    assert saved["totals"] == packet_table.totals(saved["rows"])


def test_both_code_written_texts_pass_the_guard_on_every_answered_record():
    saved = _saved("packet_table")
    answered = [r for r in saved["rows"] if r["status"] == "answered"]
    assert len(answered) == len(saved["rows"]) == 144
    for row in answered:
        for text in packet_table.TEXTS:
            guard = row["guard"][text]
            assert (guard["strict"], guard["lenient"], guard["failed"]) == (True, True, []), (
                row["record_id"],
                text,
            )
        # A Markdown list of the must-say claims passes; a flipped status is blocked.
        canaries = row["canaries"]
        assert canaries["markdown"] is True, row["record_id"]
        has_weakness = any(w["status"] != "absent" for w in row["weaknesses"])
        assert canaries["status_flipped_blocked"] is (True if has_weakness else None)
        # A new weakness put on the list of those still present is blocked.
        has_new = any(w["status"] == "new" for w in row["weaknesses"])
        assert canaries["new_merged_blocked"] is (True if has_new else None), row["record_id"]
    new_on = [r["record_id"] for r in answered if r["canaries"]["new_merged_blocked"]]
    assert new_on == ["SR-5_r3", "SR-5_r4", "SR-5_r7"]
    totals = saved["totals"]
    assert (totals["need"]["short"], totals["need"]["funded"]) == (32, 112)
    # The earlier claim is left out on one record only, where every claim to come is early.
    dropped = {r["record_id"]: r["dropped"] for r in answered if r["dropped"]}
    assert dropped == {
        "SR-7_r4": [
            {
                "option": "earlier_claim",
                "reason": "every claim still to come is already before full retirement age",
            }
        ]
    }
    # No yearly figure and no protected term reaches the table.
    text = (HERE / "packet_table.md").read_text().lower()
    assert not any(term in text for term in PROTECTED_TERMS)


def test_no_table_or_doc_states_how_many_rmd_years_the_rule_reads():
    # The count is a protected threshold (`Thresholds.rmd_rows`): tables and docs say
    # "the first RMD years", never how many.
    from analyst_agent.weaknesses.interim import T

    n = T.rmd_rows
    word = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}.get(n, str(n))
    said = (f"first {n} rmd", f"first {word} rmd", f" {word} rmd year", f" {n} rmd year")
    root = HERE.parents[1]
    files = [
        *HERE.glob("*.md"),
        *HERE.glob("*.py"),
        *(root / "docs").rglob("*.md"),
        root / "README.md",
    ]
    for path in files:
        text = path.read_text().lower()
        assert not any(phrase in text for phrase in said), path


def test_the_packet_table_is_packet_ones_last_record():
    # Retired at build step 6: the harness serves packet 2. Its committed table stays as
    # packet 1's record, under the versions it ran on; a full run is refused.
    versions = _saved("packet_table")["versions"]
    assert (versions["prompts"], versions["guard_policy"], versions["packet"]) == (
        "0.3.1",
        "placeholder-2",
        "1",
    )
    assert (versions["weaknesses"], versions["weakness_contract"]) == ("interim-0.4", "0.5.0")
    with pytest.raises(SystemExit):
        packet_table.main([])


# path_table ----------------------------------------------------------------------------


def test_the_path_table_ran_the_codes_engine_on_every_record(pinned):
    from benchmark.mvp1 import records

    saved = _saved("path_table")
    assert saved["versions"] == replay_table.engine_versions()
    assert [r["record_id"] for r in saved["rows"]] == records.record_ids(saved["draws"])
    assert saved["draws"] == 14


def test_the_path_table_holds_its_equalities_on_every_record():
    answered = [r for r in _saved("path_table")["rows"] if r["status"] == "answered"]
    assert answered
    for r in answered:
        funded = r["funded"]
        assert (
            funded["both"] + funded["only_base"] + funded["only_optimized"] + funded["neither"]
            == 1000
        ), r["record_id"]
        for subject in ("base", "optimized"):
            s = r[subject]
            assert all(s["equalities"].values()), (r["record_id"], subject)
            assert s["same_on_and_off"] and s["trace_ok"], (r["record_id"], subject)
            # The funded count is the probability of success, as a count of 1,000.
            assert funded[subject] == round(1000 * s["metrics"]["probability_of_success"])
            # A year short within the tolerance is short at the simulator's precision.
            assert s["short_years_within_tolerance"] <= s["short_years"]
            estate = s["estate"]
            assert estate["after_heirs_tax"] <= estate["before_heirs_tax"]


def test_the_path_table_has_the_replay_tables_figures():
    # The records both tables ran have the same metrics: the two committed tables agree.
    # (That step 1 changed no figure shows in replay_table.json's history: its metrics
    # are as committed before the step.)
    replayed = {r["record_id"]: r for r in _saved("replay_table")["rows"]}
    shared = 0
    for r in _saved("path_table")["rows"]:
        other = replayed.get(r["record_id"])
        if other is None:
            continue
        assert r["status"] == other["status"], r["record_id"]
        if r["status"] == "answered":
            shared += 1
            for subject in ("base", "optimized"):
                assert r[subject]["metrics"] == other[subject]["metrics"], r["record_id"]
    assert shared


# phase_table ---------------------------------------------------------------------------


def test_the_phase_table_ran_the_codes_engine_and_rules_on_every_record(pinned):
    from benchmark.mvp1 import records

    saved = _saved("phase_table")
    assert saved["versions"] == phase_table.table_versions()
    assert saved["versions"]["comparison_rules"] == "phases-0.3"
    assert [r["record_id"] for r in saved["rows"]] == records.record_ids(saved["draws"])
    assert saved["draws"] == 14


def test_the_phase_tables_totals_are_its_rows():
    saved = _saved("phase_table")
    assert saved["totals"] == phase_table.totals(saved["rows"])


def test_the_phase_table_holds_its_identities_and_the_designs_counts():
    rows = _saved("phase_table")["rows"]
    answered = [r for r in rows if r["status"] == "answered"]
    assert len(answered) == 252
    for r in answered:
        assert r["identities"]["partition"], r["record_id"]
        for key, tol in phase_table.TOL.items():
            assert r["identities"][key] <= tol, (r["record_id"], key)
    # Every count no floor decides is the design's.
    assert phase_table.problems(rows) == []


def test_the_phase_table_ends_at_the_path_tables_paths_funded():
    # Paths funded through the last phase are the paths the plan funds: the probability
    # of success, as a count.
    funded = {r["record_id"]: r["funded"] for r in _saved("path_table")["rows"]}
    for r in _saved("phase_table")["rows"]:
        if r["status"] != "answered":
            continue
        last = r["phases"][-1]
        for subject in ("base", "optimized"):
            assert last[subject]["paths_funded"] == funded[r["record_id"]][subject], r["record_id"]


def test_the_phase_table_prints_the_specs_worked_example():
    row = next(r for r in _saved("phase_table")["rows"] if r["record_id"] == "IV-1_r0")
    first, last = row["table"][0], row["table"][-1]
    assert (first["first"], first["last"], last["first"], last["last"]) == (2026, 2032, 2050, 2059)
    lines = {line[0]: line[1:3] for line in first["lines"]}
    assert lines["roth_conversion"] == ["$84,100", "$0"]
    assert lines["bracket"] == ["12% (7 of 7)", "No taxable income (6 of 7)"]
    lines = {line[0]: line[1:3] for line in last["lines"]}
    assert lines["tax_paid_to_date"] == ["$280,981", "$353,805"]
    assert lines["savings_held"] == ["$1,727,256", "$1,700,669"]
    # No protected term reaches the table.
    text = (HERE / "phase_table.md").read_text().lower()
    assert not any(term in text for term in PROTECTED_TERMS)


# tag_table -----------------------------------------------------------------------------


def test_the_tag_table_ran_the_codes_engine_library_and_rules_on_every_record(pinned):
    from benchmark.mvp1 import records

    saved = _saved("tag_table")
    assert saved["versions"] == tag_table.table_versions()
    assert (saved["versions"]["weaknesses"], saved["versions"]["weakness_contract"]) == (
        "interim-0.4",
        "0.5.0",
    )
    assert [r["record_id"] for r in saved["rows"]] == records.record_ids(saved["draws"])
    assert saved["draws"] == 14


def test_the_tag_tables_totals_are_its_rows():
    saved = _saved("tag_table")
    assert saved["totals"] == tag_table.totals(saved["rows"])


def test_every_tag_keeps_the_tag_table_and_the_reader_check_passes():
    rows = _saved("tag_table")["rows"]
    assert sum(r["status"] == "answered" for r in rows) == 252
    assert tag_table.problems(rows) == []
    totals = _saved("tag_table")["totals"]
    assert totals["reader"]["pass"] and totals["reader"]["plans"] > 0
    # Each route of the reader check had a plan to read, and passed on every plan.
    for name in tag_table.READER_ROUTES:
        route = totals["reader"]["routes"][name]
        assert route["pass"] and route["plans"] > 0, name
    # Shortfall risk, the bridge and the early years' gap are never tagged.
    for wid in ("shortfall_risk", "ss_bridge", "early_access"):
        assert totals["tagged"][wid] == 0


@pytest.mark.parametrize("rid", ["BU-1_r0", "IV-1_r0"])
def test_the_balance_route_is_a_bound_and_the_growths_are_the_plans(pinned, rid, monkeypatch):
    """On a plan tax bracket usage is tagged on, the balance route forms bounds and each
    holds (the line at most what the accounts open a counted year with, to the printed
    dollar), and today's form without the split is never tighter than the split; and the
    growth a reader takes from printed figures is the mean path's own, which is constant,
    on a plan that converts as on one that does not."""
    from analyst_agent import Analyst
    from analyst_agent.phases import rules
    from benchmark.mvp1 import records
    from benchmark.mvp1.convert import record_to_plan

    spec, _ = records.split_id(rid)
    deps = phase_table._deps()
    comparison = (
        Analyst(deps).run(record_to_plan(records.record(rid), rid, spec=spec).plan).comparison
    )
    sims = {
        r.body["subject"]: [TaxYear.model_validate(y) for y in r.body["yearly"]]
        for r in deps.log.of("engine_run")
        if r.body["run_kind"] == "simulate"
    }
    distances = tag_table.balance_bounds(comparison, sims)
    assert all(line == "bu_excess" and d >= -1.0 for line, d in distances)
    if rid == "BU-1_r0":
        assert distances
        monkeypatch.setattr(rules, "ACCOUNT_SPLIT_SHOWN", False)
        today = tag_table.balance_bounds(comparison, sims)
        assert len(today) == len(distances)
        assert all(d0 >= d1 - 1.0 for (_, d0), (_, d1) in zip(today, distances, strict=True))
    growths = [
        g
        for rows in sims.values()
        for g in (
            tag_table.growth_today(rows, comparison.phases),
            tag_table.growth_hsa(rows, comparison.phases),
        )
        if g is not None
    ]
    assert growths and max(growths) - min(growths) < 1e-3


def test_a_tagged_phase_changed_in_the_phase_table():
    changed = {
        r["record_id"]: {p["id"]: p["change"]["changed"] for p in r["phases"]}
        for r in _saved("phase_table")["rows"]
        if r["status"] == "answered"
    }
    for r in _saved("tag_table")["rows"]:
        if r["status"] != "answered":
            continue
        assert {p: c for p, _, c in r["phases"]} == changed[r["record_id"]], r["record_id"]
        for _, phase_id, *_ in r["tags"]:
            assert changed[r["record_id"]][phase_id], (r["record_id"], phase_id)


def test_the_tag_table_holds_no_distance_and_no_taxable_income_beside_a_count():
    saved = _saved("tag_table")
    keys = {
        "record_id", "spec", "status", "phases", "tags", "moved", "present", "untagged",
        "refused", "placed", "rmd_sides", "links", "first_rmd_link", "converts", "broken",
        "reader",
    }  # fmt: skip
    for r in saved["rows"]:
        if r["status"] == "answered":
            assert set(r) == keys, r["record_id"]
            assert set(r["reader"]) == {"bounds", "pass", "routes"}
            assert set(r["reader"]["routes"]) == set(tag_table.READER_ROUTES)
            for route in r["reader"]["routes"].values():
                assert set(route) == {"bounds", "pass"}
    text = json.dumps(saved).lower()
    assert "taxable_income" not in text and "distance" not in text
    md = (HERE / "tag_table.md").read_text()
    assert "$" not in md
    assert not any(term in md.lower() for term in PROTECTED_TERMS)


# worse_table ---------------------------------------------------------------------------


def test_the_worse_table_ran_the_codes_engine_and_rules_on_every_record(pinned):
    from benchmark.mvp1 import records

    saved = _saved("worse_table")
    assert saved["versions"] == worse_table.table_versions()
    assert saved["versions"]["comparison_rules"] == "phases-0.3"
    assert [r["record_id"] for r in saved["rows"]] == records.record_ids(saved["draws"])
    assert saved["draws"] == 14
    assert saved["path_tax_detail"] is True


def test_the_worse_tables_totals_are_its_rows():
    saved = _saved("worse_table")
    assert saved["totals"] == worse_table.totals(saved["rows"])


def test_every_worse_or_larger_reading_has_a_basis():
    saved = _saved("worse_table")
    rows, totals = saved["rows"], saved["totals"]
    assert sum(r["status"] == "answered" for r in rows) == 252
    assert worse_table.problems(rows) == []
    assert totals["no_basis"] == [] and totals["read_back"] == []
    assert totals["trace_missing"] == []
    for r in rows:
        for metric, shows, _reads, _worse, must, cause, _basis, _because in r["readings"]:
            assert shows == "worse" or must, (r["record_id"], metric)
            assert cause in ("exact", "pattern", "none") if must else cause == "not said"


def test_the_worse_table_flags_an_exact_treatment_on_a_link_that_failed():
    import copy

    rows = copy.deepcopy(_saved("worse_table")["rows"])
    br = next(r for r in rows if r["record_id"] == "BR-7_r3")
    for x in br["readings"]:
        if x[0] in ("probability_of_success", "early_retirement_risk"):
            assert x[5] == "exact" and x[7] == [[True, True]]
            x[7] = [[False, False]]
    found = [f for f in worse_table.problems(rows) if f.startswith("BR-7_r3")]
    assert len(found) == 2 and all("failed" in f for f in found)


def test_the_worse_table_flags_spending_said_lower_within_its_floor():
    import copy

    rows = copy.deepcopy(_saved("worse_table")["rows"])
    x = next(
        x
        for r in rows
        if r["status"] == "answered"
        for x in r["readings"]
        if x[0] == "sustainable_spending" and x[2] == "about the same"
    )
    x[2:6] = ["lower", True, True, "none"]
    assert any("sustainable spending reads lower" in f for f in worse_table.problems(rows))


def test_the_worse_table_reads_what_each_reading_is_said_as_on_its_own():
    said = worse_table._said_as
    fewer = {m: [250, 241, 249, 240] for m in worse_table.STRESS}
    more = {m: [250, 241, 249, 245] for m in worse_table.STRESS}
    # A stress is worse when fewer paths are funded under it, whatever it shows.
    assert said("inflation_risk", "same", fewer, "same") == ["same", True, True]
    assert said("inflation_risk", "worse", more, "same") == ["larger", False, True]
    assert said("inflation_risk", "better", more, "same") == ["smaller", False, False]
    # Spending by its floor, not by how it shows.
    assert said("sustainable_spending", "worse", more, "same") == ["about the same", False, False]
    assert said("sustainable_spending", "worse", more, "lower") == ["lower", True, True]
    assert said("shortfall_severity", "worse", more, "same") == ["larger", False, True]
    assert said("probability_of_success", "worse", more, "same") == ["worse", True, True]
    assert said("median_net_to_heirs", "better", more, "same") == ["better", False, False]


def test_the_worse_tables_link_details_add_up():
    t = _saved("worse_table")["totals"]
    assert set(t["bracket_lower_fails"]) == {"total_tax", "effective_rate", "bracket"}
    for about, split in t["bracket_lower_fails"].items():
        link = t["links"][f"bracket_from_income:lower:{about}"]
        assert sum(split.values()) == link["tested"] - link["passed"], about
    for way, n in t["income_parts_decided"].items():
        assert 0 < n <= t["links"][f"income_parts:{way}"]["tested"], way
    md = (HERE / "worse_table.md").read_text()
    assert "| What | This run | Expected |" in md and "(design: holds 2,733)" in md


def test_the_worse_tables_path_sets_are_the_path_tables():
    funded = {r["record_id"]: r["funded"] for r in _saved("path_table")["rows"]}
    for r in _saved("worse_table")["rows"]:
        if r["status"] != "answered":
            continue
        sets = {k: v for k, v in funded[r["record_id"]].items() if k not in ("base", "optimized")}
        assert r["sets"] == sets, r["record_id"]


def test_the_worse_tables_lifetime_tax_is_the_phase_tables():
    moved = {
        r["record_id"]: r["rollup"]["lifetime_tax"]["moved"]
        for r in _saved("phase_table")["rows"]
        if r["status"] == "answered"
    }
    for r in _saved("worse_table")["rows"]:
        if r["status"] == "answered":
            assert r["lifetime"]["moved"] == moved[r["record_id"]], r["record_id"]


def test_what_shows_worse_is_what_the_packet_table_said():
    # Success is the headline, never a worse-metric claim.
    said = {
        r["record_id"]: sorted(w["metric"] for w in r["worse"])
        for r in _saved("packet_table")["rows"]
        if r["status"] == "answered"
    }
    rows = {r["record_id"]: r for r in _saved("worse_table")["rows"]}
    assert said
    for rid, metrics in said.items():
        shows = rows[rid]["shows"]
        worse = sorted(
            m for m, w in shows.items() if w == "worse" and m != "probability_of_success"
        )
        assert metrics == worse, rid


def test_the_worse_table_prints_the_specs_worked_examples():
    iv = _row("worse_table", "IV-1_r0")
    assert iv["example"]["pre_ss_parts"] == {
        "ordinary_income": 636_827,
        "roth_conversion": 589_048,
        "pretax_withdrawal": 49_700,
        "interest": -1_921,
        "deduction": 183_148,
        "taxable_income": 453_679,
    }
    assert iv["example"]["pre_ss_parts_link"] == [True, True]
    mix = iv["example"]["severity_mix"]
    assert (mix["only_optimized"], mix["under_base_median"], mix["both_fail"]) == (13, 13, 210)
    assert mix["like"] == [11.8, 11.6] and mix["passed"] and mix["because"]
    assert iv["stress"]["inflation_risk"] == [196, 145, 199, 146]
    bu = _row("worse_table", "BU-1_r0")
    assert bu["example"]["account_empty"] == [["base", "last_ten", 2044, True]]
    br = _row("worse_table", "BR-7_r3")
    ob = br["path_tests"]["only_base"]
    assert (ob["paths"], ob["holds"], ob["last_year"]) == (4, 4, 4)
    assert {x[1] for x in ob["rows"]} == {34}
    assert (ob["extra"][0], ob["extra"][2]) == (49_125, 81_158)
    assert (ob["held"][0], ob["held"][2]) == (18_681, 52_340)
    assert br["spending_change"] == -555.03
    said = {x[0]: x[2:6] for x in br["readings"]}
    assert said["probability_of_success"] == ["worse", True, True, "exact"]
    assert said["sustainable_spending"] == ["lower", True, True, "none"]
    md = (HERE / "worse_table.md").read_text()
    assert "$49,125 to $81,158" in md and "$18,681 to $52,340" in md


def test_the_worse_table_holds_no_trace_and_no_protected_term():
    saved = _saved("worse_table")
    keys = {
        "record_id", "spec", "status", "shows", "readings", "spending_change", "spending_moved",
        "stress",
        "stress_set_differs", "sets", "severity", "path_tests", "lifetime", "links", "trace",
        "switch", "read_back",
    }  # fmt: skip

    def longest(value) -> int:
        if isinstance(value, dict):
            return max((longest(v) for v in value.values()), default=0)
        if isinstance(value, list):
            return max([len(value), *(longest(v) for v in value)])
        return 0

    for r in saved["rows"]:
        if r["status"] != "answered":
            continue
        rid = r["record_id"]
        assert set(r) - {"example"} == keys, rid
        assert ("example" in r) == (rid in worse_table.EXAMPLES), rid
        # Per-path rows only for the paths only the base plan funds, at most one a path.
        for group, test in r["path_tests"].items():
            assert ("rows" in test) == (group == "only_base"), (rid, group)
        if "only_base" in r["path_tests"]:
            assert len(r["path_tests"]["only_base"]["rows"]) == r["sets"]["only_base"]
        assert longest(r) < 1_000, rid
    text = json.dumps(saved)
    assert '"tax_to_date"' not in text and '"savings"' not in text
    md = (HERE / "worse_table.md").read_text().lower()
    assert not any(term in md for term in PROTECTED_TERMS)


# packet2_table -------------------------------------------------------------------------


def test_the_packet2_table_ran_the_codes_engine_and_rules_on_every_record(pinned):
    from benchmark.mvp1 import records

    saved = _saved("packet2_table")
    assert saved["versions"] == packet2_table.table_versions()
    # The harness serves packet 2 (its own version 4) under guard placeholder-3 (build
    # step 6).
    versions = saved["versions"]
    assert (versions["packet"], versions["guard_policy"], versions["prompts"]) == (
        "2.4",
        "placeholder-3",
        "0.4.0",
    )
    assert [r["record_id"] for r in saved["rows"]] == records.record_ids(saved["draws"])
    assert saved["draws"] == 14
    assert saved["path_tax_detail"] is True


def test_the_packet2_tables_totals_are_its_rows():
    saved = _saved("packet2_table")
    assert saved["totals"] == packet2_table.totals(saved["rows"])


def test_packet_2_leaks_nothing_and_leaves_packet_1_as_committed():
    saved = _saved("packet2_table")
    totals = saved["totals"]
    assert totals["leaks"] == {"protected": 0, "rule_line": 0, "single_year": 0}
    # The single-year scan had phases to read.
    assert totals["single_year_checked"] > 0
    # Packet 1's sizes and fields as the committed packet table holds them, on every
    # record it holds, each still answered.
    p1 = totals["packet_1"]
    assert p1["equal"] == p1["compared"] == p1["committed"] == 144
    assert packet2_table.problems(saved["rows"]) == []
    for row in saved["rows"]:
        if row["status"] != "answered":
            continue
        # The load comes only from claims that are must-say.
        must = {k.split(":")[0] for k in row["claims"]["by_kind_tag"] if k.endswith(":must_say")}
        assert set(row["load"]["by_kind"]) <= must
    md = (HERE / "packet2_table.md").read_text().lower()
    assert not any(term in md for term in PROTECTED_TERMS)


def test_every_check_passes_the_code_written_texts_and_catches_its_seeds():
    # The adoption rule of build step 6: each check passes the code-written prose and the
    # plain prose on every plan, and each seeded error is blocked by a check meant to
    # catch it on every plan it fits.
    totals = _saved("packet2_table")["totals"]
    n = totals["answered"]
    for text in packet2_table.TEXTS:
        assert totals["guard"][text]["strict"] == n, text
    canary = totals["canary"]
    assert set(canary["checks"]) >= {
        "phase_scope",
        "cause_words",
        "valence_words",
        "tag_scope",
        "measure_binding",
        "label_words",
    }
    for check, passed in canary["checks"].items():
        assert passed == {"prose": n, "plain": n}, check
    assert set(canary["seeds"]) == set(guard_seeds.SEEDS)
    for name, seed in canary["seeds"].items():
        assert seed["applied"] > 0, name
        assert seed["caught"] == seed["applied"] and seed["missed"] == [], name


# label_table ---------------------------------------------------------------------------


def test_the_label_table_ran_the_codes_engine_rules_and_undo_replays_on_every_record(pinned):
    from benchmark.mvp1 import records

    saved = _saved("label_table")
    assert saved["versions"] == label_table.table_versions()
    assert (saved["versions"]["comparison_rules"], saved["versions"]["undo"]) == (
        "phases-0.3",
        "undo-1",
    )
    assert [r["record_id"] for r in saved["rows"]] == records.record_ids(saved["draws"])
    assert saved["draws"] == 14
    assert saved["path_tax_detail"] is True


def test_the_label_tables_totals_are_its_rows():
    saved = _saved("label_table")
    assert saved["totals"] == label_table.totals(saved["rows"])


def test_every_label_has_its_self_check_and_every_account_line_adds_up():
    saved = _saved("label_table")
    totals = saved["totals"]
    assert totals["answered"] == 252
    assert totals["undo"] == {"undo-1": 252}
    # The self-check computed again on every plan, pass or fail: none failed, and no plan
    # lost its labels for another reason.
    assert totals["undo_reasons"] == {"ok": 252}
    assert label_table.problems(saved["rows"]) == []
    assert totals["label"]["self_check_failed"] == 0
    # A near tie counts among the labels: every tested phase is labelled, none or short.
    label = totals["label"]
    kinds = label["kinds"]
    assert sum(label["labelled"].values()) == kinds.get("label", 0) + kinds.get("tie", 0)
    assert sum(kinds.values()) == label["tested"]
    assert sum(label["labelled_by_phase"].values()) == sum(label["labelled"].values())
    assert label["same_as_lead"] + label["differs"] == sum(label["labelled"].values())
    assert totals["accounts"]["misses"] == 0
    assert totals["leaks"] == {"protected": 0, "rule_line": 0, "single_year": 0}
    # Without the account split, the readers of the heirs' tax rate find no base plan
    # side the design did not (it measured that side only); with it they find more, which
    # the owner ruled disclosable.
    readers = totals["readers"]
    assert readers["off"]["base"]["plans"] <= label_table.DESIGN["readers_split_off"]
    for side in ("base", "optimized"):
        assert readers["on"][side]["plans"] >= readers["off"][side]["plans"]
    # The code-written prose and the plain prose pass the guard on at least the plans
    # they passed before the labels. The reply with the table is measured, not gated:
    # since step 6 the harness guards the prose alone and adds the table after. The reply
    # holds the prose, so it fails wherever the prose does.
    guard = totals["guard"]
    for text in ("prose", "plain"):
        assert guard[text]["strict"] >= label_table.DESIGN["guard"], text
    assert set(guard["reply"]["records"]) >= set(guard["prose"]["records"])
    # The labels add numbers and phrases the prose must hold, and never take one away.
    for row in saved["rows"]:
        if row["status"] == "answered":
            for key in ("numbers", "requires"):
                assert row["load"]["after"][key] >= row["load"]["before"][key], row["record_id"]


def test_the_label_table_holds_no_undone_balance_and_no_rate():
    saved = _saved("label_table")
    text = json.dumps(saved).lower()
    for word in ("before_heirs_tax", "after_heirs_tax", "bequest", "distance", "_balance"):
        assert word not in text, word
    for row in saved["rows"]:
        if row["status"] != "answered":
            continue
        for result in row["readers"].values():
            if result is not None:
                assert all(isinstance(v, bool) for mode in result.values() for v in mode.values())
    md = (HERE / "label_table.md").read_text().lower()
    assert not any(term in md for term in PROTECTED_TERMS)
