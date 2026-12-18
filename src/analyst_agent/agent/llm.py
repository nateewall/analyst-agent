"""The model-backed policy: a chat model words the claims, and nothing else.

The model is reached through the provider ``ANALYST_AGENT_LLM_PROVIDER`` names. In
the internal environment that is the LLM gateway, supplied separately.

Calls to the Anthropic API are metered by a `SpendLedger` and stop at the cap in the
settings (spend.py), as are calls through any provider given prices in the settings.
A chat model passed in directly is metered only if a ledger is passed with it. A metered
model must not retry by itself: the policy retries, so the ledger sees every attempt.

A call that still fails after its retries comes back as a wording with its error and no
text, with what its attempts cost: the code-written reply is sent and the log keeps the
error. The spend stop is raised instead, and stops the run.
"""

import json
import os
import random
import time
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from ..config import DEFAULT_MODEL, Settings
from ..contracts import ExplanationPacket, Render
from ..plugins import PluginError, is_import_string, load_factory
from .policy import Wording, describe_error
from .prompts import render_prompt
from .spend import SpendLedger, SpendLedgerUnusable, SpendStop, UnpricedUsage, cost_of, worst_case

__all__ = ["DEFAULT_MODEL", "LLMPolicy", "anthropic_chat_model", "chat_model"]

# Retries after a failed attempt: the client's own (anthropic_chat_model), or the
# policy's when it meters the calls (LLMPolicy._invoke). Each attempt may be billed.
MAX_RETRIES = 2
# The anthropic SDK's retry rule, which the policy follows when it retries itself:
# connection errors, timeouts, 408, 409, 429 and 5xx (unless the response says
# x-should-retry: false), waiting retry-after when given (up to a minute) or else
# 0.5 s doubling to 8 s, less up to a quarter at random.
RETRY_STATUS = frozenset({408, 409, 429})
INITIAL_RETRY_DELAY, MAX_RETRY_DELAY = 0.5, 8.0
# The Anthropic API, where the calls go unless ANALYST_AGENT_LLM_BASE_URL names another.
ANTHROPIC_API = "https://api.anthropic.com"


def anthropic_chat_model(settings: Settings, *, max_retries: int = MAX_RETRIES) -> BaseChatModel:
    """The Anthropic API, or an Anthropic-compatible endpoint at ANALYST_AGENT_LLM_BASE_URL.

    Reads ANTHROPIC_API_KEY from the environment. The endpoint is set here, never read
    from ANTHROPIC_BASE_URL or ANTHROPIC_API_URL: those may be set for another program
    (a cloud session sets one for its own calls), and would send these calls, and the
    key, there. ANTHROPIC_PROXY is not read either (the environment's proxy variables,
    HTTPS_PROXY, ALL_PROXY and NO_PROXY, in capitals or not, still apply), and
    ANTHROPIC_CUSTOM_HEADERS, which the client would add to every call (a second
    credential among them), is refused. Thinking is adaptive by default on current
    models and is controlled through effort. No sampling parameters are set: current
    models reject them. Each request times out after ``llm_timeout_s``, so a connection
    that stalls fails the attempt instead of waiting for ever.
    """
    from langchain_anthropic import ChatAnthropic

    if (os.environ.get("ANTHROPIC_CUSTOM_HEADERS") or "").strip():
        raise PluginError(
            "ANTHROPIC_CUSTOM_HEADERS is set: the Anthropic client would add those headers, "
            "which may carry another credential, to every call this program sends. It is "
            "set for another program: unset it for this one"
        )

    return ChatAnthropic(
        model=settings.model,
        max_tokens=settings.max_tokens,
        effort=settings.effort,
        max_retries=max_retries,
        default_request_timeout=settings.llm_timeout_s,
        base_url=settings.llm_base_url or ANTHROPIC_API,
        anthropic_proxy=None,
    )


def chat_model(settings: Settings | None = None) -> BaseChatModel:
    """The chat model the agent runs on, chosen by ANALYST_AGENT_LLM_PROVIDER.

    - ``anthropic``: `anthropic_chat_model`.
    - ``llm_gateway``: the adapter in `analyst_agent.llm_gateway`.
    - ``package.module:factory``: any factory that takes the `Settings` and returns a
      LangChain `BaseChatModel`. This is how the supplied LLM gateway plugs in.
    """
    settings = settings or Settings.from_env()
    provider = settings.llm_provider
    if provider == "anthropic":
        model = anthropic_chat_model(settings)
    elif provider == "llm_gateway":
        from ..llm_gateway import build_chat_model

        model = build_chat_model(settings)
    elif is_import_string(provider):
        model = load_factory(provider)(settings)
    else:
        raise PluginError(
            f"unknown ANALYST_AGENT_LLM_PROVIDER {provider!r}: use anthropic, llm_gateway "
            "or a 'package.module:factory' import string"
        )
    if not isinstance(model, BaseChatModel):
        raise PluginError(f"LLM provider {provider!r} returned {type(model)}, not a BaseChatModel")
    return model


def _require_key(model: BaseChatModel) -> None:
    """Refuse a client with no API key, or one a request header cannot carry, before
    anything is reserved or sent: the request could not be built, and would fail the
    same way on every attempt. The key is never shown. (ANTHROPIC_CUSTOM_HEADERS, which
    could carry another credential, is refused before this, by `anthropic_chat_model`.)"""
    key = getattr(model, "anthropic_api_key", None)
    if key is None:
        return
    value = key.get_secret_value()
    if not value.strip():
        raise PluginError(
            "no API key: ANTHROPIC_API_KEY is not set or is empty, so no model call can be sent"
        )
    if any(not 0x21 <= ord(ch) <= 0x7E for ch in value):
        raise PluginError(
            "the API key in ANTHROPIC_API_KEY holds a space, a line break or another "
            "character a request header cannot carry: set it again without them"
        )


def _plain(value: Any) -> dict[str, Any] | None:
    """A JSON-ready dict of ``value`` (a dict or a pydantic model), or None."""
    if value is None:
        return None
    if hasattr(value, "model_dump"):
        value = value.model_dump(mode="json")
    return json.loads(json.dumps(value, default=str)) if isinstance(value, dict) else None


@dataclass(frozen=True)
class _Sent:
    """What came of one wording call: the reply, or the error after the last attempt."""

    reply: AIMessage | None
    # USD over every attempt, when the ledger metered them.
    cost: float | None
    calls: int
    error: Exception | None = None


def _declined(reply: AIMessage) -> bool:
    return reply.response_metadata.get("stop_reason") == "refusal"


def _claims_payload(packet: ExplanationPacket) -> str:
    """What the model sees, as compact JSON: each sayable claim's id, kind, tag,
    statement and figures (left out when it has none), its lines (a phase's, the
    roll-up's or a stress claim's: each its noun and both plans' figures, left out when
    it has none), and
    the never-say terms once each. The kind says which claim leads. What the guard reads
    (anchors, roles, required phrases, how a line moved, its group, whether it is
    must-say, a weakness's placement) never reaches the model."""
    claims = []
    for c in packet.claims:
        if c.tag == "never_say":
            continue
        item = {"id": c.claim_id, "kind": c.kind, "tag": c.tag, "statement": c.statement}
        if c.figures:
            item["figures"] = [f.display for f in c.figures]
        if c.lines:
            item["lines"] = [
                {"noun": x.noun, "optimized": x.optimized.display, "base": x.base.display}
                for x in c.lines
            ]
        claims.append(item)
    never = list(dict.fromkeys(a for c in packet.tagged("never_say") for a in c.anchors))
    return json.dumps({"claims": claims, "never_say": never}, separators=(",", ":"))


def is_metered(settings: Settings) -> bool:
    """The Anthropic API is always metered; another provider when it is given prices."""
    priced = settings.price_input_per_mtok is not None or settings.price_output_per_mtok is not None
    return settings.spend_cap_usd is not None and (settings.llm_provider == "anthropic" or priced)


def _causes(error: BaseException):
    seen: BaseException | None = error
    while seen is not None:
        yield seen
        seen = seen.__cause__


def _status(error: BaseException) -> int | None:
    """The HTTP status of a failed call, from the error or the API error it wraps."""
    for seen in _causes(error):
        status = getattr(seen, "status_code", None)
        if isinstance(status, int):
            return status
    return None


def _headers(error: BaseException) -> Any:
    for seen in _causes(error):
        response = getattr(seen, "response", None)
        if response is not None and getattr(response, "headers", None) is not None:
            return response.headers
    return {}


def _retry_after(headers: Any) -> float | None:
    """Seconds from ``retry-after-ms`` or ``retry-after``, if given and at most a minute."""
    try:
        seconds = float(headers.get("retry-after-ms")) / 1000.0
    except (TypeError, ValueError):
        text = headers.get("retry-after")
        try:
            seconds = float(text)
        except (TypeError, ValueError):
            try:
                seconds = parsedate_to_datetime(text).timestamp() - time.time()
            except (TypeError, ValueError, IndexError):
                return None
    return seconds if 0 < seconds <= 60 else None


def _never_sent(error: BaseException) -> bool:
    """The client refused to build the request (an illegal header, such as an empty or
    malformed key): it fails the same way every time."""
    return any(type(e).__name__ == "LocalProtocolError" for e in _causes(error))


def _retry_delay(error: BaseException, retries_done: int) -> float | None:
    """Seconds to wait before trying again, or None when the error is final."""
    import anthropic

    if _never_sent(error):
        return None
    connection = any(isinstance(e, anthropic.APIConnectionError) for e in _causes(error))
    status = _status(error)
    headers = _headers(error)
    flag = str(headers.get("x-should-retry") or "").lower()
    if flag == "false" or not (
        connection or flag == "true" or status in RETRY_STATUS or (status or 0) >= 500
    ):
        return None
    after = _retry_after(headers)
    if after is not None:
        return after
    delay = min(INITIAL_RETRY_DELAY * 2.0**retries_done, MAX_RETRY_DELAY)
    return delay * (1 - 0.25 * random.random())


def _usage(reply: AIMessage) -> dict | None:
    """The reply's usage in Anthropic's terms: ``response_metadata["usage"]`` from the
    Anthropic API, else LangChain's ``usage_metadata`` (which counts cache reads and
    writes inside its input tokens). None when the usage is not known: an Anthropic reply
    that came without it (LangChain then fills ``usage_metadata`` with zeros), a count
    with a side missing, or text counted as no output tokens."""
    usage = reply.response_metadata.get("usage")
    if isinstance(usage, dict) and ("input_tokens" in usage or "output_tokens" in usage):
        if usage.get("input_tokens") is None or usage.get("output_tokens") is None:
            return None
        if not usage["output_tokens"] and reply.text.strip():
            return None
        return usage
    if "usage" in reply.response_metadata and usage is None:
        return None
    meta = reply.usage_metadata
    if not meta or meta.get("output_tokens") is None:
        return None
    if not meta["output_tokens"] and reply.text.strip():
        return None
    details = meta.get("input_token_details") or {}
    read = int(details.get("cache_read") or 0)
    written = int(details.get("cache_creation") or 0)
    return {
        "input_tokens": max(0, int(meta.get("input_tokens") or 0) - read - written),
        "output_tokens": int(meta["output_tokens"]),
        "cache_read_input_tokens": read,
        "cache_creation_input_tokens": written,
    }


class LLMPolicy:
    def __init__(
        self,
        model: BaseChatModel | None = None,
        settings: Settings | None = None,
        ledger: SpendLedger | None = None,
    ):
        # Retries the policy makes itself, when it meters the calls.
        self.retries = 0
        if model is None:
            settings = settings or Settings.from_env()
            # Check the prices before building the client, so a model with no known
            # price is refused before anything can be sent.
            if ledger is None and is_metered(settings):
                ledger = SpendLedger.from_settings(settings)
            if ledger is not None and settings.llm_provider == "anthropic":
                model, self.retries = anthropic_chat_model(settings, max_retries=0), MAX_RETRIES
                _require_key(model)
            else:
                model = chat_model(settings)
        own = getattr(model, "max_retries", None)
        if ledger is not None and isinstance(own, int) and own > 0:
            raise PluginError(
                f"a metered chat model must not retry by itself (it has max_retries={own}): "
                "the ledger could not see the attempts. Build it with max_retries=0."
            )
        self.model = model
        self.ledger = ledger
        self._sleep = time.sleep
        # The reply's ceiling, for the ledger's worst case: the client's own setting.
        self.max_tokens = int(
            getattr(model, "max_tokens", None) or (settings or Settings()).max_tokens
        )
        self.model_id = str(
            getattr(self.model, "model", None)
            or getattr(self.model, "model_name", None)
            or type(self.model).__name__
        )

    def _invoke(self, messages: list, **detail: Any) -> _Sent:
        """Send the call through the ledger, if there is one. Each attempt is reserved,
        sent and settled on its own; the cost is the sum over the attempts. ``detail``
        (the plan's id) goes on each reservation, so the ledger can be joined to the log.

        A call that fails after its retries comes back with its error, not raised, so its
        cost and attempts reach the log. The spend stop (`SpendStop`: the cap reached, or a
        ledger that cannot be read or written) is raised: it stops the run."""
        if self.ledger is None:
            try:
                return _Sent(self.model.invoke(messages), None, 1)
            except Exception as error:
                return _Sent(None, None, 1, error)
        prompt_bytes = sum(len(str(m.content).encode("utf-8")) for m in messages)
        hold = worst_case(prompt_bytes, self.max_tokens, 1, self.ledger.price)
        cost = 0.0
        for attempt in range(1, self.retries + 2):
            key = self._ledger(
                self.ledger.reserve,
                hold,
                model=self.model_id,
                prompt_bytes=prompt_bytes,
                attempt=attempt,
                **detail,
            )
            try:
                reply = self.model.invoke(messages)
            except BaseException as error:
                status = _status(error)
                refused = status is not None and 400 <= status < 500
                never = _never_sent(error)
                cost += self._ledger(
                    self.ledger.settle,
                    key,
                    0.0 if refused or never else hold,
                    error=type(error).__name__,
                    status=status,
                    basis="never sent: the client could not build the request"
                    if never
                    else "refused, not billed"
                    if refused
                    else "unknown, charged the reservation",
                )
                if not isinstance(error, Exception):
                    raise
                delay = _retry_delay(error, attempt - 1)
                if delay is None or attempt > self.retries:
                    return _Sent(None, cost, attempt, error)
                self._sleep(delay)
                continue
            return _Sent(reply, cost + self._ledger(self._settle, key, reply, hold), attempt)
        raise AssertionError("unreachable: the last attempt returns")

    def _ledger(self, step, *args, **detail):
        """One step on the ledger. A ledger that cannot be read or written stops the run:
        what was spent would no longer be known."""
        try:
            return step(*args, **detail)
        except SpendStop:
            raise
        except Exception as error:
            assert self.ledger is not None
            raise SpendLedgerUnusable(
                f"the spend ledger {self.ledger.path} could not be used "
                f"({describe_error(error)}); no model call is sent until it can"
            ) from error

    def _settle(self, key: str, reply: AIMessage, hold: float) -> float:
        assert self.ledger is not None
        usage = _usage(reply)
        if usage is None:
            return self.ledger.settle(key, hold, basis="no usage reported, charged the reservation")
        try:
            usd = cost_of(usage, self.ledger.price)
        except UnpricedUsage as error:
            return self.ledger.settle(key, hold, basis=f"{error}, charged the reservation")
        return self.ledger.settle(
            key,
            usd,
            basis="usage",
            input_tokens=usage.get("input_tokens"),
            output_tokens=usage.get("output_tokens"),
            cache_read=usage.get("cache_read_input_tokens"),
            cache_write=usage.get("cache_creation_input_tokens"),
            inference_geo=usage.get("inference_geo"),
        )

    def word_claims(self, packet: ExplanationPacket, render: Render) -> Wording:
        """Ask the model to word the claims. A declined request, or a call that failed,
        returns empty text and the code-written reply is sent."""
        started = time.monotonic()
        sent = self._invoke(
            [SystemMessage(render_prompt(render)), HumanMessage(_claims_payload(packet))],
            plan_id=packet.plan_id,
        )
        seconds = round(time.monotonic() - started, 3)
        reply = sent.reply
        if reply is None:
            assert sent.error is not None
            return Wording(
                text="",
                model=self.model_id,
                seconds=seconds,
                cost_usd=sent.cost,
                calls=sent.calls,
                error=describe_error(sent.error),
            )
        # Tokens as LangChain counts them; none when the reply's usage is not known.
        usage = (reply.usage_metadata or {}) if _usage(reply) is not None else {}
        declined = _declined(reply)
        stop = reply.response_metadata.get("stop_reason")
        message_id = reply.response_metadata.get("id")
        return Wording(
            text="" if declined else reply.text.strip(),
            declined=declined,
            declined_text=(reply.text.strip() or None) if declined else None,
            model=str(reply.response_metadata.get("model_name") or self.model_id),
            input_tokens=usage.get("input_tokens"),
            output_tokens=usage.get("output_tokens"),
            seconds=seconds,
            cost_usd=sent.cost,
            stop_reason=None if stop is None else str(stop),
            stop_details=_plain(reply.response_metadata.get("stop_details")),
            message_id=str(message_id) if message_id else None,
            calls=sent.calls,
        )
