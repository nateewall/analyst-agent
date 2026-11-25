"""LangSmith tracing. Off unless LANGSMITH_TRACING=true; nothing here needs a key.

LangGraph and LangChain trace themselves once the standard LangSmith variables are
set, so the internal environment only needs its own:

    LANGSMITH_TRACING=true
    LANGSMITH_API_KEY=...            # the internal environment's key
    LANGSMITH_ENDPOINT=https://...   # a self-hosted LangSmith, if there is one
    LANGSMITH_PROJECT=analyst-agent-prototype
    LANGSMITH_WORKSPACE_ID=...       # if the key spans several workspaces

What this module adds:

- `run_config`: every request's graph run is named after its skill and carries the
  request ID and the version manifest, so a trace joins its log records and a score
  always names the exact agent that earned it.
- `tool_span`: the typed tools are not LangChain tools, so each call through the
  tool gate is recorded as its own ``tool`` run, with the actor, the skill and any
  rejection. Engine runs happen inside these spans.

Traces hold plan figures and tool results. Set LANGSMITH_HIDE_INPUTS=true and
LANGSMITH_HIDE_OUTPUTS=true if they must not leave the process.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from langchain_core.runnables import RunnableConfig

from .contracts import RequestEnvelope


def tracing_enabled() -> bool:
    try:
        from langsmith.utils import tracing_is_enabled
    except ImportError:  # langsmith is a dependency of langchain-core; be safe anyway
        return False
    return bool(tracing_is_enabled())


def run_config(envelope: RequestEnvelope) -> RunnableConfig:
    manifest = envelope.manifest
    return {
        "run_name": f"analyst_agent.{envelope.skill}",
        "tags": [
            "analyst-agent",
            f"skill:{envelope.skill}",
            f"profile:{envelope.profile}",
            f"model:{manifest.model}",
            f"engine:{manifest.engine}",
        ],
        "metadata": {
            "request_id": envelope.request_id,
            "skill": envelope.skill,
            "profile": envelope.profile,
            "render": envelope.render,
            "workspace_id": envelope.workspace_id,
            "manifest": manifest.model_dump(mode="json"),
        },
    }


class _Span:
    def __init__(self, run: Any) -> None:
        self._run = run

    def end(self, outputs: dict[str, Any], *, rejected: str | None = None) -> None:
        if self._run is None:
            return
        if rejected:
            self._run.add_metadata({"rejected": rejected})
        self._run.end(outputs=outputs)


@contextmanager
def tool_span(name: str, args: dict[str, Any], *, actor: str, skill: str | None) -> Iterator[_Span]:
    """One LangSmith ``tool`` run per tool call. A no-op when tracing is off."""
    if not tracing_enabled():
        yield _Span(None)
        return
    from langsmith import trace

    with trace(
        name=name,
        run_type="tool",
        inputs={"args": args},
        tags=[f"actor:{actor}"] + ([f"skill:{skill}"] if skill else []),
        metadata={"actor": actor, "skill": skill},
    ) as run:
        yield _Span(run)


def flush() -> None:
    """Wait for queued traces to be sent. Call before a short-lived process exits."""
    if not tracing_enabled():
        return
    from langchain_core.tracers.langchain import wait_for_all_tracers

    wait_for_all_tracers()
