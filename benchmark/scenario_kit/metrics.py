"""Per-record metrics, per-spec summaries and level checks.

Per drawn record (``record_metrics``):

- ``median_shortfall``: the median path runs short before the planning year (bool)
- ``shortfall_amount``: total unmet spending over the plan, 2026 $
- ``depletion_age``: age in the depletion year, or None when the plan lasts
- ``success_probability``: the engine's share of market paths that never run short
- ``net_to_heir``: median-path after-tax estate at the end of planning_year, 2026 $
- ``net_to_heir_x_salary``: net_to_heir as a multiple of salary (None when salary is 0)

Per spec (``summarize``): the rate of True for booleans and p10, p50, p90 for numbers. A level
is ``{metric, stat, min, max}``; ``check_levels`` judges each one against a summary.
"""

from __future__ import annotations

import numpy as np

from .engine import Engine, Evaluation

HEIR_RATE = 0.24
METRICS = (
    "median_shortfall",
    "shortfall_amount",
    "depletion_age",
    "success_probability",
    "net_to_heir",
    "net_to_heir_x_salary",
)
BOOL_METRICS = frozenset({"median_shortfall"})
STATS = ("rate", "p10", "p50", "p90")


def net_to_heir(evaluation: Evaluation, heir_rate: float = HEIR_RATE) -> float:
    """After-tax estate at the end of planning_year, floored at 0. Taxable money is stepped up
    and Roth money passes untaxed; pre-tax, inherited IRA and HSA money is taxed at
    ``heir_rate``."""
    b = evaluation.end_balances
    taxed = b["pre"] + b["inherited"] + b["hsa"]
    return max(0.0, b["taxable"] + b["roth"] + (1 - heir_rate) * taxed)


def record_metrics(
    record: dict, evaluation: Evaluation, engine: Engine, heir_rate: float = HEIR_RATE
) -> dict:
    """The metrics of one drawn record from its base evaluation."""
    year = evaluation.depletion_year
    heir = net_to_heir(evaluation, heir_rate)
    salary = record.get("salary") or 0
    return {
        "median_shortfall": year is not None,
        "shortfall_amount": evaluation.shortfall,
        "depletion_age": None if year is None else year - record["birth_year"],
        "success_probability": engine.success_probability(record),
        "net_to_heir": heir,
        "net_to_heir_x_salary": heir / salary if salary else None,
    }


def summarize(metrics: list[dict]) -> dict:
    """``{metric: {"rate": r}}`` for booleans and ``{metric: {"p10", "p50", "p90"}}`` for
    numbers. None values are left out, so ``depletion_age`` summarizes the draws that run
    short; a numeric metric with no values gets None for each percentile."""
    names = [m for m in METRICS if any(m in d for d in metrics)]
    names += sorted({k for d in metrics for k in d} - set(names))
    out = {}
    for name in names:
        values = [d[name] for d in metrics if d.get(name) is not None]
        if name in BOOL_METRICS or (values and all(isinstance(v, bool) for v in values)):
            out[name] = {"rate": sum(map(bool, values)) / len(values) if values else None}
        elif values:
            p10, p50, p90 = np.percentile(np.asarray(values, dtype=float), [10, 50, 90])
            out[name] = {"p10": float(p10), "p50": float(p50), "p90": float(p90)}
        else:
            out[name] = {"p10": None, "p50": None, "p90": None}
    return out


def check_levels(summary: dict, levels: list[dict]) -> list[dict]:
    """Judge each level ``{metric, stat, min, max}`` (min and max optional, inclusive) against
    a summary. A level whose value is missing fails."""
    out = []
    for level in levels:
        metric, stat = level["metric"], level["stat"]
        if metric not in METRICS:
            raise ValueError(f"unknown metric {metric!r}; expected one of {', '.join(METRICS)}")
        if stat not in STATS:
            raise ValueError(f"unknown stat {stat!r}; expected one of {', '.join(STATS)}")
        lo, hi = level.get("min"), level.get("max")
        value = summary.get(metric, {}).get(stat)
        ok = value is not None and (lo is None or value >= lo) and (hi is None or value <= hi)
        out.append(dict(metric=metric, stat=stat, value=value, min=lo, max=hi, ok=ok))
    return out
