"""Adapter for the internal LLM gateway (``ANALYST_AGENT_LLM_PROVIDER=llm_gateway``).

Three files, one job each:

- `contract.py`: the gateway's request and response shapes. A draft until the real
  contract is copied in.
- `transport.py`: how a request reaches the gateway. A plain HTTPS draft, or the
  gateway's own client library.
- `chat_model.py`: a LangChain chat model over the two. The agent sees only this.
"""

from ..config import Settings
from ..plugins import PluginError
from .chat_model import LLMGatewayChatModel, to_ai_message, to_gateway_messages
from .contract import (
    GATEWAY_CONTRACT_VERSION,
    GatewayMessage,
    GatewayRequest,
    GatewayResponse,
    GatewayToolCall,
    GatewayToolSpec,
    GatewayUsage,
)
from .transport import GatewayError, GatewayTransport, HttpGatewayTransport


def build_chat_model(settings: Settings, transport: GatewayTransport | None = None):
    """The factory `ANALYST_AGENT_LLM_PROVIDER=llm_gateway` resolves to."""
    if transport is None:
        if not settings.llm_gateway_url:
            raise PluginError(
                "ANALYST_AGENT_LLM_PROVIDER=llm_gateway needs ANALYST_AGENT_LLM_GATEWAY_URL"
            )
        transport = HttpGatewayTransport(
            settings.llm_gateway_url, timeout_s=settings.llm_gateway_timeout_s
        )
    return LLMGatewayChatModel(
        model=settings.model,
        max_tokens=settings.max_tokens,
        effort=settings.effort or None,
        transport=transport,
    )


__all__ = [
    "GATEWAY_CONTRACT_VERSION",
    "GatewayError",
    "GatewayMessage",
    "GatewayRequest",
    "GatewayResponse",
    "GatewayToolCall",
    "GatewayToolSpec",
    "GatewayTransport",
    "GatewayUsage",
    "HttpGatewayTransport",
    "LLMGatewayChatModel",
    "build_chat_model",
    "to_ai_message",
    "to_gateway_messages",
]
