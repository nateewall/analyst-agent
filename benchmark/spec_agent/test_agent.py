"""Checks for the spec agent with a scripted fake chat model (no network, no key): the real
graph runs the typed tools (JSON out), loads both skills into the system prompt, refuses
writes outside /benchmark/work/, and runs the cell-tuner subagent through the task tool; the
tool wrappers, the model configuration and the CLI. Run with:

    uv run --group spec-agent python -m pytest benchmark/spec_agent -q
"""

from __future__ import annotations

import asyncio
import importlib
import inspect
import json

import pytest

pytest.importorskip("deepagents")

import yaml  # noqa: E402
from langchain_core.language_models import BaseChatModel  # noqa: E402
from langchain_core.messages import AIMessage, SystemMessage, ToolMessage  # noqa: E402
from langchain_core.outputs import ChatGeneration, ChatResult  # noqa: E402
from langchain_core.tools import BaseTool  # noqa: E402
from pydantic import Field  # noqa: E402

from benchmark.scenario_kit import definition as D  # noqa: E402
from benchmark.scenario_kit import tools as kit  # noqa: E402
from benchmark.spec_agent import __main__ as cli  # noqa: E402
from benchmark.spec_agent import agent, config, prompts  # noqa: E402
from benchmark.spec_agent import tools as agent_tools  # noqa: E402

FILE_TOOLS = {"ls", "read_file", "write_file", "edit_file", "delete", "glob", "grep"}
FACTORY = f"{__name__}:scripted_factory"
# Scripts the factory hands out, one per model it builds (a CLI run builds one).
FACTORY_SCRIPTS: list[list] = []


class ScriptedModel(BaseChatModel):
    """Replays a fixed list of AIMessages (an exception in the list is raised); records what
    each call was sent and which tools were bound. ``bind_tools`` returns the model itself."""

    script: list = Field(default_factory=list)
    calls: list = Field(default_factory=list)  # the messages of each call
    tool_sets: list = Field(default_factory=list)  # tool names per bind_tools call

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        self.tool_sets.append([t.name if isinstance(t, BaseTool) else t.get("name") for t in tools])
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.calls.append(list(messages))
        msg = self.script.pop(0) if self.script else AIMessage(content="script ended")
        if isinstance(msg, Exception):
            raise msg
        return ChatResult(generations=[ChatGeneration(message=msg)])


def scripted_factory(settings: config.Settings) -> ScriptedModel:
    return ScriptedModel(script=FACTORY_SCRIPTS.pop(0) if FACTORY_SCRIPTS else [])


def not_a_model(settings):
    return "not a chat model"


def raising_factory(settings):
    raise RuntimeError("gateway down")


class Calls:
    """Tool-call AIMessages with unique ids."""

    def __init__(self):
        self.n = 0

    def __call__(self, name: str, **args) -> AIMessage:
        self.n += 1
        call = {"name": name, "args": args, "id": f"call_{self.n}", "type": "tool_call"}
        return AIMessage(content="", tool_calls=[call])


def text_of(message) -> str:
    return message.text if hasattr(message, "text") else str(message.content)


@pytest.fixture(scope="module")
def scenarios(tmp_path_factory):
    """A definitions folder with one tiny scenario: LB restricted to WS, as code TB."""
    folder = tmp_path_factory.mktemp("scenarios")
    data = yaml.safe_load((D.SCENARIO_DIR / "LB.yaml").read_text())
    data.pop("catalog")
    data.update(code="TB", id="tiny_balance", title="Tiny balance", cell_options={})
    data.update(personas=["working_single"], cells=["WS"])
    data["key_dial"]["helper"] = "_dial_bal"
    (folder / "TB.yaml").write_text(yaml.safe_dump(data, sort_keys=False))
    return folder


@pytest.fixture(autouse=True)
def env(scenarios, tmp_path, monkeypatch):
    for var in config.ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv(kit.SCENARIOS_ENV, str(scenarios))
    monkeypatch.setenv(kit.WORK_ENV, str(tmp_path / "default-work"))
    FACTORY_SCRIPTS.clear()


def tool_results(messages) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for m in messages:
        if isinstance(m, ToolMessage):
            out.setdefault(m.name, []).append(text_of(m))
    return out


# ---------------------------------------------------------------- the graph


def test_the_graph_runs_tools_skills_permissions_and_the_cell_tuner(tmp_path):
    work = tmp_path / "work"
    call = Calls()
    tuner_reply = '{"code": "TB", "cell": "WS", "slots": {"P1": {"status": "not reached"}}}'
    model = ScriptedModel(
        script=[
            call("lint_definition", code_or_path="TB"),
            call("plan", code="TB"),
            call("read_file", file_path="/benchmark/skills/scenario-spec-builder/SKILL.md"),
            call("measure", path="/benchmark/work/TB/WS_P1.yaml", draws=20),
            call(
                "edit_file",
                file_path="/benchmark/work/TB/WS_P1.yaml",
                old_string="# Dials:",
                new_string="# Dials (agent):",
            ),
            call("write_file", file_path="/benchmark/scenarios/ZZ.yaml", content="code: ZZ\n"),
            call("read_file", file_path="/.git/HEAD"),
            call("measure", path="TB/WS_P1.yaml", draws="many"),
            call("task", subagent_type="cell-tuner", description="TB WS: tune P1."),
            # the cell-tuner's turns
            call("sample", path="TB/WS_P1.yaml", n=2),
            call("write_file", file_path="/benchmark/ranges/specs/TB.md", content="x\n"),
            AIMessage(content=tuner_reply),
            # the main agent again
            AIMessage(content="Report: TB WS P1 not reached."),
        ]
    )
    graph = agent.build_agent(model, work_dir=work)
    state = graph.invoke({"messages": [{"role": "user", "content": "Scenario TB, cell WS."}]})
    assert model.script == []
    results = tool_results(state["messages"])

    # The typed tools ran and returned JSON.
    lint = json.loads(results["lint_definition"][0])
    assert lint["ok"] and lint["code"] == "TB" and list(lint)[-1] == "next"
    plan = json.loads(results["plan"][0])
    assert plan["ok"] and plan["written"] == ["TB/WS_P1.yaml", "TB/notes.md"]
    assert plan["workspace"] == "/benchmark/work"  # the folder the file tools use
    measured = json.loads(results["measure"][0])
    assert measured["status"] in ("pass", "fail") and measured["slot"] == "P1"
    assert measured["saved"] == "TB/reports/WS_P1.json"
    assert (work / "TB" / "reports" / "WS_P1.json").exists()
    bad = json.loads(results["measure"][1])
    assert not bad["ok"] and bad["error"].startswith("bad arguments for measure: draws")
    assert "Traceback" not in results["measure"][1]

    # Skills: both listed in the system prompt; SKILL.md read through the file tools.
    system = model.calls[0][0]
    assert isinstance(system, SystemMessage)
    prompt = text_of(system)
    assert prompt.startswith(prompts.SYSTEM_PROMPT.splitlines()[0])
    for skill in ("scenario-spec-builder", "retirement-scenario-synth"):
        assert f"/benchmark/skills/{skill}/SKILL.md" in prompt
    assert "name: scenario-spec-builder" in results["read_file"][0]

    # Writes: allowed under /benchmark/work/, refused elsewhere; .git is unreadable.
    assert "Successfully replaced" in results["edit_file"][0]
    assert "# Dials (agent):" in (work / "TB" / "WS_P1.yaml").read_text()
    assert "permission denied for write on /benchmark/scenarios/ZZ.yaml" in results["write_file"][0]
    assert not (agent.REPO / "benchmark" / "scenarios" / "ZZ.yaml").exists()
    assert "permission denied for read" in results["read_file"][1]

    # The cell-tuner ran through the task tool with its own prompt, tools and the skills.
    tuner_call = next(c for c in model.calls if text_of(c[0]).startswith("You tune"))
    assert text_of(tuner_call[0]).startswith(prompts.CELL_TUNER_PROMPT.splitlines()[0])
    assert "/benchmark/skills/scenario-spec-builder/SKILL.md" in text_of(tuner_call[0])
    assert text_of(tuner_call[1]) == "TB WS: tune P1."
    tuner_tools = {n for names in model.tool_sets for n in names if "plan" not in names}
    assert tuner_tools == FILE_TOOLS | {"measure", "sample", "derive"}
    assert results["task"] == [tuner_reply]
    assert not (agent.REPO / "benchmark" / "ranges" / "specs" / "TB.md").exists()

    # The main agent: the nine typed tools, the file tools and task; no shell.
    assert set(model.tool_sets[0]) == FILE_TOOLS | {"task"} | set(kit.TOOLS)
    assert all("execute" not in names for names in model.tool_sets)
    assert text_of(state["messages"][-1]) == "Report: TB WS P1 not reached."


def test_tune_only_tools_and_workspace_in_the_repository(tmp_path):
    model = ScriptedModel(script=[AIMessage(content="done")])
    names = [n for n in kit.TOOLS if n not in agent.WRITING_TOOLS]
    graph = agent.build_agent(model, work_dir=tmp_path / "w", tools=names)
    graph.invoke({"messages": [{"role": "user", "content": "hi"}]})
    assert not {"assemble", "build"} & set(model.tool_sets[0])
    # The default workspace is served by the repository backend itself (no second route).
    backend = agent.make_backend(agent.REPO, agent.REPO / "benchmark" / "work")
    assert backend.routes == {}
    assert agent.ARTIFACTS.startswith("/benchmark/work/")
    with pytest.raises(ValueError, match="unknown tools"):
        agent.build_agent(model, work_dir=tmp_path / "w", tools=["measure", "shell"])


# ---------------------------------------------------------------- the tool wrappers


def test_tools_mirror_the_kit_signatures_and_docstrings(tmp_path):
    tools = agent_tools.make_tools(tmp_path)
    assert [t.name for t in tools] == list(kit.TOOLS)
    for t in tools:
        fn = kit.TOOLS[t.name]
        params = inspect.signature(fn).parameters
        expected = [p for p in params if p not in agent_tools.HIDDEN]
        fields = t.args_schema.model_fields
        assert list(fields) == expected, t.name
        for name in expected:
            assert fields[name].description, f"{t.name}.{name} has no description"
            default = params[name].default
            if default is not inspect.Parameter.empty:
                assert fields[name].default == default
        summary = inspect.cleandoc(fn.__doc__).splitlines()[0]
        assert t.description.startswith(summary) and "Args:" not in t.description
    desc, args = agent_tools.split_doc(kit.sample.__doc__)
    assert set(args) == {"path", "n", "seed", "work", "scenarios"}
    assert args["work"] == args["scenarios"]  # "work, scenarios: ..." names both


def test_tool_paths_errors_and_bound_workspace(tmp_path):
    work, repo = tmp_path / "work", kit.REPO
    (work / "TB").mkdir(parents=True)
    (work / "TB" / "WS_P1.yaml").write_text("x: 1\n")
    paths = agent_tools.Paths(work=work, repo=repo)
    assert paths.to_kit("/benchmark/work/TB/WS_P1.yaml") == str(work / "TB" / "WS_P1.yaml")
    assert paths.to_kit("benchmark/work/TB/WS_P1.yaml") == str(work / "TB" / "WS_P1.yaml")
    assert paths.to_kit("TB/WS_P1.yaml") == str(work / "TB" / "WS_P1.yaml")
    assert paths.to_kit("LB") == "LB" and paths.to_kit("TB/WS_P2.yaml") == "TB/WS_P2.yaml"
    assert paths.to_kit("/benchmark/scenarios/LB.yaml") == str(repo / "benchmark/scenarios/LB.yaml")
    assert paths.to_kit(str(repo / "README.md")) == str(repo / "README.md")
    with pytest.raises(ValueError, match=r"'\.\.'"):
        paths.to_kit("/benchmark/work/../../etc/passwd")

    tools = {t.name: t for t in agent_tools.make_tools(work)}
    out = json.loads(tools["measure"].invoke({"path": "/benchmark/work/../x.yaml"}))
    assert out == {
        "ok": False,
        "error": "ValueError: /benchmark/work/../x.yaml: '..' is not allowed in a path",
        "next": "check the arguments of measure",
    }
    missing = json.loads(tools["measure"].invoke({"path": "TB/XX_P1.yaml"}))
    assert missing["ok"] is False and "error" in missing
    bad = json.loads(tools["sample"].invoke({"path": "TB/WS_P1.yaml", "n": "lots"}))
    assert not bad["ok"] and bad["error"].startswith("bad arguments for sample: n:")
    # work is bound to the agent's workspace, whatever the model passes
    planned = json.loads(tools["plan"].invoke({"code": "TB", "work": str(tmp_path / "other")}))
    assert planned["ok"] and (work / "TB" / "notes.md").exists()
    assert not (tmp_path / "other").exists()


# ---------------------------------------------------------------- configuration


def test_settings_need_a_model_and_name_the_variables(monkeypatch):
    with pytest.raises(config.ConfigError) as e:
        config.models(config.Settings.from_env())
    assert config.MODEL_ENV in str(e.value) and config.FACTORY_ENV in str(e.value)
    with pytest.raises(config.ConfigError, match="not 'provider:model'"):
        config.chat_model(config.Settings(model="no-provider"))
    with pytest.raises(config.ConfigError, match=config.MAX_TOKENS_ENV):
        config.Settings.from_env({config.MAX_TOKENS_ENV: "lots"})
    with pytest.raises(config.ConfigError, match=config.TEMPERATURE_ENV):
        config.Settings.from_env({config.TEMPERATURE_ENV: "warm"})
    blank = config.Settings.from_env({config.MODEL_ENV: "  ", config.MAX_TOKENS_ENV: ""})
    assert not blank.configured and blank.max_tokens is None
    s = config.Settings.from_env(
        {config.MODEL_ENV: "prov:main", config.SUBAGENT_MODEL_ENV: "prov:small"}, model="prov:x"
    )
    assert s.model == "prov:x" and s.for_role(config.CELL_TUNER).model == "prov:small"
    assert s.for_role(config.CELL_TUNER).role == config.CELL_TUNER
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-value")
    described = config.Settings(model="anthropic:placeholder").describe()
    assert described["ANTHROPIC_API_KEY"] == "set" and "sk-test-value" not in json.dumps(described)


def test_model_factory_is_called_per_role():
    FACTORY_SCRIPTS.extend([[AIMessage(content="a")], [AIMessage(content="b")]])
    main, sub = config.models(config.Settings(factory=FACTORY))
    assert isinstance(main, ScriptedModel) and sub is None
    main, sub = config.models(config.Settings(factory=FACTORY, subagent_model="gw:small"))
    assert isinstance(sub, ScriptedModel) and sub is not main
    for spec, match in (
        (f"{__name__}:not_a_model", "not a BaseChatModel"),
        (f"{__name__}:raising_factory", "raised RuntimeError"),
        (f"{__name__}:missing", "has no 'missing'"),
        ("no_such_package_xyz.mod:f", "cannot import"),
        ("no-colon", "not an import string"),
    ):
        with pytest.raises(config.ConfigError, match=match):
            config.chat_model(config.Settings(factory=spec))


def test_make_graph_reads_the_model_when_called(monkeypatch):
    with pytest.raises(config.ConfigError, match=config.MODEL_ENV):
        agent.make_graph({})
    monkeypatch.setenv(config.FACTORY_ENV, FACTORY)
    graph = agent.make_graph({"configurable": {}})
    assert "model" in graph.get_graph().nodes
    # langgraph.json's entry: the package-level factory, a coroutine the server awaits
    entry = json.loads((kit.REPO / "langgraph.json").read_text())["graphs"]["spec_agent"]
    module, _, name = entry.partition(":")
    factory = getattr(importlib.import_module(module), name)
    assert inspect.iscoroutinefunction(factory)
    assert "model" in asyncio.run(factory({})).get_graph().nodes


# ---------------------------------------------------------------- CLI


def test_cli_tools_and_doctor(monkeypatch, capsys):
    assert cli.main(["tools"]) == 0
    out = capsys.readouterr().out
    for name in kit.TOOLS:
        assert f"\n{name}(" in "\n" + out
    assert "measure(path: str, slot: str | None = None, draws: int = 80)" in out
    assert cli.main(["doctor"]) == 1  # no model configured
    out = capsys.readouterr().out
    assert "no chat model is configured" in out
    assert "scenario-spec-builder (/benchmark/skills/scenario-spec-builder/SKILL.md)" in out
    monkeypatch.setenv(config.FACTORY_ENV, FACTORY)
    assert cli.main(["doctor"]) == 0
    out = capsys.readouterr().out
    assert "ScriptedModel" in out and "builds" in out
    assert "doctor: ok" in out


def test_cli_run_streams_steps_and_continues_a_thread(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv(config.FACTORY_ENV, FACTORY)
    call = Calls()
    FACTORY_SCRIPTS.append([call("lint_definition", code_or_path="TB"), AIMessage("Report one.")])
    work = tmp_path / "w"
    args = ["run", "--scenario", "tb", "--cells", "WS", "--work", str(work), "--thread", "t1"]
    assert cli.main([*args, "--tune-only"]) == 0
    out = capsys.readouterr().out
    assert "thread t1 (new)" in out and "assemble" not in out.split("\n")[2]
    assert '[spec-agent] lint_definition(code_or_path="TB")' in out
    assert '[spec-agent]   lint_definition -> {"ok": true' in out
    assert out.split("=== report ===")[1].strip().startswith("Report one.")
    assert (work / cli.THREADS).exists()
    FACTORY_SCRIPTS.append([AIMessage("Report two.")])
    assert cli.main(args) == 0
    out = capsys.readouterr().out
    assert "thread t1 (resumed)" in out and "Report two." in out
    # a provider error ends the run with a short message, not a traceback
    FACTORY_SCRIPTS.append([RuntimeError("provider said no")])
    assert cli.main([*args[:-1], "t2"]) == 1
    err = capsys.readouterr().err
    assert "error: RuntimeError: provider said no" in err and "--thread t2" in err
    assert "Traceback" not in err


def test_cli_run_rejects_unknown_targets(monkeypatch, capsys):
    monkeypatch.setenv(config.FACTORY_ENV, FACTORY)
    assert cli.main(["run", "--scenario", "QQ", "--cells", "WS"]) == 2
    assert "no definition QQ" in capsys.readouterr().err
    assert cli.main(["run", "--scenario", "TB", "--cells", "PM"]) == 2
    assert "TB has no cell PM" in capsys.readouterr().err
    assert cli.main(["run", "--scenario", "TB", "--cells", "WS", "--slots", "P8"]) == 2
    assert "P5 and P8 come from build" in capsys.readouterr().err
    assert cli.main(["run", "--scenario", "TB", "--cells", "WS", "--slots", "P7"]) == 2
    monkeypatch.delenv(config.FACTORY_ENV)
    assert cli.main(["run", "--scenario", "TB", "--cells", "WS"]) == 2
    assert "no chat model is configured" in capsys.readouterr().err
