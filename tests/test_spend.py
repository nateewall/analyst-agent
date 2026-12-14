"""The spend cap: the ledger, prices, and the metered model-backed policy. No key or
network: the Anthropic client's request is replaced by a canned reply."""

import json
import math
import threading

import pytest

from analyst_agent import Analyst
from analyst_agent.agent import LLMPolicy
from analyst_agent.agent.llm import _usage
from analyst_agent.agent.spend import (
    KNOWN_PRICES,
    Price,
    SpendCapReached,
    SpendLedger,
    SpendLedgerCorrupt,
    SpendLedgerUnusable,
    UnpricedUsage,
    cost_of,
    price_for,
    worst_case,
)
from analyst_agent.cli import _spend_line
from analyst_agent.config import DEFAULT_MODEL, Settings
from analyst_agent.fixtures import demo_deps, job_loss_at_58
from analyst_agent.plugins import PluginError

PRICE = Price(0.10, 0.50, long_input=0.50, long_output=2.50, long_after=100_000)


# prices ------------------------------------------------------------------------------


def test_the_default_model_is_priced_and_others_need_prices():
    assert price_for(Settings()) == KNOWN_PRICES[DEFAULT_MODEL] == PRICE
    with pytest.raises(PluginError, match="no price is known"):
        price_for(Settings(model="another-model"))
    priced = Settings(model="another-model", price_input_per_mtok=1, price_output_per_mtok=5)
    assert price_for(priced) == Price(1, 5)
    with pytest.raises(PluginError, match="both"):
        price_for(Settings(model="another-model", price_input_per_mtok=1))


def test_a_reply_costs_its_tokens_with_cache_reads_and_writes():
    usage = {"input_tokens": 1000, "output_tokens": 200}
    assert cost_of(usage, PRICE) == pytest.approx((1000 * 0.10 + 200 * 0.50) / 1e6)
    # Reads at 0.1x; a write without its duration at the 1-hour 2x; a 5-minute write 1.25x.
    usage |= {"cache_read_input_tokens": 300, "cache_creation_input_tokens": 50}
    assert cost_of(usage, PRICE) == pytest.approx((1130 * 0.10 + 100) / 1e6)
    usage["cache_creation"] = {"ephemeral_5m_input_tokens": 50}
    assert cost_of(usage, PRICE) == pytest.approx((1092.5 * 0.10 + 100) / 1e6)


def test_a_long_prompt_is_billed_at_the_long_context_prices():
    usage = {"input_tokens": 150_000, "output_tokens": 1000}
    assert cost_of(usage, PRICE) == pytest.approx((150_000 * 0.50 + 1000 * 2.50) / 1e6)
    # The worst case assumes the dearest region, US-only inference at 1.1x.
    assert worst_case(10_000, 16_000, 3, PRICE) == pytest.approx(
        3 * 1.1 * (10_200 * 0.10 + 16_000 * 0.50) / 1e6
    )


def test_us_only_inference_costs_more_and_an_unknown_region_is_not_guessed():
    usage = {"input_tokens": 1000, "output_tokens": 200}
    plain = cost_of(usage, PRICE)
    assert cost_of(usage | {"inference_geo": "global"}, PRICE) == plain
    assert cost_of(usage | {"inference_geo": "us"}, PRICE) == pytest.approx(1.1 * plain)
    with pytest.raises(UnpricedUsage):
        cost_of(usage | {"inference_geo": "mars"}, PRICE)


def test_prices_and_amounts_must_be_finite(tmp_path):
    with pytest.raises(ValueError, match="finite"):
        Price(math.nan, 0.5)
    with pytest.raises(ValueError, match="finite"):
        SpendLedger(tmp_path / "l.jsonl", math.inf, PRICE)
    ledger = SpendLedger(tmp_path / "l.jsonl", 1.0, PRICE)
    for bad in (math.nan, math.inf, -0.1):
        with pytest.raises(ValueError, match="finite"):
            ledger.reserve(bad)
    assert not ledger.path.exists()


# the ledger --------------------------------------------------------------------------


def test_the_ledger_holds_then_settles_and_persists(tmp_path):
    path = tmp_path / "spend.jsonl"
    ledger = SpendLedger(path, 1.0, PRICE)
    assert ledger.spent() == (0.0, 0.0)
    key = ledger.reserve(0.3)
    assert ledger.spent() == (0.0, 0.3)
    ledger.settle(key, 0.05)
    other = SpendLedger(path, 1.0, PRICE)  # a later run reads the same file
    assert other.spent() == pytest.approx((0.05, 0.0))
    other.reserve(0.2)  # never settled: a run that died mid-call keeps counting
    assert SpendLedger(path, 1.0, PRICE).spent() == pytest.approx((0.05, 0.2))


def test_a_call_that_could_pass_the_cap_is_refused_and_not_held(tmp_path):
    ledger = SpendLedger(tmp_path / "spend.jsonl", 1.0, PRICE)
    ledger.settle(ledger.reserve(0.9), 0.9)
    with pytest.raises(SpendCapReached, match=r"\$1.00 cap"):
        ledger.reserve(0.11)
    assert ledger.spent() == pytest.approx((0.9, 0.0))
    ledger.reserve(0.1)  # exactly to the cap is allowed


def test_concurrent_reservations_never_pass_the_cap(tmp_path):
    ledger = SpendLedger(tmp_path / "spend.jsonl", 10.0, PRICE)
    held, refused = [], []

    def one() -> None:
        try:
            held.append(SpendLedger(ledger.path, 10.0, PRICE).reserve(1.0))
        except SpendCapReached:
            refused.append(1)

    threads = [threading.Thread(target=one) for _ in range(25)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert (len(held), len(refused)) == (10, 15)
    assert ledger.spent() == pytest.approx((0.0, 10.0))


def test_a_line_it_cannot_read_stops_the_ledger_and_says_where(tmp_path):
    ledger = SpendLedger(tmp_path / "spend.jsonl", 1.0, PRICE)
    ledger.settle(ledger.reserve(0.2), 0.1)
    with open(ledger.path, "a") as handle:
        handle.write('{"kind": "reserve", "id": "x", "usd": NaN}\n')
    for read in (ledger.spent, lambda: ledger.reserve(0.01)):
        with pytest.raises(SpendLedgerCorrupt, match="line 3"):
            read()
    # The spend command and doctor report it instead of crashing.
    settings = Settings(spend_ledger_path=str(ledger.path))
    assert "cannot read the spend ledger" in _spend_line(settings)


def test_a_write_that_did_not_finish_is_dropped_and_cannot_spread(tmp_path):
    ledger = SpendLedger(tmp_path / "spend.jsonl", 1.0, PRICE)
    key = ledger.reserve(0.3)
    with open(ledger.path, "a") as handle:
        handle.write('{"at": "2026-12-08", "basis": "us')  # a settle cut off mid-line
    # Left out, so the reservation keeps counting: the ledger overstates.
    assert ledger.spent() == pytest.approx((0.0, 0.3))
    ledger.settle(key, 0.05)  # drops the cut-off line, then appends
    lines = ledger.path.read_text().splitlines()
    assert len(lines) == 2 and all(json.loads(line) for line in lines)
    assert ledger.spent() == pytest.approx((0.05, 0.0))


def test_a_whole_entry_missing_its_newline_still_counts(tmp_path):
    ledger = SpendLedger(tmp_path / "spend.jsonl", 1.0, PRICE)
    ledger.reserve(0.3)
    with open(ledger.path, "a") as handle:
        handle.write('{"kind": "reserve", "id": "by-hand", "usd": 0.5}')
    assert ledger.spent() == pytest.approx((0.0, 0.8))
    with pytest.raises(SpendCapReached):
        ledger.reserve(0.25)
    ledger.reserve(0.2)
    assert len(ledger.path.read_text().splitlines()) == 3
    assert ledger.spent() == pytest.approx((0.0, 1.0))


def test_without_posix_file_locks_the_ledger_refuses_to_run(tmp_path, monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "fcntl", None)
    with pytest.raises(PluginError, match="POSIX file locks"):
        SpendLedger(tmp_path / "spend.jsonl", 1.0, PRICE).reserve(0.1)


# the metered policy ------------------------------------------------------------------


class _Raw:
    headers: dict = {}

    def __init__(self, message):
        self.message = message

    def parse(self):
        return self.message


def _reply(text: str, input_tokens: int = 3000, output_tokens: int = 400):
    from anthropic.types import Message, TextBlock, Usage

    return Message.model_construct(
        id="msg_test",
        type="message",
        role="assistant",
        model=DEFAULT_MODEL,
        content=[TextBlock(type="text", text=text)],
        stop_reason="end_turn",
        stop_sequence=None,
        usage=Usage.model_construct(input_tokens=input_tokens, output_tokens=output_tokens),
    )


class _Unavailable(Exception):
    def __init__(self, status_code: int | None):
        super().__init__(f"status {status_code}")
        self.status_code = status_code


def _policy(tmp_path, monkeypatch, behave, cap=25.0):
    """The real Anthropic chat model built from the settings, its request replaced. The
    policy's waits between attempts are recorded, not slept."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-a-key")
    settings = Settings(
        policy="llm", spend_cap_usd=cap, spend_ledger_path=str(tmp_path / "l.jsonl")
    )
    policy = LLMPolicy(settings=settings)
    calls = []

    def create(payload):
        calls.append(payload)
        return behave(payload)

    object.__setattr__(policy.model, "_create", create)
    policy.waits = []
    policy._sleep = policy.waits.append
    return policy, calls


def _sequence(*steps):
    """Each call takes the next step: an exception to raise, or a reply builder."""
    queue = list(steps)

    def behave(payload):
        step = queue.pop(0)
        if isinstance(step, BaseException):
            raise step
        return step(payload)

    return behave


def _request():
    import httpx2

    return httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


def _api_error(status: int, **headers):
    import anthropic
    import httpx2

    response = httpx2.Response(status, headers=headers, request=_request())
    return anthropic.APIStatusError(f"status {status}", response=response, body=None)


def _entries(policy) -> list[dict]:
    return [json.loads(line) for line in policy.ledger.path.read_text().splitlines()]


def _word(payload) -> _Raw:
    claims = json.loads(payload["messages"][-1]["content"])["claims"]
    return _Raw(_reply(" ".join(c["statement"] for c in claims)))


def test_a_metered_run_records_its_cost_in_the_ledger_and_the_log(tmp_path, monkeypatch):
    policy, calls = _policy(tmp_path, monkeypatch, _word)
    deps = demo_deps(policy=policy)
    response = Analyst(deps).run(job_loss_at_58())
    assert response.status == "answered" and len(calls) == 1
    cost = (3000 * 0.10 + 400 * 0.50) / 1e6
    render = deps.log.of("render")[0].body
    assert render["cost_usd"] == pytest.approx(cost)
    assert policy.ledger.spent() == pytest.approx((cost, 0.0))
    attempt = deps.log.of("reply_attempt")[0].body
    assert (attempt["stop_reason"], attempt["calls"], attempt["error"]) == ("end_turn", 1, None)
    assert attempt["cost_usd"] == pytest.approx(cost) and attempt["output_tokens"] == 400
    assert attempt["text"] == response.text and attempt["sent"] == "model"
    entries = _entries(policy)
    assert [e["kind"] for e in entries] == ["reserve", "settle"]
    assert entries[1]["basis"] == "usage" and entries[1]["output_tokens"] == 400
    # The hold covered one attempt at the full reply ceiling; the policy, not the
    # client, retries.
    assert entries[0]["attempt"] == 1 and entries[0]["usd"] > 16_000 * 0.50 / 1e6
    assert policy.model.max_retries == 0 and policy.retries == 2


def test_at_the_cap_the_model_is_not_called(tmp_path, monkeypatch):
    policy, calls = _policy(tmp_path, monkeypatch, _word, cap=0.005)
    with pytest.raises(SpendCapReached):
        Analyst(demo_deps(policy=policy)).run(job_loss_at_58())
    assert calls == [] and policy.ledger.spent() == (0.0, 0.0)


@pytest.mark.parametrize(
    ("error", "attempts", "charged"),
    [
        (_Unavailable(429), 3, False),  # rate limited: retried, never billed
        (_Unavailable(400), 1, False),  # refused: final, not billed
        (ConnectionError("dropped"), 1, True),  # not an API error: final, may be billed
    ],
)
def test_a_failed_call_is_charged_only_when_it_may_have_been_billed(
    tmp_path, monkeypatch, error, attempts, charged
):
    def fail(payload):
        raise error

    policy, calls = _policy(tmp_path, monkeypatch, fail)
    deps = demo_deps(policy=policy)
    response = Analyst(deps).run(job_loss_at_58())
    # A call that fails after its retries sends the code-written reply.
    assert response.status == "answered" and response.standard_reply_used
    settled, held = policy.ledger.spent()
    assert held == 0.0 and len(calls) == attempts
    assert (settled > 0) is charged
    # Its error, attempts and cost reach the log.
    attempt = deps.log.of("reply_attempt")[0].body
    assert attempt["code_written_because"] == "call_failed" and attempt["text"] == ""
    assert attempt["error"].startswith(type(error).__name__ + ": ")
    assert attempt["calls"] == attempts and attempt["cost_usd"] == pytest.approx(settled)


def _broken(error):
    def step(*args, **detail):
        raise error

    return step


@pytest.mark.parametrize("step", ["reserve", "settle"])
def test_a_ledger_it_cannot_use_stops_the_run_and_is_not_a_failed_call(tmp_path, monkeypatch, step):
    policy, calls = _policy(tmp_path, monkeypatch, _word)
    monkeypatch.setattr(policy.ledger, step, _broken(PermissionError("read-only disk")))
    deps = demo_deps(policy=policy)
    with pytest.raises(SpendLedgerUnusable, match="read-only disk"):
        Analyst(deps).run(job_loss_at_58())
    # Not sent at all, or sent once and not retried; never a code-written reply.
    assert len(calls) == (0 if step == "reserve" else 1)
    assert deps.log.of("reply_attempt") == []


def test_an_attempt_lost_to_a_timeout_is_charged_even_when_a_retry_succeeds(tmp_path, monkeypatch):
    import anthropic

    policy, calls = _policy(
        tmp_path, monkeypatch, _sequence(anthropic.APITimeoutError(_request()), _word)
    )
    deps = demo_deps(policy=policy)
    assert Analyst(deps).run(job_loss_at_58()).status == "answered"
    entries = _entries(policy)
    assert [(e["kind"], e.get("attempt")) for e in entries] == [
        ("reserve", 1),
        ("settle", None),
        ("reserve", 2),
        ("settle", None),
    ]
    hold = entries[0]["usd"]
    assert entries[1]["usd"] == hold and "TimeoutError" in entries[1]["error"]
    total = hold + (3000 * 0.10 + 400 * 0.50) / 1e6
    assert policy.ledger.spent() == pytest.approx((total, 0.0))
    assert deps.log.of("render")[0].body["cost_usd"] == pytest.approx(total)
    assert len(calls) == 2 and 0.375 <= policy.waits[0] <= 0.5


def test_a_timeout_before_a_refusal_is_still_charged(tmp_path, monkeypatch):
    import anthropic

    policy, calls = _policy(
        tmp_path,
        monkeypatch,
        _sequence(anthropic.APITimeoutError(_request()), _api_error(400)),
    )
    deps = demo_deps(policy=policy)
    assert Analyst(deps).run(job_loss_at_58()).standard_reply_used
    attempt = deps.log.of("reply_attempt")[0].body
    assert attempt["error"].startswith("APIStatusError: ") and attempt["calls"] == 2
    entries = _entries(policy)
    assert [e["usd"] for e in entries if e["kind"] == "settle"] == [entries[0]["usd"], 0.0]
    assert policy.ledger.spent() == pytest.approx((entries[0]["usd"], 0.0))


def test_the_policy_follows_the_sdk_retry_rule(tmp_path, monkeypatch):
    policy, calls = _policy(
        tmp_path,
        monkeypatch,
        _sequence(_api_error(429, **{"retry-after": "3"}), _api_error(529), _word),
    )
    assert Analyst(demo_deps(policy=policy)).run(job_loss_at_58()).status == "answered"
    assert policy.waits[0] == 3.0 and 0.75 <= policy.waits[1] <= 1.0
    # A 5xx response is charged its hold (it may have been billed); a 429 is not.
    settles = [e["usd"] for e in _entries(policy) if e["kind"] == "settle"]
    assert settles[0] == 0.0 and settles[1] > 0
    # x-should-retry: false makes even a 5xx final.
    policy, calls = _policy(
        tmp_path, monkeypatch, _sequence(_api_error(500, **{"x-should-retry": "false"}))
    )
    deps = demo_deps(policy=policy)
    assert Analyst(deps).run(job_loss_at_58()).standard_reply_used
    assert "status 500" in deps.log.of("reply_attempt")[0].body["error"]
    assert len(calls) == 1


def test_an_unknown_region_is_settled_at_the_hold(tmp_path, monkeypatch):
    def word_far_away(payload):
        raw = _word(payload)
        raw.message.usage.inference_geo = "mars"
        return raw

    policy, _ = _policy(tmp_path, monkeypatch, word_far_away)
    Analyst(demo_deps(policy=policy)).run(job_loss_at_58())
    reserve, settle = _entries(policy)
    assert settle["usd"] == reserve["usd"] and "mars" in settle["basis"]


def test_a_model_that_retries_by_itself_cannot_be_metered(tmp_path, monkeypatch):
    from analyst_agent.agent.llm import anthropic_chat_model

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-a-key")
    ledger = SpendLedger(tmp_path / "l.jsonl", 1.0, PRICE)
    with pytest.raises(PluginError, match="must not retry by itself"):
        LLMPolicy(anthropic_chat_model(Settings()), ledger=ledger)
    LLMPolicy(anthropic_chat_model(Settings(), max_retries=0), ledger=ledger)


def test_usage_reported_only_the_langchain_way_is_read():
    from langchain_core.messages import AIMessage

    reply = AIMessage(
        "hi",
        usage_metadata={
            "input_tokens": 3500,
            "output_tokens": 400,
            "total_tokens": 3900,
            "input_token_details": {"cache_read": 400, "cache_creation": 100},
        },
    )
    assert _usage(reply) == {
        "input_tokens": 3000,
        "output_tokens": 400,
        "cache_read_input_tokens": 400,
        "cache_creation_input_tokens": 100,
    }
    assert _usage(AIMessage("hi")) is None


def test_the_spend_line_says_when_a_provider_is_not_metered(tmp_path):
    gateway = Settings(llm_provider="llm_gateway", spend_ledger_path=str(tmp_path / "l"))
    assert "not metered" in _spend_line(gateway)
    priced = Settings(
        llm_provider="llm_gateway",
        price_input_per_mtok=1,
        price_output_per_mtok=5,
        spend_ledger_path=str(tmp_path / "l"),
    )
    assert "left of the $25.00 cap" in _spend_line(priced)


def test_an_unpriced_model_is_refused_before_anything_is_sent(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-a-key")
    with pytest.raises(PluginError, match="no price is known"):
        LLMPolicy(settings=Settings(policy="llm", model="another-model"))
    off = LLMPolicy(settings=Settings(policy="llm", model="another-model", spend_cap_usd=None))
    assert off.ledger is None


# settings ----------------------------------------------------------------------------


def test_the_planning_date_and_cap_are_read_from_the_environment():
    default = Settings.from_env({})
    assert (default.planning_date, default.spend_cap_usd) == ("2026-12-06", 25.0)
    assert default.planning_day.isoformat() == "2026-12-06"
    chosen = Settings.from_env(
        {"ANALYST_AGENT_PLANNING_DATE": "today", "ANALYST_AGENT_SPEND_CAP_USD": "off"}
    )
    assert (chosen.planning_day, chosen.spend_cap_usd) == (None, None)
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        Settings.from_env({"ANALYST_AGENT_PLANNING_DATE": "12/06/2026"})
    with pytest.raises(ValueError, match="negative"):
        Settings.from_env({"ANALYST_AGENT_SPEND_CAP_USD": "-1"})
    for bad in ("nan", "inf", "-nan"):
        with pytest.raises(ValueError, match="finite"):
            Settings.from_env({"ANALYST_AGENT_SPEND_CAP_USD": bad})
        with pytest.raises(ValueError, match="finite"):
            Settings.from_env({"ANALYST_AGENT_PRICE_INPUT_PER_MTOK": bad})


def test_the_request_timeout_is_a_finite_number_of_seconds_above_zero():
    assert Settings.from_env({}).llm_timeout_s == 300.0
    assert Settings.from_env({"ANALYST_AGENT_LLM_TIMEOUT_S": "45"}).llm_timeout_s == 45.0
    for name in ("ANALYST_AGENT_LLM_TIMEOUT_S", "ANALYST_AGENT_LLM_GATEWAY_TIMEOUT_S"):
        for bad in ("inf", "nan", "0", "-5"):
            with pytest.raises(ValueError, match="finite number of seconds above zero"):
                Settings.from_env({name: bad})
        with pytest.raises(ValueError, match="number of seconds"):
            Settings.from_env({name: "soon"})


# before a paid run (MVP1 step 7) ------------------------------------------------------


def test_a_reply_that_came_without_usage_is_charged_its_worst_case(tmp_path, monkeypatch):
    def no_usage(payload):
        raw = _word(payload)
        raw.message.usage = None
        return raw

    policy, _ = _policy(tmp_path, monkeypatch, no_usage)
    deps = demo_deps(policy=policy)
    assert Analyst(deps).run(job_loss_at_58()).status == "answered"
    reserve, settle = _entries(policy)
    # LangChain fills its own usage with zeros; the reply was not free.
    assert settle["usd"] == reserve["usd"] > 0 and settle["basis"].startswith("no usage")
    attempt = deps.log.of("reply_attempt")[0].body
    assert attempt["cost_usd"] == reserve["usd"]
    # Nor are its tokens known: the log does not say zero.
    assert (attempt["input_tokens"], attempt["output_tokens"]) == (None, None)


def test_usage_that_cannot_be_right_is_not_read():
    from langchain_core.messages import AIMessage

    zeros = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
    # An Anthropic reply whose usage is missing, and text counted as no output tokens.
    assert _usage(AIMessage("hi", response_metadata={"usage": None}, usage_metadata=zeros)) is None
    assert _usage(AIMessage("hi", usage_metadata=zeros)) is None
    # No text and no output tokens can be right (an empty refusal).
    assert _usage(AIMessage("", usage_metadata=zeros))["output_tokens"] == 0
    # The same in Anthropic's own count, and a count with a side missing.
    anthropic_zeros = {"usage": {"input_tokens": 0, "output_tokens": 0}}
    assert _usage(AIMessage("hi", response_metadata=anthropic_zeros)) is None
    assert _usage(AIMessage("", response_metadata=anthropic_zeros))["output_tokens"] == 0
    no_input = {"usage": {"input_tokens": None, "output_tokens": 40}}
    assert _usage(AIMessage("hi", response_metadata=no_input)) is None


def test_another_providers_usage_field_does_not_hide_langchains():
    from langchain_core.messages import AIMessage

    reply = AIMessage(
        "hi",
        response_metadata={"usage": {"prompt_tokens": 3000, "completion_tokens": 40}},
        usage_metadata={"input_tokens": 3000, "output_tokens": 40, "total_tokens": 3040},
    )
    assert _usage(reply)["output_tokens"] == 40


@pytest.mark.parametrize("key", [None, "", "   "])
def test_no_api_key_is_refused_before_anything_is_held(tmp_path, monkeypatch, key):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    if key is not None:
        monkeypatch.setenv("ANTHROPIC_API_KEY", key)
    ledger = tmp_path / "l.jsonl"
    with pytest.raises(PluginError, match="no API key"):
        LLMPolicy(settings=Settings(policy="llm", spend_ledger_path=str(ledger)))
    assert not ledger.exists()


def test_only_the_settings_move_the_endpoint(monkeypatch):
    from analyst_agent.agent.llm import anthropic_chat_model

    # A cloud session sets ANTHROPIC_BASE_URL for its own calls: these must not go there.
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://elsewhere.invalid")
    monkeypatch.setenv("ANTHROPIC_API_URL", "http://elsewhere.invalid")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-a-key")
    model = anthropic_chat_model(Settings())
    assert model.anthropic_api_url == "https://api.anthropic.com"
    assert str(model._client.base_url).startswith("https://api.anthropic.com")
    stand_in = anthropic_chat_model(Settings(llm_base_url="http://127.0.0.1:9"))
    assert str(stand_in._client.base_url).startswith("http://127.0.0.1:9")


def test_a_proxy_set_for_another_program_is_not_used(monkeypatch):
    from analyst_agent.agent.llm import anthropic_chat_model

    monkeypatch.setenv("ANTHROPIC_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-a-key")
    assert anthropic_chat_model(Settings()).anthropic_proxy is None


def test_a_cap_is_shown_to_the_cent_or_finer_when_it_needs_it():
    from analyst_agent.agent.spend import cap_text

    assert (cap_text(25.0), cap_text(1.5), cap_text(0.0105)) == ("25.00", "1.50", "0.0105")


def test_headers_set_for_another_program_are_refused_unshown(tmp_path, monkeypatch):
    from analyst_agent.agent.llm import anthropic_chat_model

    # The client would add these to every call: another credential among them.
    monkeypatch.setenv("ANTHROPIC_CUSTOM_HEADERS", "x-api-key: placeholder-other")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-a-key")
    with pytest.raises(PluginError, match="ANTHROPIC_CUSTOM_HEADERS is set") as refused:
        anthropic_chat_model(Settings())
    assert "placeholder" not in str(refused.value)
    ledger = tmp_path / "l.jsonl"
    with pytest.raises(PluginError, match="ANTHROPIC_CUSTOM_HEADERS"):
        LLMPolicy(settings=Settings(policy="llm", spend_ledger_path=str(ledger)))
    assert not ledger.exists()
    monkeypatch.setenv("ANTHROPIC_CUSTOM_HEADERS", " ")
    assert anthropic_chat_model(Settings()).anthropic_api_url == "https://api.anthropic.com"


@pytest.mark.parametrize("key", [" sk-test", "sk-test\n", "sk test", "sk-tést"])
def test_a_key_a_header_cannot_carry_is_refused_unshown(tmp_path, monkeypatch, key):
    monkeypatch.setenv("ANTHROPIC_API_KEY", key)
    ledger = tmp_path / "l.jsonl"
    with pytest.raises(PluginError, match="cannot carry") as refused:
        LLMPolicy(settings=Settings(policy="llm", spend_ledger_path=str(ledger)))
    assert "sk" not in str(refused.value).replace("ANTHROPIC_API_KEY", "")
    assert not ledger.exists()


def test_a_request_the_client_could_not_build_is_not_tried_again(tmp_path, monkeypatch):
    import anthropic
    import h11

    error = anthropic.APIConnectionError(request=_request())
    error.__cause__ = h11.LocalProtocolError("Illegal header value b'Bearer '")
    policy, calls = _policy(tmp_path, monkeypatch, _sequence(error, _word))
    deps = demo_deps(policy=policy)
    assert Analyst(deps).run(job_loss_at_58()).standard_reply_used
    assert len(calls) == 1 and policy.waits == []
    assert deps.log.of("reply_attempt")[0].body["calls"] == 1
    # Nothing reached the API: nothing is charged.
    _, settle = _entries(policy)
    assert settle["usd"] == 0.0 and settle["basis"].startswith("never sent")


def test_a_refusals_category_and_every_replys_id_reach_the_log(tmp_path, monkeypatch):
    from anthropic.types import RefusalStopDetails

    def refuse(payload):
        raw = _word(payload)
        raw.message.stop_reason = "refusal"
        raw.message.content = []
        raw.message.stop_details = RefusalStopDetails.model_construct(
            type="refusal", category="general_harms"
        )
        return raw

    policy, _ = _policy(tmp_path, monkeypatch, refuse)
    deps = demo_deps(policy=policy)
    assert Analyst(deps).run(job_loss_at_58()).standard_reply_used
    attempt = deps.log.of("reply_attempt")[0].body
    assert (attempt["declined"], attempt["message_id"]) == (True, "msg_test")
    details = attempt["stop_details"]
    assert (details["type"], details["category"]) == ("refusal", "general_harms")
    policy, _ = _policy(tmp_path, monkeypatch, _word)
    deps = demo_deps(policy=policy)
    Analyst(deps).run(job_loss_at_58())
    attempt = deps.log.of("reply_attempt")[0].body
    assert (attempt["message_id"], attempt["stop_details"]) == ("msg_test", None)


def test_each_hold_names_the_plan_it_was_for(tmp_path, monkeypatch):
    policy, _ = _policy(tmp_path, monkeypatch, _word)
    plan = job_loss_at_58()
    Analyst(demo_deps(policy=policy)).run(plan)
    reserve, _ = _entries(policy)
    assert reserve["plan_id"] == plan.plan_id


def test_a_new_ledger_counts_the_spend_a_log_records(tmp_path):
    ledger = SpendLedger(tmp_path / "l.jsonl", 25.0, PRICE)
    assert ledger.catch_up(0.0) == 0.0 and not ledger.path.exists()
    assert ledger.catch_up(0.30, logs="x") == pytest.approx(0.30)
    assert ledger.spent() == pytest.approx((0.30, 0.0))
    [entry] = ledger.entries()
    assert entry["basis"].startswith("spend recorded in a log") and entry["logs"] == "x"
    # What it holds already counts: only what is missing is added.
    assert ledger.catch_up(0.25) == 0.0
    ledger.reserve(0.10)
    assert ledger.catch_up(0.45) == pytest.approx(0.05)
    assert sum(ledger.spent()) == pytest.approx(0.45)
    with pytest.raises(ValueError, match="finite"):
        ledger.catch_up(math.nan)
