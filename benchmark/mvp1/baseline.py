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
lists each invocation: the command, the code's commit, each record's outcome and, for
the llm policy, the model's settings and what the run spent. A log is never rewritten:
running a name again needs ``--resume``, which skips the records the log already
answered (a record whose call failed is run again) and refuses a log another policy or
model wrote.

With the llm policy the spend ledger is ``llm-spend.jsonl`` in the log folder unless
``ANALYST_AGENT_SPEND_LEDGER`` names another, so the ledger is kept with the logs it
paid for. Before anything is sent the run checks the log (see ``--resume``; a log
written through another endpoint is refused too), that the model has a price and a key
a request header can carry, and counts into the ledger any spend the folder's logs
record that it does not hold (a ledger lost or new), so the cap still counts it. The
cap is per ledger file and holds only while the ledger or the folder's logs are kept:
``logs/`` is not in git, so a fresh clone or a new cloud session starts at nothing
spent. The Anthropic Console's spend limit is the backstop.

The run stops early, finishing the records already started, when the spend stop
refuses a call or when calls fail several records in a row (``--stop-after-failed``).
An interrupt (Ctrl-C, or SIGTERM or SIGHUP, as a tool's timeout or stop or a closed
terminal sends; a SIGHUP ignored from the start, as under nohup, stays ignored) stops it
too: the history is written, then the records already running are waited for, up to a
minute, and each is kept as it finishes (one not yet at its model call still makes it,
and is kept, so it is not paid for again later). With worker processes an interrupt is
counted and acted on between records, so none is cut while it is kept. A run holds
``<name>.lock`` in the log folder: a second invocation of the name is refused while one
runs. The history is written when the run starts, naming the endpoint, and in place of
that entry as it stops. With the llm policy the records run in worker processes (one,
with ``--workers 1``), each in a process group of its own, ignoring Ctrl-C and dying
with the runner, so Ctrl-C or a signal sent to the runner's process group stops only
the runner. A worker that dies (or is sent SIGTERM, as a tree kill does) stops the run:
the pool stops the others, and their records are listed as failed. Records still running
after the wait or after a second interrupt are listed as abandoned (one that comes before
the runner has acted on the first, which it looks for every quarter second, counts with
it: so a closed terminal's two SIGHUPs, a fraction of a millisecond apart, almost always
count as one). An interrupt after another stop (the spend stop, say) keeps that stop's reason in
the history and its exit status. A runner killed
outright (SIGKILL) leaves the history as it last wrote it: the entry written as it
started, or the wait's entry with the records still running under ``waiting_for``.
Calls cut in any of these ways may still be billed: the ledger counts each at its worst
case, and ``--resume`` runs those records again. ``--spread`` takes one record of every
spec before a second of any, alternating specs, so a small ``--limit`` samples every
family of specs.

    OMP_NUM_THREADS=1 uv run --group owl python -m benchmark.mvp1.baseline NAME \\
        [--policy scripted|faulty|llm] [--draws 8] [--spread] [--limit N] [--workers 3] \\
        [--resume]

Read a log with ``python -m benchmark.mvp1.baseline_report logs/mvp1/NAME.jsonl``.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import threading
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
# The llm policy's spend ledger, in the log folder, unless ANALYST_AGENT_SPEND_LEDGER is set.
LEDGER_NAME = "llm-spend.jsonl"
# How long an interrupted run waits for the records already running.
GRACE_S = 60.0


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


def _model_of(policy: str) -> str:
    """The model a policy's records name in their manifest."""
    if policy == "llm":
        return _settings("llm").model
    if policy == "faulty":
        return FaultyPolicy.model_id
    from analyst_agent.agent import ScriptedPolicy

    return ScriptedPolicy.model_id


def models_in(path: Path) -> set[str]:
    """The models whose replies a log holds (by its final outputs' manifests)."""
    from analyst_agent.logs import read_log

    return {r.manifest.model for r in read_log(path) if r.kind == "final_output"}


def _llm_settings() -> dict:
    """What the llm policy sends with, for the run's history: the effort and reply
    ceiling change the wording and the cost, and the endpoint says where it went (its
    scheme, host and port only)."""
    from urllib.parse import urlsplit

    settings = _settings("llm")
    out: dict = {
        "provider": settings.llm_provider,
        "model": settings.model,
        "effort": settings.effort,
        "max_tokens": settings.max_tokens,
        "timeout_s": settings.llm_timeout_s,
        "spend_cap_usd": settings.spend_cap_usd,
        "spend_ledger": str(Path(os.path.expanduser(settings.spend_ledger_path)).resolve()),
    }
    if settings.llm_provider == "anthropic":
        from analyst_agent.agent.llm import anthropic_chat_model

        url = anthropic_chat_model(settings, max_retries=0).anthropic_api_url
        parts = urlsplit(url or "https://api.anthropic.com")
        host = parts.hostname or ""
        try:
            port = f":{parts.port}" if parts.port else ""
        except ValueError:  # not a number: the client will refuse it; say none
            port = ""
        out["endpoint"] = f"{parts.scheme}://{f'[{host}]' if ':' in host else host}{port}"
    return out


def _ledger():
    """The llm policy's spend ledger, or None when the spend stop is off."""
    from analyst_agent.agent.llm import is_metered
    from analyst_agent.agent.spend import SpendLedger

    settings = _settings("llm")
    return SpendLedger.from_settings(settings) if is_metered(settings) else None


def spend_summary(entries: list[dict]) -> dict:
    """What a run's ledger entries settled, by how each was priced: metered from the
    usage the API reported; charged its worst case (a failed attempt that may have been
    billed, or a reply whose cost was not known); refused by the API or never sent (not
    billed); and spend counted in from earlier logs, which is not in the run's total.
    Reservations never settled count at their worst case."""
    kinds = {"metered": [], "worst_case": [], "refused": [], "from_logs": []}
    settled = {e["id"] for e in entries if e["kind"] == "settle"}
    for entry in entries:
        if entry["kind"] == "reserve":
            if entry["id"] not in settled:
                kinds["worst_case"].append(entry["usd"])
            continue
        basis = str(entry.get("basis", ""))
        kind = (
            "metered"
            if basis == "usage"
            else "refused"
            if basis.startswith(("refused", "never sent"))
            else "from_logs"
            if basis.startswith("spend recorded")
            else "worst_case"
        )
        kinds[kind].append(entry["usd"])
    out = {k: {"attempts": len(v), "usd": round(sum(v), 6)} for k, v in kinds.items()}
    this_run = (v for k, v in kinds.items() if k != "from_logs")
    return out | {"usd": round(sum(sum(v) for v in this_run), 6)}


def logged_spend(folder: Path) -> float:
    """What the logs in a folder record the model calls cost (their reply attempts)."""
    total = 0.0
    for path in sorted(folder.glob("*.jsonl")):
        with open(path, "rb") as handle:
            for line in handle:
                if b'"reply_attempt"' not in line:
                    continue
                try:
                    record = json.loads(line)
                except ValueError:
                    continue
                cost = (record.get("body") or {}).get("cost_usd")
                if record.get("kind") == "reply_attempt" and isinstance(cost, (int, float)):
                    total += float(cost)
    return total


def spread(ids: list[str]) -> list[str]:
    """One record of every spec before a second of any; within each round, every other
    spec first, so the first few span the families of specs."""
    by_spec: dict[str, list[str]] = {}
    for rid in ids:
        try:
            spec = records.split_id(rid)[0]
        except KeyError:  # not a record id: it runs (and is refused) on its own
            spec = rid
        by_spec.setdefault(spec, []).append(rid)
    specs = list(by_spec)
    order = specs[0::2] + specs[1::2]
    rows = max((len(group) for group in by_spec.values()), default=0)
    return [by_spec[s][k] for k in range(rows) for s in order if k < len(by_spec[s])]


def _quiet() -> None:
    """A worker process leaves stopping to the runner. It runs in a process group of its
    own and ignores SIGINT, so Ctrl-C or a signal sent to the runner's process group does
    not cut a model call that may be paid for. It keeps none of the runner's handlers it
    was forked with: SIGTERM, which the pool sends the others when a worker died, ends
    it (were it an interrupt, the worker would go back for work the pool never sends,
    and the runner would wait for it for ever). A SIGHUP ignored from the start stays
    ignored. On Linux it also dies with the runner, so no call goes on unseen."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    for number in _STOPS[1:]:
        # SIGTERM must end it; a SIGHUP ignored from the start (nohup) stays ignored.
        if number == signal.SIGTERM or signal.getsignal(number) is not signal.SIG_IGN:
            signal.signal(number, signal.SIG_DFL)
    try:
        os.setpgid(0, 0)
    except OSError:  # cannot leave the group: Ctrl-C is still ignored
        pass
    try:
        import ctypes

        ctypes.CDLL(None, use_errno=True).prctl(1, signal.SIGKILL)  # PR_SET_PDEATHSIG
    except (OSError, AttributeError):  # not Linux: the runner stops its workers itself
        pass


def _stop_workers(pool) -> None:
    """Kill a pool's worker processes; a model call they were making is cut, and its
    reservation keeps counting at its worst case. Before ``shutdown``, which forgets
    them."""
    for process in list((getattr(pool, "_processes", None) or {}).values()):
        try:
            process.kill()
        except (OSError, ValueError):  # gone already
            pass


# The signals that interrupt a run: Ctrl-C, and the SIGTERM or SIGHUP `main` makes one.
_STOPS = tuple(
    getattr(signal, name) for name in ("SIGINT", "SIGTERM", "SIGHUP") if hasattr(signal, name)
)
# How often a run with worker processes looks at the interrupts it counted.
_TICK = 0.25


class _Stops:
    """While records run in worker processes, an interrupt (Ctrl-C, or the SIGTERM or
    SIGHUP `main` makes one: a signal whose handler is `default_int_handler`) is counted
    here, not raised, and the run looks at the count between records, every `_TICK`. So
    no record is cut while it is kept, no clean-up is cut short, and a second interrupt is
    seen as such, unless it came before the run looked at the first: then the two count
    as one, as a closed terminal's two SIGHUPs, sent together, must (one stop, the records
    running kept). Only in the main thread, where Python runs signal handlers. ``restore`` puts the
    handlers back; once it has begun, a handler not yet put back interrupts as its own
    did."""

    def __init__(self) -> None:
        self.count = 0
        self.saved: dict = {}
        self.ending = False

    def install(self) -> None:
        if threading.current_thread() is not threading.main_thread():
            return
        for number in _STOPS:
            if signal.getsignal(number) is signal.default_int_handler:
                self.saved[number] = signal.signal(number, self._note)

    def _note(self, number, frame) -> None:
        if self.ending:
            raise KeyboardInterrupt
        self.count += 1

    def restore(self) -> None:
        self.ending = True
        for number, handler in self.saved.items():
            signal.signal(number, handler)


def _say(text: str, *, err: bool = False) -> None:
    """A progress line. One that cannot be printed (a pipe whose reader left) does not
    stop the run: the log and the history say the same. Output to a closed pipe then
    goes nowhere, so the flush at exit does not fail either."""
    stream = sys.stderr if err else sys.stdout
    try:
        print(text, file=stream, flush=True)
    except (OSError, ValueError):
        try:
            null = os.open(os.devnull, os.O_WRONLY)
            os.dup2(null, stream.fileno())
            os.close(null)
        except (OSError, ValueError, AttributeError):
            pass


def _claim(out_dir: Path, name: str) -> int:
    """Hold ``out_dir/<name>.lock`` for the run, so a second invocation of the name is
    refused while one runs (it would pay for the same records again). The lock goes with
    the process, however it ends. Returns the descriptor to close."""
    import fcntl

    out_dir.mkdir(parents=True, exist_ok=True)
    lock = out_dir / f"{name}.lock"
    fd = os.open(lock, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        raise RuntimeError(
            f"another invocation of {name} is running (it holds {lock}): wait for it to end"
        ) from None
    return fd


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


def _history(sidecar: Path) -> list[dict]:
    """A run's history so far: empty when there is none, or it cannot be read."""
    try:
        history = json.loads(sidecar.read_bytes())
    except (OSError, ValueError):
        return []
    return [e for e in history if isinstance(e, dict)] if isinstance(history, list) else []


def check_log(out_dir: Path, name: str, policy: str, resume: bool) -> Path:
    """The log a run adds to, ``out_dir/<name>.jsonl``. Raises when the policy or name
    is not known, when the log is there without ``resume``, and when a resume would
    skip replies another model wrote, or that this model sent through another endpoint
    or through one its history does not name (a stand-in's replies would count as
    answered)."""
    if policy not in POLICIES:
        raise ValueError(f"unknown policy {policy!r}: use {', '.join(POLICIES)}")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
        raise ValueError(f"a run name is letters, digits, '.', '_' and '-': {name!r}")
    path = out_dir / f"{name}.jsonl"
    if not path.exists():
        return path
    if not resume:
        raise FileExistsError(f"{path} exists: pass --resume to add to it, or pick a new name")
    # A resume skips what the log answered: it must have been answered by this model.
    model = _model_of(policy)
    replied = models_in(path)
    other = replied - {model}
    if other:
        raise ValueError(
            f"{path.name} holds replies from {', '.join(sorted(other))}, and this run's "
            f"{policy} policy words with {model}: resume it as it was run, or pick a new name"
        )
    if policy == "llm":
        endpoint = _llm_settings().get("endpoint")
        sidecar = _sidecar(path)
        runs = [e for e in _history(sidecar) if e.get("policy") == "llm"]
        sent_to = {(e.get("llm") or {}).get("endpoint") for e in runs}
        # Every invocation names its endpoint as it starts. With none named (a history
        # lost, cut short or kept aside unreadable, or written before endpoints were),
        # where the replies were sent is not known.
        aside = any(sidecar.parent.glob(sidecar.name + ".unreadable-*"))
        unknown = not runs or None in sent_to or aside
        if endpoint is not None and replied and unknown:
            raise ValueError(
                f"{path.name} holds replies its history does not say where they were sent "
                f"(see {sidecar.name}), and this run sends to {endpoint}: pick a new name"
            )
        other = sent_to - {None, endpoint}
        if other:
            raise ValueError(
                f"{path.name} holds replies sent to {', '.join(sorted(other))}, and this run "
                f"sends to {endpoint}: resume it as it was run, or pick a new name"
            )
    return path


def _sidecar(path: Path) -> Path:
    return path.with_suffix(".run.json")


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
    grace_s: float = GRACE_S,
    counted_in: float = 0.0,
) -> dict:
    """Run ``ids`` into ``out_dir/<name>.jsonl``; return this invocation's summary.

    The run holds ``out_dir/<name>.lock``, so a second invocation of the name is refused
    while it runs. The summary is added to ``<name>.run.json`` before the first record
    (naming, for the llm policy, the endpoint: a resume checks it), and put in place of
    that entry however the run ends. Each record's log records are appended as the
    record finishes. An exception a record raises in its worker, of whatever kind, is
    that record's failure. An exception raised before the first entry is written says
    in a note that nothing was run.

    An interrupt ends the run with ``stopped`` "interrupted" (or, after another stop,
    that stop's reason followed by "; then interrupted") and returns: the history is
    written first, then the records already running are kept as each finishes, for up
    to ``grace_s``, with the history written again after each. A second interrupt stops
    the wait (with worker processes, one that came before the run acted on the first
    counts with it). A record that cannot be kept in the wait fails the run, and ``stopped``
    says so. Records still running then are stopped and listed as ``abandoned``: their
    calls may still be billed, and the ledger counts each at its worst case. With worker
    processes, interrupts are counted (`_Stops`) and acted on between records; run here,
    one at a time, a record is interrupted at once (KeyboardInterrupt).

    With the llm policy even one worker runs the records in a worker process, out of the
    way of Ctrl-C and of a signal to this process's group (`_quiet`). ``counted_in`` is
    the spend from earlier logs counted into the ledger before the run. A record id
    given more than once runs once."""
    from analyst_agent.logs import JsonlLog

    # One worker runs the records here, one at a time; more run them in processes, as
    # does even one for the llm policy, so its calls are not cut by an interrupt.
    pooled = workers > 1 or policy == "llm"
    stops = _Stops()
    lock: int | None = None
    try:
        if pooled:
            stops.install()
        try:
            path = check_log(out_dir, name, policy, resume)
            lock = _claim(out_dir, name)
            sidecar = _sidecar(path)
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
            ledger, ledger_from = None, 0
            if policy == "llm":
                summary["llm"] = _llm_settings()
                ledger = _ledger()
                ledger_from = len(ledger.entries()) if ledger is not None else 0
            # Named before anything is sent, so a runner killed outright still leaves a
            # history that says where its replies went.
            add_to_history(
                sidecar, summary | {"stopped": "still running, or killed before it wrote more"}
            )
        except Exception as error:
            error.add_note("not started: nothing was run or sent")
            raise
        return _records(
            summary,
            todo=todo,
            policy=policy,
            workers=workers,
            pooled=pooled,
            stops=stops,
            log=log,
            sidecar=sidecar,
            ledger=ledger,
            ledger_from=ledger_from,
            stop_after_failed=stop_after_failed,
            grace_s=grace_s,
            counted_in=counted_in,
        )
    finally:
        stops.restore()
        if lock is not None:
            os.close(lock)


def _records(
    summary: dict,
    *,
    todo: list,
    policy: str,
    workers: int,
    pooled: bool,
    stops: _Stops,
    log,
    sidecar: Path,
    ledger,
    ledger_from: int,
    stop_after_failed: int,
    grace_s: float,
    counted_in: float,
) -> dict:
    """`run`'s records, once its history entry is written."""
    from analyst_agent.agent.policy import describe_error
    from analyst_agent.logs import LogRecord

    started = time.monotonic()
    failed_in_a_row = 0
    jobs = iter((index, rid, policy) for index, rid in todo)

    def failed(job: tuple, error: BaseException) -> dict:
        index, rid, _ = job
        note = describe_error(error)
        return {"record_id": rid, "index": index, "status": "error", "note": note, "records": []}

    def keep(result: dict) -> None:
        for record in result.pop("records"):
            log.append(LogRecord.model_validate(record))
        summary["results"].append(result)
        _say(_line(result))

    def take(job: tuple, future: Future) -> tuple[dict, BaseException | None]:
        """Keep a finished record: its result, or what it raised as its failure (from a
        worker, even a KeyboardInterrupt is the record's, not this run's). One that cannot
        be kept (a log it cannot write) is listed as unkept: its call may be paid for,
        and --resume runs it again."""
        error = future.exception()
        result = failed(job, error) if error is not None else future.result()
        try:
            keep(result)
        except BaseException:
            summary.setdefault("unkept", []).append(job[1])
            raise
        return result, error

    def close() -> None:
        """Fill in the summary's totals and put it in the history, in place of this
        invocation's entry."""
        summary["finished_at"] = datetime.now(UTC).isoformat(timespec="seconds")
        summary["seconds"] = round(time.monotonic() - started, 1)
        summary["run"] = len(summary["results"])
        summary["not_run"] = len(todo) - summary["run"] - len(summary.get("unkept", []))
        if ledger is not None:
            try:
                spend = spend_summary(ledger.entries()[ledger_from:])
            except Exception as error:  # a ledger it cannot read: say so, keep the history
                spend = {"error": describe_error(error)}
            else:
                if counted_in:
                    spend["from_logs"]["attempts"] += 1
                    spend["from_logs"]["usd"] = round(spend["from_logs"]["usd"] + counted_in, 6)
            summary["spend"] = spend
        add_to_history(sidecar, summary, replace_last=True)

    def save() -> None:
        """`close`, saying so when the history cannot be written: the run is stopping."""
        try:
            close()
        except Exception as error:
            _say(f"{sidecar} was not written: {describe_error(error)}", err=True)

    def finish(running: dict[Future, tuple]) -> None:
        """Write the history, so a kill while waiting leaves one; then keep each record
        already running as it finishes, for up to ``grace_s`` in all, writing the history
        again after each. A second interrupt stops the wait; one counted before this
        began counts with the first. What is still running then is listed as
        abandoned."""
        seen = stops.count
        try:
            summary["waiting_for"] = sorted(job[1] for job in running.values())
            save()
            _say(
                f"\nstopping: waiting up to {grace_s:.0f}s for the {len(running)} records "
                "already running to finish and be kept (one not yet at its model call still "
                "makes it); interrupt again to stop now",
                err=True,
            )
            deadline = time.monotonic() + grace_s
            while running:
                left = deadline - time.monotonic()
                again = stops.count > seen
                pause = 0.0 if again or left <= 0 else min(left, _TICK) if pooled else left
                done, _ = wait(running, timeout=pause, return_when=FIRST_COMPLETED)
                for future in done:
                    take(running.pop(future), future)
                if done:
                    summary["waiting_for"] = sorted(job[1] for job in running.values())
                    save()
                if again:
                    _say("stopped waiting", err=True)
                    break
                if left <= 0 and not done:
                    break
        except KeyboardInterrupt:  # interrupted again, with the records run here
            _say("stopped waiting", err=True)
        finally:
            summary.pop("waiting_for", None)
            if running:
                summary["abandoned"] = sorted(job[1] for job in running.values())
                _say(
                    f"stopped {len(running)} records mid-call ({', '.join(summary['abandoned'])}): "
                    "their calls may still be billed, the ledger counts each at its worst case, "
                    "and --resume runs them again",
                    err=True,
                )

    interrupted = False
    ending: BaseException | None = None  # what the run ends with, if it raises
    try:
        pool = ProcessPoolExecutor(max(1, workers), initializer=_quiet) if pooled else _Here()
        with pool:
            running: dict[Future, tuple] = {}

            def fill() -> None:
                while summary["stopped"] is None and len(running) < max(1, workers):
                    if stops.count:  # an interrupt before this record was sent off
                        raise KeyboardInterrupt
                    job = next(jobs, None)
                    if job is None:
                        return
                    try:
                        running[pool.submit(_one, job)] = job
                    except BrokenProcessPool as error:  # a worker died: this job never ran
                        summary["stopped"] = "a worker process died: " + describe_error(error)
                        _stop_workers(pool)

            try:
                fill()
                while running:
                    pause = _TICK if pooled else None
                    done, _ = wait(running, timeout=pause, return_when=FIRST_COMPLETED)
                    broken = False
                    for future in done:
                        result, error = take(running.pop(future), future)
                        if isinstance(error, BrokenProcessPool):
                            broken = True
                            summary["stopped"] = "a worker process died: " + result["note"]
                        if result["status"] == "spend_stop":
                            summary["stopped"] = "the spend stop refused a call: " + result["note"]
                        failed_in_a_row = (
                            failed_in_a_row + 1 if result.get("because") == "call_failed" else 0
                        )
                        if stop_after_failed and failed_in_a_row >= stop_after_failed:
                            summary["stopped"] = (
                                f"calls failed on {failed_in_a_row} records in a row"
                            )
                    if broken:  # the pool stops the others; make sure, so none is waited on
                        _stop_workers(pool)
                    if stops.count:
                        raise KeyboardInterrupt
                    fill()
            except KeyboardInterrupt:
                interrupted = True
                # An earlier stop (the spend stop, calls failing) stays the reason.
                earlier = summary["stopped"]
                summary["stopped"] = f"{earlier}; then interrupted" if earlier else "interrupted"
                try:
                    if running:
                        try:
                            finish(running)
                        except Exception as error:  # a record it could not keep
                            summary["stopped"] += ", then the run failed: " + describe_error(error)
                            raise
                finally:  # interrupted again or not, nothing goes on running
                    _stop_workers(pool)  # idle, or past the wait
                    pool.shutdown(wait=False, cancel_futures=True)
            except BaseException as error:
                # A run that fails (a log it cannot write) stops what is running: those
                # calls may be billed and are not kept, so they are listed as abandoned.
                summary["stopped"] = "the run failed: " + describe_error(error)
                if running:
                    summary["abandoned"] = sorted(job[1] for job in running.values())
                _stop_workers(pool)
                pool.shutdown(wait=False, cancel_futures=True)
                raise
    except BaseException as caught:  # not sys.exc_info(): it holds a caller's exception too
        ending = caught
        raise
    finally:
        if ending is not None and summary["stopped"] is None:  # e.g. the pool did not start
            summary["stopped"] = (
                "interrupted"
                if isinstance(ending, KeyboardInterrupt)
                else "the run failed: " + describe_error(ending)
            )
        try:
            close()
        except Exception as error:
            if ending is None and not interrupted:
                raise
            # Say so, and let what stopped the run be what ends it.
            _say(f"{sidecar} was not written: {describe_error(error)}", err=True)
    return summary


def add_to_history(sidecar: Path, summary: dict, *, replace_last: bool = False) -> None:
    """Add an invocation's summary to the run's history, or put it in place of the last
    one (the same invocation, written before). A history that cannot be read is kept
    beside it, renamed, and a new one started; the new one is written whole or not at
    all."""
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
            _say(f"{sidecar} could not be read ({error}): kept as {kept.name}", err=True)
            history = []
    if replace_last and history:
        history = history[:-1]
    part = sidecar.with_name(f"{sidecar.name}.{os.getpid()}.part")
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


def _before_llm(out_dir: Path) -> tuple[str | None, float]:
    """Ready the llm policy: why it cannot start (or None), and the USD counted into the
    ledger. The ledger defaults to the log folder; the model must have a price and a
    key; spend the folder's logs record that the ledger does not hold is counted in (a
    catch-up that is sound for a ledger one log folder uses). Nothing is sent."""
    from analyst_agent.agent.llm import LLMPolicy
    from analyst_agent.agent.policy import describe_error
    from analyst_agent.cli import _spend_line

    if not (os.environ.get("ANALYST_AGENT_SPEND_LEDGER") or "").strip():
        os.environ["ANALYST_AGENT_SPEND_LEDGER"] = str((out_dir / LEDGER_NAME).resolve())
    settings = _settings("llm")
    added = 0.0
    try:
        LLMPolicy(settings=settings)  # refuses a model with no price, or no usable key
        ledger = _ledger()
        if ledger is not None and out_dir.is_dir():
            added = ledger.catch_up(logged_spend(out_dir), logs=str(out_dir.resolve()))
            if added:
                _say(
                    f"the ledger lacked ${added:,.4f} that the logs in {out_dir} record: "
                    "counted now"
                )
    except Exception as error:
        return describe_error(error), added
    _say(f"spend before the run: {_spend_line(settings)}")
    return None, added


def _spend_lines(spend: dict) -> str:
    """This run's spend, by how each attempt was priced."""
    if "error" in spend:
        return f"this run's spend could not be read: {spend['error']}"
    parts = [
        ("metered from the usage the API reported", spend["metered"]),
        ("charged at their worst case (failed, or cost unknown)", spend["worst_case"]),
        ("refused by the API or never sent, not billed", spend["refused"]),
        ("counted in from earlier logs (not in this run's total)", spend["from_logs"]),
    ]
    lines = [f"this run's spend: ${spend['usd']:,.4f}"]
    lines += [
        f"  {part['attempts']:4} attempts ${part['usd']:,.4f} {label}"
        for label, part in parts
        if part["attempts"]
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("name", help="the run's name: logs/mvp1/<name>.jsonl")
    parser.add_argument("--policy", choices=POLICIES, default="scripted")
    parser.add_argument("--draws", type=int, default=8, help="records per spec (8 gives 144)")
    parser.add_argument("--spread", action="store_true", help="one record per spec first")
    parser.add_argument("--limit", type=int, help="run only the first N records")
    parser.add_argument("--records", help="comma-separated record ids, instead of --draws")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--resume", action="store_true", help="add to an existing log")
    parser.add_argument("--stop-after-failed", type=int, default=3)
    parser.add_argument("--out", type=Path, default=LOG_DIR, help="the log folder")
    args = parser.parse_args(argv)
    ids = args.records.split(",") if args.records else records.record_ids(args.draws)
    if args.spread:
        ids = spread(ids)
    if args.limit is not None:
        ids = ids[: args.limit]
    from analyst_agent.agent.policy import describe_error

    try:
        check_log(args.out, args.name, args.policy, args.resume)
    except Exception as error:  # a log this run must not add to: nothing is touched
        _say(f"not started: {describe_error(error)}", err=True)
        return 2
    counted_in = 0.0
    if args.policy == "llm":
        stop, counted_in = _before_llm(args.out)
        if stop is not None:
            _say(f"not started: {stop}", err=True)
            return 2
    # A tool's timeout or stop sends SIGTERM, and a closed terminal SIGHUP: stop as an
    # interrupt does, so the history is written and the records already running are kept.
    # One ignored from the start (nohup) stays ignored.
    before = {
        number: signal.signal(number, signal.default_int_handler)
        for number in _STOPS[1:]
        if signal.getsignal(number) is signal.SIG_DFL
    }
    history = args.out / f"{args.name}.run.json"
    try:
        summary = run(
            args.name,
            policy=args.policy,
            ids=ids,
            workers=args.workers,
            out_dir=args.out,
            resume=args.resume,
            stop_after_failed=args.stop_after_failed,
            argv=sys.argv[1:] if argv is None else argv,
            counted_in=counted_in,
        )
    except KeyboardInterrupt:  # interrupted where the run could not take it
        _say(f"\ninterrupted: see {history}", err=True)
        return 130
    except Exception as error:
        if any("not started" in note for note in getattr(error, "__notes__", ())):
            _say(f"not started: {describe_error(error)}", err=True)
        else:
            _say(f"stopped: the run failed: {describe_error(error)} (see {history})", err=True)
        return 2
    finally:
        for number, handler in before.items():
            signal.signal(number, handler)
    _say(
        f"\n{summary['run']} run, {summary['skipped_answered']} already answered, "
        f"{summary['not_run']} not run, in {summary['seconds']}s; log {args.out / args.name}.jsonl"
    )
    if "spend" in summary:
        _say(_spend_lines(summary["spend"]))
    if summary["stopped"]:
        _say(f"stopped: {summary['stopped']}")
        return 130 if summary["stopped"] == "interrupted" else 2
    return 1 if any(r["status"] == "error" for r in summary["results"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
