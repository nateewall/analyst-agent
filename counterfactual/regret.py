"""C2. The regret matrix: every candidate strategy against every scenario.

Rows are strategies, columns are scenarios, and a cell is the gap to the best that
was achievable in that scenario. There are two layers, and they are never pooled:

- The optimizer layer, in objective units. The reference in each column is that
  scenario's optimum, so every cell is zero or more by construction. A cell below
  zero by more than the solver gap means the optimizer or the evaluation is wrong,
  and the tool stops.
- The simulated layer, one matrix per dimension. The optimizer does not optimize
  simulated measures, so the reference is the best strategy tested in the column. If
  a scenario's own optimum is not the best in its column, that is flagged: it is a
  finding about the optimizer's growth approximation, not an error.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from .engines import DIMENSION_BETTER, SolveFailed
from .scenarios import BASE
from .strategies import OPTIMIZER_DEFAULT, Carry, Strategy
from .workbench import Workbench, evaluate_fixed, resolve_under, simulate_under


class RegretInvariantError(AssertionError):
    """An optimizer-layer cell is below zero by more than the solver gap."""


class MatrixTooLarge(ValueError):
    """The matrix is over the cell cap. Each cell is a solve and a simulation pass."""


@dataclass(frozen=True)
class RegretLayer:
    name: str
    reference: str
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
    carry: str
    strategies: tuple[Strategy, ...]
    optimizer: RegretLayer
    simulated: dict[str, RegretLayer]
    run_ids: tuple[str, ...]


def candidate_rows(
    bench: Workbench, scenario_ids: Sequence[str], extra: Sequence[Strategy] = ()
) -> tuple[Strategy, ...]:
    """The recommendation, each scenario's optimum, then any strategies passed in.

    Strategies with the same decisions are listed once, under the first label.
    """
    rows: list[Strategy] = []
    seen: set[str] = set()
    for scenario_id in dict.fromkeys((BASE, *scenario_ids)):
        strategy = resolve_under(bench, scenario_id)[0].strategy
        if strategy.fingerprint not in seen:
            seen.add(strategy.fingerprint)
            rows.append(strategy)
    for strategy in extra:
        if strategy.fingerprint not in seen:
            seen.add(strategy.fingerprint)
            rows.append(strategy)
    return tuple(rows)


def regret_matrix(
    bench: Workbench,
    scenario_ids: Sequence[str],
    strategies: Sequence[Strategy] = (),
    *,
    carry: Carry = OPTIMIZER_DEFAULT,
    max_cells: int = 36,
) -> RegretReport:
    columns = tuple(scenario_ids)
    rows = candidate_rows(bench, columns, strategies)
    if len(rows) * len(columns) > max_cells:
        raise MatrixTooLarge(f"{len(rows)} by {len(columns)} is over the cap of {max_cells} cells")
    labels = tuple(row.label for row in rows)
    probabilities = bench.library.probabilities(columns)
    weights = None if probabilities is None else np.array([probabilities[c] for c in columns])
    run_ids: list[str] = []

    # Optimizer layer.
    sign = 1.0 if bench.optimizer.sense == "max" else -1.0
    values = np.zeros((len(rows), len(columns)))
    best = np.zeros(len(columns))
    for j, scenario_id in enumerate(columns):
        optimum, record = resolve_under(bench, scenario_id)
        run_ids.append(record.run_id)
        best[j] = optimum.objective_value
        scale = max(1.0, abs(optimum.objective_value))
        for i, strategy in enumerate(rows):
            cell, record = evaluate_fixed(bench, strategy, scenario_id, carry)
            run_ids.append(record.run_id)
            if not cell.feasible:
                raise SolveFailed(
                    f"{strategy.label!r} could not be evaluated under {scenario_id!r}: "
                    "the model is infeasible even with the unfunded slack"
                )
            regret = sign * (optimum.objective_value - cell.objective_value)
            tolerance = (max(optimum.gap, cell.gap) + 1e-9) * scale
            if regret < -tolerance:
                raise RegretInvariantError(
                    f"{strategy.label!r} beats the optimum under {scenario_id!r} by "
                    f"{-regret:.6g}, which is more than the solver gap allows"
                )
            values[i, j] = 0.0 if abs(regret) <= tolerance else regret
    optimizer_layer = _layer(
        "optimizer", "scenario optimum", labels, columns, values, best, weights
    )

    # Simulated layer: one matrix per dimension.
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
    for dimension in outcomes[0][0].figures:
        higher = DIMENSION_BETTER.get(dimension, "higher") == "higher"
        figures = np.array([[cell.figures[dimension] for cell in row] for row in outcomes])
        column_best = figures.max(axis=0) if higher else figures.min(axis=0)
        regret = (column_best - figures) if higher else (figures - column_best)
        flags = tuple(
            f"the optimum for {c} is not the best simulated strategy on {dimension}"
            for j, c in enumerate(columns)
            if regret[optimum_row[c], j] > 0
        )
        simulated[dimension] = _layer(
            f"simulated:{dimension}",
            "best strategy tested",
            labels,
            columns,
            regret,
            column_best,
            weights,
            flags,
        )
    return RegretReport(
        carry=carry.key,
        strategies=rows,
        optimizer=optimizer_layer,
        simulated=simulated,
        run_ids=tuple(dict.fromkeys(run_ids)),
    )


def _layer(name, reference, rows, columns, values, best, weights, flags=()) -> RegretLayer:
    return RegretLayer(
        name=name,
        reference=reference,
        rows=rows,
        columns=columns,
        values=values,
        best=best,
        max_regret=values.max(axis=1),
        expected_regret=None if weights is None else values @ weights,
        flags=flags,
    )
