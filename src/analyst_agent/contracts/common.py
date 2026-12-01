"""Base class shared by every typed record."""

from pydantic import BaseModel, ConfigDict


class Frozen(BaseModel):
    """An immutable, closed record. Unknown fields are rejected.

    A request carries a plan and nothing else: no field exists for a market set, a
    seed or an assumption, so a caller cannot supply one.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")
