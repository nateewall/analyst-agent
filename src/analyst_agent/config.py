"""Runtime settings, read from the environment. Every plug-in point is chosen here.

Each component has a built-in default that needs no network and no key, so the
scaffold runs as cloned. In the internal environment, set the variables below (see
`.env.example`) to point each one at the internal implementation:

    ANALYST_AGENT_POLICY         scripted | llm
    ANALYST_AGENT_LLM_PROVIDER   anthropic | llm_gateway | package.module:factory
    ANALYST_AGENT_ENGINES        stub | package | package.module:factory
    ANALYST_AGENT_LOG            memory | jsonl | package.module:factory

A factory named by an import string is called with the `Settings` and returns the
component. Secrets are never held here: each client reads its own key from the
environment when it is built.
"""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

DEFAULT_MODEL = "claude-haiku-5-5"


def _flag(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def _optional(value: str | None) -> str | None:
    value = (value or "").strip()
    return value or None


@dataclass(frozen=True)
class Settings:
    # The agent's two powers: "scripted" needs no model, "llm" uses the chat model.
    policy: str = "scripted"

    # The chat model. "anthropic" calls the Anthropic API (or an Anthropic-compatible
    # endpoint at llm_base_url); "llm_gateway" uses the adapter in analyst_agent.llm_gateway.
    llm_provider: str = "anthropic"
    model: str = DEFAULT_MODEL
    effort: str = "medium"
    max_tokens: int = 16_000
    llm_base_url: str | None = None
    llm_gateway_url: str | None = None
    llm_gateway_timeout_s: float = 120.0

    # The optimizer and the simulator. "stub" is the closed-form toy; "package" wraps
    # the internal engine package through analyst_agent.engines.package.
    engines: str = "stub"
    engine_client: str | None = None

    # The log sink.
    log: str = "memory"
    log_path: str = "logs/analyst-agent.jsonl"

    # Recorded on the version manifest. Defaults to the LLM provider's name.
    serving: str | None = None

    # LangSmith. The client itself reads LANGSMITH_API_KEY and LANGSMITH_ENDPOINT.
    tracing: bool = False
    langsmith_project: str | None = None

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
        return cls(
            policy=get("ANALYST_AGENT_POLICY", "scripted").strip().lower(),
            llm_provider=get("ANALYST_AGENT_LLM_PROVIDER", "anthropic").strip(),
            model=get("ANALYST_AGENT_MODEL", DEFAULT_MODEL).strip(),
            effort=get("ANALYST_AGENT_EFFORT", "medium").strip(),
            max_tokens=int(get("ANALYST_AGENT_MAX_TOKENS") or "16000"),
            llm_base_url=_optional(get("ANALYST_AGENT_LLM_BASE_URL")),
            llm_gateway_url=_optional(get("ANALYST_AGENT_LLM_GATEWAY_URL")),
            llm_gateway_timeout_s=float(get("ANALYST_AGENT_LLM_GATEWAY_TIMEOUT_S") or "120"),
            engines=get("ANALYST_AGENT_ENGINES", "stub").strip(),
            engine_client=_optional(get("ANALYST_AGENT_ENGINE_CLIENT")),
            log=get("ANALYST_AGENT_LOG", "memory").strip(),
            log_path=get("ANALYST_AGENT_LOG_PATH", "logs/analyst-agent.jsonl").strip(),
            serving=_optional(get("ANALYST_AGENT_SERVING")),
            tracing=_flag(get("LANGSMITH_TRACING")),
            langsmith_project=_optional(get("LANGSMITH_PROJECT")),
            extra={k: v for k, v in env.items() if k.startswith("ANALYST_AGENT_X_")},
        )
