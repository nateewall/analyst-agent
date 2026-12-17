"""Runtime settings, read from the environment. Every plug-in point is chosen here.

Each component has a built-in default that needs no network and no key, so the
scaffold runs as cloned. In the internal environment, point each one at the
component supplied there:

    ANALYST_AGENT_POLICY         scripted | llm
    ANALYST_AGENT_LLM_PROVIDER   anthropic | llm_gateway | package.module:factory
    ANALYST_AGENT_ENGINES        stub | owl | package.module:factory
    ANALYST_AGENT_WEAKNESSES     stub | interim | package.module:factory
    ANALYST_AGENT_LOG            memory | jsonl | package.module:factory

A factory named by an import string is called with the `Settings` and returns the
component. Secrets are never held here: each client reads its own key from the
environment when it is built.

Two settings hold an experiment still:

    ANALYST_AGENT_PLANNING_DATE  YYYY-MM-DD the engines treat as today (default
                                 2026-12-06), or "today" for the real date
    ANALYST_AGENT_SPEND_CAP_USD  the most the model-backed policy may spend on the
                                 Anthropic API, across runs (default 25), or "off"

Two switches add detail the comparison reads:

    ANALYST_AGENT_PATH_TAX_DETAIL  on | off (default on): whether the simulator keeps
                                   each path's tax paid to date and savings held, for
                                   the comparison's path tests. Those values are
                                   never logged; off changes no engine figure, but
                                   the path tests then hold counts only, and the
                                   logged comparison says so (path_traces "off").
    ANALYST_AGENT_UNDO_REPLAYS     on | off (default on): whether the simulator
                                   replays the optimized plan with one change taken
                                   out of a phase's years, for each phase's most
                                   impactful label. Off changes no engine figure; the
                                   phases then carry no label, and the logged
                                   comparison says so (undo "off").
"""

import math
import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date

DEFAULT_MODEL = "claude-haiku-5-5"

# Owl plans start in the year it reads as today, so every figure depends on it. The
# replay study ran with this date, and the MVP1 experiment keeps it.
DEFAULT_PLANNING_DATE = "2026-12-06"
DEFAULT_SPEND_CAP_USD = 25.0
DEFAULT_SPEND_LEDGER = "~/.analyst-agent/llm-spend.jsonl"


def parse_planning_date(text: str) -> date | None:
    """A pinned date, or None for "today" (the real date, read on each use)."""
    text = text.strip()
    if text.lower() == "today":
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ValueError(
            f"ANALYST_AGENT_PLANNING_DATE {text!r} must be YYYY-MM-DD or 'today'"
        ) from None


def _optional_float(name: str, text: str) -> float | None:
    if not text or text.lower() == "off":
        return None
    try:
        value = float(text)
    except ValueError:
        raise ValueError(f"{name} {text!r} must be a number or 'off'") from None
    if not math.isfinite(value):
        raise ValueError(f"{name} {text!r} must be a finite number, or 'off'")
    if value < 0:
        raise ValueError(f"{name} must not be negative")
    return value


def _switch(name: str, text: str) -> bool:
    """On or off: on, off, true, false, 1 or 0, in any case."""
    value = text.strip().lower()
    if value in ("on", "true", "1"):
        return True
    if value in ("off", "false", "0"):
        return False
    raise ValueError(f"{name} {text!r} must be on or off")


def _seconds(name: str, text: str) -> float:
    """A wait in seconds: a finite number above zero."""
    try:
        value = float(text)
    except ValueError:
        raise ValueError(f"{name} {text!r} must be a number of seconds") from None
    if not (math.isfinite(value) and value > 0):
        raise ValueError(f"{name} {text!r} must be a finite number of seconds above zero")
    return value


@dataclass(frozen=True)
class Settings:
    # The agent words the claims: "scripted" needs no model, "llm" uses the chat model.
    policy: str = "scripted"

    # The chat model. "anthropic" calls the Anthropic API (or an Anthropic-compatible
    # endpoint at llm_base_url); "llm_gateway" uses the draft adapter in
    # analyst_agent.llm_gateway; an import string names the supplied gateway's factory.
    llm_provider: str = "anthropic"
    model: str = DEFAULT_MODEL
    effort: str = "medium"
    max_tokens: int = 16_000
    llm_base_url: str | None = None
    # Seconds before a request to the Anthropic API times out (each attempt).
    llm_timeout_s: float = 300.0
    llm_gateway_url: str | None = None
    llm_gateway_timeout_s: float = 120.0

    # The optimizer and the simulator: "stub", "owl", or the supplied engine package's factory.
    engines: str = "stub"
    # The weakness signatures and rules: "stub", "interim" (the interim rules of MVP1
    # step 4, which read the yearly rows Owl reports), or the supplied library's factory.
    weaknesses: str = "stub"
    # The market set every run simulates on. Chosen here, never by the caller. Owl runs
    # on loop-v0 too: its simulator is the replay, a few seconds a plan on 1,000 paths.
    market_set: str = "loop-v0"
    # Whether the simulator keeps each path's tax paid to date and savings held (the
    # Owl replay's trace; `engines.base.PathTrace`). The trace is never logged; off
    # changes no engine figure, but the comparison's path tests then hold counts only,
    # and the comparison records it (`path_traces` "off").
    path_tax_detail: bool = True
    # Whether the simulator replays the optimized plan with one change taken out of a
    # phase's years (`engines.base.UndoReplays`), for the most impactful label. Off
    # changes no engine figure; the comparison then carries no label (`undo` "off").
    undo_replays: bool = True

    # The log sink.
    log: str = "memory"
    log_path: str = "logs/analyst-agent.jsonl"

    # The date the engines treat as today: YYYY-MM-DD, or "today" for the real date.
    # Recorded on the version manifest.
    planning_date: str = DEFAULT_PLANNING_DATE

    # A hard stop on what the model-backed policy spends on the Anthropic API, kept in
    # a ledger that persists across runs. None turns the stop off. The prices are per
    # million tokens; leave them unset for the default model, whose prices are known.
    spend_cap_usd: float | None = DEFAULT_SPEND_CAP_USD
    spend_ledger_path: str = DEFAULT_SPEND_LEDGER
    price_input_per_mtok: float | None = None
    price_output_per_mtok: float | None = None

    # Recorded on the version manifest. Defaults to the LLM provider's name.
    serving: str | None = None

    extra: Mapping[str, str] = field(default_factory=dict)

    @property
    def planning_day(self) -> date | None:
        """The pinned planning date, or None when the engines read the real date."""
        return parse_planning_date(self.planning_date)

    @property
    def serving_label(self) -> str:
        if self.serving:
            return self.serving
        return self.llm_provider if self.policy == "llm" else "local"

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        env = os.environ if env is None else env

        def get(name: str, default: str = "") -> str:
            # A blank value, as copied from .env.example, means "use the default".
            return (env.get(name) or "").strip() or default

        engines = get("ANALYST_AGENT_ENGINES", "stub")
        return cls(
            policy=get("ANALYST_AGENT_POLICY", "scripted").lower(),
            llm_provider=get("ANALYST_AGENT_LLM_PROVIDER", "anthropic"),
            model=get("ANALYST_AGENT_MODEL", DEFAULT_MODEL),
            effort=get("ANALYST_AGENT_EFFORT", "medium"),
            max_tokens=int(get("ANALYST_AGENT_MAX_TOKENS", "16000")),
            llm_base_url=get("ANALYST_AGENT_LLM_BASE_URL") or None,
            llm_timeout_s=_seconds(
                "ANALYST_AGENT_LLM_TIMEOUT_S", get("ANALYST_AGENT_LLM_TIMEOUT_S", "300")
            ),
            llm_gateway_url=get("ANALYST_AGENT_LLM_GATEWAY_URL") or None,
            llm_gateway_timeout_s=_seconds(
                "ANALYST_AGENT_LLM_GATEWAY_TIMEOUT_S",
                get("ANALYST_AGENT_LLM_GATEWAY_TIMEOUT_S", "120"),
            ),
            engines=engines,
            weaknesses=get("ANALYST_AGENT_WEAKNESSES", "stub"),
            market_set=get("ANALYST_AGENT_MARKET_SET", "loop-v0"),
            path_tax_detail=_switch(
                "ANALYST_AGENT_PATH_TAX_DETAIL", get("ANALYST_AGENT_PATH_TAX_DETAIL", "on")
            ),
            undo_replays=_switch(
                "ANALYST_AGENT_UNDO_REPLAYS", get("ANALYST_AGENT_UNDO_REPLAYS", "on")
            ),
            log=get("ANALYST_AGENT_LOG", "memory"),
            log_path=get("ANALYST_AGENT_LOG_PATH", "logs/analyst-agent.jsonl"),
            planning_date=_checked_date(get("ANALYST_AGENT_PLANNING_DATE", DEFAULT_PLANNING_DATE)),
            spend_cap_usd=_optional_float(
                "ANALYST_AGENT_SPEND_CAP_USD",
                get("ANALYST_AGENT_SPEND_CAP_USD", str(DEFAULT_SPEND_CAP_USD)),
            ),
            spend_ledger_path=get("ANALYST_AGENT_SPEND_LEDGER", DEFAULT_SPEND_LEDGER),
            price_input_per_mtok=_optional_float(
                "ANALYST_AGENT_PRICE_INPUT_PER_MTOK", get("ANALYST_AGENT_PRICE_INPUT_PER_MTOK")
            ),
            price_output_per_mtok=_optional_float(
                "ANALYST_AGENT_PRICE_OUTPUT_PER_MTOK", get("ANALYST_AGENT_PRICE_OUTPUT_PER_MTOK")
            ),
            serving=get("ANALYST_AGENT_SERVING") or None,
            extra={k: v for k, v in env.items() if k.startswith("ANALYST_AGENT_X_")},
        )


def _checked_date(text: str) -> str:
    parse_planning_date(text)
    return text.strip()
