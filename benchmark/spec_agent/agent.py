"""The spec agent: a deep agent that builds one scenario's range specs over the typed tools.

``build_agent(model, ...)`` returns a compiled LangGraph graph made by ``create_deep_agent``:

- the system prompt in ``prompts.py``; the procedure itself is the scenario-spec-builder skill;
- ``skills=["/benchmark/skills/"]``: both skills (scenario-spec-builder and
  retirement-scenario-synth) are listed in the system prompt and read on demand;
- the backend: the repository at ``/`` (``FilesystemBackend``, ``virtual_mode=True``, so file
  tools cannot leave it) and the workspace at ``/benchmark/work/`` (its own
  ``FilesystemBackend`` when the workspace is elsewhere); offloaded tool results and history
  go under ``/benchmark/work/.spec_agent/``;
- the nine typed tools (``tools.make_tools``) with ``work`` bound to the workspace;
- no shell: a ``FilesystemBackend`` has no ``execute``;
- file-tool permissions: writes only under ``/benchmark/work/``; ``.git``, ``.venv`` and
  ``.env`` files unreadable. The typed tools write the catalog and the specs themselves;
- a ``cell-tuner`` subagent with ``measure``, ``sample``, ``derive``, the file tools and the
  same skills, for one cell's P1, P2 and P3;
- a ``general-purpose`` subagent of our own, which replaces deepagents' default of that name
  (deepagents adds its default only when no subagent has the name): the run's typed tools
  except ``assemble`` and ``build``, the file tools, the skills and a short prompt for side
  tasks. Both subagents get the main agent's file permissions.

``make_graph(config)`` is the factory ``langgraph dev`` calls: it reads the model from the
config's ``configurable`` (``model``, ``subagent_model``) or the environment (``config.py``)
when called, never at import.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

from deepagents import FilesystemPermission, SubAgent, create_deep_agent
from deepagents.backends import CompositeBackend, FilesystemBackend
from langchain_core.tools import BaseTool

from benchmark.scenario_kit import tools as kit

from . import prompts
from .config import Settings, models
from .tools import WORK_MOUNT, make_tools

REPO = kit.REPO
SKILLS = "/benchmark/skills/"
ARTIFACTS = WORK_MOUNT + ".spec_agent/"  # offloaded tool results and conversation history
CELL_TUNER = "cell-tuner"
CELL_TUNER_TOOLS = ("measure", "sample", "derive")
GENERAL_PURPOSE = "general-purpose"  # the name deepagents' default subagent has
WRITING_TOOLS = ("assemble", "build")  # the typed tools that write outside the workspace
# Never read, at any depth: .git and .venv folders and every name that starts with .env (.env,
# .env.local, .envrc, an .env.d folder), the names the typed tools refuse (tools._hidden).
UNREADABLE = (
    "/**/.git",
    "/**/.git/**",
    "/**/.venv",
    "/**/.venv/**",
    "/**/.env*",
    "/**/.env*/**",
)


def permissions() -> list[FilesystemPermission]:
    """File-tool rules, first match wins: write under /benchmark/work/, nowhere else; never
    read git internals, a virtual environment or a name that starts with .env (UNREADABLE),
    as the typed tools refuse them."""
    return [
        FilesystemPermission(operations=["write"], paths=[WORK_MOUNT + "**"], mode="allow"),
        FilesystemPermission(operations=["write"], paths=["/**"], mode="deny"),
        FilesystemPermission(operations=["read"], paths=list(UNREADABLE), mode="deny"),
    ]


def make_backend(repo_root: Path, work_dir: Path) -> CompositeBackend:
    """The repository at ``/`` and the workspace at ``/benchmark/work/``."""
    repo = FilesystemBackend(root_dir=repo_root, virtual_mode=True)
    routes = {}
    if work_dir.resolve() != (repo_root / WORK_MOUNT.strip("/")).resolve():
        routes[WORK_MOUNT] = FilesystemBackend(root_dir=work_dir, virtual_mode=True)
    return CompositeBackend(default=repo, routes=routes, artifacts_root=ARTIFACTS)


def cell_tuner(tools: Iterable[BaseTool], model: Any = None) -> SubAgent:
    """The cell-tuner subagent: measure, sample and derive plus the file tools and skills."""
    spec: SubAgent = {
        "name": CELL_TUNER,
        "description": prompts.CELL_TUNER_DESCRIPTION,
        "system_prompt": prompts.CELL_TUNER_PROMPT,
        "tools": [t for t in tools if t.name in CELL_TUNER_TOOLS],
        "skills": [SKILLS],
        "permissions": permissions(),
    }
    if model is not None:
        spec["model"] = model
    return spec


def general_purpose(tools: Iterable[BaseTool]) -> SubAgent:
    """Our ``general-purpose`` subagent, in place of deepagents' default (which would get every
    tool of the main agent and a generic prompt): the given typed tools except the two that
    write outside the workspace, the file tools, the skills and the main agent's model."""
    return {
        "name": GENERAL_PURPOSE,
        "description": prompts.GENERAL_PURPOSE_DESCRIPTION,
        "system_prompt": prompts.GENERAL_PURPOSE_PROMPT,
        "tools": [t for t in tools if t.name not in WRITING_TOOLS],
        "skills": [SKILLS],
        "permissions": permissions(),
    }


def build_agent(
    model: Any,
    repo_root: str | Path | None = None,
    work_dir: str | Path | None = None,
    checkpointer: Any = None,
    *,
    subagent_model: Any = None,
    tools: Iterable[str] | None = None,
    name: str = "spec-agent",
):
    """The compiled deep agent.

    Args:
        model: a ``BaseChatModel`` or a ``"provider:model"`` string (``config.chat_model``
            builds one from the environment).
        repo_root: what the file tools show at ``/`` (default: this repository).
        work_dir: the scenario_kit workspace (default ``SCENARIO_KIT_WORK`` or
            ``benchmark/work``); created if missing.
        checkpointer: a LangGraph checkpointer, for threads that outlive one call.
        subagent_model: the cell-tuner's model (default: ``model``).
        tools: the typed tools to expose, by name (default all nine; leave out ``assemble``
            and ``build`` for a run that writes nothing outside the workspace).
        name: the graph's name.
    """
    repo = Path(repo_root or REPO).resolve()
    work = Path(work_dir or kit.workspace()).resolve()
    work.mkdir(parents=True, exist_ok=True)
    typed = make_tools(work, repo, tools)
    return create_deep_agent(
        model=model,
        tools=typed,
        system_prompt=prompts.SYSTEM_PROMPT,
        subagents=[cell_tuner(typed, subagent_model), general_purpose(typed)],
        skills=[SKILLS],
        permissions=permissions(),
        backend=make_backend(repo, work),
        checkpointer=checkpointer,
        name=name,
    )


def make_graph(config: dict | None = None):
    """The graph for ``langgraph dev`` (``langgraph.json``). The model comes from the config's
    ``configurable`` (``model``, ``subagent_model``) or the environment, read when called."""
    configurable = (config or {}).get("configurable") or {}
    settings = Settings.from_env(
        model=configurable.get("model"), subagent_model=configurable.get("subagent_model")
    )
    main, sub = models(settings)
    return build_agent(main, subagent_model=sub)
