"""The gateway: the only way a caller reaches the agent.

It assigns the profile, binds the session to one advisor and one household, checks
entitlement before validation, counts the budget, and hands the agent a workspace ID
and typed inputs. It never passes the transcript, the plan contents, tools or a
market set. Token handling here is a stand-in for real authentication.
"""

from itertools import count
from typing import Any, Literal

from langgraph.graph.state import CompiledStateGraph
from pydantic import Field, ValidationError

from .contracts import (
    Caller,
    Frozen,
    Profile,
    Render,
    RequestEnvelope,
    ResponseEnvelope,
)
from .harness import Deps, build_graph
from .manifest import build_manifest
from .skills import INPUT_MODELS, validate_skills
from .tracing import run_config
from .workspace import UnknownId


class Token(Frozen):
    """The verified claims of a caller's token. Identity and role come from here only."""

    subject: str
    caller_type: Literal["experience_agent", "advisor_agent", "partner"]
    advisor_id: str
    household_key: str
    tier: str = "standard"
    role: str = "advisor"


class SkillRequest(Frozen):
    """What a caller may send. It cannot choose its profile, tools or market set."""

    workspace_id: str
    skill: str
    render: Render = "advisor"
    inputs: dict[str, Any] = Field(default_factory=dict)


class Gateway:
    def __init__(
        self,
        deps: Deps,
        graph: CompiledStateGraph | None = None,
        *,
        budget_per_identity: int = 100,
    ) -> None:
        validate_skills(deps.skills, set(deps.tools))
        self.deps = deps
        self.graph = graph or build_graph(deps)
        self.manifest = build_manifest(deps)
        self.budget_per_identity = budget_per_identity
        self._spent: dict[str, int] = {}
        self._ids = count(1)

    @staticmethod
    def profile_for(token: Token) -> Profile:
        return "internal" if token.caller_type == "experience_agent" else "external"

    def _refusal_code(self, token: Token, request: SkillRequest, profile: Profile) -> str | None:
        """Entitlement first, then binding, then validation."""
        if profile == "external":
            # Phase 1 builds the internal profile only, and client data stays internal.
            return "external_profile_not_built"
        skill = self.deps.skills.get(request.skill)
        if skill is None:
            return "unknown_skill"
        if not skill.requestable:
            return "internal_skill"
        if skill.build != "built":
            return "skill_not_built"
        if profile not in skill.profiles:
            return "not_entitled"
        if request.render != "advisor":
            # Phase 1 explanations are advisor-facing only.
            return "render_not_entitled"
        try:
            workspace = self.deps.workspaces.get(request.workspace_id)
        except UnknownId:
            return "unknown_workspace"
        if (workspace.advisor_id, workspace.household_key) != (
            token.advisor_id,
            token.household_key,
        ):
            return "workspace_not_bound"
        if self._spent.get(token.subject, 0) >= self.budget_per_identity:
            return "budget_spent"
        try:
            INPUT_MODELS[skill.inputs].model_validate(request.inputs)
        except ValidationError:
            return "invalid_inputs"
        return None

    def handle(self, token: Token, request: SkillRequest | dict[str, Any]) -> ResponseEnvelope:
        request = SkillRequest.model_validate(request)
        request_id = f"req-{next(self._ids)}"
        profile = self.profile_for(token)
        caller = Caller(
            caller_type=token.caller_type,
            tier=token.tier,
            role=token.role,
            household_key=token.household_key,
        )
        code = self._refusal_code(token, request, profile)
        self.deps.log.write(
            "request_envelope",
            request_id,
            self.manifest,
            caller=caller.model_dump(),
            profile=profile,
            skill=request.skill,
            render=request.render,
            refused=code,
        )
        if code is not None:
            # Outside callers get a uniform refusal with no reason code.
            return ResponseEnvelope(
                request_id=request_id,
                status="refused",
                reason_code=code if profile == "internal" else None,
            )

        workspace = self.deps.workspaces.get(request.workspace_id)
        self.deps.log.write(
            "objective_record",
            request_id,
            self.manifest,
            **workspace.scope.objective.model_dump(),
        )
        envelope = RequestEnvelope(
            request_id=request_id,
            manifest=self.manifest,
            caller=caller,
            profile=profile,
            workspace_id=request.workspace_id,
            skill=request.skill,
            render=request.render,
            inputs=request.inputs,
        )
        # LangSmith, when enabled: the run is named after the skill and carries the
        # request ID and the version manifest.
        state = self.graph.invoke({"request": envelope}, config=run_config(envelope))
        # Each pass counts against the caller's budget; a read-only request counts once.
        passes = max(1, state.get("passes", 0))
        self._spent[token.subject] = self._spent.get(token.subject, 0) + passes
        return state["response"]
