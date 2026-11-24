"""The session workspace: the only state in the system.

The agent keeps no state. A workspace holds three plans as immutable versions: the
current plan (read-only), the optimal plan (a read-only reference) and the plan under
review (the optimal plan plus an ordered list of edits). It is bound to one advisor
and one household, and it expires unless the advisor saves a version.
"""

import hashlib
import json
from typing import Protocol

from .contracts import (
    ExplanationPacket,
    ModelEdit,
    OptimizeResult,
    PlanModel,
    PlanVersion,
    ReasonCode,
    RunRecord,
    ScopeRecord,
    SimulateResult,
    SourceTag,
    Strategy,
)


class UnknownId(KeyError):
    """A version, strategy or run ID that this workspace does not hold."""


def input_hash(*parts: object) -> str:
    payload = json.dumps(parts, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


class Workspace:
    def __init__(
        self,
        workspace_id: str,
        advisor_id: str,
        household_key: str,
        scope: ScopeRecord,
        current: PlanModel,
    ) -> None:
        self.workspace_id = workspace_id
        self.advisor_id = advisor_id
        self.household_key = household_key
        self.scope = scope
        self._versions: dict[str, PlanVersion] = {}
        self._strategies: dict[str, Strategy] = {}
        self._runs: dict[str, RunRecord] = {}
        self._costs: dict[str, dict[str, float]] = {}
        self._packets: dict[str, ExplanationPacket] = {}
        self._saved: set[str] = set()
        self.current_id = self._add(None, current, "current", "current").version_id
        self.optimal_id: str | None = None
        self.review_head_id: str | None = None

    # versions -------------------------------------------------------------

    def _add(
        self,
        parent_id: str | None,
        model: PlanModel,
        slot: str,
        source: SourceTag,
        edit: ModelEdit | None = None,
        reason_code: ReasonCode | None = None,
    ) -> PlanVersion:
        version = PlanVersion(
            version_id=f"v{len(self._versions) + 1}",
            parent_id=parent_id,
            slot=slot,
            model=model,
            edit=edit,
            source=source,
            reason_code=reason_code,
        )
        self._versions[version.version_id] = version
        return version

    def version(self, version_id: str) -> PlanVersion:
        try:
            return self._versions[version_id]
        except KeyError:
            raise UnknownId(version_id) from None

    def ensure_optimal(self) -> PlanVersion:
        """The optimal plan: the current inputs, re-solved with no added constraint.

        Only the harness calls this. It is recomputed only when an input changes.
        """
        if self.optimal_id is None:
            current = self.version(self.current_id)
            self.optimal_id = self._add(
                current.version_id, current.model, "optimal", "optimal"
            ).version_id
        return self.version(self.optimal_id)

    def add_review_version(
        self,
        base_id: str,
        model: PlanModel,
        edit: ModelEdit,
        source: SourceTag,
        reason_code: ReasonCode,
    ) -> PlanVersion:
        """Add a version of the plan under review. Only the edit_model tool calls this."""
        version = self._add(base_id, model, "under_review", source, edit, reason_code)
        self.review_head_id = version.version_id
        return version

    def lineage(self, version_id: str) -> list[PlanVersion]:
        """The version and its ancestors, oldest first."""
        chain: list[PlanVersion] = []
        cursor: str | None = version_id
        while cursor is not None:
            version = self.version(cursor)
            chain.append(version)
            cursor = version.parent_id
        return chain[::-1]

    def edits(self, version_id: str) -> list[PlanVersion]:
        """The ordered edits that turn the optimal plan into this version."""
        return [v for v in self.lineage(version_id) if v.edit is not None]

    def save(self, version_id: str) -> None:
        """The advisor's action. The agent has no path to this method."""
        self.version(version_id)
        self._saved.add(version_id)

    # strategies and runs --------------------------------------------------

    def new_strategy(self, version_id: str, *, optimized: bool) -> Strategy:
        version = self.version(version_id)
        strategy = Strategy(
            strategy_id=f"s{len(self._strategies) + 1}",
            version_id=version_id,
            model=version.model,
            optimized=optimized,
        )
        self._strategies[strategy.strategy_id] = strategy
        return strategy

    def strategy(self, strategy_id: str) -> Strategy:
        try:
            return self._strategies[strategy_id]
        except KeyError:
            raise UnknownId(strategy_id) from None

    def record_run(
        self,
        *,
        strategy: Strategy,
        engine_version: str,
        result: OptimizeResult | SimulateResult,
        market_set: str | None = None,
        seed: int | None = None,
    ) -> RunRecord:
        is_sim = isinstance(result, SimulateResult)
        record = RunRecord(
            run_id=f"r{len(self._runs) + 1}",
            kind="simulate" if is_sim else "optimize",
            version_id=strategy.version_id,
            strategy_id=strategy.strategy_id,
            input_hash=input_hash(
                strategy.model.model_dump(mode="json"),
                strategy.optimized,
                engine_version,
                market_set,
                seed,
            ),
            engine_version=engine_version,
            market_set=market_set,
            seed=seed,
            simulate=result if is_sim else None,
            optimize=None if is_sim else result,
        )
        self._runs[record.run_id] = record
        return record

    def run(self, run_id: str) -> RunRecord:
        try:
            return self._runs[run_id]
        except KeyError:
            raise UnknownId(run_id) from None

    def runs_for(self, version_id: str) -> list[RunRecord]:
        return [r for r in self._runs.values() if r.version_id == version_id]

    def latest_run(self, version_id: str, kind: str) -> RunRecord | None:
        runs = [r for r in self.runs_for(version_id) if r.kind == kind]
        return runs[-1] if runs else None

    def run_for_strategy(self, strategy_id: str, kind: str) -> RunRecord | None:
        runs = [r for r in self._runs.values() if r.strategy_id == strategy_id and r.kind == kind]
        return runs[-1] if runs else None

    # costs and packets ----------------------------------------------------

    def set_cost(self, version_id: str, cost: dict[str, float]) -> None:
        self._costs[version_id] = cost

    def cost(self, version_id: str) -> dict[str, float] | None:
        return self._costs.get(version_id)

    def save_packet(self, packet: ExplanationPacket) -> None:
        self._packets[packet.packet_id] = packet

    def next_packet_id(self) -> str:
        return f"p{len(self._packets) + 1}"


class WorkspaceStore(Protocol):
    def get(self, workspace_id: str) -> Workspace: ...


class InMemoryWorkspaceStore:
    def __init__(self) -> None:
        self._items: dict[str, Workspace] = {}

    def add(self, workspace: Workspace) -> Workspace:
        self._items[workspace.workspace_id] = workspace
        return workspace

    def get(self, workspace_id: str) -> Workspace:
        try:
            return self._items[workspace_id]
        except KeyError:
            raise UnknownId(workspace_id) from None
