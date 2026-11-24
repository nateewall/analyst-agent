"""What every tool shares: its contract, its context, and the typed rejection."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel

from ..contracts import Frozen, Profile
from ..engines import Engines
from ..placeholders import MarketSet
from ..workspace import Workspace

Actor = Literal["agent", "harness"]
CONTRACT_VERSION = "0.1.0"


class Rejection(Frozen):
    """A typed refusal from a tool. Returned in place of a result, never raised to the model."""

    rejected: Literal[True] = True
    code: str
    detail: str = ""


class ToolRejected(Exception):
    """Raised inside a tool handler. The gate turns it into a Rejection."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


@dataclass
class ToolContext:
    """What a tool can reach for one request.

    The market set comes from the scope record and is attached by the harness. No
    agent-facing input has a field for it.
    """

    workspace: Workspace
    engines: Engines
    profile: Profile
    request_id: str
    market_set: MarketSet
    passes_used: int = 0
    # Set by the gateway once an advisor or client has confirmed a constraint.
    confirmed: bool = False


@dataclass(frozen=True)
class ToolSpec:
    """One tool's contract. A new engine release is tested against unchanged signatures."""

    name: str
    caller: Actor
    description: str
    input_model: type[BaseModel]
    output_model: type[BaseModel]
    handler: Callable[[ToolContext, Any], BaseModel]
    writes: Literal["nothing", "run_record", "version", "packet"] = "nothing"
    contract_version: str = CONTRACT_VERSION
    profiles: tuple[Profile, ...] = ("internal", "external")

    def llm_schema(self) -> dict[str, Any]:
        """The schema a chat model is bound to. Execution always goes through the gate."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.input_model.model_json_schema(),
            },
        }
