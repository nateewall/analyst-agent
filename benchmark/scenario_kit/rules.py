"""The generic scenario test: one definition, one drawn record, one engine.

``evaluate`` runs the steps in DESIGN.md ("Generic test") and returns ``(result, detail)``
with ``result`` True, False or ``"needs_data"``:

1. needs_data when a hidden (P8) field is among the fields the test reads: the record fields
   its expressions name or read through screen functions, the gate and outcome fields, and
   every field the engine reads;
2. the gate, then each cause expression in order (record fields and screen functions);
3. the outcome on the base (median-path) evaluation;
4. each condition (path facts allowed);
5. the fixes: for ``median_shortfall`` the best fix must bring the shortfall to at most
   ``fix_share`` of the base shortfall; for the other outcomes some fix must clear the outcome.
   A fix the engine cannot represent is skipped; when none can be evaluated the test does not
   fire.

``explain`` runs the same test and also reports every step (all causes, the outcome, the
conditions and the best fix's share of the shortfall), which the harness turns into a miss
breakdown.
"""

from __future__ import annotations

import ast
import inspect
from functools import cache

from benchmark.mccheck_lite.sampler import SAFE, SCREEN_NAMES, Screen

from .definition import Definition, FixSpec, expression_names, parse_expression, record_fields
from .engine import CannotRepresent, Engine, Evaluation, Fix
from .metrics import net_to_heir

_SCREEN = frozenset(SCREEN_NAMES)


@cache
def _code(expr: str):
    return compile(parse_expression(expr), "<scenario expression>", "eval")


def expression_fields(defn: Definition) -> frozenset[str]:
    """The record fields the test's own expressions (cause, conditions, fix amounts and years)
    name or read through screen functions (``screen_fields``), plus ``retirement_year`` for a
    working or retired gate and ``salary`` for ``net_to_heir_below``."""
    fields = set(record_fields())
    out = set()
    for expr in defn.test_expressions():
        out |= (expression_names(expr) & fields) | screen_fields(expr)
    if defn.gate != "any":
        out.add("retirement_year")
    if defn.outcome == "net_to_heir_below":
        out.add("salary")
    return frozenset(out)


# Two working households, a single saver and a married pre-retiree couple with an inherited
# IRA, on which screen_fields records the fields screen functions read. Plausible values, so
# the functions take their usual branches (catch-up ages, two earners, the inherited account).
# fmt: off
_PROBES = (
    dict(
        retirement_year=2058, planning_year=2086, birth_year=1991, spouse_birth_year=None,
        ss_age=67.0, state="TX", filing_status="single", target_asset_mix=5, salary=100000,
        salary_inflation_adjusted=True, spouse_salary_share=0, ss_income=34000, expenses=60000,
        health_expenses=9000, balance_pre=150000, basis_balance=0, contribution_pre=6000,
        balance_roth=20000, contribution_roth=1000, backdoor_roth_available=True,
        annuity_ok=True, profit_share_percent=0.01, match_percent=0.04, balance_hsa=5000,
        contribution_hsa=4000, balance_taxable=30000, contributions_taxable=2000,
        inherited_ira_balance=0, original_owner_birth_year=None,
        original_owner_deceased_year=None,
    ),
    dict(
        retirement_year=2031, planning_year=2061, birth_year=1966, spouse_birth_year=1968,
        ss_age=67.0, state="CA", filing_status="married", target_asset_mix=4, salary=180000,
        salary_inflation_adjusted=True, spouse_salary_share=0.4, ss_income=52000,
        expenses=90000, health_expenses=14000, balance_pre=900000, basis_balance=50000,
        contribution_pre=40000, balance_roth=60000, contribution_roth=8000,
        backdoor_roth_available=False, annuity_ok=True, profit_share_percent=0.02,
        match_percent=0.04, balance_hsa=30000, contribution_hsa=8000, balance_taxable=150000,
        contributions_taxable=10000, inherited_ira_balance=200000,
        original_owner_birth_year=1940, original_owner_deceased_year=2022,
    ),
)
# fmt: on


class _ReadLog(dict):
    """A record that notes the keys read from it (``Screen.f`` reads with ``get``)."""

    def __init__(self, data: dict):
        super().__init__(data)
        self.read: set[str] = set()

    def get(self, key, default=None):
        self.read.add(key)
        return super().get(key, default)

    def __getitem__(self, key):
        self.read.add(key)
        return super().__getitem__(key)


class _ProbeEngine:
    """Stands in for the engine behind the ``success`` path fact while probing."""

    name, version, fields_read = "probe", "0", frozenset()

    def success_probability(self, record: dict) -> float:
        return 0.5


@cache
def screen_fields(expr: str) -> frozenset[str]:
    """The record fields an expression reads through screen functions (and the
    ``first_retired_age`` path fact), found by evaluating it once, and each screen-function
    call in it on its own (so ``and``, ``or`` and ``if`` cannot skip one), on two probe
    households whose record notes every key read. Fields only a value-dependent branch inside
    a screen function reads may be missed; the expression's own field names are counted
    separately (``expression_fields``)."""
    tree = parse_expression(expr)
    parts = [_code(expr)]
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in _SCREEN:
                parts.append(compile(ast.Expression(body=node), "<probe>", "eval"))
    out: set[str] = set()
    for probe in _PROBES:
        for code in parts:
            rec = _ReadLog(probe)
            screen = Screen(rec, {}, set())
            names = _Names(dict(probe), screen)  # a field the expression names is not logged
            base = Evaluation(
                rows=[],
                shortfall=100000.0,
                depletion_year=probe["planning_year"] - 10,
                end_balances=dict(pre=1e5, roth=1e5, taxable=1e5, hsa=0.0, inherited=0.0),
                engine="probe",
            )
            names.facts = _Facts(rec, screen, base, _ProbeEngine(), 0.24)
            try:
                eval(code, {"__builtins__": {}}, names)  # noqa: S307 - definition files
            except Exception:  # noqa: BLE001, S110 - a probe value may not suit the expression
                pass
            out |= rec.read
    return frozenset(out & set(record_fields()))


def fields_read(defn: Definition, engine: Engine) -> frozenset[str]:
    """Every record field the test reads, the engine's included (step 1)."""
    return expression_fields(defn) | frozenset(engine.fields_read)


class _Facts:
    """Path facts of the base evaluation, computed on first use."""

    def __init__(self, record: dict, screen: Screen, base: Evaluation, engine, heir_rate):
        self.record, self.screen, self.base = record, screen, base
        self.engine, self.heir_rate = engine, heir_rate
        self._cache: dict = {}

    def __getitem__(self, name: str):
        if name not in self._cache:
            self._cache[name] = self._compute(name)
        return self._cache[name]

    def _compute(self, name: str):
        base = self.base
        if name == "depletion_year":
            return base.depletion_year
        if name == "shortfall":
            return base.shortfall
        if name == "penalized_years":
            return sum(
                1 for r in base.rows if not r["working"] and r["age"] < 59.5 and r["penalty"] > 0
            )
        if name == "first_retired_age":
            return self.screen.first_retired_year() - self.record["birth_year"]
        if name == "success":
            return self.engine.success_probability(self.record)
        if name == "net_to_heir":
            return net_to_heir(base, self.heir_rate)
        raise NameError(name)


class _Names(dict):
    """The expression namespace: builtins, screen functions bound to the record, record fields
    and, once the base evaluation exists, path facts."""

    def __init__(self, record: dict, screen: Screen):
        super().__init__()
        self.record, self.screen = record, screen
        self.facts: _Facts | None = None

    def __missing__(self, key):
        if key in SAFE:
            return SAFE[key]
        if key in _SCREEN:
            return getattr(self.screen, key)
        if key in self.record:
            return self.record[key]
        if self.facts is not None:
            return self.facts[key]
        raise NameError(key)


def _eval(expr: str, names: _Names):
    return eval(_code(expr), {"__builtins__": {}}, names)  # noqa: S307 - definition files


def expression_value(expr: str, record: dict):
    """The value of a record-level expression (record fields, screen functions and builtins,
    no path facts) on one record with hidden values filled in: a cause, an isolation
    constraint, the key dial or an opportunity size."""
    return _eval(expr, _Names(record, Screen(record, {}, set())))


def _dial(defn: Definition, names: _Names) -> str:
    """``key_dial = value`` for a detail string, or '' when it cannot be computed."""
    try:
        value = _eval(defn.key_dial.expr, names)
        return f"{defn.key_dial.expr} = {value:.3g}"
    except (ArithmeticError, TypeError, ValueError, NameError):
        return ""


def _missing(record: dict, hidden: dict) -> set[str]:
    return {k for k, v in record.items() if v is None and ("_" + k) in hidden}


def evaluate(
    defn: Definition,
    record: dict,
    hidden: dict | None,
    engine: Engine,
    base: Evaluation | None = None,
) -> tuple[bool | str, str]:
    """Run the scenario's test on one drawn record.

    ``record`` holds the drawn field values, a hidden (P8) field as None; ``hidden`` holds the
    draw's helpers, where ``"_" + field`` is a hidden field's value. ``base`` is the engine's
    evaluation of the record with hidden values filled in, when the caller already has it.
    Returns ``(True | False | "needs_data", detail)``.
    """
    hidden = hidden or {}
    missing = _missing(record, hidden)
    if missing and missing & fields_read(defn, engine):
        return "needs_data", "missing " + ",".join(sorted(missing))
    rec = {k: (hidden["_" + k] if k in missing else v) for k, v in record.items()}
    fired, detail, _info = _run(defn, rec, engine, base, full=False)
    return fired, detail


def explain(
    defn: Definition,
    record: dict,
    hidden: dict | None,
    engine: Engine,
    base: Evaluation | None = None,
) -> dict:
    """Every step of the test on one drawn record, for diagnosis. Arguments as ``evaluate``.

    Returns ``fired`` (exactly ``evaluate``'s result) and ``detail`` (its detail), then the
    steps on the record with hidden values filled in, so for a needs_data draw they describe
    the hidden household: ``would_fire`` (the result there; equals ``fired`` unless that is
    ``"needs_data"``), ``gate`` (bool), ``causes`` (one bool per cause), ``outcome`` (bool),
    ``conditions`` (one bool per condition), ``fix_ratio`` (best fix shortfall / base
    shortfall, when the fixes were tried and the base shortfall is positive, else None), and
    the base evaluation's ``depletion_year`` and ``shortfall``. Every cause and condition is
    evaluated, also after one fails; one that cannot be evaluated past that point is None.
    The fixes are tried only when the test reaches them. Unlike ``evaluate``, the record is
    always projected (a ``CannotRepresent`` from the engine propagates)."""
    hidden = hidden or {}
    missing = _missing(record, hidden)
    rec = {k: (hidden["_" + k] if k in missing else v) for k, v in record.items()}
    would, detail, info = _run(defn, rec, engine, base, full=True)
    fired = would
    if missing and missing & fields_read(defn, engine):
        fired, detail = "needs_data", "missing " + ",".join(sorted(missing))
    base = info.pop("base")
    return {
        "fired": fired,
        "would_fire": would,
        **info,
        "depletion_year": base.depletion_year,
        "shortfall": base.shortfall,
        "detail": detail,
    }


def _quiet(expr: str, names: _Names) -> bool | None:
    """An expression's truth past the step that decided the test, or None when it cannot be
    evaluated there (a condition reading the depletion year of a plan that lasts)."""
    try:
        return bool(_eval(expr, names))
    except Exception:  # noqa: BLE001 - diagnosis only; the decided result stands
        return None


def _run(defn: Definition, rec: dict, engine: Engine, base: Evaluation | None, full: bool):
    """Steps 2-5 on a filled-in record: ``(result, detail, info)``. Without ``full`` it stops
    at the first step that decides (``evaluate``); with it every step is recorded in ``info``
    and the result and detail are the same."""
    screen = Screen(rec, {}, set())
    names = _Names(rec, screen)
    info: dict = dict(gate=True, causes=[], outcome=None, conditions=[], fix_ratio=None)
    verdict = None

    # 2. gate and cause
    if defn.gate == "working" and rec["retirement_year"] < 2026:
        info["gate"], verdict = False, (False, "retired")
    elif defn.gate == "retired" and rec["retirement_year"] >= 2026:
        info["gate"], verdict = False, (False, "still working")
    if verdict and not full:
        return *verdict, info
    for expr in defn.cause:
        ok = bool(_eval(expr, names)) if verdict is None else _quiet(expr, names)
        info["causes"].append(ok)
        if verdict is None and not ok:
            dial = _dial(defn, names)
            verdict = (False, f"{expr} is false" + (f" ({dial})" if dial else ""))
            if not full:
                return *verdict, info
    lead = ""
    if verdict is None:
        dial = _dial(defn, names)
        lead = f"{dial}, " if dial else ""

    # 3. outcome
    if base is None:
        base = engine.evaluate(rec)
    info["base"] = base
    facts = _Facts(rec, screen, base, engine, defn.heir_rate)
    names.facts = facts
    if defn.outcome == "median_shortfall":
        year = base.depletion_year
        ok, miss = year is not None, lead + "no median shortfall"
        why = f"runs out at {year - rec['birth_year']}" if ok else ""
    elif defn.outcome == "success_below":
        success = facts["success"]
        ok = not success >= defn.outcome_line
        miss = lead + f"success {success:.2f} >= {defn.outcome_line:g}"
        why = f"success {success:.2f}"
    else:
        heir, line = facts["net_to_heir"], defn.outcome_line * rec["salary"]
        ok = not heir >= line
        miss = lead + f"net to heir {heir:,.0f} >= {line:,.0f}"
        why = f"net to heir {heir:,.0f}"
    info["outcome"] = ok
    if verdict is None and not ok:
        verdict = (False, miss)
        if not full:
            return *verdict, info

    # 4. conditions
    for expr in defn.conditions:
        ok = bool(_eval(expr, names)) if verdict is None else _quiet(expr, names)
        info["conditions"].append(ok)
        if verdict is None and not ok:
            verdict = (False, f"{lead}{why}, but {expr} is false")
            if not full:
                return *verdict, info
    if verdict is not None:
        return *verdict, info
    if not defn.fixes:
        return True, f"{lead}{why}", info

    # 5. fixes
    tried, skipped = [], []
    for spec in defn.fixes:
        try:
            fix = _fix(spec, names)
            tried.append((fix, engine.evaluate(rec, fix)))
        except CannotRepresent as e:
            skipped.append(f"{spec.kind}: {e}")
    note = f" (skipped {'; '.join(skipped)})" if skipped else ""
    if not tried:
        return False, f"{lead}{why}, but the engine cannot apply any fix{note}", info
    best = min(ev.shortfall for _fix_, ev in tried)
    if base.shortfall > 0:
        info["fix_ratio"] = best / base.shortfall
    if defn.outcome == "median_shortfall":
        fired = best <= defn.fix_share * base.shortfall
        detail = f"{lead}{why}, fix leaves {best:,.0f} of {base.shortfall:,.0f}{note}"
        return fired, detail, info
    if defn.outcome == "success_below":
        cleared = []
        for fix, _ev in tried:
            try:
                cleared.append(_fix_success(engine, rec, fix) >= defn.outcome_line)
            except CannotRepresent as e:
                skipped.append(f"{fix.kind}: {e}")
        note = f" (skipped {'; '.join(skipped)})" if skipped else ""
        return any(cleared), f"{lead}{why}, a fix clears it: {any(cleared)}{note}", info
    line = defn.outcome_line * rec["salary"]
    cleared = any(net_to_heir(ev, defn.heir_rate) >= line for _fix_, ev in tried)
    return cleared, f"{lead}{why}, a fix clears it: {cleared}{note}", info


def _fix(spec: FixSpec, names: _Names) -> Fix:
    """The fix a spec describes on this record. A purchase year that is not a whole number
    raises CannotRepresent (the fix is skipped and named in the detail), never truncated."""
    amount = _eval(spec.amount, names) if isinstance(spec.amount, str) else spec.amount
    year = _eval(spec.year, names) if isinstance(spec.year, str) else spec.year
    if year is not None:
        if year != round(year):
            raise CannotRepresent(f"purchase year {year:g} is not a whole year")
        year = int(round(year))
    return Fix(spec.kind, float(amount), year)


def _fix_success(engine: Engine, record: dict, fix: Fix) -> float:
    """Success probability with a fix applied, from an engine whose ``success_probability``
    takes a ``fix`` argument (an optional extension of the protocol)."""
    try:
        params = inspect.signature(engine.success_probability).parameters
    except (TypeError, ValueError):
        params = {}
    if "fix" not in params:
        raise CannotRepresent(f"{engine.name} has no success probability for a fixed plan")
    return engine.success_probability(record, fix=fix)
