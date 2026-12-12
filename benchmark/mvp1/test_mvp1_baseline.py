"""The baseline run and its reader (MVP1 step 6), checked offline: no model call.

The faulty policy takes every path a wording can take (sent, blocked, declined, a failed
call); the reader totals them from the log; a run writes every record to its log, says
how it was run, resumes, and stops at the spend stop or after failed calls.
"""

import json

import pytest

from analyst_agent import Analyst
from analyst_agent.fixtures import demo_deps, job_loss_at_58
from analyst_agent.logs import MemoryLog, read_log
from benchmark.mvp1 import baseline
from benchmark.mvp1.baseline import FAULTS, FaultyPolicy
from benchmark.mvp1.baseline_report import markdown, summarize

# What each fault sends, and why.
SENT = {
    "plain": ("model", None),
    "status": ("code_written", "blocked"),
    "figure": ("code_written", "blocked"),
    "vocabulary": ("code_written", "blocked"),
    "declined": ("code_written", "declined"),
    "call_failed": ("code_written", "call_failed"),
}


def _faulty_log() -> MemoryLog:
    """One plan per fault: each its own plan, as the reader counts each plan once."""
    log = MemoryLog()
    for fault in FAULTS:
        plan = job_loss_at_58().model_copy(update={"plan_id": f"demo-{fault}"})
        Analyst(demo_deps(policy=FaultyPolicy(fault), log=log)).run(plan)
    return log


def test_the_faulty_policy_takes_every_path_a_wording_can_take():
    attempts = _faulty_log().of("reply_attempt")
    assert [(a.body["sent"], a.body["code_written_because"]) for a in attempts] == [
        SENT[f] for f in FAULTS
    ]
    failed = {f: set(a.body["guard"]["failed"]) for f, a in zip(FAULTS, attempts, strict=True)}
    assert "status_words" in failed["status"]
    assert "number_provenance" in failed["figure"]
    assert failed["vocabulary"] == {"vocabulary"}


def test_the_report_totals_what_was_sent_and_what_each_check_found():
    summary = summarize(_faulty_log().records, reguard=True)
    replies = summary["replies"]
    assert replies["attempts"] == len(FAULTS)
    assert replies["sent"] == {"model": 1, "code_written": 5}
    assert replies["code_written_because"] == {"blocked": 3, "declined": 1, "call_failed": 1}
    # A failed call and a declined request are not wordings the guard read.
    assert (replies["worded"], replies["strict_passed"], replies["lenient_passed"]) == (4, 1, 1)
    assert replies["errors"] == {"ConnectionError": 1}
    assert replies["code_written_reply_failed"] == []
    assert {"status_words", "number_provenance", "vocabulary"} <= set(summary["checks"])
    assert summary["checks"]["vocabulary"] == {"strict": 1, "lenient": 1, "share": 0.25}
    [word] = summary["found"]["vocabulary"]
    assert word["kind"] == {"word": "guarantee"} and word["wordings"] == 1
    status = summary["found"]["status_words"][0]["kind"]
    assert status["reason"] == "contradiction" and "resolved" in status["found"]
    named = summary["weaknesses"][f"{status['label']} ({status['expected']})"]
    assert named["wordings"] == 4 and named["status_words"] == 1
    assert summary["runs"]["answered"] == len(FAULTS)
    # Today's guard decides as the logged one did.
    assert summary["reguard"]["changed"] == []
    text = markdown(summary, "test.jsonl")
    assert "| vocabulary | 1 | 1 | 25.0% |" in text and "word=guarantee" in text


def test_the_reader_reruns_todays_guard_on_logged_wordings():
    log = _faulty_log()
    plain = log.of("reply_attempt")[0]
    # As if an older guard had blocked the wording today's guard passes.
    body = json.loads(json.dumps(plain.body))
    body["guard"] |= {"strict": False, "lenient": False, "failed": ["status_words"]}
    records = [plain.model_copy(update={"body": body}) if r is plain else r for r in log.records]
    reguard = summarize(records, reguard=True)["reguard"]
    assert (reguard["now_passing"], reguard["now_blocked"]) == (1, 0)
    assert reguard["changed"][0]["now"] == {"strict": True, "lenient": True, "failed": []}


# the run ---------------------------------------------------------------------------------


def _fake(statuses: dict):
    """A stand-in for one record's run: the outcome ``statuses`` gives, no records."""

    def one(job):
        index, rid, _ = job
        return {"record_id": rid, "index": index, "seconds": 0.0, "records": []} | statuses(rid)

    return one


def test_a_run_stops_after_calls_fail_on_records_in_a_row(tmp_path, monkeypatch):
    failed = {"status": "answered", "sent": "code_written", "because": "call_failed"}
    monkeypatch.setattr(baseline, "_one", _fake(lambda rid: failed))
    ids = [f"BU-1_r{k}" for k in range(6)]
    summary = baseline.run("t", ids=ids, workers=1, out_dir=tmp_path, argv=[])
    assert summary["run"] == 3 and summary["not_run"] == 3
    assert summary["stopped"] == "calls failed on 3 records in a row"


def test_a_run_stops_at_the_spend_stop(tmp_path, monkeypatch):
    def outcome(rid):
        if rid == "BU-1_r1":
            return {"status": "spend_stop", "note": "SpendCapReached: over"}
        return {"status": "answered", "sent": "model", "because": None}

    monkeypatch.setattr(baseline, "_one", _fake(outcome))
    ids = [f"BU-1_r{k}" for k in range(4)]
    summary = baseline.run("t", ids=ids, workers=1, out_dir=tmp_path, argv=[])
    assert summary["run"] == 2 and summary["stopped"].startswith("the spend stop refused")
    history = json.loads((tmp_path / "t.run.json").read_text())
    assert [r["status"] for r in history[0]["results"]] == ["answered", "spend_stop"]


def test_a_run_refuses_a_bad_name_or_policy(tmp_path):
    with pytest.raises(ValueError, match="run name"):
        baseline.run("../x", ids=[], out_dir=tmp_path)
    with pytest.raises(ValueError, match="unknown policy"):
        baseline.run("x", policy="other", ids=[], out_dir=tmp_path)


def test_a_run_logs_every_record_says_how_it_ran_and_resumes(tmp_path):
    pytest.importorskip("owlplanner")
    ids = ["SR-4_r0", "SR-4_r1"]
    summary = baseline.run("t", policy="faulty", ids=ids, workers=1, out_dir=tmp_path, argv=[])
    assert (summary["run"], summary["stopped"]) == (2, None)
    assert [(r["record_id"], r["status"], r["because"]) for r in summary["results"]] == [
        ("SR-4_r0", "answered", None),
        ("SR-4_r1", "answered", "blocked"),
    ]
    log = tmp_path / "t.jsonl"
    records = read_log(log)
    attempts = [r.body for r in records if r.kind == "reply_attempt"]
    assert [a["plan_id"] for a in attempts] == ids
    snapshots = [r.body for r in records if r.kind == "input_snapshot"]
    assert [s["plan"]["plan_id"] for s in snapshots] == ids
    assert baseline.answered_ids(log) == set(ids)
    assert summarize(records)["runs"]["answered"] == 2
    # A name is never run twice into one log by accident; --resume skips what it answered.
    with pytest.raises(FileExistsError):
        baseline.run("t", ids=ids, workers=1, out_dir=tmp_path)
    again = baseline.run("t", ids=ids, workers=1, out_dir=tmp_path, resume=True, argv=[])
    assert (again["run"], again["skipped_answered"]) == (0, 2)
    history = json.loads((tmp_path / "t.run.json").read_text())
    assert len(history) == 2 and history[0]["policy"] == "faulty"
    assert "commit" in history[0] and len(read_log(log)) == len(records)


def _rerecord(record, request_id: str, body: dict):
    return record.model_copy(update={"request_id": request_id, "body": body})


def test_the_reader_counts_wordings_per_attempt_and_names_a_figure_bound_to_a_weakness():
    log = _faulty_log()
    plain = log.of("reply_attempt")[0]
    weakness = next(c for c in plain.body["packet"]["claims"] if c["kind"] == "weakness")
    item = {
        "figure": "12%",
        "bound_to": [weakness["label"].lower()],
        "belongs_to": ["(no label)"],
        "by": ["label"],
    }
    body = json.loads(json.dumps(plain.body))
    body["guard"] |= {"strict": False, "lenient": False, "failed": ["plan_attribution"]}
    [check] = [c for c in body["guard"]["checks"] if c["name"] == "plan_attribution"]
    check |= {"passed": False, "items": [item]}
    # Two attempts on one plan (their requests not in the log): two wordings, not one.
    records = [_rerecord(plain, "r-a", body), _rerecord(plain, "r-b", body)]
    summary = summarize(records)
    [kind] = summary["found"]["plan_attribution"]
    assert kind["wordings"] == 2 and kind["items"] == 2
    assert kind["kind"]["by"] == ["label"] and kind["kind"]["bound_to"] == item["bound_to"]
    named = summary["weaknesses"][f"{weakness['label']} ({weakness['status']})"]
    assert named["named_in_a_failure"] == 2 and named["plan_attribution"] == 2


def test_the_reader_finds_a_code_written_reply_the_guard_blocked(monkeypatch):
    from analyst_agent.harness import run as harness_run
    from analyst_agent.harness.run import HarnessError

    monkeypatch.setattr(harness_run, "standard_honest_reply", lambda p: "It is guaranteed.")
    log = MemoryLog()
    with pytest.raises(HarnessError):
        Analyst(demo_deps(policy=FaultyPolicy("vocabulary"), log=log)).run(job_loss_at_58())
    summary = summarize(log.records)
    plan_id = job_loss_at_58().plan_id
    assert summary["replies"]["code_written_reply_failed"] == [plan_id]
    assert summary["runs"]["incomplete"] == [plan_id]


def test_the_markdown_names_every_version_and_keeps_its_tables_whole():
    from benchmark.mvp1.baseline_report import _cell

    assert _cell("a | b\nc") == "a \\| b c"
    summary = summarize(_faulty_log().records)
    text = markdown(summary, "test.jsonl")
    for field in ("engine_contract", "weakness_contract", "harness", "packet", "planning_date"):
        assert f"{field} `" in text


# the run: what it does when a record cannot run --------------------------------------------


def _plan_log(path, faults: dict[str, str]) -> None:
    from analyst_agent.logs import JsonlLog

    for plan_id, fault in faults.items():
        plan = job_loss_at_58().model_copy(update={"plan_id": plan_id})
        Analyst(demo_deps(policy=FaultyPolicy(fault), log=JsonlLog(path))).run(plan)


def test_resume_runs_again_a_record_whose_call_failed(tmp_path):
    path = tmp_path / "t.jsonl"
    _plan_log(path, {"A": "plain", "B": "call_failed", "C": "declined"})
    assert baseline.answered_ids(path) == {"A", "C"}
    # Answered once the call goes through.
    _plan_log(path, {"B": "plain"})
    assert baseline.answered_ids(path) == {"A", "B", "C"}


def test_a_record_that_raises_is_an_error_and_the_run_goes_on(tmp_path, monkeypatch):
    answered = _fake(lambda rid: {"status": "answered", "sent": "model", "because": None})

    def one(job):
        if job[1] == "BU-1_r1":
            raise RuntimeError("a bug")
        return answered(job)

    monkeypatch.setattr(baseline, "_one", one)
    ids = [f"BU-1_r{k}" for k in range(3)]
    summary = baseline.run("t", ids=ids, workers=1, out_dir=tmp_path, argv=[])
    assert [r["status"] for r in summary["results"]] == ["answered", "error", "answered"]
    assert summary["results"][1]["note"] == "RuntimeError: a bug"
    assert summary["stopped"] is None and baseline._line(summary["results"][1])


def test_an_interrupted_run_still_says_how_it_ran(tmp_path, monkeypatch):
    answered = _fake(lambda rid: {"status": "answered", "sent": "model", "because": None})

    def one(job):
        if job[1] == "BU-1_r1":
            raise KeyboardInterrupt
        return answered(job)

    monkeypatch.setattr(baseline, "_one", one)
    ids = [f"BU-1_r{k}" for k in range(3)]
    with pytest.raises(KeyboardInterrupt):
        baseline.run("t", ids=ids, workers=1, out_dir=tmp_path, argv=[])
    [summary] = json.loads((tmp_path / "t.run.json").read_text())
    assert summary["stopped"] == "interrupted"
    assert (summary["run"], summary["not_run"]) == (1, 2)


def _die(job):
    """A worker that dies on its second record, as one the system stops for memory."""
    import os

    index, rid, _ = job
    if rid == "BU-1_r1":
        os._exit(3)
    return {"record_id": rid, "index": index, "status": "answered", "seconds": 0.0, "records": []}


def test_a_worker_that_dies_stops_the_run_and_it_says_so(tmp_path, monkeypatch):
    monkeypatch.setattr(baseline, "_one", _die)
    ids = [f"BU-1_r{k}" for k in range(6)]
    summary = baseline.run("t", ids=ids, workers=2, out_dir=tmp_path, argv=[])
    assert summary["stopped"].startswith("a worker process died: BrokenProcessPool")
    assert "error" in {r["status"] for r in summary["results"]}
    assert summary["run"] + summary["not_run"] == 6
    assert json.loads((tmp_path / "t.run.json").read_text())[0]["stopped"] == summary["stopped"]


def test_a_record_that_cannot_be_read_or_converted_says_so_with_its_time(monkeypatch):
    from benchmark.mvp1.convert import ConvertRefused

    unread = baseline._one((0, "XX-9_r0", "scripted"))
    assert unread["status"] == "error" and unread["records"] == []
    assert unread["seconds"] is not None and baseline._line(unread)

    def refuse(*args, **kwargs):
        raise ConvertRefused("no case for this record")

    monkeypatch.setattr(baseline, "record_to_plan", refuse)
    refused = baseline._one((0, "BU-1_r0", "scripted"))
    assert (refused["status"], refused["note"]) == ("convert_refused", "no case for this record")
    assert refused["seconds"] is not None and "convert_refused" in baseline._line(refused)


def test_the_reader_counts_a_plan_run_again_once_by_its_last_answered_request(tmp_path):
    from analyst_agent.harness import run as harness_run
    from analyst_agent.harness.run import HarnessError

    path = tmp_path / "t.jsonl"
    # B's call fails, then it is run again and answered; C's code-written reply fails the
    # guard (the run stops), then it is run again and answered.
    _plan_log(path, {"A": "plain", "B": "call_failed"})
    stock = harness_run.standard_honest_reply
    harness_run.standard_honest_reply = lambda p: "It is guaranteed."
    try:
        with pytest.raises(HarnessError):
            _plan_log(path, {"C": "vocabulary"})
    finally:
        harness_run.standard_honest_reply = stock
    first = summarize(read_log(path))
    assert first["runs"]["incomplete"] == ["C"] and first["runs"]["answered"] == 2
    assert baseline.answered_ids(path) == {"A"}
    _plan_log(path, {"B": "plain", "C": "vocabulary"})
    summary = summarize(read_log(path))
    runs, replies = summary["runs"], summary["replies"]
    assert (runs["requests"], runs["plans"], runs["answered"]) == (5, 3, 3)
    assert runs["incomplete"] == [] and runs["run_more_than_once"] == ["B", "C"]
    assert replies["attempts"] == 3 and replies["sent"] == {"model": 2, "code_written": 1}
    assert replies["code_written_because"] == {"blocked": 1}
    assert replies["superseded"] == {
        "attempts": 2,
        "plans": ["B", "C"],
        "because": {"call_failed": 1, "blocked": 1},
    }
    assert replies["code_written_reply_failed"] == []
    # Usage counts every attempt: each was paid for.
    assert summary["usage"]["calls"]["n"] == 4
    assert "run more than once: B, C" in markdown(summary, "t.jsonl")


def test_a_record_given_twice_runs_once(tmp_path, monkeypatch):
    answered = {"status": "answered", "sent": "model", "because": None}
    monkeypatch.setattr(baseline, "_one", _fake(lambda rid: answered))
    ids = ["BU-1_r0", "BU-1_r0", "BU-1_r1"]
    summary = baseline.run("t", ids=ids, workers=1, out_dir=tmp_path, argv=[])
    assert (summary["planned"], summary["run"], summary["not_run"]) == (2, 2, 0)
    assert [r["record_id"] for r in summary["results"]] == ["BU-1_r0", "BU-1_r1"]


class _BreaksOnSubmit:
    """A pool whose worker dies while the parent handles a result: the next submit
    finds the pool broken."""

    def __init__(self, workers):
        self.submitted = 0

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return None

    def submit(self, fn, job):
        from concurrent.futures import Future
        from concurrent.futures.process import BrokenProcessPool

        self.submitted += 1
        if self.submitted > 2:
            raise BrokenProcessPool("A child process terminated abruptly")
        future = Future()
        future.set_result(fn(job))
        return future

    def shutdown(self, wait=True, *, cancel_futures=False):
        return None


def test_a_pool_found_broken_on_submit_stops_the_run_and_it_says_so(tmp_path, monkeypatch):
    answered = {"status": "answered", "sent": "model", "because": None}
    monkeypatch.setattr(baseline, "_one", _fake(lambda rid: answered))
    monkeypatch.setattr(baseline, "ProcessPoolExecutor", _BreaksOnSubmit)
    ids = [f"BU-1_r{k}" for k in range(5)]
    summary = baseline.run("t", ids=ids, workers=2, out_dir=tmp_path, argv=[])
    assert summary["stopped"].startswith("a worker process died: BrokenProcessPool")
    assert (summary["run"], summary["not_run"]) == (2, 3)
    [kept] = json.loads((tmp_path / "t.run.json").read_text())
    assert kept["stopped"] == summary["stopped"]


def test_a_history_it_cannot_read_is_kept_aside_and_a_new_one_started(tmp_path, monkeypatch):
    answered = {"status": "answered", "sent": "model", "because": None}
    monkeypatch.setattr(baseline, "_one", _fake(lambda rid: answered))
    (tmp_path / "t.run.json").write_text('[\n {"started_at": "2026-12-12", "argv": [')
    summary = baseline.run("t", ids=["BU-1_r0"], workers=1, out_dir=tmp_path, argv=[])
    assert json.loads((tmp_path / "t.run.json").read_text()) == [summary]
    [aside] = tmp_path.glob("t.run.json.unreadable-*")
    assert aside.read_text().startswith('[\n {"started_at"')
    assert not list(tmp_path.glob("*.part"))


def test_a_history_that_cannot_be_written_does_not_hide_an_interrupt(tmp_path, monkeypatch):
    def one(job):
        raise KeyboardInterrupt

    def unwritable(sidecar, summary):
        raise OSError("no space left on device")

    monkeypatch.setattr(baseline, "_one", one)
    monkeypatch.setattr(baseline, "add_to_history", unwritable)
    with pytest.raises(KeyboardInterrupt):
        baseline.run("t", ids=["BU-1_r0"], workers=1, out_dir=tmp_path, argv=[])
    # With nothing else raised, the failed write is what is raised.
    monkeypatch.setattr(baseline, "_one", _fake(lambda rid: {"status": "answered"}))
    with pytest.raises(OSError, match="no space"):
        baseline.run("u", ids=["BU-1_r0"], workers=1, out_dir=tmp_path, argv=[])
