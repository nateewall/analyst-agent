"""The skill contract: the eight things every skill file states."""

from typing import Literal

from pydantic import model_validator

from ..contracts import Frozen, Profile, ReasonCode, SourceTag

Step = Literal["frame", "adjust", "report", "return_path"]


class SkillTest(Frozen):
    name: str
    pass_mark: str = "not set"


class SkillContract(Frozen):
    """A team-written skill. The agent writes none of them.

    The eight things: (1) purpose and loop steps, (2) profiles allowed, (3) typed
    inputs, (4) typed return, (5) the tools it sees, (6) must and never rules with a
    standard reply per failure, (7) offline tests and pass marks, (8) version and owner.
    """

    name: str
    title: str
    # 1
    purpose: str
    steps: tuple[Step, ...]
    # 2
    profiles: tuple[Profile, ...]
    # 3 and 4
    inputs: str
    returns: str
    # 5: fixed before any outside content is read
    tools: tuple[str, ...]
    # 6
    must: tuple[str, ...]
    never: tuple[str, ...]
    failure_replies: dict[str, str]
    # 7
    tests: tuple[SkillTest, ...]
    # 8
    version: str
    owner: str

    spec_status: str
    build: Literal["built", "planned"]
    kind: Literal["frame", "loop", "read_only", "delivery", "return_path"]
    # Whether a caller can name this skill in a request.
    requestable: bool = True
    # What the model is told when it runs the skill.
    instructions: str = ""

    # Loop skills only: how the harness runs passes for this skill.
    check: Literal["target", "threshold"] | None = None
    stop_on_met: bool = False
    edit_base: Literal["head", "optimal"] | None = None
    edit_source: SourceTag | None = None
    edit_reason: ReasonCode | None = None
    report_versions: Literal["best", "passing", "explored"] | None = None

    @model_validator(mode="after")
    def _loop_fields(self) -> "SkillContract":
        loop_fields = (
            self.check,
            self.edit_base,
            self.edit_source,
            self.edit_reason,
            self.report_versions,
        )
        if self.kind == "loop" and any(value is None for value in loop_fields):
            raise ValueError(
                f"{self.name}: a loop skill must set check, edit_base, "
                "edit_source, edit_reason and report_versions"
            )
        if self.kind == "loop" and "edit_model" not in self.tools:
            raise ValueError(f"{self.name}: a loop skill must see edit_model")
        return self
