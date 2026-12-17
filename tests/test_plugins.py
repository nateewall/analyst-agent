"""Settings and plug-in resolution: every supplied component plugs in from the environment."""

import hashlib
import json

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from analyst_agent import Analyst
from analyst_agent.agent import LLMPolicy, ScriptedPolicy, chat_model
from analyst_agent.bootstrap import build_deps, build_engines, build_log, build_weaknesses
from analyst_agent.cli import main
from analyst_agent.config import DEFAULT_MODEL, Settings
from analyst_agent.engines import Engines, StubEngine
from analyst_agent.fixtures import job_loss_at_58
from analyst_agent.llm_gateway import LLMGatewayChatModel
from analyst_agent.logs import JsonlLog, MemoryLog
from analyst_agent.plugins import PluginError, load_object
from analyst_agent.weaknesses import WeaknessLibrary, stub_weaknesses

# Factories that tests name by import string, as a supplied package would.
CREATED: list[str] = []


def fake_chat_model(settings: Settings):
    CREATED.append(settings.model)
    return FakeListChatModel(responses=["ok"])


class RenamedEngine(StubEngine):
    version = "engine-pkg-1.4"


def supplied_engines(settings: Settings) -> Engines:
    engine = RenamedEngine()
    return Engines(optimizer=engine, simulator=engine)


def supplied_weaknesses(settings: Settings) -> WeaknessLibrary:
    return WeaknessLibrary(version="weakness-lib-0.9", rules=stub_weaknesses().rules)


def not_a_component(settings: Settings):
    return object()


def test_defaults_need_no_key_and_no_network():
    settings = Settings.from_env({})
    assert (settings.policy, settings.engines, settings.weaknesses) == ("scripted", "stub", "stub")
    assert (settings.log, settings.market_set) == ("memory", "loop-v0")
    assert settings.model == DEFAULT_MODEL == "claude-haiku-5-5"
    deps = build_deps(settings)
    assert isinstance(deps.policy, ScriptedPolicy) and isinstance(deps.log, MemoryLog)


def test_settings_read_every_plug_in_point_from_the_environment(tmp_path):
    settings = Settings.from_env(
        {
            "ANALYST_AGENT_POLICY": "llm",
            "ANALYST_AGENT_LLM_PROVIDER": "gateway_pkg.langchain:chat_model",
            "ANALYST_AGENT_ENGINES": "engine_pkg.analyst:engines",
            "ANALYST_AGENT_WEAKNESSES": "weakness_pkg.analyst:library",
            "ANALYST_AGENT_LOG": "jsonl",
            "ANALYST_AGENT_LOG_PATH": str(tmp_path / "log.jsonl"),
            "ANALYST_AGENT_X_REGION": "east",
        }
    )
    assert settings.serving_label == "gateway_pkg.langchain:chat_model"
    assert settings.engines == "engine_pkg.analyst:engines"
    assert settings.weaknesses == "weakness_pkg.analyst:library"
    assert settings.extra == {"ANALYST_AGENT_X_REGION": "east"}
    assert isinstance(build_log(settings), JsonlLog)


def test_the_market_set_is_the_run_set_on_owl_too():
    # Owl's simulator is the replay, fast enough for loop-v0's 1,000 paths.
    assert Settings.from_env({"ANALYST_AGENT_ENGINES": "owl"}).market_set == "loop-v0"
    chosen = {"ANALYST_AGENT_ENGINES": "owl", "ANALYST_AGENT_MARKET_SET": "owl-mc-v0"}
    assert Settings.from_env(chosen).market_set == "owl-mc-v0"


def test_the_path_tax_detail_switch_is_on_unless_turned_off():
    assert Settings.from_env({}).path_tax_detail is True
    assert Settings.from_env({"ANALYST_AGENT_PATH_TAX_DETAIL": ""}).path_tax_detail is True
    for text, value in (("on", True), ("TRUE", True), ("1", True), ("off", False), ("0", False)):
        env = {"ANALYST_AGENT_PATH_TAX_DETAIL": text}
        assert Settings.from_env(env).path_tax_detail is value, text
    with pytest.raises(ValueError, match="ANALYST_AGENT_PATH_TAX_DETAIL"):
        Settings.from_env({"ANALYST_AGENT_PATH_TAX_DETAIL": "maybe"})


def test_blank_variables_mean_the_default():
    settings = Settings.from_env({"ANALYST_AGENT_POLICY": "", "ANALYST_AGENT_MAX_TOKENS": " "})
    assert (settings.policy, settings.max_tokens) == ("scripted", 16_000)


def test_the_interim_library_is_a_built_in_choice():
    settings = Settings.from_env({"ANALYST_AGENT_WEAKNESSES": "interim"})
    assert settings.weaknesses == "interim"
    assert build_weaknesses(settings).version == "interim-0.4"
    assert Analyst(build_deps(settings)).manifest.weaknesses == "interim-0.4"


def test_supplied_engines_and_weaknesses_plug_in_and_go_on_the_manifest():
    settings = Settings(
        engines=f"{__name__}:supplied_engines", weaknesses=f"{__name__}:supplied_weaknesses"
    )
    analyst = Analyst(build_deps(settings))
    manifest = analyst.manifest
    assert manifest.engine == "engine-pkg-1.4+engine-pkg-1.4"
    assert manifest.weaknesses == "weakness-lib-0.9"
    assert analyst.run(job_loss_at_58()).status == "answered"


def test_a_factory_must_return_the_right_component():
    with pytest.raises(PluginError, match="not Engines"):
        build_engines(Settings(engines=f"{__name__}:not_a_component"))
    with pytest.raises(PluginError, match="not WeaknessLibrary"):
        build_weaknesses(Settings(weaknesses=f"{__name__}:not_a_component"))


def test_an_unknown_choice_fails_loudly():
    with pytest.raises(PluginError, match="unknown ANALYST_AGENT_ENGINES"):
        build_engines(Settings(engines="package"))
    # The message names the built-in choices of each plug-in point.
    with pytest.raises(PluginError, match="use stub, owl or a 'package.module:factory'"):
        build_engines(Settings(engines="replay"))
    with pytest.raises(PluginError, match="use stub, interim or a 'package.module:factory'"):
        build_weaknesses(Settings(weaknesses="interim-0.1"))
    with pytest.raises(PluginError, match="unknown ANALYST_AGENT_LLM_PROVIDER"):
        chat_model(Settings(llm_provider="openish"))


def test_an_import_string_selects_the_chat_model():
    CREATED.clear()
    deps = build_deps(Settings(policy="llm", llm_provider=f"{__name__}:fake_chat_model", model="m"))
    assert isinstance(deps.policy, LLMPolicy) and CREATED == ["m"]


def test_the_llm_gateway_provider_builds_the_draft_adapter():
    model = chat_model(Settings(llm_provider="llm_gateway", llm_gateway_url="https://gw/chat"))
    assert isinstance(model, LLMGatewayChatModel)
    with pytest.raises(PluginError, match="ANALYST_AGENT_LLM_GATEWAY_URL"):
        chat_model(Settings(llm_provider="llm_gateway"))


def test_a_missing_plug_in_names_what_could_not_be_imported():
    with pytest.raises(PluginError, match="cannot import 'no_such_pkg.engines'"):
        load_object("no_such_pkg.engines:build")
    with pytest.raises(PluginError, match="not an import string"):
        load_object("just_a_name")


def test_an_unknown_market_set_is_rejected():
    with pytest.raises(ValueError, match="unknown market set"):
        Analyst(build_deps(Settings(market_set="nowhere")))


def test_the_serving_label_goes_on_the_manifest():
    assert Analyst(build_deps(Settings(serving="gw-prod"))).manifest.serving == "gw-prod"


# What `analyst-agent contracts` publishes for each supplied component: its contract
# version, and a digest of the shape of what it must read and return (the JSON schema
# without its descriptions). A shape that changes without a new version fails here:
# give the contract a new version and record the new digest.
PUBLISHED = {
    "engines": ("0.6.0", "8e35beedb34f8710"),
    "weaknesses": ("0.5.0", "dda77903a6c5d36e"),
    "llm_gateway": ("draft-1", "ff0755e615597242"),
}


def _shape(schema):
    """The schema without its descriptions (a field named ``description`` stays)."""
    if isinstance(schema, dict):
        return {
            k: _shape(v)
            for k, v in schema.items()
            if not (k == "description" and isinstance(v, str))
        }
    if isinstance(schema, list):
        return [_shape(v) for v in schema]
    return schema


def test_a_published_contract_changes_shape_only_with_its_version(capsys):
    # A supplied weakness library reads PlanSubject, the simulation included: the rows
    # added to SimulateResult in engine contract 0.4.0 also made weakness contract 0.2.0,
    # and the path outcomes and estate of engine contract 0.5.0 made weakness 0.4.0. The
    # optional placement among the cashflow phases made weakness 0.5.0. Engine contract
    # 0.6.0 adds the simulator's optional undo reader, a method and not a shape, so its
    # digest is unchanged.
    assert main(["contracts"]) == 0
    published = json.loads(capsys.readouterr().out)
    for name, expected in PUBLISHED.items():
        body = dict(published[name])
        version = body.pop("contract_version")
        shape = json.dumps(_shape(body), sort_keys=True).encode()
        assert (version, hashlib.sha256(shape).hexdigest()[:16]) == expected, name
