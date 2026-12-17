"""Catalog blocks: workspace candidates <-> ``skills/retirement-scenario-synth/references/*.md``.

A catalog file is prose with one fenced YAML block per scenario cell and per P7 composite, in
the format of ``references/shortfall.md``. Its template is the same prose with a marker in place
of each block:

- ``<!-- BLOCK <CODE> <CELL> -->``: the cell block, built from
  ``<workspace>/<CODE>/<CELL>_P1.yaml``, ``_P2.yaml`` and ``_P3.yaml`` (full ``record_params``
  files);
- ``<!-- COMPOSITE <CODE> -->``, or ``<!-- COMPOSITE <CODE> <CELL> -->`` when the definition has
  more than one composite: the P7 block, built from the composite candidate
  ``<workspace>/<CODE>/<CELL>_P7.yaml`` (or ``<workspace>/P7/<CODE>-7-<CELL>.yaml``) and the
  cell's P1.

A cell block keeps the P1 candidate's own lines (comments included) and, for P2 and P3, the lines
of the helpers and fields that change, plus the whole constraint list when it changes. The label
parts (cell secondaries, opportunities, interactions, P2's ``outcome_marginal``, P3's
secondaries, the composite label) come from the scenario definitions. Opportunity sizes are
measured on the candidate: the 10th and 90th percentiles of the definition's ``size``
expression over 300 records drawn with the seed ``zlib.crc32(repr(candidate))``, rounded to
$1,000. Every block is parsed back and checked against its candidates.

``assemble`` fills a template; ``unpack`` is its inverse: it writes the candidates a catalog's
blocks describe and returns the template. Sizes are kept per candidate file in
``<workspace>/sizes.json`` with the candidate's seed, so an unchanged candidate is not measured
twice and a changed one is measured afresh. ``unpack`` records the catalog's own sizes there for
the candidates it writes, which is what makes ``assemble(unpack(catalog))`` give the catalog back
byte for byte (an unpacked candidate need not reproduce the original's seed: the persona key, a
composite's dropped helpers and the order of its constraints are not in the catalog).
"""

from __future__ import annotations

import copy
import json
import re
import statistics
import zlib
from collections.abc import Iterable, Mapping
from pathlib import Path

import yaml

from benchmark.mccheck_lite import sampler
from benchmark.ranges.build import dump

from . import definition as scenario_definition
from .cells import CELL_PERSONA, PERSONA_TO_CELL, base_cell
from .definition import Definition
from .rules import expression_value

BLOCK = re.compile(r"<!-- BLOCK ([A-Z]{2}) ([A-Z]{2}(?:-[A-Z]+)?) -->")
COMPOSITE = re.compile(r"<!-- COMPOSITE ([A-Z]{2})(?: ([A-Z]{2}(?:-[A-Z]+)?))? -->")
FENCE = re.compile(r"```yaml\n(.*?)```", re.S)
PARTS = ("helpers", "fields", "constraints")
SIZE_DRAWS = 300
SIZES_FILE = "sizes.json"

_TOP = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):")
_ENTRY = re.compile(r"^(\s*)(?:- |([A-Za-z_][A-Za-z0-9_]*):)")


class CatalogError(ValueError):
    """A marker, a candidate or a block that cannot be built or does not check out."""


# ---------------------------------------------------------------- raw lines


def _entries(lines: Iterable[str]) -> list[list]:
    """Split a section body into entries ``[name, lines]``: ``name`` is the key, ``-`` for a
    list item, or ``?`` for a first line that is neither. The first entry line sets the entry
    indent; a deeper line, or one that starts no entry, continues the entry before it. Comment
    lines attach to the line that follows them; blank lines are dropped, and so are comments
    after the last entry."""
    out: list[list] = []
    pending: list[str] = []
    base = None
    for line in lines:
        if not line.strip():
            continue
        if line.strip().startswith("#"):
            pending.append(line)
            continue
        m = _ENTRY.match(line)
        indent = len(line) - len(line.lstrip())
        if (m and (base is None or indent <= base)) or not out:
            base = indent if base is None else base
            out.append([(m.group(2) or "-") if m else "?", pending + [line]])
        else:
            out[-1][1].extend(pending + [line])
        pending = []
    return out


def raw_sections(text: str) -> tuple[list[str], dict[str, list[list]]]:
    """A candidate file's header comments and, for ``helpers``, ``fields`` and
    ``constraints``, its entries as ``[name, lines]`` (see ``_entries``)."""
    lines = text.splitlines()
    header, i = [], 0
    while i < len(lines) and (lines[i].startswith("#") or not lines[i].strip()):
        if lines[i].startswith("#"):
            header.append(lines[i])
        i += 1
    bodies: list[tuple[str, list[str]]] = []
    for line in lines[i:]:
        top = _TOP.match(line)
        if top:
            bodies.append((top.group(1), []))
        elif bodies:
            bodies[-1][1].append(line)
    secs: dict[str, list[list]] = {}
    for key, body in bodies:
        if key in PARTS:
            secs.setdefault(key, []).extend(_entries(body))
    return header, secs


def _reindent(lines: list[str], n: int) -> list[str]:
    """Entry lines moved to indent ``n``: code lines keep their indent relative to the
    shallowest one, comment lines go to ``n`` itself."""
    code = [x for x in lines if x.strip() and not x.lstrip().startswith("#")]
    strip = min(len(x) - len(x.lstrip()) for x in code) if code else 0
    return [" " * n + (x.lstrip() if x.lstrip().startswith("#") else x[strip:]) for x in lines]


def _children(lines: list[str], indent: int) -> list[tuple[str, list[str], list[str]]]:
    """The keys at exactly ``indent`` spaces as ``(key, comments, body)``: the comment lines at
    that indent just before the key, and the lines under it."""
    pad = " " * indent
    key_re = re.compile(rf"^{pad}([A-Za-z_][A-Za-z0-9_]*):")
    out: list[tuple[str, list[str], list[str]]] = []
    pending: list[str] = []
    for line in lines:
        m = key_re.match(line)
        if m:
            out.append((m.group(1), pending, []))
            pending = []
        elif line.startswith(pad + "#"):
            pending.append(line)
        elif out:
            out[-1][2].extend(pending + [line])
            pending = []
    return out


def _dump_under(key: str, obj, n: int) -> list[str]:
    text = dump(obj).rstrip("\n").splitlines()
    return [" " * n + key + ":"] + [" " * (n + 2) + x for x in text]


def _section_lines(entries: list[list], n: int, empty: str) -> list[str]:
    out: list[str] = []
    for _name, lines in entries:
        out += _reindent(lines, n)
    return out or [" " * n + empty]


def _fenced(text: str) -> str:
    return "```yaml\n" + text + "```"


# ---------------------------------------------------------------- definitions


def _definitions(definitions) -> dict[str, Definition]:
    if definitions is None:
        return scenario_definition.load_all()
    if isinstance(definitions, Mapping):
        return {d.code: d for d in definitions.values()}
    return {d.code: d for d in definitions}


def _definition(defs: dict[str, Definition], code: str, where: str) -> Definition:
    if code not in defs:
        raise CatalogError(f"{where}: no scenario definition for {code}")
    return defs[code]


def cell_persona(defn: Definition, cell: str) -> str:
    """The persona a cell block names: the definition's first persona in the cell's base cell,
    else the cell template's persona."""
    base = base_cell(cell)
    for p in defn.personas:
        if PERSONA_TO_CELL.get(p) == base:
            return p
    return CELL_PERSONA[base]


def _cell_opportunities(defn: Definition, partner: Definition | None, cell: str | None):
    """``(scenario id, Opportunity)`` pairs of a cell's label: the scenario's own in that cell,
    then the partner's ``partner_opportunities``."""
    out = [(defn.id, o) for o in defn.cell_opportunities(cell)]
    if partner is not None:
        out += [(partner.id, o) for o in partner.as_partner_opportunities()]
    return out


# ---------------------------------------------------------------- opportunity sizes


def sampling_seed(cand: dict) -> int:
    """The seed opportunity sizes are drawn with: crc32 of the parsed candidate's repr."""
    return zlib.crc32(repr(cand).encode())


def drawn_records(cand: dict, n: int = SIZE_DRAWS) -> list[dict]:
    """Up to ``n`` records drawn from a candidate with its sampling seed, hidden (P8) values
    filled in from their helpers."""
    recs, _, _ = sampler.sample(cand, n, sampling_seed(cand))
    out = []
    for values, hidden in recs:
        out.append(
            {
                k: (hidden["_" + k] if v is None and "_" + k in hidden else v)
                for k, v in values.items()
            }
        )
    return out


def size_range(records: list[dict], expr: str) -> list[int]:
    """A label's ``size_per_year``: the 10th and 90th percentiles (``statistics.quantiles``,
    exclusive method) of the positive values of ``expr`` over the records, rounded to $1,000;
    ``[0, 1000]`` when none is positive."""
    vals = sorted(expression_value(expr, r) for r in records)
    vals = [x for x in vals if x > 0] or [0.0]
    q = statistics.quantiles(vals, n=10) if len(vals) >= 10 else [vals[0]] * 9
    out = [int(round(q[0], -3)), int(round(q[-1], -3))]
    if out[0] == out[1] == 0:
        out = [0, 1000]
    return out


def _size_key(expr: str) -> str:
    return " ".join(expr.split())


class _Sizes:
    """Measured sizes per candidate file (path relative to the workspace), with the seed they
    were drawn with; read from and written to ``<workspace>/sizes.json`` when ``keep``."""

    def __init__(self, workspace: Path, keep: bool):
        self.path = workspace / SIZES_FILE
        self.keep = keep
        self.data: dict = {}
        if keep and self.path.exists():
            self.data = json.loads(self.path.read_text())
        self.changed = False
        self._records: dict[int, list[dict]] = {}

    def size(self, rel: str, cand: dict, expr: str) -> list[int]:
        seed = sampling_seed(cand)
        entry = self.data.get(rel)
        if not entry or entry.get("seed") != seed:
            entry = self.data[rel] = {"seed": seed, "sizes": {}}
        key = _size_key(expr)
        if key not in entry["sizes"]:
            if seed not in self._records:
                self._records[seed] = drawn_records(cand)
            try:
                entry["sizes"][key] = size_range(self._records[seed], expr)
            except (ArithmeticError, NameError, TypeError, ValueError) as e:
                raise CatalogError(f"{rel}: size {expr!r} fails on a drawn record: {e}") from e
            self.changed = True
        return list(entry["sizes"][key])

    def save(self) -> None:
        if self.keep and self.changed:
            self.path.write_text(json.dumps(self.data, indent=1) + "\n")


def _sized(pairs, sizes: _Sizes, rel: str, cand: dict) -> list[dict]:
    """Label opportunity entries, keys in catalog order, sized on one candidate."""
    out = []
    for scenario, o in pairs:
        entry = {"scenario": scenario, "action": o.action, "years": list(o.years)}
        if o.size:
            entry["size_per_year"] = sizes.size(rel, cand, o.size)
        if o.note:
            entry["note"] = o.note
        out.append(entry)
    return out


# ---------------------------------------------------------------- reading candidates


def _read(ws: Path, rel: str) -> tuple[str, dict]:
    path = ws / rel
    if not path.exists():
        raise CatalogError(f"missing candidate {path}")
    text = path.read_text()
    cand = yaml.safe_load(text)
    if not isinstance(cand, dict) or not isinstance(cand.get("fields"), dict):
        raise CatalogError(f"{path}: not a record_params file (no fields mapping)")
    return text, cand


def composite_path(ws: Path, code: str, cell: str) -> str:
    """The composite candidate's path relative to the workspace: ``<CODE>/<CELL>_P7.yaml``, or
    ``P7/<CODE>-7-<CELL>.yaml`` (the layout of the original shortfall workspace)."""
    rels = [f"{code}/{cell}_P7.yaml", f"P7/{code}-7-{cell}.yaml"]
    for rel in rels:
        if (ws / rel).exists():
            return rel
    raise CatalogError(f"missing composite candidate: {ws / rels[0]} (or {ws / rels[1]})")


def _changed(c1: dict, cx: dict) -> dict[str, str]:
    """Helpers and fields of ``cx`` that are new or differ from ``c1``: name -> section."""
    out = {}
    for part in ("helpers", "fields"):
        for k, v in (cx.get(part) or {}).items():
            if (c1.get(part) or {}).get(k) != v:
                out[k] = part
    return out


def _set_lines(secs: dict, changed: dict, n: int) -> list[str]:
    out = []
    for part in ("helpers", "fields"):
        for name, lines in secs.get(part, []):
            if changed.get(name) == part:
                out += _reindent(lines, n)
    return out


def _apply(helpers: dict, fields: dict, changes: dict | None) -> None:
    for k, v in (changes or {}).items():
        (helpers if k.startswith("_") else fields)[k] = v


# ---------------------------------------------------------------- blocks


def cell_block(defs, code: str, cell: str, ws: Path, sizes: _Sizes) -> str:
    """One cell's catalog block (without the fence)."""
    where = f"BLOCK {code} {cell}"
    defn = _definition(defs, code, where)
    if cell not in defn.cells:
        raise CatalogError(f"{where}: {cell} is not one of {code}'s cells ({defn.cells})")
    opts = defn.options(cell)
    partner = _definition(defs, opts.partner, where) if opts.partner else None
    rels = [f"{code}/{cell}_P{n}.yaml" for n in (1, 2, 3)]
    read = [_read(ws, rel) for rel in rels]
    cands = [c for _, c in read]
    raws = [raw_sections(t) for t, _ in read]
    c1 = cands[0]
    pairs = _cell_opportunities(defn, partner, cell)

    out = list(raws[0][0])
    out += [f"code: {code}", f"cell: {cell}", f"persona: {cell_persona(defn, cell)}"]
    extra = [s.label() for s in opts.secondary]
    if extra:
        out += _dump_under("secondary", extra, 0)
    out.append("p1:")
    for part in PARTS:
        out.append(f"  {part}:")
        out += _section_lines(raws[0][1].get(part, []), 4, "{}" if part != "constraints" else "[]")
    out += _dump_under("opportunities", _sized(pairs, sizes, rels[0], c1), 2)
    if partner is not None:
        inter = [{"a": defn.id, "b": partner.id, "type": opts.interaction}]
        out += _dump_under("interactions", inter, 2)
    seen = set(raws[0][0])
    for n in (2, 3):
        cx, (hdr, secs) = cands[n - 1], raws[n - 1]
        out += [x for x in hdr if x not in seen or x.strip() == "#"]
        out.append(f"p{n}:")
        changed = _changed(c1, cx)
        if changed:
            out.append("  set:")
            out += _set_lines(secs, changed, 4)
        if list(cx.get("constraints") or []) != list(c1.get("constraints") or []):
            out.append("  constraints:")
            out += _section_lines(secs.get("constraints", []), 4, "[]")
        if n == 2:
            if not defn.p2_outcome_marginal(cell):
                out.append("  outcome_marginal: false")
            out += _dump_under("opportunities", _sized(pairs, sizes, rels[1], cx), 2)
        else:
            out += _dump_under("secondary", defn.label_secondary(cell, "P3"), 2)
    text = "\n".join(out) + "\n"
    _check_cell(text, cands, where)
    return text


def _check_cell(text: str, cands: list[dict], where: str) -> None:
    """Parse a cell block back: P1 must be the P1 candidate, and P1 plus each slot's ``set`` and
    ``constraints`` must give that slot's fields and constraints and hold its helpers."""
    try:
        d = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise CatalogError(f"{where}: the block does not parse ({e})") from e
    c1 = cands[0]
    p1 = d["p1"]
    for part, empty in (("helpers", {}), ("fields", {}), ("constraints", [])):
        if (p1.get(part) or empty) != (c1.get(part) or empty):
            raise CatalogError(f"{where}: p1 {part} do not parse back to the P1 candidate's")
    for n in (2, 3):
        cx, px = cands[n - 1], d[f"p{n}"] or {}
        helpers = copy.deepcopy(p1.get("helpers") or {})
        fields = copy.deepcopy(p1["fields"])
        _apply(helpers, fields, px.get("set"))
        if fields != cx["fields"]:
            want = cx["fields"]
            diff = sorted(k for k in fields.keys() | want.keys() if fields.get(k) != want.get(k))
            raise CatalogError(f"{where}: p{n} fields differ from the P{n} candidate's: {diff}")
        for k, v in (cx.get("helpers") or {}).items():
            if helpers.get(k) != v:
                raise CatalogError(f"{where}: p{n} helper {k} differs from the P{n} candidate's")
        cons = px.get("constraints", p1.get("constraints") or [])
        if list(cons or []) != list(cx.get("constraints") or []):
            raise CatalogError(f"{where}: p{n} constraints differ from the P{n} candidate's")


def _composite(defn: Definition, cell: str | None, where: str):
    if cell is None:
        if len(defn.composites) != 1:
            raise CatalogError(
                f"{where}: {defn.code} has {len(defn.composites)} composites; name the cell "
                f"(<!-- COMPOSITE {defn.code} CELL -->)"
            )
        return defn.composites[0]
    for comp in defn.composites:
        if comp.cell == cell:
            return comp
    raise CatalogError(f"{where}: {defn.code} has no composite on {cell}")


def composite_block(defs, code: str, cell: str | None, ws: Path, sizes: _Sizes) -> str:
    """One P7 composite's catalog block (without the fence)."""
    where = f"COMPOSITE {code}" + (f" {cell}" if cell else "")
    defn = _definition(defs, code, where)
    comp = _composite(defn, cell, where)
    partner = _definition(defs, comp.partner, where)
    _, c1 = _read(ws, f"{code}/{comp.cell}_P1.yaml")
    rel = composite_path(ws, code, comp.cell)
    text7, c7 = _read(ws, rel)
    hdr, secs = raw_sections(text7)
    c1_cons = list(c1.get("constraints") or [])
    c7_cons = list(c7.get("constraints") or [])

    out = list(hdr)
    out += [f"claim: {code}", f"partner: {comp.partner}", f"cell: {comp.cell}", "set:"]
    out += _set_lines(secs, _changed(c1, c7), 2)
    out += _dump_under("drop_constraints", [c for c in c1_cons if c not in c7_cons], 0)
    out.append("add_constraints:")
    raw_cons = secs.get("constraints", [])
    if len(raw_cons) != len(c7_cons):
        raise CatalogError(f"{rel}: {len(raw_cons)} constraint entries parse to {len(c7_cons)}")
    for c, (_name, lines) in zip(c7_cons, raw_cons, strict=True):
        if c not in c1_cons:
            out += _reindent(lines, 2)
    primary = [
        {"id": d.id, "role": "primary", "expected": "present", "strength": "clear"}
        for d in (defn, partner)
    ]
    label = {
        "scenarios": primary + [s.label() for s in defn.secondary + comp.secondary],
        "opportunities": _sized(_cell_opportunities(defn, partner, comp.cell), sizes, rel, c7),
        "interactions": [{"a": defn.id, "b": partner.id, "type": comp.interaction}],
    }
    out.append("label:")
    for k, v in label.items():
        out += _dump_under(k, v, 2)
    text = "\n".join(out) + "\n"
    _check_composite(text, c1, c7, where)
    return text


def _check_composite(text: str, c1: dict, c7: dict, where: str) -> None:
    """Parse a composite block back: P1 plus ``set``, less ``drop_constraints``, plus
    ``add_constraints`` must give the composite's fields and constraints (in any order) and
    hold its helpers."""
    try:
        d = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise CatalogError(f"{where}: the block does not parse ({e})") from e
    helpers = copy.deepcopy(c1.get("helpers") or {})
    fields = copy.deepcopy(c1["fields"])
    _apply(helpers, fields, d.get("set"))
    drop = d.get("drop_constraints") or []
    cons = [c for c in c1.get("constraints") or [] if c not in drop]
    cons += list(d.get("add_constraints") or [])
    if fields != c7["fields"]:
        raise CatalogError(f"{where}: fields differ from the composite candidate's")
    for k, v in (c7.get("helpers") or {}).items():
        if helpers.get(k) != v:
            raise CatalogError(f"{where}: helper {k} differs from the composite candidate's")
    if sorted(cons) != sorted(c7.get("constraints") or []):
        raise CatalogError(f"{where}: constraints differ from the composite candidate's")


# ---------------------------------------------------------------- assemble


def assemble(
    template_text: str,
    workspace_dir: str | Path,
    definitions=None,
    out_path: str | Path | None = None,
    keep_sizes: bool = True,
) -> str:
    """Fill a catalog template: each ``<!-- BLOCK CODE CELL -->`` and ``<!-- COMPOSITE CODE
    [CELL] -->`` marker becomes its fenced block, built from the workspace's candidates and the
    definitions (a mapping code -> Definition or an iterable of them; default
    ``definition.load_all()``). Writes ``out_path`` when given and returns the text. With
    ``keep_sizes`` the sizes in ``<workspace>/sizes.json`` are reused where the candidate's seed
    still matches, and new measurements are written back; without it every size is measured
    and the file is left alone. Raises CatalogError for an unknown scenario or cell, a missing
    candidate, a failed size or a block that does not parse back to its candidates."""
    ws = Path(workspace_dir)
    defs = _definitions(definitions)
    sizes = _Sizes(ws, keep_sizes)

    def block(m):
        return _fenced(cell_block(defs, m.group(1), m.group(2), ws, sizes))

    def composite(m):
        return _fenced(composite_block(defs, m.group(1), m.group(2), ws, sizes))

    text = BLOCK.sub(block, template_text)
    text = COMPOSITE.sub(composite, text)
    sizes.save()
    if out_path is not None:
        Path(out_path).write_text(text)
    return text


# ---------------------------------------------------------------- unpack


def _candidate_text(
    header: list[str], permutation: str, claim: str, persona: str, secs: dict
) -> str:
    """A full candidate file: header comments, the spec keys, then helpers, fields and
    constraints with their entries at indent 2."""
    out = list(header)
    out += [
        f"permutation: {permutation}",
        f"claim: {claim}",
        f"persona: {persona}",
        "as_of: 2026-01",
        "record_version: 0.1.0",
    ]
    for part in PARTS:
        entries = secs.get(part, [])
        if not entries:
            out.append(f"{part}: " + ("[]" if part == "constraints" else "{}"))
            continue
        out.append(f"{part}:")
        for _name, lines in entries:
            out += _reindent(lines, 2)
    return "\n".join(out) + "\n"


def _with_set(secs: dict, changes: list[list]) -> dict:
    """Candidate sections with the ``set`` entries applied so that, read back, the changed
    entries come in ``set`` order (which ``assemble`` writes them in). Within helpers and within
    fields, an entry whose name already comes after the previous ``set`` entry is replaced in
    place; any other (new, or out of order and moved) goes just before the next ``set`` entry
    that will stay in place, or else right after the previous one."""
    out = {part: [list(e) for e in secs.get(part, [])] for part in PARTS}
    for part in ("helpers", "fields"):
        entries = out[part]
        todo = [(n, lines) for n, lines in changes if n.startswith("_") == (part == "helpers")]
        cursor = -1  # index of the last set entry placed
        for i, (name, lines) in enumerate(todo):
            names = [e[0] for e in entries]
            if name in names and names.index(name) > cursor:
                cursor = names.index(name)
                entries[cursor][1] = list(lines)
                continue
            if name in names:
                del entries[names.index(name)]
                cursor -= 1
                names = [e[0] for e in entries]
            stay = [names.index(n) for n, _ in todo[i + 1 :] if n in names]
            stay = [k for k in stay if k > cursor]
            cursor = stay[0] if stay else cursor + 1
            entries.insert(cursor, [name, list(lines)])
    return out


def _claim_id(defs: dict[str, Definition], code: str) -> str:
    if code in defs:
        return defs[code].id
    return scenario_definition.validator_claims().get(code, code)


def _record(recorded: dict, rel: str, text: str, pairs, catalog_opps) -> None:
    """Keep the catalog's sizes for an unpacked candidate, matched to the definition's
    opportunities by position, scenario and action."""
    cand = yaml.safe_load(text)
    found = {}
    for (scenario, o), entry in zip(pairs, catalog_opps or [], strict=False):
        if (
            o.size
            and isinstance(entry, dict)
            and entry.get("scenario") == scenario
            and entry.get("action") == o.action
            and "size_per_year" in entry
        ):
            found[_size_key(o.size)] = list(entry["size_per_year"])
    if found:
        recorded[rel] = {"seed": sampling_seed(cand), "sizes": found}


def _write(ws: Path, rel: str, text: str) -> None:
    path = ws / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _unpack_cell(body: str, d: dict, ws: Path, defs: dict, recorded: dict) -> None:
    code, cell, persona = d["code"], d["cell"], d["persona"]
    claim = _claim_id(defs, code)
    top = _children(body.splitlines(), 0)
    kids = {key: (comments, sub) for key, comments, sub in top}
    p1 = {part: [] for part in PARTS}
    p1.update((k, _entries(sub)) for k, _c, sub in _children(kids["p1"][1], 2) if k in PARTS)
    texts = {1: _candidate_text(top[0][1], f"{code}-1-{cell}", claim, persona, p1)}
    for n in (2, 3):
        comments, sub = kids.get(f"p{n}", ([], []))
        slot = {k: _entries(b) for k, _c, b in _children(sub, 2)}
        secs = _with_set(p1, slot.get("set", []))
        secs["constraints"] = slot.get("constraints", p1["constraints"])
        texts[n] = _candidate_text(comments, f"{code}-{n}-{cell}", claim, persona, secs)
    for n, text in texts.items():
        _write(ws, f"{code}/{cell}_P{n}.yaml", text)
    defn = defs.get(code)
    if defn is None:
        return
    partner_code = defn.options(cell).partner
    pairs = _cell_opportunities(defn, defs.get(partner_code) if partner_code else None, cell)
    for n in (1, 2):
        opps = (d.get(f"p{n}") or {}).get("opportunities")
        _record(recorded, f"{code}/{cell}_P{n}.yaml", texts[n], pairs, opps)


def _unpack_composite(body: str, d: dict, ws: Path, defs: dict, recorded: dict) -> None:
    code, cell = d["claim"], d["cell"]
    rel1 = f"{code}/{cell}_P1.yaml"
    text1, c1 = _read(ws, rel1)
    _, secs1 = raw_sections(text1)
    cons1 = secs1.get("constraints", [])
    if len(cons1) != len(c1.get("constraints") or []):
        raise CatalogError(f"{ws / rel1}: constraint entries do not match the parsed list")
    top = _children(body.splitlines(), 0)
    kids = {key: sub for key, _c, sub in top}
    secs = _with_set(secs1, _entries(kids.get("set", [])))
    drop = d.get("drop_constraints") or []
    kept = [e for e, c in zip(cons1, c1["constraints"] or [], strict=True) if c not in drop]
    secs["constraints"] = kept + _entries(kids.get("add_constraints", []))
    claim = _claim_id(defs, code)
    text = _candidate_text(top[0][1], f"{code}-7-{cell}", claim, c1.get("persona", ""), secs)
    rel = f"{code}/{cell}_P7.yaml"
    _write(ws, rel, text)
    defn = defs.get(code)
    if defn is None or d.get("partner") not in defs:
        return
    pairs = _cell_opportunities(defn, defs[d["partner"]], cell)
    _record(recorded, rel, text, pairs, (d.get("label") or {}).get("opportunities"))


def unpack(catalog_path: str | Path, workspace_dir: str | Path, definitions=None) -> str:
    """Write the candidates a catalog file's blocks describe into the workspace and return its
    template (the prose with markers in place of the blocks).

    Each cell block gives ``<CODE>/<CELL>_P1.yaml`` (the block's header and raw lines), and
    ``_P2.yaml`` and ``_P3.yaml`` (P1 with the slot's ``set`` entries in place and its
    ``constraints``, when listed, in place of P1's; the slot's header comments). Each composite
    gives ``<CODE>/<CELL>_P7.yaml`` (P1 with ``set``, without ``drop_constraints``, then
    ``add_constraints``). The blocks' opportunity sizes are recorded in
    ``<workspace>/sizes.json`` for the candidates written, matched to the definitions'
    opportunities. Existing candidate files of those names are overwritten. Other YAML blocks
    stay in the template as they are."""
    ws = Path(workspace_dir)
    defs = _definitions(definitions)
    text = Path(catalog_path).read_text()
    found = []
    for m in FENCE.finditer(text):
        try:
            d = yaml.safe_load(m.group(1))
        except yaml.YAMLError:
            d = None
        if isinstance(d, dict) and {"code", "cell", "p1"} <= d.keys():
            found.append((m, "cell", d))
        elif isinstance(d, dict) and {"claim", "partner", "cell", "label"} <= d.keys():
            found.append((m, "composite", d))
    per_code: dict[str, int] = {}
    for _m, kind, d in found:
        if kind == "composite":
            per_code[d["claim"]] = per_code.get(d["claim"], 0) + 1
    recorded: dict = {}
    markers = {}
    for m, kind, d in found:
        if kind == "cell":
            _unpack_cell(m.group(1), d, ws, defs, recorded)
            markers[m.start()] = f"<!-- BLOCK {d['code']} {d['cell']} -->"
    for m, kind, d in found:
        if kind == "composite":
            _unpack_composite(m.group(1), d, ws, defs, recorded)
            several = per_code[d["claim"]] > 1
            markers[m.start()] = f"<!-- COMPOSITE {d['claim']}" + (
                f" {d['cell']} -->" if several else " -->"
            )
    sizes_path = ws / SIZES_FILE
    data = json.loads(sizes_path.read_text()) if sizes_path.exists() else {}
    data.update(recorded)
    if data:
        ws.mkdir(parents=True, exist_ok=True)
        sizes_path.write_text(json.dumps(data, indent=1) + "\n")
    return FENCE.sub(lambda m: markers.get(m.start(), m.group(0)), text)
