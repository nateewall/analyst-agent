"""Checks for the spec agent with a scripted fake chat model (no network, no key): the real
graph runs the typed tools (JSON out) and one autotune call for a cell, loads both skills into
the system prompt, refuses writes outside /benchmark/work/, and runs our general-purpose
subagent (no autotune) through the task tool; the prompts against the skill, the typed tools'
path rules, the tool wrappers, the model configuration and the CLI. Run with:

    uv run --group spec-agent python -m pytest benchmark/spec_agent -q
"""

from __future__ import annotations

import asyncio
import importlib
import inspect
import json
import re

import pytest

pytest.importorskip("deepagents")

import yaml  # noqa: E402
from deepagents.middleware.subagents import (  # noqa: E402
    DEFAULT_GENERAL_PURPOSE_DESCRIPTION,
    GENERAL_PURPOSE_SUBAGENT,
)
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
    descriptions: dict = Field(default_factory=dict)  # tool name -> its last bound description

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        self.tool_sets.append([t.name if isinstance(t, BaseTool) else t.get("name") for t in tools])
        self.descriptions.update({t.name: t.description for t in tools if isinstance(t, BaseTool)})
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


def draft_definition(code: str) -> str:
    """A definition the agent could draft: TB under another code and id."""
    data = yaml.safe_load((D.SCENARIO_DIR / "LB.yaml").read_text())
    data.pop("catalog")
    data.update(code=code, id="queued_draft", title="Queued draft", cell_options={})
    data.update(personas=["working_single"], cells=["WS"])
    return yaml.safe_dump(data, sort_keys=False)


def test_the_graph_runs_tools_skills_permissions_and_autotune(tmp_path):
    work = tmp_path / "work"
    call = Calls()
    draft = draft_definition("QQ")
    marker = (
        "<!-- NOT BUILT TB WS: stop rule 1: 1 round without a pass (the limit is 1); last "
        "report TB/reports/WS_P1.json -->"
    )
    model = ScriptedModel(
        script=[
            call("lint_definition", code_or_path="TB"),
            call("plan", code="TB"),
            call("read_file", file_path="/benchmark/skills/scenario-spec-builder/SKILL.md"),
            # one autotune call tunes the cell (short here: one slot, one round, 20 draws)
            call("autotune", code="TB", cell="WS", slots=["P1"], max_rounds=1, draws=20),
            call("measure", path="/benchmark/work/TB/WS_P1.yaml", draws=20),
            call(
                "edit_file",
                file_path="/benchmark/work/TB/notes.md",
                old_string="<!-- BLOCK TB WS -->",
                new_string=marker,
            ),
            call("write_file", file_path="/benchmark/scenarios/ZZ.yaml", content="code: ZZ\n"),
            call("read_file", file_path="/.git/HEAD"),
            call("measure", path="TB/WS_P1.yaml", draws="many"),
            # the main agent again: a drafted definition, linted where it was written
            call("write_file", file_path="/benchmark/work/QQ/definition.yaml", content=draft),
            call("lint_definition", code_or_path="/benchmark/work/QQ/definition.yaml"),
            call("task", subagent_type="general-purpose", description="Lint TB; report it."),
            # the general-purpose subagent's turns
            call("lint_definition", code_or_path="TB"),
            call("write_file", file_path="/benchmark/scenarios/QQ.yaml", content=draft),
            AIMessage(content="TB lints clean."),
            # the main agent again
            AIMessage(content="Report: TB WS P1 not built."),
        ]
    )
    graph = agent.build_agent(model, work_dir=work)
    state = graph.invoke({"messages": [{"role": "user", "content": "Scenario TB, cell WS."}]})
    assert model.script == []
    results = tool_results(state["messages"])

    # The typed tools ran and returned JSON.
    lint = json.loads(results["lint_definition"][0])
    assert lint["ok"] and lint["code"] == "TB" and list(lint)[-1] == "next"
    # A draft lints in the workspace, and the next step is to stop for the owner.
    drafted = json.loads(results["lint_definition"][1])
    assert drafted["ok"] and drafted["code"] == "QQ"
    assert drafted["definition"] == "/benchmark/work/QQ/definition.yaml"
    assert drafted["next"].startswith("stop and report") and "QQ.yaml" in drafted["next"]
    assert (work / "QQ" / "definition.yaml").read_text() == draft
    plan = json.loads(results["plan"][0])
    assert plan["ok"] and plan["written"] == ["TB/WS_P1.yaml", "TB/notes.md"]
    assert plan["workspace"] == "/benchmark/work"  # the folder the file tools use
    assert plan["next"].startswith("autotune TB WS (SKILL step 5, one call per cell)")

    # autotune: step 6, one round, then stop rule 1; its rows, its log and the file's lines.
    tuned = json.loads(results["autotune"][0])
    assert list(tuned)[0] == "ok" and list(tuned)[-1] == "next" and tuned["ok"] is False
    (row,) = tuned["rows"]
    assert (row["cell"], row["slot"], row["status"], row["rounds"]) == ("WS", "P1", "not_built", 1)
    assert row["reason"].startswith("stop rule 1: 1 round without a pass (the limit is 1); ")
    assert (
        row["report"] == "TB/reports/WS_P1.json" and tuned["log"] == "TB/reports/WS_autotune.json"
    )
    assert tuned["next"].startswith("report WS P1's reason to the owner and mark TB WS NOT BUILT")
    text = (work / "TB" / "WS_P1.yaml").read_text().replace("\n#   ", " ")  # wrapped lines joined
    assert "\n# Round 1 (P1): fire_rate " in text and f"\n# NOT BUILT: {row['reason']}\n" in text
    assert json.loads((work / tuned["log"]).read_text())["rows"] == tuned["rows"]
    measured = json.loads(results["measure"][0])
    assert measured["status"] in ("pass", "fail") and measured["slot"] == "P1"
    assert measured["saved"] == "TB/reports/WS_P1.json"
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

    # Writes: allowed under /benchmark/work/ (the notes.md marker), refused elsewhere; .git is
    # unreadable.
    assert "Successfully replaced" in results["edit_file"][0]
    assert marker in (work / "TB" / "notes.md").read_text()
    assert "permission denied for write on /benchmark/scenarios/ZZ.yaml" in results["write_file"][0]
    assert "Updated file /benchmark/work/QQ/definition.yaml" in results["write_file"][1]
    assert not (agent.REPO / "benchmark" / "scenarios" / "ZZ.yaml").exists()
    assert "permission denied for read" in results["read_file"][1]

    # Our general-purpose subagent replaced deepagents' default: its prompt, no task tool, the
    # typed tools except autotune, assemble and build, and the same write rule.
    gp = [i for i, c in enumerate(model.calls) if text_of(c[0]).startswith("You do one")]
    assert len(gp) == 3 and len(model.tool_sets) == len(model.calls)
    prompt = text_of(model.calls[gp[0]][0])
    assert prompt.startswith(prompts.GENERAL_PURPOSE_PROMPT.splitlines()[0])
    assert "/benchmark/skills/scenario-spec-builder/SKILL.md" in prompt
    assert set(model.tool_sets[gp[0]]) == FILE_TOOLS | set(kit.TOOLS) - set(agent.MAIN_ONLY)
    assert "autotune" not in model.tool_sets[gp[0]]
    gp_results = tool_results(model.calls[gp[-1]])  # its conversation, as its last call saw it
    assert json.loads(gp_results["lint_definition"][0])["ok"]
    assert (
        "permission denied for write on /benchmark/scenarios/QQ.yaml" in gp_results["write_file"][0]
    )
    assert not (agent.REPO / "benchmark" / "scenarios" / "QQ.yaml").exists()
    assert results["task"][0] == "TB lints clean."
    listing = model.descriptions["task"]  # the task tool lists our one subagent, no default one
    assert f"- {agent.GENERAL_PURPOSE}: {prompts.GENERAL_PURPOSE_DESCRIPTION}" in listing
    assert "cell-tuner" not in listing and DEFAULT_GENERAL_PURPOSE_DESCRIPTION not in listing

    # The main agent: the ten typed tools (autotune among them), the file tools and task; no
    # shell.
    assert set(model.tool_sets[0]) == FILE_TOOLS | {"task"} | set(kit.TOOLS)
    assert "autotune" in kit.TOOLS and len(kit.TOOLS) == 10
    assert all("execute" not in names for names in model.tool_sets)
    assert text_of(state["messages"][-1]) == "Report: TB WS P1 not built."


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


def test_subagents_have_restricted_tools_and_replace_the_default(tmp_path):
    # deepagents adds its own general-purpose subagent unless one of that name is passed.
    assert agent.GENERAL_PURPOSE == GENERAL_PURPOSE_SUBAGENT["name"]
    typed = agent_tools.make_tools(tmp_path / "w")
    gp = agent.general_purpose(typed)
    assert gp["name"] == agent.GENERAL_PURPOSE
    assert gp["system_prompt"] == prompts.GENERAL_PURPOSE_PROMPT
    names = [n for n in kit.TOOLS if n not in agent.MAIN_ONLY]
    assert [t.name for t in gp["tools"]] == names and "autotune" not in names
    assert gp["tools"][0] is typed[0]  # the same path-checked wrappers, bound to the workspace
    assert gp["permissions"] == agent.permissions() and gp["skills"] == [agent.SKILLS]
    assert "model" not in gp  # no model given: it runs on the main agent's model
    assert agent.general_purpose(typed, model="m")["model"] == "m"
    assert not hasattr(agent, "cell_tuner") and not hasattr(prompts, "CELL_TUNER_PROMPT")
    # a tune-only run: no writing tool reaches the subagent
    tune_only = agent_tools.make_tools(
        tmp_path / "w", names=[n for n in kit.TOOLS if n not in agent.WRITING_TOOLS]
    )
    assert [t.name for t in agent.general_purpose(tune_only)["tools"]] == names


def test_prompts_match_the_skill():
    skill = (kit.REPO / "benchmark/skills/scenario-spec-builder/SKILL.md").read_text()
    # A cell is one autotune call: the skill's step 5, in its section B.
    section = skill.split("**B. ")[1].split("**C. ")[0]
    assert re.search(rf"^{prompts.TUNE_STEP}\. `autotune CODE CELL`", section, re.M)
    main = " ".join(prompts.SYSTEM_PROMPT.split())
    assert f"Tune each cell with one autotune call (skill step {prompts.TUNE_STEP})" in main
    assert "cell-tuner" not in skill and "cell-tuner" not in main
    # The rows autotune returns are the ones the skill reads; a hand repair is the skill's.
    for status in ("pass", "not_built", "not_reached"):
        assert f"`{status}`" in skill and f'"{status}"' in main or status == "pass"
    assert '"Hand repair"' in skill and 'references/tuning.md, "Hand repair"' in main
    assert 'reason starts with "hand repair"' in main and "`hand repair`" in skill
    # The main agent writes the marker the skill's stop rules describe, and drafts definitions
    # where it can write.
    marker = "<!-- NOT BUILT <CODE> <CELL>: <reason>; last report"
    assert marker in skill and marker in prompts.SYSTEM_PROMPT
    assert "<!-- BLOCK <CODE> <CELL> -->" in prompts.SYSTEM_PROMPT
    assert "write it to /benchmark/work/<CODE>/definition.yaml, run lint_definition" in main
    assert "Then stop and report" in main and "benchmark/scenarios/<CODE>.yaml" in main
    # Trial findings: a cell the templates cannot reach is not tuned, and reach warnings and
    # claim overlaps in a draft are questions for the owner.
    assert 'A cell that plan lists under "out_of_reach" is not tuned' in main
    assert "stop rule 3" in skill and "out_of_reach" in skill
    assert "questions for the owner" in main and '"Drafting a new definition", step 6' in main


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


def refusal(tool, **args) -> dict:
    """A tool's result for a refused path: ``ok`` false, an error and a next step."""
    out = json.loads(tool.invoke(args))
    assert list(out) == ["ok", "error", "next"] and out["ok"] is False, out
    return out


def test_tool_paths_map_to_the_workspace_and_the_definitions(tmp_path):
    work, repo = tmp_path / "work", kit.REPO
    (work / "TB").mkdir(parents=True)
    (work / "TB" / "WS_P1.yaml").write_text("x: 1\n")
    (work / "QQ").mkdir()
    (work / "QQ" / "definition.yaml").write_text(draft_definition("QQ"))
    paths = agent_tools.Paths(work=work, repo=repo)
    cand, defn = agent_tools.CANDIDATE, agent_tools.DEFINITION
    p1 = str(work / "TB" / "WS_P1.yaml")
    for given in ("/benchmark/work/TB/WS_P1.yaml", "benchmark/work/TB/WS_P1.yaml", "TB/WS_P1.yaml"):
        assert paths.to_kit(given, cand) == p1
    assert paths.to_kit(p1, cand) == p1  # a host path in the workspace, as a result printed it
    assert paths.to_kit("LB", defn) == "LB"  # a code is the kit's to look up
    lb = str(repo / "benchmark/scenarios/LB.yaml")
    assert paths.to_kit("/benchmark/scenarios/LB.yaml", defn) == lb
    assert paths.to_kit("benchmark/scenarios/LB.yaml", defn) == lb
    ex = "/benchmark/skills/scenario-spec-builder/examples/EX.yaml"
    assert paths.to_kit(ex, defn) == str(repo / ex.lstrip("/"))
    draft = str(work / "QQ" / "definition.yaml")
    assert paths.to_kit("/benchmark/work/QQ/definition.yaml", defn) == draft
    assert paths.to_kit("QQ/definition.yaml", defn) == draft
    # a link inside the workspace to a committed definition stays readable
    (work / "QQ" / "lb.yaml").symlink_to(repo / "benchmark/scenarios/LB.yaml")
    assert paths.to_kit("QQ/lb.yaml", defn) == str(work / "QQ" / "lb.yaml")

    tools = {t.name: t for t in agent_tools.make_tools(work)}
    linted = json.loads(tools["lint_definition"].invoke({"code_or_path": "QQ/definition.yaml"}))
    assert linted["ok"] and linted["definition"] == "/benchmark/work/QQ/definition.yaml"
    # the kit's own next, kept: work is bound, so the kit sees the workspace file as a draft and
    # names the configured definitions folder (here outside the repository) as the owner's target
    target = (kit.scenarios_dir() / "QQ.yaml").resolve()
    assert linted["next"] == (
        "stop and report (SKILL step 1): the draft lints clean; the owner copies it to "
        f"{target}, and plan QQ works only after that"
    )
    assert str(work) not in linted["next"]
    committed = json.loads(tools["lint_definition"].invoke({"code_or_path": "TB"}))
    assert committed["next"].startswith("plan TB")  # only a workspace draft stops the run
    bad = json.loads(tools["sample"].invoke({"path": "TB/WS_P1.yaml", "n": "lots"}))
    assert not bad["ok"] and bad["error"].startswith("bad arguments for sample: n:")
    # work is bound to the agent's workspace, whatever the model passes
    planned = json.loads(tools["plan"].invoke({"code": "TB", "work": str(tmp_path / "other")}))
    assert planned["ok"] and (work / "TB" / "notes.md").exists()
    assert not (tmp_path / "other").exists()


def test_tool_paths_outside_their_folders_are_refused(tmp_path):
    work, repo = tmp_path / "work", kit.REPO
    (work / "TB").mkdir(parents=True)
    (work / "TB" / "WS_P1.yaml").write_text("x: 1\n")
    secret = tmp_path / "secret.yaml"
    secret.write_text("api_key: [\n  sk-not-for-the-model\n")
    (work / "TB" / "WS_P2.yaml").symlink_to(secret)  # a link out of the workspace
    (work / "TB" / "def.yaml").symlink_to(secret)
    (work / ".env").write_text("TOKEN=sk-not-for-the-model\n")
    tools = {t.name: t for t in agent_tools.make_tools(work)}
    measure, lint = tools["measure"], tools["lint_definition"]
    cand, defn = agent_tools.NEXT[agent_tools.CANDIDATE], agent_tools.NEXT[agent_tools.DEFINITION]

    out = refusal(measure, path="/benchmark/work/../x.yaml")
    assert out["error"] == "/benchmark/work/../x.yaml: '..' is not allowed in a path"
    assert out["next"] == cand
    hidden = ("/.git/config", ".git/HEAD", "/.venv/pyvenv.cfg", "/.env", "/.env.example", "/.envrc")
    for given in hidden:
        out = refusal(measure, path=given)
        assert out["error"] == f"{given}: .git, .venv and .env files are not readable"
        assert refusal(lint, code_or_path=given)["next"] == defn
    assert refusal(measure, path="/benchmark/work/.env")["error"].endswith("not readable")
    out = refusal(measure, path="/etc/passwd")
    assert out == {
        "ok": False,
        "error": "/etc/passwd is outside /benchmark/work/: nothing was read",
        "next": cand,
    }
    for given in ("README.md", "/benchmark/ranges/manifest.csv", "/etc/passwd"):
        out = refusal(lint, code_or_path=given)
        assert out["error"] == f"{given} is outside the definition folders: nothing was read"
        assert out["next"] == defn
    out = refusal(measure, path="/benchmark/scenarios/LB.yaml")  # a definition is no candidate
    assert out["error"].endswith("is outside /benchmark/work/: nothing was read")
    # links that lead out of the workspace
    out = refusal(measure, path="TB/WS_P2.yaml")
    assert (
        out["error"]
        == "TB/WS_P2.yaml is a link to a file outside /benchmark/work/: nothing was read"
    )
    out = refusal(lint, code_or_path="/benchmark/work/TB/def.yaml")
    assert "a link to a file outside the definition folders" in out["error"]
    # a built spec: the next step names the workspace candidate it comes from
    spec = "benchmark/ranges/specs/LB-{}-WS_record_params.yaml"
    assert refusal(measure, path=spec.format(2))["next"].startswith("measure LB/WS_P2.yaml")
    assert refusal(measure, path="/" + spec.format(8))["next"] == (
        "measure LB/WS_P1.yaml: build makes the P8 spec from P1"
    )
    # a candidate the workspace does not hold
    out = refusal(measure, path="TB/WS_P3.yaml")
    assert out == {
        "ok": False,
        "error": "no candidate file /benchmark/work/TB/WS_P3.yaml",
        "next": "derive TB WS P3, then measure TB/WS_P3.yaml",
    }
    out = refusal(measure, path="TB/PS_P1.yaml")
    assert out["next"] == "pass a candidate that exists: TB/WS_P1.yaml"  # not the link
    assert refusal(measure, path="ZZ/WS_P1.yaml")["next"].startswith("run plan or unpack")
    assert refusal(measure, path=" ")["error"] == "no path given for the candidate"
    # nothing of a refused file reaches a result
    for given in ("TB/WS_P2.yaml", "/benchmark/work/.env", str(secret)):
        for name in ("measure", "sample"):
            assert "sk-not-for-the-model" not in tools[name].invoke({"path": given})
        assert "sk-not-for-the-model" not in lint.invoke({"code_or_path": given})
    with pytest.raises(agent_tools.Refused, match="not readable"):
        agent_tools.Paths(work=work, repo=repo).to_kit("/.git/config")


def test_file_tools_deny_the_names_the_typed_tools_refuse():
    """Review gap 10: the file tools' read rules and the typed tools' refusal agree on .git,
    .venv and every name that starts with .env, at any depth (/.envrc included)."""
    from pathlib import PurePosixPath

    from deepagents.middleware.filesystem import _check_fs_permission

    rules = agent.permissions()
    denied = (
        "/.envrc",
        "/.env",
        "/.env.local",
        "/.env.d/secret",
        "/benchmark/work/.envrc",
        "/.git",
        "/.git/HEAD",
        "/benchmark/work/TB/.git/config",
        "/.venv/pyvenv.cfg",
    )
    for path in denied:
        assert _check_fs_permission(rules, "read", path) == "deny", path
        assert agent_tools._hidden(PurePosixPath(path).parts), path
    readable = ("/benchmark/scenarios/LB.yaml", "/.gitignore", "/.github/x.yml", "/README.md")
    for path in readable:
        assert _check_fs_permission(rules, "read", path) == "allow", path
        assert not agent_tools._hidden(PurePosixPath(path).parts), path


def test_parse_errors_hide_the_text_of_files_outside_the_workspace(tmp_path):
    work = tmp_path / "work"
    (work / "TB").mkdir(parents=True)
    (work / "TB" / "WS_P1.yaml").write_text("helpers:\n\tworkspace-text\n")
    folder = tmp_path / "scenarios"
    folder.mkdir()
    (folder / "XX.yaml").write_text("code: XX\nsecret: [\n  sk-not-for-the-model\n")
    tools = {t.name: t for t in agent_tools.make_tools(work, scenarios=str(folder))}
    for text in (
        tools["lint_definition"].invoke({"code_or_path": "XX"}),
        tools["plan"].invoke({"code": "XX"}),  # every tool loads the definitions folder
    ):
        assert "sk-not-for-the-model" not in text and "secret" not in text
        assert "XX.yaml: cannot read (not valid YAML at line 4, column 1; text not shown)" in text
    # the agent's own candidate keeps the parser's excerpt, to fix it
    own = json.loads(tools["measure"].invoke({"path": "TB/WS_P1.yaml"}))
    assert own["error"].startswith("/benchmark/work/TB/WS_P1.yaml: cannot read the candidate")
    assert "workspace-text" in own["error"]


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
    assert s.model == "prov:x" and s.for_role(config.SUBAGENT).model == "prov:small"
    assert s.for_role(config.SUBAGENT).role == config.SUBAGENT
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
