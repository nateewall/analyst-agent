"""C2. The regret matrix: every candidate strategy against every scenario.

Rows are strategies, columns are scenarios, and a cell is the gap to the best that
was achievable in that scenario. There are two layers, and they are never pooled:

- The optimizer layer, in objective units. The reference in each column is that
  scenario's optimum, so every cell is zero or more by construction. A cell below
  zero by more than the solver gap means the optimizer or the evaluation is wrong,
  and the tool stops. An optimizer that is not exact (``exact = False``: its optimum
  is the best a heuristic found, as with Owl) is expected to be beaten sometimes, so
  there the best strategy tested becomes the column's reference and the column is
  flagged.
- The simulated layer, one matrix per level metric (`placeholders.LEVEL_METRICS`).
  The optimizer does not optimize simulated measures, so the reference is the best
  strategy tested in the column. If a scenario's own optimum is not the best in its
  column, that is flagged: it is a finding about the optimizer, not an error.

Each layer carries the strategy form it was computed under. The optimizer layer
uses the ``carry`` passed in; the simulated layers use the simulator's own form.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from ..placeholders import LEVEL_METRICS
from .engines import FixedEvaluation, Sense, SolveFailed, SolveResult, better
from .scenarios import BASE, ScenarioError
from .strategies import OPTIMIZER_DEFAULT, Carry, Strategy
from .workbench import Workbench, evaluate_fixed, resolve_under, simulate_under


class RegretInvariantError(AssertionError):
    """An optimizer-layer cell is below zero by more than the solver gap."""


class MatrixTooLarge(ValueError):
    """The matrix is over the cell cap. Each cell is a solve and a simulation pass."""


def is_exact(optimizer: object) -> bool:
    """Whether the optimizer's optimum is a proven one (within its gap)."""
    return bool(getattr(optimizer, "exact", True))


def _tolerance(optimum: SolveResult, cell: FixedEvaluation) -> float:
    # Each gap is relative to its own solve's objective, so each is turned into objective
    # units on that objective. Both values are uncertain, so the two errors add.
    return (optimum.gap + 1e-9) * max(1.0, abs(optimum.objective_value)) + (cell.gap + 1e-9) * max(
        1.0, abs(cell.objective_value)
    )


def beats_optimum(optimum: SolveResult, cell: FixedEvaluation, sense: Sense) -> float:
    """By how much a feasible cell beats the optimum, in objective units, when that is
    more than the two gaps allow. Zero otherwise."""
    if not cell.feasible:
        return 0.0
    sign = 1.0 if sense == "max" else -1.0
    margin = sign * (cell.objective_value - optimum.objective_value)
    return margin if margin > _tolerance(optimum, cell) else 0.0


def best_found(
    optimum: SolveResult,
    cells: Sequence[tuple[Strategy, FixedEvaluation]],
    sense: Sense,
    *,
    scenario_id: str,
) -> tuple[SolveResult, str | None]:
    """For an optimizer that is not exact: the reference for a column, which is the
    optimum unless a strategy tested beats it by more than the gaps allow, and the flag
    that says so."""
    winner: tuple[Strategy, FixedEvaluation] | None = None
    margin = 0.0
    for strategy, cell in cells:
        by = beats_optimum(optimum, cell, sense)
        if by > margin:
            winner, margin = (strategy, cell), by
    if winner is None:
        return optimum, None
    strategy, cell = winner
    reference = SolveResult(scenario_id, strategy, cell.objective_value, "best_found", cell.gap)
    flag = (
        f"under {scenario_id!r}, {strategy.label!r} beats the optimizer's optimum by "
        f"{margin:.6g}: the optimizer is not exact, so the best value found is the reference"
    )
    return reference, flag


def optimizer_regret(
    optimum: SolveResult,
    cell: FixedEvaluation,
    sense: Sense,
    *,
    label: str,
    scenario_id: str,
) -> tuple[float, bool]:
    """The regret of one strategy in one scenario, in objective units, and whether the
    difference sits inside the solver gaps (it is then reported as zero).

    Raises `RegretInvariantError` when the strategy beats the reference by more than
    the gaps allow, and `SolveFailed` when the strategy could not be evaluated. For an
    optimizer that is not exact, pass the reference from `best_found`.
    """
    if not cell.feasible:
        raise SolveFailed(
            f"{label!r} could not be evaluated under {scenario_id!r}: "
            "the model is infeasible even with the unfunded slack"
        )
    sign = 1.0 if sense == "max" else -1.0
    raw = sign * (optimum.objective_value - cell.objective_value)
    tolerance = _tolerance(optimum, cell)
    if raw < -tolerance:
        raise RegretInvariantError(
            f"{label!r} beats the optimum under {scenario_id!r} by "
            f"{-raw:.6g}, which is more than the solver gap allows"
        )
    within = abs(raw) <= tolerance
    return (0.0 if within else raw), within


@dataclass(frozen=True)
class RegretLayer:
    name: str
    reference: str
    # The strategy form every cell in this layer was computed under.
    carry: str
    rows: tuple[str, ...]
    columns: tuple[str, ...]
    # Regret, shape (rows, columns). Zero or more.
    values: np.ndarray
    # The reference value in each column.
    best: np.ndarray
    max_regret: np.ndarray
    # Only when every scenario in the matrix carries a probability.
    expected_regret: np.ndarray | None
    flags: tuple[str, ...] = ()

    def lowest_max_regret(self) -> str:
        """The row whose worst case is smallest."""
        return self.rows[int(np.argmin(self.max_regret))]

    def to_markdown(self, scale: float = 1.0, digits: int = 1) -> str:
        head = ["Strategy", *self.columns, "Maximum regret"]
        lines = ["| " + " | ".join(head) + " |", "| " + " | ".join("---" for _ in head) + " |"]
        for label, row, worst in zip(self.rows, self.values, self.max_regret, strict=True):
            cells = [f"{v / scale:.{digits}f}" for v in (*row, worst)]
            lines.append("| " + " | ".join([label, *cells]) + " |")
        return "\n".join(lines)


@dataclass(frozen=True)
class RegretReport:
    strategies: tuple[Strategy, ...]
    optimizer: RegretLayer
    simulated: dict[str, RegretLayer]
    run_ids: tuple[str, ...]
    flags: tuple[str, ...] = ()


def candidate_rows(
    bench: Workbench,
    scenario_ids: Sequence[str],
    extra: Sequence[Strategy] = (),
    *,
    recommended: Strategy | None = None,
) -> tuple[Strategy, ...]:
    """The recommendation, each scenario's optimum, then any strategies passed in.

    ``recommended`` is the strategy the run recommended (`strategy_from_optimize`).
    Without it, the recommendation is re-solved under the base assumptions. Strategies
    with the same decisions are listed once, under the first label.
    """
    rows: list[Strategy] = []
    seen: set[str] = set()

    def add(strategy: Strategy) -> None:
        if strategy.fingerprint not in seen:
            seen.add(strategy.fingerprint)
            rows.append(strategy)

    if recommended is not None:
        add(recommended)
    for scenario_id in dict.fromkeys((BASE, *scenario_ids)):
        add(resolve_under(bench, scenario_id)[0].strategy)
    for strategy in extra:
        add(strategy)
    return tuple(rows)


def regret_matrix(
    bench: Workbench,
    scenario_ids: Sequence[str],
    strategies: Sequence[Strategy] = (),
    *,
    recommended: Strategy | None = None,
    carry: Carry = OPTIMIZER_DEFAULT,
    max_cells: int = 36,
) -> RegretReport:
    columns = tuple(scenario_ids)
    if len(set(columns)) != len(columns):
        raise ScenarioError(f"a scenario is listed twice in the matrix columns: {columns}")
    for scenario_id in columns:
        bench.library.get(scenario_id)  # unknown IDs fail before any solve
    # Rows are at most: the recommendation, base and each column's optimum, the extras.
    most_rows = (recommended is not None) + len(set((BASE, *columns))) + len(strategies)
    if most_rows * len(columns) > max_cells:
        raise MatrixTooLarge(
            f"up to {most_rows} by {len(columns)} is over the cap of {max_cells} cells"
        )
    rows = candidate_rows(bench, columns, strategies, recommended=recommended)
    labels = tuple(row.label for row in rows)
    flags: list[str] = []
    try:
        probabilities = bench.library.probabilities(columns)
    except ScenarioError as error:
        probabilities = None
        flags.append(f"expected regret is not reported: {error}")
    weights = None if probabilities is None else np.array([probabilities[c] for c in columns])
    run_ids: list[str] = []
    if BASE not in columns:
        run_ids.append(resolve_under(bench, BASE)[1].run_id)

    # Optimizer layer.
    exact = is_exact(bench.optimizer)
    sense = bench.optimizer.sense
    values = np.zeros((len(rows), len(columns)))
    best = np.zeros(len(columns))
    optimizer_flags: list[str] = []
    for j, scenario_id in enumerate(columns):
        optimum, record = resolve_under(bench, scenario_id)
        run_ids.append(record.run_id)
        cells = []
        for strategy in rows:
            cell, record = evaluate_fixed(bench, strategy, scenario_id, carry)
            run_ids.append(record.run_id)
            cells.append((strategy, cell))
        if not exact:
            optimum, flag = best_found(optimum, cells, sense, scenario_id=scenario_id)
            if flag:
                optimizer_flags.append(flag)
        best[j] = optimum.objective_value
        for i, (strategy, cell) in enumerate(cells):
            values[i, j], _ = optimizer_regret(
                optimum, cell, sense, label=strategy.label, scenario_id=scenario_id
            )
    optimizer_layer = _layer(
        "optimizer",
        "scenario optimum" if exact else "scenario optimum, or the best strategy tested",
        carry.key,
        labels,
        columns,
        values,
        best,
        weights,
        tuple(optimizer_flags),
    )

    # Simulated layer: one matrix per level metric.
    outcomes = []
    for strategy in rows:
        per_column = []
        for scenario_id in columns:
            result, record = simulate_under(bench, strategy, scenario_id)
            run_ids.append(record.run_id)
            per_column.append(result)
        outcomes.append(per_column)
    optimum_row = {
        c: next(
            i
            for i, s in enumerate(rows)
            if s.fingerprint == resolve_under(bench, c)[0].strategy.fingerprint
        )
        for c in columns
    }
    simulated: dict[str, RegretLayer] = {}
    for metric in LEVEL_METRICS:
        higher = better(metric) == "higher"
        figures = np.array([[_figure(cell, metric) for cell in row] for row in outcomes])
        column_best = figures.max(axis=0) if higher else figures.min(axis=0)
        regret = (column_best - figures) if higher else (figures - column_best)
        layer_flags = tuple(
            f"the optimum for {c} is not the best simulated strategy on {metric}"
            for j, c in enumerate(columns)
            if regret[optimum_row[c], j] > 0
        )
        simulated[metric] = _layer(
            f"simulated:{metric}",
            "best strategy tested",
            bench.simulator.carry.key,
            labels,
            columns,
            regret,
            column_best,
            weights,
            layer_flags,
        )
    return RegretReport(
        strategies=rows,
        optimizer=optimizer_layer,
        simulated=simulated,
        run_ids=tuple(dict.fromkeys(run_ids)),
        flags=tuple(flags),
    )


def _figure(cell, metric: str) -> float:
    try:
        return cell.figures[metric]
    except KeyError:
        raise KeyError(f"the simulator did not return {metric!r}") from None


def _layer(name, reference, carry, rows, columns, values, best, weights, flags=()) -> RegretLayer:
    return RegretLayer(
        name=name,
        reference=reference,
        carry=carry,
        rows=rows,
        columns=columns,
        values=values,
        best=best,
        max_regret=values.max(axis=1),
        expected_regret=None if weights is None else values @ weights,
        flags=flags,
    )
