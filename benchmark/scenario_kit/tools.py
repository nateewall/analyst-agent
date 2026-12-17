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

import functools
import importlib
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

from . import catalog, cells, harness, metrics, rules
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
NOTE_CHARS = 200  # check(): notes longer than this are cut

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


def _definition(code: str, scenarios) -> tuple[Definition, dict[str, Definition]]:
    code = str(code).strip().upper()
    defs = _defs(scenarios)
    if code not in defs:
        where = _rel(scenarios_dir(scenarios))
        raise ToolError(
            f"no definition {code} in {where} (defined: {', '.join(defs) or 'none'})",
            next=f"write {where}/{code}.yaml and lint_definition it",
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
def lint_definition(code_or_path: str, scenarios: str | None = None) -> dict:
    """Check a scenario definition (benchmark/scenarios/<CODE>.yaml) for errors and warnings.

    Args:
        code_or_path: a two-letter code such as "LB" (its file in the scenarios folder) or the
            path of a definition YAML file.
        scenarios: the definitions folder (default benchmark/scenarios); the definition is
            checked against the others there.

    Returns ok (true when there are no errors), errors and warnings, each a sentence that
    names the key at fault. Fix every error in the YAML file and lint again; warnings may
    stay. When ok, run plan (a new scenario) or unpack (one already in a catalog)."""
    folder = scenarios_dir(scenarios)
    text = str(code_or_path).strip()
    if _CODE.fullmatch(text):
        path = folder / f"{text.upper()}.yaml"
    else:
        path = _resolve(text, workspace())
    if not path.exists():
        raise ToolError(f"no definition file {_rel(path)}", next="pass a code or a YAML path")
    result = scenario_definition.lint_path(path, dir=folder)
    try:
        code = scenario_definition.load_definition(path).code
    except DefinitionError:
        code = None
    ok = not result["errors"]
    if ok and code:
        nxt = f"plan {code} (a new scenario) or unpack {code} (one already in a catalog)"
    else:
        nxt = "fix each error in the definition file, then lint it again"
    out = {"ok": ok, "definition": _rel(path), "code": code}
    return {**out, "errors": result["errors"], "warnings": result["warnings"], "next": nxt}


# ---------------------------------------------------------------- plan


def _p1_header(defn: Definition, cell: str, persona: str) -> list[str]:
    kd = defn.key_dial
    lo, hi = kd.near_miss
    side = f"{kd.bad_side} {_num(kd.line)}" + (
        " (the line itself is bad)" if kd.line_is_bad else ""
    )
    dial = (
        f"KEY DIAL: {kd.expr} {side}; healthy {_num(kd.healthy)}, near miss {_num(lo)}-{_num(hi)}"
    )
    dial += f"; helper {kd.helper}." if kd.helper else "."
    lines = [
        f"{defn.code}-1-{cell}  {defn.id}, {persona.replace('_', ' ')}, P1 textbook. Drafted by "
        f"plan from the {cells.base_cell(cell)} cell template."
    ]
    lines += _wrap(defn.summary)
    lines += _wrap(dial)
    lines += _wrap(
        "Every dial still sits in its healthy band. Move the key dial to its bad side, add the "
        "cause as a constraint (and an outcome selector if measure asks for one), then measure "
        "this file. Keep these comments as tuning notes: they go into the catalog."
    )
    return lines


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
    dial sits on its bad side, then measure it."""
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
    for cell in defn.cells:
        path = folder / f"{cell}_P1.yaml"
        if cell in in_catalog:
            continue
        if path.exists():
            kept.append(_rel(path, root))
            continue
        persona = catalog.cell_persona(defn, cell)
        text = cells.make_candidate(
            cell,
            header_lines=_p1_header(defn, cell, persona),
            permutation=f"{defn.code}-1-{cell}",
            claim=defn.id,
            persona=persona,
        )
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
    helper = kd.helper or "the helper that draws it"
    out.update(written=written, kept=kept)
    if held is not None and not written:
        out["next"] = f"unpack {defn.code}"
        return out
    out["next"] = (
        f"in each new {defn.code}/<CELL>_P1.yaml set {helper} so {kd.expr} sits "
        f"{kd.bad_side} {_num(kd.line)}, add the cause as a constraint, then measure the file; "
        "when P1 passes, derive P2 and P3"
        + (", and write <CELL>_P7.yaml for each composite" if defn.composites else "")
    )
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
    candidate misses; measure decides pass or fail."""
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
    worst = sorted(failures.items(), key=lambda kv: -kv[1])[:3]
    out = {"ok": bool(records), "candidate": _rel(p, root), "code": code, "cell": cell}
    out["acceptance"] = round(acceptance, 3)
    out["rejected_by"] = {c: round(k / attempts, 3) for c, k in worst} if attempts else {}
    out["records"] = rows
    out["next"] = (
        f"measure {_rel(p, root)} for the pass/fail report"
        if records
        else "no draw passes the constraints: relax the ones in rejected_by"
    )
    return out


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
    and bound), warnings, next_moves (what to change for each failed check) and the measured
    rates, misses, leaks and metrics. The report is also saved under work/<CODE>/reports/.
    When it fails, apply next_moves[0] to the file and measure again; when it passes, go on to
    the next slot."""
    root = workspace(work)
    p, _params, code, cell, slot, defn, defs = _candidate(path, work, scenarios, slot)
    if slot is None:
        raise ToolError(
            f"{p.name}: pass slot (P1, P2, P3, P5, P7 or P8)",
            next="name the file <CELL>_P<n>.yaml or pass slot",
        )
    try:
        report = harness.measure(
            p, slot, code=code, cell=cell, draws=int(draws), engine=_engine(), definitions=defs
        )
    except ValueError as e:
        raise ToolError(str(e)) from e
    folder = root / code / REPORTS
    folder.mkdir(parents=True, exist_ok=True)
    saved = folder / f"{p.stem}.json"
    saved.write_text(json.dumps(report, indent=1) + "\n")
    out = {"ok": report["status"] == "pass", "saved": _rel(saved, root), **report}
    if out["ok"] and report["slot"] == "P1":
        nxt = (
            f"derive {code} {cell} P2 and P3, then measure them"
            if defn.key_dial.helper
            else f"write {cell}_P2.yaml and {cell}_P3.yaml from P1 (derive needs "
            "key_dial.helper), then measure them"
        )
    elif out["ok"]:
        nxt = f"measure the next candidate; when every cell passes, assemble {code}"
    else:
        nxt = f"apply next_moves[0] to {_rel(p, root)}, then measure it again"
    out["next"] = nxt
    return out


# ---------------------------------------------------------------- derive


def _key_helper_hint(text: str, params: dict, defn: Definition, cell: str) -> str:
    """The helper an agent should edit by hand for the key dial."""
    for line in text.splitlines():
        m = re.match(r"^\s+(_\w+):.*#.*KEY DIAL", line)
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


def _slot_band(defn: Definition, slot: str) -> tuple[float, float]:
    kd = defn.key_dial
    if slot == "P3":
        return float(kd.near_miss[0]), float(kd.near_miss[1])
    width = P2_WIDTH * abs(kd.line) or P2_WIDTH
    if kd.bad_side == "below":
        return kd.line - width, kd.line
    return kd.line, kd.line + width


def _band_leaf(defn: Definition, slot: str, integer: bool) -> tuple[dict, list[float]]:
    """The helper's new range leaf and the band it draws, for a P2 or P3."""
    kd = defn.key_dial
    lo, hi = _slot_band(defn, slot)
    if not integer:
        return {"uniform": [float(_num(lo)), float(_num(hi))]}, [float(_num(lo)), float(_num(hi))]
    values = list(range(math.ceil(lo), math.floor(hi) + 1))
    if slot == "P2":
        values = [v for v in values if kd.is_bad(v)]
        if not values:  # no whole number within 5%: the nearest one on the bad side
            v = math.floor(kd.line) if kd.bad_side == "below" else math.ceil(kd.line)
            step = -1 if kd.bad_side == "below" else 1
            values = [v if kd.is_bad(v) else v + step]
    elif not values:
        values = [round(lo)]
    leaf = {"fixed": values[0]} if len(values) == 1 else {"uniform_int": [values[0], values[-1]]}
    return leaf, [values[0], values[-1]]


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


def _write_slot(text: str, header: list[str], perm: str, helper: str, leaf: dict, drop, add) -> str:
    """A P1 text with a new header, permutation and helper leaf, the ``drop`` constraints
    removed and ``add`` appended. Every other line is P1's own."""
    _old_header, sections = cells._parse(text)
    out = [cells._comment_line(x) for x in header]
    for key, key_lines, entries in sections:
        key_lines = list(key_lines)
        if key == "permutation":
            key_lines[-1] = f"permutation: {perm}"
        if key == "helpers":
            entries = [
                cells._replace_leaf(e, leaf) if cells._entry_name(e) == helper else e
                for e in entries
            ]
        if key == "constraints":
            entries = [e for e in entries if cells._constraint(e) not in drop]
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
        overwrite: replace an existing P2/P3 file (default false).

    The definition's key_dial.helper is redrawn: P2 just on the bad side of the line (within
    about 5% of it), P3 from key_dial.near_miss. Constraints on the key dial are replaced by
    one that holds it on the slot's side of the line. P2 keeps P1's outcome selectors; P3
    keeps them only when its label expects median_shortfall present, otherwise it drops them
    (a near miss must last). Returns the file written, the helper's new band and the
    constraints dropped and added. Next: measure the file. When the definition names no
    helper, the error names the helper to edit by hand."""
    defn, _defs = _definition(code, scenarios)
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
    text = p1.read_text()
    params = yaml.safe_load(text)
    kd = defn.key_dial
    n = slot[1]
    perm = f"{defn.code}-{n}-{cell}"
    lo, hi = _slot_band(defn, slot)
    want = f"{kd.expr} from {_num(lo)} to {_num(hi)}"
    helpers = params.get("helpers") or {}
    if not kd.helper or kd.helper not in helpers:
        hint = _key_helper_hint(text, params, defn, cell)
        why = (
            f"{defn.code}'s key_dial names no helper"
            if not kd.helper
            else f"{_rel(p1, root)} has no helper {kd.helper} (key_dial.helper)"
        )
        raise ToolError(
            f"{why}, so derive cannot move the key dial",
            next=(
                f"copy {_rel(p1, root)} to {_rel(out_path, root)}, set permutation {perm}, "
                f"and edit {hint} by hand so it draws {want}"
            ),
        )
    leaf = helpers[kd.helper]
    if not isinstance(leaf, dict) or not (
        {"uniform", "uniform_int", "fixed", "choice"} & set(leaf)
    ):
        raise ToolError(
            f"helper {kd.helper} is computed ({leaf!r}), not drawn",
            next=(
                f"copy P1 to {_rel(out_path, root)} and edit {kd.helper} by hand so it draws {want}"
            ),
        )
    if out_path.exists() and not overwrite:
        raise ToolError(
            f"{_rel(out_path, root)} exists",
            next="edit it by hand, or derive again with overwrite to replace it",
        )
    new_leaf, band = _band_leaf(defn, slot, _is_integer_leaf(leaf))
    flat = kd.expr.replace(" ", "")
    keep_selectors = slot == "P2" or "outcome_max" not in harness.targets(defn, cell, "P3")
    drop = []
    for c in params.get("constraints") or []:
        text_c = str(c)
        if (
            re.search(rf"\b{re.escape(kd.helper)}\b", text_c)
            or flat in text_c.replace(" ", "")
            or (not keep_selectors and _forces_shortfall(text_c))
        ):
            drop.append(text_c)
    add = [_side_constraint(defn, slot)]
    kind = "borderline" if slot == "P2" else "near miss"
    where = (
        f"just {kd.bad_side} the {_num(kd.line)} line (within {P2_WIDTH:.0%})"
        if slot == "P2"
        else f"on the healthy side of the {_num(kd.line)} line (key_dial.near_miss)"
    )
    header = [
        f"{perm}  {defn.id}, P{n} {kind}, derived from {cell}_P1.yaml by derive.",
        f"Key dial: {kd.helper} {cells.flow_leaf(new_leaf)}, {where}.",
        *_wrap(
            "Constraints: "
            + (f"dropped {'; '.join(drop)}; " if drop else "")
            + f"added {add[0]}; the rest as P1. Outcome selectors: "
            + ("kept." if keep_selectors else "dropped (the near miss must last).")
        ),
    ]
    result = _write_slot(text, header, perm, kd.helper, new_leaf, set(drop), add)
    out_path.write_text(result)
    return {
        "ok": True,
        "file": _rel(out_path, root),
        "slot": slot,
        "helper": kd.helper,
        "band": band,
        "dropped": drop,
        "added": add,
        "outcome_selectors": "kept" if keep_selectors else "dropped",
        "next": f"measure {_rel(out_path, root)}",
    }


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


@_tool
def assemble(
    code: str, work: str | None = None, scenarios: str | None = None, write: bool = True
) -> dict:
    """Write the scenario's catalog file from its workspace (notes.md plus the candidates).

    Args:
        code: the scenario's two-letter code.
        work, scenarios: the workspace root and definitions folder (defaults as for plan).
        write: false only previews (reports what would change, writes nothing).

    Fills each marker in work/<CODE>/notes.md with its block, built from the candidates and
    the definition, and writes skills/retirement-scenario-synth/references/<catalog> (the
    definition's catalog, default <id>.md). Other scenarios' blocks are taken from the current
    catalog file. Returns status (unchanged, changed or new), the blocks that changed, and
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
    if not mine:
        raise ToolError(
            f"{_rel(notes, root)} has no <!-- BLOCK {defn.code} CELL --> marker",
            next="add one marker per cell, as plan writes them",
        )
    target = REFERENCES / defn.catalog_file()
    current = target.read_text() if target.exists() else None
    template, refreshed, lacking = _refresh(template, current, defn.code)
    if lacking:
        raise ToolError(
            f"{_rel(target)} holds blocks that {_rel(notes, root)} lacks: {', '.join(lacking)}",
            next="copy those blocks (with their prose) into notes.md, then assemble again",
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
    out["prose_changed"] = current is not None and prose[0] != prose[1]
    if refreshed:
        out["refreshed"] = refreshed
    preview = not write and status != "unchanged"
    out["next"] = f"assemble {defn.code} with write to save it" if preview else f"build {defn.code}"
    return out


# ---------------------------------------------------------------- build


@_tool
def build(code: str) -> dict:
    """Build and validate the code's range specs from the catalog (other specs untouched).

    Args:
        code: the scenario's two-letter code (or a claims.md claim code).

    Runs the range builder for this code only (benchmark/ranges/build.py --only CODE): writes
    benchmark/ranges/specs/<CODE>-<n>-<CELL>.md, _record_params.yaml and _label.yaml, updates
    the code's rows of manifest.csv, and runs check_output.py on each spec. Returns specs
    (id -> pass or fail), the validator output of failures, and skipped cells with no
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
            str(e), next="the builder reads benchmark/scenarios: put the definition there"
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
    primary's fire rate; P8 adds needs_data), notes (unexpected tests, narrow ranges),
    success_p50 and net_to_heir_p50 from the configured engine; then summary and ok (true
    when every verdict is ok). For a spec that is not ok, measure its candidate in the
    workspace and follow next_moves."""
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
    "assemble": assemble,
    "build": build,
    "check": check,
}
