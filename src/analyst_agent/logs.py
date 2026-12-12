"""The log: append-only records shared by the benchmark harness and production.

Every record carries the version manifest, so a logged run can be rebuilt and re-run,
and the scoring code reads these records and nothing else. The scaffold writes the
kinds marked below and names the rest so nothing has to be renamed later.
"""

import json
import os
import stat
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import Field

from .contracts import Frozen, Manifest

RecordKind = Literal[
    "request",  # entry point                (written)
    "input_snapshot",  # evaluate            (written)
    "engine_run",  # optimize and simulate    (written)
    "weakness_evaluation",  # evaluate and compare (written)
    "comparison",  # compare                  (written)
    "render",  # agent: model, tokens, time   (written)
    "guard_decision",  # output guard         (written)
    "reply_attempt",  # guard: each wording in full (written)
    "final_output",  # respond                (written)
    "counterfactual_run",  # counterfactual RunStore (written)
    "held_out_evaluation",  # evaluation, hidden from the agent
    "evaluation_record",  # offline scoring
    "expert_review",  # expert panel
]


class LogRecord(Frozen):
    kind: RecordKind
    request_id: str
    manifest: Manifest
    at: str
    body: dict[str, Any] = Field(default_factory=dict)


class LogSink(Protocol):
    def write(self, kind: RecordKind, request_id: str, manifest: Manifest, **body: Any) -> None: ...


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class MemoryLog:
    """Keeps records in a list. Used by tests and the demo."""

    def __init__(self) -> None:
        self.records: list[LogRecord] = []

    def write(self, kind: RecordKind, request_id: str, manifest: Manifest, **body: Any) -> None:
        self.records.append(
            LogRecord(kind=kind, request_id=request_id, manifest=manifest, at=_now(), body=body)
        )

    def of(self, kind: RecordKind) -> list[LogRecord]:
        return [r for r in self.records if r.kind == kind]


class JsonlLog:
    """Appends one JSON line per record. Records are never rewritten: the one thing it
    ever cuts is a last line a crash left unfinished."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, kind: RecordKind, request_id: str, manifest: Manifest, **body: Any) -> None:
        self.append(
            LogRecord(kind=kind, request_id=request_id, manifest=manifest, at=_now(), body=body)
        )

    def append(self, record: LogRecord) -> None:
        """Append a record written elsewhere, such as one a worker process kept in memory.

        A last line with no newline is a write that did not finish (the process died in
        it). If it reads as a whole record it is ended and kept; otherwise it is cut off,
        as it holds no whole record. Writers take a file lock, so one never cuts another's
        line half written (where the platform has no file locks, one writer at a time is
        assumed). A log the process may write but not read is written to without that
        check. A log that is not a regular file (a pipe, a terminal) is written to as it
        comes."""
        line = (json.dumps(record.model_dump(mode="json"), sort_keys=True) + "\n").encode()
        try:
            regular = stat.S_ISREG(os.stat(self.path).st_mode)
        except FileNotFoundError:
            regular = True  # it is created as a regular file
        if not regular:
            with self.path.open("ab") as handle:
                handle.write(line)
            return
        try:
            handle = self.path.open("a+b")
        except PermissionError:  # write-only: append, as nothing here can read it
            handle = self.path.open("ab")
        with handle:
            locked = _lock(handle)
            try:
                if handle.readable():
                    line = self._repair(handle, line)
                handle.write(line)
                handle.flush()
            finally:
                if locked:
                    _unlock(handle)

    def _repair(self, handle, line: bytes) -> bytes:
        """The line to write, after ending or cutting a last line left unfinished."""
        size = handle.seek(0, os.SEEK_END)
        if size == 0:
            return line
        handle.seek(size - 1)
        if handle.read(1) == b"\n":
            return line
        handle.seek(0)
        data = handle.read()
        start = data.rfind(b"\n") + 1
        try:
            _record(self.path, 0, data[start:])
        except LogUnreadable:
            # A dead write: no other writer is mid-line (they wait on the lock).
            os.ftruncate(handle.fileno(), start)
            return line
        return b"\n" + line


def _lock(handle) -> bool:
    """Take the log's exclusive lock; False where the platform has no file locks."""
    try:
        import fcntl
    except ImportError:
        return False
    fcntl.flock(handle, fcntl.LOCK_EX)
    return True


def _unlock(handle) -> None:
    import fcntl

    fcntl.flock(handle, fcntl.LOCK_UN)


class LogUnreadable(ValueError):
    """A line of a log cannot be read as a record."""


def read_log(path: str | Path) -> list[LogRecord]:
    """Every record of a JSON-lines log, in the order written.

    A last line with no newline is a write that did not finish: it is left out when it
    cannot be read. Any other line that cannot be read raises `LogUnreadable`, naming it.
    A figure that was not a number (NaN) was written as null and reads as None.
    """
    data = Path(path).read_bytes()
    *lines, tail = data.split(b"\n")
    records = []
    for number, line in enumerate(lines, 1):
        if line.strip():
            records.append(_record(path, number, line))
    if tail.strip():
        try:
            records.append(_record(path, len(lines) + 1, tail))
        except LogUnreadable:
            pass
    return records


def _record(path: str | Path, number: int, line: bytes) -> LogRecord:
    try:
        # A line cut inside a character fails to decode: a ValueError too.
        return LogRecord.model_validate(json.loads(line))
    except (ValueError, TypeError) as error:
        raise LogUnreadable(f"line {number} of the log {path} cannot be read: {error}") from None
