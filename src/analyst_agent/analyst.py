"""The entry point: one base plan in, one guarded explanation out.

    analyst = Analyst(build_deps(Settings.from_env()))
    response = analyst.run(plan)

It validates the request, attaches the request ID, the version manifest and the
market set, logs the request, and runs the graph. The caller supplies a plan and
nothing else: it cannot choose the market set, the engines or the weakness rules.
"""

from typing import Any
from uuid import uuid4

from langgraph.graph.state import CompiledStateGraph
from pydantic import ValidationError

from .contracts import PlanDocument, PlanRequest, PlanResponse, RunEnvelope
from .harness import Deps, build_graph
from .manifest import build_manifest
from .placeholders import MARKET_SETS


class Analyst:
    def __init__(self, deps: Deps, graph: CompiledStateGraph | None = None) -> None:
        if deps.market_set not in MARKET_SETS:
            raise ValueError(f"unknown market set {deps.market_set!r}")
        self.deps = deps
        self.graph = graph or build_graph(deps)
        self.manifest = build_manifest(deps)

    def _refuse(self, request_id: str, code: str, **detail: Any) -> PlanResponse:
        self.deps.log.write("request", request_id, self.manifest, refused=code, **detail)
        return PlanResponse(request_id=request_id, status="refused", reason_code=code)

    def run(self, request: PlanRequest | PlanDocument | dict[str, Any]) -> PlanResponse:
        request_id = f"req-{uuid4().hex[:12]}"
        try:
            if isinstance(request, PlanDocument):
                request = PlanRequest(plan=request)
            else:
                request = PlanRequest.model_validate(request)
        except ValidationError as error:
            return self._refuse(request_id, "invalid_request", errors=error.error_count())
        if request.render != "advisor":
            # Explanations are advisor-facing only in this prototype.
            return self._refuse(request_id, "render_not_entitled")

        envelope = RunEnvelope(
            request_id=request_id,
            manifest=self.manifest,
            plan=request.plan,
            render=request.render,
            market_set=self.deps.market_set,
        )
        self.deps.log.write(
            "request",
            request_id,
            self.manifest,
            plan_id=request.plan.plan_id,
            schema_version=request.plan.schema_version,
            render=request.render,
            market_set=self.deps.market_set,
            refused=None,
        )
        state = self.graph.invoke({"envelope": envelope})
        return state["response"]
