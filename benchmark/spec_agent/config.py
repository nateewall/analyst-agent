"""The spec agent's chat models, chosen through the environment. No model is built in.

Set one of:

    SPEC_AGENT_MODEL            "provider:model", passed to langchain's init_chat_model
    SPEC_AGENT_MODEL_FACTORY    "package.module:factory", called with a Settings and returning a
                                BaseChatModel (an internal gateway plugs in here)

Optional:

    SPEC_AGENT_SUBAGENT_MODEL   the cell-tuner subagent's model, in the same form as
                                SPEC_AGENT_MODEL; with a factory it is handed to the factory as
                                ``settings.model`` (``settings.role == "cell-tuner"``). Unset: the
                                cell-tuner uses the main agent's model.
    SPEC_AGENT_MAX_TOKENS       max output tokens per model call
    SPEC_AGENT_TEMPERATURE      sampling temperature

A blank value counts as unset. Keys are never read or held here: each provider client reads
its own key from the environment when it is built.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, replace
from importlib import import_module
from typing import Any

MODEL_ENV = "SPEC_AGENT_MODEL"
FACTORY_ENV = "SPEC_AGENT_MODEL_FACTORY"
SUBAGENT_MODEL_ENV = "SPEC_AGENT_SUBAGENT_MODEL"
MAX_TOKENS_ENV = "SPEC_AGENT_MAX_TOKENS"
TEMPERATURE_ENV = "SPEC_AGENT_TEMPERATURE"
ENV_VARS = (MODEL_ENV, FACTORY_ENV, SUBAGENT_MODEL_ENV, MAX_TOKENS_ENV, TEMPERATURE_ENV)

AGENT = "agent"
CELL_TUNER = "cell-tuner"

# The environment variable each provider's client reads its key from, for `doctor` (which says
# only whether it is set).
PROVIDER_KEYS = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "azure_openai": "AZURE_OPENAI_API_KEY",
    "google_genai": "GOOGLE_API_KEY",
    "mistralai": "MISTRAL_API_KEY",
    "groq": "GROQ_API_KEY",
    "fireworks": "FIREWORKS_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
}

MISSING = (
    f"no chat model is configured: set {MODEL_ENV} to a 'provider:model' string "
    f"(for example anthropic:<model-id>) or {FACTORY_ENV} to an import string "
    "'package.module:factory' whose factory returns a BaseChatModel"
)


class ConfigError(RuntimeError):
    """The model configuration is missing or cannot be used; the message names the variable."""


def _optional(value: str | None) -> str | None:
    value = (value or "").strip()
    return value or None


@dataclass(frozen=True)
class Settings:
    """What the environment (or a langgraph config) says about the models."""

    model: str | None = None
    factory: str | None = None
    subagent_model: str | None = None
    max_tokens: int | None = None
    temperature: float | None = None
    # Which model a factory is asked for: "agent" or "cell-tuner".
    role: str = AGENT

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None, **overrides: Any) -> Settings:
        """Settings from ``env`` (default ``os.environ``); a non-None override wins."""
        env = os.environ if env is None else env
        max_tokens = _optional(env.get(MAX_TOKENS_ENV))
        temperature = _optional(env.get(TEMPERATURE_ENV))
        try:
            tokens = int(max_tokens) if max_tokens else None
        except ValueError:
            raise ConfigError(f"{MAX_TOKENS_ENV}={max_tokens!r} is not a whole number") from None
        if tokens is not None and tokens <= 0:
            raise ConfigError(f"{MAX_TOKENS_ENV}={max_tokens!r} must be positive")
        try:
            temp = float(temperature) if temperature else None
        except ValueError:
            raise ConfigError(f"{TEMPERATURE_ENV}={temperature!r} is not a number") from None
        settings = cls(
            model=_optional(env.get(MODEL_ENV)),
            factory=_optional(env.get(FACTORY_ENV)),
            subagent_model=_optional(env.get(SUBAGENT_MODEL_ENV)),
            max_tokens=tokens,
            temperature=temp,
        )
        overrides = {k: v for k, v in overrides.items() if v is not None}
        return replace(settings, **overrides) if overrides else settings

    @property
    def configured(self) -> bool:
        return bool(self.model or self.factory)

    def for_role(self, role: str) -> Settings:
        """The settings a factory gets for ``role``: the cell-tuner's carry its own model."""
        if role == CELL_TUNER:
            return replace(self, role=role, model=self.subagent_model or self.model)
        return replace(self, role=role)

    def describe(self) -> dict[str, Any]:
        """The configuration as `doctor` prints it: variable values (never keys) and whether
        the provider's key variable is set."""
        out: dict[str, Any] = {
            MODEL_ENV: self.model,
            FACTORY_ENV: self.factory,
            SUBAGENT_MODEL_ENV: self.subagent_model,
            MAX_TOKENS_ENV: self.max_tokens,
            TEMPERATURE_ENV: self.temperature,
        }
        if not self.factory:
            for model in dict.fromkeys(m for m in (self.model, self.subagent_model) if m):
                provider = model.partition(":")[0]
                key = PROVIDER_KEYS.get(provider)
                if key:
                    out[key] = "set" if _optional(os.environ.get(key)) else "not set"
        return out


def load_factory(spec: str):
    """The callable an import string ``"package.module:attribute"`` names."""
    module_name, _, attribute = spec.partition(":")
    if not module_name or not attribute:
        raise ConfigError(f"{FACTORY_ENV}={spec!r} is not an import string 'package.module:name'")
    try:
        target: Any = import_module(module_name)
    except Exception as e:  # noqa: BLE001 - reported as configuration, with its type
        raise ConfigError(
            f"{FACTORY_ENV}={spec!r}: cannot import {module_name!r} ({type(e).__name__}: {e})"
        ) from e
    for part in attribute.split("."):
        try:
            target = getattr(target, part)
        except AttributeError:
            raise ConfigError(
                f"{FACTORY_ENV}={spec!r}: {module_name!r} has no {attribute!r}"
            ) from None
    if not callable(target):
        raise ConfigError(f"{FACTORY_ENV}={spec!r} is not callable")
    return target


def chat_model(settings: Settings, role: str = AGENT):
    """The chat model for ``role`` ("agent" or "cell-tuner"). Builds the client only: no call
    is made, so a missing key shows up at the first model call, not here."""
    from langchain_core.language_models import BaseChatModel

    s = settings.for_role(role)
    if s.factory:
        factory = load_factory(s.factory)
        try:
            model = factory(s)
        except Exception as e:  # noqa: BLE001 - reported as configuration, with its type
            raise ConfigError(
                f"{FACTORY_ENV}={s.factory!r} raised {type(e).__name__} for the {role}: {e}"
            ) from e
        if not isinstance(model, BaseChatModel):
            raise ConfigError(
                f"{FACTORY_ENV}={s.factory!r} returned {type(model).__name__}, not a BaseChatModel"
            )
        return model
    var = SUBAGENT_MODEL_ENV if role == CELL_TUNER and settings.subagent_model else MODEL_ENV
    if not s.model:
        raise ConfigError(MISSING)
    provider, _, name = s.model.partition(":")
    if not provider.strip() or not name.strip():
        raise ConfigError(
            f"{var}={s.model!r} is not 'provider:model' (for example anthropic:<model-id>)"
        )
    from langchain.chat_models import init_chat_model

    kwargs: dict[str, Any] = {}
    if s.max_tokens is not None:
        kwargs["max_tokens"] = s.max_tokens
    if s.temperature is not None:
        kwargs["temperature"] = s.temperature
    try:
        return init_chat_model(s.model, **kwargs)
    except Exception as e:  # noqa: BLE001 - a missing provider package, a bad name
        raise ConfigError(f"{var}={s.model!r} cannot be used ({type(e).__name__}: {e})") from e


def models(settings: Settings):
    """(agent model, cell-tuner model or None when it shares the agent's)."""
    main = chat_model(settings, AGENT)
    sub = chat_model(settings, CELL_TUNER) if settings.subagent_model else None
    return main, sub
