"""The log viewer: text alignment, claim matching, guard pins, and a page over a real log.

The page-level tests run six records through Owl with the offline faulty policy (one
record per fault, no model call), so they skip when Owl is not installed. That log is
written with packet 1, as the paid slice of 2026-12-14 was (the Owl engines with no
replay rules named), since the viewer must still load such a log; a short packet-2 log
checks what build step 6 changed (the six new checks, the code-written reply with its
table). The viewer's packet-2 pages are build step 7.
"""

from __future__ import annotations

import copy
import dataclasses
import json
import re
import shutil
import subprocess
from types import SimpleNamespace as NS

import pytest

from analyst_agent.contracts import ExplanationPacket
from analyst_agent.explain import guard as G
from analyst_agent.explain.render import code_written_prose, plain_render, standard_honest_reply
from analyst_agent.harness.run import guard_record
from analyst_agent.logs import read_log
from analyst_agent.weaknesses import interim as I
from benchmark.mvp1 import baseline, guard_seeds
from benchmark.mvp1 import log_view as V

# One record per fault, in `baseline.FAULTS` order (a run gives record i fault i % 6).
IDS = ["SR-4_r0", "BR-7_r1", "SR-1_r2", "IV-5_r0", "SR-5_r3", "SR-4_r1"]
OUTCOMES = ["model sent", "blocked", "blocked", "blocked", "declined", "call failed"]


# text alignment ---------------------------------------------------------------------


def test_offsets_into_the_canonical_text_map_back_to_the_raw_text():
    raw = "It’s 12 points — a “big” gap.  Next one."
    om = V.OffsetMap(raw)
    assert om.canon == G.canon(raw) != raw
    for word in ("points", "big", "gap", "Next one"):
        k = om.canon.find(word)
        a, b = om.span(k, k + len(word))
        assert raw[a:b] == word and om.faithful(k, k + len(word))
    k = om.canon.find("12 points")
    a, b = om.span(k, k + len("12 points"))
    assert raw[a:b] == "12 points" and om.faithful(k, k + len("12 points"))
    assert om.span(0, len(om.canon)) == (0, len(raw))
    # a canonical span that ends inside a rewritten number does not read back
    words = V.OffsetMap("It is flagged above ten percentage points.")
    k = words.canon.index("flagged above 1")
    assert words.canon != words.raw and not words.faithful(k, k + len("flagged above 1"))


def test_a_long_reply_is_aligned_a_piece_at_a_time_to_the_same_offsets():
    raw = " ".join(
        f"- **Point {i}:** “Shortfall risk” is ten percentage points — still present."
        for i in range(400)
    )
    whole = V.OffsetMap(raw[:3000])
    pieces = V.OffsetMap(raw)
    assert len(pieces.canon) > V.OffsetMap.CHUNK
    for a, b in G.sentences(pieces.canon):
        assert pieces.faithful(a, b) or "**" in raw[slice(*pieces.span(a, b))]
    for a, b in G.sentences(whole.canon)[:-1]:
        assert whole.span(a, b) == pieces.span(a, b)


def test_segments_cut_the_text_at_every_span_edge():
    pieces = V.segments("abcdef", [(1, 4, "x"), (3, 5, "y")])
    assert pieces == [["a", []], ["bc", ["x"]], ["d", ["x", "y"]], ["e", ["y"]], ["f", []]]
    assert "".join(p for p, _ in pieces) == "abcdef"


# which sentence says which claim ---------------------------------------------------------


def _claim(cid, statement, *, label=None, anchors=(), labels=()):
    return NS(
        claim_id=cid,
        statement=statement,
        label=label,
        labels=list(labels),
        anchors=list(anchors),
        options=[],
        requires=[],
    )


CLAIMS = [
    _claim("c1", "The optimized plan raises success from 61.0% to 84.0%.", anchors=["84.0%"]),
    _claim("c2", "Income valley: resolved under the optimized plan.", label="Income valley"),
    _claim("c3", "Shortfall risk: remaining under the optimized plan.", label="Shortfall risk"),
]


def test_a_sentence_close_to_a_statement_goes_to_that_claim():
    text = (
        "The optimized plan raises success from 61.0% to 84.0%. "
        "Income valley: resolved under the optimized plan."
    )
    found = V.locate(G.canon(text), CLAIMS)
    assert [s["owners"] for s in found] == [["c1"], ["c2"]]
    assert all(s["why"].startswith("reads as the statement") for s in found)


def test_a_pronoun_sentence_with_no_anchor_takes_the_sentence_before():
    text = "Success climbs to 84.0% under the new plan. It is a large step."
    found = V.locate(G.canon(text), CLAIMS)
    assert found[0]["owners"] == ["c1"] and found[0]["why"] == "most evidence"
    assert "anchor: 84.0%" in found[0]["evidence"]["c1"]
    assert found[1]["owners"] == ["c1"] and found[1]["why"].startswith("pronoun")


def test_a_figure_of_a_claim_counts_as_its_evidence_and_those_is_a_pronoun():
    claims = [
        _claim("c1", "Success is 64.3% under the optimized plan."),
        _claim("c2", "Shortfall risk: remaining under the optimized plan.", label="Shortfall risk"),
    ]
    claims[0].figures = [NS(display="64.3%")]
    text = "About 64.3% of paths come through. Those odds are the headline."
    found = V.locate(G.canon(text), claims)
    assert found[0]["owners"] == ["c1"] and "figure: 64.3%" in found[0]["evidence"]["c1"]
    assert found[1]["owners"] == ["c1"] and found[1]["why"].startswith("pronoun")
    # "those plans" names plans, not the sentence before
    after = V.locate(G.canon("About 64.3% of paths come through. Those plans differ."), claims)
    assert after[1]["owners"] == []


def test_a_tie_on_evidence_goes_to_the_closest_wording():
    text = "Shortfall risk remains, though the Income valley is gone."
    found = V.locate(G.canon(text), CLAIMS)
    # two labels, one each: the sentence reads closer to the shortfall statement ("remains")
    assert set(found[0]["evidence"]) == {"c2", "c3"}
    assert found[0]["owners"] == ["c3"] and found[0]["why"].endswith("then closest wording")
    nothing = V.locate("The weather was fine.", CLAIMS)
    assert nothing[0]["owners"] == [] and nothing[0]["why"] == "no claim's evidence"


def test_the_code_written_reply_is_an_exact_join_of_the_statements():
    claims = [NS(claim_id="a", statement="One."), NS(claim_id="b", statement="Two words.")]
    assert V.claim_spans("One. Two words.", claims) == {"a": (0, 4), "b": (5, 15)}
    assert V.claim_spans("One.  Two words.", claims) is None
    assert V.claim_spans("One. Two words. Extra.", claims) is None
    assert V.claim_spans("", []) == {}
    # Packet 2's: a blank line between statements, then the phase table.
    two = "One.\n\nTwo words.\n\n| table |"
    assert V.claim_spans(two, claims, "\n\n", "\n\n| table |") == {"a": (0, 4), "b": (6, 16)}
    assert V.claim_spans(two, claims, "\n\n") is None


def test_the_word_diff_shows_kept_added_and_left_out_words():
    ops = V.word_diff("Success climbs to 84.0% now.", "The optimized plan raises success to 84.0%.")
    assert ["=", "to 84.0%"] in ops
    assert any(op == "-" and "optimized plan raises" in words for op, words in ops)
    assert any(op == "+" and "climbs" in words for op, words in ops)
    said = " ".join(w for op, w in ops if op in "=+")
    assert said.split() == "Success climbs to 84.0% now.".split()


# guard items -----------------------------------------------------------------------------


def test_a_check_is_red_unless_every_item_is_strict_only():
    assert V.check_state({"passed": True, "items": []}) == "green"
    assert V.check_state({"passed": False, "items": [{"strict_only": True}]}) == "amber"
    assert V.check_state({"passed": False, "items": [{"strict_only": True}, {}]}) == "red"
    assert V.check_state({"passed": False, "items": []}) == "red"


def _weakness(cid, label, status):
    return NS(
        claim_id=cid,
        kind="weakness",
        status=status,
        label=label,
        labels=[],
        tag="must_say",
        statement=f"{label}: {status}.",
        anchors=[label],
        figures=[],
    )


PACKET = NS(
    claims=[
        _weakness("c4", "Income valley", "new"),
        _weakness("c5", "Shortfall risk", "remaining"),
        _weakness("c6", "RMD tax pressure", "resolved"),
    ],
    absent_labels=[],
)


def _status(text, label, expected, found):
    canon = G.canon(text)
    item = {"label": label, "expected": expected, "found": found, "reason": "contradiction"}
    return [canon[a:b] for a, b in V.status_spans(canon, item, PACKET)]


def test_a_status_item_marks_only_the_words_that_give_the_wrong_status():
    # a new weakness called still present: the guard's own "said to remain" words
    assert _status(
        "Income valley is still there under the optimized plan.",
        "Income valley",
        "new",
        ["new", "remaining"],
    ) == ["still there"]
    assert _status(
        "Shortfall risk remains and Income valley carried over from the base plan.",
        "Income valley",
        "new",
        ["new", "remaining"],
    ) == ["carried over"]
    # two weaknesses in one sentence: only the words that give the label its wrong status
    assert _status(
        "RMD tax pressure remains, while Shortfall risk is still present.",
        "RMD tax pressure",
        "resolved",
        ["remaining"],
    ) == ["remains"]
    # "remaining" inside "0 years remaining" is not the culprit
    assert _status(
        "RMD tax pressure: still present, with 0 years remaining.",
        "RMD tax pressure",
        "resolved",
        ["remaining"],
    ) == ["still present"]
    # "without X" makes X resolved: the words and the label, not other "solved" words
    assert _status(
        "The plan was solved for spending. A plan without Shortfall risk is the aim.",
        "Shortfall risk",
        "remaining",
        ["remaining", "resolved"],
    ) == ["without Shortfall risk"]
    text = G.canon("Income valley is still there.")
    missing = {"label": "Income valley", "expected": "new", "found": [], "reason": "missing"}
    assert V.status_spans(text, missing, PACKET) == []


def test_culprits_are_the_spans_that_fail_on_their_own_else_the_ones_that_matter():
    def fails(u):
        return "b" in u

    assert V.culprits("a b c", [(0, 1), (2, 3), (4, 5)], fails) == [(2, 3)]
    # each "b" fails alone: both are culprits
    assert V.culprits("b x b", [(4, 5), (0, 1)], fails) == [(0, 1), (4, 5)]
    assert V.culprits("a c", [(0, 1)], fails) == []  # the text passes: nothing to blame
    assert V.culprits("a b", [], fails) == []

    def both(u):
        return "a" in u and "b" in u  # only together: no span fails alone

    assert V.culprits("a b", [(0, 1), (2, 3)], both) == [(0, 1), (2, 3)]
    # the failure stays with every candidate blanked: none of them is to blame
    assert V.culprits("a b c", [(0, 1), (4, 5)], fails) == []


def test_a_clause_is_cut_again_after_a_colon():
    text = "Put simply, 6% fall short: one minus success. Next."
    a, b = V.clause_at(text, text.index("6%"))
    assert text[a:b] == "Put simply, 6% fall short"
    a, b = V.clause_at(text, text.index("one minus"))
    assert text[a:b].strip().startswith("one minus success")
    assert V.clause_at("12:30 is the time.", 0) == (0, len("12:30 is the time"))


CHECKS = (
    "not_empty",
    "result_first",
    "number_provenance",
    "must_say_present",
    "forbidden_phrases",
    "never_say_absent",
    "threshold_language",
    "status_words",
    "direction_words",
    "plan_attribution",
    "options",
    "vocabulary",
    "no_caller_relay",
)
# Placeholder-3 on a packet with phases (packet 2): the first eleven, no_caller_relay,
# then six more.
PHASE_CHECKS = (
    *CHECKS,
    "phase_scope",
    "cause_words",
    "valence_words",
    "tag_scope",
    "measure_binding",
    "label_words",
)


def test_every_guard_check_has_words_for_its_items(faulty_log):
    names = {
        c["name"]
        for r in read_log(faulty_log)
        if r.kind == "reply_attempt"
        for c in (r.body.get("guard") or {}).get("checks", [])
    }
    assert names == set(CHECKS)  # the guard's 13 checks on packet 1, as logged
    for name in PHASE_CHECKS:
        assert not V.describe(name, {}).startswith("{")
    for r in read_log(faulty_log):
        if r.kind != "reply_attempt":
            continue
        labels = {c["claim_id"]: c.get("label") for c in r.body["packet"]["claims"]}
        for check in (r.body.get("guard") or {}).get("checks", []):
            for item in check.get("items") or []:
                said = V.describe(check["name"], item, labels.get(item.get("claim")))
                assert "None" not in said and "about it" not in said, (check["name"], item)
    assert V.describe("number_provenance", {"number": "95.1%"}) == "95.1% is not in the packet"
    assert V.describe("vocabulary", {"word": "guaranteed"}) == "banned word 'guaranteed'"
    assert "missing" in V.describe(
        "status_words", {"label": "X", "expected": "new", "reason": "missing"}
    )
    moved = V.describe("direction_words", {"expected": "same", "word": "fell"}, "Income valley")
    assert moved == "Income valley is the same on both plans but is said to move"


# a page over a real log ------------------------------------------------------------------


@pytest.fixture(scope="module")
def faulty_log(tmp_path_factory):
    """A packet-1 log: the Owl engines with no replay rules named are served packet 1.
    The workers are forked, so they keep the patched engines."""
    pytest.importorskip("owlplanner")
    out = tmp_path_factory.mktemp("view")
    with pytest.MonkeyPatch.context() as mp:
        owl = baseline._engines
        mp.setattr(baseline, "_engines", lambda: dataclasses.replace(owl(), replay_rules=None))
        summary = baseline.run("v", policy="faulty", ids=IDS, workers=3, out_dir=out, argv=[])
    assert summary["run"] == len(IDS)
    log = out / "v.jsonl"
    assert {r.manifest.packet for r in read_log(log)} == {"1"}
    return log


@pytest.fixture(scope="module")
def packet_2_log(tmp_path_factory):
    """The first three faults (a plain reply, a status flipped, a figure changed) on
    packet 2, as the harness now serves the Owl engines."""
    pytest.importorskip("owlplanner")
    out = tmp_path_factory.mktemp("view2")
    summary = baseline.run("v2", policy="faulty", ids=IDS[:3], workers=3, out_dir=out, argv=[])
    assert summary["run"] == 3
    return out / "v2.jsonl"


def test_a_packet_2_log_loads_with_its_reply_and_words_for_every_item(packet_2_log):
    records = read_log(packet_2_log)
    assert {r.manifest.packet for r in records} == {"2.4"}
    names = {
        c["name"]
        for r in records
        if r.kind == "reply_attempt"
        for c in (r.body.get("guard") or {}).get("checks", [])
    }
    assert names == set(PHASE_CHECKS)
    for r in records:
        if r.kind != "reply_attempt":
            continue
        assert r.body["table"].startswith("| |")
        labels = {c["claim_id"]: c.get("label") for c in r.body["packet"]["claims"]}
        for check in r.body["guard"]["checks"]:
            for item in check.get("items") or []:
                said = V.describe(check["name"], item, labels.get(item.get("claim")))
                assert "None" not in said and not said.startswith("{"), (check["name"], item)
    data = V.view_log(records, source=packet_2_log.name)
    outcomes = {row["plan_id"]: row["outcome"] for row in data["list"]}
    assert outcomes == dict(zip(IDS[:3], OUTCOMES[:3], strict=True))
    for group in V.requests(records):
        # The code-written reply, rebuilt or as sent: the prose, then the table, exactly.
        table = group["by"][("reply_attempt", None, None)]["table"]
        plan = _plan(data, group["plan_id"])
        assert plan["code_rebuild_matches"] and plan["code_exact"], plan["plan_id"]
        assert plan["code_text"].endswith("\n\n" + table)


def test_every_seeded_phase_error_gets_words_for_its_items_and_a_page(packet_2_log):
    """Each canary seed on the packet-2 log's plans, guarded and logged as the harness
    does: every failed item reads in words, and the plan's page still builds."""
    seen = set()
    for plan_id in IDS[:3]:
        group, packet = _answered(packet_2_log, plan_id)
        labels = {c.claim_id: c.label for c in packet.claims}
        text = code_written_prose(packet)
        for name, (seed, _checks) in guard_seeds.SEEDS.items():
            seeded = seed(text, packet)
            if seeded is None or seeded == text:
                continue
            view, decision = _reguard(group, seeded)
            assert not decision.passed and view["claims"], name
            for check in guard_record(decision)["checks"]:
                for item in check.get("items") or []:
                    said = V.describe(check["name"], item, labels.get(item.get("claim")))
                    assert "None" not in said and not said.startswith("{"), (name, item)
                    seen.add(check["name"])
    assert set(PHASE_CHECKS[-6:]) <= seen, set(PHASE_CHECKS[-6:]) - seen


@pytest.fixture(scope="module")
def data(faulty_log):
    return V.view_log(read_log(faulty_log), source=faulty_log.name)


def _plan(data, plan_id):
    return next(p for p in data["plans"].values() if p["plan_id"] == plan_id)


def test_every_plan_gets_a_page_with_what_was_sent(data):
    # rows come in the order records finished; each record's fault is set by its place in IDS
    assert {row["plan_id"]: row["outcome"] for row in data["list"]} == dict(
        zip(IDS, OUTCOMES, strict=True)
    )
    for plan in data["plans"].values():
        assert "claims" in plan and not plan["missing"]
        assert plan["code_exact"] and plan["code_rebuild_matches"]
        must = [c for c in plan["claims"] if c["tag"] == "must_say"]
        assert must and all(c["in_code"] for c in must)


def test_the_marks_reproduce_every_logged_measure(data):
    listed = {}
    for plan in data["plans"].values():
        assert all(row["reproduced"] for row in plan["visuals"]["board"]), plan["plan_id"]
        assert len(plan["visuals"]["board"]) == len(I.RULES)
        for row in plan["visuals"]["board"]:
            if row["base"] is None and row["optimized"] is None:
                assert row["reason"]
            if row["listed"]:
                # the remaining-weaknesses claim lists a new weakness as new
                assert (row["status"] == "new") == (row["listed"] == "new"), row
                listed[(plan["plan_id"], row["label"])] = row["listed"]
    assert listed[("SR-5_r3", "Income valley")] == "new"
    assert listed[("SR-5_r3", "Shortfall risk")] == "still present"


def test_each_claim_says_what_became_of_it(data, faulty_log):
    fates = {
        p["plan_id"]: {c["id"]: c["fate"] for c in p["claims"]} for p in data["plans"].values()
    }
    plain = _plan(data, "SR-4_r0")
    assert {c["fate"] for c in plain["claims"] if c["tag"] != "never_say"} == {"sent"}
    for pid in ("SR-5_r3", "SR-4_r1"):  # declined, call failed: no wording to show
        assert set(fates[pid].values()) <= {"no wording", "protected"}
    # blocked: the claims the logged items name (the bumped figure is the headline's;
    # a banned word names none), the rest replaced or lost
    status_claims = {
        i["claim"]
        for r in read_log(faulty_log)
        if r.kind == "reply_attempt" and r.body["guard"]["failed"] == ["status_words"]
        for ch in r.body["guard"]["checks"]
        for i in ch.get("items") or []
        if ch["name"] == "status_words"
    }
    assert status_claims
    headline = {c["id"] for c in _plan(data, "SR-1_r2")["claims"] if c["kind"] == "headline"}
    for pid, expected in (("BR-7_r1", status_claims), ("SR-1_r2", headline), ("IV-5_r0", set())):
        plan = _plan(data, pid)
        assert {c["id"] for c in plan["claims"] if c["fate"] == "blocked here"} == expected, pid
        for c in plan["claims"]:
            if c["fate"] != "blocked here" and c["tag"] == "must_say":
                assert c["fate"] == "replaced"
            elif c["fate"] != "blocked here" and c["tag"] == "may_say":
                assert c["fate"] == "lost"
    protected = [c for p in data["plans"].values() for c in p["claims"] if c["tag"] == "never_say"]
    assert protected and {c["fate"] for c in protected} == {"protected"}


def test_guard_items_land_on_the_raw_text_or_in_the_banner(data):
    figure = _plan(data, "SR-1_r2")
    numbers = [m for m in figure["marks"] if m["check"] == "number_provenance"]
    assert numbers
    headline = next(c for c in figure["claims"] if c["kind"] == "headline")
    for m in numbers:
        said = figure["model_text"][m["a"] : m["b"]]
        assert re.fullmatch(r"\d+(?:\.\d+)?%", said), said
        assert said in m["tip"]
        # the bumped figure is the headline's: it sits on the headline alone
        assert m["on"] == [headline["id"]] and m["alone"]
    assert headline["fate"] == "blocked here"
    assert [c["id"] for c in figure["claims"] if c["fate"] == "blocked here"] == [headline["id"]]
    strays = figure["visuals"]["strays"]
    assert strays and all(x["in_headline"] and x["value"] is not None for x in strays)
    words = _plan(data, "IV-5_r0")
    assert words["banner"] and all(e["check"] == "vocabulary" for e in words["banner"])
    banned = {words["model_text"][m["a"] : m["b"]].lower() for m in words["marks"]}
    assert banned == {e["text"].split("'")[1] for e in words["banner"]} == {"guarantee"}
    for plan in data["plans"].values():
        for s in plan["sentences"]:
            stripped = plan["model_text"][s["a"] : s["b"]].rstrip()
            assert (
                not stripped
                or stripped[-1] in V.END_MARKS
                or plan["model_text"][s["b"] :].strip() == ""
            )


def test_every_logged_item_on_a_claim_shows_on_that_claim_card(data, faulty_log):
    landed = 0
    for r in read_log(faulty_log):
        if r.kind != "reply_attempt" or not (r.body.get("text") or "").strip():
            continue
        claims = {c["id"]: c for c in data["plans"][r.request_id]["claims"]}
        for check in r.body["guard"]["checks"]:
            for item in check.get("items") or []:
                cid = item.get("claim")
                if cid in claims and claims[cid]["tag"] != "never_say":
                    said = V.describe(check["name"], item, claims[cid]["label"])
                    assert said in [e["text"] for e in claims[cid]["items"]], (cid, said)
                    landed += 1
    assert landed  # the status fault puts its items on weakness claims


def test_a_small_excess_year_is_drawn_against_its_lowest_step_top(data):
    seen = 0
    for plan in data["plans"].values():
        for subject in ("base", "optimized"):
            marks = plan["visuals"]["marks"][subject]["bracket_usage"]
            top1 = plan["visuals"]["rows"][subject]["top1"]
            for k, reason in enumerate(marks["r"]):
                if reason == "small_excess":
                    assert marks["top"][k] == top1[k], (plan["plan_id"], subject, k)
                    seen += 1
    assert seen


def test_the_page_draws_the_protected_lines_of_the_logged_version_only(data, faulty_log):
    lines = data["lines"]
    assert lines["version"] == I.INTERIM_LIBRARY_VERSION in V.SUPPORTED_LIBRARIES
    assert {k: lines[k] for k in dataclasses.asdict(I.T)} == dataclasses.asdict(I.T)
    records = read_log(faulty_log)
    other = [
        r.model_copy(
            update={"manifest": r.manifest.model_copy(update={"weaknesses": "interim-0.2"})}
        )
        for r in records
    ]
    with pytest.raises(V.ViewError, match="interim-0.2"):
        V.view_log(other)
    named = [
        r.model_copy(update={"body": r.body | {"library_version": "interim-0.5"}})
        if r.kind == "weakness_evaluation"
        else r
        for r in records
    ]
    with pytest.raises(V.ViewError, match="interim-0.5"):
        V.view_log(named)
    with pytest.raises(V.ViewError, match="no requests"):
        V.view_log([])


def test_the_page_refuses_when_the_rule_code_is_another_version(faulty_log, monkeypatch):
    monkeypatch.setattr(I, "INTERIM_LIBRARY_VERSION", "interim-0.5")
    with pytest.raises(V.ViewError, match="rule code is interim-0.5"):
        V.view_log(read_log(faulty_log))


@pytest.mark.parametrize("version", ["interim-0.3", "interim-0.4"])
def test_a_log_of_either_library_version_loads(faulty_log, version):
    # interim-0.4 placed weaknesses among the phases and changed no line, verdict or
    # value: the paid slice's log, written under interim-0.3, still loads.
    assert version in V.SUPPORTED_LIBRARIES
    relabelled = [
        r.model_copy(
            update={
                "manifest": r.manifest.model_copy(update={"weaknesses": version}),
                "body": r.body | {"library_version": version}
                if r.kind == "weakness_evaluation"
                else r.body,
            }
        )
        for r in read_log(faulty_log)
    ]
    assert V.view_log(relabelled)


def test_a_rerun_plan_counts_once_and_a_cut_short_request_shows_its_head(faulty_log):
    records = read_log(faulty_log)
    first = [r for r in records if r.request_id == records[0].request_id]
    cut = [
        r.model_copy(update={"request_id": "cut-short"}) for r in first if r.kind != "final_output"
    ]
    data = V.view_log(records + cut)
    rows = {row["request_id"]: row for row in data["list"]}
    # the same plan's answered request counts; the cut-short one is shown, marked superseded
    assert rows["cut-short"]["outcome"] == "incomplete" and rows["cut-short"]["superseded"]
    assert not rows[first[0].request_id]["superseded"]
    assert "claims" not in data["plans"]["cut-short"]
    assert "final_output" in data["plans"]["cut-short"]["missing"]
    again = [r.model_copy(update={"request_id": "again"}) for r in first]
    data = V.view_log(records + again)
    rows = {row["request_id"]: row for row in data["list"]}
    assert rows[first[0].request_id]["superseded"] and not rows["again"]["superseded"]


def test_the_page_holds_the_data_once_and_cannot_close_its_script(data, tmp_path, faulty_log):
    tricky = "<!--<script></script><b>x</b>"
    html = V.page(data | {"source": tricky})
    assert "/*__DATA__*/" not in html
    script = html.split("const DATA = ", 1)[1].split(";</script>", 1)[0]
    assert "<" not in script
    assert json.loads(script)["source"] == tricky
    out = tmp_path / "page.html"
    assert V.main([str(faulty_log), "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8").startswith("<!doctype html>")


def test_the_command_line_stops_with_a_message_on_a_bad_log(tmp_path, faulty_log, capsys):
    empty = tmp_path / "empty.jsonl"
    empty.write_text("")
    broken = tmp_path / "broken.jsonl"
    broken.write_text(faulty_log.read_text(encoding="utf-8").splitlines()[0][:-5] + "\n")
    cases = [
        [str(empty), "--out", str(tmp_path / "x.html")],
        [str(tmp_path / "none.jsonl"), "--out", str(tmp_path / "x.html")],
        [str(broken), "--out", str(tmp_path / "x.html")],
        [str(faulty_log), "--out", str(tmp_path / "no" / "dir" / "x.html")],
    ]
    for argv in cases:
        with pytest.raises(SystemExit) as stop:
            V.main(argv)
        assert stop.value.code == 2, argv
        assert capsys.readouterr().err.startswith("log_view: ")


# the same plan, its reply re-guarded --------------------------------------------------


def _answered(log, plan_id: str) -> tuple[dict, ExplanationPacket]:
    """``plan_id``'s answered request in ``log`` and its packet."""
    group = next(g for g in V.requests(read_log(log)) if g["plan_id"] == plan_id)
    attempt = group["by"][("reply_attempt", None, None)]
    return group, ExplanationPacket.model_validate(attempt["packet"])


def _reguard(group: dict, text: str, funded: bool = False):
    """The page of ``group`` with ``text`` as the model's reply, guarded and sent as the
    harness does: the reply when it passes, else the code-written reply. ``funded``
    drops the need claim's required phrase (a plan whose need is funded has none)."""
    group = copy.deepcopy(group)
    attempt = group["by"][("reply_attempt", None, None)]
    if funded:
        for c in attempt["packet"]["claims"]:
            if c["kind"] == "need":
                c["requires"] = []
    packet = ExplanationPacket.model_validate(attempt["packet"])
    decision = G.output_guard(text, packet)
    attempt |= {
        "text": text,
        "guard": guard_record(decision),
        "sent": "model" if decision.passed else "code_written",
        "code_written_because": None if decision.passed else "blocked",
    }
    final = group["by"][("final_output", None, None)]
    final["text"] = text if decision.passed else standard_honest_reply(packet)
    return V.view_plan(group), decision


def _blocked(view: dict) -> list[str]:
    return [c["id"] for c in view["claims"] if c["fate"] == "blocked here"]


def _marks(view: dict, check: str) -> list[tuple[str, list[str]]]:
    return [
        (view["model_text"][m["a"] : m["b"]], m["on"]) for m in view["marks"] if m["check"] == check
    ]


def _id(view: dict, **match) -> str:
    return next(c["id"] for c in view["claims"] if all(c[k] == v for k, v in match.items()))


@pytest.fixture(scope="module")
def plain(faulty_log):
    """SR-4_r0's answered request, its packet and its plain render."""
    group, packet = _answered(faulty_log, "SR-4_r0")
    return group, packet, plain_render(packet)


def test_a_may_say_claim_the_sent_reply_leaves_out_is_not_said(plain):
    group, packet, text = plain
    view, decision = _reguard(group, standard_honest_reply(packet))
    assert decision.passed and view["outcome"] == "model sent"
    fates: dict[str, set] = {}
    for c in view["claims"]:
        fates.setdefault(c["tag"], set()).add(c["fate"])
    assert fates == {"must_say": {"sent"}, "may_say": {"not said"}, "never_say": {"protected"}}
    # a may-say claim said inside another claim's sentence is sent in passing
    better = next(c for c in packet.claims if c.kind == "metric_better")
    worse = next(
        c for c in packet.claims if c.kind == "metric_worse" and c.label == "inflation risk"
    )
    said = worse.statement.replace(
        "under the base plan.", "under the base plan, though shortfall severity is 5.5%.", 1
    )
    view, decision = _reguard(
        group, text.replace(better.statement, "").replace(worse.statement, said)
    )
    assert decision.passed
    assert {c["id"]: c["fate"] for c in view["claims"]}[better.claim_id] == "in passing"


SHORTFALL = (
    "It is the share of market paths on which the plan cannot fund its planned spending: "
    "one minus the probability of success."
)


@pytest.mark.parametrize(
    "said",
    [
        "Put simply, 73.9% of market paths fall short: one minus the probability of success.",
        SHORTFALL.replace(": one minus", ", now 62.9%: one minus"),
        SHORTFALL.replace("success.", "success, or 61.9% today."),
    ],
)
@pytest.mark.parametrize("funded", [False, True])
def test_a_number_in_the_shortfall_definition_is_on_shortfall_risk(plain, said, funded):
    group, _, text = plain
    assert SHORTFALL in text
    view, decision = _reguard(group, text.replace(SHORTFALL, said), funded=funded)
    shortfall = _id(view, kind="weakness", label="Shortfall risk")
    assert decision.failed() == ("number_provenance",)
    ((number, on),) = _marks(view, "number_provenance")
    assert on == [shortfall] and _blocked(view) == [shortfall]
    assert [x["in_headline"] for x in view["visuals"]["strays"]] == [False]


BULLETS = (
    "- Probability of success (optimized plan): 39.3%\n"
    "- Probability of success (base plan): 36.3%\n{H}"
)


@pytest.mark.parametrize(
    "said",
    [
        BULLETS,
        "{H} That is a gain of 2 points, or 39.3% on the best paths.",
        "{H} Those odds rose 2 points, to 39.3% on good paths.",
    ],
)
def test_a_misstated_success_figure_is_drawn_on_the_success_strip(plain, said):
    # the gain in points is also shortfall risk's change: it does not move the sentence
    group, packet, text = plain
    headline = next(c for c in packet.claims if c.kind == "headline")
    view, decision = _reguard(
        group, text.replace(headline.statement, said.format(H=headline.statement), 1)
    )
    assert decision.failed() == ("number_provenance",)
    assert _marks(view, "number_provenance") == [("39.3%", [headline.claim_id])]
    assert _blocked(view) == [headline.claim_id]
    assert view["visuals"]["strays"] == [
        {
            "text": "39.3%",
            "value": pytest.approx(0.393),
            "in_headline": True,
            "on": [headline.claim_id],
        }
    ]


def test_a_number_in_a_clause_shared_with_another_claim_is_not_drawn_as_success(plain):
    # the clause names the headline and Shortfall risk alike: the number is pinned to
    # both, and the success strip does not draw it
    group, packet, text = plain
    headline = next(c for c in packet.claims if c.kind == "headline")
    view, decision = _reguard(
        group, text + " Probability of success and Shortfall risk: 44.4% together."
    )
    assert decision.failed() == ("number_provenance",)
    ((number, on),) = _marks(view, "number_provenance")
    assert number == "44.4%" and headline.claim_id in on and len(on) > 1
    assert [(s["in_headline"], s["on"]) for s in view["visuals"]["strays"]] == [(False, on)]


def test_a_figure_tied_to_the_wrong_plan_or_label_is_on_the_claim_at_fault(plain):
    group, packet, text = plain
    headline = next(c for c in packet.claims if c.kind == "headline")
    # a from/to swap of the headline's figures, beside right healthcare figures
    view, decision = _reguard(
        group,
        text + " Success went from 38.3% to 36.3%, and healthcare risk went from 6.8 points "
        "to 10 points.",
    )
    assert decision.failed() == ("plan_attribution",)
    assert _marks(view, "plan_attribution") == [("38.3%", [headline.claim_id])]
    assert _blocked(view) == [headline.claim_id]
    # inflation risk's figure given to healthcare risk: healthcare risk's wording is at fault
    view, decision = _reguard(group, text + " Healthcare risk stands at 29.2 points.")
    healthcare = _id(view, kind="metric_worse", label="healthcare risk")
    assert decision.failed() == ("plan_attribution",)
    assert _marks(view, "plan_attribution") == [("29.2 points", [healthcare])]
    assert _blocked(view) == [healthcare]
    # the bridge's figure-less options carry its label: only the bridge is at fault
    view, decision = _reguard(
        group, text + " Bridge to Social Security stands at 61.7% under the optimized plan."
    )
    bridge = _id(view, kind="weakness", label="Bridge to Social Security")
    assert decision.failed() == ("plan_attribution",)
    assert _blocked(view) == [bridge]


@pytest.mark.parametrize(
    "said, kind, label",
    [
        # plan boilerplate ("for the base plan", "still present under the optimized
        # plan") is in one statement only, but is no evidence of that claim
        (
            "Shortfall risk improved to 61.7%, while it was 64.7% for the base plan.",
            "weakness",
            "Shortfall risk",
        ),
        ("Healthcare risk was 7.1 points for the base plan.", "metric_worse", "healthcare risk"),
        ("Shortfall severity was 6.1% for the base plan.", "metric_better", None),
        (
            "Bridge to Social Security is still present under the optimized plan, at 57%.",
            "weakness",
            "Bridge to Social Security",
        ),
        # a run of shortfall risk's own words: the headline's label in it is quoted
        ("One minus the probability of success gives 61.9%.", "weakness", "Shortfall risk"),
        # one weakness named: it, not the list that also names it
        (
            "Shortfall risk is still present under the optimized plan, at 62.9%.",
            "weakness",
            "Shortfall risk",
        ),
    ],
)
def test_a_number_beside_a_label_is_on_that_claim_not_on_boilerplate(plain, said, kind, label):
    group, _, text = plain
    view, decision = _reguard(group, text + " " + said)
    claim = _id(view, kind=kind, label=label)
    assert decision.failed() == ("number_provenance",)
    assert [on for _, on in _marks(view, "number_provenance")] == [[claim]]
    assert _blocked(view) == [claim]
    assert [x["in_headline"] for x in view["visuals"]["strays"]] == [False]


def test_a_number_in_the_list_of_weaknesses_stays_on_the_list(faulty_log):
    # the clause names one weakness, and the list claim names it too: the sentence's own
    # claim, the list, wins the tie
    group, packet = _answered(faulty_log, "SR-1_r2")
    listed = next(c for c in packet.claims if c.kind == "remaining_weaknesses")
    text = plain_render(packet)
    said = listed.statement.removesuffix(".") + ", 97.1%."
    view, decision = _reguard(group, text.replace(listed.statement, said))
    assert decision.failed() == ("number_provenance",)
    assert _marks(view, "number_provenance") == [("97.1%", [listed.claim_id])]


def test_a_may_say_claim_is_not_sent_in_passing_by_chance(faulty_log, plain):
    # SR-5_r3: the reply leaves out the "also better" sentence; one of its figures is
    # also another claim's, in that claim's own sentence
    group, packet = _answered(faulty_log, "SR-5_r3")
    better = next(c for c in packet.claims if c.kind == "metric_better")
    view, decision = _reguard(group, plain_render(packet).replace(better.statement, ""))
    assert decision.passed
    assert {c["id"]: c["fate"] for c in view["claims"]}[better.claim_id] == "not said"
    # the options are said by naming one, not by other words of their statement
    group, packet, _ = plain
    options = next(c for c in packet.claims if c.kind == "options")
    view, decision = _reguard(
        group,
        standard_honest_reply(packet)
        + " Taxes rise in the years of the Roth conversions the optimized plan makes.",
    )
    assert decision.passed
    assert {c["id"]: c["fate"] for c in view["claims"]}[options.claim_id] == "not said"


def test_a_number_the_sentence_owner_holds_is_no_mention_of_another_claim():
    # "It improved from 63.5% to 60.3%, 3.2 points better.": shortfall risk's change is
    # also a figure of the "also better" claim
    sentence = {
        "owners": ["c5"],
        "evidence": {
            "c5": ["change: 3.2 points", "figure: 60.3%"],
            "c12": ["anchor: 3.2 points"],
        },
    }
    assert V._chip_key("anchor: 3.2 points") in V._owner_keys(sentence)
    assert V._chip_key("anchor: 5.5%") not in V._owner_keys(sentence)


def test_a_long_run_of_whitespace_keeps_the_text_aligned(plain):
    _, _, text = plain
    for gap in ("\n" * 6000, " " * 9000, " " * 9000):
        om = V.OffsetMap(text + gap + text)
        assert len(om.canon) > V.OffsetMap.CHUNK
        assert all(om.faithful(a, b) for a, b in G.sentences(om.canon))


def test_a_long_reply_is_aligned_a_piece_at_a_time(plain, monkeypatch):
    sizes = []
    matcher = V.difflib.SequenceMatcher

    def counted(junk, a, b, **kw):
        sizes.append(len(a))
        return matcher(junk, a, b, **kw)

    monkeypatch.setattr(V.difflib, "SequenceMatcher", counted)
    om = V.OffsetMap(plain[2] * 12)
    assert len(om.canon) > 4 * V.OffsetMap.CHUNK
    assert sizes and max(sizes) <= V.OffsetMap.CHUNK


def test_each_kind_of_item_marks_the_words_it_objects_to(plain):
    group, _, text = plain
    # a weakness the same on both plans said to move
    view, decision = _reguard(
        group, text + " Bridge to Social Security fell under the optimized plan."
    )
    bridge = _id(view, kind="weakness", label="Bridge to Social Security")
    assert decision.failed() == ("direction_words",)
    assert _marks(view, "direction_words") == [("fell", [bridge])]
    # a forbidden phrase on the list of weaknesses still present
    view, decision = _reguard(group, text + " No weakness remains under the optimized plan.")
    listed = _id(view, kind="remaining_weaknesses")
    assert "forbidden_phrases" in decision.failed()
    assert _marks(view, "forbidden_phrases") == [("No weakness remains", [listed])]
    # "has no X": the words that make X resolved, not another claim's "solved"
    view, decision = _reguard(group, text + " A plan without Shortfall risk is the aim.")
    shortfall = _id(view, kind="weakness", label="Shortfall risk")
    assert decision.failed() == ("status_words",)
    assert _marks(view, "status_words") == [("without Shortfall risk", [shortfall])]
    # a line in words: its token does not map back, so its clause is marked
    view, decision = _reguard(
        group,
        text + " Shortfall risk is flagged above twelve percentage points, so it is a concern.",
    )
    assert "threshold_language" in decision.failed()
    ((said, on),) = _marks(view, "threshold_language")
    assert "flagged above twelve percentage points" in said and on == [shortfall]
    assert not any(e["check"] == "threshold_language" for e in view["banner"])


# the page itself -------------------------------------------------------------------------


def test_every_yearly_column_the_page_reads_is_in_the_data(data):
    template = V.TEMPLATE.read_text(encoding="utf-8")
    read = set(re.findall(r"\b(?:r|rr|rows\[s\]|r\[s\]|r\.base|r\.optimized)\.(\w+)\[", template))
    assert {"med", "dep", "spend", "tax", "ti"} <= read
    for plan in data["plans"].values():
        for subject in ("base", "optimized"):
            assert read <= set(plan["visuals"]["rows"][subject]), plan["plan_id"]


DRIVE = r"""
const { chromium } = require('playwright');
(async () => {
  // a tablet width: the narrowest at which cards sit side by side
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 768, height: 900 } });
  const errors = []; p.on('pageerror', e => errors.push(e.message));
  p.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  await p.goto('file://' + process.argv[2]); await p.waitForSelector('table');
  const ids = await p.evaluate(() => Object.keys(DATA.plans));
  const out = { errors, failed: [], warned: [], scrolled: [], plans: ids.length };
  for (const id of ids) {
    await p.evaluate(i => { location.hash = encodeURIComponent(i); }, id);
    await p.waitForFunction(i => { const h = document.querySelector('#app h2');
      return h && h.textContent === DATA.plans[i].plan_id; }, id);
    const text = await p.evaluate(() => document.querySelector('#app').innerText);
    if (/failed to draw/.test(text)) out.failed.push(id);
    if (/was guarded under/.test(text)) out.warned.push(id);
    const wide = await p.evaluate(() =>
      document.documentElement.scrollWidth > document.documentElement.clientWidth);
    if (wide) out.scrolled.push(id);
  }
  console.log(JSON.stringify(out)); await b.close();
})();
"""


def _browser() -> bool:
    node = shutil.which("node")
    return (
        bool(node)
        and subprocess.run([node, "-e", "require('playwright')"], capture_output=True).returncode
        == 0
    )


@pytest.mark.skipif(not _browser(), reason="needs node with playwright")
def test_every_plan_page_draws_in_a_browser(data, tmp_path):
    other = copy.deepcopy(data)
    first = next(iter(other["plans"]))
    other["plans"][first]["manifest"]["guard_policy"] = "placeholder-0"
    page, script = tmp_path / "page.html", tmp_path / "drive.js"
    page.write_text(V.page(other), encoding="utf-8")
    script.write_text(DRIVE, encoding="utf-8")
    run = subprocess.run(
        [shutil.which("node"), str(script), str(page)], capture_output=True, text=True, timeout=300
    )
    assert run.returncode == 0, run.stderr
    out = json.loads(run.stdout.strip().splitlines()[-1])
    assert out["plans"] == len(data["plans"]) and out["errors"] == [] and out["failed"] == []
    assert out["warned"] == [first]
    assert out["scrolled"] == []  # no page scrolls sideways


LINES = r"""
const { chromium } = require('playwright');
(async () => {
  const [path, ...ids] = process.argv.slice(2);
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1280, height: 900 } });
  const errors = []; p.on('pageerror', e => errors.push(e.message));
  await p.goto('file://' + path); await p.waitForSelector('table');
  const out = { errors, plans: {} };
  for (const id of ids) {
    await p.evaluate(i => { location.hash = encodeURIComponent(i); }, id);
    await p.waitForFunction(i => { const h = document.querySelector('#app h2');
      return h && h.textContent === DATA.plans[i].plan_id; }, id);
    out.plans[id] = await p.evaluate(() => ({
      rule: [...document.querySelectorAll('#card-shortfall line.rule')]
        .map(l => +l.getAttribute('x1')),
      gauges: [...document.querySelectorAll('#card-tax .gauge')].map(g => g.innerText),
      triangles: [...document.querySelectorAll('#card-tax path')]
        .filter(e => /l5,9h-10z$/.test(e.getAttribute('d'))).length,
    }));
  }
  console.log(JSON.stringify(out)); await b.close();
})();
"""


@pytest.mark.skipif(not _browser(), reason="needs node with playwright")
def test_the_page_draws_its_lines_from_the_data_and_marks_only_tried_years(data, tmp_path):
    tried = {"no_other_money", "no_room_later", "counted"}

    def marks(plan):
        return [plan["visuals"]["marks"][s].get("bracket_usage") for s in ("base", "optimized")]

    first = next(iter(data["plans"]))
    other = copy.deepcopy(data)
    other["lines"] |= {"sr_success": 0.31, "rm_points": 7}
    # a year over the step top with no pre-tax draw, in a plan the crossing test read
    over = next(k for k, p in other["plans"].items() if any(marks(p)))
    m = next(m for m in marks(other["plans"][over]) if m)
    m["r"][next(k for k, r in enumerate(m["r"]) if r not in tried)] = "over_without_draw"
    page, script = tmp_path / "page.html", tmp_path / "lines.js"
    page.write_text(V.page(other), encoding="utf-8")
    script.write_text(LINES, encoding="utf-8")
    run = subprocess.run(
        [shutil.which("node"), str(script), str(page), first, over],
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert run.returncode == 0, run.stderr
    out = json.loads(run.stdout.strip().splitlines()[-1])
    assert out["errors"] == []
    for got in out["plans"].values():
        # the shortfall strip runs 0-100% over x 150-640: its rule at the data's 31%
        assert got["rule"] == [pytest.approx(150 + 490 * 0.31)]
        assert any("line 7 pts (counts from 6.5: whole points)" in g for g in got["gauges"])
    # a triangle for each year with a pre-tax draw that crosses, none for the others
    want = sum(r in tried for m in marks(other["plans"][over]) if m for r in m["r"])
    assert out["plans"][over]["triangles"] == want


def test_a_refusals_category_and_the_reply_id_reach_the_report_and_the_page(faulty_log):
    from benchmark.mvp1.baseline_report import markdown, summarize

    said = {"stop_details": {"type": "refusal", "category": "cyber"}, "message_id": "msg_x"}
    records = [
        r.model_copy(update={"body": r.body | said})
        if r.kind == "reply_attempt" and r.body.get("declined")
        else r
        for r in read_log(faulty_log)
    ]
    summary = summarize(records)
    assert summary["replies"]["refusal_categories"] == {"cyber": 1}
    assert "Stop reasons: " in markdown(summary, "x") and "(refusal categories: cyber 1)" in (
        markdown(summary, "x")
    )
    [plan] = [p for p in V.view_log(records)["plans"].values() if p["because"] == "declined"]
    assert plan["attempt"]["stop_details"]["category"] == "cyber"
    assert plan["attempt"]["message_id"] == "msg_x"
    # A log from before step 7 has neither: the report says nothing more.
    before = summarize(list(read_log(faulty_log)))
    assert before["replies"]["refusal_categories"] == {}
    assert "refusal categories" not in markdown(before, "x")
