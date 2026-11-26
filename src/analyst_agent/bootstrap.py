"""Build the harness from `Settings`: the one place that resolves every plug-in.

    settings = Settings.from_env()
    deps = build_deps(settings, workspaces=my_store)   # benchmark runner, production
    deps = build_demo_deps(settings)                   # the job-loss example

The CLI, the LangGraph Studio graph and the tests all go through here, so a
component configured in the environment is the one every entry point uses.
"""

from collections.abc import Callable

from .agent import AgentPolicy, LLMPolicy, ScriptedPolicy
from .config import Settings
from .engines import Engines, build_package_engines
from .harness import Deps
from .logs import JsonlLog, LogSink, MemoryLog
from .plugins import PluginError, is_import_string, load_factory
from .workspace import WorkspaceStore


def build_policy(settings: Settings) -> AgentPolicy:
    if settings.policy == "scripted":
        return ScriptedPolicy()
    if settings.policy == "llm":
        return LLMPolicy(settings=settings)
    raise PluginError(f"unknown ANALYST_AGENT_POLICY {settings.policy!r}: use scripted or llm")


def build_engines(settings: Settings, *, stub: Callable[[], Engines] | None = None) -> Engines:
    """The optimizer and the simulator ANALYST_AGENT_ENGINES selects.

    The stub is calibrated to one household, so its builder comes from the caller.
    """
    choice = settings.engines
    if choice == "stub":
        if stub is None:
            raise PluginError("the stub engines need a calibration; use build_demo_deps")
        return stub()
    if choice == "package":
        engines = build_package_engines(settings)
    elif is_import_string(choice):
        engines = load_factory(choice)(settings)
    else:
        raise PluginError(
            f"unknown ANALYST_AGENT_ENGINES {choice!r}: use stub, package or a "
            "'package.module:factory' import string"
        )
    if not isinstance(engines, Engines):
        raise PluginError(f"engine factory {choice!r} returned {type(engines)}, not Engines")
    return engines


def build_log(settings: Settings) -> LogSink:
    if settings.log == "memory":
        return MemoryLog()
    if settings.log == "jsonl":
        return JsonlLog(settings.log_path)
    if is_import_string(settings.log):
        return load_factory(settings.log)(settings)
    raise PluginError(f"unknown ANALYST_AGENT_LOG {settings.log!r}: use memory, jsonl or a factory")


def build_deps(
    settings: Settings,
    *,
    workspaces: WorkspaceStore,
    engines: Engines | None = None,
    policy: AgentPolicy | None = None,
    log: LogSink | None = None,
) -> Deps:
    """Everything the harness needs, over a workspace store the caller supplies."""
    return Deps(
        workspaces=workspaces,
        engines=engines or build_engines(settings),
        policy=policy or build_policy(settings),
        log=log or build_log(settings),
        serving=settings.serving_label,
    )


def build_demo_deps(
    settings: Settings | None = None,
    *,
    policy: AgentPolicy | None = None,
    log: LogSink | None = None,
) -> Deps:
    """The job-loss-at-58 workspace, with every other component from the settings."""
    from .fixtures import job_loss_at_58

    settings = settings or Settings.from_env()
    engines = None if settings.engines == "stub" else build_engines(settings)
    return job_loss_at_58(
        policy=policy or build_policy(settings),
        log=log or build_log(settings),
        engines=engines,
        serving=settings.serving_label,
    )
