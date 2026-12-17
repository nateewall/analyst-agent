"""Base cell templates: one healthy household per cell, with named dials.

A template (``cells/<CELL>.yaml``) is a complete ``record_params`` body for one household cell
(WS, WM, PS, PM): the 30 record fields in record order, helpers and constraints, built from the
household-construction rules in ``skills/retirement-scenario-synth/references/shortfall.md``.
Its levers are helpers whose names start with ``_dial_``, each drawn from a healthy band by
default. The header comment ends with the dial table, one row per dial:
``# <dial> | controls | healthy default | moves (scenario: key metric, line)``. Every constraint
that holds a dial's metric on the healthy side (isolation) carries a trailing
``# guard <dial>[, <dial>]: ...`` comment.

A candidate is a template with some dials overridden, the guards of the overridden dials
dropped, extra constraints appended and new header notes: one self-contained YAML text that
keeps every other raw line of the template, comments included.
"""

from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path

import yaml

CELL_DIR = Path(__file__).resolve().parent / "cells"
CELLS = ("WS", "WM", "PS", "PM")
DIAL_PREFIX = "_dial_"

PERSONA_TO_CELL = {
    "working_single": "WS",
    "early_career_saver": "WS",
    "working_couple": "WM",
    "peak_earning_couple": "WM",
    "pre_retiree_single": "PS",
    "pre_retiree": "PM",
}
# The persona each template carries by default.
CELL_PERSONA = {
    "WS": "working_single",
    "WM": "working_couple",
    "PS": "pre_retiree_single",
    "PM": "pre_retiree",
}

RANGE_KINDS = ("fixed", "uniform", "uniform_int", "choice", "from", "expr", "missing")
_TOP = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):")
_NAME = re.compile(r"^(\s*([A-Za-z_][A-Za-z0-9_]*):)")
_DIALS_HEAD = re.compile(r"^#\s*Dials:")
_DIAL_ROW = re.compile(r"^#\s+(_dial_\w+)\s*\|(.*)$")
_GUARD = re.compile(r"\bguard\s+(_dial_\w+(?:\s*,\s*_dial_\w+)*)")
_PLAIN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_YAML_WORDS = {"true", "false", "null", "yes", "no", "on", "off", "y", "n"}


# ---------------------------------------------------------------- cells and personas


def base_cell(cell: str) -> str:
    """The template cell for a cell name; variants such as ``PS-H`` use their base (``PS``)."""
    base = cell.split("-")[0]
    if base not in CELLS:
        raise KeyError(f"unknown cell {cell!r}; cells are {', '.join(CELLS)}")
    return base


def cells_for_personas(personas: list[str]) -> list[str]:
    """The cells that cover these personas, in first-seen order, without repeats."""
    out: list[str] = []
    for p in personas:
        if p not in PERSONA_TO_CELL:
            raise KeyError(f"persona {p!r} has no cell; known: {', '.join(PERSONA_TO_CELL)}")
        if PERSONA_TO_CELL[p] not in out:
            out.append(PERSONA_TO_CELL[p])
    return out


def slot_plan(
    cells: list[str], p5_cell: str | None = None, p7_cell: str | None = None
) -> list[tuple[str, str]]:
    """(cell, slot) pairs of a scenario's specs in the order ``ranges/build.py`` builds the
    shortfall codes: per cell P1, P2, P3, then P5 on the P5 cell and P7 on the composite's cell,
    then P8."""
    out = []
    for cell in cells:
        out += [(cell, "P1"), (cell, "P2"), (cell, "P3")]
        if cell == p5_cell:
            out.append((cell, "P5"))
        if cell == p7_cell:
            out.append((cell, "P7"))
        out.append((cell, "P8"))
    return out


# ---------------------------------------------------------------- templates


def template_path(cell: str) -> Path:
    return CELL_DIR / f"{base_cell(cell)}.yaml"


@cache
def _read(base: str) -> str:
    return (CELL_DIR / f"{base}.yaml").read_text()


def template_text(cell: str) -> str:
    """The template file's text, exactly as written."""
    return _read(base_cell(cell))


def load_template(cell: str) -> dict:
    """The parsed template for a cell (a fresh dict on every call)."""
    return yaml.safe_load(template_text(cell))


def _split_comment(line: str) -> tuple[str, str]:
    """(code, comment) of one YAML line. The comment starts at the first ``#`` outside quotes
    that opens the line or follows whitespace, and keeps the whitespace before it."""
    quote = None
    for i, ch in enumerate(line):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            code = line[:i].rstrip(" \t")
            return code, line[len(code) :]
    return line, ""


def _is_comment(line: str) -> bool:
    return line.lstrip().startswith("#")


def _parse(text: str) -> tuple[list[str], list[tuple[str, list[str], list[list[str]]]]]:
    """The header comment lines, then the top-level sections in file order. A section is
    ``(key, key_lines, entries)``; an entry is the raw lines of one helper, field or constraint
    (comment lines just above an entry belong to it, deeper-indented lines to the one before).
    Blank lines after the header are not kept."""
    lines = text.splitlines()
    i = 0
    while i < len(lines) and (lines[i].startswith("#") or not lines[i].strip()):
        i += 1
    header = lines[:i]
    while header and not header[-1].strip():
        header.pop()
    sections: list[tuple[str, list[str], list[list[str]]]] = []
    pending: list[str] = []
    base = None
    for line in lines[i:]:
        if _TOP.match(line):
            sections.append((_TOP.match(line).group(1), pending + [line], []))
            pending, base = [], None
        elif not line.strip():
            continue
        elif _is_comment(line):
            pending.append(line)
        else:
            indent = len(line) - len(line.lstrip())
            entries = sections[-1][2]
            if base is None or indent <= base:
                base = indent if base is None else base
                entries.append(pending + [line])
            else:
                entries[-1].extend(pending + [line])
            pending = []
    if pending and sections:
        sections[-1][2].append(pending)
    return header, sections


def _code(entry: list[str]) -> list[str]:
    return [x for x in entry if x.strip() and not _is_comment(x)]


def _entry_name(entry: list[str]) -> str | None:
    code = _code(entry)
    m = _NAME.match(code[0]) if code else None
    return m.group(2) if m else None


def _constraint(entry: list[str]) -> str | None:
    """The expression of a constraint entry (None for a comment-only entry)."""
    code = _code(entry)
    return yaml.safe_load("\n".join(code))[0] if code else None


def _dial_table(header: list[str]) -> list[str]:
    """The header lines from ``# Dials:`` to the end of the header (empty if there is none)."""
    for k, line in enumerate(header):
        if _DIALS_HEAD.match(line):
            return header[k:]
    return []


def _guards(sections) -> dict[str, list[str]]:
    """Constraint expression -> the dials named by its ``# guard`` comment."""
    out: dict[str, list[str]] = {}
    for key, _key_lines, entries in sections:
        if key != "constraints":
            continue
        for entry in entries:
            code = _code(entry)
            m = _GUARD.search(_split_comment(code[0])[1]) if code else None
            if m:
                out[_constraint(entry)] = [d.strip() for d in m.group(1).split(",")]
    return out


def list_dials(cell: str) -> list[dict]:
    """The template's dials in dial-table order. Each is a dict with ``name``, ``default`` (the
    helper's range leaf), ``controls``, ``healthy`` (the default band as written in the table),
    ``moves`` (scenario, key metric and line) and ``guards`` (the constraints that
    ``make_candidate`` drops when the dial is overridden)."""
    text = template_text(cell)
    header, sections = _parse(text)
    helpers = yaml.safe_load(text)["helpers"]
    guards = _guards(sections)
    out = []
    for line in _dial_table(header):
        m = _DIAL_ROW.match(line)
        if not m:
            continue
        name = m.group(1)
        controls, healthy, moves = ([c.strip() for c in m.group(2).split("|")] + ["", ""])[:3]
        out.append(
            dict(
                name=name,
                default=helpers[name],
                controls=controls,
                healthy=healthy,
                moves=moves,
                guards=[c for c, dials in guards.items() if name in dials],
            )
        )
    return out


# ---------------------------------------------------------------- candidates


def _scalar(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        s = repr(v)
        if "e" in s and "." not in s.split("e")[0]:
            s = s.replace("e", ".0e")  # YAML 1.1 reads 1e-05 as a string, 1.0e-05 as a float
        return s
    if isinstance(v, str):
        if _PLAIN.fullmatch(v) and v.lower() not in _YAML_WORDS:
            return v
        return json.dumps(v)
    if isinstance(v, list):
        return "[" + ", ".join(_scalar(x) for x in v) + "]"
    raise TypeError(f"cannot write {v!r} in a range leaf")


def flow_leaf(leaf: dict) -> str:
    """One range leaf as a one-line flow mapping, the way the templates write them:
    ``{uniform: [0.03, 0.09]}``, ``{expr: "a * b"}``."""
    parts = [f"{k}: {json.dumps(v) if k == 'expr' else _scalar(v)}" for k, v in leaf.items()]
    return "{" + ", ".join(parts) + "}"


def _as_leaf(name: str, leaf) -> dict:
    if isinstance(leaf, str):
        leaf = yaml.safe_load(leaf)
    if not isinstance(leaf, dict) or len(set(leaf) & set(RANGE_KINDS)) != 1:
        raise ValueError(f"{name}: a dial override must be one range leaf, got {leaf!r}")
    return leaf


def _replace_leaf(entry: list[str], leaf: dict) -> list[str]:
    """The entry with its value written as ``leaf`` on one line. Comment lines and the trailing
    comment are kept (at the same column where it fits); continuation lines are dropped."""
    out = []
    for line in entry:
        if _is_comment(line) or not line.strip():
            out.append(line)
            continue
        code, comment = _split_comment(line)
        new = f"{_NAME.match(code).group(1)} {flow_leaf(leaf)}"
        if comment:
            column = len(code) + len(comment) - len(comment.lstrip())
            new = (new.ljust(column) if len(new) < column - 1 else new + "   ") + comment.lstrip()
        return out + [new]
    return out


def _comment_line(text: str) -> str:
    return text if text.startswith("#") else ("# " + text if text else "#")


def make_candidate(
    cell: str,
    dials: dict | None = None,
    extra_constraints: list[str] | tuple = (),
    header_lines: list[str] | tuple | str = (),
    permutation: str | None = None,
    claim: str | None = None,
    persona: str | None = None,
) -> str:
    """A full ``record_params`` YAML text: the cell's template (``PS-H`` uses ``PS``) with

    - each dial in ``dials`` (name -> range leaf, or its YAML flow text) written on its own
      line, the line's trailing comment kept;
    - the constraints whose ``# guard`` comment names an overridden dial dropped (an override
      that stays in the healthy band drops them too; pass them again in ``extra_constraints``);
    - ``extra_constraints`` (expression strings) appended after the template's constraints;
    - ``header_lines`` (comment text, ``# `` added where missing) in place of the template's
      description, followed by the template's dial table; with none, the whole template header;
    - ``permutation``, ``claim`` and ``persona`` set when given.

    Every other line is the template's own, so ``make_candidate(cell)`` returns the template
    text unchanged. Raises KeyError for a name that is not one of the template's dials.
    """
    text = template_text(cell)
    header, sections = _parse(text)
    helpers = yaml.safe_load(text)["helpers"]
    known = [h for h in helpers if h.startswith(DIAL_PREFIX)]
    overrides = {}
    for name, leaf in (dials or {}).items():
        if name not in known:
            raise KeyError(f"{base_cell(cell)} has no dial {name!r}; dials: {', '.join(known)}")
        overrides[name] = _as_leaf(name, leaf)
    for c in extra_constraints:
        if not isinstance(c, str):
            raise TypeError(f"a constraint is an expression string, got {c!r}")
    dropped = {c for c, ds in _guards(sections).items() if set(ds) & set(overrides)}
    tops = {"permutation": permutation, "claim": claim, "persona": persona}
    if isinstance(header_lines, str):
        header_lines = header_lines.splitlines()

    if header_lines:
        out = [_comment_line(x) for x in header_lines]
        table = _dial_table(header)
        out += ["#"] + table if table else []
    else:
        out = list(header)
    for key, key_lines, entries in sections:
        if tops.get(key) is not None:
            key_lines = key_lines[:-1] + [f"{key}: {tops[key]}"]
        out += key_lines
        for entry in entries:
            if key == "helpers" and _entry_name(entry) in overrides:
                entry = _replace_leaf(entry, overrides[_entry_name(entry)])
            elif key == "constraints" and _constraint(entry) in dropped:
                continue
            out += entry
        if key == "constraints" and extra_constraints:
            first = _code(entries[0])[0] if entries else "  -"
            indent = first[: len(first) - len(first.lstrip())]
            out += [f"{indent}- {json.dumps(c)}" for c in extra_constraints]
    result = "\n".join(out) + "\n"
    yaml.safe_load(result)  # a candidate must parse
    return result
