"""Build the harness from `Settings`: the one place that resolves every plug-in.

    deps = build_deps(Settings.from_env())
    response = Analyst(deps).run(plan)

The CLI, the LangGraph Studio graph and the tests all go through here, so a
component configured in the environment is the one every entry point uses.
"""

from .agent import AgentPolicy, LLMPolicy, ScriptedPolicy
from .config import Settings
from .engines import Engines, stub_engines
from .harness import Deps
from .logs import JsonlLog, LogSink, MemoryLog
from .plugins import PluginError, is_import_string, load_factory
from .weaknesses import WeaknessLibrary, interim_weaknesses, stub_weaknesses


def build_policy(settings: Settings) -> AgentPolicy:
    if settings.policy == "scripted":
        return ScriptedPolicy()
    if settings.policy == "llm":
        return LLMPolicy(settings=settings)
    raise PluginError(f"unknown ANALYST_AGENT_POLICY {settings.policy!r}: use scripted or llm")


def _plugin(name: str, choice: str, built_in: dict, expected: type, settings: Settings):
    """The component ``choice`` names: one of the ``built_in`` factories by name, or a
    ``package.module:factory`` import string."""
    if choice in built_in:
        component = built_in[choice](settings)
    elif is_import_string(choice):
        component = load_factory(choice)(settings)
    else:
        names = ", ".join(built_in)
        raise PluginError(
            f"unknown {name} {choice!r}: use {names} or a 'package.module:factory' import string"
        )
    if not isinstance(component, expected):
        raise PluginError(
            f"{name} factory {choice!r} returned {type(component).__name__}, "
            f"not {expected.__name__}"
        )
    return component


def _owl_engines(settings: Settings) -> Engines:
    from .engines.owl import owl_engines

    return owl_engines(settings)


def build_engines(settings: Settings) -> Engines:
    """The optimizer and the simulator ANALYST_AGENT_ENGINES selects: ``stub``, ``owl``
    (needs ``uv sync --group owl``), or a ``package.module:factory``."""
    built_in = {"stub": stub_engines, "owl": _owl_engines}
    return _plugin("ANALYST_AGENT_ENGINES", settings.engines, built_in, Engines, settings)


def build_weaknesses(settings: Settings) -> WeaknessLibrary:
    """The weakness library ANALYST_AGENT_WEAKNESSES selects: ``stub`` (three stand-in
    rules), ``interim`` (the interim rules of MVP1 step 4, for Owl), or a
    ``package.module:factory``."""
    built_in = {"stub": stub_weaknesses, "interim": interim_weaknesses}
    return _plugin(
        "ANALYST_AGENT_WEAKNESSES", settings.weaknesses, built_in, WeaknessLibrary, settings
    )


def build_log(settings: Settings) -> LogSink:
    if settings.log == "memory":
        return MemoryLog()
    if settings.log == "jsonl":
        return JsonlLog(settings.log_path)
    if is_import_string(settings.log):
        return load_factory(settings.log)(settings)
    raise PluginError(f"unknown ANALYST_AGENT_LOG {settings.log!r}: use memory, jsonl or a factory")


def build_deps(
    settings: Settings | None = None,
    *,
    engines: Engines | None = None,
    weaknesses: WeaknessLibrary | None = None,
    policy: AgentPolicy | None = None,
    log: LogSink | None = None,
) -> Deps:
    """Everything the harness needs. Anything passed in overrides the settings."""
    settings = settings or Settings.from_env()
    return Deps(
        engines=engines or build_engines(settings),
        weaknesses=weaknesses or build_weaknesses(settings),
        policy=policy or build_policy(settings),
        log=log or build_log(settings),
        market_set=settings.market_set,
        serving=settings.serving_label,
    )
