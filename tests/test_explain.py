"""The claims contract and the output guard."""

from analyst_agent import Analyst
from analyst_agent.agent import Wording
from analyst_agent.contracts import Comparison
from analyst_agent.explain.claims import build_packet
from analyst_agent.explain.guard import output_guard
from analyst_agent.fixtures import demo_deps, job_loss_at_58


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


def packet_for(comparison: Comparison):
    return build_packet(comparison, request_id="req-t", packet_id="p", market_set="loop-v0")


def test_every_reported_weakness_is_must_say_and_named():
    packet = packet_for(demo_comparison())
    weakness_claims = [c for c in packet.claims if c.kind == "weakness"]
    assert len(weakness_claims) == 3
    for claim in weakness_claims:
        assert claim.tag == "must_say"
        assert claim.anchors[0] in claim.statement  # the label
        assert all(f.display in claim.anchors for f in claim.figures)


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
    assert claim.statement.startswith("No weakness the library checks remains")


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
