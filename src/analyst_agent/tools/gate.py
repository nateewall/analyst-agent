"""The gate every tool call passes through, from the agent or from the harness.

It enforces, in code and at the boundary:
  - a skill sees only its own tools, fixed before any outside content is read
  - the agent cannot call a harness tool (so it cannot start or skip a pass)
  - entitlement at each call
  - schema-valid, closed inputs
and it writes the agent-step and engine-run log records.
"""

from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, ValidationError

from ..contracts import Manifest
from ..logs import LogSink
from ..tracing import tool_span
from ..workspace import UnknownId
from .base import Actor, Rejection, ToolContext, ToolRejected, ToolSpec


class ToolGate:
    def __init__(
        self,
        tools: Mapping[str, ToolSpec],
        ctx: ToolContext,
        log: LogSink,
        manifest: Manifest,
    ) -> None:
        self.tools = tools
        self.ctx = ctx
        self.log = log
        self.manifest = manifest

    def _denied(self, name: str, actor: Actor, allowed: tuple[str, ...] | None) -> str | None:
        spec = self.tools.get(name)
        if spec is None:
            return "unknown_tool"
        if actor == "agent":
            if allowed is None or name not in allowed:
                return "not_in_skill"
            if spec.caller != "agent":
                return "harness_only"
        if self.ctx.profile not in spec.profiles:
            return "not_entitled"
        return None

    def call(
        self,
        name: str,
        args: dict[str, Any],
        *,
        actor: Actor,
        skill: str | None = None,
        allowed: tuple[str, ...] | None = None,
    ) -> BaseModel:
        """Run one tool call. Returns the tool's output or a Rejection."""
        with tool_span(name, args, actor=actor, skill=skill) as span:
            result = self._run(name, args, actor, allowed)
            rejected = result.code if isinstance(result, Rejection) else None
            span.end(result.model_dump(mode="json"), rejected=rejected)
        self._record(name, args, actor, skill, result)
        return result

    def _run(
        self, name: str, args: dict[str, Any], actor: Actor, allowed: tuple[str, ...] | None
    ) -> BaseModel:
        code = self._denied(name, actor, allowed)
        if code:
            return Rejection(code=code, detail=f"{name} is not available here")
        spec = self.tools[name]
        try:
            parsed = spec.input_model.model_validate(args)
            return spec.handler(self.ctx, parsed)
        except ValidationError as error:
            first = error.errors()[0]
            where = ".".join(str(part) for part in first["loc"])
            return Rejection(code="invalid_input", detail=f"{where}: {first['msg']}")
        except ToolRejected as error:
            return Rejection(code=error.code, detail=error.detail)
        except UnknownId as error:
            return Rejection(code="unknown_id", detail=str(error.args[0]))

    def _record(
        self, name: str, args: dict[str, Any], actor: Actor, skill: str | None, result: BaseModel
    ) -> None:
        rejected = result.code if isinstance(result, Rejection) else None
        request_id = self.ctx.request_id
        if actor == "agent":
            self.log.write(
                "agent_step",
                request_id,
                self.manifest,
                step="tool_call",
                skill=skill,
                tool=name,
                args=args,
                rejected=rejected,
            )
        run_id = getattr(result, "run_id", None)
        if run_id and self.tools[name].writes == "run_record":
            run = self.ctx.workspace.run(run_id)
            self.log.write(
                "engine_run",
                request_id,
                self.manifest,
                run_id=run.run_id,
                run_kind=run.kind,
                version_id=run.version_id,
                input_hash=run.input_hash,
                engine_version=run.engine_version,
                market_set=run.market_set,
                seed=run.seed,
                figures=run.simulate.figures.model_dump() if run.simulate else None,
                objective_value=run.optimize.objective_value if run.optimize else None,
            )
