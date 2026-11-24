"""The eleven team-written skills, loaded from one TOML file each."""

import tomllib
from collections.abc import Mapping
from functools import cache
from importlib import resources
from types import MappingProxyType

from .contract import SkillContract, SkillTest
from .inputs import INPUT_MODELS

__all__ = ["INPUT_MODELS", "SkillContract", "SkillTest", "load_skills", "validate_skills"]


@cache
def load_skills() -> Mapping[str, SkillContract]:
    """Read every skill file. Skills are versioned with the package and read-only."""
    skills = {}
    folder = resources.files(__package__) / "definitions"
    for entry in sorted(folder.iterdir(), key=lambda e: e.name):
        if entry.name.endswith(".toml"):
            contract = SkillContract.model_validate(tomllib.loads(entry.read_text("utf-8")))
            skills[contract.name] = contract
    return MappingProxyType(skills)


def validate_skills(skills: Mapping[str, SkillContract], tool_names: set[str]) -> None:
    """Fail fast if a skill names a tool or an inputs model that does not exist."""
    for skill in skills.values():
        unknown = set(skill.tools) - tool_names
        if unknown:
            raise ValueError(f"{skill.name} names unknown tools: {sorted(unknown)}")
        if skill.inputs not in INPUT_MODELS:
            raise ValueError(f"{skill.name} names an unknown inputs model: {skill.inputs}")
