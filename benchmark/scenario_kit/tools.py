"""Typed tools for building a scenario's range specs: plain functions, JSON-safe dicts out.

The CLI (``python3 -B -m benchmark.scenario_kit <tool> ...``) and the deep agent call the same
functions. Code decides every pass or fail; each result says what to do next. Every result has
``ok`` first: false when the call failed (``error`` says why) or what it checked did not pass
(lint errors, a failing report, a spec that fails validation or the light checker). ``next``
is the step to take after it.

All tools share one workspace root: the ``work`` argument, else the environment variable
``SCENARIO_KIT_WORK``, else ``benchmark/work``. A scenario's files live in ``<root>/<CODE>/``:
``<CELL>_P1.yaml`` (and ``_P2``, ``_P3``, ``_P7``) candidates, ``notes.md`` (the catalog
template) and ``reports/`` (measure reports). ``<root>/sizes.json`` keeps opportunity sizes.
Definitions come from the ``scenarios`` argument, else ``SCENARIO_KIT_SCENARIOS``, else
``benchmark/scenarios``; build and check always use ``benchmark/scenarios``, where the range
builder and the light checker read them. The engine is ``load_engine()``
(``SCENARIO_KIT_ENGINE``). See DESIGN.md, "Typed tools".
"""

from __future__ import annotations

import ast
import functools
import importlib
import itertools
import json
import math
import numbers
import os
import re
import tempfile
import textwrap
import zlib
from pathlib import Path

import yaml

from benchmark.mccheck_lite import sampler

from . import catalog, cells, edits, feeders, harness, metrics, rules
from . import definition as scenario_definition
from .definition import Definition, DefinitionError
from .engine import ENV_VAR, Engine, load_engine

REPO = Path(__file__).resolve().parents[2]
BENCHMARK = REPO / "benchmark"
DEFAULT_WORK = BENCHMARK / "work"
WORK_ENV = "SCENARIO_KIT_WORK"
SCENARIOS_ENV = "SCENARIO_KIT_SCENARIOS"
REFERENCES = scenario_definition.SKILL_DIR / "references"
SPECS = BENCHMARK / "ranges" / "specs"
MANIFEST = BENCHMARK / "ranges" / "manifest.csv"
NOTES = "notes.md"
REPORTS = "reports"
# Screen values sample() shows for every draw, after the definition's key dial.
SCREEN_VALUES = (
    "savings_rate()",
    "spending_ratio()",
    "savings_need_ratio()",
    "balance_ratio()",
    "bridge_years()",
    "retirement_age()",
)
P2_WIDTH = 0.05  # derive's P2 band: within 5% of the line, on its bad side
P2_KEEP = 0.45  # derive keeps P2's band next to the line when its quick fire reaches this
P2_DEEPER = 3  # at most this many deeper P2 bands are tried (whole years, or band widths)
QUICK = {"draws": 40, "seeds": (1, 2)}  # derive's quick sample (harness.quick_rates)
P3_NEAR = (0.10, 0.30)  # the catalog's near miss: 10% to 30% past a KEY DIAL line
# A P1 helper line whose comment marks a KEY DIAL with its line: "(line ~0.985)", "(LB line
# 0.75)". The case of "KEY DIAL" does not matter.
_KEY_LINE = re.compile(r"^\s+(_\w+):.*#.*key dial.*?\bline\s*~?\s*(-?\d+(?:\.\d+)?)", re.I)
NOTE_CHARS = 200  # check(): notes longer than this are cut
PROSE_TODO = "TODO prose"  # a header line autotune leaves for the agent to write (SKILL step 8)
STALLED = 0.20  # a failed check that closes less than this share of its gap has not moved

_CODE = re.compile(r"[A-Za-z]{2}")
_ENGINES: dict[str, Engine] = {}


class ToolError(Exception):
    """A call that cannot go ahead; ``next`` tells the agent what to do instead."""

    def __init__(self, message: str, next: str | None = None):
        super().__init__(message)
        self.next = next


def _plain(o):
    if hasattr(o, "item"):  # numpy scalars
        return o.item()
    if isinstance(o, set | frozenset | tuple):
        return list(o)
    if isinstance(o, Path):
        return str(o)
    raise TypeError(f"{type(o).__name__} is not JSON-safe")


def _tool(fn):
    """Return a JSON-safe dict, and ``{"ok": False, "error", "next"}`` instead of raising."""

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return json.loads(json.dumps(fn(*args, **kwargs), default=_plain))
        except ToolError as e:
            out = {"ok": False, "error": str(e)}
            if e.next:
                out["next"] = e.next
            return out
        except Exception as e:  # noqa: BLE001 - a tool result, never a traceback
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    return wrapper


# ---------------------------------------------------------------- shared pieces


def workspace(work: str | Path | None = None) -> Path:
    """The workspace root: ``work``, else ``$SCENARIO_KIT_WORK``, else ``benchmark/work``."""
    if work:
        return Path(work)
    env = os.environ.get(WORK_ENV, "").strip()
    return Path(env) if env else DEFAULT_WORK


def scenarios_dir(scenarios: str | Path | None = None) -> Path:
    """The definitions folder: ``scenarios``, else ``$SCENARIO_KIT_SCENARIOS``, else
    ``benchmark/scenarios``."""
    if scenarios:
        return Path(scenarios)
    env = os.environ.get(SCENARIOS_ENV, "").strip()
    return Path(env) if env else scenario_definition.SCENARIO_DIR


def _rel(path: Path, root: Path | None = None) -> str:
    """A path for a result: relative to the workspace ``root`` when inside it (the form the
    tools take back), else to the repository root, else absolute."""
    path = Path(path).resolve()
    for base in ([Path(root).resolve()] if root is not None else []) + [REPO]:
        try:
            return path.relative_to(base).as_posix()
        except ValueError:
            continue
    return str(path)


def _defs(scenarios) -> dict[str, Definition]:
    try:
        return scenario_definition.load_all(scenarios_dir(scenarios))
    except DefinitionError as e:
        raise ToolError(str(e), next="fix that definition file, then lint_definition it") from e


def _draft_next(code: str) -> str:
    """What to do about a code with no definition: SKILL step 1, never a write to the
    definitions folder (the owner copies the draft there)."""
    return (
        f"draft {code}/definition.yaml in the workspace from references/definition.md and "
        f"examples/EX.yaml, lint_definition {code}/definition.yaml, then stop and report the "
        "path and the lint result (SKILL step 1)"
    )


def _definition(code: str, scenarios) -> tuple[Definition, dict[str, Definition]]:
    code = str(code).strip().upper()
    defs = _defs(scenarios)
    if code not in defs:
        where = _rel(scenarios_dir(scenarios))
        raise ToolError(
            f"no definition {code} in {where} (defined: {', '.join(defs) or 'none'})",
            next=_draft_next(code),
        )
    return defs[code], defs


def _cell(defn: Definition, cell: str) -> str:
    cell = str(cell).strip().upper()
    if cell not in defn.cells:
        raise ToolError(f"{defn.code} has no cell {cell} (cells: {', '.join(defn.cells)})")
    return cell


def _resolve(path: str | Path, root: Path) -> Path:
    """A path as given, else relative to the workspace root, else to the repository root."""
    p = Path(path)
    if p.exists() or p.is_absolute():
        return p
    for base in (root, REPO):
        if (base / p).exists():
            return base / p
    return p


def _engine() -> Engine:
    """One engine per ``SCENARIO_KIT_ENGINE`` value, so its caches last across calls."""
    key = os.environ.get(ENV_VAR, "").strip()
    if key not in _ENGINES:
        _ENGINES[key] = load_engine()
    return _ENGINES[key]


def _num(x: float) -> str:
    """A number for an expression or a sentence: 0.75, 55, 1300000."""
    x = round(float(x), 6)
    return str(int(x)) if x.is_integer() else repr(x)


def _range(lo: float, hi: float) -> str:
    """A range for a sentence: ``0.8-0.84``, one number when ``lo == hi``, and ``-0.01 to
    0.04`` when a bound is negative (``harness._span``)."""
    if lo == hi:
        return _num(lo)
    return f"{_num(lo)}{' to ' if lo < 0 or hi < 0 else '-'}{_num(hi)}"


def _filled(values: dict, hidden: dict) -> dict:
    return {
        k: (hidden["_" + k] if v is None and "_" + k in hidden else v) for k, v in values.items()
    }


def _round(x, nd: int = 3):
    """A number for a result: whole dollars from 1,000 up, else ``nd`` decimals."""
    if isinstance(x, bool) or not isinstance(x, numbers.Real):
        return x
    x = float(x)
    return x if math.isnan(x) else round(x) if abs(x) >= 1000 else round(x, nd)


def _wrap(text: str, width: int = 96) -> list[str]:
    return textwrap.wrap(" ".join(str(text).split()), width) or [""]


def _blocks(text: str) -> dict[str, str]:
    """The catalog blocks of a text: ``"LB WS"`` (cell block) or ``"LS-7-WS"`` (composite)
    -> the fenced body."""
    out = {}
    for m in catalog.FENCE.finditer(text):
        key = _block_key(m.group(1))
        if key:
            out[key] = m.group(1)
    return out


def _block_key(body: str) -> str | None:
    try:
        d = yaml.safe_load(body)
    except yaml.YAMLError:
        return None
    if not isinstance(d, dict):
        return None
    if {"code", "cell", "p1"} <= d.keys():
        return f"{d['code']} {d['cell']}"
    if {"claim", "partner", "cell", "label"} <= d.keys():
        return f"{d['claim']}-7-{d['cell']}"
    return None


def _marker_keys(text: str) -> list[str]:
    """Block keys of a template's markers (a one-composite marker is keyed by its code)."""
    out = [f"{m.group(1)} {m.group(2)}" for m in catalog.BLOCK.finditer(text)]
    for m in catalog.COMPOSITE.finditer(text):
        out.append(f"{m.group(1)}-7-{m.group(2)}" if m.group(2) else f"{m.group(1)}-7")
    return out


def _catalog_with(defn: Definition) -> Path | None:
    """The references file that holds the scenario's blocks: its own catalog when it does,
    else the first other references file that does."""
    own = REFERENCES / defn.catalog_file()
    files = [own] + sorted(p for p in REFERENCES.glob("*.md") if p != own)
    for path in files:
        if path.name in scenario_definition.RESERVED_CATALOGS or not path.exists():
            continue
        if any(k[:2] == defn.code for k in _blocks(path.read_text())):
            return path
    return None


# ---------------------------------------------------------------- lint_definition


@_tool
def lint_definition(
    code_or_path: str, work: str | None = None, scenarios: str | None = None
) -> dict:
    """Check a scenario definition (benchmark/scenarios/<CODE>.yaml) for errors and warnings.

    Args:
        code_or_path: a two-letter code such as "LB" (its file in the scenarios folder) or the
            path of a definition YAML file (a relative path is read in the workspace).
        work: the workspace root (default benchmark/work), where a draft definition lives.
        scenarios: the definitions folder (default benchmark/scenarios); the definition is
            checked against the others there.

    Returns ok (true when there are no errors), errors and warnings, each a sentence that
    names the key at fault (a warning also names each cell whose template cannot put the key
    dial on its bad side). Fix every error in the YAML file and lint again; warnings may
    stay. When ok, run plan (a new scenario) or unpack (one already in a catalog); a draft in
    the workspace stops there for the owner to copy it to the scenarios folder."""
    folder = scenarios_dir(scenarios)
    root = workspace(work)
    text = str(code_or_path).strip()
    if _CODE.fullmatch(text):
        path = folder / f"{text.upper()}.yaml"
    else:
        path = _resolve(text, root)
    if not path.exists():
        code = text.upper() if _CODE.fullmatch(text) else None
        raise ToolError(
            f"no definition file {_rel(path)}",
            next=_draft_next(code) if code else "pass a code or the path of a definition YAML",
        )
    result = scenario_definition.lint_path(path, dir=folder)
    try:
        defn = scenario_definition.load_definition(path)
    except DefinitionError:
        defn = None
    code = defn.code if defn is not None else None
    ok = not result["errors"]
    if ok and defn is not None:
        result["warnings"] += _reach_warnings(defn)
    target = folder / f"{code}.yaml"
    draft = path.resolve() != target.resolve() and path.resolve().is_relative_to(root.resolve())
    if ok and code and draft:
        nxt = (
            f"stop and report (SKILL step 1): the draft lints clean; the owner copies it to "
            f"{_rel(target)}, and plan {code} works only after that"
        )
    elif ok and code:
        nxt = f"plan {code} (a new scenario) or unpack {code} (one already in a catalog)"
    else:
        nxt = "fix each error in the definition file, then lint it again"
    out = {"ok": ok, "definition": _rel(path), "code": code}
    return {**out, "errors": result["errors"], "warnings": result["warnings"], "next": nxt}


def _reach_warnings(defn: Definition) -> list[str]:
    """A warning per cell whose template cannot put the key dial on its bad side (``plan``
    marks those cells out_of_reach), so a drafted definition's report can name them."""
    out = []
    for cell in defn.cells:
        try:
            params = cells.load_template(cell)
        except KeyError:
            continue
        why = _out_of_reach(defn, cell, params)
        if why:
            out.append(
                f"{cell}: {why}; plan marks {cell} out_of_reach and it cannot be built "
                "(a question for the owner: the key dial, or the cell template)"
            )
    return out


# ---------------------------------------------------------------- plan


def _p1_header(defn: Definition, cell: str, persona: str, far: str | None = None) -> list[str]:
    kd = defn.key_dial
    lo, hi = kd.near_miss
    side = f"{kd.bad_side} {_num(kd.line)}" + (
        " (the line itself is bad)" if kd.line_is_bad else ""
    )
    dial = f"KEY DIAL: {kd.expr} {side}; healthy {_num(kd.healthy)}, near miss {_range(lo, hi)}"
    helper, source = _plan_helper(defn, cell)
    dial += f"; helper {helper}{' (inferred)' if source == 'inferred' else ''}." if helper else "."
    lines = [
        f"{defn.code}-1-{cell}  {defn.id}, {persona.replace('_', ' ')}, P1 textbook. Drafted by "
        f"plan from the {cells.base_cell(cell)} cell template."
    ]
    lines += _wrap(defn.summary)
    lines += _wrap(dial)
    if far:
        return lines + _wrap(
            f"OUT OF REACH: {far}. Do not tune this cell: its rows are not_built (SKILL stop "
            "rule 3), and the owner decides whether the definition or the cell template changes."
        )
    lines += _wrap(
        f"Every dial still sits in its healthy band. autotune {defn.code} {cell} moves the key "
        "dial to its bad side, adds the causes plan's next lists, samples and measures this "
        "file and repairs it round by round (SKILL step 5); its header notes then replace these "
        'lines and the Dials table below (SKILL.md, "Header notes"), and the round lines stay.'
    )
    return lines


def _out_of_reach(defn: Definition, cell: str, params: dict) -> str | None:
    """Why a cell template cannot put the key dial on its bad side (``harness.reach`` probes
    every helper that moves it, the plan helper first), or None when it can."""
    helper, _source = _plan_helper(defn, cell)
    if harness.reach(params, defn.key_dial, first=(helper,) if helper else ()) is not None:
        return None
    where = f"the {cells.base_cell(cell)} cell template"
    return harness.out_of_reach(params, defn.key_dial, where)


def _cause_steps(defn: Definition, cands: dict[str, dict]) -> str:
    """plan's words for step 6's causes: each cause to add, and those a P1 already holds as a
    constraint (a template guard with the same text), which stay as they are, once."""
    add, kept = [], []
    for c in defn.cause:
        have = [
            cell
            for cell, params in cands.items()
            if any(_same(str(x), c) for x in params.get("constraints") or [])
        ]
        if len(have) == len(cands):
            kept.append(f'"{c}"')
        elif have:
            add.append(f'"{c}" (not in {", ".join(have)}: its P1 already has that line)')
        else:
            add.append(f'"{c}"')
    out = []
    if add:
        out.append(f"add the cause constraint{'s' if len(add) > 1 else ''} {'; '.join(add)}")
    if kept:
        out.append(
            f"keep {'; '.join(kept)}: already a constraint there (a cause), so do not add it "
            "again or delete it"
        )
    return " and ".join(out) or "add no cause (the definition lists none)"


def _step6_edits(defn: Definition, defs: dict, cands: dict, far: dict, root: Path, written):
    """Hand repair step H1 as ops (autotune applies them), for each P1 plan wrote in this
    call (cell -> options, each a list of ops; DESIGN.md "Structured edits"), as
    ``step6_options`` gives them."""
    out: dict[str, list] = {}
    for cell in defn.cells:
        if _rel(root / defn.code / f"{cell}_P1.yaml", root) not in written:
            continue
        out[cell] = step6_options(defn, defs, cell, cands.get(cell), far.get(cell))
    return out


def step6_options(
    defn: Definition, defs: dict, cell: str, params: dict | None, far: str | None = None
) -> list:
    """Hand repair step H1 for one plan-written P1 as options of ops: the key helper's range on the
    bad side (``harness.bad_side_move``, as measure's moves place it) ending its line with
    ``# <CODE> key dial (line <line>)``, then each cause constraint the file does not hold
    yet. A cell out of reach (``far``, plan's reason), or one whose helper cannot move there,
    gets a stop (rule 3). plan's ``step6_edits`` and ``autotune`` use it."""
    if far:
        reason = f"{far}: stop rule 3, report it to the owner"
        return [[{"op": "stop", "rule": 3, "reason": reason}]]
    kd = defn.key_dial
    comment = f"# {defn.code} key dial (line {_num(kd.line)})"
    have = [str(x) for x in (params or {}).get("constraints") or []]
    causes = [
        {"op": "add_constraint", "expr": c}
        for c in defn.cause
        if not any(_same(x, c) for x in have)
    ]
    options = harness._edits(harness.bad_side_move(defn, cell, params, defs))
    for option in options:
        if any(op["op"] == "stop" for op in option):
            continue
        for op in option:
            if op["op"] == "set":
                op["comment"] = comment
        option += causes
    return options


def _plan_helper(defn: Definition, cell: str) -> tuple[str | None, str | None]:
    """The helper plan names for a cell's key dial: ``key_dial.helper_for(cell)``
    (``definition``), else the cell template's top feeder of the dial (``inferred``)."""
    named = defn.key_dial.helper_for(cell)
    if named:
        return named, "definition"
    try:
        top = feeders.key_helper(cells.load_template(cell), defn.key_dial.expr)
    except Exception:  # noqa: BLE001 - no helper to name
        top = None
    return (top["helper"], "inferred") if top else (None, None)


def _notes_section(defn: Definition, defs: dict, summary: bool = True) -> str:
    out = [f"## {defn.code}: {defn.id}", ""]
    out += [*_wrap(defn.summary, 100), ""] if summary else []
    facts = [
        ("Cause", defn.cause_text),
        ("Line", defn.line_text),
        ("Fires when the fix works", defn.fix_text),
    ]
    out += [f"- {k}: {v}" for k, v in facts if v]
    out += [
        "",
        "<!-- prose: isolation margins, ages, selectors, P2 and P3, rides along, P5, P8 -->",
    ]
    for cell in defn.cells:
        out += ["", f"### {defn.code} {cell}", "", f"<!-- BLOCK {defn.code} {cell} -->"]
    several = len(defn.composites) > 1
    for comp in defn.composites:
        partner = defs.get(comp.partner)
        with_ = f" with {partner.title.lower()}" if partner else f" with {comp.partner}"
        out += ["", f"### {defn.code}-7-{comp.cell}: {defn.title.lower()}{with_}", ""]
        out.append(f"<!-- COMPOSITE {defn.code}" + (f" {comp.cell} -->" if several else " -->"))
    return "\n".join(out) + "\n"


def _notes(defn: Definition, defs: dict, target: Path) -> str:
    """notes.md for a new scenario: a fresh catalog, or the existing shared catalog with the
    scenario's section appended (its other blocks stay as they are)."""
    if target.exists() and target.read_text().strip():
        return target.read_text().rstrip("\n") + "\n\n---\n\n" + _notes_section(defn, defs)
    head = [f"# {defn.title}", "", *_wrap(defn.summary, 100), "", "---", ""]
    return "\n".join(head) + "\n" + _notes_section(defn, defs, summary=False)


def _slot_plan(defn: Definition) -> dict[str, list[str]]:
    comp = {c.cell for c in defn.composites}
    return {
        cell: [
            s for _c, s in cells.slot_plan([cell], defn.slots.P5, cell if cell in comp else None)
        ]
        for cell in defn.cells
    }


@_tool
def plan(code: str, work: str | None = None, scenarios: str | None = None) -> dict:
    """Plan a new scenario's specs and create its workspace skeleton. Never overwrites a file.

    Args:
        code: the scenario's two-letter code; its definition must exist and lint clean.
        work: the workspace root (default benchmark/work).
        scenarios: the definitions folder (default benchmark/scenarios).

    Writes work/<CODE>/<CELL>_P1.yaml for each cell (the cell template with every dial healthy,
    the permutation, claim and persona set, and a header naming the key dial and its line) and
    work/<CODE>/notes.md (the catalog prose with one marker per block). Returns plan (cell ->
    the slots the builder will make), written and kept files, and next: edit each P1 so the key
    dial sits on its bad side, sample it, then measure it."""
    defn, defs = _definition(code, scenarios)
    lint = scenario_definition.lint(defn, defs.values())
    if lint["errors"]:
        raise ToolError(
            f"{defn.code} does not lint clean: {'; '.join(lint['errors'][:3])}",
            next=f"fix the definition, then lint_definition {defn.code}",
        )
    root = workspace(work)
    folder = root / defn.code
    held = _catalog_with(defn)
    blocks = _blocks(held.read_text()) if held is not None else {}
    in_catalog = {k.split()[1] for k in blocks if k[:3] == defn.code + " "}
    written, kept = [], []
    cands: dict[str, dict] = {}  # cell -> the planned P1 (reachable cells)
    far: dict[str, str] = {}  # cell -> why the template cannot reach the key dial's bad side
    for cell in defn.cells:
        path = folder / f"{cell}_P1.yaml"
        if cell in in_catalog:
            continue
        persona = catalog.cell_persona(defn, cell)
        kwargs = dict(permutation=f"{defn.code}-1-{cell}", claim=defn.id, persona=persona)
        text = cells.make_candidate(cell, header_lines=_p1_header(defn, cell, persona), **kwargs)
        params = yaml.safe_load(text)
        why = _out_of_reach(defn, cell, params)
        if why:
            far[cell] = why
            header = _p1_header(defn, cell, persona, why)
            text = cells.make_candidate(cell, header_lines=header, **kwargs)
        else:
            cands[cell] = params
        if path.exists():
            kept.append(_rel(path, root))
            continue
        folder.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        written.append(_rel(path, root))
    target = REFERENCES / defn.catalog_file()
    notes = folder / NOTES
    out = {"ok": True, "code": defn.code, "workspace": _rel(root), "catalog": _rel(target)}
    out["plan"] = _slot_plan(defn)
    if held is not None:
        new = [c for c in defn.cells if c not in in_catalog]
        out["notes"] = (
            f"{_rel(held)} already holds {defn.code}'s blocks for {', '.join(sorted(in_catalog))}"
            f", so plan wrote no P1 for them and no notes.md: run unpack {defn.code} to get them"
            + (
                f", then add a <!-- BLOCK {defn.code} CELL --> marker to notes.md for "
                f"{', '.join(new)}"
                if new
                else ""
            )
        )
    elif notes.exists():
        kept.append(_rel(notes, root))
    else:
        folder.mkdir(parents=True, exist_ok=True)
        notes.write_text(_notes(defn, defs, target))
        written.append(_rel(notes, root))
    kd = defn.key_dial
    named = {_plan_helper(defn, c)[0] for c in cands}
    helper = (
        named.pop()
        if len(named) == 1 and None not in named
        else "the helper its header's KEY DIAL line names"
    )
    out.update(written=written, kept=kept)
    if far:
        out["out_of_reach"] = far
    if held is not None and not written:
        out["next"] = f"unpack {defn.code}"
        return out
    step6 = _step6_edits(defn, defs, cands, far, root, written)
    if step6:
        out["step6_edits"] = step6
    stop = (
        f"stop rule 3 for {', '.join(far)}: the cell template cannot put {kd.expr} "
        f"{kd.bad_side} {_num(kd.line)} (out_of_reach says why); do not tune "
        f"{'it' if len(far) == 1 else 'them'}: report {'its' if len(far) == 1 else 'their'} "
        "rows as not_built with that reason and ask the owner"
    )
    if not cands:
        out["next"] = stop
        return out
    calls = ", then ".join(f"autotune {defn.code} {c}" for c in cands)
    out["next"] = (
        f"{calls} (SKILL step 5, one call per cell): in each new P1 it sets {helper} so "
        f"{kd.expr} sits {kd.bad_side} {_num(kd.line)} and makes step6_edits' other edits "
        f"({_cause_steps(defn, cands)}), samples the file and deletes only a guard sample names, "
        "then measures it and applies the moves round by round until it passes or a stop rule "
        "ends the slot, and goes on to P2 and P3"
    )
    if far:
        out["next"] += f". {stop[0].upper()}{stop[1:]}"
    return out


# ---------------------------------------------------------------- unpack


def _template_for(text: str, code: str) -> str:
    """The catalog text with only ``code``'s blocks replaced by markers (as catalog.unpack
    writes them); every other block stays as written."""
    found = []
    for m in catalog.FENCE.finditer(text):
        key = _block_key(m.group(1))
        if key and key[:2] == code:
            found.append((m, key))
    several = sum(1 for _m, k in found if "-7-" in k) > 1
    out, last = [], 0
    for m, key in found:
        if "-7-" in key:
            cell = key.split("-7-", 1)[1]
            marker = f"<!-- COMPOSITE {code}" + (f" {cell} -->" if several else " -->")
        else:
            marker = f"<!-- BLOCK {key} -->"
        out += [text[last : m.start()], marker]
        last = m.end()
    return "".join(out + [text[last:]])


@_tool
def unpack(
    code: str, work: str | None = None, scenarios: str | None = None, overwrite: bool = False
) -> dict:
    """Start from a scenario that is already in a catalog (such as LB in shortfall.md): write
    its candidates and notes into the workspace.

    Args:
        code: the scenario's two-letter code.
        work: the workspace root (default benchmark/work).
        scenarios: the definitions folder (default benchmark/scenarios).
        overwrite: replace files that already exist (default false: they are kept).

    Writes work/<CODE>/<CELL>_P1.yaml, _P2.yaml and _P3.yaml per cell, <CELL>_P7.yaml per
    composite, and notes.md: the whole catalog with this scenario's blocks as markers (the
    other scenarios' blocks stay as they are, so assemble gives the catalog back unchanged).
    Returns written and kept files. Next: measure the candidates you want to change."""
    defn, defs = _definition(code, scenarios)
    source = _catalog_with(defn)
    if source is None:
        raise ToolError(
            f"no catalog in {_rel(REFERENCES)} holds a {defn.code} block",
            next=f"plan {defn.code} to start the scenario from the cell templates",
        )
    root = workspace(work)
    folder = root / defn.code
    written, kept, recorded = [], [], {}
    with tempfile.TemporaryDirectory() as tmp:
        catalog.unpack(source, tmp, defs)
        sizes_path = Path(tmp) / catalog.SIZES_FILE
        sizes = json.loads(sizes_path.read_text()) if sizes_path.exists() else {}
        for src in sorted((Path(tmp) / defn.code).glob("*.yaml")):
            dest = folder / src.name
            rel = f"{defn.code}/{src.name}"
            if dest.exists() and not overwrite:
                kept.append(_rel(dest, root))
                if dest.read_text() != src.read_text():
                    continue
            else:
                folder.mkdir(parents=True, exist_ok=True)
                dest.write_text(src.read_text())
                written.append(_rel(dest, root))
            if rel in sizes:
                recorded[rel] = sizes[rel]
    notes = folder / NOTES
    if notes.exists() and not overwrite:
        kept.append(_rel(notes, root))
    else:
        folder.mkdir(parents=True, exist_ok=True)
        notes.write_text(_template_for(source.read_text(), defn.code))
        written.append(_rel(notes, root))
    if recorded:
        path = root / catalog.SIZES_FILE
        data = json.loads(path.read_text()) if path.exists() else {}
        data.update(recorded)
        path.write_text(json.dumps(data, indent=1) + "\n")
    out = {"ok": True, "code": defn.code, "workspace": _rel(root), "catalog": _rel(source)}
    out.update(written=written, kept=kept)
    out["next"] = (
        f"measure {defn.code}/<CELL>_P<n>.yaml for the cells you change; assemble {defn.code} "
        "writes the catalog back"
    )
    return out


# ---------------------------------------------------------------- sample


def _candidate(path: str, work, scenarios, slot=None):
    """(path, params, code, cell, slot, defn, defs) of a candidate file."""
    root = workspace(work)
    p = _resolve(path, root)
    if not p.exists():
        raise ToolError(f"no candidate file {path}", next=f"pass a path under {_rel(root)}")
    try:
        params, _name, _p = harness._load(p)
    except ValueError as e:
        raise ToolError(
            str(e), next="fix the YAML so it parses to helpers, fields and constraints"
        ) from e
    code, cell = harness._infer(params, p, None, None)
    if code is None or cell is None:
        raise ToolError(
            f"{p.name}: no permutation like LB-1-WS and not a <CODE>/<CELL>_P<n>.yaml file",
            next="set the file's permutation to <CODE>-<n>-<CELL>",
        )
    defn, defs = _definition(code, scenarios)
    cell = _cell(defn, cell)
    if slot is None:
        f = harness._FILE.match(p.stem)
        m = harness._PERMUTATION.match(str(params.get("permutation") or ""))
        slot = f"P{f.group(2)}" if f else f"P{m.group(2)}" if m else None
    return p, params, defn.code, cell, slot, defn, defs


@_tool
def sample(
    path: str,
    n: int = 5,
    seed: int = 1,
    work: str | None = None,
    scenarios: str | None = None,
) -> dict:
    """Draw a few records from a candidate and show what the scenario's test sees on each.

    Args:
        path: the candidate file, e.g. "LB/WS_P1.yaml" (relative to the workspace) or a path.
        n: how many records to draw (default 5).
        seed: the sampling seed (default 1, the first seed measure uses).
        work, scenarios: the workspace root and definitions folder (defaults as for plan).

    Returns acceptance (share of draws that pass the constraints), rejected_by (the
    constraints that reject most draws, with their shares) and records: per draw the age,
    salary and retirement year, the key dial and screen values, and the test's steps (fired,
    detail, gate, causes, outcome, conditions, fix_ratio, depletion age). Use it to see why a
    candidate misses; measure decides pass or fail. next is the hand repair's step H2 and
    next_edits its ops (a delete_constraint op, or a measure op)."""
    root = workspace(work)
    p, params, code, cell, _slot, defn, _defs_ = _candidate(path, work, scenarios)
    n = max(1, min(int(n), 20))
    try:
        records, attempts, failures = sampler.sample(params, n, int(seed))
    except Exception as e:  # noqa: BLE001 - a candidate that cannot be sampled
        raise ToolError(
            f"{p.name} cannot be sampled ({type(e).__name__}: {e})",
            next="fix the expression or reference it names",
        ) from e
    engine = _engine()
    exprs = [defn.key_dial.expr] + [x for x in SCREEN_VALUES if x != defn.key_dial.expr]
    rows = []
    for values, hidden in records:
        rec = _filled(values, hidden)
        row = {
            "age": 2026 - rec["birth_year"],
            "salary": _round(rec["salary"]),
            "retirement_year": rec["retirement_year"],
        }
        screen = {}
        for expr in exprs:
            try:
                screen[expr] = _round(rules.expression_value(expr, rec))
            except Exception:  # noqa: BLE001 - a value that cannot be computed is left out
                continue
        row["screen"] = screen
        try:
            info = rules.explain(defn, values, hidden, engine)
        except Exception as e:  # noqa: BLE001 - CannotRepresent, an expression error
            row["error"] = f"{type(e).__name__}: {e}"
            rows.append(row)
            continue
        steps = {"fired": info["fired"], "detail": info["detail"]}
        if info["would_fire"] != info["fired"]:
            steps["would_fire"] = info["would_fire"]
        steps.update(gate=info["gate"], causes=info["causes"], outcome=info["outcome"])
        if info["conditions"]:
            steps["conditions"] = info["conditions"]
        if info["fix_ratio"] is not None:
            steps["fix_ratio"] = _round(info["fix_ratio"])
        year = info["depletion_year"]
        steps["depletion_age"] = None if year is None else year - rec["birth_year"]
        steps["shortfall"] = _round(info["shortfall"])
        row.update(steps)
        rows.append(row)
    acceptance = len(records) / attempts if attempts else 0.0
    failures = harness.count_once(params, failures)
    worst = sorted(failures.items(), key=lambda kv: -kv[1])[:3]
    out = {"ok": bool(records), "candidate": _rel(p, root), "code": code, "cell": cell}
    out["acceptance"] = round(acceptance, 3)
    out["rejected_by"] = {c: round(k / attempts, 3) for c, k in worst} if attempts else {}
    out["records"] = rows
    out["next"], out["next_edits"] = _sample_next(
        p, root, params, defn, _defs_, cell, _slot, len(records), attempts, failures
    )
    return out


def _sample_next(
    p, root, params, defn, defs, cell, slot, n_records, attempts, failures
) -> tuple[str, list]:
    """sample's next step and its edits (``(next, next_edits)``; next_edits is the next's
    options, each a list of ops as in measure's next_edits, DESIGN.md "Structured edits").
    Acceptance under the target: hand repair step H2 applied here. A rejecting constraint whose
    ``# guard`` comment names the key-dial helper is to be deleted (a delete_constraint op);
    any other is named with its kind and feeder (as measure's acceptance move reads it) for
    measure to give the edit (a measure op, as when acceptance is fine)."""
    rel = _rel(p, root)
    floor = harness.COMMON_TARGETS["acceptance_min"]
    acceptance = n_records / attempts if attempts else 0.0
    go = [[{"op": "measure", "path": rel, "slot": slot}]]
    if acceptance >= floor or not failures:
        return f"measure {rel} for the pass/fail report", go
    guards = harness._guards(p)
    key = harness._key_helper(defn, cell, params)
    helper = key["helper"] if key else defn.key_dial.helper_for(cell)
    causes = {harness._flat(x) for x in defn.cause}
    for c, _k in sorted(failures.items(), key=lambda kv: -kv[1])[:3]:
        if helper and helper in guards.get(c, ()) and harness._flat(c) not in causes:
            return (
                f'delete the constraint "{c}" (its comment says guard {helper}, the key dial '
                f"helper you moved; hand repair step H2) and no other line of rejected_by, then "
                f"sample {rel} again"
            ), [[{"op": "delete_constraint", "expr": c}]]
    info = harness.rejection(params, defn, defs, cell, slot, guards, failures, attempts)
    if info is None:
        return f"measure {rel} for the pass/fail report", go
    of = f" of {info['of']}" if info.get("of") else ""
    fed = f"; {info['feeder']} feeds it most" if info.get("feeder") else ""
    kind = {"household": "household constraint", "selector": "outcome selector"}.get(
        info["kind"], info["kind"]
    )
    return (
        f'acceptance {round(acceptance, 3):g} < {floor:g}: "{info["constraint"]}" rejects '
        f"{info['share']:.0%} ({kind}{of}{fed}). Delete nothing here (hand repair step H2): "
        f"measure {rel}, whose next_moves[0] names the edit"
    ), go


# ---------------------------------------------------------------- measure


@_tool
def measure(
    path: str,
    slot: str | None = None,
    draws: int = 80,
    work: str | None = None,
    scenarios: str | None = None,
) -> dict:
    """Measure a candidate against its scenario and judge it: the pass/fail report.

    Args:
        path: the candidate file, e.g. "LB/WS_P1.yaml" (relative to the workspace) or a path.
        slot: P1, P2, P3, P5, P7 or P8; default from the file name (WS_P2.yaml is P2) or the
            permutation (LB-2-WS).
        draws: records drawn per seed, over seeds 1-3 (default 80).
        work, scenarios: the workspace root and definitions folder (defaults as for plan).

    Returns ok (true when status is pass), status, failed (each failing check with its value
    and bound), warnings, next_moves (what to change for each failed check), next_edits (the
    same moves as ops, DESIGN.md "Structured edits"; next_edits[0] always, the others when
    they fit) and the measured rates, misses, leaks and metrics. The report is also saved
    under work/<CODE>/reports/, with every move's next_edits.
    stalled lists each check that failed in this file's previous report too and closed less
    than a fifth of the gap to its bound since (the or-rule's "did not move"; autotune reads it).
    When it fails, apply next_moves[0] to the file and measure again; when it passes, next
    names the following step in order (P1, P2, P3, the composite, then the cell's rows),
    measuring a slot file that exists and deriving one that does not."""
    root = workspace(work)
    p, _params, code, cell, slot, defn, defs = _candidate(path, work, scenarios, slot)
    if slot is None:
        raise ToolError(
            f"{p.name}: pass slot (P1, P2, P3, P5, P7 or P8)",
            next="name the file <CELL>_P<n>.yaml or pass slot",
        )
    try:
        kw = dict(code=code, cell=cell, draws=int(draws), engine=_engine(), definitions=defs)
        full = harness.measure(p, slot, all_edits=True, **kw)  # every move's edits
        report = harness.measure(p, slot, **kw)  # the same report (cached), trimmed to size
    except ValueError as e:
        raise ToolError(str(e)) from e
    folder = root / code / REPORTS
    folder.mkdir(parents=True, exist_ok=True)
    saved = folder / f"{p.stem}.json"
    stalled = _stalled(saved, report)
    saved.write_text(json.dumps(full, indent=1) + "\n")
    out = {"ok": report["status"] == "pass", "saved": _rel(saved, root), **report}
    if stalled:
        out["stalled"] = stalled
    if out["ok"]:
        out["next"] = _after_pass(defn, defs, cell, report["slot"], root)
    else:
        out["next"] = f"apply next_moves[0] to {_rel(p, root)}, then measure it again"
    return out


def _stalled(saved: Path, report: dict) -> list[dict]:
    """The report's failed checks that the previous report saved for the same file failed
    too and that closed less than STALLED of the gap to their bound since (fire 0.058 to
    0.092 against min 0.8 closed 5%): ``{check, was, now}`` each. A check whose value got
    further from its bound has stalled as well. Empty without a previous report."""
    try:
        before = json.loads(saved.read_text())
    except (OSError, ValueError):
        return []
    was = {f.get("check"): f.get("value") for f in before.get("failed") or []}
    out = []
    for f in report.get("failed") or []:
        old, now = was.get(f["check"]), f.get("value")
        bound = f.get("min", f.get("max"))
        if not all(isinstance(x, int | float) for x in (old, now, bound)):
            continue
        gap_old, gap_now = abs(bound - old), abs(bound - now)
        if gap_old > 0 and gap_old - gap_now < STALLED * gap_old:
            out.append({"check": f["check"], "was": old, "now": now})
    return out


def _slot_step(defn: Definition, cell: str, n: int, root: Path) -> str:
    """The step that gives a cell's P2 or P3 a report: measure the file when it exists (never
    overwrite it), else derive it from P1 (or copy P1 by hand when derive finds no helper)."""
    code, kd = defn.code, defn.key_dial
    rel = f"{code}/{cell}_P{n}.yaml"
    if (root / rel).exists():
        return f"measure {rel}"
    p1 = root / code / f"{cell}_P1.yaml"
    try:
        params = yaml.safe_load(p1.read_text())
        key = harness._key_helper(defn, cell, params)
    except Exception:  # noqa: BLE001 - no usable P1: derive says what is missing
        key = {"helper": None}
    if key is not None:
        return f"derive {code} {cell} P{n}, then measure {rel}"
    lo, hi = _slot_band(defn, f"P{n}")
    hint = _key_helper_hint(p1.read_text(), params, defn, cell)
    return (
        f"copy {code}/{cell}_P1.yaml to {rel}, set permutation {code}-{n}-{cell} and edit "
        f"{hint} by hand so it draws {kd.expr} from {_num(lo)} to {_num(hi)} (derive finds no "
        "key helper), then measure it"
    )


def _passed(root: Path, code: str, cell: str, slot: str) -> bool:
    """True when the candidate's saved report says pass."""
    try:
        saved = json.loads((root / code / REPORTS / f"{cell}_{slot}.json").read_text())
    except (OSError, ValueError):
        return False
    return saved.get("status") == "pass"


def _after_pass(defn: Definition, defs: dict, cell: str, slot: str, root: Path) -> str:
    """measure's next on a pass, in SKILL order: P1 -> P2 -> P3 -> the composite on the cell
    -> the cell's rows. A slot file that exists is measured, never derived over."""
    code = defn.code
    if slot == "P1":
        return _slot_step(defn, cell, 2, root)
    if slot == "P2":
        return _slot_step(defn, cell, 3, root)
    if slot in ("P5", "P8"):
        return (
            f"{slot} is built from P1: assemble {code} --no-write, then assemble, build {code} "
            f"and check {code}"
        )
    comp = next((c for c in defn.composites if c.cell == cell), None)
    slots = ["P1", "P2", "P3"] + (["P7"] if comp else [])
    if slot == "P3" and comp is not None:
        rel = f"{code}/{cell}_P7.yaml"
        if (root / rel).exists():
            return f"measure {rel}"
        partner = defs.get(comp.partner)
        helper = partner.key_dial.helper_for(cell) if partner else None
        dial = f"{partner.key_dial.expr} {partner.key_dial.bad_side} " if partner else ""
        dial += f"{_num(partner.key_dial.line)}" if partner else ""
        move = f"{helper} (so {dial})" if helper else f"the helper that draws {dial}".strip()
        return (
            f"copy {code}/{cell}_P1.yaml to {rel}, set permutation {code}-7-{cell}, move "
            f"{comp.partner}'s key dial helper {move} to its bad side as in {comp.partner}'s own "
            f"{cell} P1, then measure {rel}"
        )
    for s in slots:
        if s != slot and not _passed(root, code, cell, s):
            return f"measure {code}/{cell}_{s}.yaml (no passing report yet)"
    return (
        f"{cell}'s {', '.join(slots)} pass: autotune {code} {cell} --slots <the slots you "
        f"repaired by hand> writes their header notes and returns the cell's rows (SKILL step "
        f"7); once every cell has its rows, write notes.md (step 9) before assemble {code} "
        f"--no-write (step 10)"
    )


# ---------------------------------------------------------------- derive


def _key_helper_hint(text: str, params: dict, defn: Definition, cell: str) -> str:
    """The helper an agent should edit by hand for the key dial."""
    for line in text.splitlines():
        m = re.match(r"^\s+(_\w+):.*#.*KEY DIAL", line, re.I)
        if m:
            return m.group(1)
    helpers = params.get("helpers") or {}
    try:
        dials = cells.list_dials(cell)
    except KeyError:
        dials = []
    for d in dials:
        if d["name"] in helpers and d["moves"].startswith(f"{defn.code}:"):
            return d["name"]
    return f"the helper that draws {defn.key_dial.expr}"


def _is_integer_leaf(leaf: dict) -> bool:
    def whole(v):
        return isinstance(v, int) and not isinstance(v, bool)

    if "uniform_int" in leaf:
        return True
    if "fixed" in leaf:
        return whole(leaf["fixed"])
    if "choice" in leaf:
        return all(whole(v) for v in leaf["choice"])
    return False


def _forces_shortfall(expr: str) -> bool:
    """True for an outcome selector that makes the screen projection run out, such as
    ``median_depletion_year() <= birth_year + 90``."""
    return "median_depletion_year()" in expr.replace(" ", "")


def _side_constraint(defn: Definition, slot: str) -> str:
    """The key dial held on the slot's side of the line: the bad side for P2, else healthy."""
    kd = defn.key_dial
    bad = {
        ("below", False): "<",
        ("below", True): "<=",
        ("above", False): ">",
        ("above", True): ">=",
    }
    good = {"<": ">=", "<=": ">", ">": "<=", ">=": "<"}
    op = bad[(kd.bad_side, kd.line_is_bad)]
    return f"{kd.expr} {op if slot == 'P2' else good[op]} {_num(kd.line)}"


def _compare(expr: str) -> tuple[str, str, float] | None:
    """``(side, op, number)`` of a constraint that compares one expression with a number, the
    expression first and without spaces: ``0.45 >= balance_ratio()`` gives
    ``("balance_ratio()", "<=", 0.45)``. None for anything else."""
    try:
        node = ast.parse(str(expr), mode="eval").body
    except SyntaxError:
        return None
    if not isinstance(node, ast.Compare) or len(node.ops) != 1:
        return None
    op = harness._OPS.get(type(node.ops[0]))
    left, right = node.left, node.comparators[0]
    lc, rc = harness._const(left), harness._const(right)
    if op is None or (lc is None) == (rc is None):
        return None
    if rc is not None:
        return harness._flat(ast.unparse(left)), op, rc
    return harness._flat(ast.unparse(right)), harness._FLIP[op], lc


def _same(a: str, b: str) -> bool:
    """Two constraints say the same thing (``x > 0.80`` and ``x > 0.8``; spaces ignored)."""
    ca, cb = _compare(a), _compare(b)
    if ca is not None and cb is not None:
        return ca == cb
    return harness._flat(a) == harness._flat(b)


def _toward(op: str) -> str:
    return "below" if op in ("<", "<=") else "above"


def _bounds_cause(cmp, cause, past: bool = False) -> bool:
    """True when ``cmp`` (a ``_compare`` result) bounds a cause's expression on the cause's
    side; with ``past``, only when it reaches further than the cause's own line (ES's P1
    ``savings_need_ratio() >= 0.55`` past its cause ``savings_need_ratio() > 0.45``)."""
    if cmp is None or cmp[0] != cause[0] or _toward(cmp[1]) != _toward(cause[1]):
        return False
    if not past:
        return True
    return cmp[2] > cause[2] if _toward(cause[1]) == "above" else cmp[2] < cause[2]


def _raise_selector(c: str, plan_age: float | None = None) -> str | None:
    """An outcome selector that runs the household out by an age (``<=`` or ``<``) with its
    age raised by ``harness.SELECTOR_STEP`` years, to the planning age at most (past it the
    selector holds for every draw: a household that lasts counts as running out a year after
    the planning age); None for any other constraint, or one already there."""
    m = harness._SELECTOR_AGE.search(c)
    if not m or m.group(1) not in ("<", "<="):
        return None
    old = float(m.group(3)) * (1 if m.group(2) == "+" else -1)
    age = old + harness.SELECTOR_STEP
    if plan_age is not None:
        age = min(age, plan_age)
    if age <= old:
        return None
    new = f"median_depletion_year() {m.group(1)} birth_year {'+' if age >= 0 else '-'} "
    return c[: m.start()] + new + _num(abs(age)) + c[m.end() :]


def _plan_age(params: dict) -> float | None:
    """The candidate's planning age (``planning_year - birth_year``, its median draw)."""
    ages = harness._try(feeders.series, params, "planning_year - birth_year", default=[])
    age = harness._p(ages, 50)
    return None if age is None else float(round(age))


def _derive_constraints(
    defn: Definition,
    defs: dict,
    cell: str,
    slot: str,
    params: dict,
    guards: dict,
    helper: str,
    plan_age: float | None = None,
) -> dict:
    """What derive does to P1's constraints: ``drop`` (constraint -> why), ``raise`` (P2:
    selector -> the selector 4 years later, to ``plan_age`` at most), ``isolation`` (other
    scenarios' isolation kept although it bounds the key dial or guards its helper), ``add``
    (the slot's side constraint, unless P1 already holds it) and ``selectors`` (none, kept,
    raised or dropped).

    It drops exactly: a constraint whose ``# guard`` comment names the key helper (as
    ``cells.make_candidate`` drops an overridden dial's guards); a bound on the key dial on its
    bad side (the cause on the dial, or P1's own band such as ``balance_ratio() <= 0.45``),
    which the slot's side constraint replaces; this definition's other cause constraints: on
    P3 every bound of a cause's expression on the cause's side, on P2 only those past the
    cause's own line (ES's ``savings_need_ratio() >= 0.55`` past ``> 0.45``: P2 is
    borderline); the other slot's side constraint; and on P3 the outcome selectors when the
    label expects the near miss to last. Another definition's isolation expression is always
    kept. ``selectors`` is none when P1 has no outcome selector."""
    kd = defn.key_dial
    side = _side_constraint(defn, slot)
    other_side = _side_constraint(defn, "P3" if slot == "P2" else "P2")
    dial = {harness._flat(kd.expr), helper}
    isolation = {e: o.code for o in defs.values() if o.code != defn.code for e in o.isolation}
    causes = [c for c in (_compare(x) for x in defn.cause) if c is not None]
    keep_selectors = slot == "P2" or "outcome_max" not in harness.targets(defn, cell, "P3")
    constraints = params.get("constraints") or []
    selectors = "kept" if any(_forces_shortfall(str(c)) for c in constraints) else "none"
    out = {"drop": {}, "raise": {}, "isolation": {}, "add": [side], "selectors": selectors}
    for c in constraints:
        text = str(c)
        cmp = _compare(text)
        named = cmp is not None and cmp[0] in dial
        if _same(text, side):
            out["add"] = []  # P1 already holds the slot's side: kept where it is
            continue
        owner = next((code for e, code in isolation.items() if _same(text, e)), None)
        if owner is not None:
            if named or helper in guards.get(text, ()):
                out["isolation"][text] = owner
            continue
        if slot == "P2" and any(_same(text, x) for x in defn.cause):
            continue  # a cause the template also has as a guard (EC: bridge_years() <= 1)
        if helper in guards.get(text, ()):
            out["drop"][text] = f"guard {helper}"
        elif _same(text, other_side):
            out["drop"][text] = f"the {'P3' if slot == 'P2' else 'P2'} side"
        elif named and _toward(cmp[1]) == kd.bad_side:
            out["drop"][text] = "the key dial on its bad side"
        elif slot == "P3" and any(_bounds_cause(cmp, k) for k in causes):
            out["drop"][text] = "cause"
        elif slot == "P2" and any(_bounds_cause(cmp, k, past=True) for k in causes):
            out["drop"][text] = "past a cause's line: P2 is borderline"
        elif _forces_shortfall(text) and not keep_selectors:
            out["drop"][text] = "outcome selector"
            out["selectors"] = "dropped"
        elif slot == "P2" and _raise_selector(text, plan_age):
            out["raise"][text] = _raise_selector(text, plan_age)
            out["selectors"] = "raised"
    return out


def _slot_band(defn: Definition, slot: str) -> tuple[float, float]:
    """The slot's band on the key dial: P3 ``key_dial.near_miss``; P2 within ``P2_WIDTH`` of
    the line on its bad side."""
    kd = defn.key_dial
    if slot == "P3":
        return float(kd.near_miss[0]), float(kd.near_miss[1])
    width = P2_WIDTH * abs(kd.line) or P2_WIDTH
    if kd.bad_side == "below":
        return kd.line - width, kd.line
    return kd.line, kd.line + width


def _snap_out(x: float, step: float, how) -> float:
    return feeders.snap(how(round(x / step, 9)) * step, step)


def _derive_band(
    defn: Definition, slot: str, params: dict, helper: str, leaf: dict, in_units: bool
) -> dict:
    """The key helper's new range for a P2 or P3: ``leaf``, ``band`` (its ``[lo, hi]``),
    ``dial`` (the band on the key dial), ``fit`` (``(a, b)`` of ``dial ~ a + b * helper`` when
    the helper is not in the dial's units, else None) and ``notes`` (for the header).

    The dial band: P3 is ``key_dial.near_miss``; P2 sits just past the line on its bad side.
    An integer helper gets whole numbers: on P2 the one whole number next to the line on the
    bad side (``{fixed: 61}`` under 62), on P3 the whole numbers in the band. A real one gets
    ``P2_WIDTH`` (5%) of the line, its near end held at least one step (``feeders.resolution``
    of P1's range) past P1's range, unless P1 already reaches the line. A helper in other
    units (an inferred one, UB's ``_ret_age``) gets the dial band mapped through
    ``feeders.fit`` over P1's draws, rounded outward to its step. A helper that draws a
    record field with a schema range (``_dial_claim_age`` for ``ss_age``, 62-70) stays inside
    that range (``harness._domain``)."""
    kd = defn.key_dial
    integer = _is_integer_leaf(leaf)
    info = harness._drawn(params, helper)
    p1 = (info["lo"], info["hi"]) if info else None
    step = 1.0 if integer else feeders.resolution(*p1, False) if p1 else None
    a, b = 0.0, 1.0
    if not in_units:
        line = feeders.fit(params, helper, kd.expr)
        if line is None:
            raise ToolError(
                f"{helper} does not move {kd.expr} in P1's draws, so derive cannot map the band",
                next=None,  # derive names the alternative (it knows the files)
            )
        a, b = line
    below = kd.bad_side == "below"
    dlo, dhi = _slot_band(defn, slot)
    hlo, hhi = sorted(((dlo - a) / b, (dhi - a) / b))
    up = below == (b > 0)  # raising the helper moves the dial from the bad side to the line
    notes = []
    domain = harness._domain(params, kd, helper) if in_units else None
    if domain is not None:
        held = (min(max(hlo, domain[0]), domain[1]), min(max(hhi, domain[0]), domain[1]))
        if held != (hlo, hhi):
            notes.append(f"held inside {kd.expr}'s record-schema range {_range(*domain)}")
            dlo, dhi = held
        hlo, hhi = held
    p1_text = "" if p1 is None else f"P1's {_range(*p1)}"
    if integer:
        if slot == "P2":
            at = (kd.line - a) / b
            v = math.floor(at + 1e-9) if up else math.ceil(at - 1e-9)
            if not kd.is_bad(a + b * v):
                v += -1 if up else 1
            lo = hi = int(v)
            if p1 is not None and p1 == (v, v):
                notes.append(f"P1 already draws only {v}, the whole number next to the line")
            else:
                notes.append("the whole number next to the line" + (f", not {p1_text}" * bool(p1)))
        else:
            lo, hi = math.ceil(hlo - 1e-9), math.floor(hhi + 1e-9)
            if lo > hi:
                lo = hi = round((hlo + hhi) / 2)
        new_leaf = {"fixed": lo} if lo == hi else {"uniform_int": [lo, hi]}
    else:
        if not in_units and step:
            hlo, hhi = _snap_out(hlo, step, math.floor), _snap_out(hhi, step, math.ceil)
        if slot == "P2":
            notes.append(f"within {P2_WIDTH:.0%} of the line")
        # P1 on the bad side within one step of the band: hold the band's near end one step
        # past P1's range (P1 on the healthy side, as in a planned template, needs nothing)
        if slot == "P2" and p1 is not None and step:
            if up and p1[0] < hhi and hlo < p1[1] + step:
                near = _snap_out(p1[1] + step, step, math.ceil)
                if near < hhi:
                    hlo = near
                    notes.append(f"held one step ({_num(step)}) past {p1_text}")
                else:
                    notes.append(f"{p1_text} ends within one step of the line, so they overlap")
            elif not up and p1[1] > hlo and hhi > p1[0] - step:
                near = _snap_out(p1[0] - step, step, math.floor)
                if near > hlo:
                    hhi = near
                    notes.append(f"held one step ({_num(step)}) past {p1_text}")
                else:
                    notes.append(f"{p1_text} ends within one step of the line, so they overlap")
        lo, hi = float(_num(hlo)), float(_num(hhi))
        new_leaf = {"fixed": lo} if lo == hi else {"uniform": [lo, hi]}
    return {
        "leaf": new_leaf,
        "band": [lo, hi],
        "dial": [float(_num(dlo)), float(_num(dhi))],
        "fit": None if in_units else (a, b),
        "notes": notes,
    }


_replace_constraint = edits.replace_constraint  # derive's constraint rewriting (edits.py)


def _write_slot(
    text: str,
    header: list[str],
    perm: str,
    helper: str,
    leaf: dict,
    drop,
    add,
    replace=None,
    comment: str | None = None,
) -> str:
    """A P1 text with a new header, permutation and helper leaf, the ``drop`` constraints
    removed, the ``replace`` ones (old -> new) rewritten in place and ``add`` appended. The
    helper line keeps its trailing comment unless ``comment`` replaces it. Every other line is
    P1's own."""
    replace = replace or {}
    _old_header, sections = cells._parse(text)
    out = [cells._comment_line(x) for x in header]
    for key, key_lines, entries in sections:
        key_lines = list(key_lines)
        if key == "permutation":
            key_lines[-1] = f"permutation: {perm}"
        if key == "helpers":
            entries = [
                _new_leaf(e, leaf, comment) if cells._entry_name(e) == helper else e
                for e in entries
            ]
        if key == "constraints":
            entries = [e for e in entries if cells._constraint(e) not in drop]
            entries = [
                _replace_constraint(e, replace[cells._constraint(e)])
                if cells._constraint(e) in replace
                else e
                for e in entries
            ]
            code = [cells._code(e)[0] for e in entries if cells._code(e)]
            indent = code[0][: len(code[0]) - len(code[0].lstrip())] if code else "  "
            if not code and key_lines[-1].strip() != "constraints:":
                key_lines[-1] = "constraints:"
            entries = entries + [[f"{indent}- {json.dumps(c)}"] for c in add]
        out += key_lines
        for e in entries:
            out += e
    result = "\n".join(out) + "\n"
    yaml.safe_load(result)
    return result


_new_leaf = edits.new_leaf  # derive's helper-line rewriting, shared with apply_ops


_NUMBER = re.compile(r"(?<![A-Za-z_0-9.])-?\d+(?:\.\d+)?")


def _stale_comment(text: str, helper: str, defn: Definition, slot: str, dial) -> str | None:
    """A new trailing comment for the moved helper's line when P1's names a number other than
    the key dial's line (a range or an age that no longer holds, as UB's ``# 58 rarely passes
    the windows`` on a ``{fixed: 65}``): ``# KEY DIAL (<CODE> <slot>): <expr> <band> (line
    <line>)``. None keeps P1's comment (``# EX key dial (line 62)``, or none)."""
    kd = defn.key_dial
    for line in text.splitlines():
        if re.match(rf"^\s+{re.escape(helper)}:", line):
            _code, comment = cells._split_comment(line)
            nums = [float(n) for n in _NUMBER.findall(comment)]
            if all(abs(n - kd.line) < 1e-9 for n in nums):
                return None
            lo, hi = dial
            band = _range(lo, hi)
            return f"# KEY DIAL ({defn.code} {slot}): {kd.expr} {band} (line {_num(kd.line)})"
    return None


def _derive_header(defn, cell, slot, perm, key, band, plan) -> list[str]:
    kd = defn.key_dial
    helper, n = key["helper"], slot[1]
    kind = "borderline" if slot == "P2" else "near miss"
    lines = [f"{perm}  {defn.id}, P{n} {kind}, derived from {cell}_P1.yaml by derive."]
    source = "key_dial.helper" if key["source"] == "definition" else "inferred from P1's draws"
    lo, hi = band["dial"]
    if slot == "P2":
        where = f"just {kd.bad_side} the {_num(kd.line)} line"
    else:
        where = f"near miss {_range(lo, hi)} on the healthy side of the {_num(kd.line)} line"
    notes = "; ".join(band["notes"])
    dial = f"Key dial: {helper} {cells.flow_leaf(band['leaf'])} ({source}), {where}"
    dial += f" ({notes})." if notes else "."
    if band["fit"] is not None:
        a, b = band["fit"]
        dial += (
            f" {helper} is not in {kd.expr}'s units: the band {kd.expr} {_range(lo, hi)} "
            f"is mapped through a fit over P1's draws ({kd.expr} ~ {a:.4g} + {b:.4g} x {helper})."
        )
    lines += _wrap(dial)
    for old, new in plan["raise"].items():
        ages = [float(harness._SELECTOR_AGE.search(c).group(3)) for c in (old, new)]
        capped = ages[1] - ages[0] < harness.SELECTOR_STEP
        lines += _wrap(
            f"Outcome selector raised by {_num(ages[1] - ages[0])} years so the outcome stays "
            f"marginal: {new} (P1: {old})" + (" (capped at the planning age)." if capped else ".")
        )
    if band.get("estimate"):
        lines += _wrap(band["estimate"])
    parts = [f"dropped {c} ({why})" for c, why in plan["drop"].items()]
    parts += [f"kept {c} ({code}'s isolation)" for c, code in plan["isolation"].items()]
    parts += [f"added {c}" for c in plan["add"]]
    sel = {
        "none": "Outcome selectors: none in P1.",
        "kept": "Outcome selectors: kept.",
        "raised": "Outcome selectors: raised.",
        "dropped": "Outcome selectors: dropped (the near miss must last).",
    }[plan["selectors"]]
    lines += _wrap("Constraints: " + "; ".join(parts + ["the rest as P1"]) + ". " + sel)
    return lines


@_tool
def derive(
    code: str,
    cell: str,
    slot: str,
    work: str | None = None,
    scenarios: str | None = None,
    overwrite: bool = False,
) -> dict:
    """Write a P2 (borderline) or P3 (near miss) draft from a cell's P1 by moving the key dial.

    Args:
        code: the scenario's two-letter code.
        cell: the cell, e.g. WS or PS-H.
        slot: P2 or P3.
        work, scenarios: the workspace root and definitions folder (defaults as for plan).
        overwrite: replace an existing P2/P3 file (default false: it is kept as it is).

    The cell's key-dial helper (key_dial.helper, else the P1 helper that tracks the dial) is
    redrawn: P2 just on the bad side of the line (an age one whole year past it; a ratio
    within about 5% of it, clear of P1's range), P3 from key_dial.near_miss. Bounds of the key
    dial on its bad side and guards of the helper are replaced by one constraint that holds
    the dial on the slot's side; other scenarios' isolation stays. P2 raises P1's outcome
    selector by 4 years; P3 drops this scenario's cause constraints, and drops the selectors
    when the label expects the near miss to last. An existing file is kept unless overwrite.
    Returns the file, the helper's new band, the constraints dropped, raised and added, and
    ops: those body edits as structured ops (DESIGN.md, "Structured edits"). Next: measure
    the file."""
    defn, defs = _definition(code, scenarios)
    cell = _cell(defn, cell)
    slot = harness._slot(slot)
    if slot not in ("P2", "P3"):
        raise ToolError(f"derive writes P2 or P3, not {slot}", next="write other slots by hand")
    root = workspace(work)
    folder = root / defn.code
    p1, out_path = folder / f"{cell}_P1.yaml", folder / f"{cell}_{slot}.yaml"
    if not p1.exists():
        raise ToolError(
            f"no {_rel(p1, root)}",
            next=f"plan {defn.code} or unpack {defn.code} first, then tune P1",
        )
    rel, p1_rel = _rel(out_path, root), _rel(p1, root)
    if out_path.exists() and not overwrite:
        return {
            "ok": True,
            "file": rel,
            "slot": slot,
            "status": "kept",
            "note": f"{rel} already exists, so derive kept it as it is",
            "next": f"measure {rel}",
        }
    text = p1.read_text()
    params = yaml.safe_load(text)
    if not isinstance(params, dict) or not isinstance(params.get("fields"), dict):
        raise ToolError(
            f"{_rel(p1, root)} is not a record_params mapping with fields",
            next="fix the YAML so it parses to helpers, fields and constraints",
        )
    kd = defn.key_dial
    perm = f"{defn.code}-{slot[1]}-{cell}"
    key = harness._key_helper(defn, cell, params)
    if key is None:
        hint = _key_helper_hint(text, params, defn, cell)
        named = kd.helper_for(cell)
        why = (
            f"{_rel(p1, root)} does not draw {named} (key_dial.helper)"
            if named
            else f"{defn.code}'s key_dial names no helper for {cell}"
        )
        lo, hi = _slot_band(defn, slot)
        raise ToolError(
            f"{why} and no drawn helper of P1 tracks {kd.expr} (|rho| >= {feeders.KEY_RHO}), "
            "so derive cannot move the key dial",
            next=(
                f"copy {_rel(p1, root)} to {rel}, set permutation {perm}, and edit {hint} by "
                f"hand so it draws {kd.expr} from {_num(lo)} to {_num(hi)}"
            ),
        )
    helper = key["helper"]
    leaf = (params.get("helpers") or {}).get(helper)
    drawn_kinds = {"uniform", "uniform_int", "fixed", "choice"}
    if not isinstance(leaf, dict) or not drawn_kinds & set(leaf):
        why = f"{helper} is computed, not drawn"
        raise ToolError(
            f"helper {helper} is computed ({leaf!r}), not drawn",
            next=_alternative(text, params, defn, cell, slot, helper, rel, perm, p1_rel, why),
        )
    in_units = harness._in_units(params, kd, helper)
    try:
        band = _derive_band(defn, slot, params, helper, leaf, in_units)
    except ToolError as e:
        if e.next is not None:
            raise
        why = f"{helper} does not move {kd.expr} in P1's draws"
        alt = _alternative(text, params, defn, cell, slot, helper, rel, perm, p1_rel, why)
        raise ToolError(str(e), next=alt) from e
    plan = _derive_constraints(
        defn, defs, cell, slot, params, harness._guards(p1), helper, _plan_age(params)
    )
    engine = _engine()

    def comment_for(b: dict) -> str | None:
        drawn = b["band"] if b["fit"] is None else b["dial"]  # what the written helper draws
        return _stale_comment(text, helper, defn, slot, drawn)

    def draft(b: dict) -> str:
        header = _derive_header(defn, cell, slot, perm, key, b, plan)
        drop, add, raised = set(plan["drop"]), plan["add"], plan["raise"]
        return _write_slot(text, header, perm, helper, b["leaf"], drop, add, raised, comment_for(b))

    def quick(b: dict) -> dict:
        return harness.quick_rates(yaml.safe_load(draft(b)), defn, engine, **QUICK)

    tried = [(band, quick(band))]
    if not tried[0][1]["draws"]:
        source = "key_dial.helper" if key["source"] == "definition" else "inferred from P1"
        raise ToolError(
            f"no draw of the derived {slot} passes its constraints: {helper} "
            f"{cells.flow_leaf(band['leaf'])} ({source}) "
            f"with P1's other helpers (derive's quick sample, {QUICK['draws']} draws x "
            f"{len(QUICK['seeds'])} seeds); nothing was written",
            next=_alternative(text, params, defn, cell, slot, helper, rel, perm, p1_rel),
        )
    if slot == "P2" and (tried[0][1]["fire"] or 0) < P2_KEEP:
        for k in range(1, P2_DEEPER + 1):
            deeper = _deeper_band(defn, params, helper, leaf, band, k)
            if deeper is None:
                break
            tried.append((deeper, quick(deeper)))
            if (tried[-1][1]["fire"] or 0) >= P2_KEEP:
                break
    band, est = _pick_p2(tried) if slot == "P2" else tried[0]
    band["estimate"] = _estimate_note(tried, band, est, engine)
    result = draft(band)
    out_path.write_text(result)
    out = {"ok": True, "file": rel, "slot": slot, "status": "written", "helper": helper}
    out.update(source=key["source"], band=band["band"])
    if band["fit"] is not None:
        out["dial_band"] = band["dial"]
    out["fire_estimate"] = est["fire"]
    out["acceptance_estimate"] = est["acceptance"]
    if band is not tried[0][0]:
        out["deeper"] = band["steps"]
    out.update(dropped=list(plan["drop"]), added=plan["add"])
    if plan["raise"]:
        out["raised"] = list(plan["raise"].values())
    if plan["isolation"]:
        out["kept_isolation"] = list(plan["isolation"])
    out["outcome_selectors"] = plan["selectors"]
    held = [str(c) for c in params.get("constraints") or []]
    out["ops"] = _derive_ops(helper, band["leaf"], comment_for(band), plan, held)
    out["next"] = f"measure {rel}"
    return out


def _derive_ops(
    helper: str, leaf: dict, comment: str | None, plan: dict, held: list[str]
) -> list[dict]:
    """The body edits derive made to P1 (DESIGN.md, "Structured edits"): the helper's new
    leaf (with its new comment when P1's was stale), then the constraints dropped, raised and
    added (a dropped one once per line of P1, ``held``, that holds it). ``edits.apply_ops``
    makes the same body from P1; the header and the permutation are derive's own rewrite,
    not ops."""
    ops = [{"op": "set", "name": helper, "spec": leaf}]
    if comment is not None:
        ops[0]["comment"] = comment
    ops += [
        {"op": "delete_constraint", "expr": c} for c in plan["drop"] for _ in range(held.count(c))
    ]
    ops += [{"op": "replace_constraint", "old": o, "new": n} for o, n in plan["raise"].items()]
    ops += [{"op": "add_constraint", "expr": c} for c in plan["add"]]
    return ops


def _deeper_band(defn: Definition, params: dict, helper: str, leaf: dict, band: dict, k: int):
    """P2's band moved ``k`` steps further to the bad side: ``k`` whole numbers for an integer
    helper, ``k`` band widths for a real one (in the helper's own direction, from its fit when
    it is in other units), never past P1's near end. A ``_derive_band`` dict, or None."""
    kd = defn.key_dial
    lo, hi = band["band"]
    a, b = band["fit"] or (0.0, 1.0)
    sign = -1 if (kd.bad_side == "below") == (b > 0) else 1  # the helper's way to the bad side
    integer = _is_integer_leaf(leaf)
    d = sign * k * (1 if integer else (hi - lo) or abs(lo) * P2_WIDTH or P2_WIDTH)
    nlo, nhi = lo + d, hi + d
    info = harness._drawn(params, helper)
    if info is not None:
        near = info["hi"] if sign < 0 else info["lo"]
        if (sign < 0 and nlo < near) or (sign > 0 and nhi > near):
            return None
    domain = harness._domain(params, kd, helper) if band["fit"] is None else None
    if domain is not None and (nlo < domain[0] or nhi > domain[1]):
        return None  # past the record schema's range of the field the helper draws
    if integer:
        nlo, nhi = int(round(nlo)), int(round(nhi))
        new_leaf = {"fixed": nlo} if nlo == nhi else {"uniform_int": [nlo, nhi]}
    else:
        nlo, nhi = float(_num(nlo)), float(_num(nhi))
        new_leaf = {"fixed": nlo} if nlo == nhi else {"uniform": [nlo, nhi]}
    dlo, dhi = sorted((a + b * nlo, a + b * nhi))
    unit = "whole year" if integer else "band width"
    plural = "s" if k > 1 else ""
    note = f"{k} {unit}{plural} deeper than next to the line, from the fire estimate below"
    return {
        "leaf": new_leaf,
        "band": [nlo, nhi],
        "dial": [float(_num(dlo)), float(_num(dhi))],
        "fit": band["fit"],
        "notes": [note],
        "steps": k,
    }


def _pick_p2(tried: list) -> tuple[dict, dict]:
    """The P2 band to write: of the bands tried, those with a quick acceptance of at least
    the target and a fire inside 0.30-0.85, the one whose fire is closest to
    ``harness.P2_AIM``; the band next to the line when none is."""
    floor = harness.COMMON_TARGETS["acceptance_min"]
    lo, hi = harness.DEFAULT_TARGETS["P2"]["fire_min"], 0.85
    ok = [
        (b, r)
        for b, r in tried
        if r["fire"] is not None and r["acceptance"] >= floor and lo <= r["fire"] <= hi
    ]
    if not ok:
        return tried[0]
    return min(ok, key=lambda br: abs(br[1]["fire"] - harness.P2_AIM))


def _estimate_note(tried: list, band: dict, est: dict, engine: Engine) -> str:
    n = f"{QUICK['draws']} draws x {len(QUICK['seeds'])} seeds, {engine.name} {engine.version}"
    text = (
        f"Fire estimate (derive's quick sample, {n}): {_num(est['fire'])} at "
        f"{cells.flow_leaf(band['leaf'])}, acceptance {_num(est['acceptance'])}"
    )
    first, r0 = tried[0]
    if band is not first:
        text += (
            f"; next to the line ({cells.flow_leaf(first['leaf'])}) it was "
            f"{_num(r0['fire'])}, so P2 sits deeper, where its fire is inside P2's fire "
            "target (0.30-0.90, the harness default) with margin"
        )
    elif len(tried) > 1:
        fires = ", ".join(_num(r["fire"]) if r["fire"] is not None else "n/a" for _b, r in tried)
        text += (
            f"; deeper bands gave {fires.split(', ', 1)[1]}, none with a fire in 0.30-0.85 "
            "(P2's fire target 0.30-0.90, with margin)"
        )
    return text + "."


def _alternative(text, params, defn, cell, slot, helper, rel, perm, p1rel, why=None) -> str:
    """derive's next when no draw passes the derived file: P1's other KEY DIAL helper (one
    whose comment names its line, as UB's ``_fund ... (line ~0.985)``) set by hand, P2
    within P2_WIDTH of that line on P1's side, P3 P3_NEAR past it on the other side;
    without one, a stop."""
    for line in text.splitlines():
        m = _KEY_LINE.match(line)
        if not m or m.group(1) == helper:
            continue
        name, kline = m.group(1), float(m.group(2))
        info = harness._drawn(params, name)
        if info is None or kline == 0:
            continue
        below = (info["lo"] + info["hi"]) / 2 < kline  # P1 sits under the line
        if slot == "P2":
            lo, hi = sorted((kline * (1 - P2_WIDTH if below else 1 + P2_WIDTH), kline))
            where = f"within {P2_WIDTH:.0%} of it on P1's side"
        else:
            a, b = (1 + P3_NEAR[0], 1 + P3_NEAR[1]) if below else (1 - P3_NEAR[1], 1 - P3_NEAR[0])
            lo, hi = kline * a, kline * b
            where = f"{P3_NEAR[0]:.0%} to {P3_NEAR[1]:.0%} past it on the other side"
        step = feeders.resolution(info["lo"], info["hi"], info["integer"])
        lo, hi = _snap_out(lo, step, math.ceil), _snap_out(hi, step, math.floor)
        span = _range(lo, hi)
        return (
            f"copy {p1rel} to {rel}, set permutation {perm}, set {name} to {span} (P1's KEY "
            f"DIAL helper, line {_num(kline)}; {slot}: {where}), then measure {rel}"
        )
    why = why or f"no draw passes with {helper} where the key dial needs it"
    return (
        f"stop rule 3 for {cell} {slot}: {why}, and P1 marks no other KEY DIAL helper with a "
        "line; report it to the owner"
    )


# ---------------------------------------------------------------- assemble


def _refresh(template: str, current: str | None, code: str) -> tuple[str, list, list]:
    """The template with every other scenario's block taken from the current catalog (so an
    older notes.md cannot undo another scenario's change), the keys refreshed, and the current
    catalog's other blocks the template lacks."""
    if current is None:
        return template, [], []
    cur = _blocks(current)
    seen = set(_marker_keys(template))
    refreshed = []

    def sub(m):
        key = _block_key(m.group(1))
        if key is None or key[:2] == code:
            return m.group(0)
        seen.add(key)
        if key in cur and cur[key] != m.group(1):
            refreshed.append(key)
            return "```yaml\n" + cur[key] + "```"
        return m.group(0)

    text = catalog.FENCE.sub(sub, template)
    lacking = [
        k
        for k in cur
        if k[:2] != code and k not in seen and not ("-7-" in k and k[:2] + "-7" in seen)
    ]
    return text, refreshed, lacking


_NOT_BUILT = re.compile(
    r"<!--\s*NOT BUILT ([A-Z]{2}) ([A-Z]{2}(?:-[A-Z]+)?)\s*:?\s*(.*?)\s*-->", re.S
)


def _drop_keys(drop, code: str) -> list[str]:
    """Block keys from assemble's ``drop``: a list or a comma-separated string of
    ``CODE:CELL`` (``LB:WS``, also ``LB WS`` or just ``WS``) or ``CODE-7-CELL`` items."""
    items = [drop] if isinstance(drop, str) else list(drop or [])
    out = []
    for item in items:
        for part in str(item).split(","):
            t = " ".join(part.strip().upper().split())
            if not t:
                continue
            comp = re.fullmatch(r"([A-Z]{2})[\s:-]+P?7[\s:-]+([A-Z]{2}(?:-[A-Z]+)?)", t)
            cell = re.fullmatch(r"(?:([A-Z]{2})\s*[\s:]\s*)?([A-Z]{2}(?:-[A-Z]+)?)", t)
            if comp:
                out.append(f"{comp.group(1)}-7-{comp.group(2)}")
            elif cell:
                out.append(f"{cell.group(1) or code} {cell.group(2)}")
            else:
                raise ToolError(
                    f"drop {part.strip()!r}: not a block name",
                    next=f"name blocks as {code}:<CELL> (such as {code}:WS) or {code}-7-<CELL>",
                )
    return out


def _lost(template: str, current: str | None, defn: Definition) -> dict[str, str]:
    """The code's blocks the current catalog holds and the template would drop: block key ->
    why (notes.md marks the cell NOT BUILT, or has no marker or block for it)."""
    if current is None:
        return {}
    code = defn.code
    markers = set(_marker_keys(template))
    kept = {k for k in _blocks(template) if k[:2] == code}
    not_built = {f"{m.group(1)} {m.group(2)}": m.group(3) for m in _NOT_BUILT.finditer(template)}
    out = {}
    for k in _blocks(current):
        if k[:2] != code or k in markers or k in kept or ("-7-" in k and f"{code}-7" in markers):
            continue
        why = not_built.get(k)
        out[k] = f"notes.md marks it NOT BUILT: {why}" if why else "notes.md has no marker for it"
    return out


def _lost_specs(defn: Definition, key: str) -> list[str]:
    """The spec ids build stops making when a block is dropped."""
    if "-7-" in key:
        return [key]
    cell = key.split()[1]
    slots = _slot_plan(defn).get(cell, ["P1", "P2", "P3", "P8"])
    return [f"{defn.code}-{s[1]}-{cell}" for s in slots]


@_tool
def assemble(
    code: str,
    work: str | None = None,
    scenarios: str | None = None,
    write: bool = True,
    drop: list[str] | str | None = None,
) -> dict:
    """Write the scenario's catalog file from its workspace (notes.md plus the candidates).

    Args:
        code: the scenario's two-letter code.
        work, scenarios: the workspace root and definitions folder (defaults as for plan).
        write: false only previews (reports what would change, writes nothing).
        drop: committed blocks of this code to remove on purpose, such as ["LB:WS"] (CLI
            --drop LB:WS). Without it, a block the catalog holds that notes.md marks NOT BUILT
            or lacks is an error, never dropped silently.

    Fills each marker in work/<CODE>/notes.md with its block, built from the candidates and
    the definition, and writes skills/retirement-scenario-synth/references/<catalog> (the
    definition's catalog, default <id>.md). Other scenarios' blocks are taken from the current
    catalog file. Returns status (unchanged, changed or new), the blocks that changed,
    prose_changed (true when the text outside the blocks changed, and for a new catalog) and
    next: build the code. An error names the block or candidate at fault."""
    defn, defs = _definition(code, scenarios)
    root = workspace(work)
    notes = root / defn.code / NOTES
    if not notes.exists():
        raise ToolError(
            f"no {_rel(notes, root)}",
            next=f"plan {defn.code} (a new scenario) or unpack {defn.code} (an existing one)",
        )
    template = notes.read_text()
    mine = [k for k in _marker_keys(template) if k[:2] == defn.code]
    target = REFERENCES / defn.catalog_file()
    current = target.read_text() if target.exists() else None
    not_built = [m.group(2) for m in _NOT_BUILT.finditer(template) if m.group(1) == defn.code]
    committed = [k for k in _blocks(current or "") if k[:2] == defn.code]
    if not mine and not_built and not committed:
        raise ToolError(
            f"{_rel(notes, root)} marks every {defn.code} cell NOT BUILT "
            f"({', '.join(not_built)}): there is no block to assemble and no spec to build",
            next=(
                "stop: skip assemble, build and check (steps 11-13) and report each cell's "
                "rows and its NOT BUILT reason (step 14)"
            ),
        )
    if not mine and not not_built:
        raise ToolError(
            f"{_rel(notes, root)} has no <!-- BLOCK {defn.code} CELL --> marker",
            next="add one marker per cell, as plan writes them",
        )
    todo = _prose_todo(root, defn, mine)
    if todo:
        raise ToolError(
            f"{', '.join(todo)} still hold a header line marked {PROSE_TODO}, which would go "
            "into the catalog as it is",
            next="write those lines in words (SKILL step 8), then assemble again",
        )
    template, refreshed, lacking = _refresh(template, current, defn.code)
    if lacking:
        raise ToolError(
            f"{_rel(target)} holds blocks that {_rel(notes, root)} lacks: {', '.join(lacking)}",
            next="copy those blocks (with their prose) into notes.md, then assemble again",
        )
    lost = _lost(template, current, defn)
    dropping = _drop_keys(drop, defn.code)
    unasked = [k for k in lost if k not in dropping]
    if unasked:
        what = "; ".join(
            f"{k} ({lost[k]}): build would stop making {', '.join(_lost_specs(defn, k))}"
            for k in unasked
        )
        names = [k.replace(" ", ":") for k in unasked]
        keep = " and ".join(
            f"<!-- BLOCK {k} -->" if "-7-" not in k else f"<!-- COMPOSITE {k[:2]} -->"
            for k in unasked
        )
        raise ToolError(
            f"{_rel(target)} holds committed blocks that assembling would drop: {what}",
            next=(
                f"to keep them, put {keep} back in {_rel(notes, root)} (in place of the NOT "
                f"BUILT comment) and assemble again; to remove them on purpose, assemble "
                f"{defn.code} with drop {json.dumps(names)} (CLI: --drop {','.join(names)})"
            ),
        )
    try:
        text = catalog.assemble(template, root, defs)
    except catalog.CatalogError as e:
        raise ToolError(
            str(e), next="create or fix the candidate it names (derive writes P2 and P3)"
        ) from e
    status = "new" if current is None else "unchanged" if text == current else "changed"
    if write and status != "unchanged":
        target.write_text(text)
    old, new = _blocks(current or ""), _blocks(text)
    out = {"ok": True, "catalog": _rel(target), "status": status}
    out["written"] = write and status != "unchanged"
    out["blocks_changed"] = sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
    prose = [catalog.FENCE.sub("", x) for x in (current or "", text)]
    out["prose_changed"] = prose[0] != prose[1]  # a new catalog's prose is all new
    if refreshed:
        out["refreshed"] = refreshed
    if lost:
        out["dropped"] = sorted(lost)
    unused = [k for k in dropping if k not in lost]
    if unused:
        out["drop_unused"] = unused
    preview = not write and status != "unchanged"
    if preview and dropping:
        names = [k.replace(" ", ":") for k in dropping]
        out["next"] = (
            f"assemble {defn.code} with write and drop {json.dumps(names)} to save it (CLI: "
            f"--drop {','.join(names)})"
        )
    else:
        out["next"] = (
            f"assemble {defn.code} with write to save it" if preview else f"build {defn.code}"
        )
    return out


def _prose_todo(root: Path, defn: Definition, keys: list[str]) -> list[str]:
    """The candidates the markers ``keys`` assemble whose header still has a line autotune
    marked PROSE_TODO (the household in words), as workspace paths."""
    files = []
    for key in keys:
        if "-7" in key:
            cells_ = [key.split("-7-", 1)[1]] if "-7-" in key else [c.cell for c in defn.composites]
            files += [root / defn.code / f"{c}_P7.yaml" for c in cells_]
        else:
            cell = key.split(" ", 1)[1]
            files += [root / defn.code / f"{cell}_P{n}.yaml" for n in (1, 2, 3)]
    out = []
    for path in files:
        try:
            lines = path.read_text().splitlines()
        except OSError:
            continue
        head = itertools.takewhile(lambda x: not x.strip() or x.lstrip().startswith("#"), lines)
        if any(PROSE_TODO in x for x in head):
            out.append(_rel(path, root))
    return out


# ---------------------------------------------------------------- autotune


@_tool
def autotune(
    code: str,
    cell: str,
    slots: list[str] | None = None,
    max_rounds: int = 8,
    draws: int = 80,
    work: str | None = None,
    scenarios: str | None = None,
    overwrite: bool = False,
) -> dict:
    """Tune one cell's candidates in code: the measure -> next_edits loop of SKILL step 5.

    Args:
        code: the scenario's two-letter code.
        cell: the cell, e.g. WS or PS-H.
        slots: the slots to tune, from P1, P2, P3 and P7, as a list or a comma-separated
            string such as "P2,P3". Default (left out): P1, P2 and P3, plus P7 on a
            composite's cell.
        max_rounds: stop rule 1's limit, rounds (measures after the first) per slot, the
            round lines already in the file's header included (default 8).
        draws: records drawn per seed for each measure, over seeds 1-3 (default 80).
        work, scenarios: the workspace root and definitions folder (defaults as for plan).
        overwrite: derive P2 and P3 (and copy P7) afresh even when the file exists and
            autotune did not write it (default false: such a file is measured as it is).

    A plan-written P1 first gets step 6 (the key helper on its bad side, the causes) and the
    guard deletes sample names. Then each slot is measured and next_edits[0]'s first option
    applied, round by round (the second option when the or-rule says), until it passes or a
    stop rule of SKILL.md ends it; P2 and P3 are derived from P1 and P7 copied from it unless
    the file exists. Each round adds a "# Round n (Px): ..." header line; a passing file it
    edited gets its header notes (a Household line marked TODO prose is left to you), a slot
    it could not build the line "# NOT BUILT: <reason>". Returns rows (per slot: status pass,
    not_built with its reason, or not_reached; rounds, fire, outcome, acceptance, leaks,
    rides_along, report), prose (the header lines to write), log (every round, in
    <CODE>/reports/<CELL>_autotune.json) and next."""
    from . import autotune as tuner

    return tuner.run(code, cell, slots, max_rounds, draws, work, scenarios, overwrite)


# ---------------------------------------------------------------- build


@_tool
def build(code: str) -> dict:
    """Build and validate the code's range specs from the catalog (other specs untouched).

    Args:
        code: the scenario's two-letter code (or a claims.md claim code).

    Runs the range builder for this code only (benchmark/ranges/build.py --only CODE): writes
    benchmark/ranges/specs/<CODE>-<n>-<CELL>.md, _record_params.yaml and _label.yaml, updates
    the code's rows of manifest.csv, and runs check_output.py on each spec. Returns specs
    (id -> pass or fail), folder (where they are: <folder>/<id>.md, <id>_record_params.yaml
    and <id>_label.yaml), the validator output of failures, and skipped cells with no
    catalog block. Next: check the code with the light checker."""
    from benchmark.ranges import build as builder

    code = str(code).strip().upper()
    lines: list[str] = []
    try:
        result = builder.build_specs(only=code, echo=lines.append)
    except DefinitionError as e:
        raise ToolError(str(e), next="fix that definition file, then lint_definition it") from e
    except ValueError as e:
        raise ToolError(
            str(e),
            next=(
                "stop and report: build reads only benchmark/scenarios/, where the owner puts "
                "the definition (SKILL step 12)"
            ),
        ) from e
    rows = result["rows"]
    if not rows:
        raise ToolError(
            f"no catalog block for {code}, so no spec was built",
            next=f"assemble {code} first",
        )
    failed = {p: out.strip().splitlines()[:4] for p, out in result["output"].items()}
    specs = {r["permutation"]: r["validator"] for r in rows}
    out = {"ok": result["failures"] == 0, "code": code, "built": len(rows), "specs": specs}
    out["folder"] = _rel(SPECS)
    bad = {p: v for p, v in failed.items() if specs.get(p) == "fail"}
    warned = {p: v for p, v in failed.items() if specs.get(p) == "pass"}
    if bad:
        out["failed"] = bad
    if warned:
        out["warned"] = warned
    if result["skipped"]:
        out["skipped"] = result["skipped"]
    out["next"] = (
        f"check {code}"
        if out["ok"]
        else "fix what the validator names in the catalog block (via the candidates), then "
        f"assemble and build {code} again"
    )
    return out


# ---------------------------------------------------------------- check


def _checker():
    """The light checker's run module, reloaded when a definition changed since it was
    imported (its tests are built from the definitions at import)."""
    from benchmark.mccheck_lite import run, signatures

    def dumps(defs):
        return {c: d.model_dump(mode="json") for c, d in defs.items()}

    if dumps(scenario_definition.load_all()) != dumps(signatures.DEFINITIONS):
        importlib.reload(signatures)
        run = importlib.reload(run)
    return run


def _spec_ids(code: str) -> list[str]:
    """The code's built spec ids, in manifest order (then any other by name)."""
    ids = sorted(p.name[: -len("_label.yaml")] for p in SPECS.glob(f"{code}-*_label.yaml"))
    order = []
    if MANIFEST.exists():
        order = [line.split(",")[0] for line in MANIFEST.read_text().splitlines()[1:]]
    rank = {pid: i for i, pid in enumerate(order)}
    return sorted(ids, key=lambda pid: (rank.get(pid, len(rank)), pid))


def _candidate_for(pid: str) -> str:
    """The file to measure for a built spec: its workspace candidate for P1, P2, P3 and P7
    (``LB/WS_P2.yaml``), else the built spec itself."""
    parts = pid.split("-", 2)
    if len(parts) == 3 and parts[1] in ("1", "2", "3", "7"):
        return f"{parts[0]}/{parts[2]}_P{parts[1]}.yaml"
    return f"benchmark/ranges/specs/{pid}_record_params.yaml"


def _spec_metrics(pid: str, draws: int, engine: Engine, heir_rate: float) -> dict:
    """success_probability and net_to_heir p50 over the checker's own draws of a spec."""
    params = yaml.safe_load((SPECS / f"{pid}_record_params.yaml").read_text())
    records, _attempts, _fails = sampler.sample(params, draws, zlib.crc32(pid.encode()))
    rows = []
    for values, hidden in records:
        rec = _filled(values, hidden)
        try:
            rows.append(metrics.record_metrics(rec, engine.evaluate(rec), engine, heir_rate))
        except Exception:  # noqa: BLE001 - a record the engine cannot project is left out
            continue
    summary = metrics.summarize(rows) if rows else {}
    p50 = {k: (summary.get(k) or {}).get("p50") for k in ("success_probability", "net_to_heir")}
    return {
        "success_p50": _round(p50["success_probability"]),
        "net_to_heir_p50": None if p50["net_to_heir"] is None else round(p50["net_to_heir"]),
    }


@_tool
def check(code: str, draws: int = 50) -> dict:
    """Run the light checker over the code's built specs, with a metrics summary per spec.

    Args:
        code: the scenario's two-letter code (its specs must be built: run build first).
        draws: records drawn per spec (default 50, as the committed checker results).

    Returns one row per spec: verdict (ok, weak, fails, too clear, no draws), fire (the
    primary's fire rate; P8 adds needs_data), notes (narrow ranges, and "unexpected" tests:
    any test the spec's label does not list that fires in 30% or more of draws, such as a
    side test measure reports under rides_along or a P1 secondary measure allows on P2 and
    P3; notes never change the verdict), success_p50 and net_to_heir_p50 from the configured
    engine; then summary and ok (true when every verdict is ok). Its fire comes from one
    seed's draws, measure's from three, so the two can differ by sampling alone. For a spec
    that is not ok, measure its candidate in the workspace and follow next_moves."""
    code = str(code).strip().upper()
    ids = _spec_ids(code)
    if not ids:
        raise ToolError(f"no built spec {code}-* in {_rel(SPECS)}", next=f"build {code} first")
    run = _checker()
    defs = scenario_definition.load_all()
    heir = defs[code].heir_rate if code in defs else metrics.HEIR_RATE
    engine = _engine()
    rows, bad = [], []
    for pid in ids:
        r = run.check_spec(pid, int(draws))
        prim = r["primaries"]
        row = {"spec": pid, "verdict": r["verdict"]}
        row["fire"] = min((r["fire_rates"].get(p, 0.0) for p in prim), default=None)
        if r["slot"] == "P8":
            row["needs_data"] = min((r["needs_data_rates"].get(p, 0.0) for p in prim), default=None)
        notes = r["notes"]
        row["notes"] = notes if len(notes) <= NOTE_CHARS else notes[: NOTE_CHARS - 3] + "..."
        row.update(_spec_metrics(pid, int(draws), engine, heir))
        rows.append(row)
        if r["verdict"] != "ok":
            bad.append(pid)
    summary = {"specs": len(rows), "ok": len(rows) - len(bad), "not_ok": bad}
    out = {"ok": not bad, "code": code, "engine": f"{engine.name} {engine.version}"}
    out.update(specs=rows, summary=summary)
    out["next"] = (
        "done: the specs pass the light checker"
        if not bad
        else f"measure {_candidate_for(bad[0])} and follow its next_moves"
    )
    return out


# ---------------------------------------------------------------- registry

TOOLS = {
    "lint_definition": lint_definition,
    "plan": plan,
    "unpack": unpack,
    "sample": sample,
    "measure": measure,
    "derive": derive,
    "autotune": autotune,
    "assemble": assemble,
    "build": build,
    "check": check,
}
