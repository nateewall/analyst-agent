"""Settings and plug-in resolution: every internal component plugs in from the environment."""

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from analyst_agent import Gateway, SkillRequest
from analyst_agent.agent import LLMPolicy, ScriptedPolicy, chat_model
from analyst_agent.bootstrap import build_demo_deps, build_engines, build_log, build_policy
from analyst_agent.config import DEFAULT_MODEL, Settings
from analyst_agent.engines import Engines
from analyst_agent.fixtures import EXPERIENCE_AGENT, WORKSPACE_ID, current_plan, scope_record
from analyst_agent.fixtures import stub_engines as demo_stub_engines
from analyst_agent.llm_gateway import LLMGatewayChatModel
from analyst_agent.logs import JsonlLog, MemoryLog
from analyst_agent.plugins import PluginError, load_object

# Factories that tests name by import string, as an internal package would.
CREATED: list[str] = []


def fake_chat_model(settings: Settings):
    CREATED.append(settings.model)
    return FakeListChatModel(responses=["ok"])


def stub_engines(settings: Settings) -> Engines:
    return demo_stub_engines(current_plan(), scope_record())


def not_engines(settings: Settings):
    return object()


def test_defaults_need_no_key_and_no_network():
    settings = Settings.from_env({})
    assert (settings.policy, settings.engines, settings.log) == ("scripted", "stub", "memory")
    assert settings.model == DEFAULT_MODEL == "claude-haiku-5-5"
    assert settings.tracing is False
    assert isinstance(build_policy(settings), ScriptedPolicy)
    assert isinstance(build_log(settings), MemoryLog)


def test_settings_read_every_plug_in_point_from_the_environment(tmp_path):
    settings = Settings.from_env(
        {
            "ANALYST_AGENT_POLICY": "llm",
            "ANALYST_AGENT_LLM_PROVIDER": "llm_gateway",
            "ANALYST_AGENT_LLM_GATEWAY_URL": "https://llm-gateway.internal/v1/chat",
            "ANALYST_AGENT_MODEL": "claude-sonnet-5-5",
            "ANALYST_AGENT_ENGINES": "package",
            "ANALYST_AGENT_ENGINE_CLIENT": "engines_pkg.client:make",
            "ANALYST_AGENT_LOG": "jsonl",
            "ANALYST_AGENT_LOG_PATH": str(tmp_path / "log.jsonl"),
            "LANGSMITH_TRACING": "true",
            "LANGSMITH_PROJECT": "analyst-agent-prototype",
            "ANALYST_AGENT_X_REGION": "east",
        }
    )
    assert settings.llm_provider == "llm_gateway"
    assert settings.serving_label == "llm_gateway"
    assert settings.engine_client == "engines_pkg.client:make"
    assert settings.tracing and settings.langsmith_project == "analyst-agent-prototype"
    assert settings.extra == {"ANALYST_AGENT_X_REGION": "east"}
    assert isinstance(build_log(settings), JsonlLog)


def test_an_import_string_selects_the_chat_model():
    CREATED.clear()
    settings = Settings(policy="llm", llm_provider=f"{__name__}:fake_chat_model", model="m-1")
    policy = build_policy(settings)
    assert isinstance(policy, LLMPolicy) and CREATED == ["m-1"]


def test_the_llm_gateway_provider_builds_the_gateway_adapter():
    settings = Settings(llm_provider="llm_gateway", llm_gateway_url="https://gw.internal/chat")
    model = chat_model(settings)
    assert isinstance(model, LLMGatewayChatModel)
    assert (model.model, model.effort, model.max_tokens) == ("claude-haiku-5-5", "medium", 16_000)


def test_the_llm_gateway_provider_needs_a_url():
    with pytest.raises(PluginError, match="ANALYST_AGENT_LLM_GATEWAY_URL"):
        chat_model(Settings(llm_provider="llm_gateway"))


def test_an_unknown_provider_fails_loudly():
    with pytest.raises(PluginError, match="unknown ANALYST_AGENT_LLM_PROVIDER"):
        chat_model(Settings(llm_provider="openish"))


def test_an_import_string_selects_the_engines_and_the_manifest_names_them():
    settings = Settings(engines=f"{__name__}:stub_engines")
    deps = build_demo_deps(settings)
    manifest = Gateway(deps).manifest
    assert manifest.engine == "stub-0.1+stub-0.1"
    assert manifest.engine_contract == "0.1.0"
    response = Gateway(deps).handle(
        EXPERIENCE_AGENT, SkillRequest(workspace_id=WORKSPACE_ID, skill="least_sacrifice_change")
    )
    assert response.stop_reason == "target_met"


def test_an_engine_factory_must_return_engines():
    with pytest.raises(PluginError, match="not Engines"):
        build_engines(Settings(engines=f"{__name__}:not_engines"))


def test_the_package_engines_need_a_client_factory():
    with pytest.raises(PluginError, match="ANALYST_AGENT_ENGINE_CLIENT"):
        build_engines(Settings(engines="package"))


def test_a_missing_plug_in_names_what_could_not_be_imported():
    with pytest.raises(PluginError, match="cannot import 'no_such_internal_pkg.engines'"):
        load_object("no_such_internal_pkg.engines:build")
    with pytest.raises(PluginError, match="not an import string"):
        load_object("just_a_name")


def test_the_serving_label_goes_on_the_manifest():
    deps = build_demo_deps(Settings(serving="llm-gateway-prod"))
    assert Gateway(deps).manifest.serving == "llm-gateway-prod"


def test_blank_variables_mean_the_default():
    settings = Settings.from_env({"ANALYST_AGENT_POLICY": "", "ANALYST_AGENT_MAX_TOKENS": " "})
    assert (settings.policy, settings.max_tokens) == ("scripted", 16_000)
