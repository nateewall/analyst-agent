"""The claims contract: code turns the comparison into a locked list of typed claims.

The agent never composes a figure or a conclusion. Every figure here comes from a run
record and carries its run ID. Each claim is tagged must-say, may-say or never-say,
and the model may only word them.

What the explanation must say, every time:

- how the plan holds up after optimization, against the base plan (the headline);
- the spending need both plans are judged at, when the optimizer reports one, and for
  a plan that cannot fund its stated need, that it cannot, with the most it can fund;
- what the optimizer re-solved, and what for;
- for every weakness found on either plan: whether it was resolved, remains or is
  new, what its value measures when the library says, and how much it changed or that
  it is the same on both plans;
- which weaknesses remain under the optimized plan, or that none does;
- every metric that is worse than under the base plan, when its two figures show
  differently, with each figure's plan and what the metric is;
- how often a planned withdrawal or conversion could not be funded, when above zero;
- the number of market paths behind the figures.

Metrics that got better are may-say, and so are the options an advisor may explore
beside a weakness still present or new, none of them modeled. No yearly row reaches a
claim: the weakness rules read the rows, and the claims read only their measures.

Each claim also carries what the output guard reads: its label, status, direction (by
the figures as they show), each figure's role, and phrases the wording must or must not
hold. None of that reaches the model.

The code-written words pass the guard by construction. A library's words on a measure
(`WeaknessMeasure.text`) that the guard would block in their claim are left out, and the
claim says what it says for a library with no words.
"""

import re

from ..contracts import (
    Claim,
    ClaimKind,
    Comparison,
    ExplanationPacket,
    Figure,
    FigureRole,
    MetricChange,
    Requirement,
    RunRecord,
    Tag,
    WeaknessChange,
    WeaknessText,
)
from ..formatting import pct, show, show_change
from ..placeholders import MARKET_SETS, METRICS, PROTECTED_TERMS
from .guard import output_guard

# The version of the claims this module writes (packet 1), on the manifest of a run
# whose engines name no replay rules (`manifest.build_manifest`). Raise it whenever the
# same comparison would give a different packet. 1 is the packet of MVP1 step 5.
PACKET_VERSION = "1"

# Decided 2026-11-25: a must-say claim whenever the rate is above zero.
UNFUNDED_TAG: Tag = "must_say"
# Costs on metrics the optimizer did not lead with are noted, whenever their two
# figures show differently. No size yet.
METRIC_WORSE_TAG: Tag = "must_say"

# Phrase families a wording must hold (placeholders, with the vocabulary table): regular
# expressions on the output guard's canonical form of the text.
CONVERTS = r"\bconver(?:t|ts|ted|ting|sion|sions)\b"
WITHDRAWS = r"\bwithdr(?:aw|aws|awal|awals|ew|awn|awing)\b|\bdraws?\b|\bdrawdowns?\b"
ESTATE = r"\b(?:estate|heirs?|bequests?|legacy|inheritance)\b"
SPENDING = (
    r"\b(?:most|highest|maximum|maximi[sz]e[sd]?|largest|greatest|max)\b[^.;]{0,40}"
    r"\bspend(?:ing|s)?\b|\bspend(?:ing)?\b[^.;]{0,25}\b(?:as much as|as high as)\b"
)
CANNOT_FUND = (
    r"\b(?:cannot|can ?not|can't|unable|not able|isn't able|is not able|falls? short|short of|"
    r"too (?:high|large|much)|more than (?:it|the plan|this plan|they) can|beyond what|"
    r"out of reach|not enough|underfunded|unaffordable)\b"
    r"|\b(?:does not|doesn't|did not|didn't)\s+(?:\w+\s+){0,2}?(?:fund|cover|meet|afford|"
    r"reach)\w*\b|\bexceeds?\s+(?:\w+\s+){0,2}?what (?:it|the plan|this plan) can\b"
)
# A need said not to be funded: forbidden in the sentence that gives a funded need, and
# in the next when it points back to it ("That is more than the plan can fund").
SHORT_WORDS = (
    r"\b(?:cannot|can ?not|can't|unable|not able|isn't able|is not able|falls? short|short of|"
    r"more than (?:it|the plan|this plan|they) can|beyond what|out of reach|not enough|"
    r"underfunded|unaffordable|struggl\w+)\b"
    r"|\b(?:does not|doesn't|did not|didn't)\s+(?:\w+\s+){0,2}?(?:fund|cover|meet|afford)\w*\b"
)
POINTS_BACK = r"(?:that|this|it|which|such|the plan)\b"
# A sentence that names the need, anywhere in the text ("Even so, the plan falls short of
# its need"), unless it is about market paths: the shortfall-risk meaning says the plan
# cannot fund its spending on some paths, which is true of a funded plan.
NAMES_NEED = (
    r"^(?![\s\S]*\bpaths?\b)[\s\S]*\b(?:stated|spending|its|the|their|your|this|that|"
    r"household's|plan's)\s+need\b"
)
NONE_REMAIN = (
    r"\b(?:no|none)\b[^.;]{0,60}\b(?:remains?|remaining|left|(?:still )?present|outstanding)\b"
    r"|\bnothing\b[^.;]{0,40}\b(?:remains?|left|still present)\b"
    r"|\b(?:all|every|each)\b[^.;]{0,40}\b(?:weakness|weaknesses)\b[^.;]{0,40}"
    r"\b(?:resolved|cleared|dealt with|taken care of|fixed)\b"
    r"|\bclears?\b[^.;]{0,20}\b(?:every|all|each)\b[^.;]{0,20}\bweakness"
)
# Said of the weaknesses as a whole: none left. Forbidden while one remains.
NONE_LEFT = (
    r"\b(?:no|none of (?:the|its|these|those|them))\s+(?!other\b|further\b|more\b)"
    r"(?:[\w'-]+\s+){0,3}?weakness(?:es)?\b[^.;]{0,50}?\b(?:remains?|remaining|left|present|"
    r"outstanding)\b|\bnone\s+(?:remains?|is left|are left|is present|are present)\b"
    r"|\bnothing\s+(?:remains|is left)\b|(?<!not )\b(?:all|every|each)\s+(?:of\s+)?(?:the\s+)?"
    r"(?:[\w'-]+\s+){0,3}?weakness(?:es)?\b(?:\s+(?:the library checks|of the plan))?\s+"
    r"(?:were|was|are|is|have been|has been|got)\s+(?:\w+\s+)?(?:resolved|cleared|fixed|"
    r"eliminated|removed|addressed|gone)\b|\bclears?\s+(?:all|every|each)\s+(?:\w+\s+){0,2}"
    r"weakness"
)

# What the optimizer solved for (`OptimizeResult.objective`): the words, and the phrase
# family the wording must keep in the sentence that says it converts.
OBJECTIVES = {
    "maxBequest": ("to leave the largest estate after tax", ESTATE),
    "maxSpending": ("for the most the plan can spend each year", SPENDING),
}
# Said after the estate objective when the plan funds its stated need.
AT_NEED = " at the plan's stated need"
LEAD = "The optimizer re-solved the plan's yearly Roth conversions and withdrawals"
# Said when a verdict turned on a value that shows the same, if the library gives no words.
SAME_TURNED = "Its value shows the same on both plans; only its verdict changed."
VERDICT = {
    "resolved": "resolved",
    "remaining": "still present",
    "new": "new under the optimized plan",
}

# The claims code's own words for each metric: one clause, true under the placeholder
# definitions and the replay's. Said after a must-say worse metric.
METRIC_MEANINGS = {
    "probability_of_success": "the share of market paths on which the planned spending is funded",
    "shortfall_severity": "how deep the shortfall runs on the paths that fall short",
    "sustainable_spending": (
        "a cautious estimate of the yearly spending the plan can fund across the market paths"
    ),
    "median_net_to_heirs": "the median estate left to heirs after tax at the end of the plan",
    "healthcare_risk": (
        "how far the probability of success drops when Medicare premiums rise faster"
    ),
    "early_retirement_risk": (
        "how far the probability of success drops when stock returns are poor in the plan's "
        "first years"
    ),
    "inflation_risk": "how far the probability of success drops when inflation runs higher",
}


def literal(phrase: str) -> str:
    """A regular expression for ``phrase`` as a whole word or words."""
    return r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"


def anchor_of(figure: Figure) -> str:
    """The text the guard requires for a figure: its display, less a trailing " a year"."""
    if figure.unit == "dollars_per_year" and figure.display.endswith(" a year"):
        return figure.display[: -len(" a year")]
    return figure.display


def shown_direction(better: str, base: Figure, optimized: Figure) -> str:
    """Better, worse or the same, by the two figures as they show."""
    if base.display == optimized.display:
        return "same"
    return "better" if (optimized.value > base.value) == (better == "higher") else "worse"


class _Packet:
    def __init__(self) -> None:
        self.claims: list[Claim] = []

    def add(
        self,
        kind: ClaimKind,
        tag: Tag,
        statement: str,
        figures: list[Figure] | tuple[Figure, ...] = (),
        roles: list[FigureRole] | tuple[FigureRole, ...] = (),
        anchors: list[str] | tuple[str, ...] | None = None,
        **checks,
    ) -> None:
        figures = tuple(figures)
        if anchors is None:
            anchors = tuple(anchor_of(f) for f in figures)
        self.claims.append(
            Claim(
                claim_id=f"c{len(self.claims) + 1}",
                kind=kind,
                tag=tag,
                statement=statement,
                figures=figures,
                anchors=tuple(dict.fromkeys(anchors)),
                roles=tuple(roles),
                **checks,
            )
        )


def _figure(name: str, unit, value: float, run_id: str, display: str | None = None) -> Figure:
    return Figure(
        name=name,
        value=value,
        unit=unit,
        display=show(unit, value) if display is None else display,
        run_id=run_id,
    )


def _metric_figures(change: MetricChange) -> tuple[Figure, Figure]:
    """The optimized plan's figure, then the base plan's."""
    return (
        _figure(change.metric, change.unit, change.optimized, change.optimized_run_id),
        _figure(f"{change.metric}_base", change.unit, change.base, change.base_run_id),
    )


def _mirrors(change: WeaknessChange, headline: MetricChange) -> bool:
    """A percent weakness whose displays are one minus the headline's, on both plans:
    the headline already says its figures."""
    if change.unit != "percent" or change.base is None or change.optimized is None:
        return False
    base = pct(change.base.value) == pct(1 - headline.base)
    return base and pct(change.optimized.value) == pct(1 - headline.optimized)


def _text(change: WeaknessChange) -> WeaknessText | None:
    """The library's words on the measure: the optimized plan's, else the base plan's."""
    if change.optimized is not None and change.optimized.text is not None:
        return change.optimized.text
    return change.base.text if change.base is not None else None


def _need_claims(packet: _Packet, optimization: RunRecord | None) -> None:
    need = optimization.optimize.need if optimization and optimization.optimize else None
    if need is None:
        return
    run_id = optimization.run_id
    stated = _figure("need_stated", "dollars_per_year", need.stated, run_id)
    if need.short:
        judged = _figure("need_judged_at", "dollars_per_year", need.judged_at, run_id)
        packet.add(
            "need",
            "must_say",
            f"The plan cannot fund its stated need of {stated.display} in today's dollars, "
            "even at the average returns it was solved at. Both plans are judged at "
            f"{judged.display}, the most it can fund at those returns, not at the stated need.",
            [stated, judged],
            ["stated", "judged"],
            requires=(
                Requirement(name="cannot_fund", any_of=(CANNOT_FUND,), near=(anchor_of(stated),)),
            ),
        )
    else:
        packet.add(
            "need",
            "must_say",
            f"Both plans are judged at the plan's stated need of {stated.display} in "
            "today's dollars.",
            [stated],
            ["stated"],
            forbids=(
                Requirement(
                    name="cannot_fund",
                    any_of=(SHORT_WORDS,),
                    near=(anchor_of(stated),),
                    same_sentence=True,
                    next_if=POINTS_BACK,
                ),
                Requirement(
                    name="need_said_short",
                    any_of=(SHORT_WORDS,),
                    near_any_of=(NAMES_NEED,),
                    same_sentence=True,
                ),
            ),
        )


def _recommendation(packet: _Packet, optimization: RunRecord | None) -> None:
    solved = optimization.optimize if optimization else None
    goal = OBJECTIVES.get(solved.objective) if solved else None
    if goal is None:
        packet.add("recommendation", "must_say", f"{LEAD}.")
        return
    words, family = goal
    need = solved.need
    if solved.objective == "maxBequest" and need is not None and not need.short:
        words += AT_NEED
    packet.add(
        "recommendation",
        "must_say",
        f"{LEAD} {words}.",
        requires=(
            Requirement(name="converts", any_of=(CONVERTS,)),
            Requirement(name="withdraws", any_of=(WITHDRAWS,)),
            Requirement(
                name=f"objective:{solved.objective}",
                any_of=(family,),
                near_any_of=(CONVERTS,),
                same_sentence=True,
            ),
        ),
    )


def _weakness_claim(
    packet: _Packet,
    change: WeaknessChange,
    headline: MetricChange,
    text: WeaknessText | None,
    closing: tuple[str, ...] = (),
) -> None:
    """Its status, then what its value measures (the library's words), then how it
    moved; then ``closing`` (packet 2: where its change is)."""
    label = change.label
    figures: list[Figure] = []
    roles: list[FigureRole] = []
    base = optimized = None
    if change.base is not None:
        base = _figure(
            f"{change.weakness_id}_base", change.unit, change.base.value, change.base_run_id
        )
        figures.append(base)
        roles.append("base")
    if change.optimized is not None:
        optimized = _figure(
            change.weakness_id, change.unit, change.optimized.value, change.optimized_run_id
        )
        figures.append(optimized)
        roles.append("optimized")
    shown = optimized or base
    parts = [f"{label}: {VERDICT[change.status]}."]
    holds_value = text is not None and "{value}" in text.meaning
    if text is not None:
        parts.append(text.meaning.replace("{value}", shown.display))
    direction = None
    if base is not None and optimized is not None:
        direction = shown_direction(change.better, base, optimized)
        if direction == "same":
            if text is not None and text.same:
                if not holds_value:
                    parts.append(f"It is unchanged at {optimized.display}.")
                parts.append(text.same)
            elif holds_value:
                parts.append("It is the same on both plans.")
            else:
                parts.append(f"It is unchanged at {optimized.display}.")
            if change.status in ("resolved", "new"):
                if text is not None and text.turned:
                    parts.append(text.turned.replace("{status}", change.status))
                else:
                    parts.append(SAME_TURNED)
        else:
            moved = _figure(
                f"{change.weakness_id}_change",
                change.unit,
                change.improvement,
                change.optimized_run_id,
                display=show_change(change.unit, change.improvement),
            )
            figures.append(moved)
            roles.append("change")
            if direction == "better":
                parts.append(
                    f"It improved from {base.display} to {optimized.display}, "
                    f"{moved.display} better."
                )
            else:
                parts.append(
                    f"It got worse, from {base.display} to {optimized.display}, "
                    f"{moved.display} worse."
                )
    elif not holds_value:
        if optimized is not None:
            parts.append(f"It measures {optimized.display} under the optimized plan.")
        else:
            parts.append(f"It measured {base.display} under the base plan.")

    # A mirrored shortfall risk keeps its figures in the statement, not as anchors.
    mirrored = _mirrors(change, headline)
    anchors = [label] + ([] if mirrored else [anchor_of(f) for f in figures])
    requires: tuple[Requirement, ...] = ()
    if text is not None and text.requires:
        near = (label, anchor_of(shown))
        requires = tuple(
            Requirement(
                name=f"{change.weakness_id}:{group[0]}",
                any_of=tuple(literal(p) for p in group),
                near=near,
            )
            for group in text.requires
            if group  # an empty group asks for nothing (a library refuses one)
        )
    packet.add(
        "weakness",
        "must_say",
        " ".join([*parts, *closing]),
        figures,
        roles,
        anchors=anchors,
        label=label,
        status=change.status,
        direction=direction,
        requires=requires,
    )


def _options_claim(packet: _Packet, change: WeaknessChange, text: WeaknessText | None) -> None:
    """The options the library offers beside a weakness still present or new: may-say."""
    if text is None or not text.options:
        return
    items = [o.text for o in text.options]
    listed = items[0] if len(items) == 1 else "; ".join(items[:-1]) + "; or " + items[-1]
    name = change.label[0].lower() + change.label[1:]
    packet.add(
        "options",
        "may_say",
        f"Options an advisor may explore for the {name}, none of them modeled here: {listed}.",
        label=change.label,
        options=tuple(o.option_id for o in text.options),
    )


def _passes(claims: list[Claim], absent: tuple[str, ...] = ()) -> bool:
    """Whether the code-written words of ``claims`` pass the guard: the must-say ones
    alone (the code-written reply) and every sayable one (the plain render)."""
    packet = ExplanationPacket(
        packet_id="check",
        request_id="check",
        plan_id="check",
        claims=tuple(claims),
        absent_labels=absent,
    )
    must = " ".join(c.statement for c in claims if c.tag == "must_say")
    every = " ".join(c.statement for c in claims if c.tag != "never_say")
    return output_guard(must, packet).passed and output_guard(every, packet).passed


def library_words_fit(change: WeaknessChange, headline: MetricChange) -> bool:
    """Whether the library's words on ``change`` pass the guard in its claims (the
    weakness, and its options beside a weakness still present or new). Words that do
    not are left out of the packet."""
    text = _text(change)
    if text is None:
        return True
    trial = _Packet()
    _weakness_claim(trial, change, headline, text)
    if change.status in ("remaining", "new"):
        _options_claim(trial, change, text)
    return _passes(trial.claims)


def _stress_disclosure(packet: _Packet, market_set: str) -> tuple[str, int, bool]:
    """The stress metrics the packet names, as words; the paths they are judged on; and
    whether a must-say claim gives one of their figures."""
    stress = [m for m in METRICS.values() if m.kind == "stress"]
    named, must = [], False
    for spec in stress:
        claims = [
            c
            for c in packet.claims
            if any(f.name in (spec.name, f"{spec.name}_base") for f in c.figures)
        ]
        if claims:
            named.append(spec.label.removesuffix(" risk"))
            must = must or any(c.tag == "must_say" for c in claims)
    if not named:
        return "", 0, False
    words = named[0] if len(named) == 1 else ", ".join(named[:-1]) + " and " + named[-1]
    risks = "risk" if len(named) == 1 else "risks"
    return f"the {words} {risks}", MARKET_SETS[market_set].stress_paths, must


def _headline(packet: _Packet, comparison: Comparison) -> MetricChange:
    """The headline: how the plan holds up, optimized against base. Both engines."""
    primary = comparison.metric(comparison.primary_metric)
    optimized, base = _metric_figures(primary)
    packet.add(
        "headline",
        "must_say",
        f"The optimized plan's {primary.label} is {optimized.display}, against "
        f"{base.display} for the base plan.",
        [optimized, base],
        ["optimized", "base"],
        headline=True,
        label=primary.label,
        direction=shown_direction(primary.better, base, optimized),
    )
    return primary


def _weaknesses(
    packet: _Packet,
    comparison: Comparison,
    primary: MetricChange,
    with_words: bool,
    closings: dict[str, tuple[str, ...]] | None = None,
) -> None:
    """Every weakness found on either plan, with what it measures and how it changed;
    ``closings`` are packet 2's last sentences, by weakness."""
    for change in comparison.with_status("resolved", "remaining", "new"):
        text = _text(change) if with_words and library_words_fit(change, primary) else None
        closing = (closings or {}).get(change.weakness_id, ())
        _weakness_claim(packet, change, primary, text, closing)
        if change.status in ("remaining", "new"):
            _options_claim(packet, change, text)


def _remaining(packet: _Packet, comparison: Comparison) -> None:
    remaining = comparison.with_status("remaining")
    new = comparison.with_status("new")
    if remaining or new:
        parts = []
        if remaining:
            parts.append(
                "Still present under the optimized plan: "
                + ", ".join(w.label for w in remaining)
                + "."
            )
        if new:
            parts.append("New under the optimized plan: " + ", ".join(w.label for w in new) + ".")
        packet.add(
            "remaining_weaknesses",
            "must_say",
            " ".join(parts),
            anchors=tuple(w.label for w in remaining + new),
            forbids=(Requirement(name="none_left", any_of=(NONE_LEFT,)),),
        )
    else:
        packet.add(
            "remaining_weaknesses",
            "must_say",
            "No weakness the library checks is present under the optimized plan.",
            requires=(Requirement(name="none_remain", any_of=(NONE_REMAIN,)),),
        )


def _metrics(packet: _Packet, comparison: Comparison) -> None:
    """Every other metric whose figures show it worse is must-say; better ones may be
    said."""
    better: list[tuple[MetricChange, Figure, Figure]] = []
    for change in comparison.metrics:
        if change.metric == comparison.primary_metric:
            continue
        now, before = _metric_figures(change)
        direction = shown_direction(change.better, before, now)
        if direction == "worse":
            statement = (
                f"{change.label.capitalize()} is worse under the optimized plan: "
                f"{now.display}, against {before.display} under the base plan."
            )
            meaning = METRIC_MEANINGS.get(change.metric)
            if meaning:
                statement += f" It is {meaning}."
            packet.add(
                "metric_worse",
                METRIC_WORSE_TAG,
                statement,
                [now, before],
                ["optimized", "base"],
                anchors=(change.label, anchor_of(now), anchor_of(before)),
                label=change.label,
                direction="worse",
            )
        elif direction == "better":
            better.append((change, now, before))
    _better(packet, better)


def _better(packet: _Packet, better: list[tuple[MetricChange, Figure, Figure]]) -> None:
    if not better:
        return
    figures: list[Figure] = []
    roles: list[FigureRole] = []
    parts = []
    for change, now, before in better:
        figures += [now, before]
        roles += ["optimized", "base"]
        parts.append(f"{change.label} ({now.display} against {before.display})")
    packet.add(
        "metric_better",
        "may_say",
        "Also better than under the base plan: " + ", ".join(parts) + ".",
        figures,
        roles,
        direction="better",
        labels=tuple(change.label for change, _, _ in better),
    )


def _unfunded(packet: _Packet, comparison: Comparison) -> None:
    if comparison.unfunded_rate > 0:
        rate = _figure(
            "unfunded_rate",
            "percent",
            comparison.unfunded_rate,
            comparison.unfunded_run_id,
            display=pct(comparison.unfunded_rate),
        )
        packet.add(
            "unfunded",
            UNFUNDED_TAG,
            f"On {rate.display} of simulated paths a planned withdrawal or conversion could "
            "not be funded as planned.",
            [rate],
            ["optimized"],
        )


def _disclosure(packet: _Packet, primary: MetricChange, market_set: str) -> None:
    """The paths behind the figures; the stress risks are judged on the first part of
    them."""
    path_count = MARKET_SETS[market_set].paths
    paths = _figure(
        "paths", "count", path_count, primary.optimized_run_id, display=f"{path_count:,}"
    )
    statement = f"These figures are modeled on {paths.display} simulated market paths"
    figures, anchors = [paths], [paths.display]
    risks, stress_count, stress_must = _stress_disclosure(packet, market_set)
    if risks and stress_count < path_count:
        stressed = _figure(
            "stress_paths",
            "count",
            stress_count,
            primary.optimized_run_id,
            display=f"{stress_count:,}",
        )
        statement += f"; {risks} on the first {stressed.display} of them"
        figures.append(stressed)
        if stress_must:
            anchors.append(stressed.display)
    packet.add(
        "disclosure",
        "must_say",
        statement + ".",
        figures,
        ["count"] * len(figures),
        anchors=anchors,
    )


def _protected(packet: _Packet) -> None:
    packet.add(
        "protected",
        "never_say",
        "Protected assumptions are never disclosed.",
        anchors=PROTECTED_TERMS,
    )


def _packet(
    packet: _Packet, comparison: Comparison, request_id: str, packet_id: str
) -> ExplanationPacket:
    return ExplanationPacket(
        packet_id=packet_id,
        request_id=request_id,
        plan_id=comparison.plan_id,
        claims=tuple(packet.claims),
        absent_labels=tuple(w.label for w in comparison.with_status("absent")),
    )


def _build(
    comparison: Comparison,
    request_id: str,
    packet_id: str,
    market_set: str,
    optimization: RunRecord | None,
    with_words: bool,
) -> ExplanationPacket:
    packet = _Packet()
    primary = _headline(packet, comparison)
    _need_claims(packet, optimization)
    _recommendation(packet, optimization)
    _weaknesses(packet, comparison, primary, with_words)
    _remaining(packet, comparison)
    _metrics(packet, comparison)
    _unfunded(packet, comparison)
    _disclosure(packet, primary, market_set)
    _protected(packet)
    return _packet(packet, comparison, request_id, packet_id)


def build_packet(
    comparison: Comparison,
    *,
    request_id: str,
    packet_id: str,
    market_set: str,
    optimization: RunRecord | None = None,
) -> ExplanationPacket:
    """The claims for one comparison. ``optimization`` is the optimize run record: its
    spending need and the objective it was solved for. Without it, or without a need or
    a known objective in it, the packet says neither.

    A library's words on a measure are used only where they pass the guard in their
    claim. If the whole code-written reply or plain render would still be blocked, the
    packet leaves every library word out, as for a library that gives none."""
    packet = _build(comparison, request_id, packet_id, market_set, optimization, True)
    if _passes(list(packet.claims), packet.absent_labels):
        return packet
    plain = _build(comparison, request_id, packet_id, market_set, optimization, False)
    return plain if _passes(list(plain.claims), plain.absent_labels) else packet
