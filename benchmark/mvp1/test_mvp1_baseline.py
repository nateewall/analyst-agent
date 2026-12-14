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
    # Nor resumed by another policy, which would take the faulty replies as its own.
    with pytest.raises(ValueError, match="holds replies from faulty-policy"):
        baseline.run("t", ids=ids, workers=1, out_dir=tmp_path, resume=True, argv=[])
    again = baseline.run(
        "t", policy="faulty", ids=ids, workers=1, out_dir=tmp_path, resume=True, argv=[]
    )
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
    returned = baseline.run("t", ids=ids, workers=1, out_dir=tmp_path, argv=[])
    [summary] = json.loads((tmp_path / "t.run.json").read_text())
    assert summary == returned and summary["stopped"] == "interrupted"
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

    def __init__(self, workers, **options):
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


def test_a_history_that_cannot_be_written_does_not_hide_an_interrupt(tmp_path, monkeypatch, capsys):
    real = baseline.add_to_history
    written = []

    def one(job):
        raise KeyboardInterrupt

    def full_after_the_first(sidecar, summary, **kwargs):
        if written:
            raise OSError("no space left on device")
        written.append(summary["stopped"])
        real(sidecar, summary, **kwargs)

    monkeypatch.setattr(baseline, "_one", one)
    monkeypatch.setattr(baseline, "add_to_history", full_after_the_first)
    summary = baseline.run("t", ids=["BU-1_r0"], workers=1, out_dir=tmp_path, argv=[])
    assert summary["stopped"] == "interrupted" and summary["not_run"] == 1
    assert "was not written: OSError: no space" in capsys.readouterr().err
    # The entry written as the run started is what the history holds.
    [kept] = json.loads((tmp_path / "t.run.json").read_text())
    assert kept["stopped"] == written[0] and written[0].startswith("still running")
    # With nothing else raised, the failed write is what is raised.
    monkeypatch.setattr(baseline, "_one", _fake(lambda rid: {"status": "answered"}))
    written[:] = [None]
    with pytest.raises(OSError, match="no space"):
        baseline.run("u", ids=["BU-1_r0"], workers=1, out_dir=tmp_path, argv=[])


def test_a_history_that_cannot_be_written_as_the_run_starts_stops_it_there(tmp_path, monkeypatch):
    ran = []

    def unwritable(sidecar, summary, **kwargs):
        raise OSError("no space left on device")

    monkeypatch.setattr(baseline, "_one", lambda job: ran.append(job))
    monkeypatch.setattr(baseline, "add_to_history", unwritable)
    with pytest.raises(OSError, match="no space"):
        baseline.run("t", ids=["BU-1_r0"], workers=1, out_dir=tmp_path, argv=[])
    assert ran == []


# before a paid run (MVP1 step 7) ------------------------------------------------------


def _slow(job, seconds: float = 1.5):
    """A record that takes a second and a half, as a model call can; it says which
    process ran it."""
    import os
    import time

    index, rid, _ = job
    time.sleep(seconds)
    answered = {"status": "answered", "sent": "model", "because": None, "seconds": seconds}
    return {"record_id": rid, "index": index, "records": [], "pid": os.getpid()} | answered


def _slower(job):
    return _slow(job, 6.0)


def _interrupt_as_a_group(after: float, seen: dict):
    """In ``after`` seconds, note each worker process's process group and send it SIGINT,
    as Ctrl-C would, then send this process SIGTERM; half a second later, read the run's
    history."""
    import multiprocessing
    import os
    import signal
    import threading

    def send():
        seen["workers"] = [p.pid for p in multiprocessing.active_children()]
        seen["groups"] = {os.getpgid(pid) for pid in seen["workers"]}
        for pid in seen["workers"]:
            os.kill(pid, signal.SIGINT)
        os.kill(os.getpid(), signal.SIGTERM)

    def read(path):
        seen["history"] = json.loads(path.read_text()) if path.exists() else None

    return threading.Timer(after, send), lambda path: threading.Timer(after + 0.5, read, (path,))


def test_an_interrupt_keeps_the_records_already_running(tmp_path, monkeypatch):
    import os
    import signal

    monkeypatch.setattr(baseline, "_one", _slow)
    ids = [f"BU-1_r{k}" for k in range(4)]
    seen: dict = {}
    send, read = _interrupt_as_a_group(0.5, seen)
    reader = read(tmp_path / "t.run.json")
    before = signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        send.start()
        reader.start()
        summary = baseline.run("t", ids=ids, workers=2, out_dir=tmp_path, argv=[], grace_s=30)
    finally:
        send.cancel()
        reader.cancel()
        signal.signal(signal.SIGTERM, before)
    assert len(seen["workers"]) == 2
    # Each worker is in a process group of its own, out of the way of a signal to this
    # process's group (test_a_signal_to_the_runners_group_does_not_cut_a_call sends one).
    assert seen["groups"] == set(seen["workers"]) and os.getpgid(0) not in seen["groups"]
    # The history was written before the wait, naming the records it waited for.
    [early] = seen["history"]
    assert early["stopped"] == "interrupted" and early["waiting_for"] == ids[:2]
    # The two records running when the signals came were waited for and kept (their
    # calls may be paid for), in the worker processes the signals did not stop; the two
    # not started were not run. The history now says so, in place of the early one.
    assert json.loads((tmp_path / "t.run.json").read_text()) == [summary]
    assert summary["stopped"] == "interrupted" and "waiting_for" not in summary
    assert sorted(r["record_id"] for r in summary["results"]) == ids[:2]
    assert {r["status"] for r in summary["results"]} == {"answered"}
    assert {r["pid"] for r in summary["results"]} <= set(seen["workers"]) - {os.getpid()}
    assert summary["not_run"] == 2 and "abandoned" not in summary


_DRIVER = """
import json, signal, sys
from pathlib import Path

from benchmark.mvp1 import baseline
from benchmark.mvp1 import test_mvp1_baseline as tests

baseline._one = tests._slow_marked
signal.signal(signal.SIGTERM, signal.default_int_handler)
ids = [f"BU-1_r{k}" for k in range(4)]
summary = baseline.run("t", ids=ids, workers=2, out_dir=Path(sys.argv[1]), argv=[], grace_s=30)
print(json.dumps(summary))
"""


def _slow_marked(job):
    """`_slow`, leaving a mark in the folder ``MVP1_TEST_MARKS`` names when it starts."""
    import os
    from pathlib import Path

    Path(os.environ["MVP1_TEST_MARKS"], job[1]).touch()
    return _slow(job)


@pytest.mark.parametrize("number", ["SIGINT", "SIGTERM"])
def test_a_signal_to_the_runners_group_does_not_cut_a_call(tmp_path, number):
    """A runner in a session of its own, sent Ctrl-C's SIGINT or a tool's SIGTERM as a
    signal to its whole process group, keeps the records already running."""
    import os
    import signal
    import subprocess
    import sys
    import time

    marks = tmp_path / "marks"
    marks.mkdir()
    env = os.environ | {
        "MVP1_TEST_MARKS": str(marks),
        "PYTHONPATH": os.pathsep.join([str(baseline.ROOT / "src"), str(baseline.ROOT)]),
    }
    runner = subprocess.Popen(
        [sys.executable, "-c", _DRIVER, str(tmp_path)],
        cwd=baseline.ROOT,
        env=env,
        start_new_session=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 60
        while len(list(marks.iterdir())) < 2 and runner.poll() is None:
            assert time.monotonic() < deadline, "the records did not start"
            time.sleep(0.05)
        os.killpg(runner.pid, getattr(signal, number))
        out, err = runner.communicate(timeout=60)
    finally:
        if runner.poll() is None:
            os.killpg(runner.pid, signal.SIGKILL)
            runner.wait()
    assert runner.returncode == 0, err
    summary = json.loads(out.strip().splitlines()[-1])
    assert summary["stopped"] == "interrupted"
    assert sorted(r["record_id"] for r in summary["results"]) == ["BU-1_r0", "BU-1_r1"]
    assert "abandoned" not in summary and summary["not_run"] == 2


def test_records_still_running_after_the_wait_are_stopped_and_listed(tmp_path, monkeypatch):
    import multiprocessing
    import signal
    import time

    monkeypatch.setattr(baseline, "_one", _slower)
    ids = [f"BU-1_r{k}" for k in range(3)]
    seen: dict = {}
    send, _ = _interrupt_as_a_group(0.5, seen)
    before = signal.signal(signal.SIGTERM, signal.default_int_handler)
    started = time.monotonic()
    try:
        send.start()
        summary = baseline.run("t", ids=ids, workers=2, out_dir=tmp_path, argv=[], grace_s=0.5)
    finally:
        send.cancel()
        signal.signal(signal.SIGTERM, before)
    # It did not wait out the six-second records: they were stopped, and listed.
    assert time.monotonic() - started < 4.0
    assert summary["stopped"] == "interrupted" and summary["results"] == []
    assert summary["abandoned"] == ids[:2] and summary["not_run"] == 3
    assert json.loads((tmp_path / "t.run.json").read_text()) == [summary]
    for _ in range(50):
        if not multiprocessing.active_children():
            break
        time.sleep(0.1)
    assert multiprocessing.active_children() == []


def test_with_workers_an_interrupt_is_counted_not_raised_until_the_handlers_go_back():
    import os
    import signal

    stops = baseline._Stops()
    before = signal.signal(signal.SIGTERM, signal.SIG_DFL)
    try:
        stops.install()
        counter = signal.getsignal(signal.SIGINT)
        os.kill(os.getpid(), signal.SIGINT)
        os.kill(os.getpid(), signal.SIGINT)
        assert stops.count == 2
        # A handler that does not interrupt is left alone.
        assert signal.getsignal(signal.SIGTERM) is signal.SIG_DFL
    finally:
        stops.restore()
        signal.signal(signal.SIGTERM, before)
    assert signal.getsignal(signal.SIGINT) is signal.default_int_handler
    # A counter a signal left in place, mid-way through putting the handlers back, then
    # interrupts as the handler it stood in for did.
    with pytest.raises(KeyboardInterrupt):
        counter(signal.SIGINT, None)


def test_a_worker_keeps_none_of_the_runners_signal_handlers():
    """Forked, a worker would inherit the runner's SIGTERM-as-interrupt: the pool's own
    SIGTERM (sent when a worker died) would then not end it, and the runner would wait
    for it for ever."""
    import signal
    from concurrent.futures import ProcessPoolExecutor

    stops = (signal.SIGTERM, signal.SIGHUP)  # what `main` makes an interrupt
    saved = {n: signal.signal(n, signal.default_int_handler) for n in stops}
    try:
        with ProcessPoolExecutor(1, initializer=baseline._quiet) as pool:
            handlers = pool.submit(_handlers).result(timeout=60)
    finally:
        for number, handler in saved.items():
            signal.signal(number, handler)
    assert handlers == {"SIGINT": "SIG_IGN", "SIGTERM": "SIG_DFL", "SIGHUP": "SIG_DFL"}
    # Started with SIGHUP ignored (nohup), a worker keeps it ignored; SIGTERM still ends it.
    saved = {n: signal.signal(n, signal.SIG_IGN) for n in stops}
    try:
        with ProcessPoolExecutor(1, initializer=baseline._quiet) as pool:
            handlers = pool.submit(_handlers).result(timeout=60)
    finally:
        for number, handler in saved.items():
            signal.signal(number, handler)
    assert handlers == {"SIGINT": "SIG_IGN", "SIGTERM": "SIG_DFL", "SIGHUP": "SIG_IGN"}


def _handlers() -> dict:
    import signal

    return {
        name: getattr(signal.getsignal(getattr(signal, name)), "name", "a handler")
        for name in ("SIGINT", "SIGTERM", "SIGHUP")
    }


_CRASH_DRIVER = """
import sys

from benchmark.mvp1 import baseline
from benchmark.mvp1 import test_mvp1_baseline as tests

baseline._one = tests._settles_when_cut
raise SystemExit(baseline.main(["t", "--records", "BU-1_r0,BU-1_r1", "--workers", "2",
                                "--out", sys.argv[1]]))
"""


def _settles_when_cut(job):
    """A thirty-second record that, like the model policy, settles its call when cut
    (whatever cuts it) and raises again; it leaves its process id in its mark."""
    import os
    import time
    from pathlib import Path

    Path(os.environ["MVP1_TEST_MARKS"], job[1]).write_text(str(os.getpid()))
    try:
        time.sleep(30)
    except BaseException:
        time.sleep(0.2)  # the ledger's settle
        raise
    return {"record_id": job[1], "index": job[0], "status": "answered", "records": []}


def test_a_worker_that_is_killed_stops_the_run_and_does_not_hang_it(tmp_path):
    """A worker killed mid-call (out of memory, say) while another is mid-call: the pool
    stops the other, and the runner says so and exits, instead of waiting for ever."""
    import os
    import signal
    import subprocess
    import sys
    import time

    marks = tmp_path / "marks"
    marks.mkdir()
    env = os.environ | {
        "MVP1_TEST_MARKS": str(marks),
        "PYTHONPATH": os.pathsep.join([str(baseline.ROOT / "src"), str(baseline.ROOT)]),
    }
    runner = subprocess.Popen(
        [sys.executable, "-c", _CRASH_DRIVER, str(tmp_path)],
        cwd=baseline.ROOT,
        env=env,
        start_new_session=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 60
        while len(list(marks.iterdir())) < 2 and runner.poll() is None:
            assert time.monotonic() < deadline, "the records did not start"
            time.sleep(0.05)
        time.sleep(0.3)
        os.kill(int((marks / "BU-1_r0").read_text()), signal.SIGKILL)
        out, err = runner.communicate(timeout=20)
    finally:
        if runner.poll() is None:
            os.killpg(runner.pid, signal.SIGKILL)
            runner.wait()
    assert runner.returncode == 2, err
    assert "stopped: a worker process died: BrokenProcessPool" in out
    [kept] = json.loads((tmp_path / "t.run.json").read_text())
    assert kept["stopped"].startswith("a worker process died")
    assert {r["status"] for r in kept["results"]} == {"error"} and kept["run"] == 2


def _raises_an_interrupt(job):
    if job[1] == "BU-1_r1":
        raise KeyboardInterrupt
    return _fake(lambda rid: {"status": "answered", "sent": "model", "because": None})(job)


def test_an_interrupt_a_record_raises_in_its_worker_is_its_failure_not_the_runs(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(baseline, "_one", _raises_an_interrupt)
    ids = [f"BU-1_r{k}" for k in range(4)]
    summary = baseline.run("t", ids=ids, workers=2, out_dir=tmp_path, argv=[])
    assert summary["stopped"] is None and summary["run"] == 4
    [failed] = [r for r in summary["results"] if r["status"] == "error"]
    assert (failed["record_id"], failed["note"]) == ("BU-1_r1", "KeyboardInterrupt: ")


def _uneven(job):
    """The first record takes one second, the second four."""
    return _slow(job, 1.0 if job[1] == "BU-1_r0" else 4.0)


def test_each_record_finishing_in_the_wait_is_kept_as_it_finishes(tmp_path, monkeypatch):
    """A kill that follows the stop (a tool sends SIGKILL after its SIGTERM) loses no
    record that had finished: each is kept, and the history written, as it finishes."""
    import signal
    import threading

    monkeypatch.setattr(baseline, "_one", _uneven)
    ids = ["BU-1_r0", "BU-1_r1"]
    seen: dict = {}
    send, _ = _interrupt_as_a_group(0.3, seen)
    path = tmp_path / "t.run.json"
    middle = threading.Timer(2.5, lambda: seen.update(middle=json.loads(path.read_text())))
    before = signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        send.start()
        middle.start()
        summary = baseline.run("t", ids=ids, workers=2, out_dir=tmp_path, argv=[], grace_s=30)
    finally:
        send.cancel()
        middle.cancel()
        signal.signal(signal.SIGTERM, before)
    [early] = seen["middle"]
    assert [r["record_id"] for r in early["results"]] == ["BU-1_r0"]
    assert early["waiting_for"] == ["BU-1_r1"] and early["stopped"] == "interrupted"
    assert early["run"] == 1
    assert sorted(r["record_id"] for r in summary["results"]) == ids
    assert "abandoned" not in summary and json.loads(path.read_text()) == [summary]


def _two_records(job):
    answered = {"status": "answered", "sent": "model", "because": None}
    return _fake(lambda rid: answered)(job) | {"records": ["a", "b"]}


def test_an_interrupt_while_a_record_is_kept_waits_for_it_to_be_kept(tmp_path, monkeypatch):
    """An interrupt that lands while a finished record is written to the log is taken
    once the record is kept whole: it is neither dropped nor written in part."""
    import os
    import signal

    import analyst_agent.logs as logs

    appended = []

    class Log:
        def __init__(self, path):
            pass

        def append(self, record):
            appended.append(record)

    def validate(record):
        if not appended:
            os.kill(os.getpid(), signal.SIGTERM)
        return record

    monkeypatch.setattr(baseline, "_one", _two_records)
    monkeypatch.setattr(logs, "JsonlLog", Log)
    monkeypatch.setattr(logs.LogRecord, "model_validate", staticmethod(validate))
    before = signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        ids = [f"BU-1_r{k}" for k in range(4)]
        summary = baseline.run("t", ids=ids, workers=2, out_dir=tmp_path, argv=[])
    finally:
        signal.signal(signal.SIGTERM, before)
    assert summary["stopped"] == "interrupted"
    kept = [r["record_id"] for r in summary["results"]]
    assert kept and len(appended) == 2 * len(kept)


def test_a_second_interrupt_as_the_history_is_written_still_lists_what_was_stopped(
    tmp_path, monkeypatch
):
    import signal
    import time

    real = baseline.add_to_history
    calls = []

    def interrupted_on_the_second(sidecar, summary, **kwargs):
        calls.append(summary["stopped"])
        if len(calls) == 2:
            raise KeyboardInterrupt
        real(sidecar, summary, **kwargs)

    monkeypatch.setattr(baseline, "_one", _slower)
    monkeypatch.setattr(baseline, "add_to_history", interrupted_on_the_second)
    ids = [f"BU-1_r{k}" for k in range(3)]
    seen: dict = {}
    send, _ = _interrupt_as_a_group(0.5, seen)
    before = signal.signal(signal.SIGTERM, signal.default_int_handler)
    started = time.monotonic()
    try:
        send.start()
        summary = baseline.run("t", ids=ids, workers=2, out_dir=tmp_path, argv=[], grace_s=30)
    finally:
        send.cancel()
        signal.signal(signal.SIGTERM, before)
    assert time.monotonic() - started < 4.0
    assert summary["abandoned"] == ids[:2] and "waiting_for" not in summary
    assert json.loads((tmp_path / "t.run.json").read_text()) == [summary]


def test_a_progress_line_that_cannot_be_printed_does_not_stop_the_run(tmp_path, monkeypatch):
    import sys

    class Closed:
        def write(self, text):
            raise BrokenPipeError(32, "Broken pipe")

        def flush(self):
            raise BrokenPipeError(32, "Broken pipe")

    answered = {"status": "answered", "sent": "model", "because": None}
    monkeypatch.setattr(baseline, "_one", _fake(lambda rid: answered))
    monkeypatch.setattr(sys, "stdout", Closed())
    ids = [f"BU-1_r{k}" for k in range(3)]
    summary = baseline.run("t", ids=ids, workers=1, out_dir=tmp_path, argv=[])
    assert summary["stopped"] is None and summary["run"] == 3


def _fast_then_slow(job):
    seconds = 0.1 if job[1] == "BU-1_r0" else 6.0
    return _slow(job, seconds) | {"records": ["a"]}


def test_a_run_that_fails_stops_the_records_running_and_lists_them(tmp_path, monkeypatch):
    """A log it cannot write fails the run at once: a record mid-call is stopped and
    listed as abandoned, not waited for and then thrown away."""
    import multiprocessing
    import time

    import analyst_agent.logs as logs

    def full(record):
        raise OSError("no space left on device")

    monkeypatch.setattr(baseline, "_one", _fast_then_slow)
    monkeypatch.setattr(logs.LogRecord, "model_validate", staticmethod(full))
    ids = ["BU-1_r0", "BU-1_r1"]
    started = time.monotonic()
    with pytest.raises(OSError, match="no space"):
        baseline.run("t", ids=ids, workers=2, out_dir=tmp_path, argv=[])
    [kept] = json.loads((tmp_path / "t.run.json").read_text())
    assert kept["stopped"] == "the run failed: OSError: no space left on device"
    assert kept["abandoned"] == ["BU-1_r1"] and kept["unkept"] == ["BU-1_r0"]
    assert (kept["run"], kept["not_run"]) == (0, 1)
    for _ in range(50):
        if not multiprocessing.active_children():
            break
        time.sleep(0.1)
    assert multiprocessing.active_children() == [] and time.monotonic() - started < 4.0


def test_the_runner_stops_on_sigterm_or_sighup_as_on_an_interrupt(tmp_path, monkeypatch):
    import signal

    seen = {}

    def run(name, **kwargs):
        seen["handler"] = signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGHUP)
        return {
            "run": 0,
            "skipped_answered": 0,
            "not_run": 0,
            "seconds": 0.0,
            "stopped": None,
            "results": [],
        }

    monkeypatch.setattr(baseline, "run", run)
    saved = (
        signal.signal(signal.SIGTERM, signal.SIG_DFL),
        signal.signal(signal.SIGHUP, signal.SIG_DFL),
    )
    try:
        assert baseline.main(["t", "--records", "BU-1_r0", "--out", str(tmp_path)]) == 0
        assert seen["handler"] == (signal.default_int_handler,) * 2
        assert signal.getsignal(signal.SIGTERM) is signal.SIG_DFL
        assert signal.getsignal(signal.SIGHUP) is signal.SIG_DFL
        # Started under nohup, SIGHUP is ignored, and stays ignored.
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
        assert baseline.main(["u", "--records", "BU-1_r0", "--out", str(tmp_path)]) == 0
        assert seen["handler"] == (signal.default_int_handler, signal.SIG_IGN)
        assert signal.getsignal(signal.SIGHUP) is signal.SIG_IGN
    finally:
        signal.signal(signal.SIGTERM, saved[0])
        signal.signal(signal.SIGHUP, saved[1])


def test_an_interrupted_run_prints_its_spend_and_says_so(tmp_path, monkeypatch, capsys):
    spend = baseline.spend_summary([{"kind": "reserve", "id": "a", "usd": 0.01}])

    def run(name, **kwargs):
        return {
            "run": 1,
            "skipped_answered": 0,
            "not_run": 2,
            "seconds": 1.0,
            "stopped": "interrupted",
            "results": [],
            "spend": spend,
        }

    monkeypatch.setattr(baseline, "run", run)
    assert baseline.main(["t", "--records", "BU-1_r0", "--out", str(tmp_path)]) == 130
    out = capsys.readouterr().out
    assert "this run's spend: $0.0100" in out and "stopped: interrupted" in out

    def interrupted_again(name, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(baseline, "run", interrupted_again)
    assert baseline.main(["u", "--records", "BU-1_r0", "--out", str(tmp_path)]) == 130
    assert "interrupted: see" in capsys.readouterr().err


def test_spread_takes_one_record_of_every_spec_first_and_every_family_early():
    from benchmark.mvp1 import records

    ids = records.record_ids(2)
    spread = baseline.spread(ids)
    assert sorted(spread) == sorted(ids) and len(spread) == len(set(spread))
    first = [records.split_id(r) for r in spread[: len(ids) // 2]]
    assert len({spec for spec, _ in first}) == len(first) and {k for _, k in first} == {0}
    family = {spec.split("-")[0] for spec, _ in first}
    assert {records.split_id(r)[0].split("-")[0] for r in spread[:10]} == family
    # An id that is not a record's is a spec of its own, to be refused when it runs.
    mixed = baseline.spread(["BU-1_r0", "nonsense", "BU-1_r1"])
    assert mixed == ["BU-1_r0", "nonsense", "BU-1_r1"]


def _llm_env(monkeypatch, ledger: str = "") -> None:
    """The llm policy's settings as a step-7 run has them, with a stand-in key."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-a-key")
    monkeypatch.setenv("ANALYST_AGENT_SPEND_LEDGER", ledger)
    for name in (
        "ANALYST_AGENT_LLM_BASE_URL",
        "ANALYST_AGENT_LLM_PROVIDER",
        "ANALYST_AGENT_MODEL",
        "ANALYST_AGENT_EFFORT",
        "ANALYST_AGENT_MAX_TOKENS",
        "ANALYST_AGENT_SPEND_CAP_USD",
        "ANTHROPIC_API_URL",
        "ANTHROPIC_BASE_URL",
        "ANTHROPIC_CUSTOM_HEADERS",
    ):
        monkeypatch.delenv(name, raising=False)


def _metered(job):
    """A record whose model calls the ledger priced, charged at their hold, saw refused
    or never sent, and left open; it says which process ran it."""
    import os

    ledger = baseline._ledger()
    for usd, basis in [(0.002, "usage"), (0.01, "unknown, charged the reservation")]:
        ledger.settle(ledger.reserve(0.01), usd, basis=basis)
    ledger.settle(ledger.reserve(0.01), 0.0, basis="refused, not billed")
    ledger.settle(ledger.reserve(0.01), 0.0, basis="never sent: the client could not build it")
    ledger.reserve(0.02)  # never settled: the worst case counts
    index, rid, _ = job
    answered = {"status": "answered", "sent": "model", "because": None, "seconds": 0.0}
    return {"record_id": rid, "index": index, "records": [], "pid": os.getpid()} | answered


def test_an_llm_run_records_how_it_sent_and_what_it_spent(tmp_path, monkeypatch):
    import os

    from analyst_agent.config import DEFAULT_MODEL

    _llm_env(monkeypatch, ledger=str(tmp_path / "l.jsonl"))
    monkeypatch.setenv("ANALYST_AGENT_LLM_BASE_URL", "http://127.0.0.1:9/v1?token=hidden")
    monkeypatch.setattr(baseline, "_one", _metered)
    baseline._ledger().settle("earlier", 0.5, basis="usage")  # not this run's
    summary = baseline.run(
        "t", policy="llm", ids=["BU-1_r0"], workers=1, out_dir=tmp_path, argv=[], counted_in=0.25
    )
    # Even one worker calls the model in a process of its own, out of an interrupt's way.
    assert summary["results"][0]["pid"] != os.getpid()
    llm = summary["llm"]
    assert (llm["model"], llm["effort"], llm["max_tokens"]) == (DEFAULT_MODEL, "medium", 16000)
    assert (llm["endpoint"], llm["timeout_s"], llm["spend_cap_usd"]) == (
        "http://127.0.0.1:9",
        300.0,
        25.0,
    )
    assert "hidden" not in json.dumps(summary) and llm["spend_ledger"].endswith("l.jsonl")
    spend = summary["spend"]
    assert spend["metered"] == {"attempts": 1, "usd": 0.002}
    assert spend["worst_case"] == {"attempts": 2, "usd": 0.03}
    assert spend["refused"] == {"attempts": 2, "usd": 0.0}
    # Spend from earlier logs, counted in before the run, is shown but not in its total.
    assert spend["from_logs"] == {"attempts": 1, "usd": 0.25}
    assert spend["usd"] == pytest.approx(0.032)
    assert json.loads((tmp_path / "t.run.json").read_text())[0]["spend"] == spend
    lines = baseline._spend_lines(spend)
    assert lines.startswith("this run's spend: $0.0320") and "from earlier logs" in lines


@pytest.mark.parametrize(
    "url, endpoint",
    [
        ("http://[::1]:9/v1", "http://[::1]:9"),
        ("https://user:secret@proxy.example:8443/a?b=c", "https://proxy.example:8443"),
        ("http://stand-in:port/v1", "http://stand-in"),
    ],
)
def test_the_endpoint_recorded_is_its_scheme_host_and_port(monkeypatch, url, endpoint):
    _llm_env(monkeypatch)
    monkeypatch.setenv("ANALYST_AGENT_LLM_BASE_URL", url)
    assert baseline._llm_settings()["endpoint"] == endpoint


def test_a_base_url_set_for_another_program_is_not_where_the_calls_go(monkeypatch):
    _llm_env(monkeypatch)
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://elsewhere.invalid")
    assert baseline._llm_settings()["endpoint"] == "https://api.anthropic.com"


def test_an_llm_run_will_not_start_without_a_key(tmp_path, monkeypatch, capsys):
    _llm_env(monkeypatch)
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    args = ["t", "--policy", "llm", "--records", "BU-1_r0", "--out", str(tmp_path)]
    assert baseline.main(args) == 2
    assert "not started: PluginError: no API key" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_the_ledger_is_kept_with_the_logs_and_counts_what_they_record(
    tmp_path, monkeypatch, capsys
):
    import os

    _llm_env(monkeypatch)
    lines = [
        {"kind": "reply_attempt", "body": {"cost_usd": 0.3}},
        {"kind": "reply_attempt", "body": {"cost_usd": None}},
        {"kind": "render", "body": {"cost_usd": 9.0, "note": "reply_attempt"}},
    ]
    text = "\n".join(json.dumps(line) for line in lines) + "\nnot json reply_attempt\n"
    (tmp_path / "earlier.jsonl").write_text(text)
    assert baseline.logged_spend(tmp_path) == pytest.approx(0.3)
    used = []

    def run(name, **kwargs):
        used.append((os.environ["ANALYST_AGENT_SPEND_LEDGER"], kwargs["counted_in"]))
        return {
            "run": 0,
            "skipped_answered": 0,
            "not_run": 0,
            "seconds": 0.0,
            "stopped": None,
            "results": [],
        }

    monkeypatch.setattr(baseline, "run", run)
    args = ["t", "--policy", "llm", "--records", "BU-1_r0", "--out", str(tmp_path)]
    assert baseline.main(args) == 0
    ledger = tmp_path / baseline.LEDGER_NAME
    assert used == [(str(ledger.resolve()), pytest.approx(0.3))]
    [entry] = [json.loads(line) for line in ledger.read_text().splitlines()]
    assert entry["usd"] == pytest.approx(0.3) and entry["basis"].startswith("spend recorded")
    out = capsys.readouterr().out
    assert "the ledger lacked $0.3000" in out and "$0.3000 spent" in out
    # Counted once: run again, the ledger already holds it.
    assert baseline.main(args) == 0
    assert len(ledger.read_text().splitlines()) == 1 and used[-1][1] == 0.0


def test_a_log_it_must_not_add_to_is_refused_before_anything_is_counted(
    tmp_path, monkeypatch, capsys
):
    from analyst_agent.config import DEFAULT_MODEL

    _llm_env(monkeypatch)
    (tmp_path / "t.jsonl").write_text("")
    spent = {"kind": "reply_attempt", "body": {"cost_usd": 0.3}}
    (tmp_path / "earlier.jsonl").write_text(json.dumps(spent) + "\n")
    args = ["t", "--policy", "llm", "--records", "BU-1_r0", "--out", str(tmp_path)]
    assert baseline.main(args) == 2
    assert "not started: FileExistsError" in capsys.readouterr().err
    monkeypatch.setattr(baseline, "models_in", lambda path: {"another-model"})
    assert baseline.main([*args, "--resume"]) == 2
    assert "holds replies from another-model" in capsys.readouterr().err
    # The same model, sent to a stand-in: its replies would be skipped as answered.
    monkeypatch.setattr(baseline, "models_in", lambda path: {DEFAULT_MODEL})
    stand_in = [{"policy": "llm", "llm": {"endpoint": "http://127.0.0.1:8"}}]
    (tmp_path / "t.run.json").write_text(json.dumps(stand_in))
    assert baseline.main([*args, "--resume"]) == 2
    assert "holds replies sent to http://127.0.0.1:8" in capsys.readouterr().err
    # Nothing was counted in or held.
    assert not (tmp_path / baseline.LEDGER_NAME).exists()


def test_an_llm_log_is_resumed_only_by_the_model_that_wrote_it(tmp_path, monkeypatch):
    _llm_env(monkeypatch, ledger=str(tmp_path / "l.jsonl"))
    (tmp_path / "t.jsonl").write_text("")
    monkeypatch.setattr(baseline, "models_in", lambda path: {"another-model"})
    with pytest.raises(ValueError, match="holds replies from another-model"):
        baseline.run(
            "t", policy="llm", ids=["BU-1_r0"], workers=1, out_dir=tmp_path, resume=True, argv=[]
        )


def test_each_invocation_is_in_the_history_with_its_endpoint_before_its_first_record(
    tmp_path, monkeypatch
):
    _llm_env(monkeypatch, ledger=str(tmp_path / "l.jsonl"))
    monkeypatch.setenv("ANALYST_AGENT_LLM_BASE_URL", "http://127.0.0.1:9/v1")
    monkeypatch.setattr(baseline, "_one", _reads_the_history)
    monkeypatch.setenv("MVP1_TEST_HISTORY", str(tmp_path / "t.run.json"))
    summary = baseline.run("t", policy="llm", ids=["BU-1_r0"], workers=1, out_dir=tmp_path, argv=[])
    [seen] = summary["results"][0]["history"]
    assert seen["llm"]["endpoint"] == "http://127.0.0.1:9"
    assert seen["stopped"].startswith("still running") and seen["policy"] == "llm"
    # Put in place of that entry as the run ends.
    [kept] = json.loads((tmp_path / "t.run.json").read_text())
    assert kept == summary and kept["stopped"] is None


def _reads_the_history(job):
    import os
    from pathlib import Path

    history = json.loads(Path(os.environ["MVP1_TEST_HISTORY"]).read_text())
    answered = {"status": "answered", "sent": "model", "because": None, "seconds": 0.0}
    return {"record_id": job[1], "index": job[0], "records": [], "history": history} | answered


@pytest.mark.parametrize(
    "history",
    [
        None,  # a runner killed outright before this one wrote its history
        '[{"policy": "llm", "argv": [',  # cut short
        '[{"policy": "llm", "llm": {"model": "m"}}]',  # written before endpoints were
        "[]",
    ],
)
def test_a_resume_is_refused_when_the_history_does_not_say_where_replies_went(
    tmp_path, monkeypatch, history
):
    from analyst_agent.config import DEFAULT_MODEL

    _llm_env(monkeypatch)
    (tmp_path / "t.jsonl").write_text("")
    if history is not None:
        (tmp_path / "t.run.json").write_text(history)
    monkeypatch.setattr(baseline, "models_in", lambda path: {DEFAULT_MODEL})
    with pytest.raises(ValueError, match="does not say where they were sent"):
        baseline.check_log(tmp_path, "t", "llm", resume=True)
    # A log with no replies yet has nothing a resume would skip.
    monkeypatch.setattr(baseline, "models_in", lambda path: set())
    assert baseline.check_log(tmp_path, "t", "llm", resume=True) == tmp_path / "t.jsonl"


def test_a_resume_is_refused_once_a_history_was_kept_aside_unreadable(tmp_path, monkeypatch):
    from analyst_agent.config import DEFAULT_MODEL

    _llm_env(monkeypatch)
    (tmp_path / "t.jsonl").write_text("")
    here = [{"policy": "llm", "llm": {"endpoint": "https://api.anthropic.com"}}]
    (tmp_path / "t.run.json").write_text(json.dumps(here))
    monkeypatch.setattr(baseline, "models_in", lambda path: {DEFAULT_MODEL})
    assert baseline.check_log(tmp_path, "t", "llm", resume=True) == tmp_path / "t.jsonl"
    (tmp_path / "t.run.json.unreadable-20261213T000000").write_text("[")
    with pytest.raises(ValueError, match="does not say where they were sent"):
        baseline.check_log(tmp_path, "t", "llm", resume=True)


def test_a_second_invocation_of_a_name_is_refused_while_one_runs(tmp_path, monkeypatch, capsys):
    ran = []
    monkeypatch.setattr(baseline, "_one", lambda job: ran.append(job))
    held = baseline._claim(tmp_path, "t")
    try:
        with pytest.raises(RuntimeError, match="another invocation of t is running") as refused:
            baseline.run("t", ids=["BU-1_r0"], workers=1, out_dir=tmp_path, argv=[])
        assert any("not started" in note for note in refused.value.__notes__)
        args = ["t", "--records", "BU-1_r0", "--out", str(tmp_path)]
        assert baseline.main(args) == 2
        assert "not started: RuntimeError: another invocation of t is running" in (
            capsys.readouterr().err
        )
        assert ran == [] and not (tmp_path / "t.run.json").exists()
    finally:
        import os

        os.close(held)
    # Once it has ended, the name runs again.
    answered = {"status": "answered", "sent": "model", "because": None}
    monkeypatch.setattr(baseline, "_one", _fake(lambda rid: answered))
    assert baseline.run("t", ids=["BU-1_r0"], workers=1, out_dir=tmp_path, argv=[])["run"] == 1


def test_interrupts_during_the_clean_up_do_not_cut_it(tmp_path, monkeypatch):
    """A first interrupt, a second that stops the wait, and more while the workers are
    being stopped (a tool that keeps signalling): the records running are stopped and
    listed, and nothing is left running."""
    import multiprocessing
    import os
    import signal
    import threading
    import time

    real = baseline._stop_workers

    def signalled_while_stopping(pool):
        for _ in range(5):
            os.kill(os.getpid(), signal.SIGTERM)
        time.sleep(0.05)
        real(pool)

    monkeypatch.setattr(baseline, "_one", _slower)
    monkeypatch.setattr(baseline, "_stop_workers", signalled_while_stopping)
    ids = [f"BU-1_r{k}" for k in range(3)]
    senders = [
        threading.Timer(after, os.kill, (os.getpid(), signal.SIGTERM)) for after in (0.5, 1.0)
    ]
    before = signal.signal(signal.SIGTERM, signal.default_int_handler)
    started = time.monotonic()
    try:
        for sender in senders:
            sender.start()
        summary = baseline.run("t", ids=ids, workers=2, out_dir=tmp_path, argv=[], grace_s=30)
    finally:
        for sender in senders:
            sender.cancel()
        signal.signal(signal.SIGTERM, before)
    assert time.monotonic() - started < 4.0
    assert summary["stopped"] == "interrupted" and summary["abandoned"] == ids[:2]
    assert json.loads((tmp_path / "t.run.json").read_text()) == [summary]
    for _ in range(50):
        if not multiprocessing.active_children():
            break
        time.sleep(0.1)
    assert multiprocessing.active_children() == []


def _answers(job):
    answered = {"status": "answered", "sent": "model", "because": None}
    return _fake(lambda rid: answered)(job)


def test_a_closed_stdout_does_not_change_how_the_runner_exits(tmp_path, monkeypatch):
    """Its output piped to a reader that left (``| head -c 1``): the records still run
    in worker processes, and the exit code is the run's, not a broken pipe's."""
    import os
    import sys

    read, write = os.pipe()
    os.close(read)
    closed = os.fdopen(write, "w")
    monkeypatch.setattr(baseline, "_one", _answers)
    monkeypatch.setattr(sys, "stdout", closed)
    try:
        args = ["t", "--records", "BU-1_r0,BU-1_r1", "--workers", "2", "--out", str(tmp_path)]
        assert baseline.main(args) == 0
    finally:
        monkeypatch.undo()
        closed.close()
    [kept] = json.loads((tmp_path / "t.run.json").read_text())
    assert kept["run"] == 2 and kept["stopped"] is None


def test_a_run_that_fails_says_whether_anything_ran(tmp_path, monkeypatch, capsys):
    def unwritable(sidecar, summary, **kwargs):
        raise OSError("no space left on device")

    monkeypatch.setattr(baseline, "add_to_history", unwritable)
    args = ["t", "--records", "BU-1_r0", "--out", str(tmp_path)]
    assert baseline.main(args) == 2
    assert "not started: OSError: no space left on device" in capsys.readouterr().err

    def fails(name, **kwargs):
        raise OSError("the disk went away")

    monkeypatch.setattr(baseline, "run", fails)
    assert baseline.main(args) == 2
    assert "stopped: the run failed: OSError: the disk went away" in capsys.readouterr().err


def _sends_as_it_waits(signals: tuple, when):
    """A stand-in for the runner's ``wait``: the first time ``when(running)`` holds, this
    process is sent ``signals``, one after the other, before the wait itself."""
    import os
    from concurrent.futures import wait as real_wait

    sent = []

    def wait(running, **kwargs):
        if not sent and when(running):
            sent.append(True)
            for number in signals:
                os.kill(os.getpid(), number)
        return real_wait(running, **kwargs)

    return wait


def test_interrupts_sent_together_count_as_one_and_the_records_running_are_kept(
    tmp_path, monkeypatch
):
    """A closed terminal sends the runner SIGHUP twice at once (the kernel, then the shell
    passing it on): one stop, and the records already running are kept, not cut and
    paid for again."""
    import signal

    monkeypatch.setattr(baseline, "_one", _slow)
    signals = (signal.SIGHUP, signal.SIGTERM)
    monkeypatch.setattr(baseline, "wait", _sends_as_it_waits(signals, lambda running: True))
    before = {number: signal.signal(number, signal.default_int_handler) for number in signals}
    try:
        ids = ["BU-1_r0", "BU-1_r1"]
        summary = baseline.run("t", ids=ids, workers=2, out_dir=tmp_path, argv=[], grace_s=30)
    finally:
        for number, handler in before.items():
            signal.signal(number, handler)
    assert summary["stopped"] == "interrupted" and "abandoned" not in summary
    assert sorted(r["record_id"] for r in summary["results"]) == ids


def _spend_stop_then_slow(job):
    if job[1] == "BU-1_r0":
        return _fake(lambda rid: {"status": "spend_stop", "note": "SpendCapReached: over"})(job)
    return _slow(job, 1.0)


def test_an_interrupt_after_the_spend_stop_keeps_its_reason_and_exit_status(
    tmp_path, monkeypatch, capsys
):
    import signal

    monkeypatch.setattr(baseline, "_one", _spend_stop_then_slow)
    after_the_stop = _sends_as_it_waits((signal.SIGTERM,), lambda running: len(running) == 1)
    monkeypatch.setattr(baseline, "wait", after_the_stop)
    before = signal.signal(signal.SIGTERM, signal.SIG_DFL)  # main makes it an interrupt
    try:
        args = ["t", "--records", "BU-1_r0,BU-1_r1", "--workers", "2", "--out", str(tmp_path)]
        assert baseline.main(args) == 2
    finally:
        signal.signal(signal.SIGTERM, before)
    [kept] = json.loads((tmp_path / "t.run.json").read_text())
    reason = "the spend stop refused a call: SpendCapReached: over"
    assert kept["stopped"] == f"{reason}; then interrupted"
    assert sorted(r["status"] for r in kept["results"]) == ["answered", "spend_stop"]
    assert f"stopped: {reason}; then interrupted" in capsys.readouterr().out


def test_a_pool_that_does_not_start_fails_the_run_and_the_history_says_so(tmp_path, monkeypatch):
    def no_pool(*args, **kwargs):
        raise OSError(24, "Too many open files")

    monkeypatch.setattr(baseline, "ProcessPoolExecutor", no_pool)
    monkeypatch.setattr(baseline, "_one", _answers)
    with pytest.raises(OSError):
        baseline.run("t", ids=["BU-1_r0"], workers=2, out_dir=tmp_path, argv=[])
    [kept] = json.loads((tmp_path / "t.run.json").read_text())
    assert kept["stopped"] == "the run failed: OSError: [Errno 24] Too many open files"
    assert (kept["run"], kept["not_run"]) == (0, 1)


def _slow_with_a_record(job):
    return _slow(job, 1.0) | {"records": ["a"]}


def test_a_record_that_cannot_be_kept_in_the_wait_fails_the_run_and_says_so(tmp_path, monkeypatch):
    import signal

    import analyst_agent.logs as logs

    def full(record):
        raise OSError("no space left on device")

    monkeypatch.setattr(baseline, "_one", _slow_with_a_record)
    monkeypatch.setattr(logs.LogRecord, "model_validate", staticmethod(full))
    monkeypatch.setattr(
        baseline, "wait", _sends_as_it_waits((signal.SIGTERM,), lambda running: True)
    )
    before = signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        with pytest.raises(OSError, match="no space"):
            baseline.run("t", ids=["BU-1_r0"], workers=2, out_dir=tmp_path, argv=[], grace_s=30)
    finally:
        signal.signal(signal.SIGTERM, before)
    [kept] = json.loads((tmp_path / "t.run.json").read_text())
    failed = "the run failed: OSError: no space left on device"
    assert kept["stopped"] == f"interrupted, then {failed}"
    assert kept["unkept"] == ["BU-1_r0"]


def test_a_refusal_that_cannot_be_printed_still_exits_as_a_refusal(tmp_path, monkeypatch):
    """Its stderr a pipe whose reader left: a run refused before it starts still ends with
    status 2, not with the error printing the refusal raised."""
    import os
    import sys

    (tmp_path / "t.jsonl").write_text("")
    read, write = os.pipe()
    os.close(read)
    closed = os.fdopen(write, "w")
    monkeypatch.setattr(sys, "stderr", closed)
    try:
        assert baseline.main(["t", "--records", "BU-1_r0", "--out", str(tmp_path)]) == 2
    finally:
        monkeypatch.undo()
        closed.close()


def test_a_run_started_while_its_caller_handles_an_error_is_not_that_errors(tmp_path, monkeypatch):
    """A caller that runs again from its ``except`` block (a retry): the run that finishes
    cleanly is not recorded as stopped by the caller's exception."""
    monkeypatch.setattr(baseline, "_one", _answers)
    for workers in (1, 2):
        out = tmp_path / str(workers)
        try:
            raise ConnectionError("an earlier attempt failed")
        except ConnectionError:
            summary = baseline.run("t", ids=["BU-1_r0"], workers=workers, out_dir=out, argv=[])
        assert summary["stopped"] is None
        assert json.loads((out / "t.run.json").read_text())[0]["stopped"] is None
