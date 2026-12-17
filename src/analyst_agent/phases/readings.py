"""What each metric reading is said as, and with what (the spec's "When a metric reads
worse"). Read from a comparison's metrics, links and path evidence; nothing here is
logged, and the packet reads it from build step 5.

A metric shows better, worse or the same by its two displays, as today's packet reads
it. What the reply says differs by metric:

- **Probability of success** and **median net to heirs** read better or worse as they
  show. Lower success is said with the paths only the base plan funds
  (``success_paths``) and the path test on them.
- **Shortfall severity** reads larger or smaller, never worse. Larger is said with the
  like-for-like figures (``severity_mix``): where it is not deeper on the paths both
  plans fail, the mix is its cause; where it is, the path test on those paths, as a
  pattern only on enough of them.
- **Sustainable spending** reads lower or higher only by more than its floor, else
  about the same. No test separates the plans where it fell, so lower ends with the
  no-cause sentence.
- **A stress risk** reads larger or smaller as it shows, with the funded counts
  (``stress_arithmetic``). It is worse only when the optimized plan funds fewer paths
  under the stress, whatever it shows; smaller with no more paths funded under the
  stress (only because success without it fell) is never said as an improvement.

``cause`` says what follows a must-say reading's figures: ``exact``, a passed exact link
gives it; ``pattern``, path facts with a pattern; ``none``, the claim ends with the
no-cause sentence (the counts may still be stated).
"""

from dataclasses import dataclass
from typing import Literal

from ..contracts import Comparison, Link, MetricChange, PathEvidence
from ..contracts.phases import Moved
from . import rules

Cause = Literal["exact", "pattern", "none"]


@dataclass(frozen=True)
class Reading:
    metric: str
    shows: rules.Shown
    reads: str
    worse: bool
    must_say: bool
    improvement: bool
    cause: Cause | None = None
    links: tuple[Link, ...] = ()
    evidence: tuple[PathEvidence, ...] = ()


@dataclass(frozen=True)
class Lifetime:
    """Lifetime tax against the estate: higher lifetime tax is said with the estate line
    only when the estate gain after heirs' tax exceeds the extra tax (``estate_covers``;
    None when lifetime tax is not higher or there is no estate)."""

    moved: Moved
    extra_tax: float
    estate_gain: float | None
    estate_covers: bool | None


def readings(comparison: Comparison) -> tuple[Reading, ...]:
    """Every metric's reading, in the comparison's order."""
    plan_links = {(k.link_id, k.about): k for k in comparison.links if k.phase_id is None}
    evidence = {e.group: e for e in comparison.path_evidence}
    return tuple(_reading(m, plan_links, evidence) for m in comparison.metrics)


def lifetime(comparison: Comparison) -> Lifetime | None:
    roll = comparison.rollup
    if roll is None:
        return None
    tax = roll.lifetime_tax
    extra = tax.optimized - tax.base
    estate = roll.estate_after_heirs_tax
    gain = None if estate is None else estate.optimized - estate.base
    covers = None if gain is None or tax.moved != "higher" else gain > extra
    return Lifetime(moved=tax.moved, extra_tax=extra, estate_gain=gain, estate_covers=covers)


def _reading(
    m: MetricChange,
    plan_links: dict[tuple[str, str | None], Link],
    evidence: dict[str, PathEvidence],
) -> Reading:
    shown = rules.shows(m.unit, m.better, m.base, m.optimized)
    if m.metric == "probability_of_success":
        return _success(m, shown, plan_links.get(("success_paths", None)), evidence)
    if m.metric == "shortfall_severity":
        return _severity(m, shown, plan_links.get(("severity_mix", None)), evidence)
    if m.metric == "sustainable_spending":
        return _spending(m, shown)
    if m.metric in rules.STRESSES:
        return _stress(m, shown, plan_links.get(("stress_arithmetic", m.metric)))
    worse = shown == "worse"
    return Reading(
        metric=m.metric,
        shows=shown,
        reads=shown,
        worse=worse,
        must_say=worse,
        improvement=shown == "better",
        cause="none" if worse else None,
    )


def _success(
    m: MetricChange, shown: rules.Shown, link: Link | None, evidence: dict[str, PathEvidence]
) -> Reading:
    links = (link,) if link is not None and link.passed else ()
    group = {"worse": "only_base", "better": "only_optimized"}.get(shown)
    found = tuple(e for e in (evidence.get(group),) if e is not None) if group else ()
    worse = shown == "worse"
    return Reading(
        metric=m.metric,
        shows=shown,
        reads=shown,
        worse=worse,
        must_say=worse,
        improvement=shown == "better",
        cause=("exact" if links else "none") if worse else None,
        links=links,
        evidence=found,
    )


def _severity(
    m: MetricChange, shown: rules.Shown, link: Link | None, evidence: dict[str, PathEvidence]
) -> Reading:
    reads = {"worse": "larger", "better": "smaller", "same": "same"}[shown]
    alike = link is not None and "like_base" in link.terms
    links = (link,) if alike else ()
    cause: Cause | None = None
    found: tuple[PathEvidence, ...] = ()
    if shown == "worse":
        deeper = alike and (
            rules.shows("percent", "lower", link.terms["like_base"], link.terms["like_optimized"])
            == "worse"
        )
        if deeper:
            both = evidence.get("both_fail")
            found = () if both is None else (both,)
            cause = "pattern" if both is not None and both.pattern else "none"
        else:
            cause = "exact" if alike and link.passed and link.because else "none"
    return Reading(
        metric=m.metric,
        shows=shown,
        reads=reads,
        worse=False,
        must_say=shown == "worse",
        improvement=shown == "better",
        cause=cause,
        links=links,
        evidence=found,
    )


def _spending(m: MetricChange, shown: rules.Shown) -> Reading:
    moved = rules.moved(m.base, m.optimized, rules.SPENDING_FLOOR)
    lower = moved == "lower"
    return Reading(
        metric=m.metric,
        shows=shown,
        reads={"lower": "lower", "higher": "higher", "same": "about the same"}[moved],
        worse=lower,
        must_say=lower,
        improvement=moved == "higher",
        cause="none" if lower else None,
    )


def _stress(m: MetricChange, shown: rules.Shown, link: Link | None) -> Reading:
    counted = link is not None and link.passed
    fewer = more = False
    if counted:
        fewer = link.terms["stressed_optimized"] < link.terms["stressed_base"]
        more = link.terms["stressed_optimized"] > link.terms["stressed_base"]
    must_say = shown == "worse" or fewer
    return Reading(
        metric=m.metric,
        shows=shown,
        reads={"worse": "larger", "better": "smaller", "same": "same"}[shown],
        worse=fewer,
        must_say=must_say,
        improvement=shown == "better" and (more if counted else True),
        cause=("exact" if counted else "none") if must_say else None,
        links=(link,) if counted else (),
    )
