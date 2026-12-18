"""The model-backed policy, driven by a fake chat model so no key is needed."""

import json

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from analyst_agent import Analyst
from analyst_agent.agent import LLMPolicy
from analyst_agent.contracts import TaxYear
from analyst_agent.engines import Engines, StubEngine
from analyst_agent.fixtures import demo_deps, job_loss_at_58


class FakeModel(BaseChatModel):
    """Words the claims by joining their statements, with optional misbehaviour."""

    misbehave: str = ""
    seen: list = []

    @property
    def _llm_type(self) -> str:
        return "fake"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        self.seen.append(list(messages))
        claims = json.loads(messages[-1].content)["claims"]
        if self.misbehave == "refuse":
            reply = AIMessage(content="", response_metadata={"stop_reason": "refusal"})
        elif self.misbehave == "invent":
            reply = AIMessage(content="About 90% now.")
        else:
            text = " ".join(c["statement"] for c in claims)
            reply = AIMessage(
                content=[{"type": "text", "text": text}],
                response_metadata={"model_name": "fake-haiku"},
                usage_metadata={"input_tokens": 2100, "output_tokens": 320, "total_tokens": 2420},
            )
        return ChatResult(generations=[ChatGeneration(message=reply)])


def run(misbehave: str = ""):
    model = FakeModel(misbehave=misbehave, seen=[])
    deps = demo_deps(policy=LLMPolicy(model))
    return deps, model, Analyst(deps).run(job_loss_at_58())


def test_the_model_words_the_claims_and_its_tokens_are_logged():
    deps, model, response = run()
    assert (response.status, response.standard_reply_used) == ("answered", False)
    render = deps.log.of("render")[0].body
    assert (render["model"], render["input_tokens"], render["output_tokens"]) == (
        "fake-haiku",
        2100,
        320,
    )
    assert render["seconds"] is not None


def test_the_model_makes_one_call_and_sees_only_the_claims():
    _, model, _ = run()
    assert len(model.seen) == 1
    system, user = model.seen[0]
    assert "name each weakness exactly as labelled" in system.content
    payload = json.loads(user.content)
    assert set(payload) == {"claims", "never_say"}
    assert "seed" in payload["never_say"]


def test_the_payload_is_compact_and_names_each_claims_kind():
    from analyst_agent.agent.prompts import PROMPTS_VERSION

    _, model, response = run()
    system, user = model.seen[0]
    assert PROMPTS_VERSION == "0.4.0"
    assert "Do not state any line, cutoff or level at which a weakness counts." in system.content
    assert "When the claims include phase claims, code prints a table" in system.content
    assert "keeps those years in the sentence that gives its figures" in system.content
    payload = json.loads(user.content)
    assert user.content == json.dumps(payload, separators=(",", ":"))
    claims = payload["claims"]
    assert claims[0] == {
        "id": "c1",
        "kind": "headline",
        "tag": "must_say",
        "statement": "The optimized plan's probability of success is 74%, against 61% for the "
        "base plan.",
        "figures": ["74%", "61%"],
    }
    # Only what the model words: no headline flag, anchors, roles or requirements. The
    # stub's comparison has no phases, so no claim has lines.
    assert all(set(c) <= {"id", "kind", "tag", "statement", "figures"} for c in claims)
    assert "figures" not in next(c for c in claims if c["kind"] == "recommendation")
    assert [c["id"] for c in claims] == [
        c.claim_id for c in response.claims.claims if c.tag != "never_say"
    ]
    assert len(payload["never_say"]) == len(set(payload["never_say"]))


def test_a_refusal_sends_the_code_written_reply():
    deps, _, response = run("refuse")
    assert response.status == "answered" and response.standard_reply_used
    assert deps.log.of("render")[0].body["declined"] is True


def test_an_invented_figure_from_the_model_never_reaches_the_reader():
    _, _, response = run("invent")
    assert "90%" not in response.text
    assert response.standard_reply_used


def _a_year(**values) -> TaxYear:
    """One yearly row, as a simulator that computes them would give it (MVP1 step 3)."""
    money = {
        name: 1234.56
        for name, field in TaxYear.model_fields.items()
        if field.annotation is float and name not in ("price_index", "marginal_rate")
    }
    row = money | {
        "year": 2026,
        "plan_year": 0,
        "ages": (66,),
        "price_index": 1.0,
        "funded": True,
        "irmaa_tier": 2,
        "marginal_rate": 0.22,
        "bracket_rates": (0.1, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37),
        "bracket_tops": (12_400.0, 50_400.0, 105_700.0, 201_775.0, 256_225.0, 640_600.0, None),
        "bracket_room": 4321.0,
        "conversion_room": 4321.0,
    }
    return TaxYear(**(row | values))


def test_the_yearly_rows_reach_neither_the_packet_nor_the_model():
    # SimulateResult.yearly is logged, not reported (MVP1 step 3): the same run with and
    # without rows sends the model the same messages and says the same thing. Since
    # build step 2 the comparison also holds the phases built from the rows; the stub
    # names no replay rules, so it is served packet 1, which does not read them.
    class WithYears(StubEngine):
        def simulate(self, plan, solution, market_set):
            result = super().simulate(plan, solution, market_set)
            years = (_a_year(), _a_year(year=2027, plan_year=1, bracket_room=None))
            return result.model_copy(update={"yearly": years})

    runs = {}
    for name, engine in (("without", StubEngine()), ("with", WithYears())):
        model = FakeModel(seen=[])
        deps = demo_deps(engines=Engines(engine, engine), policy=LLMPolicy(model))
        runs[name] = deps, model, Analyst(deps).run(job_loss_at_58())
    (plain, plain_model, before), (deps, model, after) = runs["without"], runs["with"]
    assert after.status == "answered" and not after.standard_reply_used
    assert after.claims.claims == before.claims.claims
    phase_fields = {
        "phases",
        "changes",
        "rollup",
        "links",
        "path_evidence",
        "path_traces",
        "placements",
        "tags",
        "comparison_rules",
        "undo",
    }
    assert after.comparison.model_dump(exclude=phase_fields) == before.comparison.model_dump(
        exclude=phase_fields
    )
    assert after.comparison.phases and after.comparison.comparison_rules == "phases-0.3"
    assert not before.comparison.phases and before.comparison.comparison_rules is None
    assert after.text == before.text
    assert [m.content for m in model.seen[0]] == [m.content for m in plain_model.seen[0]]
    assert "1234.56" not in json.dumps([m.content for m in model.seen[0]])
    # The rows are on each simulation's engine_run record, and, as the phases' sums, on
    # the comparison record; nowhere else.
    simulated = [r.body for r in deps.log.of("engine_run") if r.body["run_kind"] == "simulate"]
    assert [len(r["yearly"]) for r in simulated] == [2, 2]
    assert simulated[0]["yearly"][1]["bracket_tops"][-1] is None
    others = [r for r in deps.log.records if r.kind not in ("engine_run", "comparison")]
    assert "1234.56" not in json.dumps([r.body for r in others], default=str)
    blank = [r.body for r in plain.log.of("engine_run") if r.body["run_kind"] == "simulate"]
    assert [r["yearly"] for r in blank] == [[], []]


def test_with_phases_the_payload_sends_each_line_as_its_noun_and_two_figures():
    # Packet 2 served (cashflow phases, build step 6): a phase's and the roll-up's lines
    # reach the model as their noun and the two plans' displays, nothing else.
    from test_run import _phased_engines

    model = FakeModel(seen=[])
    deps = demo_deps(engines=_phased_engines(), policy=LLMPolicy(model))
    response = Analyst(deps).run(job_loss_at_58())
    assert response.status == "answered"
    payload = json.loads(model.seen[0][1].content)
    claims = payload["claims"]
    assert all(set(c) <= {"id", "kind", "tag", "statement", "figures", "lines"} for c in claims)
    phase = next(c for c in claims if c["kind"] == "phase")
    served = next(c for c in response.claims.claims if c.claim_id == phase["id"])
    assert phase["lines"] == [
        {"noun": x.noun, "optimized": x.optimized.display, "base": x.base.display}
        for x in served.lines
    ]
    assert all(set(x) == {"noun", "optimized", "base"} for c in claims for x in c.get("lines", []))
    assert "lines" in next(c for c in claims if c["kind"] == "rollup")
    # No label, status, direction, role, requirement, forbid, tag or placement.
    text = model.seen[0][1].content
    for key in (
        '"labels"',
        '"status"',
        '"direction"',
        '"roles"',
        '"requires"',
        '"forbids"',
        '"tags"',
        '"placements"',
        '"moved"',
        '"must_say"',
        '"group"',
    ):
        assert key + ":" not in text, key
