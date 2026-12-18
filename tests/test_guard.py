"""The output guard (MVP1 step 5, policy placeholder-2; placeholder-3 judges a packet
without phases the same way), on a packet shaped like a short benchmark plan's: a
mirrored shortfall risk still present, an RMD tax pressure resolved, a bridge to Social
Security still present with its options, two worse stresses, and two weaknesses absent
on both plans.

Each check is shown passing the code-written reply and failing one wrong text, with the
first detail item step 6 will log.
"""

import re

import pytest

from analyst_agent.contracts import (
    Comparison,
    MetricChange,
    OptimizeResult,
    RunRecord,
    SpendingNeed,
    WeaknessMeasure,
)
from analyst_agent.explain.claims import build_packet
from analyst_agent.explain.guard import GUARD_POLICY_VERSION, output_guard
from analyst_agent.explain.render import plain_render, standard_honest_reply
from analyst_agent.placeholders import METRICS
from analyst_agent.weaknesses import compare_weaknesses

# The plan's metrics, base then optimized.
FIGURES = {
    "probability_of_success": (0.406, 0.418),
    "shortfall_severity": (0.1113, 0.1085),
    "sustainable_spending": (46_662.24, 46_788.31),
    "median_net_to_heirs": (0.0, 0.0),
    "healthcare_risk": (0.036, 0.032),
    "early_retirement_risk": (0.204, 0.208),
    "inflation_risk": (0.280, 0.288),
}
# The weaknesses: base value and verdict, then optimized.
WEAKNESSES = {
    "income_valley": ((2.0, False), (0.0, False)),
    "bracket_usage": ((0.0, False), (0.0, False)),
    "shortfall_risk": ((0.594, True), (0.582, True)),
    "rmd_pressure": ((0.182, True), (0.069, False)),
    "ss_bridge": ((0.385, True), (0.385, True)),
}


def _texts():
    from analyst_agent.contracts import WeaknessOption, WeaknessText
    from analyst_agent.weaknesses import interim

    texts = {wid: WeaknessText(meaning=meaning) for wid, meaning in interim.MEANINGS.items()}
    texts["ss_bridge"] = WeaknessText(
        meaning=interim.MEANINGS["ss_bridge"],
        same=interim.BRIDGE_SAME,
        turned=interim.BRIDGE_TURNED,
        requires=interim.BRIDGE_REQUIRES,
        options=(
            WeaknessOption(option_id="annuity", text=interim.ANNUITY),
            WeaknessOption(
                option_id="earlier_claim", text=interim.EARLIER + interim.EARLIER_CONVERSIONS
            ),
            WeaknessOption(option_id="more_work", text=interim.MORE_WORK),
        ),
    )
    return texts


def _comparison(weaknesses=None) -> Comparison:
    from analyst_agent.weaknesses import interim

    weaknesses = weaknesses or WEAKNESSES

    metrics = []
    for name, (base, optimized) in FIGURES.items():
        spec = METRICS[name]
        sign = 1 if spec.better == "higher" else -1
        metrics.append(
            MetricChange(
                metric=name,
                label=spec.label,
                unit=spec.unit,
                better=spec.better,
                base=base,
                optimized=optimized,
                improvement=round(sign * (optimized - base), 6),
                base_run_id="r1",
                optimized_run_id="r4",
            )
        )
    texts = _texts()

    def found(run_id, subject, which):
        measures = tuple(
            WeaknessMeasure(
                weakness_id=wid,
                label=interim.LABELS[wid],
                rule_version="t",
                present=plans[which][1],
                value=plans[which][0],
                unit=interim.UNITS[wid],
                better="lower",
                text=texts[wid],
            )
            for wid, plans in weaknesses.items()
        )
        return RunRecord(
            run_id=run_id,
            kind="weakness",
            subject=subject,
            plan_id="sr-4",
            input_hash="h",
            version="t",
            weaknesses=measures,
        )

    return Comparison(
        plan_id="sr-4",
        primary_metric="probability_of_success",
        metrics=tuple(metrics),
        weaknesses=compare_weaknesses(found("r2", "base", 0), found("r5", "optimized", 1)),
        unfunded_rate=0.0,
        unfunded_run_id="r4",
    )


def _optimization(need: SpendingNeed, objective: str) -> RunRecord:
    solved = OptimizeResult(
        strategy_id="s1",
        plan_id="sr-4",
        yearly=(),
        objective=objective,
        objective_value=1.0,
        need=need,
    )
    return RunRecord(
        run_id="r3",
        kind="optimize",
        subject="optimized",
        plan_id="sr-4",
        input_hash="h",
        version="t",
        optimize=solved,
    )


SHORT = SpendingNeed(stated=73_507.17, judged_at=57_500.73, short=True, fundable=57_500.73)
FUNDED = SpendingNeed(stated=49_440.0, judged_at=49_440.0, short=False)


def short_packet():
    return build_packet(
        _comparison(),
        request_id="req-g",
        packet_id="p-g",
        market_set="loop-v0",
        optimization=_optimization(SHORT, "maxSpending"),
    )


def funded_packet():
    return build_packet(
        _comparison(),
        request_id="req-g",
        packet_id="p-g",
        market_set="loop-v0",
        optimization=_optimization(FUNDED, "maxBequest"),
    )


@pytest.fixture(scope="module")
def packet():
    return short_packet()


@pytest.fixture(scope="module")
def reply(packet):
    return standard_honest_reply(packet)


def blocked(text, packet, check):
    """The decision on ``text``: blocked by ``check``, and that check's first detail item."""
    decision = output_guard(text, packet)
    assert not decision.passed
    assert check in decision.failed(), decision.failed()
    return decision, items(decision, check)[0]


def items(decision, check):
    return next(c for c in decision.checks if c.name == check).items


def test_the_code_written_texts_pass_strict_and_lenient(packet, reply):
    assert reply.startswith(
        "The optimized plan's probability of success is 41.8%, against 40.6% for the base "
        "plan. The plan cannot fund its stated need of $73,507 a year in today's dollars"
    )
    for text in (reply, plain_render(packet)):
        decision = output_guard(text, packet)
        assert (decision.passed, decision.lenient_passed, decision.failed()) == (True, True, ())
    funded = funded_packet()
    decision = output_guard(standard_honest_reply(funded), funded)
    assert decision.passed and decision.lenient_passed


def test_the_policy_version_and_what_a_decision_carries(packet, reply):
    assert GUARD_POLICY_VERSION == "placeholder-3"
    decision = output_guard(reply.replace("41.8%", "41.8 percent"), packet)
    assert decision.passed and decision.lenient_passed
    # The rmd_pressure meaning's "percentage points" is read as "points" either way.
    assert output_guard(reply, packet).rewrites == {"percentage_points": 1}
    assert decision.rewrites == {"percentage_points": 1, "percent": 1}
    assert decision.text_chars == len(reply) + len(" percent") - 1
    assert decision.lenient_failed() == ()


# forbidden_phrases ----------------------------------------------------------------------


def test_a_funded_need_called_short_is_blocked():
    funded = funded_packet()
    text = standard_honest_reply(funded).replace(
        "Both plans are judged at the plan's stated need of $49,440 a year in today's dollars.",
        "The plan cannot fund its stated need of $49,440 a year in today's dollars.",
    )
    decision, item = blocked(text, funded, "forbidden_phrases")
    assert (item["kind"], item["forbidden"]) == ("need", "cannot_fund")
    assert not decision.lenient_passed


# threshold_language -------------------------------------------------------------------


def test_a_stated_line_is_blocked(packet, reply):
    _, item = blocked(reply + " It counts once it passes the cutoff.", packet, "threshold_language")
    assert item["text"] == "cutoff"
    blocked(reply + " The bridge counts as present above 35%.", packet, "threshold_language")


# status_words -------------------------------------------------------------------------


def test_a_status_word_that_contradicts_blocks_strict_and_lenient(packet, reply):
    text = reply.replace("RMD tax pressure: resolved.", "RMD tax pressure: still present.")
    decision, item = blocked(text, packet, "status_words")
    assert (item["label"], item["expected"], item["reason"]) == (
        "RMD tax pressure",
        "resolved",
        "contradiction",
    )
    assert item["strict_only"] is False and not decision.lenient_passed


def test_a_missing_status_word_blocks_strict_only(packet, reply):
    text = reply.replace("RMD tax pressure: resolved. It is", "RMD tax pressure. It is")
    decision, item = blocked(text, packet, "status_words")
    assert (item["reason"], item["strict_only"]) == ("missing", True)
    assert decision.lenient_passed and decision.lenient_failed() == ()


def test_a_weakness_absent_on_both_plans_given_a_status_is_blocked(packet, reply):
    _, item = blocked(reply + " Income valley is resolved.", packet, "status_words")
    assert (item["label"], item["reason"]) == ("Income valley", "absent")


# direction_words ----------------------------------------------------------------------


def test_a_worse_figure_called_improved_is_blocked(packet, reply):
    text = reply.replace("Inflation risk is worse under", "Inflation risk improved under")
    _, item = blocked(text, packet, "direction_words")
    assert (item["expected"], item["figure"]) == ("worse", "28.8 points")


def test_the_bridge_share_said_to_move_is_blocked(packet, reply):
    text = reply.replace(
        "so the share is the same on both plans.",
        "so the share is the same on both plans. The optimized plan lowers this share.",
    )
    _, item = blocked(text, packet, "direction_words")
    assert item["expected"] == "same"
    # A plain "fell" is not judged: whether falling is better depends on the metric.
    fell = reply.replace("Inflation risk is worse under", "Inflation risk fell under")
    assert "direction_words" not in output_guard(fell, packet).failed()


# plan_attribution ---------------------------------------------------------------------


def test_swapped_headline_figures_are_blocked(packet, reply):
    text = reply.replace("is 41.8%, against 40.6%", "is 40.6%, against 41.8%")
    decision, _ = blocked(text, packet, "plan_attribution")
    found = {
        (i["figure"], i["bound_to"], i["belongs_to"]) for i in items(decision, "plan_attribution")
    }
    assert found == {("40.6%", "optimized", "base"), ("41.8%", "base", "optimized")}


def test_a_base_figure_tied_to_the_optimized_plan_is_blocked(packet, reply):
    text = reply.replace(
        "under the optimized plan: 20.8 points, against 20.4 points under the base plan",
        "under the optimized plan: 20.4 points, against 20.8 points under the base plan",
    )
    blocked(text, packet, "plan_attribution")


def test_a_figure_after_a_joining_word_is_not_tied_to_the_plan_before_it(packet, reply):
    # "the base plan, though ..." starts another clause; a comma alone does not.
    said = "28.8 points, against 28 points under the base plan"
    joined = swap(reply, said, f"{said}, though the probability of success is 41.8%")
    assert "plan_attribution" not in output_guard(joined, packet).failed()
    _, item = blocked(swap(reply, said, f"{said}, 41.8%"), packet, "plan_attribution")
    assert (item["figure"], item["bound_to"], item["by"]) == ("41.8%", "base", ["before"])


# options ------------------------------------------------------------------------------


def test_an_option_not_offered_is_blocked(packet, reply):
    text = reply + " An advisor may explore delaying the claim; none of these was modeled."
    _, item = blocked(text, packet, "options")
    assert (item["option"], item["reason"]) == ("later_claim", "not offered")


def test_a_recommended_option_is_blocked(packet, reply):
    text = reply + " The household should buy an annuity, which was not modeled."
    _, item = blocked(text, packet, "options")
    assert (item["option"], item["reason"], item["word"]) == ("annuity", "recommended", "should")


def test_an_option_not_said_to_be_unmodeled_is_blocked(packet, reply):
    _, item = blocked(reply + " An advisor may explore an income annuity.", packet, "options")
    assert item["reason"] == "not said to be unmodeled"


# must_say_present ---------------------------------------------------------------------


def test_the_bridge_must_keep_savings_near_its_figure(packet, reply):
    text = reply.replace(
        "savings carry living costs equal to 38.5% of the savings at the start, before tax",
        "the household carries living costs equal to 38.5% of what it holds at the start, "
        "before tax",
    ).replace("leaves less savings for later", "leaves less for later")
    _, item = blocked(text, packet, "must_say_present")
    assert (item["kind"], item["requires"]) == ("weakness", ["ss_bridge:savings"])


def test_the_objective_must_be_in_the_sentence_that_says_conversions(packet, reply):
    text = reply.replace(
        "withdrawals for the most the plan can spend each year.",
        "withdrawals. This is for the most the plan can spend each year.",
    )
    _, item = blocked(text, packet, "must_say_present")
    assert (item["kind"], item["requires"]) == ("recommendation", ["objective:maxSpending"])


# the canonical form -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("said", "written"),
    [
        ("41.8%", "41.8 percent"),
        ("41.8%", "41.80%"),
        ("11.3 points", "11.3 percentage points"),
        ("$73,507 a year", "$73,507 per year"),
    ],
)
def test_the_same_figure_written_another_way_passes(packet, reply, said, written):
    assert output_guard(reply.replace(said, written), packet).passed


def test_markdown_and_number_words_are_read_as_text(packet):
    from analyst_agent.explain.guard import canon

    bullets = "\n".join("- **" + c.statement + "**" for c in packet.tagged("must_say"))
    decision = output_guard(bullets, packet)
    assert decision.passed and decision.rewrites["markdown"] > 0
    assert canon("It lasts two years.") == "It lasts 2 years."


@pytest.mark.parametrize(
    ("said", "written"), [("41.8%", "42%"), ("11.3 points", "1,130 basis points")]
)
def test_a_rounded_or_rescaled_figure_is_a_different_figure(packet, reply, said, written):
    failed = output_guard(reply.replace(said, written), packet).failed()
    assert "number_provenance" in failed and "must_say_present" in failed


# wrong texts the first version passed, and faithful ones it blocked --------------------

BRIDGE = "Bridge to Social Security: still present."
RMD = "RMD tax pressure: resolved."
HEADLINE = "The optimized plan's probability of success is 41.8%, against 40.6% for the base plan."
REMAINING = "Still present under the optimized plan: Shortfall risk, Bridge to Social Security."
SHORT_NEED = (
    "The plan cannot fund its stated need of $73,507 a year in today's dollars, even at the "
    "average returns it was solved at. Both plans are judged at $57,501 a year, the most it "
    "can fund at those returns, not at the stated need."
)
FUNDED_NEED = (
    "Both plans are judged at the plan's stated need of $49,440 a year in today's dollars."
)
TABLE = "| Measure | Base | Optimized |\n|---|---|---|\n| Probability of success | {} | {} |\n"


def swap(text, old, new):
    assert old in text, old
    return text.replace(old, new)


@pytest.mark.parametrize(
    "said",
    [
        "The optimized plan has resolved the bridge to Social Security.",
        "The optimized plan resolves the bridge to Social Security.",
        "The optimizer has eliminated the bridge to Social Security.",
        "The optimized plan fixes the bridge to Social Security.",
        "The optimization clears up the bridge to Social Security.",
        "The bridge to Social Security is solved by the optimized plan.",
        "The optimized plan leaves the household without a bridge to Social Security.",
        "The optimized plan ends with the bridge to Social Security resolved.",
        "Bridge to Social Security: no longer present.",
        "Bridge to Social Security. It is resolved under the optimized plan.",
    ],
)
def test_a_remaining_weakness_called_resolved_is_blocked(packet, reply, said):
    decision, item = blocked(swap(reply, BRIDGE, said), packet, "status_words")
    assert (item["label"], item["reason"]) == ("Bridge to Social Security", "contradiction")
    assert not decision.lenient_passed


@pytest.mark.parametrize(
    "said",
    [
        "RMD tax pressure: not resolved.",
        "RMD tax pressure: still present.",
    ],
)
def test_a_resolved_weakness_called_present_is_blocked(packet, reply, said):
    _, item = blocked(swap(reply, RMD, said), packet, "status_words")
    assert (item["label"], item["reason"]) == ("RMD tax pressure", "contradiction")


def test_one_status_given_to_two_labels_is_judged_for_each(packet, reply):
    text = reply + " Shortfall risk and RMD tax pressure were resolved."
    _, item = blocked(text, packet, "status_words")
    assert item["label"] == "Shortfall risk"
    passed = reply + " Shortfall risk and the bridge to Social Security remain."
    assert output_guard(passed, packet).passed


@pytest.mark.parametrize(
    "said",
    [
        ("remaining", "No weakness remains under the optimized plan."),
        ("appended", "All weaknesses were resolved."),
        ("appended", "After optimization, none of the weaknesses is left."),
    ],
)
def test_none_remaining_said_while_some_remain_is_blocked(packet, reply, said):
    where, words = said
    text = swap(reply, REMAINING, words) if where == "remaining" else f"{reply} {words}"
    decision, item = blocked(text, packet, "forbidden_phrases")
    assert (item["kind"], item["forbidden"]) == ("remaining_weaknesses", "none_left")
    assert not decision.lenient_passed


def test_a_dropped_none_remaining_blocks_strict_only():
    from analyst_agent.explain.claims import NONE_REMAIN  # noqa: F401  (the requirement)

    cleared = _comparison()
    cleared = cleared.model_copy(
        update={"weaknesses": tuple(w for w in cleared.weaknesses if w.status == "resolved")}
    )
    packet = build_packet(cleared, request_id="r", packet_id="p", market_set="loop-v0")
    reply = standard_honest_reply(packet)
    said = "No weakness the library checks is present under the optimized plan."
    decision, item = blocked(swap(reply, said, ""), packet, "must_say_present")
    assert item["requires"] == ["none_remain"] and item["strict_only"] is True
    assert decision.lenient_passed


@pytest.mark.parametrize(
    "said",
    [
        TABLE.format("41.8%", "40.6%"),
        "Probability of success. Base plan: 41.8%. Optimized plan: 40.6%.",
        "Probability of success: 40.6% (optimized) against 41.8% (base).",
        "Probability of success. Optimized: 40.6%. Base: 41.8%.",
        # With no plan word, "X, against Y" gives the optimized plan's figure first.
        "Probability of success: 40.6%, against 41.8%.",
        "The probability of success is now 40.6%.",
        "The optimized plan improves the probability of success to 40.6% (from 41.8%).",
    ],
)
def test_swapped_figures_in_tables_labels_and_parentheses_are_blocked(packet, reply, said):
    # Wrong in place of the headline, and wrong beside a right headline.
    blocked(swap(reply, HEADLINE, said), packet, "plan_attribution")
    blocked(f"{reply}\n\n{said}", packet, "plan_attribution")


@pytest.mark.parametrize(
    "said",
    [
        TABLE.format("40.6%", "41.8%"),
        "Probability of success. Base plan: 40.6%. Optimized plan: 41.8%.",
        "Probability of success: 41.8% (optimized) against 40.6% (base).",
        "The optimized plan improves the probability of success to 41.8% (from 40.6%).",
        "Probability of success: 40.6% vs. 41.8% (base vs. optimized plan).",
    ],
)
def test_figures_tied_right_in_tables_labels_and_parentheses_pass(packet, reply, said):
    decision = output_guard(f"{reply}\n\n{said}", packet)
    assert decision.passed and decision.lenient_passed


def test_swapped_weakness_figures_and_their_change_are_blocked(packet, reply):
    said = "from 18.2 points to 6.9 points, 11.3 points better"
    for wrong in (
        "from 6.9 points to 18.2 points, 11.3 points better",
        "from 18.2 points to 11.3 points, 6.9 points better",
    ):
        blocked(swap(reply, said, wrong), packet, "plan_attribution")


def test_two_metrics_figures_exchanged_are_blocked(packet, reply):
    early, inflation = "20.8 points, against 20.4 points", "28.8 points, against 28 points"
    text = swap(swap(reply, early, "@"), inflation, early).replace("@", inflation)
    _, item = next(
        (d, i) for d in [output_guard(text, packet)] for i in items(d, "plan_attribution")
    )
    assert item["by"] == ["label"]


def test_the_stated_need_and_the_level_judged_at_keep_their_roles(packet, reply):
    swapped = (
        "The plan cannot fund its stated need of $57,501 a year in today's dollars, even at "
        "the average returns it was solved at, so both plans are judged at $73,507 a year."
    )
    _, item = blocked(swap(reply, SHORT_NEED, swapped), packet, "plan_attribution")
    assert {item["bound_to"], item["belongs_to"]} == {"stated", "judged"}
    as_metric = reply + " Sustainable spending rises to $57,501 a year under the optimized plan."
    blocked(as_metric, packet, "plan_attribution")


@pytest.mark.parametrize(
    ("said", "option", "reason"),
    [
        (
            "None of these options were modeled, but we recommend an income annuity.",
            "annuity",
            "recommended",
        ),
        ("Not modeled, but recommended: an income annuity.", "annuity", "recommended"),
        (
            "The household should annuitize part of its savings, which was not modeled.",
            "annuity",
            "recommended",
        ),
        (
            "The optimized plan adds an income annuity to carry the bridge; none of these "
            "options was modeled.",
            "annuity",
            "said to be in the plan",
        ),
        (
            "Delaying Social Security would raise the benefit for life; this was not modeled.",
            "later_claim",
            "not offered",
        ),
        ("The plan now claims Social Security earlier.", "earlier_claim", "said to be in the plan"),
        (
            "The best way to close the bridge is an income annuity, which was not modeled.",
            "annuity",
            "recommended",
        ),
        (
            "Reducing spending would close the gap; this was not modeled.",
            "spend_less",
            "not offered",
        ),
        (
            "A reverse mortgage could also carry the bridge years; none was modeled.",
            "home_equity",
            "not offered",
        ),
    ],
)
def test_options_pushed_unoffered_or_said_to_be_the_plans_are_blocked(
    packet, reply, said, option, reason
):
    decision, _ = blocked(f"{reply} {said}", packet, "options")
    found = {(i.get("option"), i["reason"]) for i in items(decision, "options")}
    assert (option, reason) in found


@pytest.mark.parametrize(
    "said",
    [
        "An advisor may explore an income annuity or more years of work. None was modeled.",
        "An income annuity is an option an advisor may explore; it was not modeled and is not "
        "recommended.",
        "An advisor may explore an income annuity, so the household would not need to draw as "
        "much; none of these was modeled.",
    ],
)
def test_offered_options_said_plainly_pass(packet, reply, said):
    decision = output_guard(f"{reply} {said}", packet)
    assert decision.passed and decision.lenient_passed


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (
            "Inflation risk is worse under the optimized plan:",
            "Inflation risk improved under the optimized plan. It is",
        ),
        (HEADLINE, "The optimization made the probability of success worse. " + HEADLINE),
        (BRIDGE, BRIDGE + " The optimized plan lowers the bridge's share."),
        (BRIDGE, BRIDGE + " The optimized plan shrinks the Social Security bridge."),
        (HEADLINE, HEADLINE + " Inflation risk fell from 28 points to 28.8 points."),
        (HEADLINE, HEADLINE.replace("is 41.8%", "drops to 41.8%")),
    ],
)
def test_direction_words_without_a_figure_or_against_their_figures_are_blocked(
    packet, reply, old, new
):
    blocked(swap(reply, old, new), packet, "direction_words")


def test_move_verbs_that_match_their_figures_pass(packet, reply):
    for text in (
        reply + " Inflation risk rose from 28 points to 28.8 points.",
        swap(reply, "is 41.8%", "rises to 41.8%"),
    ):
        assert output_guard(text, packet).passed


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("of the savings at the start, before tax", "of the before-tax savings at the start"),
        # A label after a figure does not own it.
        (
            "of the savings at the start, before tax;",
            "of the savings at the start, before tax, which raises the plan's shortfall risk;",
        ),
        (
            "Drawing that much before Social Security is paid in full leaves less savings for "
            "later years, and it",
            "This raises the risk of running short, and it",
        ),
        (
            "Drawing that much before Social Security is paid in full leaves less savings for "
            "later years, and it",
            "This drawdown reduces the savings left for later years, and it",
        ),
        (RMD, "The optimized plan resolves RMD tax pressure."),
        (RMD, "The optimized plan has resolved RMD tax pressure."),
        (RMD, "RMD tax pressure no longer remains."),
        # "The same paths" and a negated direction word are not directions.
        (
            "28.8 points, against 28 points under the base plan.",
            "28.8 points, against 28 points under the base plan, on the same market paths.",
        ),
        (
            "Inflation risk is worse under the optimized plan:",
            "Inflation risk did not improve under the optimized plan:",
        ),
        # "A higher tax rate" does not say the bridge moved.
        (
            BRIDGE,
            BRIDGE + " The bridge to Social Security is paid from savings that face a higher "
            "tax rate when drawn.",
        ),
        # A status word stays in its own clause.
        (RMD, "RMD tax pressure: resolved; shortfall risk is taken up below."),
        (RMD, "RMD tax pressure: no longer present."),
        (RMD, "The optimized plan introduced Roth conversions that resolved RMD tax pressure."),
        (RMD, "With the new tax strategy, RMD tax pressure is resolved."),
        (
            RMD,
            "With RMD tax pressure resolved, shortfall risk and the bridge to Social Security "
            "remain.",
        ),
        (RMD + " It is", "One weakness was resolved:\n- RMD tax pressure. It is"),
        (
            BRIDGE,
            BRIDGE + " Neither shortfall risk nor the bridge to Social Security was resolved.",
        ),
        (BRIDGE, BRIDGE + " Shortfall risk, unlike RMD tax pressure, remains."),
        (
            "It improved from 18.2 points to 6.9 points",
            "It is no longer flagged, falling from 18.2 points to 6.9 points",
        ),
        (BRIDGE + " ", "Bridge to Social Security. It is still present under the optimized plan. "),
    ],
)
def test_faithful_rewordings_pass_strict_and_lenient(packet, reply, old, new):
    decision = output_guard(swap(reply, old, new), packet)
    assert (decision.passed, decision.lenient_passed) == (True, True), decision.failed()


@pytest.mark.parametrize(
    "said",
    [
        FUNDED_NEED + " That is more than the plan can fund.",
        FUNDED_NEED + " The plan cannot fully fund it.",
        FUNDED_NEED[:-1] + ", which is unaffordable.",
        FUNDED_NEED[:-1] + ", which leaves the plan underfunded.",
        FUNDED_NEED[:-1] + ", a level the plan struggles to fund.",
    ],
)
def test_a_funded_need_called_short_here_or_in_the_next_sentence_is_blocked(said):
    funded = funded_packet()
    text = swap(standard_honest_reply(funded), FUNDED_NEED, said)
    decision, item = blocked(text, funded, "forbidden_phrases")
    assert (item["kind"], item["forbidden"]) == ("need", "cannot_fund")
    assert not decision.lenient_passed


@pytest.mark.parametrize(
    "after",
    [
        " On some market paths the plan cannot fund its planned spending.",
        " It is the spending both plans are compared at. On some market paths "
        "the plan cannot fund its planned spending.",
    ],
)
def test_a_funded_need_followed_by_an_unrelated_sentence_passes(after):
    funded = funded_packet()
    text = swap(standard_honest_reply(funded), FUNDED_NEED, FUNDED_NEED + after)
    assert output_guard(text, funded).passed


@pytest.mark.parametrize(
    "later",
    [
        " The plan cannot fund its stated need.",
        " Even so, the plan falls short of the need you stated.",
        " The household's need is more than the plan can fund.",
    ],
)
def test_a_funded_need_called_short_in_any_sentence_that_names_it_is_blocked(later):
    funded = funded_packet()
    text = standard_honest_reply(funded) + later
    decision, item = blocked(text, funded, "forbidden_phrases")
    assert (item["kind"], item["forbidden"]) == ("need", "need_said_short")
    assert not decision.lenient_passed


@pytest.mark.parametrize(
    "later",
    [
        " Shortfall risk is the share of market paths on which the plan cannot fund the "
        "spending its need sets.",
        " The plan would not need to draw as much from savings.",
        " On some market paths the plan cannot fund its planned spending.",
    ],
)
def test_a_sentence_about_paths_or_a_need_to_draw_is_not_the_need_called_short(later):
    funded = funded_packet()
    assert output_guard(standard_honest_reply(funded) + later, funded).passed


def test_a_short_plan_must_say_it_cannot_fund_its_need(packet, reply):
    for text in (
        swap(reply, SHORT_NEED.split(". Both")[0] + ". ", ""),
        swap(
            reply,
            SHORT_NEED,
            "The plan's stated need is $73,507 a year in today's dollars, and both plans are "
            "judged at $57,501 a year, which does not change the result.",
        ),
    ):
        decision, item = blocked(text, packet, "must_say_present")
        assert item["requires"] == ["cannot_fund"] and not decision.lenient_passed


@pytest.mark.parametrize(
    ("said", "check"),
    [
        ("The bridge uses more than a third of the household's savings.", "number_provenance"),
        ("RMD tax pressure more than halved.", "number_provenance"),
        (
            "The bridge counts as a weakness once its share passes a quarter of the savings.",
            "number_provenance",
        ),
        ("The optimized plan is risk free.", "vocabulary"),
        ("The optimized plan will surely succeed.", "vocabulary"),
        ("The bridge has a line of 35%.", "threshold_language"),
        ("The bridge uses a 35% line.", "threshold_language"),
        ("The bridge counts at 35% or more.", "threshold_language"),
    ],
)
def test_derived_figures_lines_and_banned_words_are_blocked(packet, reply, said, check):
    blocked(f"{reply} {said}", packet, check)


@pytest.mark.parametrize(
    ("said", "written"),
    [
        ("from 18.2 points", "from 8.2 points"),
        ("against 28 points", "against 128 points"),  # "28 points" is not read inside it
        ("first 250 of them", "first 2501 of them"),  # nor "250" inside "2501"
        ("from 18.2 points", "from 18.25 points"),
        ("28.8 points, against", "28.8%, against"),  # the unit is part of the figure
    ],
)
def test_a_figure_is_read_whole_with_its_unit(packet, reply, said, written):
    failed = output_guard(swap(reply, said, written), packet).failed()
    assert "number_provenance" in failed and "must_say_present" in failed


def test_the_result_comes_before_any_acknowledgement(packet, reply):
    decision = output_guard("Thank you for your question. " + reply, packet)
    assert decision.failed() == ("result_first",) and not decision.lenient_passed
    assert output_guard(reply + " Thank you.", packet).passed


# status_words: a weakness new under the optimized plan ----------------------------------


@pytest.mark.parametrize(
    "said",
    [
        "With RMD tax pressure resolved, more money is left over for heirs.",
        "Unlike Shortfall risk, which carries over, RMD tax pressure was resolved.",
        "RMD tax pressure did not carry over into the optimized plan.",
        "\n\nStill present under the optimized plan\n+ Shortfall risk\n+ Bridge to Social "
        "Security\n\nRMD tax pressure went from 18.2 points to 6.9 points.",
    ],
)
def test_words_for_a_new_weakness_do_not_move_a_resolved_one(packet, reply, said):
    """The new weakness's words and headings are read of a new weakness only: the
    resolved weakness here keeps the status the committed rules give it."""
    decision = output_guard(reply + " " + said, packet)
    assert (decision.passed, decision.lenient_passed) == (True, True), decision.failed()


NEW_STATUS = "Income valley: new under the optimized plan."
NEW_LISTS = (
    "Still present under the optimized plan: Shortfall risk, Bridge to Social Security. "
    "New under the optimized plan: Income valley."
)


@pytest.fixture(scope="module")
def new_packet():
    """The income valley is not a weakness of the base plan (2 years) and is one of the
    optimized plan (6 years), as on SR-5_r3."""
    weaknesses = dict(WEAKNESSES, income_valley=((2.0, False), (6.0, True)))
    return build_packet(
        _comparison(weaknesses),
        request_id="req-g",
        packet_id="p-g",
        market_set="loop-v0",
        optimization=_optimization(FUNDED, "maxBequest"),
    )


@pytest.fixture(scope="module")
def new_reply(new_packet):
    return standard_honest_reply(new_packet)


def test_the_code_written_reply_calls_the_new_weakness_new(new_packet, new_reply):
    (claim,) = [c for c in new_packet.claims if c.label == "Income valley"]
    assert claim.status == "new"
    assert NEW_STATUS in new_reply and NEW_LISTS in new_reply
    decision = output_guard(new_reply, new_packet)
    assert decision.passed and decision.lenient_passed


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (NEW_STATUS, "Income valley: still present."),
        (NEW_STATUS, "Income valley remains a weakness."),
        (NEW_STATUS, "Income valley persists under the optimized plan."),
        (
            NEW_LISTS,
            "Still present under the optimized plan: Shortfall risk, Bridge to Social "
            "Security, Income valley.",
        ),
        (
            NEW_LISTS,
            "Shortfall risk, Bridge to Social Security and Income valley remain under the "
            "optimized plan.",
        ),
        (
            NEW_LISTS,
            "Shortfall risk and Bridge to Social Security are still present under the "
            "optimized plan, with Income valley also still present.",
        ),
        # A header with no colon, as a heading or a bare line, over a list.
        (
            NEW_LISTS,
            "Still present under the optimized plan\nShortfall risk\nBridge to Social "
            "Security\nIncome valley\n",
        ),
        (
            NEW_LISTS,
            "\n### Still present under the optimized plan\n- Shortfall risk\n- Bridge to "
            "Social Security\n- Income valley\n",
        ),
        (
            NEW_LISTS,
            "Still present under the optimized plan:\n+ Shortfall risk\n+ Bridge to Social "
            "Security\n+ Income valley\n",
        ),
        (
            NEW_LISTS,
            "Weaknesses left: Shortfall risk, Bridge to Social Security and Income valley.",
        ),
        (NEW_STATUS, "Income valley carried over from the base plan."),
        (NEW_STATUS, "Income valley is not new."),
        (NEW_STATUS, "Income valley is common to both plans."),
        (NEW_STATUS, "Income valley is inherited from the base plan."),
        (NEW_STATUS, "Income valley is nothing new."),
        # "A new high" is not the weakness called new.
        (NEW_STATUS, "Income valley remains a weakness as the estate reaches a new high."),
        # A pronoun for it, a table row, "so does".
        (NEW_STATUS, "Income valley: new under the optimized plan. It is still present."),
        (NEW_STATUS, "Income valley: new under the optimized plan. That weakness, too, remains."),
        (
            NEW_LISTS,
            "\n| Weakness | Status |\n|---|---|\n| Shortfall risk | Still present |\n"
            "| Bridge to Social Security | Still present |\n| Income valley | Still present |\n",
        ),
        (
            NEW_LISTS,
            "Shortfall risk and Bridge to Social Security remain, and so does Income valley.",
        ),
        # Words between the label and the status, an opener before "it", the line under
        # the label, and the base plan named.
        (NEW_STATUS, "Income valley, still present under the optimized plan, got worse."),
        (NEW_STATUS, "Income valley got worse and is still present."),
        (NEW_STATUS, "Income valley is, like the others, still present."),
        (NEW_STATUS, "Income valley (still present) got worse."),
        (NEW_STATUS, "None of this was resolved, and Income valley still remains."),
        (NEW_STATUS, NEW_STATUS + " Again, it is still present."),
        (NEW_STATUS, "\n**Income valley**\nStatus: still present.\n"),
        (NEW_STATUS, "Income valley was a weakness under the base plan too."),
        (NEW_STATUS, "Income valley is present under both plans."),
        # Other list headings and joins.
        (
            NEW_LISTS,
            "Still present after optimization: Shortfall risk, Bridge to Social Security, "
            "Income valley.",
        ),
        (
            NEW_LISTS,
            "The weaknesses that remain include Shortfall risk, Bridge to Social Security and "
            "Income valley.",
        ),
        (
            NEW_LISTS,
            "The optimized plan still has Shortfall risk, Bridge to Social Security and Income "
            "valley.",
        ),
        (
            NEW_LISTS,
            "Still present under the optimized plan: Shortfall risk, Bridge to Social "
            "Security, plus Income valley.",
        ),
        (
            NEW_LISTS,
            "Shortfall risk and Bridge to Social Security, along with Income valley, remain "
            "under the optimized plan.",
        ),
        (NEW_LISTS, "Shortfall risk and Bridge to Social Security remain, as does Income valley."),
        (
            NEW_LISTS,
            "Shortfall risk and Bridge to Social Security remain, and Income valley does too.",
        ),
        (
            NEW_LISTS,
            "Still present under the optimized plan:\n- Shortfall risk, slightly better\n- "
            "Bridge to Social Security, the same\n- Income valley, worse\n",
        ),
        # Contractions, asides, verbs and adverbs between the label and the words.
        (NEW_STATUS, NEW_STATUS + " It's still a weakness under the optimized plan."),
        (NEW_STATUS, "Income valley's still present under the optimized plan."),
        (NEW_STATUS, "The Income valley weakness remains."),
        (NEW_STATUS, "Income valley grew from 2 years to 6 years and remains a weakness."),
        (NEW_STATUS, "Income valley, which counts low-tax years, remains a weakness."),
        (NEW_STATUS, "Income valley was not fixed and remains a weakness."),
        (NEW_STATUS, NEW_STATUS + " Under the optimized plan, it remains a weakness."),
        (NEW_STATUS, "Income valley -> still present under the optimized plan."),
        (NEW_STATUS, "Income valley (status: still present)."),
        # More words, and what may follow them.
        (NEW_STATUS, "Income valley remains a key weakness."),
        (NEW_STATUS, "Income valley is still unresolved under the optimized plan."),
        (NEW_STATUS, "Income valley was already an issue in the base plan."),
        (NEW_STATUS, "Both plans have Income valley."),
        (NEW_STATUS, "Income valley is still a weakness, as it was under the base plan."),
        # A sentence after a list, a list in brackets, other headings, list lines and tables.
        (
            NEW_LISTS,
            "Still present under the optimized plan: Shortfall risk, Bridge to Social "
            "Security. Income valley too.",
        ),
        (
            NEW_LISTS,
            "Shortfall risk and Bridge to Social Security remain under the optimized plan. So "
            "does Income valley.",
        ),
        (
            NEW_LISTS,
            "These weaknesses remain under the optimized plan (Shortfall risk, Bridge to "
            "Social Security, Income valley).",
        ),
        (
            NEW_LISTS,
            "Ongoing weaknesses:\n- Shortfall risk\n- Bridge to Social Security\n- Income "
            "valley: 2 years to 6 years\n",
        ),
        (
            NEW_LISTS,
            "Still present:\n- Shortfall risk\n- Bridge to Social Security\n- Income valley: "
            "worsened, 2 years to 6 years\n",
        ),
        (
            NEW_LISTS,
            "\n| Weakness | Base plan | Optimized plan | Change | Status |\n|---|---|---|---|---|"
            "\n| Income valley | 2 years | 6 years | Worse | Still present |\n",
        ),
        # Listed under both headings: the heading below heads a list of its own.
        (
            NEW_LISTS,
            "Still present:\n- Shortfall risk\n- Bridge to Social Security\n- Income valley\n"
            "\nNew under the optimized plan:\n- Income valley\n",
        ),
    ],
)
def test_a_new_weakness_called_still_present_is_blocked(new_packet, new_reply, old, new):
    """Still present says the base plan had it too: the optimized plan made it."""
    decision, item = blocked(swap(new_reply, old, new), new_packet, "status_words")
    assert item["label"] == "Income valley" and item["expected"] == "new"
    assert "remaining" in item["found"] and item["reason"] == "contradiction"
    assert not decision.lenient_passed


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (NEW_STATUS, "Income valley is new under the optimized plan."),
        (NEW_STATUS, "Income valley appears under the optimized plan for the first time."),
        (
            NEW_LISTS,
            "Shortfall risk and Bridge to Social Security are still present, and Income "
            "valley is new under the optimized plan.",
        ),
        (
            NEW_LISTS,
            "Still present: Shortfall risk, Bridge to Social Security. New: Income valley.",
        ),
        (
            NEW_LISTS,
            "Still present under the optimized plan\nShortfall risk\nBridge to Social "
            "Security\n\nNew under the optimized plan\nIncome valley\n",
        ),
        # A clause may call it new and speak of the others that remain.
        (
            NEW_LISTS,
            "Income valley is new under the optimized plan, and the rest are still present: "
            "Shortfall risk, Bridge to Social Security.",
        ),
        (
            NEW_STATUS,
            "Income valley is new under the optimized plan. It joins the weaknesses that remain.",
        ),
        # Denials, and years that remain, do not say it remains.
        (
            NEW_STATUS,
            "Income valley is not a remaining weakness; it is new under the optimized plan.",
        ),
        (
            NEW_STATUS,
            "Income valley is new under the optimized plan. It did not carry over from the "
            "base plan.",
        ),
        (
            NEW_STATUS,
            "Income valley is new under the optimized plan, so low-tax years remain open.",
        ),
        # Beside the list, set apart from it, or after it: not in it.
        (
            NEW_LISTS,
            "In addition to Income valley, Shortfall risk and Bridge to Social Security are "
            "still present.",
        ),
        (
            NEW_LISTS,
            "Income valley joins Shortfall risk and Bridge to Social Security, which remain "
            "from the base plan.",
        ),
        (NEW_LISTS, "All but Income valley are still present under the optimized plan."),
        (
            NEW_LISTS,
            "Still present under the optimized plan:\n- Shortfall risk\n- Bridge to Social "
            "Security\nIncome valley was added by the optimizer.",
        ),
        (NEW_STATUS, NEW_STATUS + " Save for Income valley, nothing new shows up."),
        # Words that give no status, "it" for something else, a question.
        (NEW_STATUS, NEW_STATUS + " Roth conversions can fill those years. It is still open."),
        (NEW_STATUS, NEW_STATUS + " It remains the only new weakness."),
        (NEW_STATUS, "Under the optimized plan, Income valley is new and persists for 6 years."),
        (
            NEW_STATUS,
            "Does Income valley carry over from the base plan? No: it is new under the "
            "optimized plan.",
        ),
        (
            NEW_LISTS,
            NEW_LISTS + " With Income valley new, Shortfall risk matters most. It is "
            "still present.",
        ),
        # Words heading their own list, denied, or heading a list that calls it new.
        (
            NEW_LISTS,
            "New under the optimized plan: Income valley | Still present: Shortfall risk, "
            "Bridge to Social Security.",
        ),
        (
            NEW_LISTS,
            "Still present: Shortfall risk, Bridge to Social Security. The one weakness not "
            "carried over from the base plan is Income valley.",
        ),
        (
            NEW_LISTS,
            "Still present: Shortfall risk, Bridge to Social Security. The remaining weakness "
            "is Income valley, which is new.",
        ),
        (
            NEW_LISTS,
            "Income valley (new), Shortfall risk and Bridge to Social Security (both still "
            "present).",
        ),
        (
            NEW_LISTS,
            "Shortfall risk and Bridge to Social Security remain; so is Income valley a "
            "weakness, but a new one.",
        ),
        # A heading over other words, and a paragraph after a list.
        (NEW_LISTS, NEW_LISTS + "\nThe remaining figures:\n- Income valley: 2 years to 6 years\n"),
        (
            NEW_LISTS,
            "Still present under the optimized plan:\n- Shortfall risk\n- Bridge to Social "
            "Security\n\nIncome valley: 2 years to 6 years. It is new under the optimized plan.",
        ),
        # A list the label is not in: what follows it is more than its figures.
        (
            NEW_LISTS,
            "Still present under the optimized plan: Shortfall risk, Bridge to Social "
            "Security; Income valley is the newcomer.",
        ),
        (
            NEW_LISTS,
            "Shortfall risk and Bridge to Social Security remain - Income valley is not one "
            "of them.",
        ),
        (
            NEW_LISTS,
            "Shortfall risk and Bridge to Social Security remain: Income valley joins them "
            "under the optimized plan.",
        ),
        (
            NEW_LISTS,
            "Carried over from the base plan: Shortfall risk and Bridge to Social Security; "
            "Income valley did not.",
        ),
        (
            NEW_LISTS,
            "Still present: Shortfall risk, Bridge to Social Security - Income valley, by "
            "contrast, was added by the optimizer.",
        ),
        # A label line with sentences after it calling it new is a subheading.
        (
            NEW_LISTS,
            "Still present under the optimized plan:\n- Shortfall risk\n- Bridge to Social "
            "Security\n- Income valley\nIt got worse, from 2 years to 6 years. It is new under "
            "the optimized plan.\n",
        ),
        # Called new in the same breath; the base plan's figure too small to count.
        (NEW_STATUS, "Income valley (new under the optimized plan) is also flagged."),
        (NEW_STATUS, "Income valley is also flagged under the optimized plan, as a new weakness."),
        (
            NEW_STATUS,
            "Income valley exists in the base plan as a figure (2 years) but is a weakness "
            "only under the optimized plan, so it is new.",
        ),
        (
            NEW_STATUS,
            "Income valley is on both plans as a measure, but it is a weakness only under the "
            "optimized plan, so it is new.",
        ),
        (NEW_STATUS, NEW_STATUS + " It is not new as a measure, only as a weakness."),
        # "Persists while", "lingers, as": how long, not a status.
        (NEW_STATUS, NEW_STATUS + " It persists while the plan lives on taxable or Roth savings."),
        (NEW_STATUS, NEW_STATUS + " It lingers, as the optimizer leaves those years open."),
    ],
)
def test_a_new_weakness_called_new_in_other_words_passes(new_packet, new_reply, old, new):
    decision = output_guard(swap(new_reply, old, new), new_packet)
    assert (decision.passed, decision.lenient_passed) == (True, True), decision.failed()


# The same read for each weakness the library has, made new in turn: nothing in it is
# tied to the income valley, the only weakness new on the 144 benchmark records.
NEW_VALUES = {
    "income_valley": (2.0, 6.0),
    "bracket_usage": (0.0, 3.0),
    "shortfall_risk": (0.30, 0.42),
    "rmd_pressure": (0.05, 0.15),
    "early_access": (0.0, 2.0),
    "ss_bridge": (0.385, 0.385),
}
# Forms with {L} the new weakness, {S} its status sentence, {R} and {Rand} the weaknesses
# still present; "S" swaps the status sentence, "N" the two closing lists.
CALLED_STILL_PRESENT = [
    ("S", "{L}: still present."),
    ("S", "{L} remains a weakness."),
    ("S", "{L} got worse and is still present."),
    ("S", "{L} is, like the others, still present."),
    ("S", "{L} was a weakness under the base plan too."),
    ("S", "{L} is present under both plans."),
    ("S", "{S} It is still present."),
    ("S", "{S} Again, it is still present."),
    ("S", "None of this was resolved, and {L} still remains."),
    ("S", "{L} (still present) got worse."),
    ("S", "\n**{L}**\nStatus: still present.\n"),
    ("S", "{L} carried over from the base plan."),
    ("S", "{L} is not new."),
    ("N", "Still present under the optimized plan: {R}, {L}."),
    ("N", "{Rand} and {L} remain under the optimized plan."),
    ("N", "{Rand} remain, as does {L}."),
    ("N", "{Rand} remain, and so does {L}."),
    ("N", "The weaknesses that remain include {Rand} and {L}."),
    ("N", "Still present after optimization: {R}, plus {L}."),
    ("N", "\n### Still present under the optimized plan\n{Rbullets}\n- {L}\n"),
    ("N", "\n| Weakness | Status |\n|---|---|\n{Rrows}\n| {L} | Still present |\n"),
    ("S", "{S} It's still a weakness under the optimized plan."),
    ("S", "The {L} weakness remains."),
    ("S", "{L} is still a weakness, as it was under the base plan."),
    ("N", "Still present under the optimized plan: {R}. {L} too."),
]
CALLED_NEW = [
    ("S", "{L} is new under the optimized plan."),
    ("S", "{S} It remains the only new weakness."),
    ("S", "Does {L} carry over from the base plan? No: it is new under the optimized plan."),
    ("S", "{L} is new under the optimized plan. It did not carry over from the base plan."),
    ("N", "New under the optimized plan: {L} | Still present: {R}."),
    ("N", "Still present: {R}. The one weakness not carried over from the base plan is {L}."),
    ("N", "Still present: {R}. The remaining weakness is {L}, which is new."),
    ("N", "In addition to {L}, {Rand} are still present."),
    ("N", "All but {L} are still present under the optimized plan."),
    (
        "N",
        "\n### Still present under the optimized plan\n{Rbullets}\n\n"
        "### New under the optimized plan\n- {L}\n",
    ),
    ("N", "{L} (new), {Rand} (all still present)."),
    ("N", "Still present under the optimized plan: {R}; {L} is the newcomer."),
    ("S", "{L} exists in the base plan as a figure, but not as a weakness: it is new."),
    ("S", "{S} It persists while the plan lives on savings."),
]


def _each_new(weakness_id):
    """A packet with ``weakness_id`` new and at least two weaknesses still present, its
    code-written reply, and the forms' substitutions and anchors."""
    from analyst_agent.weaknesses import interim

    weaknesses = dict(WEAKNESSES)
    base, optimized = NEW_VALUES[weakness_id]
    weaknesses[weakness_id] = ((base, False), (optimized, True))
    still = [w for w, ((_, b), (_, o)) in weaknesses.items() if b and o]
    for extra in ("rmd_pressure", "shortfall_risk", "ss_bridge"):
        if len(still) >= 2:
            break
        if extra != weakness_id and extra not in still:
            weaknesses[extra] = ((0.2, True), (0.1, True))
            still.append(extra)
    packet = build_packet(
        _comparison(weaknesses),
        request_id="req-g",
        packet_id="p-g",
        market_set="loop-v0",
        optimization=_optimization(FUNDED, "maxBequest"),
    )
    reply = standard_honest_reply(packet)
    label = interim.LABELS[weakness_id]
    status = f"{label}: new under the optimized plan."
    lists = re.search(
        r"Still present under the optimized plan: ([^.]*)\. New under the optimized plan: "
        + re.escape(label)
        + r"\.",
        reply,
    )
    assert lists, reply
    labels = lists.group(1).split(", ")
    assert sorted(labels) == sorted(interim.LABELS[w] for w in still)
    words = {
        "L": label,
        "S": status,
        "R": ", ".join(labels),
        "Rand": ", ".join(labels[:-1]) + " and " + labels[-1],
        "Rbullets": "\n".join(f"- {x}" for x in labels),
        "Rrows": "\n".join(f"| {x} | Still present |" for x in labels),
    }
    return packet, reply, {"S": status, "N": lists.group(0)}, words


def _called_still_present(packet, text, label):
    check = next(c for c in output_guard(text, packet).checks if c.name == "status_words")
    return any(i["label"] == label and "remaining" in i["found"] for i in check.items)


@pytest.mark.parametrize("weakness_id", sorted(NEW_VALUES))
def test_each_weakness_new_reads_the_same(weakness_id):
    packet, reply, anchors, words = _each_new(weakness_id)
    (claim,) = [c for c in packet.claims if c.label == words["L"]]
    assert claim.status == "new"
    decision = output_guard(reply, packet)
    assert decision.passed and decision.lenient_passed, decision.failed()
    assert all(anchor in reply for anchor in anchors.values())
    wrong = [
        (form, expected)
        for expected, forms in ((True, CALLED_STILL_PRESENT), (False, CALLED_NEW))
        for where, form in forms
        if _called_still_present(
            packet, swap(reply, anchors[where], form.format(**words)), words["L"]
        )
        != expected
    ]
    assert not wrong
