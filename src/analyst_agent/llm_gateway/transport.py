"""How a gateway request reaches the internal LLM gateway.

`GatewayTransport` is the seam. `HttpGatewayTransport` is a plain JSON-over-HTTPS
draft; the internal environment can replace it with the gateway's own client
library by passing any object with a matching ``send`` method.
"""

import os
from typing import Protocol

from .contract import GatewayRequest, GatewayResponse

API_KEY_ENV = "ANALYST_AGENT_LLM_GATEWAY_API_KEY"


class GatewayError(RuntimeError):
    """The gateway failed to answer. Not a refusal: a refusal is a stop reason."""


class GatewayTransport(Protocol):
    def send(self, request: GatewayRequest) -> GatewayResponse: ...


class HttpGatewayTransport:
    """POSTs the request as JSON and parses the reply.

    TODO(llm-gateway): set the path, the auth header and any required headers from
    the gateway contract. The key is read from ANALYST_AGENT_LLM_GATEWAY_API_KEY when
    the transport is built, and is never logged or put on a record.
    """

    def __init__(
        self,
        url: str,
        *,
        timeout_s: float = 120.0,
        api_key_env: str = API_KEY_ENV,
        auth_header: str = "Authorization",
        auth_scheme: str = "Bearer",
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        import httpx

        headers = {"Content-Type": "application/json", **(extra_headers or {})}
        key = os.environ.get(api_key_env)
        if key:
            headers[auth_header] = f"{auth_scheme} {key}".strip()
        self.url = url
        self._client = httpx.Client(timeout=timeout_s, headers=headers)

    def send(self, request: GatewayRequest) -> GatewayResponse:
        import httpx

        try:
            reply = self._client.post(self.url, json=request.model_dump(mode="json"))
            reply.raise_for_status()
        except httpx.HTTPError as error:
            raise GatewayError(f"LLM gateway call failed: {error}") from error
        return GatewayResponse.model_validate(reply.json())
