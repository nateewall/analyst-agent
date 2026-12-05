"""The components under contract: whatever the environment configures."""

import os
from pathlib import Path

import pytest

from analyst_agent.bootstrap import build_engines, build_weaknesses
from analyst_agent.config import Settings
from analyst_agent.contracts import PlanDocument
from analyst_agent.fixtures import job_loss_at_58, job_loss_at_58_owl
from analyst_agent.placeholders import MarketSet

# The contract does not depend on the number of paths, and Owl solves every path.
CONTRACT_MARKET = MarketSet("contract-v0", 8, 1001, "run")


@pytest.fixture(scope="session")
def settings():
    return Settings.from_env()


@pytest.fixture(scope="session")
def engines(settings):
    return build_engines(settings)


@pytest.fixture(scope="session")
def weaknesses(settings):
    return build_weaknesses(settings)


@pytest.fixture(scope="session")
def market():
    return CONTRACT_MARKET


@pytest.fixture(scope="session")
def contract_plan(settings):
    """A plan the configured engines can read: ANALYST_AGENT_CONTRACT_PLAN, or the demo
    plan in the stub's schema or Owl's."""
    path = os.environ.get("ANALYST_AGENT_CONTRACT_PLAN")
    if path:
        return PlanDocument.model_validate_json(Path(path).read_text("utf-8"))
    return job_loss_at_58_owl() if settings.engines == "owl" else job_loss_at_58()
