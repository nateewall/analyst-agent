"""The wire contract with the internal LLM gateway. DRAFT: replace with the real one.

TODO(llm-gateway): the gateway has its own request and response contract, which is
not in this repository yet. These models are a neutral stand-in so the adapter, the
transport and the tests can be built now. When the real contract is available,
change the models below (or map to them in `transport.py`) and keep the adapter in
`chat_model.py` unchanged. What the agent needs from any contract:

- several messages with roles system, user, assistant and tool;
- tool definitions given as a name, a description and a JSON schema;
- a way to ask for at most one tool call per reply;
- tool calls returned with an ID, a name and parsed arguments;
- a stop reason that marks a refusal, so the harness can hand off to the advisor;
- the assistant's content returned in a form that can be sent back unchanged on the
  next turn (current models check that earlier turns were not edited);
- token counts for every call, for cost tracking and LangSmith;
- the model ID that actually served the call, for the version manifest.
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

GATEWAY_CONTRACT_VERSION = "draft-0"

Role = Literal["system", "user", "assistant", "tool"]


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Response(BaseModel):
    # The gateway may add fields; unknown ones are ignored, not rejected.
    model_config = ConfigDict(extra="ignore")


class GatewayToolSpec(_Request):
    name: str
    description: str
    parameters: dict[str, Any]


class GatewayToolCall(_Response):
    id: str
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class GatewayMessage(_Request):
    role: Role
    # A string, or the provider's content blocks, passed through unchanged.
    content: str | list[dict[str, Any]] = ""
    tool_calls: list[GatewayToolCall] = Field(default_factory=list)
    tool_call_id: str | None = None


class GatewayRequest(_Request):
    contract_version: str = GATEWAY_CONTRACT_VERSION
    model: str
    messages: list[GatewayMessage]
    tools: list[GatewayToolSpec] = Field(default_factory=list)
    parallel_tool_calls: bool = False
    max_tokens: int
    effort: str | None = None
    # Request ID, skill and manifest fields, so gateway logs join the agent's logs.
    metadata: dict[str, str] = Field(default_factory=dict)


class GatewayUsage(_Response):
    input_tokens: int = 0
    output_tokens: int = 0


class GatewayResponse(_Response):
    model: str
    content: str | list[dict[str, Any]] = ""
    tool_calls: list[GatewayToolCall] = Field(default_factory=list)
    # "refusal" must mean the model declined the request.
    stop_reason: str = "end_turn"
    stop_details: dict[str, Any] | None = None
    usage: GatewayUsage = Field(default_factory=GatewayUsage)
