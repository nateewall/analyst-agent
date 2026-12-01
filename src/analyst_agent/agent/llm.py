"""The model-backed policy: a chat model words the claims, and nothing else.

The model is reached through the provider ``ANALYST_AGENT_LLM_PROVIDER`` names. In
the internal environment that is the LLM gateway, supplied separately.
"""

import json
import time
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from ..config import DEFAULT_MODEL, Settings
from ..contracts import ExplanationPacket, Render
from ..plugins import PluginError, is_import_string, load_factory
from .policy import Wording
from .prompts import render_prompt

__all__ = ["DEFAULT_MODEL", "LLMPolicy", "anthropic_chat_model", "chat_model"]


def anthropic_chat_model(settings: Settings) -> BaseChatModel:
    """The Anthropic API, or an Anthropic-compatible endpoint at ANALYST_AGENT_LLM_BASE_URL.

    Reads ANTHROPIC_API_KEY from the environment. Thinking is adaptive by default on
    current models and is controlled through effort. No sampling parameters are set:
    current models reject them.
    """
    from langchain_anthropic import ChatAnthropic

    options: dict[str, Any] = {}
    if settings.llm_base_url:
        options["base_url"] = settings.llm_base_url
    return ChatAnthropic(
        model=settings.model,
        max_tokens=settings.max_tokens,
        effort=settings.effort,
        max_retries=2,
        **options,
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


def _declined(reply: AIMessage) -> bool:
    return reply.response_metadata.get("stop_reason") == "refusal"


def _claims_payload(packet: ExplanationPacket) -> str:
    return json.dumps(
        {
            "claims": [
                {
                    "id": c.claim_id,
                    "tag": c.tag,
                    "headline": c.headline,
                    "statement": c.statement,
                    "figures": [f.display for f in c.figures],
                }
                for c in packet.claims
                if c.tag != "never_say"
            ],
            "never_say": [a for c in packet.tagged("never_say") for a in c.anchors],
        },
        indent=2,
    )


class LLMPolicy:
    def __init__(self, model: BaseChatModel | None = None, settings: Settings | None = None):
        self.model = model or chat_model(settings)
        self.model_id = str(
            getattr(self.model, "model", None)
            or getattr(self.model, "model_name", None)
            or type(self.model).__name__
        )

    def word_claims(self, packet: ExplanationPacket, render: Render) -> Wording:
        """Ask the model to word the claims. A declined request returns empty text; the
        guard then blocks it and the code-written reply is sent."""
        started = time.monotonic()
        reply = self.model.invoke(
            [SystemMessage(render_prompt(render)), HumanMessage(_claims_payload(packet))]
        )
        usage = reply.usage_metadata or {}
        declined = _declined(reply)
        return Wording(
            text="" if declined else reply.text.strip(),
            declined=declined,
            model=str(reply.response_metadata.get("model_name") or self.model_id),
            input_tokens=usage.get("input_tokens"),
            output_tokens=usage.get("output_tokens"),
            seconds=round(time.monotonic() - started, 3),
        )
