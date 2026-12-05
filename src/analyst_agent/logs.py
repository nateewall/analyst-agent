"""The log: append-only records shared by the benchmark harness and production.

Every record carries the version manifest, so a logged run can be rebuilt and re-run,
and the scoring code reads these records and nothing else. The scaffold writes the
kinds marked below and names the rest so nothing has to be renamed later.
"""

import json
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
