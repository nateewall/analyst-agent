import pytest

from analyst_agent import Gateway, SkillRequest
from analyst_agent.fixtures import EXPERIENCE_AGENT, WORKSPACE_ID, job_loss_at_58
from analyst_agent.logs import MemoryLog


@pytest.fixture
def deps():
    return job_loss_at_58(log=MemoryLog())


@pytest.fixture
def gateway(deps):
    return Gateway(deps)


@pytest.fixture
def ask(gateway):
    """Send a request as the experience agent."""

    def send(skill: str, token=EXPERIENCE_AGENT, render: str = "advisor", **inputs):
        request = SkillRequest(workspace_id=WORKSPACE_ID, skill=skill, render=render, inputs=inputs)
        return gateway.handle(token, request)

    return send
