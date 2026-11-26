"""A LangChain chat model over the internal LLM gateway.

The agent's model-backed policy only needs a LangChain `BaseChatModel`, so this
adapter is the one place that knows the gateway's contract. It converts LangChain
messages and tool schemas into a `GatewayRequest`, and the `GatewayResponse` back
into an `AIMessage` with the fields the policy reads:

- ``tool_calls`` with ``id``, ``name`` and ``args``;
- ``response_metadata["stop_reason"] == "refusal"`` when the model declined;
- ``content`` passed through unchanged, so it can be replayed on the next turn;
- ``usage_metadata`` with token counts, which LangSmith records on each call.
"""

import json
from collections.abc import Sequence
from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel, LanguageModelInput
from langchain_core.language_models.base import LangSmithParams
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable
from pydantic import ConfigDict, Field

from .contract import (
    GatewayMessage,
    GatewayRequest,
    GatewayResponse,
    GatewayToolCall,
    GatewayToolSpec,
)
from .transport import GatewayTransport  # noqa: F401  (the transport field's contract)


def _tool_spec(schema: dict[str, Any]) -> GatewayToolSpec:
    """Accept the OpenAI-style function schema the policy binds (`ToolSpec.llm_schema`)."""
    function = schema.get("function", schema)
    return GatewayToolSpec(
        name=function["name"],
        description=function.get("description", ""),
        parameters=function.get("parameters") or function.get("input_schema") or {},
    )


def to_gateway_messages(messages: Sequence[BaseMessage]) -> list[GatewayMessage]:
    converted: list[GatewayMessage] = []
    for message in messages:
        if isinstance(message, SystemMessage):
            converted.append(GatewayMessage(role="system", content=message.content))
        elif isinstance(message, HumanMessage):
            converted.append(GatewayMessage(role="user", content=message.content))
        elif isinstance(message, AIMessage):
            converted.append(
                GatewayMessage(
                    role="assistant",
                    content=message.content,
                    tool_calls=[
                        GatewayToolCall(
                            id=call["id"] or "", name=call["name"], arguments=call["args"]
                        )
                        for call in message.tool_calls
                    ],
                )
            )
        elif isinstance(message, ToolMessage):
            content = message.content
            converted.append(
                GatewayMessage(
                    role="tool",
                    content=content if isinstance(content, str) else json.dumps(content),
                    tool_call_id=message.tool_call_id,
                )
            )
        else:
            raise TypeError(f"unsupported message type for the LLM gateway: {type(message)}")
    return converted


def to_ai_message(response: GatewayResponse) -> AIMessage:
    usage = response.usage
    return AIMessage(
        content=response.content,
        tool_calls=[
            {"id": call.id, "name": call.name, "args": call.arguments, "type": "tool_call"}
            for call in response.tool_calls
        ],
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
    """Calls one model through the internal LLM gateway."""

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

    def _get_ls_params(self, stop: list[str] | None = None, **kwargs: Any) -> LangSmithParams:
        params = super()._get_ls_params(stop=stop, **kwargs)
        params["ls_provider"] = "llm_gateway"
        params["ls_model_name"] = self.model
        params["ls_max_tokens"] = self.max_tokens
        return params

    def bind_tools(
        self,
        tools: Sequence[dict[str, Any]],
        *,
        parallel_tool_calls: bool = False,
        **kwargs: Any,
    ) -> Runnable[LanguageModelInput, AIMessage]:
        return self.bind(
            tools=[_tool_spec(t).model_dump() for t in tools],
            parallel_tool_calls=parallel_tool_calls,
            **kwargs,
        )

    def build_request(
        self,
        messages: Sequence[BaseMessage],
        *,
        tools: Sequence[dict[str, Any]] = (),
        parallel_tool_calls: bool = False,
        metadata: dict[str, str] | None = None,
    ) -> GatewayRequest:
        return GatewayRequest(
            model=self.model,
            messages=to_gateway_messages(messages),
            tools=[GatewayToolSpec.model_validate(t) for t in tools],
            parallel_tool_calls=parallel_tool_calls,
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
        request = self.build_request(
            messages,
            tools=kwargs.get("tools", ()),
            parallel_tool_calls=kwargs.get("parallel_tool_calls", False),
            metadata=kwargs.get("metadata"),
        )
        message = to_ai_message(self.transport.send(request))
        return ChatResult(
            generations=[ChatGeneration(message=message)],
            llm_output={"model_name": message.response_metadata["model"]},
        )
