"""What the harness is built from. Swap any part without touching the graph."""

from dataclasses import dataclass, field

from ..agent.policy import AgentPolicy
from ..engines import Engines
from ..logs import LogSink, MemoryLog
from ..weaknesses import WeaknessLibrary


@dataclass
class Deps:
    engines: Engines
    weaknesses: WeaknessLibrary
    policy: AgentPolicy
    log: LogSink = field(default_factory=MemoryLog)
    # The market set every run simulates on. The caller cannot choose it.
    market_set: str = "loop-v0"
    # Where the model is served, for the version manifest: "local", "anthropic",
    # "llm_gateway", or whatever ANALYST_AGENT_SERVING says.
    serving: str = "local"
