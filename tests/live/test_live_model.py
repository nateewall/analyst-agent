"""Live smoke tests against the configured model. Skipped unless ANALYST_AGENT_LIVE=1.

They spend real tokens. Run them in the internal environment once the LLM gateway is
configured:

    ANALYST_AGENT_LIVE=1 ANALYST_AGENT_LIVE_RUNS=10 uv run --env-file .env pytest tests/live

The plan is the demo plan unless ANALYST_AGENT_CONTRACT_PLAN names a plan file.
"""

import dataclasses
import os
from pathlib import Path

import pytest

from analyst_agent import Analyst
from analyst_agent.bootstrap import build_deps
from analyst_agent.config import Settings
from analyst_agent.contracts import PlanDocument
from analyst_agent.fixtures import job_loss_at_58, job_loss_at_58_owl
from analyst_agent.logs import MemoryLog

pytestmark = pytest.mark.skipif(
    os.environ.get("ANALYST_AGENT_LIVE") != "1", reason="set ANALYST_AGENT_LIVE=1 to call the model"
)

RUNS = int(os.environ.get("ANALYST_AGENT_LIVE_RUNS", "1"))


def plan() -> PlanDocument:
    path = os.environ.get("ANALYST_AGENT_CONTRACT_PLAN")
    if not path:
        owl = Settings.from_env().engines == "owl"
        return job_loss_at_58_owl() if owl else job_loss_at_58()
    return PlanDocument.model_validate_json(Path(path).read_text("utf-8"))


@pytest.mark.parametrize("run", range(RUNS))
def test_a_run_completes_on_the_live_model(run):
    settings = dataclasses.replace(Settings.from_env(), policy="llm")
    log = MemoryLog()
    response = Analyst(build_deps(settings, log=log)).run(plan())
    # Stage 1 exit: no unhandled error. A fallback to the code-written reply is a
    # finding to read in the log, not a failure here.
    assert response.status == "answered", response
    assert response.text
    render = log.of("render")[0].body
    assert render["input_tokens"] is not None, "the provider must report token counts"
