"""autotune: the cell-tuning loop of the scenario-spec-builder skill, run in code.

``run(code, cell, slots, max_rounds, draws, work, scenarios, overwrite)`` is the body of the
typed tool ``tools.autotune`` (DESIGN.md, "Autotune"). For one cell it does what an agent
did by hand before (now references/tuning.md, "Hand repair", steps H1-H5), with the same tools
and the structured edits the reports carry (``next_edits``, ``edits.apply_ops``):

- P1 written by ``plan`` and still untouched: step H1 (``tools.step6_options``: the key helper
  on its bad side, the causes), then step H2 (``sample``'s ``next_edits``: delete the guard of
  the moved helper it names, sample again) until sample says ``measure``;
- each slot (P1, P2, P3, then P7 on a composite's cell): ``measure``; on a fail, the first
  option of ``next_edits[0]`` (the second exactly when the or-rule says: the same move took
  the first option last round and ``measure`` lists its check under ``stalled``), one header
  line ``# Round n (Px): <check> <value> vs <bound>: <the edit>.``, ``measure`` again; the stop
  rules 1-4 end a slot as ``not_built`` and the later slots as ``not_reached``;
- P2 and P3 come from ``derive`` and P7 from a copy of P1 (step H5: the partner's isolation
  deleted, its key helper on its bad side, its causes added), unless the file exists and
  autotune did not write it (``overwrite`` derives it afresh all the same);
- the header notes (SKILL.md, "Header notes") for each passing file it edited, the factual
  lines only (a Household line marked ``tools.PROSE_TODO`` is left to the agent), and the
  ``# NOT BUILT: <reason>`` line for a slot it could not build. A slot whose header already
  ends a stop rule's NOT BUILT line is not tuned again.

The per-round log goes to ``<CODE>/reports/<CELL>_autotune.json`` (every call's rounds). Same
files and seeds, same files and rows: nothing here reads the clock but the result's
``seconds``.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import re
import textwrap
import time
from collections import Counter, defaultdict
from pathlib import Path

import yaml

from . import catalog, cells, edits, harness, tools
from .tools import PROSE_TODO, REPORTS, ToolError

SLOTS = ("P1", "P2", "P3", "P7")
MAX_ROUNDS = 8  # stop rule 1
SAME_CHECK = 3  # stop rule 2: the same check failed this many rounds in a row ...
OPTIONS_TRIED = 2  # ... and both options (the first two) of its move were tried
GIVE_UP = 2  # stop rule 4 (acceptance) and a level still failing after this many rounds
STEP7_MAX = 10  # sample rounds of step H2 at most (each deletes one guard)
WIDTH = 96  # header lines autotune writes are wrapped at this width
LOG = "{cell}_autotune.json"
PLAN_MARK = "P1 textbook. Drafted by plan from the"  # the first header line plan writes
SEEDS = tuple(inspect.signature(harness.measure).parameters["seeds"].default)
DERIVE_MARK = "by derive."  # in the first header line derive writes
_ROUND = re.compile(r"^# Round (\d+) \((P\d)\):")
_CONT = "#   "  # the continuation of a header line autotune wrapped
_KEYED = re.compile(r"#\s*[A-Z]{2} key dial \(line ")  # step H1's comment on the key helper
_STOP_RULE = re.compile(r"^stop rule (\d)")
_DIGITS = re.compile(r"-?\d[\d,]*(?:\.\d+)?")
# Header lines autotune writes and rewrites (other header lines stay as they are).
_OWNED = ("# Measured (measure, ", "# Leaks: ", "# Limitation: ", "# NOT BUILT: ")
_STATED = ("# Narrowing, stated:", "# Widening, stated:")
NOT_BUILT = "# NOT BUILT: "


class _Stop(Exception):
    """A slot that ends here: ``not_built`` with ``reason`` (``rule`` 1-4, or None for a move
    code cannot make, a hand repair), or ``not_reached`` (``reached`` false). ``keep``: the
    file already holds this NOT BUILT line (an earlier call's stop), so it is not rewritten."""

    def __init__(self, reason: str, rule: int | None = None, reached: bool = True, keep=False):
        super().__init__(reason)
        self.reason = reason
        self.rule = rule
        self.reached = reached
        self.keep = keep


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _content_sha(text: str) -> str:
    """The sha of what a file draws (its parsed YAML), so a comment or a header line written
    in words (SKILL step 8) does not count as a change: a P2 derived from P1 is derived again
    only when P1's helpers, fields or constraints changed."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError:
        return _sha(text)
    return _sha(json.dumps(data, sort_keys=True, default=str))


def _split(text: str) -> tuple[list[str], list[str]]:
    """(header lines, the rest): the header is every comment or blank line before the first
    line of YAML."""
    lines = text.split("\n")
    first = next(
        (i for i, x in enumerate(lines) if x.strip() and not x.lstrip().startswith("#")),
        len(lines),
    )
    return lines[:first], lines[first:]


def _groups(head: list[str]) -> list[list[str]]:
    """Header lines as logical lines: a line autotune wrapped and its ``#   `` continuations."""
    out: list[list[str]] = []
    for x in head:
        if x.startswith(_CONT) and out and out[-1][0].startswith("#"):
            out[-1].append(x)
        else:
            out.append([x])
    return out


def _flat(groups) -> list[str]:
    return [x for g in groups for x in g]


def _joined(group: list[str]) -> str:
    """A logical header line as one line of text."""
    return " ".join([group[0].rstrip(), *(x[len(_CONT) :].strip() for x in group[1:])])


def _wrapped(line: str) -> list[str]:
    """A header line autotune writes, wrapped at WIDTH: ``# `` first, ``#   `` after (so a
    later call knows the continuation lines belong to it). Ranges and expressions are never
    broken at a hyphen."""
    text = " ".join(str(line).split())
    text = text[1:].strip() if text.startswith("#") else text
    parts = textwrap.wrap(
        text, WIDTH - 2, subsequent_indent="  ", break_long_words=False, break_on_hyphens=False
    )
    return ["# " + p for p in parts] or ["#"]


def _with_header(text: str, lines: list[str]) -> str:
    """``text`` with ``lines`` added after the last header comment."""
    head, body = _split(text)
    at = max((i for i, x in enumerate(head) if x.lstrip().startswith("#")), default=-1) + 1
    return "\n".join(head[:at] + lines + head[at:] + body)


def not_built_reason(text: str) -> str | None:
    """The reason on a file's ``# NOT BUILT:`` header line (wrapped lines joined), or None."""
    for g in _groups(_split(text)[0]):
        if g[0].startswith(NOT_BUILT):
            return _joined(g)[len(NOT_BUILT) :].strip()
    return None


def _g(x) -> str:
    if isinstance(x, bool) or not isinstance(x, int | float):
        return str(x)
    return f"{x:g}" if abs(x) < 1e6 else f"{x:,.0f}"


def _bound(f: dict) -> str:
    return f"min {_g(f['min'])}" if "min" in f else f"max {_g(f.get('max'))}"


def _vs(f: dict) -> str:
    """``vs min 0.8``; a leak fails at its max as well (``leak_max``), so it reads ``at or over
    max 0.3``: a round line or a reason never reads like a pass."""
    if f["check"].startswith("leak:") and "max" in f:
        return f"at or over max {_g(f['max'])}"
    return f"vs {_bound(f)}"


def _said(f: dict) -> str:
    """A failed check in a round line or a reason: ``fire_rate 0.667 vs min 0.8``."""
    return f"{f['check']} {_g(f['value'])} {_vs(f)}"


def _leaf_text(leaf) -> str:
    """A helper or field leaf as a round line writes it: ``57-59``, ``60``, ``false``."""
    if not isinstance(leaf, dict):
        return "none" if leaf is None else str(leaf)
    for kind in ("uniform", "uniform_int"):
        if kind in leaf and isinstance(leaf[kind], list) and len(leaf[kind]) == 2:
            lo, hi = leaf[kind]
            return harness._span(float(lo), float(hi))
    if "fixed" in leaf:
        v = leaf["fixed"]
        if isinstance(v, bool) or v is None:
            return json.dumps(v)
        return harness._exact(v) if isinstance(v, int | float) else str(v)
    if "expr" in leaf:
        return "its expression"
    return cells.flow_leaf(leaf)


def _values(leaf):
    """``(lo, hi)`` of a numeric leaf, or the set of values of a choice or fixed one; None for
    an expression or anything else."""
    if not isinstance(leaf, dict):
        return None
    for kind in ("uniform", "uniform_int"):
        if kind in leaf and isinstance(leaf[kind], list) and len(leaf[kind]) == 2:
            return tuple(float(x) for x in leaf[kind])
    vals = leaf.get("choice") if "choice" in leaf else [leaf["fixed"]] if "fixed" in leaf else None
    if not isinstance(vals, list):
        return None
    if all(isinstance(v, int | float) and not isinstance(v, bool) for v in vals) and vals:
        return (float(min(vals)), float(max(vals)))
    return {json.dumps(v) for v in vals}


def _past(new, old) -> bool:
    """True when leaf ``new`` draws a value outside leaf ``old``'s range (or choices)."""
    a, b = _values(new), _values(old)
    if a is None or b is None or type(a) is not type(b):
        return False
    if isinstance(a, set):
        return not a <= b
    return a[0] < b[0] - 1e-9 or a[1] > b[1] + 1e-9


def _leaves(params: dict) -> dict:
    return {**(params.get("fields") or {}), **(params.get("helpers") or {})}


def _move_key(options: list) -> tuple:
    """Which move a report's ``next_edits[0]`` is, whatever its numbers: per option, each op's
    kind and target (a helper's name; a constraint or header line with its numbers blanked).
    Two rounds apply the same move when their keys are equal (the or-rule, stop rule 2)."""

    def op_key(op: dict) -> tuple:
        kind = op.get("op")
        if kind in ("set", "shift", "copy"):
            return (kind, op.get("name"))
        text = op.get("expr") or op.get("old") or op.get("line") or op.get("slot") or ""
        return (kind, _DIGITS.sub("#", str(text)))

    return tuple(tuple(op_key(op) for op in option) for option in options)


def _describe(ops: list, before: dict, after: dict) -> str:
    """What one option changed, in a round line's words: ``set _dial_ret_age to 57-59 (was
    58-61)``, ``add the constraint ...``, ``delete the constraint "..."``."""
    old, new = _leaves(before), _leaves(after)
    changed = [k for k in new if new[k] != old.get(k)]
    parts, said = [], set()
    for op in ops:
        kind = op["op"]
        if kind in ("set", "shift", "copy"):
            names = [op["name"]] if op.get("name") else [k for k in changed if k not in said]
            for name in names:
                if name in said:
                    continue
                said.add(name)
                was = f" (was {_leaf_text(old[name])})" if name in old else " (new)"
                parts.append(f"set {name} to {_leaf_text(new.get(name))}{was}")
        elif kind == "add_constraint":
            parts.append(f"add the constraint {op['expr']}")
        elif kind == "delete_constraint":
            parts.append(f'delete the constraint "{op["expr"]}"')
        elif kind == "replace_constraint":
            parts.append(f'"{op["old"]}" becomes "{op["new"]}"')
        elif kind == "header":
            line = str(op["line"]).lstrip("# ")
            what = line.split(",", 1)[0].lower() if line.split(",", 1)[0] else "a"
            parts.append(f"state the {what} in the header" if "stated" in line else "a header line")
        elif kind == "derive":
            parts.append(f"derive {op.get('slot')} again with overwrite")
    return "; ".join(dict.fromkeys(parts)) or "no edit"


def _check_value(check: str, report: dict):
    """The value a report gives a check: its failed entry's, else the measured rate."""
    for f in report.get("failed") or []:
        if f["check"] == check:
            return f["value"]
    name, _, sub = check.partition(":")
    if name in ("leak", "ride"):
        return (report.get("leaks") or {}).get(sub, (report.get("rides_along") or {}).get(sub))
    if name == "twin_outcome_rate":
        return (report.get("twin") or {}).get("outcome_rate")
    return report.get(name)


def or_rule(options: list, last: tuple | None, check: str, report: dict) -> int:
    """Which option of next_edits[0] to take (SKILL.md's or-rule): the second exactly when
    the same move (``_move_key``) took the first option for the same check last round and
    measure lists the check under ``stalled``; else the first. ``last`` is the previous
    round's ``(check, move key, option)``."""
    stalled = {s["check"] for s in report.get("stalled") or []}
    same = last == (check, _move_key(options), 0)
    return 1 if len(options) > 1 and same and check in stalled else 0


def _not_a_stop(options: list, pick: int) -> int:
    """A stop is the only move left (stop rule 3) only when no option edits the file: an option
    that is a stop gives way to the move's other option (of the first two) that is not."""
    if not any(op["op"] == "stop" for op in options[pick]):
        return pick
    for other in range(min(OPTIONS_TRIED, len(options))):
        if not any(op["op"] == "stop" for op in options[other]):
            return other
    return pick


def _slots(defn, cell: str, slots) -> list[str]:
    comp = any(c.cell == cell for c in defn.composites)
    if slots is None or slots == [] or slots == "":
        return ["P1", "P2", "P3"] + (["P7"] if comp else [])
    items = [slots] if isinstance(slots, str) else list(slots)
    wanted = [s.strip().upper() for x in items for s in str(x).split(",") if s.strip()]
    wanted = [f"P{s}" if s.isdigit() else s for s in wanted]
    bad = [s for s in wanted if s not in SLOTS]
    if bad:
        raise ToolError(
            f"autotune tunes P1, P2, P3 and P7, not {', '.join(bad)}",
            next="build makes P5 and P8 from P1: to repair one, autotune the cell's P1",
        )
    if "P7" in wanted and not comp:
        raise ToolError(
            f"{defn.code} lists no composite on {cell}, so it has no P7",
            next=f"autotune {defn.code} {cell} --slots P1,P2,P3",
        )
    return [s for s in SLOTS if s in wanted]


def _dial_words(kd) -> str:
    """A key dial's bad side as the harness writes it: ``bridge_years() above 3 (3
    included)``."""
    side = f"{kd.expr} {kd.bad_side} {tools._num(kd.line)}"
    return side + (f" ({tools._num(kd.line)} included)" if kd.line_is_bad else "")


class _Cell:
    """One autotune run on one cell: the slots in order, the log, the rows."""

    def __init__(self, defn, defs, cell, root, draws, max_rounds, work, scenarios, overwrite):
        self.defn, self.defs, self.cell = defn, defs, cell
        self.code = defn.code
        self.root, self.folder = root, root / defn.code
        self.draws, self.max_rounds = draws, max_rounds
        self.work, self.scenarios, self.overwrite = work, scenarios, overwrite
        self.log_path = self.folder / REPORTS / LOG.format(cell=cell)
        self.previous = self._read_log()
        self.files: dict[str, dict] = {}  # files written in this run: rel -> {sha, from}
        self.origin: dict[str, str] = {}  # file -> the P1 content sha it was derived from
        self.entries: list[dict] = []
        self.engine = ""
        self.prose: list[str] = []
        self.deleted: dict[str, dict] = {}  # P1 constraints deleted here: expr -> how
        self.added: dict[str, str] = {}  # P1 constraints added here: expr -> when
        self.gone: set[str] = set()  # every constraint deleted in this call (flat)
        self.key: str | None = None  # the key helper of the slot's latest report

    # ------------------------------------------------------------ files

    def rel(self, path: Path) -> str:
        return tools._rel(path, self.root)

    def path(self, slot: str) -> Path:
        return self.folder / f"{self.cell}_{slot}.yaml"

    def _read_log(self) -> dict:
        try:
            data = json.loads(self.log_path.read_text())
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def _mine(self, rel: str, text: str) -> dict | None:
        """The log's entry for a file autotune wrote and nobody changed since."""
        prev = (self.previous.get("files") or {}).get(rel)
        return prev if isinstance(prev, dict) and prev.get("sha") == _sha(text) else None

    def _logged(self, rel: str) -> bool:
        """True when an earlier call wrote this file or ran step H1 on it."""
        if rel in (self.previous.get("files") or {}):
            return True
        calls = [self.previous, *(self.previous.get("earlier") or [])]
        return any(
            e.get("file") == rel and e.get("step6")
            for call in calls
            for e in (call.get("entries") or [])
            if isinstance(e, dict)
        )

    def write(self, path: Path, text: str, source: str | None = None) -> None:
        """Write a file and log its sha; ``from`` (the P1 a derived file was made from, as
        ``_content_sha``) is kept through later edits, so a P2 or P3 is derived again only
        when P1 changed."""
        path.write_text(text)
        rel = self.rel(path)
        if source is not None:
            self.origin[rel] = source
        entry = {"sha": _sha(text)}
        if rel in self.origin:
            entry["from"] = self.origin[rel]
        self.files[rel] = entry

    # ------------------------------------------------------------ tools

    def measure(self, path: Path, slot: str) -> dict:
        r = tools.measure(
            str(path), slot=slot, draws=self.draws, work=self.work, scenarios=self.scenarios
        )
        if "status" not in r:
            raise _Stop(f"hand repair: measure {self.rel(path)} failed ({r.get('error')})")
        self.engine = r.get("engine", self.engine)
        key = r.get("key_helper") or {}
        self.key = key.get("helper") or self.key
        return r

    def apply(self, path: Path, ops: list, what: str) -> str:
        try:
            return edits.apply_ops(path, ops, work=self.root)
        except edits.EditError as e:
            raise _Stop(f"hand repair: {what}: its edit cannot be applied ({e})") from e

    def _derived(self, slot: str, out: dict, what: str) -> None:
        """A derive that wrote nothing: stop rule 3 when its ``next`` is a stop (a question
        for the owner), else a hand repair whose reason carries its ``next``."""
        if out.get("ok"):
            return
        nxt = str(out.get("next") or "")
        if nxt.startswith("stop rule 3"):
            raise _Stop(f"stop rule 3: {what} wrote nothing ({out.get('error')}); {nxt}", 3)
        raise _Stop(f"hand repair: {what} wrote nothing ({out.get('error')}); its next: {nxt}")

    # ------------------------------------------------------------ slots

    def run(self, wanted: list[str]) -> list[dict]:
        rows, blocked = [], None
        for slot in wanted:
            if blocked is not None:
                rows.append(self._row(slot, "not_reached", reason=blocked))
                continue
            entry = {"slot": slot, "file": self.rel(self.path(slot))}
            self.entries.append(entry)
            self.key = None
            try:
                rows.append(self.slot(slot, entry))
            except _Stop as e:
                status = "not_built" if e.reached else "not_reached"
                entry.update(status=status, reason=e.reason)
                if e.rule is not None:
                    entry["rule"] = e.rule
                if e.keep:
                    entry["earlier"] = True
                elif status == "not_built":
                    self._not_built(slot, e.reason)
                rows.append(self._row(slot, status, entry.get("report"), e.reason))
            if rows[-1]["status"] != "pass":
                blocked = f"{slot} is {rows[-1]['status'].replace('_', ' ')}"
        return rows

    def slot(self, slot: str, entry: dict) -> dict:
        path = self.path(slot)
        kind = self.prepare(slot, path, entry)
        entry["start"] = kind
        if kind in ("existing", "plan") and not entry.get("step6"):
            self._blocked(slot, path, entry)
        report = self.loop(slot, path, entry)
        entry.update(status="pass", report=report["saved"])
        self._notes(slot, path, kind, report, entry)
        return self._row(slot, "pass", report)

    def _blocked(self, slot: str, path: Path, entry: dict) -> None:
        """A file whose header ends an earlier stop's ``# NOT BUILT:`` line (a stop rule, or
        one the agent wrote by hand) is not tuned past it (SKILL.md, "Never do"): the slot is
        not_built again with that reason. These do not block: a hand repair's line (step 7),
        an engine fault's (the candidate is not at fault) and stop rule 1's when this call's
        ``max_rounds`` is above the limit that line names (a later call carries on)."""
        reason = not_built_reason(path.read_text())
        if not reason or reason.startswith(("hand repair", harness.ENGINE_FAULT)):
            return
        m = _STOP_RULE.match(reason)
        limit = re.search(r"\(the limit is (\d+)\)", reason)
        if m and m.group(1) == "1" and limit and self.max_rounds > int(limit.group(1)):
            return
        head = _split(path.read_text())[0]
        entry["rounds"] = []
        entry["rounds_total"] = sum(
            1 for x in head if (r := _ROUND.match(x)) and r.group(2) == slot
        )
        saved = self.folder / REPORTS / f"{path.stem}.json"
        if saved.exists():
            entry["report"] = self.rel(saved)
            try:
                old = json.loads(saved.read_text())
            except ValueError:
                old = {}
            entry["last"] = {
                "fire": old.get("fire_rate"),
                "outcome": old.get("outcome_rate"),
                "acceptance": old.get("acceptance"),
                "leaks": old.get("leaks") or {},
                "rides_along": old.get("rides_along") or {},
            }
        raise _Stop(reason, int(m.group(1)) if m else None, keep=True)

    def _row(self, slot: str, status: str, report=None, reason: str | None = None) -> dict:
        row = {"cell": self.cell, "slot": slot, "status": status}
        entry = next((e for e in self.entries if e["slot"] == slot), {})
        if status != "not_reached":
            row["rounds"] = entry.get("rounds_total", 0)
        if isinstance(report, dict):
            row["fire"] = report.get("fire_rate")
            row["outcome"] = report.get("outcome_rate")
            row["acceptance"] = report.get("acceptance")
            row["leaks"] = report.get("leaks") or {}
            row["rides_along"] = report.get("rides_along") or {}
            row["report"] = report.get("saved")
        elif status == "not_built":
            last = entry.get("last")
            if last:
                row.update({k: last.get(k) for k in ("fire", "outcome", "acceptance")})
                row["leaks"], row["rides_along"] = last["leaks"], last["rides_along"]
            row["report"] = entry.get("report", "none")
            if entry.get("rule") is not None:
                row["rule"] = entry["rule"]
        if reason:
            row["reason"] = reason
        return {k: v for k, v in row.items() if v is not None}

    # ------------------------------------------------------------ making the slot's file

    def prepare(self, slot: str, path: Path, entry: dict) -> str:
        """Make the slot's file ready to measure; returns how it started: ``plan`` (a P1 plan
        wrote), ``existing``, ``derived`` or ``copied``."""
        p1 = self.path("P1")
        if not p1.exists():
            raise ToolError(
                f"no {self.rel(p1)}",
                next=f"plan {self.code} (or unpack {self.code}) first, then autotune it",
            )
        if slot == "P1":
            text = p1.read_text()
            if self._needs_step6(text):
                self._step6(p1, text, entry)
                self._step7(p1, entry)
                return "plan"
            head = _split(text)[0]
            return "plan" if head and PLAN_MARK in head[0] else "existing"
        p1_text = p1.read_text()
        if self._needs_step6(p1_text):
            raise _Stop(
                f"P1 is not tuned yet (plan wrote it): autotune {self.code} {self.cell} with P1",
                reached=False,
            )
        if not_built_reason(p1_text) is not None:
            raise _Stop("P1 is not built (its header ends with a NOT BUILT line)", reached=False)
        p1_sha = _content_sha(p1_text)
        exists = path.exists()
        mine = self._mine(self.rel(path), path.read_text()) if exists else None
        if mine is not None and "from" in mine:
            self.origin[self.rel(path)] = mine["from"]
        # Kept as it is: a file autotune did not derive, or derived from this very P1.
        if exists and not self.overwrite and (mine or {}).get("from") in (None, p1_sha):
            return "existing"
        if slot == "P7":
            self._p7(p1_text, path, p1_sha, entry)
            return "copied"
        out = tools.derive(
            self.code, self.cell, slot, work=self.work, scenarios=self.scenarios, overwrite=True
        )
        entry["derive"] = {k: v for k, v in out.items() if k not in ("ok",)}
        self._derived(slot, out, f"derive {self.code} {self.cell} {slot}")
        self.write(path, path.read_text(), source=p1_sha)
        return "derived"

    def _needs_step6(self, text: str) -> bool:
        """A P1 that plan wrote and nobody tuned: plan's first header line, no round line, no
        helper line ending step H1's ``# <CODE> key dial (line N)`` comment, and no earlier
        call that wrote it or ran step H1 on it (so step H1 is never done twice, even when
        the definition's helper is not in the cell template)."""
        head, body = _split(text)
        if not head or PLAN_MARK not in head[0] or any(_ROUND.match(x) for x in head):
            return False
        if any(_KEYED.search(x) for x in body):
            return False
        return not self._logged(self.rel(self.path("P1")))

    def _step6(self, path: Path, text: str, entry: dict) -> None:
        params = yaml.safe_load(text)
        far = tools._out_of_reach(self.defn, self.cell, params)
        options = tools.step6_options(self.defn, self.defs, self.cell, params, far)
        option = options[0]
        entry["step6"] = option
        stop = next((op for op in option if op["op"] == "stop"), None)
        if stop is not None:
            raise _Stop(_rule3(stop["reason"]), 3)
        new = self.apply(path, option, "step H1")
        for op in option:
            if op["op"] == "add_constraint":
                self.added[op["expr"]] = "step H1"
        self.write(path, new)

    def _step7(self, path: Path, entry: dict, helper: str | None = None) -> None:
        """Hand repair step H2: sample, delete the guard of the moved helper sample names,
        sample again. ``helper`` (P7: the partner's key helper moved in step H5): delete a
        rejecting guard of that helper instead of following sample's ``next``."""
        steps = entry.setdefault("step7", [])
        for _ in range(STEP7_MAX):
            s = tools.sample(str(path), work=self.work, scenarios=self.scenarios)
            record = {k: s.get(k) for k in ("acceptance", "rejected_by", "next")}
            steps.append(record)
            options = s.get("next_edits")
            if not options:  # cannot be sampled: measure reports it
                return
            guards = harness._guards(path)
            if helper is not None:
                floor = harness.COMMON_TARGETS["acceptance_min"]
                causes = {
                    harness._flat(c) for d in (self.defn, self.partner()) if d for c in d.cause
                }
                worst = [
                    c
                    for c in (s.get("rejected_by") or {})
                    if helper in guards.get(c, ()) and harness._flat(c) not in causes
                ]
                if (s.get("acceptance") or 0) >= floor or not worst:
                    return
                option = [{"op": "delete_constraint", "expr": worst[0]}]
            else:
                option = options[0]
            record["ops"] = option
            if any(op["op"] in edits.CALLER_OPS for op in option):
                return
            new = self.apply(path, option, f"step H2 ({s.get('next')})")
            for op in option:
                if op["op"] == "delete_constraint":
                    self.gone.add(harness._flat(op["expr"]))
                    if path == self.path("P1"):
                        share = (s.get("rejected_by") or {}).get(op["expr"])
                        self.deleted[op["expr"]] = {
                            "when": "after sample",
                            "guard": ", ".join(guards.get(op["expr"], [])),
                            "share": share,
                        }
            self.write(path, new)

    def partner(self):
        comp = next((c for c in self.defn.composites if c.cell == self.cell), None)
        return self.defs.get(comp.partner) if comp else None

    def _p7(self, p1_text: str, path: Path, p1_sha: str, entry: dict) -> None:
        """Hand repair step H5 in code: P1 copied under the composite's header and
        permutation; the constraints that keep the partner healthy deleted (its isolation, a
        bound on its dial that excludes the bad side, a line commented ``not <PARTNER>``), its
        key helper moved to its bad side as step H1 moves P1's
        (``harness.bad_side_move`` for the partner), its causes added; then step H2 for that
        helper's guards."""
        self.write(path, self._p7_text(p1_text), source=p1_sha)
        entry["copied"] = self.rel(self.path("P1"))
        partner = self.partner()
        if partner is None:
            return
        params = yaml.safe_load(path.read_text())
        held = [str(c) for c in params.get("constraints") or []]
        mine = {harness._flat(c) for c in self.defn.cause}
        iso = {harness._flat(c) for c in partner.isolation}
        drop = [
            c
            for c in held
            if harness._flat(c) not in mine
            and (
                harness._flat(c) in iso
                or harness._keeps_healthy(partner, c)
                or re.search(rf"\bnot {partner.code}\b", self._comment(path, c) or "")
            )
        ]
        ops = [{"op": "delete_constraint", "expr": c} for c in drop]
        trimmed = dict(params, constraints=[c for c in held if c not in drop])
        options = tools.step6_options(partner, self.defs, self.cell, trimmed)
        option = options[0]
        stop = next((op for op in option if op["op"] == "stop"), None)
        if stop is not None:
            raise _Stop(_rule3(f"{partner.code}'s key dial in the P7 copy: {stop['reason']}"), 3)
        ops += option
        entry["step6"] = ops
        self.gone |= {harness._flat(c) for c in drop}
        self.write(path, self.apply(path, ops, "step H5"))
        moved = next((op["name"] for op in option if op["op"] == "set"), None)
        if moved:
            self._step7(path, entry, helper=moved)

    @staticmethod
    def _comment(path: Path, constraint: str) -> str | None:
        """The trailing comment of a constraint's line in the file, or None."""
        flat = harness._flat(constraint)
        for line in path.read_text().splitlines():
            code, _, comment = line.partition("#")
            if flat and flat in harness._flat(code) and line.lstrip().startswith("-"):
                return comment
        return None

    def _p7_text(self, p1_text: str) -> str:
        """P1 copied as the composite's candidate (hand repair step H5): its own header and
        permutation, P1's body."""
        comp = next(c for c in self.defn.composites if c.cell == self.cell)
        partner = self.defs.get(comp.partner)
        pid = partner.id if partner else comp.partner
        perm = f"{self.code}-7-{self.cell}"
        head = [
            f"# {perm}  {self.defn.id} with {pid}, P7 composite, copied from {self.cell}_P1.yaml "
            "by autotune.",
            f"# Household: {PROSE_TODO}: what the composite draws, in words, with its ranges.",
        ]
        if partner is not None:
            head += _wrapped(
                f"# {comp.partner}'s key dial on its bad side ({_dial_words(partner.key_dial)}): "
                f"in the copy its isolation is deleted, its key helper moved and its causes "
                "added (hand repair step H5); the rounds below repair the rest."
            )
        _old, body = _split(p1_text)
        body = [
            re.sub(r"^permutation:.*$", f"permutation: {perm}", x)
            if x.startswith("permutation:")
            else x
            for x in body
        ]
        return "\n".join(head + body)

    # ------------------------------------------------------------ the rounds

    def loop(self, slot: str, path: Path, entry: dict) -> dict:
        head, _body = _split(path.read_text())
        prior = [int(m.group(1)) for x in head if (m := _ROUND.match(x)) and m.group(2) == slot]
        number, count = max(prior, default=0), len(prior)
        entry["rounds_before"] = count
        rounds = entry.setdefault("rounds", [])
        history: list[dict] = []  # {check: value} failing after each round of this run
        tried: dict[tuple, set] = defaultdict(set)  # (check, move key) -> options applied
        applied: dict[tuple, list] = defaultdict(list)  # (check, move key) -> its rounds
        spent: Counter = Counter()  # rounds spent on a check's moves while it kept failing
        last = None  # (check, move key, option) of the previous round
        report = self.measure(path, slot)
        while True:
            entry["rounds_total"] = count
            entry["report"] = report["saved"]
            entry["last"] = {
                "fire": report.get("fire_rate"),
                "outcome": report.get("outcome_rate"),
                "acceptance": report.get("acceptance"),
                "leaks": report.get("leaks") or {},
                "rides_along": report.get("rides_along") or {},
            }
            if rounds:
                rounds[-1]["after"] = _check_value(rounds[-1]["check"], report)
                rounds[-1]["status_after"] = report["status"]
            if report["status"] == "pass":
                return report
            failed = report["failed"]
            first = failed[0]
            check = first["check"]
            said = _said(first)
            moves = report.get("next_moves") or []
            options = (report.get("next_edits") or [[]])[0]
            move = moves[0] if moves else ""
            key = _move_key(options)
            if rounds:
                history.append({f["check"]: f["value"] for f in failed})
                for c in list(spent):
                    if c not in history[-1]:
                        spent[c] = 0
                self._stop_rules(report, history, tried, applied, spent, key, options)
            if not options:
                raise _Stop(f"hand repair: {said}: the report names no edit ({move})")
            pick = _not_a_stop(options, or_rule(options, last, check, report))
            pick = self._no_guard_back(options, pick, said)
            option = [dict(op) for op in options[pick]]
            stop = next((op for op in option if op["op"] == "stop"), None)
            if stop is not None:
                reason = stop.get("reason") or move
                if stop.get("rule") == 3:
                    raise _Stop(_rule3(reason), 3)
                if reason.startswith(harness.ENGINE_FAULT):
                    raise _Stop(reason)  # not the candidate's fault: a question for the owner
                raise _Stop(f"hand repair: {said}: {reason}")
            if count >= self.max_rounds:
                tried_text = "; ".join(r["edit"] for r in rounds[-2:]) or "no round in this run"
                plural = "" if count == 1 else "s"
                raise _Stop(
                    f"stop rule 1: {count} round{plural} without a pass (the limit is "
                    f"{self.max_rounds}); last {said}; last edits: {tried_text}",
                    1,
                )
            before_text = path.read_text()
            before = yaml.safe_load(before_text)
            guards = harness._guards(path)
            new = self._edit(slot, path, option, said, move, before_text)
            number += 1
            count += 1
            new = self._widening(slot, path, option, new, number, check)
            edit = _describe(option, before, yaml.safe_load(new))
            new = _with_header(new, _wrapped(f"# Round {number} ({slot}): {said}: {edit}."))
            self.write(path, new)
            self._track(slot, option, number, guards)
            tried[(check, key)].add(pick)
            applied[(check, key)].append(number)
            spent[check] += 1
            last = (check, key, pick)
            rounds.append(
                {
                    "round": number,
                    "check": check,
                    "value": first["value"],
                    "bound": {k: first[k] for k in ("min", "max") if k in first},
                    "move": move,
                    "option": pick,
                    "ops": option,
                    "edit": edit,
                }
            )
            report = self.measure(path, slot)

    @staticmethod
    def _stop_rules(report, history, tried, applied, spent, key, options) -> None:
        """Stop rules 4, the level rule and 2, on a report measured after a round of this
        call, for the check whose move would be applied next (the first failed one): rule 4
        and the level rule first, since they name what failed more exactly. ``history``
        holds the failing checks' values after each round; ``key`` and ``options`` are the
        report's next_edits[0]."""
        first = report["failed"][0]
        c = first["check"]
        if c == "acceptance" and spent[c] >= GIVE_UP:
            raise _Stop(
                f"stop rule 4: acceptance {_g(first['value'])} {_vs(first)} after "
                f"{spent[c]} rounds of its moves",
                4,
            )
        if c.startswith("level:") and spent[c] >= GIVE_UP:
            raise _Stop(
                f"stop rule 3: {c} {_g(first['value'])} {_vs(first)} is still outside "
                f"after {spent[c]} rounds of its moves: a definition change (the level)",
                3,
            )
        width = min(OPTIONS_TRIED, len(options))
        recent = history[-SAME_CHECK:]
        if width == 0 or len(recent) < SAME_CHECK or not all(c in h for h in recent):
            return
        if not tried.get((c, key), set()) >= set(range(width)):
            return
        values = ", ".join(_g(h[c]) for h in recent)
        both = "both options of its move were" if width > 1 else "the only option of its move was"
        nums = applied.get((c, key)) or []
        which = f"round{'s' if len(nums) > 1 else ''} {', '.join(map(str, nums))}"
        raise _Stop(
            f"stop rule 2: {c} failed {SAME_CHECK} rounds in a row ({values} {_vs(first)}) "
            f"and {both} tried ({which})",
            2,
        )

    def _no_guard_back(self, options: list, pick: int, said: str) -> int:
        """Never add back a constraint deleted here (a guard of the moved helper, which
        rejects every draw): the move's other option, else stop rule 3."""

        def back(option):
            return [
                op["expr"]
                for op in option
                if op["op"] == "add_constraint" and harness._flat(op["expr"]) in self.gone
            ]

        if not back(options[pick]):
            return pick
        for other in range(min(OPTIONS_TRIED, len(options))):
            if other != pick and not back(options[other]):
                return other
        raise _Stop(
            f"stop rule 3: {said}: its move adds back {', '.join(back(options[pick]))}, deleted "
            "earlier because it rejected every draw, and has no other option",
            3,
        )

    def _edit(self, slot, path, option, said, move, before_text) -> str:
        """The file's text with one option applied: a file edit, or derive's rewrite (the
        slot's round lines added back). An edit that changes nothing is a stop."""
        kinds = {op["op"] for op in option}
        if "measure" in kinds:
            raise _Stop(f"hand repair: {said}: the move measures another file ({move})")
        if "derive" in kinds:
            op = next(op for op in option if op["op"] == "derive")
            out = tools.derive(
                self.code, self.cell, op.get("slot") or slot, work=self.work,
                scenarios=self.scenarios, overwrite=True,
            )  # fmt: skip
            self._derived(slot, out, f"{said}: derive")
            new = path.read_text()
            path.write_text(before_text)  # written again below, with the round lines
            for g in _groups(_split(before_text)[0]):
                m = _ROUND.match(g[0])
                if m and m.group(2) == slot:
                    new = _with_header(new, g)
            if _split(new)[1] == _split(before_text)[1]:
                raise _Stop(f"hand repair: {said}: derive gave the same file ({move})")
            p1 = _content_sha(self.path("P1").read_text())
            self.origin[self.rel(path)] = p1
            return new
        new = self.apply(path, option, f"{said}: {move}")
        if new == before_text:
            raise _Stop(f"hand repair: {said}: the edit changed nothing ({move})")
        return new

    def _widening(self, slot, path, option, new: str, number: int, check: str) -> str:
        """A set that draws a helper or field past the cell template's range (not the key
        helper, not a ``_dial_`` helper: moving those is the point) and that no header line
        states yet gets ``# Widening, stated: ...`` in the header (its op added to the round's
        option) and an item in ``prose``: the skill needs both for any widening."""
        base = cells.base_cell(self.cell)
        template = _leaves(cells.load_template(base))
        after = _leaves(yaml.safe_load(new) or {})
        head = [_joined(g) for g in _groups(_split(new)[0])]
        lines = []
        for op in [op for op in option if op["op"] == "set" and op.get("name")]:
            name = op["name"]
            if name == self.key or name.startswith("_dial_") or name not in template:
                continue
            if not _past(after.get(name), template[name]):
                continue
            if any(x.startswith(f"# Widening, stated: {name} ") for x in head + lines):
                continue
            was = _leaf_text(template[name])
            now = _leaf_text(after.get(name))
            lines.append(
                f"# Widening, stated: {name} {now}, past the {base} template's {was}, because "
                f"round {number}'s {check} move draws it there."
            )
            self.prose.append(
                f"{self.rel(path)}: round {number} draws {name} from {now}, past the {base} "
                f"template's {was}: say so in a sentence of notes.md's prose (SKILL step 9)"
            )
        for line in lines:
            option.append({"op": "header", "line": line})
            new = _with_header(new, [line])
        return new

    def _track(self, slot: str, option: list, number: int, guards: dict) -> None:
        """P1's constraints added and deleted by the rounds, for its Isolation line."""
        for op in option:
            if op["op"] == "delete_constraint":
                self.gone.add(harness._flat(op["expr"]))
        if slot != "P1":
            return
        for op in option:
            if op["op"] == "add_constraint":
                self.added[op["expr"]] = f"round {number}"
            elif op["op"] == "delete_constraint":
                self.deleted[op["expr"]] = {
                    "when": f"in round {number}",
                    "guard": ", ".join(guards.get(op["expr"], [])),
                    "share": None,
                }

    # ------------------------------------------------------------ header notes

    def _not_built(self, slot: str, reason: str) -> None:
        """The stop rules' ``# NOT BUILT: <reason>`` line at the end of the header."""
        path = self.path(slot)
        if not path.exists():
            return
        text = path.read_text()
        head, body = _split(text)
        head = _flat(g for g in _groups(head) if not g[0].startswith(NOT_BUILT))
        head = _trim(head) + _wrapped(f"{NOT_BUILT}{reason}")
        new = "\n".join(head + body)
        if new != text:
            self.write(path, new)

    def _notes(self, slot: str, path: Path, kind: str, report: dict, entry: dict) -> None:
        """The header notes on a passing file (SKILL.md, "Header notes"): the factual lines."""
        text = path.read_text()
        head, body = _split(text)
        groups = _groups(head)
        rounds = [g for g in groups if _ROUND.match(g[0])]
        stale = any(g[0].startswith(NOT_BUILT) for g in groups)
        edited = self.rel(path) in self.files
        plan_head = bool(head) and PLAN_MARK in head[0]
        # Edited by hand since autotune last wrote it, or carrying hand round lines (a hand
        # repair): its notes are refreshed. Any other file the log does not know is left as it is.
        known = self.rel(path) in (self.previous.get("files") or {})
        hand = (known or bool(rounds)) and self._mine(self.rel(path), text) is None
        if not (edited or plan_head or hand or stale):
            return
        facts = [self._measured(slot, report), self._leaks(slot, report)]
        if slot == "P1":
            facts.append(self._limitation(report))
        facts = [y for x in facts if x for y in _wrapped(x)]
        if plan_head and slot == "P1":
            stated = [g for g in groups if g[0].startswith(_STATED)]
            new_head = self._p1_head(report, path) + _flat(stated) + facts + _flat(rounds)
        elif edited or hand:
            kept = [g for g in groups if not _ROUND.match(g[0]) and not g[0].startswith(_OWNED)]
            new_head = _trim(_flat(kept)) + facts + _flat(rounds)
        else:  # only a stale NOT BUILT line
            new_head = _flat(g for g in groups if not g[0].startswith(NOT_BUILT))
        new = "\n".join(new_head + body)
        mine = entry.get("rounds") or []
        if any(PROSE_TODO in x for x in new_head):
            self.prose.append(f"{self.rel(path)}: the Household line ({PROSE_TODO})")
        elif head and DERIVE_MARK in head[0] and mine:
            self.prose.append(self._derive_stale(path, mine))
        elif kind == "existing" and edited and rounds:
            self.prose.append(
                f"{self.rel(path)}: its header lines and line comments were written before the "
                "round lines: check they still say what the file draws"
            )
        if new != text:
            self.write(path, new)

    def _derive_stale(self, path: Path, mine: list[dict]) -> str:
        """The prose item for a derived file that rounds changed: derive's own header lines
        (written before them) that the rounds' edits may have made stale."""
        ops = [op for r in mine for op in r["ops"]]
        lines = []
        if any(op["op"] in ("set", "shift", "copy") and op.get("name") == self.key for op in ops):
            lines.append("Key dial")
        if any("constraint" in op["op"] for op in ops):
            lines.append("Constraints")
        if any(op["op"] in ("set", "shift", "copy") and op.get("name") != self.key for op in ops):
            lines.append("helper")
        which = " and ".join(dict.fromkeys(lines)) or "header"
        nums = ", ".join(str(r["round"]) for r in mine)
        rounds = "rounds" if len(mine) > 1 else "round"
        return (
            f"{self.rel(path)}: derive's {which} lines were written before {rounds} "
            f"{nums}: say in words what the file now draws (SKILL step 8)"
        )

    def _p1_head(self, report: dict, path: Path) -> list[str]:
        """The P1 header template of SKILL.md ("Header notes") above the facts."""
        defn, kd = self.defn, self.defn.key_dial
        persona = catalog.cell_persona(defn, self.cell).replace("_", " ")
        side = "under" if kd.bad_side == "below" else "over"
        dial = f"{kd.expr} {side} {tools._num(kd.line)}"
        key = report.get("key_helper")
        if key and key.get("range"):
            lo, hi = key["range"]
            key_line = f"# Key dial: {key['helper']} {harness._span(lo, hi)} ({dial})."
        else:
            kdv = report.get("key_dial") or {}
            key_line = (
                f"# Key dial: {kd.expr} {_g(kdv.get('p10'))}-{_g(kdv.get('p90'))} (p10-p90; "
                f"{dial}; no key helper)."
            )
        params = yaml.safe_load(path.read_text())
        held = [str(c) for c in params.get("constraints") or []]
        selectors = [c for c in held if tools._forces_shortfall(c)]
        sel = "; ".join(
            f"{c} (added in {self.added[c]})" if c in self.added else c for c in selectors
        )
        base = cells.base_cell(self.cell)
        return [
            f"# {self.code}-1-{self.cell}  {defn.id}, {persona}, P1 textbook.",
            f"# Household: {PROSE_TODO}: what the {base} cell draws, in words, with its ranges.",
            *_wrapped(key_line),
            *_wrapped(f"# Selector: {sel or 'none'}."),
            *_wrapped(f"# Isolation: {self._isolation(held, selectors)}."),
        ]

    def _isolation(self, held: list[str], selectors: list[str]) -> str:
        """P1's constraints against the cell template's: the guards kept, each one deleted
        (when and why, if this run deleted it) and each constraint added that is neither a
        cause nor a selector."""
        base = cells.base_cell(self.cell)
        template = [str(c) for c in cells.load_template(base).get("constraints") or []]
        guards = harness._guards(cells.template_path(base))
        now = {harness._flat(c) for c in held}
        gone = [c for c in template if harness._flat(c) not in now]
        parts = [f"the {base} template's {'other ' if gone else ''}guards kept"]
        for c in gone:
            how = self.deleted.get(c) or {}
            guard = f" (guard {', '.join(guards[c])})" if guards.get(c) else ""
            when = f" {how['when']}" if how.get("when") else ""
            share = how.get("share")
            why = f": it rejected {share:.0%} of draws (sample)" if share is not None else ""
            parts.append(f'"{c}"{guard} deleted{when}{why}')
        known = {harness._flat(c) for c in [*template, *self.defn.cause, *selectors]}
        for c in held:
            if harness._flat(c) not in known:
                when = f" in {self.added[c]}" if c in self.added else ""
                parts.append(f'"{c}" added{when}')
        return "; ".join(parts)

    def _measured(self, slot: str, report: dict) -> str:
        parts = [
            f"fire {_g(report.get('fire_rate'))}",
            f"outcome {_g(report.get('outcome_rate'))}",
            f"acceptance {_g(report.get('acceptance'))}",
        ]
        if slot == "P7" and "partner_fire_rate" in report:
            parts.append(f"{report.get('partner')} fires {_g(report['partner_fire_rate'])}")
        twin = report.get("twin")
        if slot == "P1" and twin:
            if twin.get("status") == "n/a":
                parts.append(f"twin n/a ({twin.get('reason')})")
            else:
                parts.append(f"twin outcome {_g(twin.get('outcome_rate'))}")
        how = f"measure, {report.get('engine')}, {self.draws} draws x {len(SEEDS)} seeds"
        return f"# Measured ({how}): {', '.join(parts)}."

    def _leaks(self, slot: str, report: dict) -> str:
        """``# Leaks:``: each leak, ``(listed)`` when this slot's label lists it, ``(P1
        lists it)`` when only P1's label does (measure allows it on P2 and P3, but the
        slot's own label does not carry it: check notes it as unexpected)."""
        allowed = harness.allowed_leaks(self.defn, self.cell, slot, self.defs)
        listed = harness.label_lists(self.defn, self.cell, slot, self.defs)

        def mark(k):
            if k in listed:
                return " (listed)"
            return " (P1 lists it; not on this slot's label)" if k in allowed else ""

        leaks = [f"{k} {_g(v)}{mark(k)}" for k, v in (report.get("leaks") or {}).items()]
        line = f"# Leaks: {', '.join(leaks) or 'none'}."
        rides = [f"{k} {_g(v)}" for k, v in (report.get("rides_along") or {}).items()]
        return line + (f" Rides along: {', '.join(rides)}." if rides else "")

    def _limitation(self, report: dict) -> str | None:
        alt = report.get("alternatives")
        if not alt:
            return None
        words = {
            "spend_cut_5pct": "a 5% spending cut",
            "retire_later_2": "two more working years",
        }
        parts = [f"{words[k]} also halves {_g(alt[k])} of hits" for k in words if k in alt]
        if not parts:
            return None
        either = f"; either {_g(alt['either'])}" if len(parts) > 1 and "either" in alt else ""
        return f"# Limitation: {'; '.join(parts)}{either} (alternatives)."

    # ------------------------------------------------------------ the log

    def save_log(self, rows: list[dict], wanted: list[str]) -> str:
        files = {
            rel: dict(e)
            for rel, e in (self.previous.get("files") or {}).items()
            if isinstance(e, dict) and (self.root / rel).exists()
            and _sha((self.root / rel).read_text()) == e.get("sha")
        }  # fmt: skip
        for rel, e in self.files.items():
            path = self.root / rel
            if path.exists():
                files[rel] = {**e, "sha": _sha(path.read_text())}
        earlier = list(self.previous.get("earlier") or [])
        if self.previous.get("entries") is not None:
            earlier.append(
                {k: self.previous.get(k) for k in ("slots", "max_rounds", "entries", "rows")}
            )
        log = {
            "code": self.code,
            "cell": self.cell,
            "engine": self.engine,
            "draws": self.draws,
            "seeds": list(SEEDS),
            "max_rounds": self.max_rounds,
            "slots": wanted,
            "entries": self.entries,
            "rows": rows,
            "earlier": earlier,
            "files": dict(sorted(files.items())),
        }
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.log_path.write_text(json.dumps(log, indent=1, default=tools._plain) + "\n")
        return self.rel(self.log_path)


def _rule3(text: str) -> str:
    """A stop move's text as a not_built reason: it starts ``stop rule 3: `` (the rows of
    every stop rule do)."""
    return text if text.startswith("stop rule 3") else f"stop rule 3: {text}"


def _trim(head: list[str]) -> list[str]:
    """Header lines without trailing blank or bare ``#`` lines."""
    out = list(head)
    while out and out[-1].strip() in ("", "#"):
        out.pop()
    return out


def _next(code: str, cell: str, rows: list[dict], prose: list[str]) -> str:
    stopped = next((r for r in rows if r["status"] == "not_built"), None)
    if stopped is None:
        if any(r["status"] == "not_reached" for r in rows):
            first = next(r for r in rows if r["status"] == "not_reached")
            return f"{first['slot']} was not reached ({first['reason']})"
        todo = "write the header lines prose names in words (SKILL step 8); then " if prose else ""
        return (
            f"{todo}autotune the next cell; once every cell has its rows, write notes.md "
            "(SKILL step 9)"
        )
    slot = stopped["slot"]
    later = [r["slot"] for r in rows if SLOTS.index(r["slot"]) >= SLOTS.index(slot)]
    if stopped.get("reason", "").startswith("hand repair"):
        return (
            f"{slot} needs a hand repair: make the edit its reason names (references/tuning.md, "
            f'"Hand repair"), then autotune {code} {cell} --slots {",".join(later)} (SKILL '
            f"step 7)"
        )
    return (
        f"report {cell} {slot}'s reason to the owner and mark {code} {cell} NOT BUILT in "
        "notes.md (SKILL steps 7 and 9); do not tune it further"
    )


def run(
    code: str,
    cell: str,
    slots=None,
    max_rounds: int = MAX_ROUNDS,
    draws: int = 80,
    work=None,
    scenarios=None,
    overwrite: bool = False,
) -> dict:
    """``tools.autotune``'s body (the tool's docstring says what it does)."""
    started = time.monotonic()
    defn, defs = tools._definition(code, scenarios)
    cell = tools._cell(defn, cell)
    wanted = _slots(defn, cell, slots)
    max_rounds, draws = int(max_rounds), int(draws)
    if max_rounds < 0 or draws < 1:
        raise ToolError("max_rounds must be 0 or more and draws 1 or more")
    root = tools.workspace(work)
    p1 = root / defn.code / f"{cell}_P1.yaml"
    if not p1.exists():
        raise ToolError(
            f"no {tools._rel(p1, root)}",
            next=f"plan {defn.code} (or unpack {defn.code}) first, then autotune it",
        )
    tuner = _Cell(defn, defs, cell, root, draws, max_rounds, work, scenarios, bool(overwrite))
    rows = tuner.run(wanted)
    log = tuner.save_log(rows, wanted)
    out = {"ok": all(r["status"] == "pass" for r in rows), "code": defn.code, "cell": cell}
    out["engine"] = tuner.engine or f"{tools._engine().name} {tools._engine().version}"
    out["rows"] = rows
    if tuner.prose:
        out["prose"] = list(dict.fromkeys(tuner.prose))
    out["log"] = log
    out["seconds"] = round(time.monotonic() - started, 1)
    out["next"] = _next(defn.code, cell, rows, tuner.prose)
    return out
