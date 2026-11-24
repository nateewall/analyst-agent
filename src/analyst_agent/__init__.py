"""Analyst agent scaffold.

A stateless model follows team-written skills over typed tools. The engines do the
math, code makes every pass-or-fail decision, and the agent's wording is rendered
from a locked list of engine-verified claims.
"""

from .gateway import Gateway, SkillRequest, Token
from .harness import Deps, build_graph

__all__ = ["Deps", "Gateway", "SkillRequest", "Token", "build_graph"]
