"""Cashflow phases: what the optimized plan changed, by phase, against the base plan.

Code cuts both plans' years into phases at events no strategy moves (`cut`), sums each
plan's rows over each phase (`figures`), decides how each line moved against its floor
(`rules`), tests causes on the rows (`links`) and on the path outcomes (`paths`), and
adds the phases up; `effects` sizes each changed phase's most impactful change from the
simulator's undo replays, which the compare step passes it. Built from the yearly rows
on the mean path, the path outcomes, the metrics, the engine's mean-path estate and,
where the simulator kept it, each path's tax and savings: no weakness, no claim, no
wording. The harness's compare step calls
`from_runs` and puts the result on the `Comparison`; then it asks the weakness library
to place its weaknesses among the phases and names them in a phase where `tags` allows.
`readings` says what each metric reading is said as.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ..contracts import MeanPathEstate, PathEvidence, RunRecord, SimulatedPaths, TaxYear
from ..contracts.phases import Link, MarkerYears, Phase, PhaseChange, Rollup
from . import cut, effects, figures, links, paths, readings, rules, tags
from .cut import PhaseInputError

if TYPE_CHECKING:
    from ..engines.base import PathTrace

__all__ = [
    "PhaseInputError",
    "PhaseSet",
    "Side",
    "build",
    "cut",
    "effects",
    "figures",
    "from_runs",
    "links",
    "paths",
    "readings",
    "rules",
    "tags",
]


@dataclass(frozen=True)
class Side:
    """One plan as the phases read it: its simulation's run id, yearly rows on the mean
    path, and, when the simulator reports them, its path outcomes, estate and metrics,
    and the per-path tax and savings it kept (never logged)."""

    run_id: str
    rows: Sequence[TaxYear]
    paths: SimulatedPaths | None = None
    estate: MeanPathEstate | None = None
    metrics: Mapping[str, float] = field(default_factory=dict)
    trace: "PathTrace | None" = None


@dataclass(frozen=True)
class PhaseSet:
    phases: tuple[Phase, ...]
    changes: tuple[PhaseChange, ...]
    rollup: Rollup
    links: tuple[Link, ...] = ()
    path_evidence: tuple[PathEvidence, ...] = ()


def build(base: Side, optimized: Side, need: float) -> PhaseSet:
    """The phases of the two plans, how each moved, and the roll-up. ``need`` is the
    yearly need the plans are judged at; the bracket allowance is a share of it. Raises
    `PhaseInputError` when the rows, path outcomes or estates do not fit together."""
    if not need > 0.0:
        raise PhaseInputError(f"the need judged at must be above zero, not {need!r}")
    b_rows, o_rows = list(base.rows), list(optimized.rows)
    cut.check_agree(b_rows, o_rows)
    n = len(b_rows)
    figures.check_paths(base.paths, optimized.paths, n, traces=(base.trace, optimized.trace))
    figures.check_estate("base", base.estate, b_rows)
    figures.check_estate("optimized", optimized.estate, o_rows)

    spans = cut.cut(b_rows, o_rows)
    differs = cut.differs(b_rows, o_rows, spans)
    allowance = rules.bracket_allowance(need)
    phases = []
    for k, span in enumerate(spans):
        sides = {
            subject: figures.phase_figures(
                subject, side.run_id, rows, span, allowance=allowance, paths=side.paths
            )
            for subject, side, rows in (("base", base, b_rows), ("optimized", optimized, o_rows))
        }
        phases.append(
            Phase(
                phase_id=span.phase_id,
                label=rules.LABELS[span.phase_id],
                first_year=b_rows[span.start].year,
                last_year=b_rows[span.stop - 1].year,
                first_plan_year=span.start,
                years=span.stop - span.start,
                settled_by=span.settled_by,
                part_year=None if span.part_year is None else b_rows[span.part_year].year,
                differs=tuple(
                    MarkerYears(marker=m, base=yb, optimized=yo) for m, yb, yo in differs.get(k, [])
                ),
                **sides,
            )
        )
    outcomes = base.paths or optimized.paths
    count = len(outcomes.first_short_plan_year) if outcomes is not None else None
    changes = tuple(
        figures.phase_change(phase, b_rows, o_rows, need=need, paths=count) for phase in phases
    )
    first_rmd = cut.combined(cut.markers(b_rows), cut.markers(o_rows)).first_rmd
    rollup = figures.rollup(
        phases, b_rows, o_rows, first_rmd=first_rmd, estates=(base.estate, optimized.estate)
    )
    on_paths, evidence = paths.path_links(
        base.paths,
        optimized.paths,
        (base.metrics, optimized.metrics),
        (base.trace, optimized.trace),
        b_rows,
    )
    return PhaseSet(
        phases=tuple(phases),
        changes=changes,
        rollup=rollup,
        links=(
            *links.links(phases, changes, b_rows, o_rows, (base.estate, optimized.estate)),
            *on_paths,
        ),
        path_evidence=evidence,
    )


def from_runs(
    base_sim: RunRecord,
    optimized_sim: RunRecord,
    need: float | None = None,
    traces: "tuple[PathTrace | None, PathTrace | None]" = (None, None),
) -> PhaseSet | None:
    """The phases of two simulate runs, or None when either has no yearly rows (an
    engine that does not compute them). ``need`` defaults to the first row's need;
    ``traces`` are the per-path tax and savings the simulator kept for each plan."""
    sides = []
    for record, trace in zip((base_sim, optimized_sim), traces, strict=True):
        result = record.simulate
        if result is None or not result.yearly:
            return None
        sides.append(
            Side(
                record.run_id,
                result.yearly,
                result.paths,
                result.estate,
                metrics=dict(result.metrics),
                trace=trace,
            )
        )
    return build(*sides, need if need is not None else sides[0].rows[0].need)
