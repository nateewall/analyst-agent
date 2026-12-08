import pytest

from analyst_agent import Analyst
from analyst_agent.fixtures import demo_deps, job_loss_at_58


@pytest.fixture(scope="session", autouse=True)
def _owl_planning_date():
    """Pin Owl's today to the planning date in the environment (the default unless
    ANALYST_AGENT_PLANNING_DATE says otherwise) for the whole session, as the Owl engines
    do when built, so tests that build Owl cases directly agree with them."""
    try:
        import owlplanner  # noqa: F401
    except ImportError:
        yield
        return
    from analyst_agent.config import Settings
    from analyst_agent.engines.owl import clock

    clock.pin(Settings.from_env().planning_day)
    yield


@pytest.fixture
def deps():
    return demo_deps()


@pytest.fixture
def analyst(deps):
    return Analyst(deps)


@pytest.fixture
def plan():
    return job_loss_at_58()
