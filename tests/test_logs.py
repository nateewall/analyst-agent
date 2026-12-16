"""The logs keep each wording in full (MVP1 step 6): the packet, the text sent or not,
every guard check, what was sent and why, and what it cost. A log written to disk reads
back record for record."""

import json
import math

import pytest

from analyst_agent import Analyst
from analyst_agent.agent import Wording
from analyst_agent.agent.llm import _claims_payload
from analyst_agent.agent.prompts import render_prompt
from analyst_agent.agent.spend import SpendCapReached
from analyst_agent.bootstrap import build_deps
from analyst_agent.config import Settings
from analyst_agent.contracts import ExplanationPacket, PlanDocument
from analyst_agent.engines.base import path_trace_of
from analyst_agent.engines.stub import stub_engines
from analyst_agent.explain.claims import PACKET_VERSION, VERDICT
from analyst_agent.explain.guard import GUARD_POLICY_VERSION, output_guard
from analyst_agent.explain.render import plain_render, standard_honest_reply
from analyst_agent.fixtures import demo_deps, job_loss_at_58
from analyst_agent.harness.run import input_hash, text_hash
from analyst_agent.logs import JsonlLog, LogUnreadable, MemoryLog, read_log
from analyst_agent.placeholders import MARKET_SETS


class _Says:
    """A policy that words every packet with ``make(packet)``, or raises ``error``."""

    model_id = "says-policy"

    def __init__(self, make=plain_render, error: Exception | None = None, **wording):
        self.make, self.error, self.wording = make, error, wording

    def word_claims(self, packet, render):
        if self.error is not None:
            raise self.error
        return Wording(text=self.make(packet), model=self.model_id, **self.wording)


def _flipped(packet: ExplanationPacket) -> str:
    """The plain render with the first weakness called resolved."""
    first = next(c for c in packet.claims if c.kind == "weakness" and c.status != "resolved")
    text = plain_render(packet)
    return text.replace(f"{first.label}: {VERDICT[first.status]}", f"{first.label}: resolved", 1)


def _run(policy=None):
    deps = demo_deps(policy=policy)
    response = Analyst(deps).run(job_loss_at_58())
    return deps, response, deps.log.of("reply_attempt")


def test_each_wording_is_logged_in_full_with_its_packet_and_every_check():
    deps, response, attempts = _run()
    assert len(attempts) == 1
    attempt = attempts[0].body
    # The packet in full: it rebuilds the claims the run sent.
    packet = ExplanationPacket.model_validate(attempt["packet"])
    assert packet == response.claims and attempt["plan_id"] == response.plan_id
    # What the model was sent, by hash.
    assert attempt["prompt_hash"] == text_hash(render_prompt("advisor"))
    assert attempt["payload_hash"] == text_hash(_claims_payload(packet))
    # The text, the guard's both decisions and every check, by name and in order.
    assert attempt["text"] == response.text == plain_render(packet)
    decision = output_guard(attempt["text"], packet)
    guard = attempt["guard"]
    assert (guard["strict"], guard["lenient"]) == (True, True)
    assert [c["name"] for c in guard["checks"]] == [c.name for c in decision.checks]
    assert guard["policy_version"] == GUARD_POLICY_VERSION
    assert guard["text_chars"] == len(attempt["text"])
    assert (attempt["sent"], attempt["code_written_because"]) == ("model", None)
    assert attempt["code_written_guard"] is None and attempt["error"] is None
    assert attempt["guard_seconds"] >= 0 and attempt["wording_seconds"] >= 0


def test_blocked_wording_is_logged_with_what_each_check_found():
    deps, response, attempts = _run(_Says(_flipped, stop_reason="end_turn", calls=1))
    attempt = attempts[0].body
    packet = ExplanationPacket.model_validate(attempt["packet"])
    # The blocked text is kept; the reader got the code-written reply.
    assert attempt["text"] == _flipped(packet) != response.text
    assert response.text == standard_honest_reply(packet) and response.standard_reply_used
    assert (attempt["sent"], attempt["code_written_because"]) == ("code_written", "blocked")
    assert attempt["code_written_guard"]["strict"] is True
    assert (attempt["stop_reason"], attempt["calls"]) == ("end_turn", 1)
    status = next(c for c in attempt["guard"]["checks"] if c["name"] == "status_words")
    assert not status["passed"] and "status_words" in attempt["guard"]["failed"]
    [item] = status["items"]
    assert item["expected"] == "remaining" and "resolved" in item["found"]
    # The short guard record says the same.
    assert deps.log.of("guard_decision")[0].body["standard_reply_used"] is True


def test_a_declined_request_sends_the_code_written_reply_and_says_why():
    _, response, attempts = _run(_Says(lambda p: "", declined=True, stop_reason="refusal"))
    attempt = attempts[0].body
    assert response.standard_reply_used and attempt["declined"] is True
    assert attempt["code_written_because"] == "declined"


def test_a_failed_call_sends_the_code_written_reply_and_logs_the_error():
    deps, response, attempts = _run(_Says(error=ConnectionError("the line dropped")))
    assert response.status == "answered" and response.standard_reply_used
    attempt = attempts[0].body
    assert attempt["error"] == "ConnectionError: the line dropped"
    assert (attempt["text"], attempt["code_written_because"]) == ("", "call_failed")
    assert deps.log.of("render")[0].body["error"] == attempt["error"]


def test_the_spend_stop_stops_the_run_and_is_not_a_failed_call():
    with pytest.raises(SpendCapReached):
        _run(_Says(error=SpendCapReached("over the cap")))


def test_the_plan_is_logged_in_full_and_rebuilds():
    deps, _, _ = _run()
    plan = job_loss_at_58()
    snapshot = deps.log.of("input_snapshot")[0].body
    assert PlanDocument.model_validate(snapshot["plan"]) == plan
    assert snapshot["plan_hash"] == input_hash(plan.model_dump(mode="json"))


def test_the_manifest_names_the_packet_version():
    deps, _, _ = _run()
    assert all(r.manifest.packet == PACKET_VERSION for r in deps.log.records)


# the log on disk ---------------------------------------------------------------------


def _disk_log(tmp_path):
    memory = MemoryLog()
    Analyst(demo_deps(log=memory)).run(job_loss_at_58())
    path = tmp_path / "run.jsonl"
    log = JsonlLog(path)
    for record in memory.records:
        log.append(record)
    return path, memory.records


def _json(records) -> list[dict]:
    return [r.model_dump(mode="json") for r in records]


def test_a_log_on_disk_reads_back_record_for_record(tmp_path):
    path, written = _disk_log(tmp_path)
    assert _json(read_log(path)) == _json(written)
    # A figure that is not a number is written as null, as pydantic's JSON form has it.
    JsonlLog(path).write("comparison", "req-x", written[0].manifest, value=math.nan)
    assert read_log(path)[-1].body["value"] is None


def test_an_unfinished_last_line_is_left_out_then_cut_by_the_next_write(tmp_path):
    path, written = _disk_log(tmp_path)
    whole = path.read_bytes()
    path.write_bytes(whole + whole.splitlines(keepends=True)[0][:40])
    assert _json(read_log(path)) == _json(written)
    JsonlLog(path).append(written[0])
    assert _json(read_log(path)) == _json([*written, written[0]])
    assert path.read_bytes().endswith(b"\n")


def test_a_whole_last_record_missing_its_newline_is_kept(tmp_path):
    path, written = _disk_log(tmp_path)
    path.write_bytes(path.read_bytes().rstrip(b"\n"))
    assert _json(read_log(path)) == _json(written)
    JsonlLog(path).append(written[0])
    assert _json(read_log(path)) == _json([*written, written[0]])


def test_a_line_it_cannot_read_is_named(tmp_path):
    path, written = _disk_log(tmp_path)
    lines = path.read_text().splitlines(keepends=True)
    lines[2] = json.dumps({"kind": "not-a-kind"}) + "\n"
    path.write_text("".join(lines))
    with pytest.raises(LogUnreadable, match="line 3"):
        read_log(path)


def test_an_unfinished_last_line_cut_inside_a_character_is_left_out(tmp_path):
    path, written = _disk_log(tmp_path)
    path.write_bytes(path.read_bytes() + '{"kind": "café'.encode()[:-1])
    assert _json(read_log(path)) == _json(written)


def test_a_line_that_is_not_text_is_named(tmp_path):
    path, written = _disk_log(tmp_path)
    lines = path.read_bytes().splitlines(keepends=True)
    lines[1] = b"\xff\xfe\n"
    path.write_bytes(b"".join(lines))
    with pytest.raises(LogUnreadable, match="line 2"):
        read_log(path)


def _append_many(path, record, n):
    log = JsonlLog(path)
    for _ in range(n):
        log.append(record)


def test_writers_in_several_processes_never_cut_each_others_lines(tmp_path):
    import multiprocessing

    path, written = _disk_log(tmp_path)
    # A crash left a line unfinished; four writers then race to end it and append.
    path.write_bytes(path.read_bytes() + b'{"kind": "requ')
    context = multiprocessing.get_context("fork")
    writers = [context.Process(target=_append_many, args=(path, written[-1], 25)) for _ in range(4)]
    for writer in writers:
        writer.start()
    for writer in writers:
        writer.join(timeout=60)
    assert [w.exitcode for w in writers] == [0, 0, 0, 0]
    records = read_log(path)
    assert _json(records) == _json([*written, *[written[-1]] * 100])


def test_a_log_that_is_a_pipe_is_written_as_it_comes(tmp_path):
    import os
    import threading

    _, written = _disk_log(tmp_path)
    pipe = tmp_path / "pipe"
    os.mkfifo(pipe)
    got: list[bytes] = []
    reader = threading.Thread(target=lambda: got.append(pipe.read_bytes()))
    reader.start()
    JsonlLog(pipe).append(written[0])
    reader.join(timeout=10)
    assert got and json.loads(got[0]) == written[0].model_dump(mode="json")


# the reply that stands in, and the command line -------------------------------------------


def test_a_code_written_reply_the_guard_blocks_is_logged_before_the_run_stops(monkeypatch):
    from analyst_agent.harness import run as harness_run
    from analyst_agent.harness.run import HarnessError

    monkeypatch.setattr(harness_run, "standard_honest_reply", lambda p: "It is guaranteed.")
    deps = demo_deps(policy=_Says(_flipped))
    with pytest.raises(HarnessError, match="standard reply failed the guard"):
        Analyst(deps).run(job_loss_at_58())
    [attempt] = deps.log.of("reply_attempt")
    assert attempt.body["code_written_because"] == "blocked"
    assert attempt.body["code_written_guard"]["strict"] is False
    assert "vocabulary" in attempt.body["code_written_guard"]["failed"]
    assert attempt.body["text"] == _flipped(
        ExplanationPacket.model_validate(attempt.body["packet"])
    )


@pytest.mark.parametrize(
    ("policy", "says", "code"),
    [
        (_Says(), None, 0),
        (_Says(_flipped), "the model's wording failed the guard (status_words", 0),
        (_Says(lambda p: "", declined=True), "the model declined to word the claims", 0),
        (
            _Says(error=ConnectionError("the line dropped")),
            "the model call failed (ConnectionError: the line dropped)",
            1,
        ),
    ],
)
def test_the_command_line_says_why_the_code_written_reply_was_sent(
    monkeypatch, capsys, policy, says, code
):
    import argparse

    from analyst_agent import cli

    monkeypatch.setattr(cli, "build_deps", lambda settings, log: demo_deps(policy=policy, log=log))
    args = argparse.Namespace(json=False, log=False, live=False)
    assert cli._run_plan(args, job_loss_at_58()) == code
    out = capsys.readouterr().out
    if says is None:
        assert "code-written reply sent" not in out
    else:
        assert f"wording      {says}" in out and "code-written reply sent" in out


def test_without_file_locks_an_unfinished_last_line_is_still_cut(tmp_path, monkeypatch):
    from analyst_agent import logs

    path, written = _disk_log(tmp_path)
    path.write_bytes(path.read_bytes() + b'{"kind": "requ')
    monkeypatch.setattr(logs, "_lock", lambda handle: False)
    JsonlLog(path).append(written[0])
    assert _json(read_log(path)) == _json([*written, written[0]])


def test_a_log_it_may_write_but_not_read_is_appended_to(tmp_path, monkeypatch):
    from pathlib import Path

    path, written = _disk_log(tmp_path)
    stock = Path.open

    def write_only(self, mode="r", *args, **kwargs):
        if self == path and ("+" in mode or "r" in mode):
            raise PermissionError(13, "Permission denied", str(self))
        return stock(self, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", write_only)
    JsonlLog(path).append(written[0])
    monkeypatch.undo()
    assert _json(read_log(path)) == _json([*written, written[0]])


def test_a_log_removed_before_the_write_is_created_again(tmp_path, monkeypatch):
    import os

    from analyst_agent import logs

    path, written = _disk_log(tmp_path)
    stock, rotated = os.stat, []

    def moved(target, *args, **kwargs):  # the log is rotated away as the write starts
        if not rotated and os.fspath(target) == os.fspath(path):
            rotated.append(os.replace(path, tmp_path / "old.jsonl"))
        return stock(target, *args, **kwargs)

    monkeypatch.setattr(logs.os, "stat", moved)
    JsonlLog(path).append(written[0])
    monkeypatch.undo()
    assert _json(read_log(path)) == _json([written[0]])


def test_the_stub_engine_reports_no_paths_and_still_answers():
    # Path outcomes, the mean-path estate and the trace are optional (engine contract
    # 0.5.0): the stub reports none of them, its engine_run records say so, and the run
    # still answers.
    log = MemoryLog()
    engines = stub_engines()
    response = Analyst(build_deps(Settings(), engines=engines, log=log)).run(job_loss_at_58())
    assert response.status == "answered"
    simulations = [e.body for e in log.of("engine_run") if e.body["run_kind"] == "simulate"]
    assert simulations and all(b["paths"] is None and b["estate"] is None for b in simulations)
    market = MARKET_SETS[Settings().market_set]
    assert path_trace_of(engines.simulator, job_loss_at_58(), None, market) is None
