"""The claims contract: code turns the comparison into a locked list of typed claims.

The agent never composes a figure or a conclusion. Every figure here comes from a run
record and carries its run ID. Each claim is tagged must-say, may-say or never-say,
and the model may only word them.

What the explanation must say, every time:

- how the plan holds up after optimization, against the base plan (the headline);
- for every weakness found on either plan: whether it was resolved, remains or is
  new, and by how much it changed;
- which weaknesses remain under the optimized plan, or that none does;
- every metric that is worse than under the base plan;
- how often a planned withdrawal or conversion could not be funded, when above zero;
- the number of market paths behind the figures.
"""

from ..contracts import (
    Claim,
    ClaimKind,
    Comparison,
    ExplanationPacket,
    Figure,
    MetricChange,
    Tag,
    WeaknessChange,
)
from ..formatting import pct, show, show_change
from ..placeholders import MARKET_SETS, PROTECTED_TERMS

# Decided 2026-11-25: a must-say claim whenever the rate is above zero.
UNFUNDED_TAG: Tag = "must_say"
# Costs on metrics the optimizer did not lead with are noted. No threshold yet.
METRIC_WORSE_TAG: Tag = "must_say"


class _Packet:
    def __init__(self) -> None:
        self.claims: list[Claim] = []

    def add(
        self,
        kind: ClaimKind,
        tag: Tag,
        statement: str,
        figures: list[Figure] | tuple[Figure, ...] = (),
        anchors: tuple[str, ...] | None = None,
        headline: bool = False,
    ) -> None:
        self.claims.append(
            Claim(
                claim_id=f"c{len(self.claims) + 1}",
                kind=kind,
                tag=tag,
                statement=statement,
                figures=tuple(figures),
                anchors=tuple(f.display for f in figures) if anchors is None else anchors,
                headline=headline,
            )
        )


def _metric_figures(change: MetricChange) -> tuple[Figure, Figure]:
    optimized = Figure(
        name=change.metric,
        value=change.optimized,
        unit=change.unit,
        display=show(change.unit, change.optimized),
        run_id=change.optimized_run_id,
    )
    base = Figure(
        name=f"{change.metric}_base",
        value=change.base,
        unit=change.unit,
        display=show(change.unit, change.base),
        run_id=change.base_run_id,
    )
    return optimized, base


def _weakness_claim(packet: _Packet, change: WeaknessChange) -> None:
    label = change.label
    figures: list[Figure] = []
    if change.base is not None:
        figures.append(
            Figure(
                name=f"{change.weakness_id}_base",
                value=change.base.value,
                unit=change.unit,
                display=show(change.unit, change.base.value),
                run_id=change.base_run_id,
            )
        )
    if change.optimized is not None:
        figures.append(
            Figure(
                name=change.weakness_id,
                value=change.optimized.value,
                unit=change.unit,
                display=show(change.unit, change.optimized.value),
                run_id=change.optimized_run_id,
            )
        )
    if change.improvement is not None and abs(change.improvement) > 1e-9:
        figures.append(
            Figure(
                name=f"{change.weakness_id}_change",
                value=change.improvement,
                unit=change.unit,
                display=show_change(change.unit, change.improvement),
                run_id=change.optimized_run_id,
            )
        )

    if change.base is not None and change.optimized is not None:
        before, after = figures[0].display, figures[1].display
        if len(figures) == 3:
            moved = figures[2].display
            how = (
                f"It improved from {before} to {after}, {moved} better."
                if change.improvement > 0
                else f"It got worse, from {before} to {after}, {moved} worse."
            )
        else:
            how = f"It is unchanged at {after}."
    elif change.optimized is not None:
        how = f"It measures {figures[0].display} under the optimized plan."
    else:
        how = f"It measured {figures[0].display} under the base plan."

    verdict = {
        "resolved": "resolved",
        "remaining": "still present",
        "new": "new under the optimized plan",
    }[change.status]
    packet.add(
        "weakness",
        "must_say",
        f"{label}: {verdict}. {how}",
        figures,
        anchors=(label, *(f.display for f in figures)),
    )


def build_packet(
    comparison: Comparison, *, request_id: str, packet_id: str, market_set: str
) -> ExplanationPacket:
    packet = _Packet()

    # The headline: how the plan holds up, optimized against base. Both engines.
    primary = comparison.metric(comparison.primary_metric)
    optimized, base = _metric_figures(primary)
    packet.add(
        "headline",
        "must_say",
        f"The optimized plan's {primary.label} is {optimized.display}, against "
        f"{base.display} for the base plan.",
        [optimized, base],
        headline=True,
    )
    packet.add(
        "recommendation",
        "must_say",
        "The optimizer re-solved the plan's yearly contributions, conversions and withdrawals.",
    )

    # Every weakness found on either plan, with how much it changed.
    reported = comparison.with_status("resolved", "remaining", "new")
    for change in reported:
        _weakness_claim(packet, change)

    remaining = comparison.with_status("remaining", "new")
    if remaining:
        labels = tuple(w.label for w in remaining)
        packet.add(
            "remaining_weaknesses",
            "must_say",
            "Still present under the optimized plan: " + ", ".join(labels) + ".",
            anchors=labels,
        )
    else:
        packet.add(
            "remaining_weaknesses",
            "must_say",
            "No weakness the library checks remains under the optimized plan.",
            anchors=(),
        )

    # Every other metric that got worse is must-say; the ones that got better may be said.
    better: list[MetricChange] = []
    for change in comparison.metrics:
        if change.metric == comparison.primary_metric:
            continue
        if change.direction == "worse":
            now, before = _metric_figures(change)
            packet.add(
                "metric_worse",
                METRIC_WORSE_TAG,
                f"{change.label.capitalize()} is worse than under the base plan: "
                f"{now.display} against {before.display}.",
                [now, before],
            )
        elif change.direction == "better":
            better.append(change)
    if better:
        figures: list[Figure] = []
        parts = []
        for change in better:
            now, before = _metric_figures(change)
            figures += [now, before]
            parts.append(f"{change.label} ({now.display} against {before.display})")
        packet.add(
            "metric_better",
            "may_say",
            "Also better than under the base plan: " + ", ".join(parts) + ".",
            figures,
        )

    if comparison.unfunded_rate > 0:
        rate = Figure(
            name="unfunded_rate",
            value=comparison.unfunded_rate,
            unit="percent",
            display=pct(comparison.unfunded_rate),
            run_id=comparison.unfunded_run_id,
        )
        packet.add(
            "unfunded",
            UNFUNDED_TAG,
            f"On {rate.display} of simulated paths a planned withdrawal or conversion could "
            "not be funded as planned.",
            [rate],
        )

    path_count = MARKET_SETS[market_set].paths
    paths = Figure(
        name="paths",
        value=path_count,
        unit="count",
        display=f"{path_count:,}",
        run_id=primary.optimized_run_id,
    )
    packet.add(
        "disclosure",
        "must_say",
        f"These figures are modeled on {paths.display} simulated market paths.",
        [paths],
    )
    packet.add(
        "protected",
        "never_say",
        "Protected assumptions are never disclosed.",
        anchors=PROTECTED_TERMS,
    )
    return ExplanationPacket(
        packet_id=packet_id,
        request_id=request_id,
        plan_id=comparison.plan_id,
        claims=tuple(packet.claims),
    )
