"""Base class shared by every typed record."""

from pydantic import BaseModel, ConfigDict


class Frozen(BaseModel):
    """An immutable, closed record.

    Unknown fields are rejected. That is how the spec's rule "the agent cannot pass a
    market set, a seed, an assumption, a target or a threshold" is enforced: those
    fields do not exist on any agent-facing input.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")
