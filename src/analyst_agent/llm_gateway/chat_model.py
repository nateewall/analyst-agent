"""A LangChain chat model over the LLM gateway, for text generation only.

The agent's policy only needs a LangChain `BaseChatModel`, so this adapter is the one
place that knows the gateway's contract. It converts the messages into a
`GatewayRequest`, and the `GatewayResponse` back into an `AIMessage` with what the
policy reads:

- ``response_metadata["stop_reason"] == "refusal"`` when the model declined;
- ``response_metadata["model_name"]``: the model that served the call;
- ``usage_metadata``: token counts, which go on the log record.
"""

from collections.abc import Sequence
from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import ConfigDict, Field

from .contract import GatewayMessage, GatewayRequest, GatewayResponse

_ROLES = {SystemMessage: "system", HumanMessage: "user", AIMessage: "assistant"}


def to_gateway_messages(messages: Sequence[BaseMessage]) -> list[GatewayMessage]:
    converted = []
    for message in messages:
        role = next((r for kind, r in _ROLES.items() if isinstance(message, kind)), None)
        if role is None:
            raise TypeError(f"unsupported message type for the LLM gateway: {type(message)}")
        converted.append(GatewayMessage(role=role, content=message.content))
    return converted


def to_ai_message(response: GatewayResponse) -> AIMessage:
    usage = response.usage
    return AIMessage(
        content=response.content,
        response_metadata={
            "model": response.model,
            "model_name": response.model,
            "stop_reason": response.stop_reason,
            "stop_details": response.stop_details,
        },
        usage_metadata={
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            "total_tokens": usage.input_tokens + usage.output_tokens,
        },
    )


class LLMGatewayChatModel(BaseChatModel):
    """Calls one model through the LLM gateway."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    model: str
    max_tokens: int = 16_000
    effort: str | None = "medium"
    # Any object with `send(GatewayRequest) -> GatewayResponse` (`GatewayTransport`).
    transport: Any = Field(exclude=True)
    # Added to every request, e.g. the caller's service name. No secrets here.
    request_metadata: dict[str, str] = Field(default_factory=dict)

    @property
    def _llm_type(self) -> str:
        return "analyst-llm-gateway"

    @property
    def _identifying_params(self) -> dict[str, Any]:
        return {"model": self.model, "max_tokens": self.max_tokens, "effort": self.effort}

    def build_request(
        self, messages: Sequence[BaseMessage], metadata: dict[str, str] | None = None
    ) -> GatewayRequest:
        return GatewayRequest(
            model=self.model,
            messages=to_gateway_messages(messages),
            max_tokens=self.max_tokens,
            effort=self.effort,
            metadata={**self.request_metadata, **(metadata or {})},
        )

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        request = self.build_request(messages, kwargs.get("metadata"))
        message = to_ai_message(self.transport.send(request))
        return ChatResult(
            generations=[ChatGeneration(message=message)],
            llm_output={"model_name": message.response_metadata["model"]},
        )
