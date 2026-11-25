"""What the harness is built from. Swap any part without touching the graph."""

from collections.abc import Mapping
from dataclasses import dataclass, field

from ..agent.policy import AgentPolicy
from ..engines import Engines
from ..logs import LogSink, MemoryLog
from ..skills import SkillContract, load_skills
from ..tools import TOOLS, ToolSpec
from ..workspace import WorkspaceStore


@dataclass
class Deps:
    workspaces: WorkspaceStore
    engines: Engines
    policy: AgentPolicy
    log: LogSink = field(default_factory=MemoryLog)
    skills: Mapping[str, SkillContract] = field(default_factory=load_skills)
    tools: Mapping[str, ToolSpec] = field(default_factory=lambda: TOOLS)
    # Where the model is served, for the version manifest: "local", "anthropic",
    # "llm_gateway", or whatever ANALYST_AGENT_SERVING says.
    serving: str = "local"
