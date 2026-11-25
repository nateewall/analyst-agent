"""The engine package adapter, over a fake client that speaks the wire contract.

The fake wraps the stub engine behind plain JSON dicts, as the real package would
answer. The loop must give the same answer as with the stub called directly.
"""

import pytest

from analyst_agent import Gateway, SkillRequest
from analyst_agent.contracts import PlanVersion, Strategy
from analyst_agent.engines import CannotRepresent, OptimizeRequest, PackageEngine, SimulateRequest
from analyst_agent.fixtures import (
    EXPERIENCE_AGENT,
    WORKSPACE_ID,
    current_plan,
    job_loss_at_58,
    scope_record,
    stub_engines,
)
from analyst_agent.placeholders import MARKET_SETS


class EngineOutOfScope(Exception):
    """Stands in for the package's own 'cannot model this' error."""


class JsonStubClient:
    optimizer_version = "opt-9.1"
    simulator_version = "sim-4.2"

    def __init__(self) -> None:
        self.stub = stub_engines(current_plan(), scope_record()).optimizer
        self.simulate_requests: list[dict] = []

    def optimize(self, request: dict) -> dict:
        req = OptimizeRequest.model_validate(request)
        if "unmodeled" in req.plan.constraints:
            raise EngineOutOfScope("constraint 'unmodeled' is not in the engine")
        version = PlanVersion(
            version_id=req.version_id,
            parent_id=None,
            slot="optimal",
            model=req.plan,
            source="optimal",
        )
        return self.stub.solve(version, req.strategy_id).model_dump(mode="json")

    def simulate(self, request: dict) -> dict:
        self.simulate_requests.append(request)
        req = SimulateRequest.model_validate(request)
        strategy = Strategy(
            strategy_id=req.strategy_id,
            version_id=req.version_id,
            model=req.plan,
            optimized=req.optimized,
        )
        market = MARKET_SETS[req.market_set.name]
        return self.stub.run(strategy, market).model_dump(mode="json")


def package_deps(client: JsonStubClient):
    engines = PackageEngine(client, cannot_represent=(EngineOutOfScope,)).engines()
    return job_loss_at_58(engines=engines)


def ask(deps, skill="least_sacrifice_change", **inputs):
    request = SkillRequest(workspace_id=WORKSPACE_ID, skill=skill, inputs=inputs)
    return Gateway(deps).handle(EXPERIENCE_AGENT, request)


def test_the_package_adapter_gives_the_same_answer_as_the_stub():
    client = JsonStubClient()
    through_package = ask(package_deps(client))
    direct = ask(job_loss_at_58())
    assert through_package.stop_reason == direct.stop_reason == "target_met"
    assert through_package.text == direct.text
    assert Gateway(package_deps(client)).manifest.engine == "opt-9.1+sim-4.2"


def test_the_harness_sends_the_market_set_and_the_optimizer_solution():
    client = JsonStubClient()
    ask(package_deps(client))
    baseline, optimized = client.simulate_requests[0], client.simulate_requests[1]
    assert baseline["optimized"] is False and baseline["solution"] is None
    assert optimized["optimized"] is True and optimized["solution"]["yearly"]
    assert optimized["market_set"] == {"name": "loop-v0", "paths": 1000, "seed": 1001}
    assert all(r["contract_version"] == "0.1.0" for r in client.simulate_requests)


def test_a_package_error_that_means_cannot_represent_hands_off():
    engine = PackageEngine(JsonStubClient(), cannot_represent=(EngineOutOfScope,))
    version = PlanVersion(
        version_id="v9",
        parent_id=None,
        slot="optimal",
        model=current_plan(constraints=("unmodeled",)),
        source="optimal",
    )
    with pytest.raises(CannotRepresent, match="unmodeled"):
        engine.solve(version, "s9")


def test_an_answer_for_the_wrong_strategy_is_a_bug_not_a_result():
    class Confused(JsonStubClient):
        def optimize(self, request):
            answer = super().optimize(request)
            return answer | {"strategy_id": "someone-else"}

    engine = PackageEngine(Confused())
    version = PlanVersion(
        version_id="v9", parent_id=None, slot="optimal", model=current_plan(), source="optimal"
    )
    with pytest.raises(RuntimeError, match="different strategy"):
        engine.solve(version, "s9")
