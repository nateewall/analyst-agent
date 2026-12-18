"""The version manifest: what was running when a record was written."""

from importlib.metadata import PackageNotFoundError, version

from .agent.prompts import PROMPTS_VERSION
from .contracts import Manifest
from .explain.claims import PACKET_VERSION
from .explain.guard import GUARD_POLICY_VERSION
from .explain.packet2 import SERVED_PACKET2
from .harness.deps import Deps
from .phases.rules import COMPARISON_RULES_VERSION

try:
    HARNESS_VERSION = version("analyst-agent")
except PackageNotFoundError:  # running from a source tree that is not installed
    HARNESS_VERSION = "0.0.0"


def build_manifest(deps: Deps) -> Manifest:
    """Model and harness are recorded as a pair, with everything else that can change."""
    return Manifest(
        model=deps.policy.model_id,
        serving=deps.serving,
        prompts=PROMPTS_VERSION,
        harness=HARNESS_VERSION,
        engine=deps.engines.version,
        engine_contract=deps.engines.contract_version,
        weaknesses=deps.weaknesses.version,
        weakness_contract=deps.weaknesses.contract_version,
        guard_policy=GUARD_POLICY_VERSION,
        # The packet the harness serves: packet 2 to engines that name their replay
        # rules, packet 1 to the rest.
        packet=SERVED_PACKET2 if deps.engines.replay_rules is not None else PACKET_VERSION,
        planning_date=deps.engines.planning_date,
        comparison_rules=COMPARISON_RULES_VERSION,
    )
