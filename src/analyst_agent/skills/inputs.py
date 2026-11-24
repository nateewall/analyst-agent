"""Typed inputs for each skill. The gateway validates a request against these.

Free text is kept as data and never read as an instruction: `note` is stored and
logged, checked by the output guard, and never sent to the model.
"""

from typing import Literal

from pydantic import BaseModel

from ..contracts import Frozen


class NoInputs(Frozen):
    note: str | None = None


class LoopInputs(NoInputs):
    pass


class WhatIfInputs(NoInputs):
    scenario_id: str | None = None


class ExplainInputs(NoInputs):
    version_id: str | None = None


class CompareInputs(NoInputs):
    version_id: str | None = None
    other_version_id: str | None = None


class ChallengeInputs(NoInputs):
    new_input: bool = False


class PreferenceInputs(NoInputs):
    # The six routes from Part 7.
    route: (
        Literal[
            "new_fact",
            "constraint",
            "different_goal",
            "belief_about_future",
            "cannot_represent",
            "no_new_input",
        ]
        | None
    ) = None


INPUT_MODELS: dict[str, type[BaseModel]] = {
    model.__name__: model
    for model in (
        NoInputs,
        LoopInputs,
        WhatIfInputs,
        ExplainInputs,
        CompareInputs,
        ChallengeInputs,
        PreferenceInputs,
    )
}
