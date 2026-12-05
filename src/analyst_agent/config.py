"""Runtime settings, read from the environment. Every plug-in point is chosen here.

Each component has a built-in default that needs no network and no key, so the
scaffold runs as cloned. In the internal environment, point each one at the
component supplied there:

    ANALYST_AGENT_POLICY         scripted | llm
    ANALYST_AGENT_LLM_PROVIDER   anthropic | llm_gateway | package.module:factory
    ANALYST_AGENT_ENGINES        stub | package.module:factory
    ANALYST_AGENT_WEAKNESSES     stub | package.module:factory
    ANALYST_AGENT_LOG            memory | jsonl | package.module:factory

A factory named by an import string is called with the `Settings` and returns the
component. Secrets are never held here: each client reads its own key from the
environment when it is built.
"""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

DEFAULT_MODEL = "claude-haiku-5-5"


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
    llm_gateway_url: str | None = None
    llm_gateway_timeout_s: float = 120.0

    # The optimizer and the simulator: "stub", or the supplied engine package's factory.
    engines: str = "stub"
    # The weakness signatures and rules: "stub", or the supplied library's factory.
    weaknesses: str = "stub"
    # The market set every run simulates on. Chosen here, never by the caller. From the
    # environment, the default is owl-mc-v0 when the engines are Owl: every Owl path is
    # a solve, so loop-v0's 1,000 paths would take about ten times as long.
    market_set: str = "loop-v0"

    # The log sink.
    log: str = "memory"
    log_path: str = "logs/analyst-agent.jsonl"

    # Recorded on the version manifest. Defaults to the LLM provider's name.
    serving: str | None = None

    extra: Mapping[str, str] = field(default_factory=dict)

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
            llm_gateway_url=get("ANALYST_AGENT_LLM_GATEWAY_URL") or None,
            llm_gateway_timeout_s=float(get("ANALYST_AGENT_LLM_GATEWAY_TIMEOUT_S", "120")),
            engines=engines,
            weaknesses=get("ANALYST_AGENT_WEAKNESSES", "stub"),
            market_set=get(
                "ANALYST_AGENT_MARKET_SET", "owl-mc-v0" if engines == "owl" else "loop-v0"
            ),
            log=get("ANALYST_AGENT_LOG", "memory"),
            log_path=get("ANALYST_AGENT_LOG_PATH", "logs/analyst-agent.jsonl"),
            serving=get("ANALYST_AGENT_SERVING") or None,
            extra={k: v for k, v in env.items() if k.startswith("ANALYST_AGENT_X_")},
        )
