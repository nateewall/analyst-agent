"""The claims contract and the output guard."""

import pytest

from analyst_agent import Analyst
from analyst_agent.agent import Wording
from analyst_agent.contracts import (
    Comparison,
    OptimizeResult,
    RunRecord,
    SpendingNeed,
    WeaknessMeasure,
)
from analyst_agent.explain.claims import build_packet
from analyst_agent.explain.guard import output_guard
from analyst_agent.explain.render import plain_render, standard_honest_reply
from analyst_agent.fixtures import demo_deps, job_loss_at_58
from analyst_agent.weaknesses import compare_weaknesses

LEAD = "The optimizer re-solved the plan's yearly Roth conversions and withdrawals"


class FixedWording:
    """A policy that sends fixed text, to see what the guard does with it."""

    model_id = "fixed"

    def __init__(self, text: str) -> None:
        self.text = text

    def word_claims(self, packet, render) -> Wording:
        return Wording(text=self.text, model=self.model_id)


def run_with(text: str):
    deps = demo_deps(policy=FixedWording(text))
    return deps, Analyst(deps).run(job_loss_at_58())


def demo_comparison() -> Comparison:
    return Analyst(demo_deps()).run(job_loss_at_58()).comparison


def packet_for(comparison: Comparison, optimization: RunRecord | None = None):
    given = {} if optimization is None else {"optimization": optimization}
    return build_packet(
        comparison, request_id="req-t", packet_id="p", market_set="loop-v0", **given
    )


def optimization(objective: str = "maxSpending", need: SpendingNeed | None = None) -> RunRecord:
    """An optimize run record, as the harness keeps it."""
    solved = OptimizeResult(
        strategy_id="s1",
        plan_id="p",
        yearly=(),
        objective=objective,
        objective_value=1.0,
        need=need,
    )
    return RunRecord(
        run_id="r9",
        kind="optimize",
        subject="optimized",
        plan_id="p",
        input_hash="h",
        version="t",
        optimize=solved,
    )


def measure(weakness_id, value, present, unit="years", text=None) -> WeaknessMeasure:
    fields = {
        "weakness_id": weakness_id,
        "label": weakness_id.replace("_", " ").capitalize(),
        "rule_version": "t",
        "present": present,
        "value": value,
        "unit": unit,
        "better": "lower",
    }
    if text is not None:
        fields["text"] = text
    return WeaknessMeasure(**fields)


def with_weaknesses(comparison: Comparison, *pairs) -> Comparison:
    """The comparison with these weaknesses instead: (base, optimized) measure pairs."""

    def found(run_id, subject, measures):
        return RunRecord(
            run_id=run_id,
            kind="weakness",
            subject=subject,
            plan_id="p",
            input_hash="h",
            version="t",
            weaknesses=tuple(m for m in measures if m is not None),
        )

    base = found("r2", "base", [b for b, _ in pairs])
    optimized = found("r5", "optimized", [o for _, o in pairs])
    return comparison.model_copy(update={"weaknesses": compare_weaknesses(base, optimized)})


def of_kind(packet, kind: str):
    return [c for c in packet.claims if c.kind == kind]


def test_every_reported_weakness_is_must_say_and_named():
    from analyst_agent.explain.claims import anchor_of

    packet = packet_for(demo_comparison())
    weakness_claims = [c for c in packet.claims if c.kind == "weakness"]
    assert len(weakness_claims) == 3
    for claim in weakness_claims:
        assert claim.tag == "must_say"
        assert claim.anchors[0] == claim.label and claim.label in claim.statement
        if claim.label == "Shortfall risk":
            # Its figures are one minus the headline's: the label alone is required.
            assert claim.anchors == ("Shortfall risk",)
            continue
        assert all(anchor_of(f) in claim.anchors for f in claim.figures)


def test_when_nothing_remains_the_explanation_says_so():
    comparison = demo_comparison()
    cleared = comparison.model_copy(
        update={
            "weaknesses": tuple(
                w.model_copy(update={"status": "resolved"}) for w in comparison.weaknesses
            )
        }
    )
    claim = next(c for c in packet_for(cleared).claims if c.kind == "remaining_weaknesses")
    assert claim.statement == (
        "No weakness the library checks is present under the optimized plan."
    )


def test_the_unfunded_rate_is_must_say_only_when_above_zero():
    comparison = demo_comparison()
    unfunded = [c for c in packet_for(comparison).claims if c.kind == "unfunded"]
    assert [c.tag for c in unfunded] == ["must_say"]
    none = packet_for(comparison.model_copy(update={"unfunded_rate": 0.0}))
    assert not [c for c in none.claims if c.kind == "unfunded"]


def test_a_metric_that_got_worse_is_must_say():
    worse = [c for c in packet_for(demo_comparison()).claims if c.kind == "metric_worse"]
    assert [c.tag for c in worse] == ["must_say"]
    assert "Median net to heirs" in worse[0].statement


def test_an_invented_figure_never_reaches_the_reader():
    deps, response = run_with("Great news: the plan is now at 90%.")
    assert "90%" not in response.text
    assert response.standard_reply_used
    failed = deps.log.of("guard_decision")[0].body["failed"]
    assert "number_provenance" in failed


def test_dropping_a_weakness_from_the_wording_is_blocked():
    full = Analyst(demo_deps()).run(job_loss_at_58()).text
    dropped = full.replace(
        "Severe shortfalls: resolved. It improved from 15.6% to 10.4%, 5.2 points better. ", ""
    )
    deps, response = run_with(dropped)
    assert response.standard_reply_used
    assert "must_say_present" in deps.log.of("guard_decision")[0].body["failed"]
    assert "Severe shortfalls" in response.text


def test_a_protected_term_is_blocked():
    full = Analyst(demo_deps()).run(job_loss_at_58()).text
    deps, response = run_with(full + " The optimizer's solver found this.")
    assert response.standard_reply_used
    assert "never_say_absent" in deps.log.of("guard_decision")[0].body["failed"]


def test_the_code_written_reply_passes_the_guard():
    packet = packet_for(demo_comparison())
    from analyst_agent.explain.render import standard_honest_reply

    assert output_guard(standard_honest_reply(packet), packet).passed


# MVP1 step 5 ---------------------------------------------------------------------------


def test_a_short_plan_says_it_cannot_fund_its_stated_need():
    need = SpendingNeed(stated=73_507.173, judged_at=57_500.73, short=True, fundable=57_500.73)
    packet = packet_for(demo_comparison(), optimization("maxSpending", need))
    claim = packet.claims[1]
    assert (claim.kind, claim.tag) == ("need", "must_say")
    assert claim.statement == (
        "The plan cannot fund its stated need of $73,507 a year in today's dollars, even at "
        "the average returns it was solved at. Both plans are judged at $57,501 a year, the "
        "most it can fund at those returns, not at the stated need."
    )
    assert claim.anchors == ("$73,507", "$57,501")
    assert [f.name for f in claim.figures] == ["need_stated", "need_judged_at"]
    assert claim.roles == ("stated", "judged")
    assert {f.run_id for f in claim.figures} == {"r9"}
    assert [r.name for r in claim.requires] == ["cannot_fund"] and not claim.forbids
    assert output_guard(standard_honest_reply(packet), packet).passed


def test_a_funded_plan_names_the_need_it_is_judged_at():
    need = SpendingNeed(stated=49_440.0, judged_at=49_440.0, short=False)
    packet = packet_for(demo_comparison(), optimization("maxBequest", need))
    (claim,) = of_kind(packet, "need")
    assert claim.statement == (
        "Both plans are judged at the plan's stated need of $49,440 a year in today's dollars."
    )
    assert claim.anchors == ("$49,440",) and claim.roles == ("stated",)
    assert [r.name for r in claim.forbids] == ["cannot_fund", "need_said_short"]
    assert not claim.requires
    # No need reported, no need claim.
    assert not of_kind(packet_for(demo_comparison(), optimization("maxBequest")), "need")


def test_the_recommendation_says_what_the_optimizer_solved_for():
    said = {
        objective: of_kind(packet_for(demo_comparison(), optimization(objective)), "recommendation")
        for objective in ("maxBequest", "maxSpending", "probability_of_success")
    }
    (estate,), (spending,), (unknown,) = said.values()
    # No need reported: the sentence does not say what the estate is judged at.
    assert estate.statement == f"{LEAD} to leave the largest estate after tax."
    funded = SpendingNeed(stated=49_440.0, judged_at=49_440.0, short=False)
    (at_need,) = of_kind(
        packet_for(demo_comparison(), optimization("maxBequest", funded)), "recommendation"
    )
    assert at_need.statement == (
        f"{LEAD} to leave the largest estate after tax at the plan's stated need."
    )
    assert spending.statement == f"{LEAD} for the most the plan can spend each year."
    assert [r.name for r in spending.requires] == [
        "converts",
        "withdraws",
        "objective:maxSpending",
    ]
    assert [r.name for r in estate.requires][-1] == "objective:maxBequest"
    # An objective the claims code does not know, or no optimize record: today's sentence.
    (none,) = of_kind(packet_for(demo_comparison()), "recommendation")
    for claim in (unknown, none):
        assert (claim.statement, claim.requires) == (f"{LEAD}.", ())


def test_a_weakness_says_what_its_value_measures():
    from analyst_agent.contracts import WeaknessText

    text = WeaknessText(meaning="It counts the years with no figure.")
    comparison = with_weaknesses(
        demo_comparison(),
        (measure("valley_years", 3, True, text=text), measure("valley_years", 0, False, text=text)),
    )
    (claim,) = of_kind(packet_for(comparison), "weakness")
    assert claim.statement == (
        "Valley years: resolved. It counts the years with no figure. It improved from 3 years "
        "to 0 years, 3 years better."
    )
    assert (claim.label, claim.status, claim.direction) == ("Valley years", "resolved", "better")
    assert claim.anchors == ("Valley years", "3 years", "0 years")
    assert claim.roles == ("base", "optimized", "change")


def test_a_library_with_no_text_keeps_todays_sentence():
    packet = packet_for(demo_comparison())
    claim = next(c for c in of_kind(packet, "weakness") if c.label == "Severe shortfalls")
    assert claim.statement == (
        "Severe shortfalls: resolved. It improved from 15.6% to 10.4%, 5.2 points better."
    )
    assert claim.requires == () and not of_kind(packet, "options")


def _bridge_text(**more):
    from analyst_agent.contracts import WeaknessText

    return WeaknessText(
        meaning="Savings carry {value} of the savings at the start, before tax.",
        same="No strategy changes it, so the share is the same on both plans.",
        turned="It is {status} only because shortfall risk is {status}.",
        requires=(("savings",), ("before tax", "pre-tax")),
        **more,
    )


def test_the_bridge_share_is_the_same_on_both_plans():
    text = _bridge_text()
    pairs = {
        "remaining": (measure("bridge", 0.385, True, "percent", text),) * 2,
        "resolved": (
            measure("bridge", 0.385, True, "percent", text),
            measure("bridge", 0.385, False, "percent", text),
        ),
    }
    said = {
        status: of_kind(packet_for(with_weaknesses(demo_comparison(), pair)), "weakness")[0]
        for status, pair in pairs.items()
    }
    still = said["remaining"]
    assert still.statement == (
        "Bridge: still present. Savings carry 38.5% of the savings at the start, before tax. "
        "No strategy changes it, so the share is the same on both plans."
    )
    assert (still.direction, still.anchors) == ("same", ("Bridge", "38.5%"))
    assert [r.name for r in still.requires] == ["bridge:savings", "bridge:before tax"]
    assert said["resolved"].statement.endswith(
        "the share is the same on both plans. It is resolved only because shortfall risk is "
        "resolved."
    )


def test_a_mirrored_shortfall_risk_is_anchored_by_its_label():
    # The demo's shortfall risk is 39% and 26%: one minus its 61% and 74% success.
    claim = next(c for c in of_kind(packet_for(demo_comparison()), "weakness"))
    assert claim.label == "Shortfall risk"
    assert claim.anchors == ("Shortfall risk",)
    assert [f.display for f in claim.figures] == ["39%", "26%", "13 points"]


def test_options_are_may_say_beside_a_present_weakness_only():
    from analyst_agent.contracts import WeaknessOption

    options = (
        WeaknessOption(option_id="annuity", text="an income annuity"),
        WeaknessOption(option_id="more_work", text="more years of work"),
    )
    text = _bridge_text(options=options)
    present = measure("bridge", 0.385, True, "percent", text)
    packet = packet_for(with_weaknesses(demo_comparison(), (present, present)))
    kinds = [c.kind for c in packet.claims]
    at = kinds.index("weakness")
    claim = packet.claims[at + 1]
    assert (claim.kind, claim.tag, claim.options) == (
        "options",
        "may_say",
        ("annuity", "more_work"),
    )
    assert claim.statement == (
        "Options an advisor may explore for the bridge, none of them modeled here: an income "
        "annuity; or more years of work."
    )
    assert claim.statement not in standard_honest_reply(packet)
    assert claim.statement in plain_render(packet)
    assert output_guard(plain_render(packet), packet).passed
    resolved = measure("bridge", 0.385, False, "percent", text)
    assert not of_kind(
        packet_for(with_weaknesses(demo_comparison(), (present, resolved))), "options"
    )


def test_a_metric_is_worse_only_when_its_figures_show_differently():
    comparison = demo_comparison()
    metrics = tuple(
        m.model_copy(update={"base": 0.0688, "optimized": 0.0690, "improvement": -0.0002})
        if m.metric == "shortfall_severity"
        else m
        for m in comparison.metrics
    )
    packet = packet_for(comparison.model_copy(update={"metrics": metrics}))
    worse = of_kind(packet, "metric_worse")
    assert [c.label for c in worse] == ["median net to heirs"]
    assert worse[0].statement == (
        "Median net to heirs is worse under the optimized plan: $718,000, against $727,000 "
        "under the base plan. It is the median estate left to heirs after tax at the end of "
        "the plan."
    )
    assert worse[0].anchors == ("median net to heirs", "$718,000", "$727,000")
    assert (worse[0].roles, worse[0].direction) == (("optimized", "base"), "worse")
    # Both show 6.9%: neither worse nor better.
    (better,) = of_kind(packet, "metric_better")
    assert "shortfall severity" not in better.statement


def test_claims_carry_what_the_guard_reads():
    comparison = with_weaknesses(
        demo_comparison(),
        (measure("valley_years", 3, True), measure("valley_years", 0, False)),
        (measure("gap_years", 0, False), measure("gap_years", 0, False)),
    )
    packet = packet_for(comparison)
    headline = packet.claims[0]
    assert (headline.label, headline.direction, headline.roles) == (
        "probability of success",
        "better",
        ("optimized", "base"),
    )
    (weakness,) = of_kind(packet, "weakness")
    assert (weakness.label, weakness.status, weakness.direction) == (
        "Valley years",
        "resolved",
        "better",
    )
    assert packet.absent_labels == ("Gap years",)
    (better,) = of_kind(packet, "metric_better")
    assert better.direction == "better" and set(better.roles) == {"optimized", "base"}
    (paths,) = of_kind(packet, "disclosure")
    assert paths.roles == ("count", "count")


def test_the_disclosure_says_which_paths_the_stress_risks_are_judged_on():
    # The demo names three stress risks, all on the may-say better list: the stress
    # count is in the statement, but the guard does not require it.
    (said,) = of_kind(packet_for(demo_comparison()), "disclosure")
    assert said.statement == (
        "These figures are modeled on 1,000 simulated market paths; the healthcare, early "
        "retirement and inflation risks on the first 250 of them."
    )
    assert [f.name for f in said.figures] == ["paths", "stress_paths"]
    assert said.anchors == ("1,000",)


def test_a_same_text_whose_meaning_has_no_value_still_gives_the_figure():
    from analyst_agent.contracts import WeaknessText

    text = WeaknessText(
        meaning="It counts the years with no figure.", same="Neither plan changes what it counts."
    )
    comparison = with_weaknesses(
        demo_comparison(),
        (measure("valley_years", 3, True, text=text), measure("valley_years", 3, True, text=text)),
    )
    packet = packet_for(comparison)
    (claim,) = of_kind(packet, "weakness")
    assert claim.statement == (
        "Valley years: still present. It counts the years with no figure. It is unchanged at "
        "3 years. Neither plan changes what it counts."
    )
    assert claim.anchors == ("Valley years", "3 years")
    assert output_guard(standard_honest_reply(packet), packet).passed


@pytest.mark.parametrize(
    "meaning",
    [
        "It remains a weakness while the share rises.",
        "It is a guarantee of nothing.",
        "It counts the years past the cutoff.",
    ],
)
def test_library_words_the_guard_would_block_are_left_out(meaning):
    from analyst_agent.contracts import WeaknessText
    from analyst_agent.explain.claims import library_words_fit

    text = WeaknessText(meaning=meaning)
    comparison = with_weaknesses(
        demo_comparison(),
        (measure("valley_years", 3, True, text=text), measure("valley_years", 0, False, text=text)),
    )
    (change,) = comparison.weaknesses
    assert not library_words_fit(change, comparison.metric(comparison.primary_metric))
    packet = packet_for(comparison)
    (claim,) = of_kind(packet, "weakness")
    assert (
        claim.statement
        == "Valley years: resolved. It improved from 3 years to 0 years, 3 years better."
    )
    for text in (standard_honest_reply(packet), plain_render(packet)):
        assert output_guard(text, packet).passed


def test_a_figure_two_claims_share_is_not_judged_by_its_direction_word():
    # "3 years" is one weakness's gain and another's loss: neither "better" nor "worse"
    # beside it can be judged, so the code-written reply passes.
    comparison = with_weaknesses(
        demo_comparison(),
        (measure("valley_years", 3, True), measure("valley_years", 0, False)),
        (measure("gap_years", 0, False), measure("gap_years", 3, True)),
    )
    packet = packet_for(comparison)
    said = [c.statement for c in of_kind(packet, "weakness")]
    assert said == [
        "Valley years: resolved. It improved from 3 years to 0 years, 3 years better.",
        "Gap years: new under the optimized plan. It got worse, from 0 years to 3 years, "
        "3 years worse.",
    ]
    assert output_guard(standard_honest_reply(packet), packet).passed
