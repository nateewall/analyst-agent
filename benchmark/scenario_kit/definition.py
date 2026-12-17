"""Scenario definitions: the model of ``benchmark/scenarios/<CODE>.yaml``, loading and lint.

A definition holds one scenario's test (gate, cause, outcome, conditions, fixes), its key dial
and isolation margin, and the build settings the range builder needs (cells, slot settings,
label secondaries, opportunities, per-cell options and P7 composites). ``rules.evaluate`` runs
the test; ``lint`` checks a definition against the record, the screen functions, the engine's
fix kinds, the catalog's claim codes and the other definitions. See DESIGN.md for every key.
"""

from __future__ import annotations

import ast
import re
from functools import cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from benchmark.mccheck_lite.sampler import SAFE, SCREEN_NAMES

from .engine import FIX_KINDS

BENCHMARK = Path(__file__).resolve().parents[1]
SCENARIO_DIR = BENCHMARK / "scenarios"
SKILL_DIR = BENCHMARK / "skills" / "retirement-scenario-synth"
CHECK_OUTPUT = SKILL_DIR / "scripts" / "check_output.py"
CLAIMS_MD = SKILL_DIR / "references" / "claims.md"

SLOTS = ("P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8")
# Facts of the base (median-path) evaluation; valid only in conditions and fix amounts.
PATH_FACTS = (
    "depletion_year",
    "shortfall",
    "penalized_years",
    "first_retired_age",
    "success",
    "net_to_heir",
)
BUILTINS = frozenset(SAFE)  # min, max, abs, round, floor, ceil, p1, p2, True/False/None ...
CALLABLE_BUILTINS = frozenset(k for k, v in SAFE.items() if callable(v))
SCREEN = frozenset(SCREEN_NAMES)
# Keys a per-slot target may set (see DESIGN.md, harness default targets).
TARGET_KEYS = frozenset(
    {
        "fire_min",
        "fire_max",
        "needs_data_min",
        "hidden_fire_min",
        "acceptance_min",
        "leak_max",
        "outcome_max",
    }
)
_BANNED_NODES = {
    ast.Attribute: "attribute access",
    ast.Subscript: "subscripts",
    ast.Lambda: "lambda",
    ast.ListComp: "comprehensions",
    ast.SetComp: "comprehensions",
    ast.DictComp: "comprehensions",
    ast.GeneratorExp: "comprehensions",
    ast.NamedExpr: "assignment expressions",
    ast.Starred: "starred arguments",
    ast.Await: "await",
    ast.Yield: "yield",
    ast.YieldFrom: "yield",
}
# targets key that lists the side tests (checker tests that ride along, never leak)
SIDE_TESTS_KEY = "side_tests"
_HELPER = re.compile(r"_[A-Za-z0-9_]+")
_YEAR = re.compile(r"([a-z_0-9]+)(?:\s*[+-]\s*\d+)?")
_CATALOG = re.compile(r"[a-z0-9][a-z0-9_.-]*\.md")
# references/ files build.py reads in their own format, never as a definition's catalog
RESERVED_CATALOGS = ("claims.md", "composites.md")


class DefinitionError(ValueError):
    """A definition file cannot be read or does not match the model."""


# ---------------------------------------------------------------- model


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LabelScenario(_Model):
    """One secondary scenario a built label lists."""

    id: str
    role: Literal["secondary"] = "secondary"
    expected: Literal["present", "absent"] = "present"
    strength: Literal["clear", "marginal"] | None = None
    note: str | None = None

    def label(self) -> dict:
        """The label entry, keys in catalog order, unset keys left out."""
        return self.model_dump(exclude_none=True)


class FixSpec(_Model):
    """One fix the test tries; ``amount`` and ``year`` may be expressions (path facts allowed)."""

    kind: str
    amount: float | str = 0.0
    year: int | str | None = None


class KeyDial(_Model):
    """The one number the scenario is about. The cause holds on ``bad_side`` of ``line``;
    the line itself counts as healthy unless ``line_is_bad``."""

    expr: str
    line: float
    bad_side: Literal["below", "above"]
    line_is_bad: bool = False
    healthy: float
    near_miss: list[float] = Field(min_length=2, max_length=2)
    note: str | None = None
    # The candidate helper that draws this number in the dial's own units (``_dial_save`` in
    # the cell templates): one name for every cell, or a mapping cell -> name for cells that
    # draw it differently (a cell left out has none). The harness's healthy twin redraws it
    # from ``near_miss``; see helper_for().
    helper: str | dict[str, str] | None = None

    def is_bad(self, value: float) -> bool:
        if self.bad_side == "below":
            return value < self.line or (self.line_is_bad and value == self.line)
        return value > self.line or (self.line_is_bad and value == self.line)

    def helper_for(self, cell: str | None) -> str | None:
        """The key-dial helper in one cell: ``helper`` when it is one name, else the mapping's
        entry for the cell (None when the cell is not listed, or no cell is given)."""
        if isinstance(self.helper, dict):
            return self.helper.get(cell) if cell is not None else None
        return self.helper

    def margin(self) -> float:
        """How far past the line the definition holds the dial healthy: ``|line - healthy|``
        (0 when the healthy value is the line itself)."""
        return abs(self.line - self.healthy)


class Opportunity(_Model):
    """A label opportunity; the builder sizes it from ``size`` over drawn records."""

    action: str
    years: list[int | str] = Field(min_length=2, max_length=2)
    size: str | None = None
    note: str | None = None


class Slots(_Model):
    P5: str | None = None  # the one cell that gets the P5 high-tax-state flip
    P8: str | None = None  # the record field P8 hides


class CellOptions(_Model):
    """Per-cell build settings."""

    secondary: list[LabelScenario] = []  # added after the definition's secondary (not P3)
    p3_secondary: list[LabelScenario] | None = None  # replaces the definition's p3_secondary
    partner: str | None = None  # code of a second cause: a two-cause cell
    interaction: Literal["competing", "sequencing", "reinforcing"] = "reinforcing"
    outcome_marginal: bool | None = None  # overrides the definition's outcome_marginal
    p8: str | None = None  # overrides slots.P8 in this cell
    opportunities: list[Opportunity] | None = None  # replaces the definition's in this cell


class Composite(_Model):
    """A P7 composite of this scenario (first primary) with a partner scenario."""

    partner: str
    cell: str
    interaction: Literal["competing", "sequencing", "reinforcing"] = "reinforcing"
    secondary: list[LabelScenario] = []  # added after the definition's secondary


class Level(_Model):
    """A metric level a spec's summary must meet (see metrics.check_levels)."""

    metric: str
    stat: str
    min: float | None = None
    max: float | None = None
    slots: list[str] | None = None  # the slots it applies to; None: every slot


class Definition(_Model):
    code: str = Field(pattern=r"^[A-Z]{2}$")
    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    title: str
    summary: str
    cause_text: str | None = None
    line_text: str | None = None
    fix_text: str | None = None
    # The references/ file whose blocks build this scenario (see catalog_file()).
    catalog: str | None = None
    personas: list[str] = Field(min_length=1)
    cells: list[str] = []
    gate: Literal["working", "retired", "any"] = "working"
    cause: list[str] = []
    conditions: list[str] = []
    outcome: Literal["median_shortfall", "success_below", "net_to_heir_below"] = "median_shortfall"
    outcome_line: float | None = None
    fixes: list[FixSpec] = []
    fix_share: float = 0.5
    key_dial: KeyDial
    isolation: list[str] = []
    opportunities: list[Opportunity] = []
    partner_opportunities: list[Opportunity] | None = None
    secondary: list[LabelScenario] = []
    p3_secondary: list[LabelScenario] = []
    outcome_marginal: bool = True
    slots: Slots = Slots()
    cell_options: dict[str, CellOptions] = {}
    composites: list[Composite] = []
    # {slot: {key: share}} over the harness defaults, and ``side_tests``: the checker tests
    # reported as riding along instead of leaking (default harness.SIDE_TESTS).
    targets: dict[str, dict[str, float] | list[str]] = {}
    levels: list[Level] = []
    heir_rate: float = 0.24
    source: str | None = Field(default=None, exclude=True)  # the file it was loaded from

    @field_validator("isolation", mode="before")
    @classmethod
    def _one_or_many(cls, v):
        return [v] if isinstance(v, str) else v

    @model_validator(mode="after")
    def _derive_cells(self):
        if not self.cells:
            from .cells import PERSONA_TO_CELL

            for p in self.personas:
                cell = PERSONA_TO_CELL.get(p)
                if cell and cell not in self.cells:
                    self.cells.append(cell)
        return self

    # ------------------------------------------------------------ build settings
    def side_tests(self) -> list[str] | None:
        """``targets.side_tests`` when the definition sets it, else None (the harness's
        default)."""
        tests = self.targets.get(SIDE_TESTS_KEY)
        return list(tests) if isinstance(tests, list) else None

    def catalog_file(self) -> str:
        """The file name, in the skill's ``references/``, of the catalog that holds this
        scenario's cell and composite blocks: ``catalog``, else ``<id>.md``."""
        return self.catalog or f"{self.id}.md"

    def options(self, cell: str) -> CellOptions:
        return self.cell_options.get(cell) or CellOptions()

    def p8_field(self, cell: str) -> str | None:
        return self.options(cell).p8 or self.slots.P8

    def p2_outcome_marginal(self, cell: str) -> bool:
        flag = self.options(cell).outcome_marginal
        return self.outcome_marginal if flag is None else flag

    def label_secondary(self, cell: str, slot: str) -> list[dict]:
        """The secondary label entries for one cell and slot (P3 has its own list)."""
        opts = self.options(cell)
        if slot == "P3":
            items = self.p3_secondary if opts.p3_secondary is None else opts.p3_secondary
        else:
            items = self.secondary + opts.secondary
        return [s.label() for s in items]

    def cell_opportunities(self, cell: str | None = None) -> list[Opportunity]:
        """This scenario's own opportunities in a cell (the definition's when cell is None)."""
        if cell is not None and self.options(cell).opportunities is not None:
            return self.options(cell).opportunities
        return self.opportunities

    def as_partner_opportunities(self) -> list[Opportunity]:
        """The opportunities this scenario adds when it is the second cause of a two-cause
        cell or composite."""
        if self.partner_opportunities is not None:
            return self.partner_opportunities
        return self.opportunities

    def expressions(self) -> list[tuple[str, str, bool]]:
        """Every expression as ``(where, expr, path_facts_allowed)``."""
        out = [(f"cause[{i}]", e, False) for i, e in enumerate(self.cause)]
        out += [(f"conditions[{i}]", e, True) for i, e in enumerate(self.conditions)]
        for i, f in enumerate(self.fixes):
            if isinstance(f.amount, str):
                out.append((f"fixes[{i}].amount", f.amount, True))
            if isinstance(f.year, str):
                out.append((f"fixes[{i}].year", f.year, True))
        out.append(("key_dial.expr", self.key_dial.expr, False))
        out += [(f"isolation[{i}]", e, False) for i, e in enumerate(self.isolation)]
        for where, opp in self._all_opportunities():
            if opp.size:
                out.append((f"{where}.size", opp.size, False))
        return out

    def cause_line(self, name: str) -> float | None:
        """The number a cause compares the screen function ``name()`` with, as 0.15 in
        ``"savings_rate() < 0.15"``; None when no cause is such a comparison."""
        for expr in self.cause:
            node = parse_expression(expr).body
            if not (isinstance(node, ast.Compare) and len(node.ops) == 1):
                continue
            left, right = node.left, node.comparators[0]
            for call, const in ((left, right), (right, left)):
                if (
                    isinstance(call, ast.Call)
                    and isinstance(call.func, ast.Name)
                    and call.func.id == name
                    and isinstance(const, ast.Constant)
                    and isinstance(const.value, int | float)
                ):
                    return float(const.value)
        return None

    def test_expressions(self) -> list[str]:
        """The expressions the test itself evaluates: cause, conditions and fix amounts."""
        out = list(self.cause) + list(self.conditions)
        for f in self.fixes:
            out += [x for x in (f.amount, f.year) if isinstance(x, str)]
        return out

    def _all_opportunities(self):
        for i, o in enumerate(self.opportunities):
            yield f"opportunities[{i}]", o
        for i, o in enumerate(self.partner_opportunities or []):
            yield f"partner_opportunities[{i}]", o
        for cell, opts in self.cell_options.items():
            for i, o in enumerate(opts.opportunities or []):
                yield f"cell_options.{cell}.opportunities[{i}]", o


# ---------------------------------------------------------------- loading


def load_definition(path: str | Path) -> Definition:
    """Read and validate one definition file. Raises DefinitionError naming the file and each
    problem."""
    path = Path(path)
    try:
        data = yaml.safe_load(path.read_text())
    except (OSError, yaml.YAMLError) as e:
        raise DefinitionError(f"{path}: cannot read ({e})") from e
    if not isinstance(data, dict):
        raise DefinitionError(f"{path}: expected a mapping at the top level")
    try:
        defn = Definition.model_validate(data)
    except ValidationError as e:
        raise DefinitionError(f"{path}: " + "; ".join(validation_messages(e))) from e
    defn.source = str(path)
    return defn


def load_all(dir: str | Path = SCENARIO_DIR) -> dict[str, Definition]:
    """Every ``<CODE>.yaml`` definition in ``dir``, keyed by code, in file-name order.
    Raises DefinitionError on a bad file or a code used twice."""
    out: dict[str, Definition] = {}
    for path in sorted(Path(dir).glob("*.yaml")):
        defn = load_definition(path)
        if defn.code in out:
            raise DefinitionError(
                f"{path}: code {defn.code} is also defined in {out[defn.code].source}"
            )
        out[defn.code] = defn
    return out


def validation_messages(err: ValidationError) -> list[str]:
    """Short ``where: problem`` lines from a pydantic error."""
    out = []
    for e in err.errors():
        where = ".".join(str(x) for x in e["loc"]) or "definition"
        out.append(f"{where}: {e['msg']}")
    return out


# ---------------------------------------------------------------- reference data


def _script_constants(path: Path, names: tuple[str, ...]) -> dict:
    """Literal constants assigned at the top of a script, read without running it."""
    tree = ast.parse(path.read_text())
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in names:
                out[target.id] = ast.literal_eval(node.value)
    return out


@cache
def _check_output() -> dict:
    return _script_constants(CHECK_OUTPUT, ("FIELDS", "CLAIMS", "RIDE_ALONG", "YEAR_SYMBOLS"))


def validator_claims() -> dict[str, str]:
    """Claim code -> test id for every claim scripts/check_output.py accepts, in its order."""
    return dict(_check_output()["CLAIMS"])


def record_fields() -> tuple[str, ...]:
    """The 30 benchmark record fields, in record order (from scripts/check_output.py)."""
    return tuple(_check_output()["FIELDS"])


@cache
def claims_md_codes() -> dict[str, str]:
    """Claim code -> test id for the claims in references/claims.md."""
    return dict(re.findall(r"^## ([A-Z]{2}) `(\w+)`", CLAIMS_MD.read_text(), re.M))


# ---------------------------------------------------------------- expressions


@cache
def parse_expression(expr: str) -> ast.Expression:
    return ast.parse(expr.strip(), mode="eval")


@cache
def expression_names(expr: str) -> frozenset[str]:
    """The names an expression reads (raises SyntaxError if it does not parse)."""
    return frozenset(n.id for n in ast.walk(parse_expression(expr)) if isinstance(n, ast.Name))


def check_expression(where: str, expr, path_facts: bool) -> list[str]:
    """Errors for one expression: syntax, unknown names, path facts out of place, banned
    constructs, and calls that are not screen functions or builtins."""
    if not isinstance(expr, str) or not expr.strip():
        return [f"{where}: expected an expression string, got {expr!r}"]
    try:
        tree = parse_expression(expr)
    except SyntaxError as e:
        return [f"{where}: cannot parse {expr!r} ({e.msg})"]
    fields = set(record_fields())
    errors = []
    called = set()
    for node in ast.walk(tree):
        for kind, what in _BANNED_NODES.items():
            if isinstance(node, kind):
                errors.append(f"{where}: {expr!r} uses {what}, which definitions do not allow")
        if isinstance(node, ast.Call):
            func = node.func
            name = func.id if isinstance(func, ast.Name) else None
            if name is None:
                errors.append(f"{where}: {expr!r} calls something that is not a plain name")
            elif name in SCREEN or name in CALLABLE_BUILTINS:
                called.add(id(func))
            elif name in fields or name in PATH_FACTS:
                errors.append(f"{where}: {name} is a value, not a function, in {expr!r}")
                called.add(id(func))
    for node in ast.walk(tree):
        if not isinstance(node, ast.Name):
            continue
        name = node.id
        if name in SCREEN and id(node) not in called:
            errors.append(f"{where}: {name} is a screen function; write {name}() in {expr!r}")
        elif name in PATH_FACTS and not path_facts:
            errors.append(
                f"{where}: path fact {name} is only allowed in conditions and fix amounts"
            )
        elif name.startswith("_"):
            errors.append(
                f"{where}: {name} is a range-spec helper; definitions read only record "
                "fields, screen functions and path facts"
            )
        elif not (name in fields or name in SCREEN or name in BUILTINS or name in PATH_FACTS):
            errors.append(f"{where}: unknown name {name!r} in {expr!r}")
    return errors


def _check_year(where: str, year) -> list[str]:
    """Opportunity years: a year, or a year symbol (check_output's list, or birth_year) plus
    or minus whole years, as the label validator accepts them."""
    if isinstance(year, int):
        return []
    m = _YEAR.fullmatch(str(year).strip())
    symbols = set(_check_output()["YEAR_SYMBOLS"]) | {"birth_year"}
    bare = re.sub(r"\b(\w+)\(\s*\)", r"\1", str(year).strip())
    called = _YEAR.fullmatch(bare)
    if not m and called and called.group(1) in symbols:
        return [
            f"{where}: {year!r} calls a year symbol: write {bare!r} (an opportunity year "
            "names the symbol without parentheses; expressions call screen functions with them)"
        ]
    if not m or m.group(1) not in symbols:
        return [
            f"{where}: {year!r} is not a year, a year symbol ({', '.join(sorted(symbols))}) "
            "or a symbol plus or minus whole years"
        ]
    return []


# ---------------------------------------------------------------- lint


def lint(defn: Definition, others=()) -> dict:
    """``{"errors": [...], "warnings": [...]}`` for one definition. ``others`` are the other
    definitions (the definition itself may be among them; it is skipped)."""
    from . import metrics
    from .cells import CELLS, PERSONA_TO_CELL

    errors: list[str] = []
    warnings: list[str] = []
    others = [o for o in others if o is not defn and (o.source is None or o.source != defn.source)]
    known = {o.code: o for o in others}
    known[defn.code] = defn
    fields = set(record_fields())

    # identity
    claims = claims_md_codes()
    if defn.code in claims:
        errors.append(f"code: {defn.code} is a claims.md claim ({claims[defn.code]})")
    if defn.id in set(claims.values()) | set(_check_output()["RIDE_ALONG"]):
        errors.append(f"id: {defn.id} is already a checker test")
    for o in others:
        if o.code == defn.code:
            errors.append(f"code: {defn.code} is also defined in {o.source}")
        if o.id == defn.id:
            errors.append(f"id: {defn.id} is also used by {o.code} ({o.source})")
    # check_output.py's hard-coded CLAIMS stay authoritative; a code it does not hard-code is
    # accepted from the definition file itself (as this id, after the hard-coded claims)
    validator = validator_claims()
    hard = validator.get(defn.code)
    owner = next((c for c, i in validator.items() if i == defn.id and c != defn.code), None)
    if hard is not None and hard != defn.id:
        errors.append(
            f"code: scripts/check_output.py hard-codes {defn.code} as {hard}, not {defn.id}; "
            f"set id: {hard} or choose another code"
        )
    if owner is not None and defn.id not in claims.values():
        errors.append(
            f"id: scripts/check_output.py hard-codes {defn.id} as {owner}; "
            f"set code: {owner} or choose another id"
        )
    if hard is None and owner is None:
        warnings.append(
            f"code: scripts/check_output.py does not list {defn.code}; it accepts {defn.code} "
            f"as {defn.id} from this definition file while the file is in benchmark/scenarios "
            "(the folder build reads)"
        )

    if defn.catalog is not None and (
        not _CATALOG.fullmatch(defn.catalog) or defn.catalog in RESERVED_CATALOGS
    ):
        errors.append(
            f"catalog: {defn.catalog!r} is not a references/ file name of its own (lower case, "
            f"ending .md, not {' or '.join(RESERVED_CATALOGS)})"
        )

    # personas and cells
    for p in defn.personas:
        if p not in PERSONA_TO_CELL:
            errors.append(f"personas: {p!r} has no cell (known: {', '.join(PERSONA_TO_CELL)})")
    persona_cells = {PERSONA_TO_CELL.get(p) for p in defn.personas}
    if len(set(defn.cells)) != len(defn.cells):
        errors.append("cells: a cell is listed twice")
    for cell in defn.cells:
        base = cell.split("-")[0]
        if base not in CELLS or not re.fullmatch(r"[A-Z]{2}(-[A-Z]+)?", cell):
            errors.append(f"cells: {cell!r} is not a cell (WS, WM, PS, PM or a variant like PS-H)")
        elif base not in persona_cells:
            warnings.append(f"cells: {cell} has no persona in personas")

    # expressions
    for where, expr, facts in defn.expressions():
        errors += check_expression(where, expr, facts)
    if not defn.cause:
        warnings.append("cause: empty, so only the gate, outcome and fixes decide")
    dial = defn.key_dial.expr.replace(" ", "")
    if not any(dial in c.replace(" ", "") for c in defn.cause):
        warnings.append(f"key_dial.expr: {defn.key_dial.expr} does not appear in any cause")
    warnings += _isolation_causes(defn, others)

    # outcome and fixes
    if defn.outcome == "median_shortfall":
        if defn.outcome_line is not None:
            warnings.append("outcome_line: ignored for outcome median_shortfall")
    elif defn.outcome_line is None:
        errors.append(f"outcome_line: required for outcome {defn.outcome}")
    if not defn.fixes:
        warnings.append("fixes: none, so the test fires on the outcome alone")
    for i, f in enumerate(defn.fixes):
        if f.kind not in FIX_KINDS:
            errors.append(
                f"fixes[{i}].kind: unknown kind {f.kind!r} (known: {', '.join(sorted(FIX_KINDS))})"
            )
        if f.kind == "annuity_income" and f.year is None:
            errors.append(f"fixes[{i}].year: annuity_income needs a purchase year")
        elif f.kind != "annuity_income" and f.year is not None:
            warnings.append(f"fixes[{i}].year: ignored for {f.kind}")
    if not 0 < defn.fix_share <= 1:
        errors.append(f"fix_share: {defn.fix_share} is not in (0, 1]")

    # key dial
    kd = defn.key_dial
    side = f"{kd.bad_side} {kd.line:g}" + (" (the line included)" if kd.line_is_bad else "")
    if kd.is_bad(kd.healthy):
        errors.append(f"key_dial.healthy: {kd.healthy:g} sits on the bad side ({side})")
    lo, hi = kd.near_miss
    if lo > hi:
        errors.append(f"key_dial.near_miss: {lo:g} is above {hi:g}")
    for v in (lo, hi):
        if kd.is_bad(v):
            errors.append(f"key_dial.near_miss: {v:g} sits on the bad side ({side})")
    helpers = kd.helper.items() if isinstance(kd.helper, dict) else [(None, kd.helper)]
    for cell, name in helpers:
        where = "key_dial.helper" + (f".{cell}" if cell is not None else "")
        if name is not None and not _HELPER.fullmatch(str(name)):
            errors.append(
                f"{where}: {name!r} is not a range-spec helper name (one starting with _)"
            )
        if cell is not None and cell not in defn.cells:
            # a copied definition narrowed to fewer cells keeps a harmless, unused entry
            warnings.append(f"{where}: ignored, {cell} is not in cells ({', '.join(defn.cells)})")

    # opportunities and label entries
    for where, opp in defn._all_opportunities():
        for y in opp.years:
            errors += _check_year(f"{where}.years", y)
    ids = set(validator.values()) | set(_check_output()["RIDE_ALONG"])
    ids |= {o.id for o in known.values()}
    entries = [("secondary", s) for s in defn.secondary]
    entries += [("p3_secondary", s) for s in defn.p3_secondary]
    for cell, opts in defn.cell_options.items():
        entries += [(f"cell_options.{cell}.secondary", s) for s in opts.secondary]
        entries += [(f"cell_options.{cell}.p3_secondary", s) for s in opts.p3_secondary or []]
    for k, c in enumerate(defn.composites):
        entries += [(f"composites[{k}].secondary", s) for s in c.secondary]
    for where, s in entries:
        if s.id not in ids:
            warnings.append(f"{where}: {s.id} is not a known scenario id")
        if s.id == defn.id:
            errors.append(f"{where}: lists the scenario itself")

    # slots, cell options and composites
    if defn.slots.P5 is not None and defn.slots.P5 not in defn.cells:
        errors.append(f"slots.P5: {defn.slots.P5} is not in cells")
    p8_fields = [("slots.P8", defn.slots.P8)]
    p8_fields += [(f"cell_options.{c}.p8", o.p8) for c, o in defn.cell_options.items()]
    for where, f in p8_fields:
        if f is not None and f not in fields:
            errors.append(f"{where}: {f!r} is not a record field")
    for cell, opts in defn.cell_options.items():
        if cell not in defn.cells:
            errors.append(f"cell_options.{cell}: {cell} is not in cells")
        if opts.partner is not None:
            errors += _check_partner(
                f"cell_options.{cell}.partner", opts.partner, cell, defn, known
            )
    first_on: dict[str, int] = {}
    for k, c in enumerate(defn.composites):
        if c.cell in first_on:
            errors.append(
                f"composites[{k}].cell: composites[{first_on[c.cell]}] is also on {c.cell}; "
                f"both would be P7 spec {defn.code}-7-{c.cell}"
            )
        first_on.setdefault(c.cell, k)
        if c.cell not in defn.cells:
            errors.append(f"composites[{k}].cell: {c.cell} is not in cells")
        errors += _check_partner(f"composites[{k}].partner", c.partner, c.cell, defn, known)
        partner = known.get(c.partner)
        if partner is not None and c.cell not in partner.cells:
            warnings.append(f"composites[{k}]: {c.partner} has no {c.cell} cell of its own")

    # targets, levels, heir rate
    for slot, target in defn.targets.items():
        if slot == SIDE_TESTS_KEY:
            if not isinstance(target, list):
                errors.append(f"targets.{slot}: expected a list of checker test ids")
                continue
            for t in target:
                if t not in ids:
                    errors.append(f"targets.{slot}: {t!r} is not a checker test or scenario id")
            continue
        if slot not in SLOTS:
            errors.append(f"targets.{slot}: not a slot ({', '.join(SLOTS)} or {SIDE_TESTS_KEY})")
        if not isinstance(target, dict):
            errors.append(f"targets.{slot}: expected a mapping of target keys to shares")
            continue
        for key, v in target.items():
            if key not in TARGET_KEYS:
                errors.append(f"targets.{slot}.{key}: unknown ({', '.join(sorted(TARGET_KEYS))})")
            elif not 0 <= v <= 1:
                errors.append(f"targets.{slot}.{key}: {v} is not a share in [0, 1]")
    for i, lv in enumerate(defn.levels):
        if lv.metric not in metrics.METRICS:
            errors.append(f"levels[{i}].metric: unknown {lv.metric!r}")
        if lv.stat not in metrics.STATS:
            errors.append(f"levels[{i}].stat: unknown {lv.stat!r} ({', '.join(metrics.STATS)})")
        if lv.min is None and lv.max is None:
            warnings.append(f"levels[{i}]: no min or max, so it always passes")
        elif lv.min is not None and lv.max is not None and lv.min > lv.max:
            errors.append(f"levels[{i}]: min {lv.min:g} is above max {lv.max:g}")
        for s in lv.slots or []:
            if s not in SLOTS:
                errors.append(f"levels[{i}].slots: {s!r} is not a slot")
    if not 0 <= defn.heir_rate <= 1:
        errors.append(f"heir_rate: {defn.heir_rate} is not in [0, 1]")
    return {"errors": errors, "warnings": warnings}


def _isolation_causes(defn: Definition, others) -> list[str]:
    """Warnings for a cause written exactly as another definition's isolation (EC's
    ``bridge_years() <= 1`` is UB's): it keeps that scenario quiet, which the cell templates
    that guard it already do, rather than testing this one. ``bridge_years()`` counts only a
    claim after the first retired year, so it is 0 for a claim before retiring."""
    from .cells import CELLS, load_template

    def flat(x: str) -> str:
        return x.replace(" ", "")

    out = []
    for i, c in enumerate(defn.cause):
        owner = next((o for o in others if flat(c) in {flat(x) for x in o.isolation}), None)
        if owner is None:
            continue
        guarded = [
            cell
            for cell in CELLS
            if flat(c) in {flat(str(x)) for x in load_template(cell).get("constraints") or []}
        ]
        text = f"cause[{i}]: {c!r} is {owner.code}'s isolation (it keeps {owner.code} quiet)"
        if guarded:
            text += f", which the {', '.join(guarded)} cell templates already hold as a guard"
        text += f"; it tests nothing of {defn.code}'s own"
        if "bridge_years()" in flat(c):
            text += (
                ". bridge_years() counts the years from the first retired year to a later claim "
                "and is 0 for a claim before retiring; a claim within N years of retiring, "
                "either way, is abs(claim_year() - first_retired_year()) <= N"
            )
        out.append(text)
    return out


def _check_partner(where: str, code: str, cell: str, defn: Definition, known: dict) -> list[str]:
    if code == defn.code:
        return [f"{where}: a scenario cannot partner itself"]
    if code not in known:
        return [f"{where}: {code} is not a defined scenario"]
    return []


def lint_path(path: str | Path, dir: str | Path | None = None) -> dict:
    """Load and lint one definition file against the definitions in ``dir`` (default: the
    file's own directory). Load errors come back as lint errors, not exceptions."""
    path = Path(path)
    try:
        defn = load_definition(path)
    except DefinitionError as e:
        return {"errors": [str(e)], "warnings": []}
    others = []
    for other in sorted(Path(dir or path.parent).glob("*.yaml")):
        if other.resolve() == path.resolve():
            continue
        try:
            others.append(load_definition(other))
        except DefinitionError:
            continue  # reported when that file is linted
    return lint(defn, others)
