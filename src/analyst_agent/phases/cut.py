"""The cut: a plan's years into phases, at events no strategy in this prototype moves.

Markers are read from both plans' yearly rows, and a phase opens at the earlier of the
two plans' markers. A year belongs to the latest boundary it has passed, by the
precedence below; "an RMD is due" opens the early RMD years and is not tested again each
year. Rows only: no tax-law rule is restated and no plan fact is read.

The reserved phases (working, penalty, survivor) open only on rows that carry their
fields (`TaxYear.wages`, `TaxYear.pretax_penalty_applies`, a None in a couple's
`ages`); with those None, as every engine leaves them today, they never open.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from ..contracts import TaxYear
from ..contracts.phases import MarkerId, PhaseId, SettledBy
from .rules import BENEFIT_TOL, CENT


class PhaseInputError(ValueError):
    """The two plans' rows disagree on an input (the year, the ages or the need), or the
    path outcomes or estate do not fit the rows. A bug, not a plan finding."""


# Which marker opens each phase; the plan's first year and its last ten years are both
# plans' alike.
OPENED_BY: dict[str, MarkerId] = {
    "partial_benefit": "first_benefit",
    "full_benefit": "full_benefit",
    "early_rmd": "first_rmd",
    "survivor": "first_survivor",
}
MARKERS: tuple[MarkerId, ...] = (
    "first_benefit",
    "full_benefit",
    "first_rmd",
    "last_wages",
    "last_penalty",
    "first_survivor",
)
# Markers that end a phase at their year (the last year of wages, of the penalty), not
# open one; for these "never" is -1 and the later of the two plans' years counts.
LAST_MARKERS = ("last_wages", "last_penalty")
# The reserved phases: a one-year partial-benefit phase is never told with one.
RESERVED: tuple[PhaseId, ...] = ("working", "penalty", "survivor")


@dataclass(frozen=True)
class Markers:
    """One plan's markers, as plan-year indexes: a first-year marker is ``n`` when the
    plan never reaches it, a last-year marker -1."""

    n: int
    first_benefit: int
    full_benefit: int
    first_rmd: int
    last_wages: int
    last_penalty: int
    first_survivor: int

    def get(self, marker: MarkerId) -> int:
        return getattr(self, marker)

    def reached(self, marker: MarkerId) -> bool:
        value = self.get(marker)
        return value >= 0 if marker in LAST_MARKERS else value < self.n


@dataclass(frozen=True)
class PhaseSpan:
    """A phase as plan-year indexes ``start`` to ``stop`` (exclusive). ``part_year`` is
    the index of a one-year partial-benefit phase told with this one."""

    phase_id: PhaseId
    start: int
    stop: int
    settled_by: SettledBy = "both"
    part_year: int | None = None


def markers(rows: Sequence[TaxYear]) -> Markers:
    n = len(rows)
    benefit = [r.social_security for r in rows]
    highest = max(benefit, default=0.0)

    def first(test) -> int:
        return next((i for i, r in enumerate(rows) if test(i, r)), n)

    def last(test) -> int:
        return max((i for i, r in enumerate(rows) if test(i, r)), default=-1)

    return Markers(
        n=n,
        first_benefit=first(lambda i, r: r.social_security > CENT),
        full_benefit=first(
            lambda i, r: highest > CENT and r.social_security >= highest - BENEFIT_TOL
        ),
        first_rmd=first(lambda i, r: r.rmd > CENT),
        last_wages=last(lambda i, r: r.wages is not None and r.wages > CENT),
        last_penalty=last(lambda i, r: bool(r.pretax_penalty_applies)),
        first_survivor=first(lambda i, r: len(r.ages) > 1 and None in r.ages),
    )


def combined(base: Markers, optimized: Markers) -> Markers:
    """The earlier of the two plans' markers: the earlier first year, the later last
    year (both plans' working and penalty years)."""
    values = {
        m: (max if m in LAST_MARKERS else min)(base.get(m), optimized.get(m)) for m in MARKERS
    }
    return Markers(n=base.n, **values)


def label_years(m: Markers) -> list[PhaseId]:
    """Each year's phase, by the precedence: last ten years, survivor years, early RMD
    years, working years, penalty years, full-benefit, partial-benefit, pre-Social
    Security. The order among the reserved phases is provisional."""
    late = max(m.n - 10, 0)
    labels: list[PhaseId] = []
    for i in range(m.n):
        if i >= late:
            labels.append("last_ten")
        elif i >= m.first_survivor:
            labels.append("survivor")
        elif i >= m.first_rmd:
            labels.append("early_rmd")
        elif i <= m.last_wages:
            labels.append("working")
        elif i <= m.last_penalty:
            labels.append("penalty")
        elif i >= m.full_benefit:
            labels.append("full_benefit")
        elif i >= m.first_benefit:
            labels.append("partial_benefit")
        else:
            labels.append("pre_ss")
    return labels


def check_agree(base: Sequence[TaxYear], optimized: Sequence[TaxYear]) -> None:
    """The two plans' rows must agree on the calendar year, the ages and the need in
    every year: those are inputs, not decisions."""
    if not base or not optimized:
        raise PhaseInputError("a plan has no yearly rows")
    if len(base) != len(optimized):
        raise PhaseInputError(
            f"the two plans' rows cover different numbers of years ({len(base)} and "
            f"{len(optimized)})"
        )
    for i, (b, o) in enumerate(zip(base, optimized, strict=True)):
        if b.plan_year != i or o.plan_year != i:
            raise PhaseInputError(f"the rows are not in plan-year order at row {i}")
        for field in ("year", "ages", "need"):
            if getattr(b, field) != getattr(o, field):
                raise PhaseInputError(
                    f"the two plans' rows differ on {field} in plan year {i}: "
                    f"{getattr(b, field)!r} and {getattr(o, field)!r}"
                )


def cut(
    base: Sequence[TaxYear], optimized: Sequence[TaxYear], *, merge: bool = True
) -> list[PhaseSpan]:
    """The phases of both plans' years, in time order. With ``merge``, a one-year
    partial-benefit phase that opens at the first benefit is told with the phase after
    it, when there is one and it is not a reserved phase (the benefit's first year is a
    part year). A partial-benefit phase cut short by a reserved phase, at either end,
    stays its own phase."""
    mb, mo = markers(base), markers(optimized)
    m = combined(mb, mo)
    labels = label_years(m)
    spans: list[PhaseSpan] = []
    start = 0
    for i in range(1, len(labels) + 1):
        if i == len(labels) or labels[i] != labels[start]:
            phase_id = labels[start]
            spans.append(PhaseSpan(phase_id, start, i, _settled_by(phase_id, start, mb, mo, m)))
            start = i
    if not merge:
        return spans
    out: list[PhaseSpan] = []
    i = 0
    while i < len(spans):
        span = spans[i]
        if (
            span.phase_id == "partial_benefit"
            and span.stop - span.start == 1
            and span.start == m.first_benefit
            and i + 1 < len(spans)
            and spans[i + 1].phase_id not in RESERVED
        ):
            after = spans[i + 1]
            out.append(
                PhaseSpan(after.phase_id, span.start, after.stop, span.settled_by, span.start)
            )
            i += 2
        else:
            out.append(span)
            i += 1
    return out


def differs(
    base: Sequence[TaxYear], optimized: Sequence[TaxYear], spans: Sequence[PhaseSpan]
) -> dict[int, list[tuple[MarkerId, int | None, int | None]]]:
    """The markers whose years differ between the plans, as calendar years (None where a
    plan never reaches it), keyed by the index of the phase that holds the earlier
    year."""
    mb, mo = markers(base), markers(optimized)
    out: dict[int, list[tuple[MarkerId, int | None, int | None]]] = {}
    for marker in MARKERS:
        b, o = mb.get(marker), mo.get(marker)
        if b == o:
            continue
        reached = [v for v, ms in ((b, mb), (o, mo)) if ms.reached(marker)]
        at = min(reached)
        where = next(k for k, s in enumerate(spans) if s.start <= at < s.stop)
        out.setdefault(where, []).append(
            (
                marker,
                base[b].year if mb.reached(marker) else None,
                optimized[o].year if mo.reached(marker) else None,
            )
        )
    return out


def _settled_by(phase_id: PhaseId, start: int, mb: Markers, mo: Markers, m: Markers) -> SettledBy:
    """Which plan's marker opened a phase: ``both`` when they agree, and for a phase
    opened by the plan's first year, its last ten years, or the end of the working or
    penalty years."""
    marker = OPENED_BY.get(phase_id)
    if start == 0 or marker is None or start != m.get(marker):
        return "both"
    b, o = mb.get(marker), mo.get(marker)
    if b == o:
        return "both"
    return "base" if b == start else "optimized"
