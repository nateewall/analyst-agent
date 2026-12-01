"""The components under contract: whatever the environment configures."""

import os
from pathlib import Path

import pytest

from analyst_agent.bootstrap import build_engines, build_weaknesses
from analyst_agent.config import Settings
from analyst_agent.contracts import PlanDocument
from analyst_agent.fixtures import job_loss_at_58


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
def contract_plan():
    """A plan the configured engines can read. The demo plan suits the stub only."""
    path = os.environ.get("ANALYST_AGENT_CONTRACT_PLAN")
    if not path:
        return job_loss_at_58()
    return PlanDocument.model_validate_json(Path(path).read_text("utf-8"))
