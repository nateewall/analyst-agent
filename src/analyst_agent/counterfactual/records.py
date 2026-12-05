"""F4. Counterfactual run record and cache.

One record per engine run. Every figure on a card or in a matrix traces to a record,
and a run that already exists is reused, so a matrix does not pay twice for a cell.

Records go to the same append-only log as the single run (`analyst_agent.logs`), as
``counterfactual_run`` records carrying the version manifest, so the scoring code
reads one log. A store is built for one plan and lives for one request: it holds
results in memory and is never shared across plans.
"""

import hashlib
import math
from collections.abc import Callable, Hashable, Mapping
from dataclasses import asdict, dataclass, field
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from ..contracts import Manifest, PlanDocument
    from ..logs import LogSink

RunKind = Literal["solve", "evaluate_fixed", "sensitivities", "simulate"]


@dataclass(frozen=True)
class RunRecord:
    run_id: str
    kind: RunKind
    engine_version: str
    # Content hash of the plan, the same value the single run logs as plan_hash.
    plan_version: str
    scenario_id: str
    scenario_version: str
    library_version: str = ""
    # Hash of the resolved assumption values, base values and draw mode.
    scenario_hash: str = ""
    strategy_fingerprint: str | None = None
    carry: str | None = None
    market_set: str | None = None
    draw_mode: str | None = None
    solver_status: str | None = None
    solver_gap: float | None = None
    # Headline figures, so the log can be read without the result objects.
    summary: Mapping[str, float] = field(default_factory=dict)


def plan_version(plan: "PlanDocument") -> str:
    """The content hash the single run logs as ``input_snapshot.plan_hash``."""
    from ..harness.run import input_hash

    return input_hash(plan.model_dump(mode="json"))


@dataclass
class RunStore:
    """Holds the results and records for one plan, for one request."""

    plan_version: str
    plan_id: str | None = None
    # Where each new record is written, with the manifest it ran under.
    log: "LogSink | None" = None
    manifest: "Manifest | None" = None
    request_id: str = "counterfactual"
    records: list[RunRecord] = field(default_factory=list)
    hits: int = 0
    misses: int = 0
    _results: dict[Hashable, tuple[object, RunRecord]] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        if self.log is not None and self.manifest is None:
            raise ValueError("a RunStore that writes to a log needs the version manifest")

    @classmethod
    def for_plan(
        cls,
        plan: "PlanDocument",
        *,
        log: "LogSink | None" = None,
        manifest: "Manifest | None" = None,
        request_id: str = "counterfactual",
    ) -> "RunStore":
        return cls(
            plan_version=plan_version(plan),
            plan_id=plan.plan_id,
            log=log,
            manifest=manifest,
            request_id=request_id,
        )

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
        run_id = f"cf-{kind}-{hashlib.sha1(repr(full_key).encode()).hexdigest()[:12]}"
        record = describe(result, run_id)
        self._results[full_key] = (result, record)
        self.records.append(record)
        if self.log is not None:
            body = _finite(asdict(record))
            body["run_kind"] = body.pop("kind")  # "kind" names the log record itself
            self.log.write(
                "counterfactual_run",
                self.request_id,
                self.manifest,
                plan_id=self.plan_id,
                **body,
            )
        return result, record


def _finite(value: object) -> object:
    """NaN and infinity are not JSON; record them as None."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, Mapping):
        return {str(k): _finite(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_finite(v) for v in value]
    return value
