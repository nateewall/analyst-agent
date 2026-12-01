"""The comparison: code, not the model, says what improved and what remains."""

from ..contracts import (
    Comparison,
    MetricChange,
    RunRecord,
    WeaknessChange,
    WeaknessMeasure,
    WeaknessStatus,
)
from ..placeholders import METRICS, PRIMARY_METRIC


def _improvement(better: str, base: float, optimized: float) -> float:
    change = optimized - base if better == "higher" else base - optimized
    return round(change, 6)


def _status(base: WeaknessMeasure | None, optimized: WeaknessMeasure | None) -> WeaknessStatus:
    was = base is not None and base.present
    now = optimized is not None and optimized.present
    if was and now:
        return "remaining"
    if was:
        return "resolved"
    if now:
        return "new"
    return "absent"


def compare_weaknesses(base_run: RunRecord, optimized_run: RunRecord) -> tuple[WeaknessChange, ...]:
    before = {m.weakness_id: m for m in base_run.weaknesses}
    after = {m.weakness_id: m for m in optimized_run.weaknesses}
    changes = []
    for weakness_id in dict.fromkeys([*before, *after]):
        base, optimized = before.get(weakness_id), after.get(weakness_id)
        either = base or optimized
        improvement = relative = None
        if base is not None and optimized is not None:
            if (base.unit, base.better) != (optimized.unit, optimized.better):
                raise ValueError(f"{weakness_id} is measured differently on the two plans")
            improvement = _improvement(base.better, base.value, optimized.value)
            relative = round(improvement / abs(base.value), 6) if base.value else None
        changes.append(
            WeaknessChange(
                weakness_id=weakness_id,
                label=either.label,
                unit=either.unit,
                better=either.better,
                status=_status(base, optimized),
                base=base,
                optimized=optimized,
                improvement=improvement,
                relative_improvement=relative,
                base_run_id=base_run.run_id,
                optimized_run_id=optimized_run.run_id,
            )
        )
    return tuple(changes)


def compare(
    base_sim: RunRecord,
    optimized_sim: RunRecord,
    base_weaknesses: RunRecord,
    optimized_weaknesses: RunRecord,
) -> Comparison:
    """The optimized plan against the base plan. Both ran on the same market set."""
    if base_sim.market_set != optimized_sim.market_set:
        raise ValueError("the base and optimized plans were simulated on different market sets")
    before, after = base_sim.simulate.metrics, optimized_sim.simulate.metrics
    metrics = tuple(
        MetricChange(
            metric=name,
            label=spec.label,
            unit=spec.unit,
            better=spec.better,
            base=before[name],
            optimized=after[name],
            improvement=_improvement(spec.better, before[name], after[name]),
            base_run_id=base_sim.run_id,
            optimized_run_id=optimized_sim.run_id,
        )
        for name, spec in METRICS.items()
    )
    return Comparison(
        plan_id=base_sim.plan_id,
        primary_metric=PRIMARY_METRIC,
        metrics=metrics,
        weaknesses=compare_weaknesses(base_weaknesses, optimized_weaknesses),
        unfunded_rate=optimized_sim.simulate.unfunded_rate,
        unfunded_run_id=optimized_sim.run_id,
    )
