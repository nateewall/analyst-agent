"""Apply structured edits to a candidate file: the ops of measure's ``next_edits``, sample's
``next_edits``, plan's ``step6_edits`` and derive's ``ops`` (DESIGN.md, "Structured edits").

``apply_ops(path, ops)`` returns the file's new text; it writes nothing. Each op edits the
raw lines, so every line it does not touch stays as it was, comments and blank lines
included:

- ``{op: set, name, spec, comment?}``: helper (else field) ``name`` drawn as ``spec``, on one
  line; its trailing comment stays unless ``comment`` replaces it (derive's helper-line
  rewriting, ``new_leaf``).
- ``{op: shift, name, by}``: both bounds of helper ``name`` (None: the helper the header's
  ``KEY DIAL:`` line names) moved by ``by``.
- ``{op: copy, name, from}``: helper ``name`` (None: the helper on ``from``'s key dial line)
  takes its leaf from ``from``, a workspace-relative file; added to helpers when missing.
- ``{op: add_constraint, expr, comment?}``, ``{op: delete_constraint, expr}``,
  ``{op: replace_constraint, old, new}``: a constraint appended, deleted (its line only:
  comment lines above it stay) or rewritten in place (its trailing comment kept).
- ``{op: header, line}``: a comment line added at the end of the header.

``derive``, ``measure`` and ``stop`` are run by the caller (CALLER_OPS): ``apply_ops``
refuses them, as it refuses an op whose target is missing or that would change nothing
(``EditError``): no op is a silent no-op. The result must parse to a record_params mapping
and sample (``sampler.sample``, one record, leaves evaluated), else ``EditError``.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

import yaml

from benchmark.mccheck_lite import sampler

from . import cells

FILE_OPS = (
    "set",
    "shift",
    "copy",
    "add_constraint",
    "delete_constraint",
    "replace_constraint",
    "header",
)
CALLER_OPS = ("derive", "measure", "stop")
VALIDATE_ATTEMPTS = 50  # draws sampler.sample may try when checking that the result samples

_KEY_DIAL_HELPER = re.compile(r"KEY DIAL:.*?;\s*helper\s+(_\w+)")
_KEY_LINE = re.compile(r"^\s+(_\w+):.*#.*\bkey dial\b", re.I)


class EditError(ValueError):
    """An op that cannot be applied as written (its target is missing, it changes nothing,
    it is not a file edit), or a result that does not parse or sample."""


# ---------------------------------------------------------------- line rewriting


def new_leaf(entry: list[str], leaf: dict, comment: str | None = None) -> list[str]:
    """``cells._replace_leaf`` (the entry's value on one line, its comment lines and trailing
    comment kept), with the trailing comment replaced when ``comment`` is given."""
    out = cells._replace_leaf(entry, leaf)
    if comment is None or not out:
        return out
    code, old = cells._split_comment(out[-1])
    column = len(code) + len(old) - len(old.lstrip()) if old else len(code) + 2
    out[-1] = (code.ljust(column) if len(code) < column - 1 else code + "  ") + comment
    return out


def replace_constraint(entry: list[str], new: str) -> list[str]:
    """A constraint entry with its expression replaced; comment lines and the trailing comment
    are kept."""
    out, done = [], False
    for line in entry:
        if cells._is_comment(line) or not line.strip():
            out.append(line)
        elif not done:
            code, comment = cells._split_comment(line)
            indent = code[: len(code) - len(code.lstrip())]
            out.append(f"{indent}- {json.dumps(new)}{comment}")
            done = True
    return out


def _flat(text) -> str:
    return str(text).replace(" ", "")


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def _is_code(line: str) -> bool:
    return bool(line.strip()) and not cells._is_comment(line)


class _Lines:
    """The file as raw lines: top-level sections and their entries as line spans."""

    def __init__(self, text: str):
        self.lines = text.split("\n")

    def text(self) -> str:
        return "\n".join(self.lines)

    def section(self, key: str) -> tuple[int, int] | None:
        """``(key line, end)`` of a top-level key: its lines run to the next top-level key."""
        start = None
        for i, line in enumerate(self.lines):
            m = cells._TOP.match(line)
            if m and start is not None:
                return start, i
            if m and m.group(1) == key:
                start = i
        return (start, len(self.lines)) if start is not None else None

    def entries(self, key: str) -> list[tuple[int, int]]:
        """``(first, stop)`` of each entry of a block section: its code line, the deeper lines
        after it and the comments between them (not the comments after its last line)."""
        span = self.section(key)
        if span is None:
            return []
        start, end = span
        out: list[tuple[int, int]] = []
        base = None
        for i in range(start + 1, end):
            line = self.lines[i]
            if not _is_code(line):
                continue
            if base is None or _indent(line) <= base:
                base = _indent(line) if base is None else base
                out.append((i, i + 1))
            else:
                out[-1] = (out[-1][0], i + 1)
        return out

    def inline(self, key: str) -> str:
        """The value written on a section's key line (``constraints: []``), or ''."""
        span = self.section(key)
        if span is None:
            return ""
        code, _comment = cells._split_comment(self.lines[span[0]])
        return code.split(":", 1)[1].strip()

    def named(self, name: str) -> tuple[str, tuple[int, int]] | None:
        """``(section, span)`` of helper (else field) ``name``."""
        for key in ("helpers", "fields"):
            for first, stop in self.entries(key):
                m = cells._NAME.match(self.lines[first])
                if m and m.group(2) == name:
                    return key, (first, stop)
        return None

    def constraint(self, expr: str) -> tuple[int, int] | None:
        for first, stop in self.entries("constraints"):
            if _flat(_entry_value(self.lines[first:stop])) == _flat(expr):
                return first, stop
        return None


def _entry_value(lines: list[str]):
    code = [x for x in lines if _is_code(x)]
    try:
        value = yaml.safe_load("\n".join(code))
    except yaml.YAMLError:
        return None
    return value[0] if isinstance(value, list) and len(value) == 1 else value


def _leaf_of(lines: list[str]):
    """The parsed leaf of a helper or field entry."""
    code = [x for x in lines if _is_code(x)]
    try:
        value = yaml.safe_load("\n".join(x[_indent(code[0]) :] for x in code))
    except yaml.YAMLError:
        return None
    return next(iter(value.values())) if isinstance(value, dict) and len(value) == 1 else None


def _same(a, b) -> bool:
    """Equal leaves, a boolean never equal to a number (``{fixed: false}`` is not ``0``)."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b, strict=True))
    return isinstance(a, bool) == isinstance(b, bool) and a == b


# ---------------------------------------------------------------- ops


def _set(doc: _Lines, name: str, spec: dict, comment: str | None = None) -> None:
    if not isinstance(spec, dict) or not spec:
        raise EditError(f"set {name}: the spec must be a mapping such as {{uniform: [a, b]}}")
    found = doc.named(name)
    if found is None:
        raise EditError(f"set {name}: no helper or field {name} in the file")
    _key, (first, stop) = found
    entry = doc.lines[first:stop]
    if comment is not None and not str(comment).lstrip().startswith("#"):
        comment = f"# {comment}"
    new = new_leaf(entry, spec, comment)
    kept = [x for x in entry[1:] if cells._is_comment(x)]  # comments inside a block leaf
    if _same(_leaf_of(entry), spec) and (comment is None or new + kept == entry):
        raise EditError(f"set {name}: it already draws {cells.flow_leaf(spec)}")
    doc.lines[first:stop] = new + kept


def _key_dial_helper(doc: _Lines, line_first: bool = False) -> str | None:
    """The helper the header's ``KEY DIAL: ...; helper <h>`` names, else the helper whose
    line's comment says key dial (``# LB key dial (line 0.75)``, ``# KEY DIAL: ...``);
    ``line_first`` looks at the helper lines first."""
    top = next((i for i, x in enumerate(doc.lines) if _is_code(x)), len(doc.lines))
    head = " ".join(x.lstrip("#").strip() for x in doc.lines[:top] if x.startswith("#"))
    m = _KEY_DIAL_HELPER.search(head)
    named = m.group(1) if m else None
    on_line = None
    for first, _stop in doc.entries("helpers"):
        k = _KEY_LINE.match(doc.lines[first])
        if k:
            on_line = k.group(1)
            break
    return (on_line or named) if line_first else (named or on_line)


def _shift(doc: _Lines, name: str | None, by: float) -> None:
    name = name or _key_dial_helper(doc)
    if name is None:
        raise EditError("shift: no helper named, and the header's KEY DIAL line names none")
    found = doc.named(name)
    if found is None:
        raise EditError(f"shift {name}: no helper or field {name} in the file")
    leaf = _leaf_of(doc.lines[found[1][0] : found[1][1]])
    if not isinstance(leaf, dict) or not ({"uniform", "uniform_int", "fixed"} & set(leaf)):
        raise EditError(f"shift {name}: it is not drawn from a range or fixed at a number")
    if not by:
        raise EditError(f"shift {name}: by 0 changes nothing")
    kind = next(k for k in ("uniform", "uniform_int", "fixed") if k in leaf)
    if kind == "uniform_int":  # whole numbers: about ``by``, at least one
        by = math.copysign(max(1, round(abs(by))), by)
    if kind == "fixed":
        if not isinstance(leaf["fixed"], int | float) or isinstance(leaf["fixed"], bool):
            raise EditError(f"shift {name}: it is fixed at {leaf['fixed']!r}, not a number")
        spec = {"fixed": _plain(leaf["fixed"] + by)}
    else:
        spec = {kind: [_plain(v + by, kind == "uniform_int") for v in leaf[kind]]}
    _set(doc, name, spec)


def _plain(x: float, whole: bool = False):
    x = round(float(x), 9)
    return int(round(x)) if whole or x.is_integer() else x


def _copy(doc: _Lines, name: str | None, source: str, root: Path | None) -> None:
    if root is None:
        raise EditError(f"copy from {source}: no workspace root to find it in")
    path = root / source
    try:
        other = _Lines(path.read_text())
    except OSError as e:
        raise EditError(f"copy from {source}: {type(e).__name__}") from e
    name = name or _key_dial_helper(other, line_first=True)
    if name is None:
        raise EditError(f"copy from {source}: it has no KEY DIAL line naming a helper")
    found = other.named(name)
    if found is None:
        raise EditError(f"copy {name} from {source}: {source} has no helper or field {name}")
    lines = other.lines[found[1][0] : found[1][1]]
    if doc.named(name) is not None:
        leaf = _leaf_of(lines)
        if not isinstance(leaf, dict):
            raise EditError(f"copy {name} from {source}: its leaf is not a mapping")
        _set(doc, name, leaf)
        return
    span = doc.section("helpers")
    if span is None:
        raise EditError(f"copy {name}: the file has no helpers section")
    entries = doc.entries("helpers")
    at = entries[-1][1] if entries else span[0] + 1
    pad = _indent(doc.lines[entries[0][0]]) if entries else 2
    shift = pad - _indent(lines[0])
    moved = [(" " * shift + x) if shift > 0 else x[-shift:] for x in lines]
    doc.lines[at:at] = moved


def _add(doc: _Lines, expr: str, comment: str | None = None) -> None:
    if doc.constraint(expr) is not None:
        raise EditError(f'add_constraint: "{expr}" is already a constraint')
    tail = ""
    if comment:
        tail = "  " + (comment if str(comment).lstrip().startswith("#") else f"# {comment}")
    span = doc.section("constraints")
    if span is None:
        while doc.lines and doc.lines[-1] == "":
            doc.lines.pop()
        doc.lines += ["constraints:", f"  - {json.dumps(expr)}{tail}", ""]
        return
    inline = doc.inline("constraints")
    if inline not in ("", "[]"):
        raise EditError(f"add_constraint: constraints is written inline ({inline}), not a list")
    if inline == "[]":
        doc.lines[span[0]] = re.sub(r"\[\]", "", doc.lines[span[0]], count=1).rstrip()
    entries = doc.entries("constraints")
    at = entries[-1][1] if entries else span[0] + 1
    pad = " " * (_indent(doc.lines[entries[0][0]]) if entries else 2)
    doc.lines[at:at] = [f"{pad}- {json.dumps(expr)}{tail}"]


def _delete(doc: _Lines, expr: str) -> None:
    found = doc.constraint(expr)
    if found is None:
        raise EditError(f'delete_constraint: "{expr}" is not a constraint of the file')
    first, stop = found
    del doc.lines[first:stop]
    if not doc.entries("constraints"):  # an empty list, not a null
        key = doc.section("constraints")[0]
        code, comment = cells._split_comment(doc.lines[key])
        doc.lines[key] = f"{code} []{comment}"


def _replace(doc: _Lines, old: str, new: str) -> None:
    found = doc.constraint(old)
    if found is None:
        raise EditError(f'replace_constraint: "{old}" is not a constraint of the file')
    if _flat(old) == _flat(new):
        raise EditError(f'replace_constraint: "{new}" is the same constraint')
    if doc.constraint(new) is not None:
        raise EditError(f'replace_constraint: "{new}" is already a constraint')
    first, stop = found
    doc.lines[first:stop] = replace_constraint(doc.lines[first:stop], new)


def _header(doc: _Lines, line: str) -> None:
    line = str(line).rstrip()
    if not line.startswith("#"):
        line = f"# {line}"
    top = next((i for i, x in enumerate(doc.lines) if _is_code(x)), len(doc.lines))
    head = [i for i in range(top) if doc.lines[i].startswith("#")]
    if any(doc.lines[i].rstrip() == line for i in head):
        raise EditError(f"header: the header already has {line!r}")
    at = head[-1] + 1 if head else 0
    doc.lines[at:at] = [line]


def apply_op(text: str, op: dict, root: Path | None = None) -> str:
    """``text`` with one op applied (see the module docstring); not validated."""
    kind = op.get("op") if isinstance(op, dict) else None
    if kind in CALLER_OPS:
        raise EditError(f"{kind} is not a file edit: the caller runs it")
    if kind not in FILE_OPS:
        raise EditError(f"unknown op {kind!r} (file edits: {', '.join(FILE_OPS)})")
    doc = _Lines(text)
    try:
        if kind == "set":
            _set(doc, op["name"], op["spec"], op.get("comment"))
        elif kind == "shift":
            _shift(doc, op.get("name"), float(op["by"]))
        elif kind == "copy":
            _copy(doc, op.get("name"), op["from"], root)
        elif kind == "add_constraint":
            _add(doc, op["expr"], op.get("comment"))
        elif kind == "delete_constraint":
            _delete(doc, op["expr"])
        elif kind == "replace_constraint":
            _replace(doc, op["old"], op["new"])
        else:
            _header(doc, op["line"])
    except KeyError as e:
        raise EditError(f"{kind}: the op has no {e.args[0]!r}") from e
    return doc.text()


def validate(text: str) -> dict:
    """The parsed record_params of ``text``; EditError when it does not parse to a mapping
    with fields, or its leaves cannot be sampled (an expression error)."""
    try:
        params = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise EditError(f"the edited file does not parse: {e}") from e
    if not isinstance(params, dict) or not isinstance(params.get("fields"), dict):
        raise EditError("the edited file is not a record_params mapping with fields")
    try:
        sampler.sample(params, 1, 1, max_attempts=VALIDATE_ATTEMPTS)
    except Exception as e:  # noqa: BLE001 - any sampler error means the leaves are broken
        raise EditError(f"the edited file cannot be sampled ({type(e).__name__}: {e})") from e
    return params


def apply_text(text: str, ops, root: Path | None = None) -> str:
    """``text`` with ``ops`` applied in order, validated."""
    for op in ops:
        text = apply_op(text, op, root)
    validate(text)
    return text


def apply_ops(path, ops, work=None) -> str:
    """The new text of ``path`` with ``ops`` (one option of a move) applied in order and
    validated; nothing is written. ``copy`` reads its ``from`` under ``work`` (default: the
    file's workspace root, the folder above its ``<CODE>/`` folder)."""
    path = Path(path)
    root = Path(work) if work is not None else path.resolve().parent.parent
    return apply_text(path.read_text(), ops, root)
