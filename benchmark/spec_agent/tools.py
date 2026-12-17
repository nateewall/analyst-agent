"""LangChain tools over ``benchmark.scenario_kit.tools``, one per kit tool, same names.

Each tool's argument schema comes from the kit function's signature (types and defaults) and
its docstring's ``Args`` section; its description is the rest of the docstring. The kit's
``work`` and ``scenarios`` arguments are not shown to the model: the agent binds them, so the
model cannot point a tool at another workspace. Every tool returns a JSON string (the kit's
dict); a bad argument or any exception comes back as ``{"ok": false, "error", "next"}``,
never a traceback.

Paths. The kit takes workspace paths (``LB/WS_P1.yaml``) or repository paths. The agent's file
tools show the repository at ``/`` and the workspace at ``/benchmark/work/``, so a path argument
may also be one of those virtual paths: ``/benchmark/work/LB/WS_P1.yaml`` becomes the workspace
file, ``/benchmark/scenarios/LB.yaml`` the repository file. Any other absolute path outside the
workspace and the repository is read as a repository path, and a path with ``..`` is refused.
``plan`` and ``unpack`` report the workspace folder as ``workspace``; the tools here report it
as ``/benchmark/work``, the folder the file tools put in front of a workspace path.
"""

from __future__ import annotations

import inspect
import json
import re
import threading
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import Field, ValidationError, create_model

from benchmark.scenario_kit import tools as kit

WORK_MOUNT = "/benchmark/work/"  # where the file tools see the workspace
HIDDEN = ("work", "scenarios")  # kit arguments the agent binds
PATH_ARGS = ("path", "code_or_path")
PATH_NOTE = " A /benchmark/work/... path (as the file tools show it) works too."
# Kit tools change caches and files and the light checker reloads modules, so calls run one
# at a time even when the model asks for several at once.
_LOCK = threading.Lock()
_ARG = re.compile(r"^ {4}(\w+(?:, \w+)*): (.*)$")


def _paragraphs(lines: Iterable[str]) -> str:
    """Docstring lines as paragraphs, each on one line."""
    out, cur = [], []
    for line in lines:
        if line.strip():
            cur.append(line.strip())
        elif cur:
            out.append(" ".join(cur))
            cur = []
    if cur:
        out.append(" ".join(cur))
    return "\n\n".join(out)


def split_doc(doc: str) -> tuple[str, dict[str, str]]:
    """(description, {argument: description}) of a kit docstring. ``Args`` entries are at
    four spaces (``work, scenarios: ...`` names two), continuation lines deeper; the section
    ends at a blank line."""
    lines = inspect.cleandoc(doc or "").splitlines()
    body: list[str] = []
    args: dict[str, str] = {}
    i = 0
    while i < len(lines):
        if lines[i].strip() != "Args:":
            body.append(lines[i])
            i += 1
            continue
        i += 1
        names: list[str] = []
        while i < len(lines) and lines[i].strip():
            m = _ARG.match(lines[i])
            if m:
                names = [n.strip() for n in m.group(1).split(",")]
                for n in names:
                    args[n] = m.group(2).strip()
            else:
                for n in names:
                    args[n] += " " + lines[i].strip()
            i += 1
    return _paragraphs(body), args


@dataclass(frozen=True)
class Paths:
    """The workspace root and the repository root the file tools show at ``/``."""

    work: Path
    repo: Path

    def to_kit(self, value: str) -> str:
        """A path argument as the kit takes it (see the module docstring)."""
        text = str(value).strip()
        if ".." in Path(text).parts:
            raise ValueError(f"{text}: '..' is not allowed in a path")
        for prefix in (WORK_MOUNT, WORK_MOUNT.lstrip("/")):
            if text == prefix.rstrip("/"):
                return str(self.work)
            if text.startswith(prefix):
                return str(self.work / text[len(prefix) :])
        if not text.startswith("/"):
            # A code or a repository path stays as it is; a workspace path is made absolute,
            # since lint_definition reads relative paths against the default workspace.
            return str(self.work / text) if (self.work / text).is_file() else text
        real = Path(text)
        for root in (self.work, self.repo):
            if real.resolve().is_relative_to(root.resolve()):
                return text
        return str(self.repo / text.lstrip("/"))


def _error(message: str, next: str) -> str:
    return json.dumps({"ok": False, "error": message, "next": next})


def _validation_handler(name: str) -> Callable[[ValidationError], str]:
    def handle(e: ValidationError) -> str:
        problems = "; ".join(
            f"{'.'.join(str(x) for x in err['loc']) or 'arguments'}: {err['msg']}"
            for err in e.errors()[:3]
        )
        return _error(
            f"bad arguments for {name}: {problems}", f"call {name} again with valid arguments"
        )

    return handle


def make_tool(
    name: str,
    fn: Callable[..., dict],
    paths: Paths,
    scenarios: str | None = None,
) -> BaseTool:
    """The LangChain tool for one kit function."""
    description, arg_docs = split_doc(fn.__doc__ or "")
    sig = inspect.signature(fn, eval_str=True)
    params = [p for p in sig.parameters.values() if p.name not in HIDDEN]
    fields: dict[str, Any] = {}
    for p in params:
        text = arg_docs.get(p.name, "")
        if p.name in PATH_ARGS:
            text += PATH_NOTE
        default = ... if p.default is inspect.Parameter.empty else p.default
        fields[p.name] = (p.annotation, Field(default, description=text.strip() or None))
    schema = create_model(f"{name}_args", **fields)
    bound = {k: v for k, v in (("work", str(paths.work)), ("scenarios", scenarios)) if v}
    bound = {k: v for k, v in bound.items() if k in sig.parameters}

    def run(**kwargs: Any) -> str:
        try:
            for key in PATH_ARGS:
                if kwargs.get(key) is not None:
                    kwargs[key] = paths.to_kit(kwargs[key])
            with _LOCK:
                result = fn(**kwargs, **bound)
            if isinstance(result, dict) and "workspace" in result:
                result["workspace"] = WORK_MOUNT.rstrip("/")
            return json.dumps(result)
        except Exception as e:  # noqa: BLE001 - a tool result, never a traceback
            return _error(f"{type(e).__name__}: {e}", f"check the arguments of {name}")

    return StructuredTool.from_function(
        func=run,
        name=name,
        description=description,
        args_schema=schema,
        handle_validation_error=_validation_handler(name),
    )


def make_tools(
    work_dir: str | Path | None = None,
    repo_root: str | Path | None = None,
    names: Iterable[str] | None = None,
    scenarios: str | None = None,
) -> list[BaseTool]:
    """The typed tools, in ``kit.TOOLS`` order (``names`` picks some). ``work_dir`` defaults to
    the kit's workspace (``SCENARIO_KIT_WORK`` or ``benchmark/work``), ``repo_root`` to the
    repository that holds the kit, ``scenarios`` to the kit's default definitions folder."""
    paths = Paths(
        work=Path(work_dir or kit.workspace()).resolve(), repo=Path(repo_root or kit.REPO).resolve()
    )
    wanted = list(kit.TOOLS) if names is None else list(names)
    unknown = [n for n in wanted if n not in kit.TOOLS]
    if unknown:
        raise ValueError(f"unknown tools {unknown}; the kit has {', '.join(kit.TOOLS)}")
    return [make_tool(n, kit.TOOLS[n], paths, scenarios) for n in wanted]
