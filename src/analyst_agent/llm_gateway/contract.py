"""The wire contract with the LLM gateway. DRAFT: the gateway is supplied separately.

TODO(llm-gateway): replace these models with the gateway's own contract, or skip this
adapter entirely and plug the supplied gateway client in as
``ANALYST_AGENT_LLM_PROVIDER=package.module:factory`` returning a LangChain
`BaseChatModel`. Whatever the route, the agent needs from the gateway:

- a system message and a user message in, text out (the agent calls no tools);
- a stop reason that marks a refusal, so the code-written reply is sent instead;
- token counts for every call, for cost tracking in the log;
- the model ID that actually served the call, for the version manifest;
- no silent fallback to another model, or a report of the model that served it.
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

GATEWAY_CONTRACT_VERSION = "draft-1"

Role = Literal["system", "user", "assistant"]


class GatewayMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Role
    # A string, or the provider's content blocks, passed through unchanged.
    content: str | list[dict[str, Any]] = ""


class GatewayRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: str = GATEWAY_CONTRACT_VERSION
    model: str
    messages: list[GatewayMessage]
    max_tokens: int
    effort: str | None = None
    # Request ID and manifest fields, so gateway logs join the agent's logs.
    metadata: dict[str, str] = Field(default_factory=dict)


class GatewayUsage(BaseModel):
    model_config = ConfigDict(extra="ignore")

    input_tokens: int = 0
    output_tokens: int = 0


class GatewayResponse(BaseModel):
    # The gateway may add fields; unknown ones are ignored, not rejected.
    model_config = ConfigDict(extra="ignore")

    model: str
    content: str | list[dict[str, Any]] = ""
    # "refusal" must mean the model declined the request.
    stop_reason: str = "end_turn"
    stop_details: dict[str, Any] | None = None
    usage: GatewayUsage = Field(default_factory=GatewayUsage)
