"""F4. Counterfactual run record and cache.

One record per engine run. Every figure on a card or in a matrix traces to a record,
and a run that already exists is reused, so a matrix does not pay twice for a cell.
"""

import hashlib
import json
from collections.abc import Callable, Hashable, Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

RunKind = Literal["solve", "evaluate_fixed", "sensitivities", "simulate"]


@dataclass(frozen=True)
class RunRecord:
    run_id: str
    kind: RunKind
    engine_version: str
    plan_version: str
    scenario_id: str
    scenario_version: str
    strategy_fingerprint: str | None = None
    carry: str | None = None
    market_set: str | None = None
    draw_mode: str | None = None
    solver_status: str | None = None
    solver_gap: float | None = None
    # Headline figures, so the log can be read without the result objects.
    summary: Mapping[str, float] = field(default_factory=dict)


@dataclass
class RunStore:
    """Holds the results and records for one plan version."""

    plan_version: str
    records: list[RunRecord] = field(default_factory=list)
    hits: int = 0
    misses: int = 0
    _results: dict[Hashable, tuple[object, RunRecord]] = field(default_factory=dict, repr=False)

    def run[T](
        self,
        kind: RunKind,
        key: tuple[Hashable, ...],
        compute: Callable[[], T],
        describe: Callable[[T, str], RunRecord],
    ) -> tuple[T, RunRecord]:
        """Return the cached result for this key, or compute it and record it.

        ``describe`` builds the record from the result and the run ID.
        """
        full_key = (kind, self.plan_version, *key)
        if full_key in self._results:
            self.hits += 1
            return self._results[full_key]  # type: ignore[return-value]
        self.misses += 1
        result = compute()
        run_id = f"{kind}-{hashlib.sha1(repr(full_key).encode()).hexdigest()[:12]}"
        record = describe(result, run_id)
        self._results[full_key] = (result, record)
        self.records.append(record)
        return result, record

    def write_jsonl(self, path: str | Path) -> None:
        with Path(path).open("w", encoding="utf-8") as handle:
            for record in self.records:
                handle.write(json.dumps(asdict(record), sort_keys=True) + "\n")
