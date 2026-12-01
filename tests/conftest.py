import pytest

from analyst_agent import Analyst
from analyst_agent.fixtures import demo_deps, job_loss_at_58


@pytest.fixture
def deps():
    return demo_deps()


@pytest.fixture
def analyst(deps):
    return Analyst(deps)


@pytest.fixture
def plan():
    return job_loss_at_58()
