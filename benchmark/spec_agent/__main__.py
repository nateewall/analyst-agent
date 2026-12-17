"""CLI for the spec agent. Run from the repository root:

    uv run --group spec-agent python -m benchmark.spec_agent run --scenario LB --cells WS \\
        [--slots P1,P2,P3] [--thread ID] [--work DIR] [--tune-only]
    uv run --group spec-agent python -m benchmark.spec_agent doctor
    uv run --group spec-agent python -m benchmark.spec_agent tools

``run`` streams one line per tool call and result (truncated), then prints the agent's final
report. Threads are checkpointed in ``<work>/.spec_agent/threads.sqlite``: ``--thread ID``
continues an earlier run's conversation. ``doctor`` prints the resolved configuration (never a
key) and checks that the skills load. ``tools`` lists the typed tools.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from benchmark.scenario_kit import definition as scenario_definition
from benchmark.scenario_kit import tools as kit
from benchmark.scenario_kit.engine import ENV_VAR as ENGINE_ENV
from benchmark.scenario_kit.engine import load_engine

from . import prompts
from .config import ConfigError, Settings, models

PROG = "python -m benchmark.spec_agent"
SLOTS = ("P1", "P2", "P3", "P7")  # the slots the agent writes; build makes P5 and P8
REQUIRED_SKILLS = ("scenario-spec-builder", "retirement-scenario-synth")
INSTALL = "deepagents is not installed: run uv sync --group spec-agent"
THREADS = Path(".spec_agent") / "threads.sqlite"


def _cut(text: str, width: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= width else text[: max(width - 3, 0)] + "..."


def _call(name: str, args: dict, width: int) -> str:
    parts = [f"{k}={_cut(json.dumps(v), 60)}" for k, v in (args or {}).items()]
    return _cut(f"{name}({', '.join(parts)})", width)


def _model_label(model: Any) -> str:
    ident = getattr(model, "model", None) or getattr(model, "model_name", None)
    return f"{type(model).__name__}({ident})" if ident else type(model).__name__


def step_lines(ns: tuple, chunk: dict, labels: dict, width: int = 240) -> list[str]:
    """One line per tool call, tool result and text reply in a ``stream_mode="updates"``
    chunk. ``labels`` maps a subgraph namespace to the agent name its messages carry."""
    from langchain_core.messages import AIMessage, ToolMessage

    lines = []
    for update in chunk.values():
        msgs = update.get("messages") if isinstance(update, dict) else None
        if not isinstance(msgs, list):
            continue
        for msg in msgs:
            if isinstance(msg, AIMessage):
                who = labels.setdefault(ns, msg.name or "agent")
                lines += [f"[{who}] {_call(c['name'], c['args'], width)}" for c in msg.tool_calls]
                if msg.text.strip() and not msg.tool_calls:
                    lines.append(f"[{who}] says: {_cut(msg.text, width)}")
            elif isinstance(msg, ToolMessage):
                who = labels.get(ns, "agent")
                lines.append(f"[{who}]   {msg.name} -> {_cut(msg.text, width)}")
    return lines


def _final_text(messages: list) -> str:
    from langchain_core.messages import AIMessage

    for msg in reversed(messages):
        if isinstance(msg, AIMessage) and msg.text.strip():
            return msg.text
    return "(no final message)"


def _fail(message: str, status: int = 2) -> int:
    print(f"error: {message}", file=sys.stderr)
    return status


def _targets(code: str, cells_arg: str, slots_arg: str):
    """(code, cells, slots), checked against the definition; raises ValueError."""
    defs = scenario_definition.load_all(kit.scenarios_dir())
    code = code.strip().upper()
    if code not in defs:
        raise ValueError(f"no definition {code} (defined: {', '.join(defs) or 'none'})")
    defn = defs[code]
    cells = [c.strip().upper() for c in cells_arg.split(",") if c.strip()]
    bad = [c for c in cells if c not in defn.cells]
    if not cells or bad:
        raise ValueError(
            f"{code} has no cell {', '.join(bad) or '(none given)'} "
            f"(cells: {', '.join(defn.cells)})"
        )
    slots = [s.strip().upper() for s in slots_arg.split(",") if s.strip()]
    bad = [s for s in slots if s not in SLOTS]
    if not slots or bad:
        raise ValueError(f"slots must be among {', '.join(SLOTS)} (P5 and P8 come from build)")
    composite_cells = {c.cell for c in defn.composites}
    if "P7" in slots and not composite_cells & set(cells):
        raise ValueError(f"P7: {code} has no composite on {', '.join(cells)}")
    return code, cells, slots


def run(args: argparse.Namespace) -> int:
    try:
        from langchain_core.messages import HumanMessage
        from langgraph.checkpoint.sqlite import SqliteSaver

        from .agent import WRITING_TOOLS, build_agent
    except ImportError:
        return _fail(INSTALL)
    try:
        code, cells, slots = _targets(args.scenario, args.cells, args.slots)
        main_model, sub_model = models(Settings.from_env())
    except (ValueError, ConfigError) as e:
        return _fail(str(e))
    work = Path(args.work or kit.workspace()).resolve()
    names = [n for n in kit.TOOLS if not (args.tune_only and n in WRITING_TOOLS)]
    thread = args.thread or f"{code}-{'-'.join(cells)}-{time.strftime('%Y%m%d-%H%M%S')}"
    db = work / THREADS
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db, check_same_thread=False)
    try:
        graph = build_agent(
            main_model,
            work_dir=work,
            checkpointer=SqliteSaver(conn),
            subagent_model=sub_model,
            tools=names,
        )
        config = {"configurable": {"thread_id": thread}}
        resumed = bool(graph.get_state(config).values.get("messages"))
        text = prompts.task_message(code, cells, slots, args.tune_only)
        if resumed:
            text = "Continue where you stopped.\n" + text
        tuner = _model_label(sub_model) if sub_model is not None else "same as agent"
        print(f"thread {thread} ({'resumed' if resumed else 'new'}); workspace {work}")
        print(f"model {_model_label(main_model)}; cell-tuner {tuner}")
        print(f"tools {', '.join(names)}")
        labels: dict = {}
        try:
            for ns, chunk in graph.stream(
                {"messages": [HumanMessage(text)]},
                config,
                stream_mode="updates",
                subgraphs=True,
            ):
                for line in step_lines(ns, chunk, labels, args.width):
                    print(line, flush=True)
        except KeyboardInterrupt:
            print(f"\ninterrupted; continue with --thread {thread}", file=sys.stderr)
            return 130
        except Exception as e:  # noqa: BLE001 - a model or provider error: say how to resume
            print(f"\nerror: {type(e).__name__}: {_cut(e, 400)}", file=sys.stderr)
            print(f"the thread is saved; continue with --thread {thread}", file=sys.stderr)
            return 1
        report = _final_text(graph.get_state(config).values.get("messages", []))
        print("\n=== report ===")
        print(report)
        print(f"\n(thread {thread}; continue it with --thread {thread})")
        return 0
    finally:
        conn.close()


def _row(label: str, value: Any) -> None:
    print(f"{label:<26}{'(unset)' if value is None else value}")


def doctor(_args: argparse.Namespace) -> int:
    ok = True
    try:
        import deepagents
        from deepagents.middleware.skills import SkillsMiddleware

        from .agent import SKILLS, build_agent, make_backend
    except ImportError:
        return _fail(INSTALL, 1)
    work = kit.workspace().resolve()
    _row("deepagents", deepagents.__version__)
    _row("repository", kit.REPO)
    _row("workspace", f"{work}{'' if work.exists() else ' (created on the first run)'}")
    _row("scenarios", kit.scenarios_dir())
    try:
        engine = load_engine()
        spec = os.environ.get(ENGINE_ENV, "").strip() or "default"
        _row("engine", f"{engine.name} {engine.version} ({ENGINE_ENV}: {spec})")
    except ValueError as e:
        ok = False
        _row("engine", f"error: {e}")
    main_model = sub_model = None
    try:
        settings = Settings.from_env()
        for key, value in settings.describe().items():
            _row(key, value)
        main_model, sub_model = models(settings)
        _row("agent model", _model_label(main_model))
        _row("cell-tuner model", _model_label(sub_model) if sub_model is not None else "same")
    except ConfigError as e:
        ok = False
        _row("model", f"error: {e}")
    backend = make_backend(kit.REPO, work)
    loaded = SkillsMiddleware(backend=backend, sources=[SKILLS]).before_agent({}, None, {}) or {}
    names = []
    for skill in loaded.get("skills_metadata") or []:
        names.append(skill["name"])
        _row("skill", f"{skill['name']} ({skill['path']})")
    for error in loaded.get("skills_load_errors") or []:
        _row("skill error", error)
    missing = [s for s in REQUIRED_SKILLS if s not in names]
    if missing:
        ok = False
        _row("skills missing", ", ".join(missing))
    if main_model is not None:
        # Built on a scratch workspace: doctor writes nothing. No model is called.
        with tempfile.TemporaryDirectory() as scratch:
            try:
                build_agent(main_model, work_dir=scratch, subagent_model=sub_model)
                _row("graph", "builds")
            except Exception as e:  # noqa: BLE001 - reported, not raised
                ok = False
                _row("graph", f"error: {type(e).__name__}: {e}")
    print("doctor: ok" if ok else "doctor: see the errors above")
    return 0 if ok else 1


def list_tools(_args: argparse.Namespace) -> int:
    from pydantic_core import PydanticUndefined

    from .tools import make_tools

    for tool in make_tools():
        params = []
        for name, field in tool.args_schema.model_fields.items():
            kind = getattr(field.annotation, "__name__", None) or str(field.annotation)
            default = "" if field.default is PydanticUndefined else f" = {field.default!r}"
            params.append(f"{name}: {kind}{default}")
        print(f"{tool.name}({', '.join(params)})")
        print(f"    {tool.description.splitlines()[0]}")
    print(
        "\nThe agent also has the file tools ls, read_file, write_file, edit_file, delete, glob "
        "and grep (writes only under /benchmark/work/) and task (the cell-tuner and "
        "general-purpose subagents)."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog=PROG, description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("run", help="run the agent on one scenario's cells")
    p.add_argument("--scenario", required=True, help="the scenario code, e.g. LB")
    p.add_argument("--cells", required=True, help="comma-separated cells, e.g. WS or WS,PS")
    p.add_argument("--slots", default="P1,P2,P3", help="comma-separated, from P1,P2,P3,P7")
    p.add_argument("--thread", help="thread id; an existing one continues that conversation")
    p.add_argument("--work", help="workspace folder (default SCENARIO_KIT_WORK or benchmark/work)")
    p.add_argument(
        "--tune-only",
        action="store_true",
        help="leave out assemble and build, so nothing outside the workspace is written",
    )
    p.add_argument("--width", type=int, default=240, help="characters per step line")
    p.set_defaults(func=run)
    sub.add_parser("doctor", help="print the configuration and check the skills").set_defaults(
        func=doctor
    )
    sub.add_parser("tools", help="list the typed tools").set_defaults(func=list_tools)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
