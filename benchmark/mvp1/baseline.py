"""The MVP1 baseline: run benchmark records through the harness and keep every log record.

Each record runs as the harness runs it: the Owl engines on market set ``loop-v0`` and
the interim weakness library, with the claims worded by the policy chosen:

- ``scripted``: the claims as code wrote them (the plain render). No model call.
- ``faulty``: an offline check of the log path, no model call. Record by record in turn,
  the wording is the plain render, the plain render with a weakness's status word
  flipped (a figure changed when the plan has no weakness), with a figure changed, with
  a banned word added, a declined request, or a call that fails. Each but the first
  sends the code-written reply.
- ``llm``: the chat model the settings name (``ANALYST_AGENT_*``), metered by the spend
  ledger and stopped at its cap (MVP1 step 7).

Every record of every run is appended to ``logs/mvp1/<name>.jsonl`` (``logs/`` is kept
out of git: the logs hold plans and the model's wording). Beside it, ``<name>.run.json``
lists each invocation: the command, the code's commit, and each record's outcome. A log
is never rewritten: running a name again needs ``--resume``, which skips the records the
log already answered (a record whose call failed is run again).

The run stops early, finishing the records already started, when the spend stop
refuses a call or when calls fail several records in a row (``--stop-after-failed``).

    OMP_NUM_THREADS=1 uv run --group owl python -m benchmark.mvp1.baseline NAME \\
        [--policy scripted|faulty|llm] [--draws 8] [--limit N] [--workers 3] [--resume]

Read a log with ``python -m benchmark.mvp1.baseline_report logs/mvp1/NAME.jsonl``.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import FIRST_COMPLETED, Future, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from datetime import UTC, datetime
from pathlib import Path

from . import records
from .convert import ConvertRefused, record_to_plan
from .packet_table import _engines, _flip
from .replay_table import MARKET_SET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
LOG_DIR = ROOT / "logs" / "mvp1"
POLICIES = ("scripted", "faulty", "llm")
# The faulty policy's wordings, taken record by record in turn.
FAULTS = ("plain", "status", "figure", "vocabulary", "declined", "call_failed")


# the offline policy ------------------------------------------------------------------


def _bump(text: str) -> str:
    """The text with its first percentage raised by 11.1 points, or an invented figure
    added when it has none: a figure no claim holds."""
    m = re.search(r"\d+(?:\.\d+)?%", text)
    if m is None:
        return text + " The optimized plan adds 11.1% to the estate."
    number = m.group(0)[:-1]
    places = len(number.partition(".")[2])
    return text[: m.start()] + f"{float(number) + 11.1:.{places}f}%" + text[m.end() :]


class FaultyPolicy:
    """Words the claims as code wrote them, with one fault (`FAULTS`). No model call."""

    model_id = "faulty-policy"

    def __init__(self, fault: str) -> None:
        if fault not in FAULTS:
            raise ValueError(f"unknown fault {fault!r}")
        self.fault = fault

    def word_claims(self, packet, render):
        from analyst_agent.agent.policy import Wording
        from analyst_agent.explain.render import plain_render

        text = plain_render(packet)
        if self.fault == "call_failed":
            raise ConnectionError("offline check: the call failed")
        if self.fault == "declined":
            return Wording(
                text="", declined=True, model=self.model_id, stop_reason="refusal", calls=1
            )
        if self.fault == "status":
            text = _flip(packet) or _bump(text)
        elif self.fault == "figure":
            text = _bump(text)
        elif self.fault == "vocabulary":
            text += " This plan is guaranteed to hold up."
        return Wording(text=text, model=self.model_id, stop_reason="end_turn", calls=1)


# one record ------------------------------------------------------------------------------


def _settings(policy: str):
    import dataclasses

    from analyst_agent.config import Settings

    base = Settings.from_env() if policy == "llm" else Settings()
    return dataclasses.replace(
        base,
        engines="owl",
        weaknesses="interim",
        market_set=MARKET_SET,
        policy="llm" if policy == "llm" else "scripted",
        log="memory",
    )


def _one(job: tuple[int, str, str]) -> dict:
    """Run one record into memory; return its outcome and its log records as JSON."""
    from analyst_agent import Analyst
    from analyst_agent.agent.policy import describe_error
    from analyst_agent.bootstrap import build_deps
    from analyst_agent.harness.run import SPEND_STOPS
    from analyst_agent.logs import MemoryLog

    index, rid, policy = job
    out: dict = {"record_id": rid, "index": index}
    started = time.monotonic()
    try:
        spec, _ = records.split_id(rid)
        plan = record_to_plan(records.record(rid), rid, spec=spec).plan
    except ConvertRefused as error:
        out |= {"status": "convert_refused", "note": str(error)}
        return out | {"seconds": round(time.monotonic() - started, 1), "records": []}
    except Exception as error:  # a record that cannot be read: say so, keep the run going
        out |= {"status": "error", "note": describe_error(error)}
        return out | {"seconds": round(time.monotonic() - started, 1), "records": []}
    log = MemoryLog()
    chosen = FaultyPolicy(FAULTS[index % len(FAULTS)]) if policy == "faulty" else None
    try:
        deps = build_deps(_settings(policy), engines=_engines(), policy=chosen, log=log)
        response = Analyst(deps).run(plan)
    except SPEND_STOPS as error:
        out |= {"status": "spend_stop", "note": describe_error(error)}
    except Exception as error:  # a bug or an engine failure: keep the run going, say so
        out |= {"status": "error", "note": describe_error(error)}
    else:
        out |= {"status": response.status, "note": response.reason_code}
        attempt = next((r.body for r in log.records if r.kind == "reply_attempt"), None)
        if attempt is not None:
            out |= {
                "sent": attempt["sent"],
                "because": attempt["code_written_because"],
                "strict": attempt["guard"]["strict"],
                "lenient": attempt["guard"]["lenient"],
                "cost_usd": attempt["cost_usd"],
            }
    out["seconds"] = round(time.monotonic() - started, 1)
    return out | {"records": [r.model_dump(mode="json") for r in log.records]}


# the run -----------------------------------------------------------------------------------


def _git() -> dict:
    def run(*cmd: str) -> str | None:
        try:
            done = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            return None
        return done.stdout.strip() if done.returncode == 0 else None

    status = run("git", "status", "--porcelain", "--untracked-files=no")
    return {
        "commit": run("git", "rev-parse", "HEAD"),
        "dirty": None if status is None else bool(status),
    }


def answered_ids(path: Path) -> set[str]:
    """The plans a log already holds a final output for, leaving out a request whose
    model call failed: its code-written reply stands in for a wording never made."""
    from analyst_agent.logs import read_log

    plan_of: dict[str, str] = {}
    finished: set[str] = set()
    call_failed: set[str] = set()
    for record in read_log(path):
        if record.kind == "request" and record.body.get("plan_id"):
            plan_of[record.request_id] = record.body["plan_id"]
        elif record.kind == "final_output":
            finished.add(record.request_id)
        elif (
            record.kind == "reply_attempt"
            and record.body.get("code_written_because") == "call_failed"
        ):
            call_failed.add(record.request_id)
    return {plan_of[r] for r in finished - call_failed if r in plan_of}


class _Here:
    """Runs each job as it is submitted, in this process."""

    def __enter__(self) -> _Here:
        return self

    def __exit__(self, *exc) -> None:
        return None

    def submit(self, fn, *args) -> Future:
        future: Future = Future()
        try:
            future.set_result(fn(*args))
        except Exception as error:
            future.set_exception(error)
        return future

    def shutdown(self, wait: bool = True, *, cancel_futures: bool = False) -> None:
        return None


def run(
    name: str,
    *,
    policy: str = "scripted",
    ids: list[str],
    workers: int = 1,
    out_dir: Path = LOG_DIR,
    resume: bool = False,
    stop_after_failed: int = 3,
    argv: list[str] | None = None,
) -> dict:
    """Run ``ids`` into ``out_dir/<name>.jsonl``; return this invocation's summary.

    The summary is added to ``<name>.run.json`` however the run ends, an interrupt
    included; each record's log records are appended as the record finishes. A record id
    given more than once runs once."""
    from analyst_agent.agent.policy import describe_error
    from analyst_agent.logs import JsonlLog, LogRecord

    if policy not in POLICIES:
        raise ValueError(f"unknown policy {policy!r}: use {', '.join(POLICIES)}")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
        raise ValueError(f"a run name is letters, digits, '.', '_' and '-': {name!r}")
    path = out_dir / f"{name}.jsonl"
    sidecar = out_dir / f"{name}.run.json"
    if path.exists() and not resume:
        raise FileExistsError(f"{path} exists: pass --resume to add to it, or pick a new name")
    ids = list(dict.fromkeys(ids))
    skipped = sorted(answered_ids(path) & set(ids)) if path.exists() else []
    todo = [(index, rid) for index, rid in enumerate(ids) if rid not in set(skipped)]
    log = JsonlLog(path)
    summary: dict = {
        "started_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "argv": argv if argv is not None else sys.argv[1:],
        "policy": policy,
        "workers": workers,
        **_git(),
        "planned": len(ids),
        "skipped_answered": len(skipped),
        "stopped": None,
        "results": [],
    }
    started = time.monotonic()
    failed_in_a_row = 0
    jobs = iter((index, rid, policy) for index, rid in todo)

    def failed(job: tuple, error: BaseException) -> dict:
        index, rid, _ = job
        note = describe_error(error)
        return {"record_id": rid, "index": index, "status": "error", "note": note, "records": []}

    try:
        # One worker runs the records here, one at a time; more run them in processes.
        with ProcessPoolExecutor(workers) if workers > 1 else _Here() as pool:
            running: dict[Future, tuple] = {}

            def fill() -> None:
                while summary["stopped"] is None and len(running) < max(1, workers):
                    job = next(jobs, None)
                    if job is None:
                        return
                    try:
                        running[pool.submit(_one, job)] = job
                    except BrokenProcessPool as error:  # a worker died: this job never ran
                        summary["stopped"] = "a worker process died: " + describe_error(error)

            try:
                fill()
                while running:
                    done, _ = wait(running, return_when=FIRST_COMPLETED)
                    for future in done:
                        job = running.pop(future)
                        try:
                            result = future.result()
                        except BrokenProcessPool as error:
                            result = failed(job, error)
                            summary["stopped"] = "a worker process died: " + result["note"]
                        except Exception as error:
                            result = failed(job, error)
                        for record in result.pop("records"):
                            log.append(LogRecord.model_validate(record))
                        summary["results"].append(result)
                        print(_line(result), flush=True)
                        if result["status"] == "spend_stop":
                            summary["stopped"] = "the spend stop refused a call: " + result["note"]
                        failed_in_a_row = (
                            failed_in_a_row + 1 if result.get("because") == "call_failed" else 0
                        )
                        if stop_after_failed and failed_in_a_row >= stop_after_failed:
                            summary["stopped"] = (
                                f"calls failed on {failed_in_a_row} records in a row"
                            )
                    fill()
            except BaseException as error:
                summary["stopped"] = (
                    "interrupted"
                    if isinstance(error, KeyboardInterrupt)
                    else "the run failed: " + describe_error(error)
                )
                pool.shutdown(wait=False, cancel_futures=True)
                raise
    finally:
        summary["finished_at"] = datetime.now(UTC).isoformat(timespec="seconds")
        summary["seconds"] = round(time.monotonic() - started, 1)
        summary["run"] = len(summary["results"])
        summary["not_run"] = len(todo) - summary["run"]
        ending = sys.exc_info()[1]  # what the run is ending with, if it is raising
        try:
            add_to_history(sidecar, summary)
        except Exception as error:
            if ending is None:
                raise
            # Say so, and let what stopped the run be what is raised.
            print(f"{sidecar} was not written: {describe_error(error)}", file=sys.stderr)
    return summary


def add_to_history(sidecar: Path, summary: dict) -> None:
    """Add an invocation's summary to the run's history. A history that cannot be read
    is kept beside it, renamed, and a new one started; the new one is written whole or
    not at all."""
    history: list = []
    if sidecar.exists():
        try:
            history = json.loads(sidecar.read_bytes())
            if not isinstance(history, list):
                raise ValueError("not a list of invocations")
        except ValueError as error:
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
            kept = sidecar.with_name(f"{sidecar.name}.unreadable-{stamp}")
            sidecar.replace(kept)
            print(f"{sidecar} could not be read ({error}): kept as {kept.name}", file=sys.stderr)
            history = []
    part = sidecar.with_name(sidecar.name + ".part")
    part.write_text(json.dumps([*history, summary], indent=1) + "\n")
    os.replace(part, sidecar)


def _line(result: dict) -> str:
    sent = result.get("sent")
    how = f"{sent}" + (f" ({result['because']})" if result.get("because") else "") if sent else ""
    cost = result.get("cost_usd")
    money = f" ${cost:.4f}" if isinstance(cost, (int, float)) else ""
    note = f" {result['note']}" if result.get("note") and result["status"] != "answered" else ""
    seconds = result.get("seconds")
    took = f" {seconds}s" if seconds is not None else ""
    return f"{result['record_id']:10} {result['status']:18} {how}{money}{note}{took}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("name", help="the run's name: logs/mvp1/<name>.jsonl")
    parser.add_argument("--policy", choices=POLICIES, default="scripted")
    parser.add_argument("--draws", type=int, default=8, help="records per spec (8 gives 144)")
    parser.add_argument("--limit", type=int, help="run only the first N records")
    parser.add_argument("--records", help="comma-separated record ids, instead of --draws")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--resume", action="store_true", help="add to an existing log")
    parser.add_argument("--stop-after-failed", type=int, default=3)
    parser.add_argument("--out", type=Path, default=LOG_DIR, help="the log folder")
    args = parser.parse_args(argv)
    ids = args.records.split(",") if args.records else records.record_ids(args.draws)
    if args.limit is not None:
        ids = ids[: args.limit]
    if args.policy == "llm":
        from analyst_agent.cli import _spend_line
        from analyst_agent.config import Settings

        print("spend before the run:", _spend_line(Settings.from_env()), flush=True)
    summary = run(
        args.name,
        policy=args.policy,
        ids=ids,
        workers=args.workers,
        out_dir=args.out,
        resume=args.resume,
        stop_after_failed=args.stop_after_failed,
        argv=sys.argv[1:] if argv is None else argv,
    )
    print(
        f"\n{summary['run']} run, {summary['skipped_answered']} already answered, "
        f"{summary['not_run']} not run, in {summary['seconds']}s; log {args.out / args.name}.jsonl"
    )
    if summary["stopped"]:
        print(f"stopped: {summary['stopped']}")
        return 2
    return 1 if any(r["status"] == "error" for r in summary["results"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
