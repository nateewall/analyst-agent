"""The log: append-only records shared by the benchmark harness and production.

Every record carries the version manifest, so a logged request can be rebuilt and
re-run. The record kinds follow the spec's Logging table; the scaffold writes the
ones marked below and names the rest so nothing has to be renamed later.
"""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import Field

from .contracts import Frozen, Manifest

RecordKind = Literal[
    "request_envelope",  # gateway            (written)
    "objective_record",  # gateway            (written)
    "input_snapshot",  # frame                (written)
    "pass_record",  # harness, L1             (written)
    "agent_step",  # agent runtime, L2        (written)
    "engine_run",  # tools                    (written)
    "check_result",  # harness, L3            (written)
    "guard_decision",  # output guard         (written)
    "final_output",  # output guard           (written)
    "held_out_evaluation",  # evaluation, hidden from the agent
    "exposure_record",  # experience agent
    "shadow_proposal",  # gateway
    "advisor_action",  # workspace, L6
    "adoption_record",  # session close-out
    "outcome",  # later reviews
    "evaluation_record",  # offline, L5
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
    """Appends one JSON line per record. The log is never rewritten."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, kind: RecordKind, request_id: str, manifest: Manifest, **body: Any) -> None:
        record = LogRecord(
            kind=kind, request_id=request_id, manifest=manifest, at=_now(), body=body
        )
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record.model_dump(mode="json"), sort_keys=True) + "\n")
