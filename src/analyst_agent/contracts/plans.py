"""The base plan: the one input to a run."""

from typing import Any

from pydantic import Field

from .common import Frozen


class PlanDocument(Frozen):
    """A plan as the engines and the weakness rules read it.

    The scaffold never reads ``body``: it passes the plan to the engines and the
    weakness library, which interpret it. The plan schema comes with the engine
    contracts, supplied separately. ``schema_version`` names the schema the body
    follows, so a run record always says which schema it was read under.
    """

    plan_id: str
    schema_version: str
    body: dict[str, Any] = Field(default_factory=dict)
