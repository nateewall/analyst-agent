"""The links on the path outcomes, and the path tests.

Read from both plans' `SimulatedPaths` and the metrics each simulation reports, in this
order: ``success_paths`` (success differs by the paths one plan funds and the other
does not), ``severity_mix`` (what severity, a median over failing paths, is made of),
``stress_arithmetic`` for each stress risk (success without the stress less success
under it, on the stress paths), then a ``path_tax`` test for each group of paths
(grade ``pattern``). The first three are exact; ``path_tax`` reads the simulator's
per-path tax and savings (`engines.base.PathTrace`) where it kept them, and with no
trace states the count of paths alone.

The path tests read each path at the year the plan that fails it first falls short
(the earlier of the two on paths both plans fail): the tax each plan had paid before
that year, and what the plan that funds the path still held at its start. The
statement is that the failing plan (on paths both fail, the optimized plan) had paid
more, by more than the dollar floor. A path short in the plan's first year has paid
nothing before it on either plan, so it never holds there.
"""

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING

import numpy as np

from ..contracts import Link, PathEvidence, PathRow, SimulatedPaths, TaxYear
from ..contracts.phases import PathGroup
from . import rules

if TYPE_CHECKING:
    from ..engines.base import PathTrace


class _Plan:
    """One plan's path outcomes as arrays."""

    def __init__(self, paths: SimulatedPaths, metrics: Mapping[str, float]):
        self.paths, self.metrics = paths, metrics
        self.funded = np.array([f is None for f in paths.first_short_plan_year], dtype=bool)
        self.first = np.array(
            [-1 if f is None else f for f in paths.first_short_plan_year], dtype=int
        )
        self.cut = np.asarray(paths.shortfall, dtype=float)

    def reproduces(self, metric: str, value: float) -> bool:
        reported = self.metrics.get(metric)
        return reported is not None and abs(reported - value) <= rules.METRIC_TOL

    def median_cut(self) -> float:
        failing = self.cut[~self.funded]
        return float(np.median(failing)) if failing.size else 0.0


def _with_metrics(terms: dict[str, float], name: str, metric: str, *plans: _Plan) -> None:
    for subject, plan in zip(("base", "optimized"), plans, strict=True):
        if metric in plan.metrics:
            terms[f"{name}_{subject}"] = plan.metrics[metric]


def success_paths(base: _Plan, optimized: _Plan) -> Link:
    """Success differs by the paths one plan funds and the other does not. It passes
    when each plan's funded share is its probability of success."""
    n = len(base.funded)
    funded_b, funded_o = int(base.funded.sum()), int(optimized.funded.sum())
    only_b = int((base.funded & ~optimized.funded).sum())
    only_o = int((~base.funded & optimized.funded).sum())
    terms = {
        "paths": float(n),
        "funded_base": float(funded_b),
        "funded_optimized": float(funded_o),
        "only_base": float(only_b),
        "only_optimized": float(only_o),
        "both_fail": float((~base.funded & ~optimized.funded).sum()),
    }
    _with_metrics(terms, "success", "probability_of_success", base, optimized)
    passed = (
        funded_o - funded_b == only_o - only_b
        and base.reproduces("probability_of_success", funded_b / n)
        and optimized.reproduces("probability_of_success", funded_o / n)
    )
    return Link(
        link_id="success_paths",
        grade="exact",
        phase_id=None,
        terms=terms,
        passed=passed,
        because=passed,
    )


def severity_mix(base: _Plan, optimized: _Plan) -> Link | None:
    """Severity is the median cut over a plan's failing paths. The optimized plan funds
    paths the base plan fails whose cuts were under the base plan's median, so the paths
    left are deeper; on the paths both plans fail, one figure against the other (the
    like-for-like figures).

    Tested where some path fails on either plan. It passes when some path fails on both,
    every path only the optimized plan funds has a base cut under the base median, and
    each median is the plan's severity. "Because" when some such path exists, severity
    rose, and two figures each carry at least half the rise: the mix, what funding those
    paths alone does to the base plan's severity (the base median on the paths both fail
    less the base median), and the rise left with the paths the optimized plan newly
    fails set aside (its median on the paths both fail less the base median). So a rise
    from newly failed paths is never put down to the mix, even where the paths both fail
    are shallower on the optimized plan."""
    if base.funded.all() and optimized.funded.all():
        return None
    gained = ~base.funded & optimized.funded
    lost = base.funded & ~optimized.funded
    both = ~base.funded & ~optimized.funded
    median_b, median_o = base.median_cut(), optimized.median_cut()
    under = int((base.cut[gained] < median_b).sum())
    terms = {
        "only_optimized": float(gained.sum()),
        "only_base": float(lost.sum()),
        "under_base_median": float(under),
        "base_median": median_b,
        "optimized_median": median_o,
        "both_fail": float(both.sum()),
    }
    if both.any():
        terms["like_base"] = float(np.median(base.cut[both]))
        terms["like_optimized"] = float(np.median(optimized.cut[both]))
    _with_metrics(terms, "severity", "shortfall_severity", base, optimized)
    passed = (
        bool(both.any())
        and under == int(gained.sum())
        and base.reproduces("shortfall_severity", median_b)
        and optimized.reproduces("shortfall_severity", median_o)
    )
    rise = median_o - median_b
    because = (
        passed
        and bool(gained.any())
        and round(rise, 9) > 0.0
        and rules.carries(terms["like_base"] - median_b, rise)
        and rules.carries(terms["like_optimized"] - median_b, rise)
    )
    return Link(
        link_id="severity_mix",
        grade="exact",
        phase_id=None,
        terms=terms,
        passed=passed,
        because=because,
    )


def stress_arithmetic(metric: str, base: _Plan, optimized: _Plan) -> Link | None:
    """A stress risk (``about``) is success without the stress less success under it, on
    the stress paths, with the funded counts. It passes when the counts give each plan's
    reported risk. Tested where both plans report the stress on their stress paths."""
    key = rules.STRESSES[metric]
    k = base.paths.stress_paths
    if not k or key not in base.paths.stress_funded or key not in optimized.paths.stress_funded:
        return None
    terms = {"stress_paths": float(k)}
    passed = True
    for subject, plan in (("base", base), ("optimized", optimized)):
        unstressed = int(plan.funded[:k].sum())
        stressed = int(sum(plan.paths.stress_funded[key]))
        terms[f"unstressed_{subject}"] = float(unstressed)
        terms[f"stressed_{subject}"] = float(stressed)
        # As the engine computes it: two shares subtracted, not a difference of counts.
        passed = passed and plan.reproduces(metric, unstressed / k - stressed / k)
    _with_metrics(terms, "risk", metric, base, optimized)
    return Link(
        link_id="stress_arithmetic",
        grade="exact",
        phase_id=None,
        about=metric,
        terms=terms,
        passed=passed,
        because=passed,
    )


def _test(
    group: PathGroup,
    chosen: np.ndarray,
    at: np.ndarray,
    traces: "tuple[PathTrace, PathTrace] | None",
    rows: Sequence[TaxYear],
) -> PathEvidence:
    """The statement on the ``chosen`` paths, each read at year ``at``."""
    paths = np.flatnonzero(chosen)
    at = at[paths]
    n = int(paths.size)
    found: dict = {"group": group, "paths": n}
    if traces is not None:
        tax_b = traces[0].tax_to_date[paths, at]
        tax_o = traces[1].tax_to_date[paths, at]
        held_b = traces[0].savings[paths, at]
        held_o = traces[1].savings[paths, at]
        # The plan said to have paid more is the one that fails the path (on paths both
        # fail, the optimized plan); the one that funds it holds the savings.
        extra, held = {
            "only_base": (tax_o - tax_b, held_b),
            "only_optimized": (tax_b - tax_o, held_o),
            "both_fail": (tax_o - tax_b, None),
        }[group]
        holds = int((np.round(extra, 9) > rules.DOLLAR_FLOOR).sum())
        found.update(
            holds=holds,
            pattern=rules.pattern(holds, n),
            extra_least=float(extra.min()),
            extra_median=float(np.median(extra)),
            extra_most=float(extra.max()),
        )
        if held is not None:
            found.update(
                held_least=float(held.min()),
                held_median=float(np.median(held)),
                held_most=float(held.max()),
            )
    if group == "only_base":
        found["rows"] = tuple(
            PathRow(
                path=int(p),
                plan_year=int(f),
                year=rows[int(f)].year,
                **(
                    {}
                    if traces is None
                    else {
                        "tax_before_base": float(tax_b[i]),
                        "tax_before_optimized": float(tax_o[i]),
                        "held_base": float(held_b[i]),
                        "held_optimized": float(held_o[i]),
                    }
                ),
            )
            for i, (p, f) in enumerate(zip(paths, at, strict=True))
        )
    return PathEvidence(**found)


def path_tax(evidence: PathEvidence) -> Link:
    """The ``path_tax`` link on one group's evidence: a pattern only on enough paths and
    over half of them, and never a cause word."""
    terms = {"paths": float(evidence.paths)}
    if evidence.holds is not None:
        terms["holds"] = float(evidence.holds)
    return Link(
        link_id="path_tax",
        grade="pattern",
        phase_id=None,
        about=evidence.group,
        terms=terms,
        passed=evidence.pattern,
    )


def path_links(
    base: SimulatedPaths | None,
    optimized: SimulatedPaths | None,
    metrics: tuple[Mapping[str, float], Mapping[str, float]],
    traces: "tuple[PathTrace | None, PathTrace | None]",
    rows: Sequence[TaxYear],
) -> tuple[tuple[Link, ...], tuple[PathEvidence, ...]]:
    """The links on both plans' path outcomes and the path tests' evidence, or nothing
    when either plan has none. ``rows`` are the base plan's, for the calendar years. A
    trace counts only when both plans have one."""
    if base is None or optimized is None:
        return (), ()
    b, o = _Plan(base, metrics[0]), _Plan(optimized, metrics[1])
    found = [success_paths(b, o)]
    mix = severity_mix(b, o)
    if mix is not None:
        found.append(mix)
    for metric in rules.STRESSES:
        stress = stress_arithmetic(metric, b, o)
        if stress is not None:
            found.append(stress)

    read = None if traces[0] is None or traces[1] is None else (traces[0], traces[1])
    groups: list[tuple[PathGroup, np.ndarray, np.ndarray]] = [
        ("only_base", b.funded & ~o.funded, o.first),
        ("only_optimized", ~b.funded & o.funded, b.first),
    ]
    if mix is not None and _deeper(mix):
        groups.append(("both_fail", ~b.funded & ~o.funded, np.minimum(b.first, o.first)))
    evidence = tuple(
        _test(group, chosen, at, read, rows) for group, chosen, at in groups if chosen.any()
    )
    return (*found, *(path_tax(e) for e in evidence)), evidence


def _deeper(mix: Link) -> bool:
    """Whether severity reads larger and, on the paths both plans fail, deeper, both as
    the figures show."""
    t = mix.terms
    if "like_base" not in t:
        return False
    larger = rules.shows("percent", "lower", t["base_median"], t["optimized_median"])
    like = rules.shows("percent", "lower", t["like_base"], t["like_optimized"])
    return larger == like == "worse"
