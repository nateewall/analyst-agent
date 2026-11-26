"""The version manifest: what was running when a record was written."""

from importlib.metadata import PackageNotFoundError, version

from .agent.prompts import PROMPTS_VERSION
from .contracts import Manifest
from .explain.guard import GUARD_POLICY_VERSION
from .harness.deps import Deps
from .libraries import RULE_LIBRARY_VERSION

try:
    HARNESS_VERSION = version("analyst-agent")
except PackageNotFoundError:  # running from a source tree that is not installed
    HARNESS_VERSION = "0.0.0"


def build_manifest(deps: Deps, serving: str | None = None) -> Manifest:
    """Model and harness are recorded as a pair, with everything else that can change."""
    engines = deps.engines
    return Manifest(
        model=deps.policy.model_id,
        serving=serving or deps.serving,
        prompts=PROMPTS_VERSION,
        harness=HARNESS_VERSION,
        tools={name: spec.contract_version for name, spec in sorted(deps.tools.items())},
        skills={name: skill.version for name, skill in sorted(deps.skills.items())},
        engine=engines.version,
        rules=RULE_LIBRARY_VERSION,
        guard_policy=GUARD_POLICY_VERSION,
        engine_contract=engines.contract_version,
    )
