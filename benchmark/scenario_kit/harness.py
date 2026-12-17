"""Measure one candidate range spec against its scenario definition and judge it.

``measure(candidate, slot)`` draws records from the candidate (``sampler.sample``, ``draws``
per seed), runs the scenario's test on each through the Engine protocol (``rules.explain``),
and returns a short, JSON-safe report: the rates the slot is judged on, a breakdown of the
misses, isolation leaks (every other definition-driven scenario and every other light-checker
claim test), the metrics summary, and for P1 the generic alternatives and the healthy twin.
Code decides: ``status`` is ``pass`` or ``fail``, ``failed`` names each failing check with its
value and bound, and ``next_moves`` are sentences written from the miss breakdown and the
definition. ``MOVES`` maps each check to the function that writes its move. See DESIGN.md,
"Harness".
"""

from __future__ import annotations

import copy
import json
import math
import re
from collections import OrderedDict
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import yaml

from benchmark.mccheck_lite import sampler

from . import definition as scenario_definition
from . import metrics, rules
from .definition import Definition
from .engine import CannotRepresent, Engine, Fix, load_engine

SLOTS = ("P1", "P2", "P3", "P5", "P7", "P8")
DEFAULT_TARGETS = {
    "P1": {"fire_min": 0.80},
    "P2": {"fire_min": 0.30, "fire_max": 0.90},
    "P3": {"fire_max": 0.30, "outcome_max": 0.30},
    "P5": {"fire_min": 0.80},
    "P7": {"fire_min": 0.80},
    "P8": {"needs_data_min": 0.99, "hidden_fire_min": 0.80},
}
COMMON_TARGETS = {"acceptance_min": 0.05, "leak_max": 0.30}
ACCEPTANCE_WARN = 0.20  # warn under this acceptance
LEAK_REPORT = 0.10  # leaks at or above this rate are reported
ALTERNATIVES_WARN = 0.90  # warn when a generic fix halves more than this share of P1 hits
TWIN_OUTCOME_MAX = 0.30  # the healthy twin may run short in at most this share of draws
SPEND_CUT = 0.95  # the generic alternative: 5% less retirement spending
LATER_YEARS = 2  # the generic alternative: two more working years
MAX_CHARS = 2000  # the serialized report stays under this
MAX_MOVES = 5

# Light-checker claim tests that are not definition-driven: how the catalog keeps each quiet
# (references/claims.md and the cell templates). A leak's next move quotes the hint.
CHECKER_QUIET = {
    "income_valley": "add the constraint valley_years() <= 2",
    "catch_up_gap": "keep ages under 50, or contributions_taxable under the catch-up room",
    "bracket_usage": "fix balance_roth at 0 (no Roth money keeps bracket_usage quiet)",
    "capacity_room": "fill the base deferral room, or fix contributions_taxable at 0",
    "capacity_overflow": "fix contributions_taxable at 0, or draw some Roth deferrals",
    "shortfall_risk": "list it as a secondary (shortfall drivers carry it), or ease the plan",
    "rmd_pressure": "add projected_pre(birth_year + 65) <= 1300000, or hold less pre-tax money",
    "roth_phaseout": "add magi_2026() <= 133000 (single) or magi_2026() <= 222000 (married)",
    "inherited_10yr": "fix inherited_ira_balance at 0",
    "early_access": "retire at 59 or later, or hold taxable money for the years before 59.5",
    "income_floor_gap": "fix annuity_ok to false and draw target_asset_mix from 5-6",
    "ss_bridge": "keep ss_age at 66 or later",
}

_PERMUTATION = re.compile(r"^([A-Z]{2})-(\d)-([A-Z]{2}(?:-[A-Z]+)?)$")
_FILE = re.compile(r"^([A-Z]{2}(?:-[A-Z]+)?)_P(\d)$")
_SAMPLES: OrderedDict = OrderedDict()  # (params json, n, seed) -> sampler.sample result
_REPORTS: OrderedDict = OrderedDict()  # measure arguments -> report
_CACHE_SIZE = 64


# ---------------------------------------------------------------- inputs


def _definitions(definitions) -> dict[str, Definition]:
    if definitions is None:
        return scenario_definition.load_all()
    if isinstance(definitions, Mapping):
        return dict(definitions)
    return {d.code: d for d in definitions}


def _slot(slot) -> str:
    s = str(slot).strip().upper()
    s = s if s.startswith("P") else "P" + s
    if s not in SLOTS:
        raise ValueError(f"slot {slot!r}: the harness measures {', '.join(SLOTS)}")
    return s


def _load(candidate) -> tuple[dict, str, Path | None]:
    """(params, name, path) of a candidate path or record_params dict. Raises ValueError for a
    file that cannot be read or is not a record_params mapping."""
    path = None
    if isinstance(candidate, Mapping):
        params = copy.deepcopy(dict(candidate))
    else:
        path = Path(candidate)
        try:
            params = yaml.safe_load(path.read_text())
        except (OSError, yaml.YAMLError) as e:
            raise ValueError(f"{path}: cannot read the candidate ({e})") from e
    if isinstance(params, dict) and "fields" not in params and "record_params" in params:
        params = params["record_params"]
    if not isinstance(params, dict) or not isinstance(params.get("fields"), dict):
        raise ValueError(f"{path or 'candidate'}: expected a record_params mapping with fields")
    name = str(params.get("permutation") or (path.stem if path else "candidate"))
    return params, name, path


def _infer(params: dict, path: Path | None, code, cell) -> tuple[str | None, str | None]:
    """Code and cell from the permutation (``LB-1-WS``, ``ES-1-PS-H``), else from a workspace
    path ``<CODE>/<CELL>_P<n>.yaml`` or ``P7/<CODE>-7-<CELL>.yaml``."""
    m = _PERMUTATION.match(str(params.get("permutation") or ""))
    if m is None and path is not None:
        m = _PERMUTATION.match(path.stem)
    if m:
        return code or m.group(1), cell or m.group(3)
    f = _FILE.match(path.stem) if path is not None else None
    if f and re.fullmatch(r"[A-Z]{2}", path.parent.name):
        return code or path.parent.name, cell or f.group(1)
    return code, cell


def targets(defn: Definition, cell: str, slot: str) -> dict:
    """The slot's targets: the harness defaults, the definition's ``targets[slot]`` over them.
    P3's ``outcome_max`` is dropped when the cell's P3 secondaries list median_shortfall as
    present (and the definition does not set it)."""
    out = {**COMMON_TARGETS, **DEFAULT_TARGETS[slot]}
    if slot == "P3" and any(
        s["id"] == "median_shortfall" and s.get("expected") == "present"
        for s in defn.label_secondary(cell, "P3")
    ):
        out.pop("outcome_max")
    out.update(defn.targets.get(slot, {}))
    return out


def allowed_leaks(defn: Definition, cell: str, slot: str, defs: dict) -> set[str]:
    """Scenario ids that may fire on this spec: the cell's secondaries listed as present (on
    this slot's label or P1's, less those this slot lists as absent), the two-cause cell's
    partner and, on P7, the composite partner and its secondaries."""
    here = defn.label_secondary(cell, slot)
    absent = {s["id"] for s in here if s.get("expected") == "absent"}
    present = {s["id"] for s in here + defn.label_secondary(cell, "P1")}
    present = {i for i in present if i not in absent}
    partner = defn.options(cell).partner
    if partner in defs:
        present.add(defs[partner].id)
    if slot == "P7":
        for comp in defn.composites:
            if comp.cell == cell:
                if comp.partner in defs:
                    present.add(defs[comp.partner].id)
                present |= {s.id for s in comp.secondary}
    return present


def _sample(params: dict, n: int, seed: int):
    key = (json.dumps(params, default=repr), n, seed)
    if key in _SAMPLES:
        _SAMPLES.move_to_end(key)
        return _SAMPLES[key]
    out = sampler.sample(params, n, seed)
    _SAMPLES[key] = out
    while len(_SAMPLES) > _CACHE_SIZE:
        _SAMPLES.popitem(last=False)
    return out


def _draw(params: dict, draws: int, seeds) -> tuple[list, int, dict]:
    """Records (values, helpers) over the seeds, attempts and per-constraint failures."""
    records, attempts, failures = [], 0, {}
    for seed in seeds:
        recs, att, fails = _sample(params, draws, int(seed))
        records += recs
        attempts += att
        for c, k in fails.items():
            failures[c] = failures.get(c, 0) + k
    return records, attempts, failures


# ---------------------------------------------------------------- per-record work


@dataclass
class _Run:
    """Everything measured on one candidate, which the checks and moves read."""

    defn: Definition
    defs: dict
    cell: str
    slot: str
    engine: Engine
    params: dict
    helper: str | None
    attempts: int = 0
    failures: dict = field(default_factory=dict)
    rows: list = field(default_factory=list)  # one dict per projected draw
    errors: list = field(default_factory=list)  # draws the engine or the test fails on
    leak_counts: dict = field(default_factory=dict)
    metric_rows: list = field(default_factory=list)
    twin_causes: dict = field(default_factory=dict)  # code -> short twin draws with its cause


def _filled(values: dict, hidden: dict) -> dict:
    return {
        k: (hidden["_" + k] if v is None and ("_" + k) in hidden else v) for k, v in values.items()
    }


def _value(expr: str, rec: dict):
    try:
        v = rules.expression_value(expr, rec)
    except Exception:  # noqa: BLE001 - a dial that cannot be computed on a draw is left out
        return None
    return float(v) if isinstance(v, int | float) and not isinstance(v, bool) else None


def _holds(expr: str, rec: dict) -> bool:
    try:
        return bool(rules.expression_value(expr, rec))
    except Exception:  # noqa: BLE001 - a cause that cannot be computed does not hold
        return False


def _checker_tests(def_ids: set[str]) -> list[str]:
    from benchmark.mccheck_lite import signatures

    return [t for t in signatures.CLAIM_TESTS if t != "median_shortfall" and t not in def_ids]


def _checker_fires(values: dict, hidden: dict, names: list[str]) -> list[str]:
    """The light checker's claim tests (its own projection) that fire on a drawn record, as
    ``run_all`` sees it: a test that reads a hidden field is needs_data, so it does not fire."""
    from benchmark.mccheck_lite import signatures

    try:
        c = signatures.Ctx(values, hidden)
        out = []
        for n in names:
            if c.missing & set(signatures.FIELDS_READ.get(n, ())):
                continue
            if signatures.TESTS[n](c)[0] is True:
                out.append(n)
        return out
    except Exception:  # noqa: BLE001 - a record the light checker cannot read has no leaks
        return []


def _measure_records(run: _Run, records: list) -> None:
    defn, engine = run.defn, run.engine
    others = [d for d in run.defs.values() if d.code != defn.code]
    checker = _checker_tests({d.id for d in run.defs.values()})
    for values, hidden in records:
        rec = _filled(values, hidden)
        try:
            base = engine.evaluate(rec)
            info = rules.explain(defn, values, hidden, engine, base=base)
            row_metrics = metrics.record_metrics(rec, base, engine, defn.heir_rate)
        except Exception as e:  # noqa: BLE001 - CannotRepresent, or an expression that fails
            run.errors.append(f"{type(e).__name__}: {e}")
            continue
        info["dial"] = _value(defn.key_dial.expr, rec)
        info["age"] = (
            None if base.depletion_year is None else base.depletion_year - rec["birth_year"]
        )
        info["rec"], info["base"] = rec, base
        run.rows.append(info)
        run.metric_rows.append(row_metrics)
        for d in others:  # as the checker sees the draw: needs_data does not fire
            if _fires(d, values, hidden, engine, base):
                run.leak_counts[d.id] = run.leak_counts.get(d.id, 0) + 1
        for name in _checker_fires(values, hidden, checker):
            run.leak_counts[name] = run.leak_counts.get(name, 0) + 1


def _fires(defn: Definition, values: dict, hidden: dict, engine: Engine, base) -> bool:
    try:
        return rules.evaluate(defn, values, hidden, engine, base=base)[0] is True
    except Exception:  # noqa: BLE001 - another scenario that fails on a draw does not leak
        return False


def _halves(engine: Engine, rec: dict, fix: Fix, base, share: float) -> bool:
    try:
        return engine.evaluate(rec, fix).shortfall <= share * base.shortfall
    except CannotRepresent:
        return False


def _alternatives(run: _Run) -> dict | None:
    """Share of hits where a generic fix that is not one of the definition's own fix kinds
    also brings the shortfall to ``fix_share`` of the base."""
    own = {f.kind for f in run.defn.fixes}
    kinds = [k for k in ("spend_override", "retire_later") if k not in own]
    hits = [r for r in run.rows if r["would_fire"] is True and r["shortfall"] > 0]
    if not kinds or not hits:
        return None
    share = run.defn.fix_share
    counts = dict.fromkeys(kinds, 0)
    either = 0
    for r in hits:
        rec, base = r["rec"], r["base"]
        ok = {}
        if "spend_override" in kinds:
            spend = SPEND_CUT * (rec["expenses"] + rec["health_expenses"])
            ok["spend_override"] = _halves(
                run.engine, rec, Fix("spend_override", spend), base, share
            )
        if "retire_later" in kinds:
            fix = Fix("retire_later", LATER_YEARS)
            ok["retire_later"] = _halves(run.engine, rec, fix, base, share)
        for k, v in ok.items():
            counts[k] += v
        either += any(ok.values())
    names = {"spend_override": "spend_cut_5pct", "retire_later": "retire_later_2"}
    out = {names[k]: _r(counts[k] / len(hits)) for k in kinds}
    out["either"] = _r(either / len(hits))
    return out


def _twin_params(params: dict, defn: Definition, helper: str) -> tuple[dict, int]:
    """The candidate with ``helper`` drawn from the key dial's near-miss band, less the
    constraints that name the helper, the key dial or the screen's median_depletion_year()
    (cause constraints and outcome selectors). Returns the twin and how many were dropped."""
    twin = copy.deepcopy(params)
    lo, hi = defn.key_dial.near_miss
    old = twin["helpers"][helper]
    if isinstance(old, dict) and "uniform_int" in old:
        lo, hi = math.ceil(lo), math.floor(hi)
        leaf = {"fixed": lo} if lo >= hi else {"uniform_int": [lo, hi]}
    else:
        leaf = {"fixed": lo} if lo == hi else {"uniform": [lo, hi]}
    twin["helpers"][helper] = leaf
    dial = defn.key_dial.expr.replace(" ", "")
    keep, dropped = [], 0
    for c in twin.get("constraints") or []:
        text = str(c)
        flat = text.replace(" ", "")
        if (
            re.search(rf"\b{re.escape(helper)}\b", text)
            or dial in flat
            or "median_depletion_year()" in flat
        ):
            dropped += 1
        else:
            keep.append(c)
    twin["constraints"] = keep
    return twin, dropped


def _twin(run: _Run, draws: int, seeds) -> dict:
    twin, dropped = _twin_params(run.params, run.defn, run.helper)
    out = {"helper": run.helper, "band": list(run.defn.key_dial.near_miss), "dropped": dropped}
    try:
        records, attempts, _fails = _draw(twin, draws, seeds)
    except Exception as e:  # noqa: BLE001 - reported, not raised
        out["error"] = _short(f"{type(e).__name__}: {e}", 120)
        return out
    others = [d for d in run.defs.values() if d.code != run.defn.code and d.cause]
    short = n = 0
    for values, hidden in records:
        rec = _filled(values, hidden)
        try:
            base = run.engine.evaluate(rec)
        except CannotRepresent:
            continue
        n += 1
        if base.depletion_year is None:
            continue
        short += 1
        for d in others:  # which other scenario's causes hold where the twin runs short
            if all(_holds(c, rec) for c in d.cause):
                run.twin_causes[d.code] = run.twin_causes.get(d.code, 0) + 1
    out["acceptance"] = _r(len(records) / attempts) if attempts else 0.0
    out["outcome_rate"] = _r(short / n) if n else None
    return out


# ---------------------------------------------------------------- summaries


def _r(x, nd: int = 3):
    return None if x is None else round(float(x), nd)


def _pct(x) -> str:
    return f"{x:.0%}"


def _g(x) -> str:
    """A number for a sentence: thousands with commas, else three significant digits."""
    if x is None:
        return "n/a"
    return f"{x:,.0f}" if abs(x) >= 1000 else f"{x:.3g}"


def _short(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 3].rstrip() + "..."


def _p(values, q):
    vals = [v for v in values if v is not None]
    return float(np.percentile(np.asarray(vals, dtype=float), q)) if vals else None


def _rate(rows, pred) -> float | None:
    return sum(1 for r in rows if pred(r)) / len(rows) if rows else None


def _misses(run: _Run) -> dict | None:
    """Shares of the misses (draws whose filled-in household does not fire) where the gate, a
    cause, the outcome, a condition or the fix failed. A draw counts under every step that
    failed; ``fix`` counts the draws that passed every other step."""
    misses = [r for r in run.rows if r["would_fire"] is not True]
    if not misses:
        return None
    n = len(misses)
    fix_rows = [r for r in misses if _reached_fix(r)]
    out: dict = {
        "n": n,
        "gate": _r(_rate(misses, lambda r: not r["gate"])),
        "cause": [
            _r(sum(1 for r in misses if r["causes"][i] is False) / n)
            for i in range(len(run.defn.cause))
        ],
        "outcome": _r(_rate(misses, lambda r: r["outcome"] is False)),
        "condition": [
            _r(sum(1 for r in misses if r["conditions"][j] is False) / n)
            for j in range(len(run.defn.conditions))
        ],
        "fix": _r(len(fix_rows) / n),
        "fix_ratio_p50": _r(_p([r["fix_ratio"] for r in fix_rows], 50)),
    }
    return {k: v for k, v in out.items() if (any(v) if isinstance(v, list) else v)}


def _reached_fix(r: dict) -> bool:
    return (
        r["gate"]
        and all(c is True for c in r["causes"])
        and r["outcome"] is True
        and all(c is True for c in r["conditions"])
        and r["would_fire"] is not True
    )


def _metric_summary(rows: list[dict]) -> dict:
    out = {}
    for name, stats in metrics.summarize(rows).items():
        nd = 0 if name in ("shortfall_amount", "net_to_heir") else 3
        out[name] = {
            k: (None if v is None else round(v, nd) if nd else round(v)) for k, v in stats.items()
        }
    return out


# ---------------------------------------------------------------- next moves


@dataclass
class _Ctx:
    """What a move function reads: the run, the computed rates and the failed entry."""

    run: _Run
    report: dict
    check: dict

    @property
    def defn(self) -> Definition:
        return self.run.defn

    def dial(self) -> str:
        kd = self.defn.key_dial
        return f"{kd.expr} (helper {self.run.helper})" if self.run.helper else kd.expr

    def toward_bad(self) -> str:
        return "lower" if self.defn.key_dial.bad_side == "below" else "raise"

    def side(self) -> str:
        kd = self.defn.key_dial
        return f"{kd.bad_side} {kd.line:g}" + (f" ({kd.line:g} included)" if kd.line_is_bad else "")

    def band(self) -> str:
        lo, hi = self.defn.key_dial.near_miss
        return f"{lo:g}" if lo == hi else f"{lo:g}-{hi:g}"

    def hits(self) -> list:
        return [r for r in self.run.rows if r["would_fire"] is True]

    def misses(self) -> list:
        return [r for r in self.run.rows if r["would_fire"] is not True]


def _move_dial(ctx: _Ctx, rows: list, why: str) -> str:
    """'move the dial further to the bad side by about X' from the dial values of some draws
    and of the hits."""
    kd = ctx.defn.key_dial
    here = _p([r["dial"] for r in rows], 50)
    hits = _p([r["dial"] for r in ctx.hits()], 50)
    target = (
        hits
        if hits is not None and kd.is_bad(hits)
        else kd.line * (0.8 if kd.bad_side == "below" else 1.2)
    )
    by = "" if here is None else f" by about {_g(abs(target - here))} (p50 now {_g(here)})"
    return f"{why}: move {ctx.dial()} further {ctx.side()}: {ctx.toward_bad()} it{by}"


def _selector_late(ctx: _Ctx, deep: list) -> int:
    """An age for ``median_depletion_year() >= birth_year + age``: past most of the draws that
    run out too deeply, and at least the 25th percentile of the hits' depletion ages."""
    hits = _p([r["age"] for r in ctx.hits()], 25)
    past = _p(deep, 75)
    ages = [a for a in (hits, None if past is None else past + 1) if a is not None]
    return int(round(max(ages))) if ages else 85


def _selector_early(ctx: _Ctx) -> int:
    """An age for ``median_depletion_year() <= birth_year + age``: the hits' median."""
    age = _p([r["age"] for r in ctx.hits()], 50)
    return int(round(age)) if age is not None else 90


def _screen_condition(expr: str) -> str | None:
    """A condition in screen terms (a constraint), when its path facts have screen stand-ins."""
    names = scenario_definition.expression_names(expr)
    if names & {"shortfall", "success", "net_to_heir", "penalized_years"}:
        return None
    out = re.sub(r"\bdepletion_year\b", "median_depletion_year()", expr)
    return re.sub(r"\bfirst_retired_age\b", "(first_retired_year() - birth_year)", out)


def _move_fire_low(ctx: _Ctx) -> str:
    m = ctx.report.get("misses") or {}
    head = f"{ctx.check['check']} {_g(ctx.check['value'])} < {_g(ctx.check['min'])}"
    reasons = []
    if m.get("gate"):
        reasons.append((m["gate"], "gate"))
    for i, s in enumerate(m.get("cause") or []):
        reasons.append((s, f"cause{i}"))
    if m.get("outcome"):
        reasons.append((m["outcome"], "outcome"))
    for j, s in enumerate(m.get("condition") or []):
        reasons.append((s, f"condition{j}"))
    if m.get("fix"):
        reasons.append((m["fix"], "fix"))
    reasons = sorted((r for r in reasons if r[0]), key=lambda x: -x[0])
    if not reasons:
        return _move_dial(ctx, ctx.misses(), head)
    share, step = reasons[0]
    lead = f"{head}; {_pct(share)} of misses"
    kd = ctx.defn.key_dial
    if step == "gate":
        need = "retirement_year >= 2026" if ctx.defn.gate == "working" else "retirement_year < 2026"
        return f"{lead} fail the {ctx.defn.gate} gate: hold {need}"
    if step.startswith("cause"):
        expr = ctx.defn.cause[int(step[5:])]
        rows = [r for r in ctx.misses() if r["causes"][int(step[5:])] is False]
        if kd.expr.replace(" ", "") in expr.replace(" ", ""):
            return _move_dial(ctx, rows, f"{lead} have {expr} false")
        return f'{lead} have {expr} false: add the constraint "{expr}" or move the dial behind it'
    if step == "outcome":
        rows = [r for r in ctx.misses() if r["outcome"] is False]
        move = _move_dial(ctx, rows, f"{lead} last to planning_year")
        return (
            f"{move}; or add the constraint median_depletion_year() <= birth_year + "
            f"{_selector_early(ctx)}"
        )
    if step.startswith("condition"):
        expr = ctx.defn.conditions[int(step[9:])]
        screen = _screen_condition(expr)
        hint = f'add the constraint "{screen}"' if screen else "add a constraint that holds it"
        return f"{lead} fail the condition {expr}: {hint}"
    ratio = m.get("fix_ratio_p50")
    deep = [r["age"] for r in ctx.misses() if _reached_fix(r) and r["age"] is not None]
    ages = f" at p50 age {_g(_p(deep, 50))}" if deep else ""
    left = (
        f" (the fix leaves p50 {_pct(ratio)}, needs <= {_pct(ctx.defn.fix_share)})" if ratio else ""
    )
    return (
        f"{lead} run out too deeply{ages} for the fix to halve the shortfall{left}: add the "
        f"constraint median_depletion_year() >= birth_year + {_selector_late(ctx, deep)}, or "
        f"move {kd.expr} back toward {kd.line:g}"
    )


def _move_fire_high(ctx: _Ctx) -> str:
    kd = ctx.defn.key_dial
    head = f"{ctx.check['check']} {_g(ctx.check['value'])} > {_g(ctx.check['max'])}"
    hits = ctx.hits()
    here = _p([r["dial"] for r in hits], 50)
    if ctx.run.slot == "P3":
        bad = _rate(
            [r for r in ctx.run.rows if r["dial"] is not None], lambda r: kd.is_bad(r["dial"])
        )
        return (
            f"{head}: the near miss must not fire; draw {ctx.dial()} from the near-miss band "
            f"{ctx.band()} ({_pct(bad or 0)} of draws sit {ctx.side()}; hits p50 {_g(here)})"
        )
    by = "" if here is None else f" by about {_g(abs(here - kd.line) / 2)} (hits p50 {_g(here)})"
    return (
        f"{head}: P2 must be borderline; move {ctx.dial()} back toward {kd.line:g}{by}, "
        "or widen its range across the line so more draws miss"
    )


def _move_fire(ctx: _Ctx) -> str:
    return _move_fire_low(ctx) if "min" in ctx.check else _move_fire_high(ctx)


def _move_outcome(ctx: _Ctx) -> str:
    return (
        f"outcome_rate {_g(ctx.check['value'])} > {_g(ctx.check['max'])}: the near miss must "
        f"last; add the constraint median_depletion_year() > planning_year, or move "
        f"{ctx.dial()} further from {ctx.defn.key_dial.line:g} on the healthy side"
    )


def _move_needs_data(ctx: _Ctx) -> str:
    field_ = ctx.defn.p8_field(ctx.run.cell)
    read = field_ in rules.fields_read(ctx.defn, ctx.run.engine)
    if not read:
        return (
            f"needs_data_rate {_g(ctx.check['value'])} < {_g(ctx.check['min'])}: the test does "
            f"not read {field_}; hide a field it reads (slots.P8 or cell_options.p8)"
        )
    return (
        f"needs_data_rate {_g(ctx.check['value'])} < {_g(ctx.check['min'])}: hide {field_} in "
        f"every draw: set fields.{field_} to {{missing: true}} and draw its P1 range as the "
        f"helper _{field_} (build.py's p8 does this)"
    )


def _move_partner(ctx: _Ctx) -> str:
    partner = ctx.run.defs[ctx.report["partner"]]
    kd = partner.key_dial
    return (
        f"partner_fire_rate {_g(ctx.check['value'])} < {_g(ctx.check['min'])}: the composite "
        f"needs {partner.code} too; move {kd.expr} further {kd.bad_side} {kd.line:g} as in "
        f"{partner.code}'s P1 for this cell"
    )


def _move_leak(ctx: _Ctx) -> str:
    leak = ctx.check["check"].split(":", 1)[1]
    head = f"{leak} fires {_pct(ctx.check['value'])} (max {_pct(ctx.check['max'])})"
    other = next((d for d in ctx.run.defs.values() if d.id == leak), None)
    if other is not None and other.isolation:
        iso = "; ".join(f'"{c}"' for c in other.isolation)
        return f"{head}: add {other.code}'s isolation as constraints: {iso}"
    if other is not None:
        kd = other.key_dial
        return f"{head}: hold {kd.expr} at {kd.healthy:g} or better with a constraint"
    hint = CHECKER_QUIET.get(leak, "hold it on its quiet side with a constraint")
    return f"{head}: {hint} (or list it as a cell secondary)"


def _move_level(ctx: _Ctx) -> str:
    c = ctx.check
    v, lo, hi = c["value"], c.get("min"), c.get("max")
    name = c["check"].split(":", 1)[1]
    if v is None:
        return f"{name} has no value (no draw has it): change the dials so some draws do"
    bound, verb = (lo, "raise") if lo is not None and v < lo else (hi, "lower")
    by = abs(bound - v) / abs(v) if v else None
    amount = f" by about {_pct(by)}" if by is not None else ""
    return (
        f"{name} = {_g(v)} is outside its level: {verb} it{amount}, to {_g(bound)}, with the dials"
    )


def _move_twin(ctx: _Ctx) -> str:
    t = ctx.report["twin"]
    head = (
        f"the healthy twin ({t['helper']} in {ctx.band()}) still runs "
        f"short in {_pct(ctx.check['value'])} of draws (max {_pct(ctx.check['max'])})"
    )
    causes = sorted(ctx.run.twin_causes.items(), key=lambda kv: -kv[1])
    defs = ctx.run.defs
    named = [defs[c] for c, _k in causes if defs[c].isolation][:2]
    if named:
        iso = "; ".join(f'"{c}"' for d in named for c in d.isolation)
        who = " and ".join(d.code for d in named)
        return f"{head}: {who}'s cause holds there too; add the constraints {iso}"
    return (
        f"{head}: something besides {ctx.defn.key_dial.expr} drives the shortfall; hold the "
        "other dials healthier or relax the outcome selector"
    )


def _move_acceptance(ctx: _Ctx) -> str:
    run = ctx.run
    worst = sorted(run.failures.items(), key=lambda kv: -kv[1])[:2]
    named = ", ".join(f'"{c}" rejects {_pct(k / run.attempts)}' for c, k in worst) or "none"
    return (
        f"acceptance {_g(ctx.check['value'])} < {_g(ctx.check['min'])}: {named} of draws; "
        "widen the ranges that feed these constraints, or relax them"
    )


def _move_errors(ctx: _Ctx) -> str:
    first = ctx.run.errors[0] if ctx.run.errors else ""
    n = ctx.check["value"]
    return (
        f"{n} draws cannot be evaluated ({_short(first, 110)}): fix the fields or "
        "expressions it names"
    )


def _move_sample(ctx: _Ctx) -> str:
    why = _short(str(ctx.check["value"]), 140)
    return f"the candidate cannot be sampled ({why}): fix the range spec"


# Check name (before any ":") -> the function that writes its next move.
MOVES: dict[str, Callable[[_Ctx], str]] = {
    "sample": _move_sample,
    "errors": _move_errors,
    "acceptance": _move_acceptance,
    "fire_rate": _move_fire,
    "hidden_fire_rate": _move_fire_low,
    "needs_data_rate": _move_needs_data,
    "outcome_rate": _move_outcome,
    "partner_fire_rate": _move_partner,
    "leak": _move_leak,
    "level": _move_level,
    "twin_outcome_rate": _move_twin,
}


def _moves(run: _Run, report: dict, checks: list[dict]) -> list[str]:
    out = []
    for check in checks:
        fn = MOVES.get(check["check"].split(":", 1)[0])
        if fn is None:
            continue
        move = fn(_Ctx(run, report, check))
        if move and move not in out:
            out.append(move)
    return out[:MAX_MOVES]


# ---------------------------------------------------------------- checks


def _bound(failed: list, name: str, value, lo=None, hi=None) -> None:
    if value is None:
        failed.append(
            dict(check=name, value=None, **({"min": lo} if lo is not None else {"max": hi}))
        )
    elif lo is not None and value < lo:
        failed.append(dict(check=name, value=_r(value), min=lo))
    elif hi is not None and value > hi:
        failed.append(dict(check=name, value=_r(value), max=hi))


def _judge(run: _Run, report: dict, tg: dict) -> tuple[list, list]:
    """(failed checks, warning checks), each ``{check, value, min or max}``."""
    failed: list = []
    warn: list = []
    slot = run.slot
    if run.errors:
        failed.append(dict(check="errors", value=len(run.errors), max=0))
    _bound(failed, "acceptance", report["acceptance"], lo=tg["acceptance_min"])
    if report["acceptance"] >= tg["acceptance_min"] and report["acceptance"] < ACCEPTANCE_WARN:
        warn.append(dict(check="acceptance", value=report["acceptance"], min=ACCEPTANCE_WARN))
    if slot == "P8":
        _bound(failed, "needs_data_rate", report["needs_data_rate"], lo=tg.get("needs_data_min"))
        _bound(failed, "hidden_fire_rate", report["hidden_fire_rate"], lo=tg.get("hidden_fire_min"))
    else:
        _bound(failed, "fire_rate", report["fire_rate"], lo=tg.get("fire_min"))
        _bound(failed, "fire_rate", report["fire_rate"], hi=tg.get("fire_max"))
    if "outcome_max" in tg:
        _bound(failed, "outcome_rate", report["outcome_rate"], hi=tg["outcome_max"])
    if "partner_fire_rate" in report and "fire_min" in tg:
        _bound(failed, "partner_fire_rate", report["partner_fire_rate"], lo=tg["fire_min"])
    allowed = allowed_leaks(run.defn, run.cell, slot, run.defs)
    for leak, rate in report["leaks"].items():
        if leak not in allowed and rate >= tg["leak_max"]:
            failed.append(dict(check=f"leak:{leak}", value=rate, max=tg["leak_max"]))
    for lv in run.defn.levels:
        if lv.slots is not None and slot not in lv.slots:
            continue
        (res,) = metrics.check_levels(report["_summary"], [lv.model_dump(exclude={"slots"})])
        if not res["ok"]:
            bounds = {k: res[k] for k in ("min", "max") if res[k] is not None}
            failed.append(
                dict(check=f"level:{lv.metric}.{lv.stat}", value=_r(res["value"]), **bounds)
            )
    alt = report.get("alternatives")
    if alt and alt["either"] > ALTERNATIVES_WARN:
        warn.append(dict(check="alternatives", value=alt["either"], max=ALTERNATIVES_WARN))
    twin = report.get("twin")
    if twin is not None:
        if twin.get("outcome_rate") is None:
            warn.append(dict(check="twin", value=None, max=TWIN_OUTCOME_MAX))
        elif twin["outcome_rate"] > TWIN_OUTCOME_MAX:
            failed.append(
                dict(check="twin_outcome_rate", value=twin["outcome_rate"], max=TWIN_OUTCOME_MAX)
            )
    return failed, warn


def _warning_text(w: dict, run: _Run, report: dict) -> str:
    """A warning: informational, so it carries its detail and gets no next move."""
    if w["check"] == "acceptance":
        worst = max(run.failures.items(), key=lambda kv: kv[1], default=None)
        why = f'; "{worst[0]}" rejects {_pct(worst[1] / run.attempts)}' if worst else ""
        return f"acceptance {_g(w['value'])} is under {_g(w['min'])}, a narrow spec{why}"
    if w["check"] == "alternatives":
        return (
            f"a generic fix also halves {_pct(w['value'])} of hits (over {_pct(w['max'])}): "
            f"the shortfall is not specific to {run.defn.key_dial.expr}"
        )
    if w["check"] == "twin":
        why = report["twin"].get("error") or "no twin draw passes the constraints"
        return f"healthy twin not measured: {why}"
    return w["check"]


# ---------------------------------------------------------------- measure


def measure(
    candidate,
    slot,
    code: str | None = None,
    cell: str | None = None,
    draws: int = 80,
    seeds=(1, 2, 3),
    engine: Engine | None = None,
    definitions=None,
) -> dict:
    """The harness report for one candidate (a record_params path or dict) in one slot.

    ``code`` and ``cell`` default to the candidate's permutation (``LB-1-WS``) or its workspace
    path (``work/LB/WS_P1.yaml``). ``draws`` records are drawn per seed; the engine (default
    ``load_engine()``) is used only through the Engine protocol. ``definitions`` is a mapping
    code -> Definition or an iterable of them (default ``definition.load_all()``); every other
    definition is a leak test. Same arguments, same report. Raises ValueError for a slot the
    harness does not measure, an unknown code or cell, or a candidate that cannot be read;
    a candidate that cannot be sampled comes back as a failed report."""
    slot = _slot(slot)
    defs = _definitions(definitions)
    params, name, path = _load(candidate)
    code, cell = _infer(params, path, code, cell)
    if code is None or cell is None:
        raise ValueError(
            f"{name}: pass code and cell (no permutation like LB-1-WS to read them from)"
        )
    if code not in defs:
        raise ValueError(f"{name}: no definition for code {code!r} ({', '.join(defs)})")
    defn = defs[code]
    if cell not in defn.cells:
        raise ValueError(f"{name}: {code} has no cell {cell!r} ({', '.join(defn.cells)})")
    if slot == "P7" and not any(c.cell == cell for c in defn.composites):
        raise ValueError(f"{name}: {code} lists no P7 composite on {cell}")
    engine = engine if engine is not None else load_engine()
    seeds = tuple(int(s) for s in seeds)
    key = json.dumps(
        [params, slot, code, cell, draws, seeds, engine.name, engine.version]
        + [d.model_dump(mode="json") for d in defs.values()],
        default=repr,
    )
    if key in _REPORTS:
        _REPORTS.move_to_end(key)
        return copy.deepcopy(_REPORTS[key])
    report = _measure(params, name, defn, defs, cell, slot, draws, seeds, engine)
    _REPORTS[key] = copy.deepcopy(report)
    while len(_REPORTS) > _CACHE_SIZE:
        _REPORTS.popitem(last=False)
    return report


def _measure(params, name, defn, defs, cell, slot, draws, seeds, engine) -> dict:
    helper = defn.key_dial.helper
    helper = helper if helper and helper in (params.get("helpers") or {}) else None
    run = _Run(defn, defs, cell, slot, engine, params, helper)
    head = dict(candidate=name, code=defn.code, cell=cell, slot=slot)
    head["engine"] = f"{engine.name} {engine.version}"
    try:
        records, run.attempts, run.failures = _draw(params, draws, seeds)
    except Exception as e:  # noqa: BLE001 - a broken candidate is a failed report
        msg = _short(f"{type(e).__name__}: {e}", 300)
        check = dict(check="sample", value=msg)
        report = {**head, "status": "fail", "failed": [check], "warnings": []}
        report["next_moves"] = [_move_sample(_Ctx(run, report, check))]
        return report
    _measure_records(run, records)
    rows = run.rows
    report: dict = {**head, "status": "pass", "failed": [], "warnings": [], "next_moves": []}
    report["draws"] = len(rows)
    report["acceptance"] = _r(len(records) / run.attempts) if run.attempts else 0.0
    report["fire_rate"] = _r(_rate(rows, lambda r: r["fired"] is True))
    if slot == "P8":
        report["needs_data_rate"] = _r(_rate(rows, lambda r: r["fired"] == "needs_data"))
        report["hidden_fire_rate"] = _r(_rate(rows, lambda r: r["would_fire"] is True))
    report["outcome_rate"] = _r(_rate(rows, lambda r: r["depletion_year"] is not None))
    if slot == "P7":
        comp = next(c for c in defn.composites if c.cell == cell)
        report["partner"] = comp.partner
        partner = defs.get(comp.partner)
        n = run.leak_counts.get(partner.id, 0) if partner else 0
        report["partner_fire_rate"] = _r(n / len(rows)) if rows else None
    dial = [r["dial"] for r in rows]
    report["key_dial"] = {
        "expr": defn.key_dial.expr,
        **{q: _r(_p(dial, k)) for q, k in (("p10", 10), ("p50", 50), ("p90", 90))},
    }
    report["misses"] = _misses(run)
    partner_id = defs[report["partner"]].id if report.get("partner") in defs else None
    report["leaks"] = {
        k: _r(v / len(rows))
        for k, v in sorted(run.leak_counts.items(), key=lambda kv: -kv[1])
        if v / len(rows) >= LEAK_REPORT and k != partner_id
    }
    report["_summary"] = metrics.summarize(run.metric_rows)
    report["metrics"] = _metric_summary(run.metric_rows)
    if slot == "P1":
        report["alternatives"] = _alternatives(run)
        if helper:
            report["twin"] = _twin(run, draws, seeds)
    tg = targets(defn, cell, slot)
    failed, warn = _judge(run, report, tg)
    report.pop("_summary")
    report["status"] = "fail" if failed else "pass"
    report["failed"] = failed
    report["warnings"] = [_warning_text(w, run, report) for w in warn]
    report["next_moves"] = _moves(run, report, failed)
    return _fit({k: v for k, v in report.items() if v is not None})


def _fit(report: dict) -> dict:
    """Trim the report until its JSON is under MAX_CHARS: the metrics' p10 and p90 first,
    then leaks past the top four, shorter moves, fewer moves and warnings, then the metrics."""

    def size() -> int:
        return len(json.dumps(report))

    if size() >= MAX_CHARS and "metrics" in report:
        report["metrics"] = {
            k: {s: v for s, v in st.items() if s in ("rate", "p50")}
            for k, st in report["metrics"].items()
        }
    if size() >= MAX_CHARS and len(report.get("leaks") or {}) > 4:
        report["leaks"] = dict(list(report["leaks"].items())[:4])
    if size() >= MAX_CHARS:
        report["next_moves"] = [_short(m, 220) for m in report["next_moves"]]
    while size() >= MAX_CHARS and len(report["next_moves"]) > 1:
        report["next_moves"].pop()
    while size() >= MAX_CHARS and report["warnings"]:
        report["warnings"].pop()
    if size() >= MAX_CHARS:
        report.pop("metrics", None)
    return report
