"""LangChain tools over ``benchmark.scenario_kit.tools``, one per kit tool, same names.

Each tool's argument schema comes from the kit function's signature (types and defaults) and
its docstring's ``Args`` section; its description is the rest of the docstring. The kit's
``work`` and ``scenarios`` arguments are not shown to the model: the agent binds them, so the
model cannot point a tool at another workspace. Every tool returns a JSON string (the kit's
dict); a bad argument or any exception comes back as ``{"ok": false, "error", "next"}``,
never a traceback.

Paths. The file tools show the repository at ``/`` and the workspace at ``/benchmark/work/``;
a path argument may be written that way, as a workspace path (``LB/WS_P1.yaml``) or as a
repository path (``benchmark/scenarios/LB.yaml``). Before the kit sees it, the wrapper checks
where the path leads, links resolved: a candidate (``sample``, ``measure``) must be a file in
the workspace; a definition (``lint_definition``) a two-letter code, or a file in the
workspace, ``benchmark/scenarios/`` (and the configured definitions folder) or the
scenario-spec-builder skill's ``examples/``. A path with ``..``, a ``.git``, ``.venv`` or
``.env*`` part, or one that leads anywhere else (a link out of the workspace included) is
refused as ``{"ok": false, "error", "next"}`` and nothing is read. Results show the workspace
as ``/benchmark/work`` and the repository as ``/``, and a "cannot read" error about a file
outside the workspace keeps the line and column but not the file's text.
"""

from __future__ import annotations

import inspect
import json
import os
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
SCENARIOS = "benchmark/scenarios"  # committed definitions, read-only to the agent
EXAMPLES = "benchmark/skills/scenario-spec-builder/examples"  # the skill's example definition
HIDDEN = ("work", "scenarios")  # kit arguments the agent binds
CANDIDATE, DEFINITION = "candidate", "definition"
PATH_ARGS = {"path": CANDIDATE, "code_or_path": DEFINITION}  # argument -> what it names
PATH_NOTE = {
    CANDIDATE: " A /benchmark/work/... path (as the file tools show it) works too; a file "
    "outside the workspace is refused.",
    DEFINITION: f" A definition file must be under {WORK_MOUNT}, /{SCENARIOS}/ or /{EXAMPLES}/.",
}
NEXT = {
    CANDIDATE: f"pass a candidate under {WORK_MOUNT} as <CODE>/<CELL>_P<n>.yaml, e.g. "
    "LB/WS_P1.yaml",
    DEFINITION: f"pass a two-letter code (LB), or a definition file under {WORK_MOUNT} "
    f"(<CODE>/definition.yaml), /{SCENARIOS}/ or /{EXAMPLES}/",
}
DRAFT_NEXT = (
    "stop and report: the draft lints clean; the owner copies it to "
    f"/{SCENARIOS}/{{code}}.yaml, and plan {{code}} works only after that"
)
_CODE = re.compile(r"[A-Za-z]{2}")  # a two-letter code, as lint_definition takes it
_SPEC = re.compile(r"([A-Z]{2})-(\d)-([A-Z]{2}(?:-[A-Z]+)?)_record_params")  # a built spec
_SLOT_FILE = re.compile(r"(\w+)/([\w-]+)_P([23])\.yaml")  # a P2 or P3 candidate
_UNREADABLE = re.compile(r"(?s)(?P<head>.*?): cannot read(?P<what> the candidate)? \((?P<why>.*)\)")
_MARK = re.compile(r"line (\d+), column (\d+)")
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


class Refused(ValueError):
    """A path argument the wrapper does not hand to the kit; ``next`` says what to pass."""

    def __init__(self, message: str, next: str):
        super().__init__(message)
        self.next = next


def _hidden(parts: Iterable[str]) -> bool:
    return any(p in (".git", ".venv") or p.startswith(".env") for p in parts)


def _inside(path: Path, root: Path) -> bool:
    return path == root or path.is_relative_to(root)


@dataclass(frozen=True)
class Paths:
    """The workspace root, the repository root the file tools show at ``/`` and the configured
    definitions folder (``None``: the kit's default, read when a tool runs)."""

    work: Path
    repo: Path
    scenarios: Path | None = None

    def roots(self, kind: str) -> list[Path]:
        """The folders a ``kind`` path may lead into, workspace first, as absolute paths."""
        roots = [self.work]
        if kind == DEFINITION:
            configured = kit.scenarios_dir(self.scenarios)
            roots += [self.repo / SCENARIOS, Path(configured), self.repo / EXAMPLES]
        return [Path(os.path.abspath(r)) for r in roots]

    def show(self, path: Path) -> str:
        """A host path as the file tools show it."""
        for root, mount in ((self.work, WORK_MOUNT), (self.repo, "/")):
            if _inside(path, root):
                return mount + path.relative_to(root).as_posix()
        return str(path)

    def locate(self, text: str) -> Path:
        """The host path a path argument names, before any check."""
        for prefix in (WORK_MOUNT, WORK_MOUNT.lstrip("/")):
            if text == prefix.rstrip("/"):
                return self.work
            if text.startswith(prefix):
                return self.work / text[len(prefix) :]
        if text.startswith("/"):
            real = Path(text)  # a host path the kit printed, else a path under /
            if any(_inside(real, r) for r in (self.work, self.repo, *self.roots(DEFINITION))):
                return real
            return self.repo / text.lstrip("/")
        for base in (self.work, self.repo):
            if (base / text).exists():
                return base / text
        return self.work / text

    def to_kit(self, value: str, kind: str = CANDIDATE) -> str:
        """A path argument as the kit takes it: a two-letter code as given (``DEFINITION``),
        else the absolute path of a file it may read. Raises ``Refused`` otherwise."""
        text = str(value).strip()
        if kind == DEFINITION and _CODE.fullmatch(text):
            return text
        if not text:
            raise Refused(f"no path given for the {kind}", NEXT[kind])
        if ".." in Path(text).parts:
            raise Refused(f"{text}: '..' is not allowed in a path", NEXT[kind])
        if _hidden(Path(text).parts):
            raise Refused(f"{text}: .git, .venv and .env files are not readable", NEXT[kind])
        path = Path(os.path.abspath(self.locate(text)))
        roots = self.roots(kind)
        root = next((r for r in roots if _inside(path, r)), None)
        real = path.resolve()
        real_root = next((r.resolve() for r in roots if _inside(real, r.resolve())), None)
        if root is None or real_root is None:
            where = (
                f"outside {WORK_MOUNT}" if kind == CANDIDATE else "outside the definition folders"
            )
            what = "a link to a file " if root is not None else ""
            raise Refused(f"{text} is {what}{where}: nothing was read", self._next(kind, real))
        if _hidden(path.relative_to(root).parts) or _hidden(real.relative_to(real_root).parts):
            raise Refused(f"{text}: .git, .venv and .env files are not readable", NEXT[kind])
        if kind == CANDIDATE and not real.is_file():
            raise Refused(f"no candidate file {self.show(path)}", self._missing(path, root))
        return str(path)

    def in_work(self, value: str) -> bool:
        """Whether a ``to_kit`` result is a file in the workspace (not a code)."""
        return Path(value).is_absolute() and _inside(Path(value).resolve(), self.work.resolve())

    def _next(self, kind: str, path: Path) -> str:
        """What to pass instead of a refused path: for a built spec, the workspace candidate
        it comes from."""
        m = _SPEC.fullmatch(path.stem)
        if kind == CANDIDATE and m:
            code, slot, cell = m.groups()
            if slot in ("5", "8"):
                return f"measure {code}/{cell}_P1.yaml: build makes the P{slot} spec from P1"
            return f"measure {code}/{cell}_P{slot}.yaml, the candidate this spec was built from"
        return NEXT[kind]

    @staticmethod
    def _missing(path: Path, work: Path) -> str:
        """The next step for a candidate the workspace does not hold."""
        rel = path.relative_to(work).as_posix()
        m = _SLOT_FILE.fullmatch(rel)
        if m and (work / m[1] / f"{m[2]}_P1.yaml").is_file():
            return f"derive {m[1]} {m[2]} P{m[3]}, then measure {rel}"
        folder = path if path.is_dir() else path.parent
        files = [f for f in folder.glob("*_P*.yaml") if _inside(f.resolve(), work.resolve())]
        have = sorted(f.relative_to(work).as_posix() for f in files)
        if have:
            return "pass a candidate that exists: " + ", ".join(have[:12])
        return "run plan or unpack for the scenario first, then pass <CODE>/<CELL>_P1.yaml"

    def clean(self, value: Any) -> Any:
        """A tool result for the model: host paths shown as the file tools show them, and no
        text of a file outside the workspace in a "cannot read" error."""
        if isinstance(value, dict):
            return {k: self.clean(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.clean(v) for v in value]
        if not isinstance(value, str):
            return value
        m = _UNREADABLE.fullmatch(value)
        if m:
            path = Path(m["head"].rsplit(": ", 1)[-1])
            if not (path.is_absolute() and _inside(path.resolve(), self.work.resolve())):
                marks = _MARK.findall(m["why"])
                where = f"not valid YAML at line {marks[-1][0]}, column {marks[-1][1]}"
                why = where if marks else "not a readable YAML file"
                value = f"{m['head']}: cannot read{m['what'] or ''} ({why}; text not shown)"
        for root, mount in ((self.work, WORK_MOUNT), (self.repo, "/")):
            value = re.sub(re.escape(str(root)) + r"(?![\w-]|\.\w)/?", mount, value)
        return value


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
            text += PATH_NOTE[PATH_ARGS[p.name]]
        default = ... if p.default is inspect.Parameter.empty else p.default
        fields[p.name] = (p.annotation, Field(default, description=text.strip() or None))
    schema = create_model(f"{name}_args", **fields)
    bound = {k: v for k, v in (("work", str(paths.work)), ("scenarios", scenarios)) if v}
    bound = {k: v for k, v in bound.items() if k in sig.parameters}

    def run(**kwargs: Any) -> str:
        try:
            draft = False  # a definition drafted in the workspace, not yet in the scenarios
            for key, kind in PATH_ARGS.items():
                if kwargs.get(key) is not None:
                    kwargs[key] = paths.to_kit(kwargs[key], kind)
                    draft = kind == DEFINITION and paths.in_work(kwargs[key])
            with _LOCK:
                result = fn(**kwargs, **bound)
            if isinstance(result, dict) and "workspace" in result:
                result["workspace"] = WORK_MOUNT.rstrip("/")
            if draft and result.get("ok"):
                result["next"] = DRAFT_NEXT.format(code=result.get("code") or "<CODE>")
            return json.dumps(paths.clean(result))
        except Refused as e:
            return _error(str(e), e.next)
        except Exception as e:  # noqa: BLE001 - a tool result, never a traceback
            message = paths.clean(f"{type(e).__name__}: {e}")
            return _error(message, f"check the arguments of {name}")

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
        work=Path(work_dir or kit.workspace()).resolve(),
        repo=Path(repo_root or kit.REPO).resolve(),
        scenarios=Path(scenarios).resolve() if scenarios else None,
    )
    wanted = list(kit.TOOLS) if names is None else list(names)
    unknown = [n for n in wanted if n not in kit.TOOLS]
    if unknown:
        raise ValueError(f"unknown tools {unknown}; the kit has {', '.join(kit.TOOLS)}")
    return [make_tool(n, kit.TOOLS[n], paths, scenarios) for n in wanted]
