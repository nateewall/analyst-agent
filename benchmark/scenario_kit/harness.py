"""Measure one candidate range spec against its scenario definition and judge it.

``measure(candidate, slot)`` draws records from the candidate (``sampler.sample``, ``draws``
per seed), runs the scenario's test on each through the Engine protocol (``rules.explain``),
and returns a short, JSON-safe report: the rates the slot is judged on, a breakdown of the
misses, isolation leaks (every other definition-driven scenario and every other light-checker
claim test), the side tests that ride along, the metrics summary, and for P1 the generic
alternatives and the healthy twin. Code decides: ``status`` is ``pass`` or ``fail``,
``failed`` names each failing check with its value and bound, and ``next_moves`` are concrete
edits written from the miss breakdown, the definition and the candidate's own helpers (which
helper feeds which expression comes from ``feeders``). ``MOVES`` maps each check to the
function that writes its move. See DESIGN.md, "Harness".
"""

from __future__ import annotations

import ast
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
from . import feeders, metrics, rules
from .definition import Definition, KeyDial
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
LEAK_REPORT = 0.10  # leaks and side tests at or above this rate are reported
RIDE_WARN = 0.70  # a side test this frequent becomes a label secondary (ride_alongs.yaml)
ALTERNATIVES_WARN = 0.90  # warn when a generic fix halves more than this share of P1 hits
TWIN_OUTCOME_MAX = 0.30  # the healthy twin may run short in at most this share of draws
TWIN_IN_BAND = 0.80  # share of twin draws whose key dial must land in the near-miss band or past
UNITS_SHARE, UNITS_TOL = 0.80, 0.05  # a helper is in the dial's units: within 5% in 80% of draws
NEXT_TO_LINE = 0.05  # a P2 dial within 5% of its line sits next to it (tools.P2_WIDTH)
SELECTOR_STEP = 4  # years to raise an outcome selector by when P2 is too clear
SPEND_CUT = 0.95  # the generic alternative: 5% less retirement spending
LATER_YEARS = 2  # the generic alternative: two more working years
MAX_CHARS = 2000  # the serialized report stays under this
MAX_MOVES = 5

# Side tests ride along instead of leaking: never failures, reported under "rides_along". The
# catalog's tax side tests (references/shortfall.md: "left to the checker's ride-along file,
# which adds any that fire in 70% or more of a spec's draws") and the light checker's
# RIDE_ALONG list (signatures.RIDE_ALONG; test_harness checks the two agree). A definition's
# ``targets.side_tests`` replaces the list.
TAX_SIDE_TESTS = ("tax_torpedo", "bracket_usage", "rmd_pressure", "niit")
SIDE_TESTS = TAX_SIDE_TESTS + ("irmaa_cross", "hsa_gap", "earnings_test")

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
_SELECTOR = "median_depletion_year()"
_SELECTOR_AGE = re.compile(
    r"median_depletion_year\(\)\s*(<=|<|>=|>)\s*birth_year\s*([+-])\s*(\d+(?:\.\d+)?)"
)
_GUARD = re.compile(r"#\s*guard\s+(_[A-Za-z0-9_]+(?:\s*,\s*_[A-Za-z0-9_]+)*)")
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


def _guards(path: Path | None) -> dict[str, list[str]]:
    """Constraint -> the helpers its trailing ``# guard <helper>[, <helper>]`` comment names
    (the cell templates' isolation guards), read from the candidate file (none for a dict)."""
    out: dict[str, list[str]] = {}
    try:
        text = path.read_text() if path is not None else ""
    except OSError:
        text = ""
    for line in text.splitlines():
        m = _GUARD.search(line)
        if not m or not line.lstrip().startswith("- "):
            continue
        try:
            item = yaml.safe_load(line[: m.start()].strip())
        except yaml.YAMLError:
            continue
        if isinstance(item, list) and len(item) == 1:
            out[str(item[0])] = [h.strip() for h in m.group(1).split(",")]
    return out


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
    mine = defn.targets.get(slot, {})
    out.update(mine if isinstance(mine, dict) else {})
    return out


def side_tests(defn: Definition) -> tuple[str, ...]:
    """The tests that ride along on this definition's specs: ``targets.side_tests`` when it
    sets them, else SIDE_TESTS."""
    mine = defn.side_tests()
    return tuple(mine) if mine is not None else SIDE_TESTS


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


# ---------------------------------------------------------------- feeders, safely


def _try(fn, *args, default=None, **kwargs):
    """A feeders call that never breaks a report: a candidate whose unconstrained draws fail
    gives ``default``."""
    try:
        return fn(*args, **kwargs)
    except Exception:  # noqa: BLE001 - moves fall back to the expression when this fails
        return default


def _drawn(params: dict, name: str) -> dict | None:
    """``{kind, lo, hi, integer}`` of a drawn helper or field (``feeders.drawn``), or of one
    fixed at a number (``lo == hi``); None for a computed one."""
    info = _try(feeders.drawn, params, True, default={}).get(name)
    if info is not None:
        return info
    leaf = (params.get("helpers") or {}).get(name, (params.get("fields") or {}).get(name))
    v = leaf.get("fixed") if isinstance(leaf, dict) else None
    if isinstance(v, int | float) and not isinstance(v, bool):
        return dict(kind="fixed", lo=float(v), hi=float(v), integer=float(v).is_integer())
    return None


def _in_units(params: dict, kd: KeyDial, helper: str) -> bool:
    """True when ``helper`` draws the key dial in its own units: within UNITS_TOL of the line's
    size of the dial's value in UNITS_SHARE of the candidate's unconstrained draws (LS's
    ``_sr`` is ``savings_rate()``; UB's ``_ret_age`` is an age, not ``bridge_years()``)."""
    hv = _try(feeders.helper_values, params, helper, default=[])
    dv = _try(feeders.series, params, kd.expr, default=[])
    pairs = [(h, d) for h, d in zip(hv, dv, strict=False) if h is not None and d is not None]
    if not pairs:
        return False
    tol = UNITS_TOL * max(abs(kd.line), kd.margin(), 1e-9)
    return sum(abs(h - d) <= tol for h, d in pairs) / len(pairs) >= UNITS_SHARE


def _key_helper(defn: Definition, cell: str, params: dict) -> dict | None:
    """The cell's key-dial helper: ``key_dial.helper`` for the cell when the candidate draws
    it (source ``definition``), else the candidate's top feeder of the key dial with |rho| at
    least ``feeders.KEY_RHO`` (source ``inferred``: no helper for the cell, or one the
    candidate computes, as ES's P2 computes ``_spend`` from ``_over``), else None."""
    named = defn.key_dial.helper_for(cell)
    if named and _drawn(params, named) is not None and named in (params.get("helpers") or {}):
        out = {"helper": named, "source": "definition"}
    else:
        top = _try(feeders.key_helper, params, defn.key_dial.expr)
        if top is None:
            return None
        out = {"helper": top["helper"], "source": "inferred", "rho": top["rho"]}
    info = _drawn(params, out["helper"])
    if info is not None:
        out["range"] = [_r(info["lo"], 6), _r(info["hi"], 6)]
    return out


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
    key: dict | None = None  # the key-dial helper: {helper, source, range, rho}
    guards: dict = field(default_factory=dict)  # constraint -> helpers its guard comment names
    attempts: int = 0
    records: int = 0
    failures: dict = field(default_factory=dict)
    rows: list = field(default_factory=list)  # one dict per projected draw
    errors: list = field(default_factory=list)  # draws the engine or the test fails on
    leak_counts: dict = field(default_factory=dict)
    metric_rows: list = field(default_factory=list)
    twin_causes: dict = field(default_factory=dict)  # code -> short twin draws with its cause

    @property
    def helper(self) -> str | None:
        return self.key["helper"] if self.key else None

    def constraints(self) -> list[str]:
        return [str(c) for c in self.params.get("constraints") or []]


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
    """The light checker's tests the harness runs on each draw: its claim tests that are not
    definition-driven (less median_shortfall, the outcome) and its ride-along tests."""
    from benchmark.mccheck_lite import signatures

    names = [t for t in signatures.CLAIM_TESTS if t != "median_shortfall" and t not in def_ids]
    return names + [t for t in signatures.RIDE_ALONG if t not in names]


def _checker_fires(values: dict, hidden: dict, names: list[str]) -> list[str]:
    """The light checker's tests (its own projection) that fire on a drawn record, as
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


# ---------------------------------------------------------------- healthy twin


def _twin_params(params: dict, defn: Definition, helper: str) -> tuple[dict, int]:
    """The candidate with ``helper`` drawn from the key dial's near-miss band, less the
    constraints that name the helper, the key dial, a screen function of a cause (ES's
    ``savings_need_ratio() >= 0.55``) or the screen's median_depletion_year() (cause
    constraints and outcome selectors). Returns the twin and how many were dropped."""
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
    causes = {n for e in defn.cause for n in _calls(e)}
    keep, dropped = [], 0
    for c in twin.get("constraints") or []:
        text = str(c)
        flat = text.replace(" ", "")
        if (
            re.search(rf"\b{re.escape(helper)}\b", text)
            or dial in flat
            or _SELECTOR in flat
            or _calls(text) & causes
        ):
            dropped += 1
        else:
            keep.append(c)
    twin["constraints"] = keep
    return twin, dropped


def _passes(params: dict, n: int = 200) -> tuple[int, dict, int]:
    """(draws that pass every constraint, failures per constraint, n) over ``n`` unconstrained
    draws (``feeders.draws``): a cheap look before ``sampler.sample`` spends its 4,000
    attempts per seed on a twin no draw can pass."""
    ok, fails = 0, {}
    for values, hvals, screen in feeders.draws(params, n):
        failed = sampler.check_constraints(params, values, hvals, screen)
        ok += not failed
        for c in failed:
            fails[c] = fails.get(c, 0) + 1
    return ok, fails, n


def _na(out: dict, reason: str) -> dict:
    return {**out, "status": "n/a", "reason": reason}


def _twin(run: _Run, draws: int, seeds) -> dict:
    """The healthy twin: valid only when the key helper is in the dial's units and puts the
    dial in the near-miss band (or past it on the healthy side) in TWIN_IN_BAND of the twin's
    draws; otherwise ``status`` is ``n/a`` with the reason, which never fails the candidate."""
    kd, helper = run.defn.key_dial, run.helper
    out = {"helper": helper, "band": list(kd.near_miss)}
    if not _in_units(run.params, kd, helper):
        return _na(out, f"{helper} does not draw {kd.expr} in its own units")
    partner = run.defn.options(run.cell).partner
    if partner:
        return _na(out, f"two-cause cell: {partner}'s cause is meant to hold too")
    twin, out["dropped"] = _twin_params(run.params, run.defn, helper)
    probe = _try(_passes, twin)
    if probe is not None and not probe[0]:
        out["acceptance"] = 0.0
        worst = max(probe[1].items(), key=lambda kv: kv[1], default=None)
        why = f': "{worst[0]}" rejects {_pct(worst[1] / probe[2])}' if worst else ""
        return _na(out, _short(f"no twin draw passes the constraints{why}", 160))
    try:
        records, attempts, fails = _draw(twin, draws, seeds)
    except Exception as e:  # noqa: BLE001 - reported, not raised
        return _na(out, _short(f"{type(e).__name__}: {e}", 120))
    out["acceptance"] = _r(len(records) / attempts) if attempts else 0.0
    if not records:
        worst = max(fails.items(), key=lambda kv: kv[1], default=None)
        why = f': "{worst[0]}" rejects {_pct(worst[1] / attempts)}' if worst and attempts else ""
        return _na(out, _short(f"no twin draw passes the constraints{why}", 160))
    others = [d for d in run.defs.values() if d.code != run.defn.code and d.cause]
    lo, hi = kd.near_miss
    short = n = inside = 0
    causes: dict = {}
    for values, hidden in records:
        rec = _filled(values, hidden)
        try:
            base = run.engine.evaluate(rec)
        except CannotRepresent:
            continue
        n += 1
        v = _value(kd.expr, rec)
        inside += v is not None and (v >= lo - 1e-9 if kd.bad_side == "below" else v <= hi + 1e-9)
        if base.depletion_year is None:
            continue
        short += 1
        for d in others:  # which other scenario's causes hold where the twin runs short
            if all(_holds(c, rec) for c in d.cause):
                causes[d.code] = causes.get(d.code, 0) + 1
    if not n:
        return _na(out, "the engine cannot project any twin draw")
    out["in_band"] = _r(inside / n)
    if inside / n < TWIN_IN_BAND:
        edge = f"{lo:g} or more" if kd.bad_side == "below" else f"{hi:g} or less"
        return _na(out, f"{helper} does not set {kd.expr} alone: only {_pct(inside / n)} at {edge}")
    out["outcome_rate"] = _r(short / n)
    out["status"] = "fail" if short / n > TWIN_OUTCOME_MAX else "ok"
    run.twin_causes = causes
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


# ---------------------------------------------------------------- helper ranges for moves


def _flat(text: str) -> str:
    return str(text).replace(" ", "")


def _num(x: float, step: float) -> str:
    """A helper bound for a sentence: whole numbers from 1,000 up with commas, else as many
    decimals as the helper's step."""
    if abs(x) >= 1000:
        return f"{x:,.0f}"
    nd = max(0, -math.floor(math.log10(step))) if step < 1 else 0
    return f"{x:.{nd}f}".rstrip("0").rstrip(".") if nd else f"{x:.0f}"


def _span(lo: float, hi: float, step: float) -> str:
    return _num(lo, step) if lo == hi else f"{_num(lo, step)}-{_num(hi, step)}"


def _const(node) -> float | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        v = _const(node.operand)
        return None if v is None else -v
    return None


_OPS = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}
_FLIP = {"<": ">", "<=": ">=", ">": "<", ">=": "<="}


def _threshold(constraint: str, expr: str) -> tuple[str, float] | None:
    """``(op, number)`` when the constraint compares ``expr`` with a number
    (``balance_ratio() <= 0.45``, or ``0.45 >= balance_ratio()``), else None."""
    try:
        node = ast.parse(constraint, mode="eval").body
    except SyntaxError:
        return None
    if not isinstance(node, ast.Compare) or len(node.ops) != 1:
        return None
    op = _OPS.get(type(node.ops[0]))
    left, right = node.left, node.comparators[0]
    if op is None:
        return None
    if _flat(ast.unparse(left)) == _flat(expr) and _const(right) is not None:
        return op, _const(right)
    if _flat(ast.unparse(right)) == _flat(expr) and _const(left) is not None:
        return _FLIP[op], _const(left)
    return None


def _numeric(constraint: str) -> str:
    """The number behind a constraint, for feeders: ``a - b`` for a comparison ``a op b`` (the
    first comparison of an ``and``/``or``), else the constraint itself. A constraint that
    rejects every draw is constant as a boolean but not as this difference."""
    try:
        node = ast.parse(constraint, mode="eval").body
    except SyntaxError:
        return constraint
    while isinstance(node, ast.BoolOp):
        node = node.values[0]
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        return f"({ast.unparse(node.left)}) - ({ast.unparse(node.comparators[0])})"
    return constraint


def _dial_values(run: _Run, kd: KeyDial, rows=None) -> list[float]:
    """The dial's values over ``rows`` (accepted draws), else over the candidate's
    unconstrained draws."""
    if rows:
        vals = [r["dial"] for r in rows if r.get("dial") is not None]
        if vals and kd.expr == run.defn.key_dial.expr:
            return vals
        vals = [_value(kd.expr, r["rec"]) for r in rows]
        vals = [v for v in vals if v is not None]
        if vals:
            return vals
    return [v for v in _try(feeders.series, run.params, kd.expr, default=[]) if v is not None]


def _edge(run: _Run, kd: KeyDial, toward: str, slot: str | None = None) -> tuple[float, bool]:
    """``(edge, exclusive)``: where the dial must sit. ``toward="bad"``: past the line by the
    definition's margin (on P2 just past the line), and within the candidate's own
    constraints on the dial (``balance_ratio() <= 0.45``); ``"healthy"``: at ``healthy`` or
    further. ``exclusive``: the edge itself is not allowed."""
    if toward == "healthy":
        return kd.healthy, False
    below = kd.bad_side == "below"
    margin = 0.0 if slot == "P2" else kd.margin()
    if margin:
        edge, excl = (kd.line - margin if below else kd.line + margin), False
    else:
        edge, excl = kd.line, not kd.line_is_bad
    if kd is run.defn.key_dial:
        for c in run.constraints():
            t = _threshold(c, kd.expr)
            if t is None:
                continue
            op, v = t
            if below and op in ("<", "<=") and (v < edge or (v == edge and op == "<")):
                edge, excl = v, op == "<"
            elif not below and op in (">", ">=") and (v > edge or (v == edge and op == ">")):
                edge, excl = v, op == ">"
    return edge, excl


def _snap(x: float, step: float, how) -> float:
    return feeders.snap(how(round(x / step, 9)) * step, step)


def _helper_range(
    run: _Run, kd: KeyDial, helper: str, toward: str, rows=None, slot=None, shift=None
) -> tuple[str, tuple[float, float]] | None:
    """``("set h to A-B (now C-D)", (A, B))``: the helper's range moved so ``kd``'s dial lands
    past ``_edge`` (toward ``bad`` or ``healthy``), keeping its width. A helper in the dial's
    units is placed at the edge directly; any other is shifted along ``feeders.fit``.
    ``shift`` (dial units) overrides the edge. Rounded to the helper's step (whole numbers
    for an integer helper), and moved by at least one step. None when the helper is not drawn
    or does not move the dial."""
    info = _drawn(run.params, helper)
    if info is None:
        return None
    lo, hi, integer = info["lo"], info["hi"], info["integer"]
    step = feeders.resolution(lo, hi, integer)
    width = _snap(hi - lo, step, round)
    below = kd.bad_side == "below"
    up = (toward == "healthy") == below  # the direction the dial must move
    if shift is None and _in_units(run.params, kd, helper):
        edge, excl = _edge(run, kd, toward, slot)
        if up:
            nlo = _snap(edge, step, math.ceil)
            nlo += step if excl and nlo <= edge else 0
            nlo, nhi = nlo, nlo + width
        else:
            nhi = _snap(edge, step, math.floor)
            nhi -= step if excl and nhi >= edge else 0
            nlo, nhi = nhi - width, nhi
    else:
        line = _try(feeders.fit, run.params, helper, kd.expr)
        if line is None:
            return None
        if shift is None:
            vals = _dial_values(run, kd, rows)
            if not vals:
                return None
            edge, _excl = _edge(run, kd, toward, slot)
            far = _p(vals, 5 if up else 95)  # the end of the dial's range that must move
            shift = edge - far
        dial_step = max(abs(kd.margin()), feeders.resolution(kd.line, kd.healthy, False))
        if shift == 0 or (shift > 0) != up:
            shift = dial_step if up else -dial_step
        moved = shift / line[1]
        k = max(1, math.ceil(round(abs(moved) / step, 9)))
        delta = math.copysign(k * step, moved)
        nlo, nhi = lo + delta, hi + delta
    if lo >= 0 > nlo:  # a non-negative helper stays non-negative
        nlo, nhi = 0.0, max(width, step)
    nlo, nhi = feeders.snap(nlo, step), feeders.snap(nhi, step)
    if integer:
        nlo, nhi = int(round(nlo)), int(round(nhi))
    if (nlo, nhi) == (lo, hi):
        return None
    return f"set {helper} to {_span(nlo, nhi, step)} (now {_span(lo, hi, step)})", (nlo, nhi)


def _dial_amount(kd: KeyDial, vals: list, toward: str, run: _Run, slot=None) -> str:
    """'lower <expr> by about X (p50 now Y)': the dial-only move, at least one step."""
    below = kd.bad_side == "below"
    up = (toward == "healthy") == below
    verb = "raise" if up else "lower"
    if not vals:
        return f"{verb} {kd.expr} past {kd.line:g}"
    edge, excl = _edge(run, kd, toward, slot)
    far = _p(vals, 5 if up else 95)
    whole = all(float(v).is_integer() for v in vals) and float(kd.line).is_integer()
    step = feeders.resolution(min(vals + [kd.line]), max(vals + [kd.line]), whole)
    by = abs(edge - far) + (step if excl else 0) if (edge > far) == up else step
    by = feeders.snap(max(1, math.ceil(round(by / step, 9))) * step, step)
    return f"{verb} {kd.expr} by about {_g(by)} (p50 now {_g(_p(vals, 50))})"


def _feeder_for(run: _Run, other: Definition) -> str | None:
    """The candidate helper that feeds ``other``'s key dial: its ``key_dial.helper`` for this
    cell when the candidate has it, else the top feeder with |rho| >= feeders.KEY_RHO."""
    named = other.key_dial.helper_for(run.cell)
    if named and named in (run.params.get("helpers") or {}):
        return named
    top = _try(feeders.key_helper, run.params, other.key_dial.expr)
    return top["helper"] if top else None


def _hold_healthy(run: _Run, other: Definition, rows=None) -> str | None:
    """'set h to A-B (now C-D), <CODE>'s healthy side (<expr> >= healthy)' or None."""
    kd = other.key_dial
    helper = _feeder_for(run, other)
    if helper is None or helper == run.helper:  # never move the key dial off its own side
        return None
    moved = _helper_range(run, kd, helper, "healthy", rows)
    if not moved:
        return None
    sign = ">=" if kd.bad_side == "below" else "<="
    return f"{moved[0]}, {other.code}'s healthy side ({kd.expr} {sign} {kd.healthy:g})"


def _selector(constraints: list[str]) -> tuple[str, str, float] | None:
    """The outcome selector to raise: ``(constraint, op, age)``, preferring one that makes the
    household run out by an age (``<=``)."""
    found = []
    for c in constraints:
        m = _SELECTOR_AGE.search(c)
        if m:
            age = float(m.group(3)) * (1 if m.group(2) == "+" else -1)
            found.append((c, m.group(1), age))
    found.sort(key=lambda x: x[1] not in ("<=", "<"))
    return found[0] if found else None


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

    def head(self) -> str:
        c = self.check
        if "min" in c:
            return f"{c['check']} {_g(c['value'])} < {_g(c['min'])}"
        return f"{c['check']} {_g(c['value'])} > {_g(c['max'])}"


def _to_bad(ctx: _Ctx, rows=None, shift=None) -> str:
    """The key dial moved to its bad side: on the helper's range when the helper is known
    ('set _sr to 0.04-0.10 (now 0.17-0.23)'), else on the dial ('lower savings_rate() by
    about 0.05')."""
    run, kd = ctx.run, ctx.defn.key_dial
    if run.helper:
        moved = _helper_range(run, kd, run.helper, "bad", rows, run.slot, shift)
        if moved:
            return f"{moved[0]}, so {kd.expr} sits {ctx.side()}"
    vals = _dial_values(run, kd, rows)
    if shift is not None and vals:
        verb = "lower" if shift < 0 else "raise"
        return f"{verb} {kd.expr} by about {_g(abs(shift))} (p50 now {_g(_p(vals, 50))})"
    return f"move {kd.expr} further {ctx.side()}: " + _dial_amount(kd, vals, "bad", run, run.slot)


def _move_fire_low(ctx: _Ctx) -> str:
    m = ctx.report.get("misses") or {}
    head = ctx.head()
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
        return f"{head}: {_to_bad(ctx, ctx.misses())}"
    share, step = reasons[0]
    lead = f"{head}; {_pct(share)} of misses"
    kd = ctx.defn.key_dial
    if step == "gate":
        need = "retirement_year >= 2026" if ctx.defn.gate == "working" else "retirement_year < 2026"
        return f"{lead} fail the {ctx.defn.gate} gate: hold {need}"
    if step.startswith("cause"):
        expr = ctx.defn.cause[int(step[5:])]
        rows = [r for r in ctx.misses() if r["causes"][int(step[5:])] is False]
        if _flat(kd.expr) in _flat(expr):
            return f"{lead} have {expr} false: {_to_bad(ctx, rows)}"
        return f'{lead} have {expr} false: add the constraint "{expr}" or move the dial behind it'
    if step == "outcome":
        rows = [r for r in ctx.misses() if r["outcome"] is False]
        here, hits = _p([r["dial"] for r in rows], 50), _p([r["dial"] for r in ctx.hits()], 50)
        shift = hits - here if here is not None and hits is not None and hits != here else None
        if shift is None:
            m_ = kd.margin() or None
            shift = None if m_ is None else (-m_ if kd.bad_side == "below" else m_)
        return (
            f"{lead} last to planning_year: {_to_bad(ctx, rows, shift)}; or add the constraint "
            f"median_depletion_year() <= birth_year + {_selector_early(ctx)}"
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
        f"move {ctx.dial()} back toward {kd.line:g}"
    )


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


def _move_fire_high(ctx: _Ctx) -> str:
    run, kd = ctx.run, ctx.defn.key_dial
    head = ctx.head()
    here = _p([r["dial"] for r in ctx.hits()], 50)
    if run.slot == "P3":
        bad = _rate([r for r in run.rows if r["dial"] is not None], lambda r: kd.is_bad(r["dial"]))
        where = f"{_pct(bad or 0)} of draws sit {ctx.side()}; hits p50 {_g(here)}"
        if run.helper and _in_units(run.params, kd, run.helper):
            info = _drawn(run.params, run.helper)
            now = f" (now {_g(info['lo'])}-{_g(info['hi'])})" if info else ""
            return (
                f"{head}: the near miss must not fire ({where}); set {run.helper} to the "
                f"near-miss band {ctx.band()}{now}"
            )
        return (
            f"{head}: the near miss must not fire ({where}); draw {ctx.dial()} from the "
            f"near-miss band {ctx.band()}"
        )
    if run.slot != "P2":
        return f"{head}: move {ctx.dial()} back toward {kd.line:g}, so fewer draws sit past it"
    sel = _selector(run.constraints())
    near = here is not None and abs(here - kd.line) <= NEXT_TO_LINE * abs(kd.line) + 1e-9
    if sel and near:
        c, _op, age = sel
        new = f"birth_year + {age + SELECTOR_STEP:g}"
        return (
            f"{head} with {kd.expr} already next to {kd.line:g} (hits p50 {_g(here)}): the "
            f'outcome selector "{c}" forces the shortfall; raise its age by {SELECTOR_STEP} '
            f"years (to {new}) or delete it"
        )
    by = abs(here - kd.line) / 2 if here is not None else None
    if run.helper and by:
        info = _drawn(run.params, run.helper)
        if info and _in_units(run.params, kd, run.helper):
            step = feeders.resolution(info["lo"], info["hi"], info["integer"])
            d = max(step, _snap(by, step, math.ceil))
            lo, hi = info["lo"], info["hi"]
            lo, hi = (lo + d, hi) if kd.bad_side == "below" else (lo, hi - d)
            if lo < hi:
                return (
                    f"{head}: P2 must be borderline; set {run.helper} to {_span(lo, hi, step)} "
                    f"(now {_span(info['lo'], info['hi'], step)}), closer to {kd.line:g}"
                )
    amount = "" if by is None else f" by about {_g(by)} (hits p50 {_g(here)})"
    return (
        f"{head}: P2 must be borderline; move {ctx.dial()} back toward {kd.line:g}{amount}, "
        "or widen its range across the line so more draws miss"
    )


def _move_fire(ctx: _Ctx) -> str:
    return _move_fire_low(ctx) if "min" in ctx.check else _move_fire_high(ctx)


def _move_hidden_fire(ctx: _Ctx) -> str:
    cell, code = ctx.run.cell, ctx.defn.code
    return (
        f"{ctx.head()}: P8 is built by build from {cell}_P1.yaml with its P8 field hidden; "
        f"measure {code}/{cell}_P1.yaml as P1 and repair it there, then build {code}"
    )


def _move_outcome(ctx: _Ctx) -> str:
    return (
        f"{ctx.head()}: the near miss must last; add the constraint median_depletion_year() > "
        f"planning_year, or move {ctx.dial()} further from {ctx.defn.key_dial.line:g} on the "
        "healthy side"
    )


def _move_needs_data(ctx: _Ctx) -> str:
    run, defn = ctx.run, ctx.defn
    field_ = defn.p8_field(run.cell)
    head, cell = ctx.head(), run.cell
    if field_ not in rules.fields_read(defn, run.engine):
        return (
            f"{head}: the hidden field {field_} does not decide the claim: the cause must read "
            f"{field_} (slots.P8 or cell_options.p8); report to the owner"
        )
    if (run.params.get("fields") or {}).get(field_) != {"missing": True}:
        return (
            f"{head}: this is not a built P8; build {defn.code} makes {defn.code}-8-{cell} from "
            f"{cell}_P1.yaml by hiding {field_}: measure {cell}_P1.yaml as P1 instead"
        )
    return (
        f"{head}: the hidden field {field_} does not decide the claim in every draw: the "
        f"cause must read {field_}; report to the owner"
    )


def _move_partner(ctx: _Ctx) -> str:
    run = ctx.run
    partner = run.defs[ctx.report["partner"]]
    kd = partner.key_dial
    helper = _feeder_for(run, partner)
    moved = helper and _helper_range(run, kd, helper, "bad")
    how = (
        moved[0]
        if moved
        else f"move {kd.expr} further {kd.bad_side} {kd.line:g} as in its P1 for this cell"
    )
    return f"{ctx.head()}: the composite needs {partner.code} too; {how}"


def _move_leak(ctx: _Ctx) -> str:
    leak = ctx.check["check"].split(":", 1)[1]
    head = f"{leak} fires {_pct(ctx.check['value'])} (max {_pct(ctx.check['max'])})"
    other = next((d for d in ctx.run.defs.values() if d.id == leak), None)
    if other is None:
        hint = CHECKER_QUIET.get(leak, "hold it on its quiet side with a constraint")
        return f"{head}: {hint} (or list it as a cell secondary)"
    have = {_flat(c) for c in ctx.run.constraints()}
    missing = [c for c in other.isolation if _flat(c) not in have]
    add = (
        f"add {other.code}'s isolation as constraints: " + "; ".join(f'"{c}"' for c in missing)
        if missing
        else None
    )
    move = _hold_healthy(ctx.run, other, ctx.run.rows)
    options = [o for o in (move, add) if o]
    if not options:
        kd = other.key_dial
        return f"{head}: hold {kd.expr} at {kd.healthy:g} or better with a constraint"
    return f"{head}: " + "; or ".join(options)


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
        move = _hold_healthy(ctx.run, named[0], ctx.run.rows)
        first = f"{move}; or add the constraints {iso}" if move else f"add the constraints {iso}"
        return f"{head}: {who}'s cause holds there too; {first}"
    return (
        f"{head}: something besides {ctx.defn.key_dial.expr} drives the shortfall (the twin "
        "has no outcome selector); hold the other dials further on their healthy side"
    )


def _classify(run: _Run, c: str) -> tuple[str, Definition | None]:
    """What a constraint is: ``selector`` (an outcome selector on median_depletion_year()),
    ``guard`` (a template guard of the key helper), ``cause`` (on this definition's own
    causes or key dial), ``partner`` or ``isolation`` (on another definition's causes, key
    dial or isolation; ``partner`` when that definition is this cell's partner) or
    ``household``."""
    flat = _flat(c)
    if _SELECTOR in flat:
        return "selector", None
    if run.helper and run.helper in run.guards.get(c, ()):
        return "guard", None
    calls = _calls(c)

    def on(d: Definition, exprs: list[str]) -> bool:
        return _flat(d.key_dial.expr) in flat or bool(calls & {n for e in exprs for n in _calls(e)})

    if on(run.defn, [run.defn.key_dial.expr, *run.defn.cause]):
        return "cause", None
    partners = {run.defn.options(run.cell).partner}
    if run.slot == "P7":
        partners |= {comp.partner for comp in run.defn.composites if comp.cell == run.cell}
    for d in run.defs.values():
        if d.code != run.defn.code and on(d, [d.key_dial.expr, *d.isolation]):
            return ("partner" if d.code in partners else "isolation"), d
    return "household", None


def _calls(expr: str) -> set[str]:
    """The screen functions an expression calls."""
    return set(re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(", expr)) & set(sampler.SCREEN_NAMES)


def _feeds(run: _Run, c: str) -> tuple[str, dict] | None:
    """The helper (or drawn field) that feeds a constraint most, with its range."""
    ranked = _try(feeders.feeders, run.params, _numeric(c), fields=True, default=[])
    if not ranked or ranked[0]["rho"] == 0:
        return None
    top = ranked[0]
    info = _drawn(run.params, top["helper"])
    return (top["helper"], info) if info else None


def _passing(run: _Run, name: str, info: dict, c: str) -> str:
    """'it passes at A-B' from the unconstrained draws that pass ``c``, or ''."""
    band = _try(feeders.passing_band, run.params, name, c)
    if band is None:
        return ""
    step = feeders.resolution(info["lo"], info["hi"], info["integer"])
    lo, hi = _snap(band[0], step, math.floor), _snap(band[1], step, math.ceil)
    return _span(max(lo, info["lo"]), min(hi, info["hi"]), step)


def _bad_share(run: _Run) -> float | None:
    kd = run.defn.key_dial
    vals = _dial_values(run, kd)
    return sum(kd.is_bad(v) for v in vals) / len(vals) if vals else None


def _move_acceptance(ctx: _Ctx) -> str:
    """Which constraint rejects most draws, what it is, which helper feeds it and the edit."""
    run, kd = ctx.run, ctx.defn.key_dial
    worst = sorted(run.failures.items(), key=lambda kv: -kv[1])
    if not worst:
        return f"{ctx.head()}: no constraint rejects draws; check the sampler's attempts"
    c, k = worst[0]
    kind, other = _classify(run, c)
    head = f'{ctx.head()}: "{c}" rejects {_pct(k / run.attempts)}'
    bad = _bad_share(run)
    healthy_dial = bad is not None and bad < 0.5
    p50 = _p(_dial_values(run, kd), 50)
    sits = f"{kd.expr} sits on the healthy side (p50 {_g(p50)}; bad {ctx.side()})"
    if kind == "guard":
        return f"{head}: it guards {run.helper}, the key dial helper you moved: delete it"
    if kind in ("selector", "cause") and (healthy_dial or kind == "cause"):
        what = "outcome selector" if kind == "selector" else f"{ctx.defn.code} cause"
        if healthy_dial:
            return f"{head} ({what}) because {sits}: first {_to_bad(ctx)}"
        fed = _feeds(run, c)
        if fed:
            name, info = fed
            step = feeders.resolution(info["lo"], info["hi"], info["integer"])
            passes = _passing(run, name, info, c)
            where = f"; it passes at {passes}: draw {name} from {passes}" if passes else ""
            now = _span(info["lo"], info["hi"], step)
            return f"{head} ({what}): {name} feeds it and draws {now}{where}"
        return f"{head} ({what}): {_to_bad(ctx)}"
    if kind == "selector":
        return f"{head} (outcome selector): {_selector_move(run, c)}"
    if kind in ("isolation", "partner"):
        toward = "healthy" if kind == "isolation" else "bad"
        okd = other.key_dial
        helper = _feeder_for(run, other)
        if helper is None:
            fed = _feeds(run, c)
            helper = fed[0] if fed else None
        moved = helper and _helper_range(run, okd, helper, toward)
        label = f"{other.code} isolation" if kind == "isolation" else f"{other.code} cause"
        side = "its healthy side" if kind == "isolation" else "its bad side"
        if moved:
            return f"{head} ({label}): {moved[0]}, {side}"
        verb = "raise" if (toward == "healthy") == (okd.bad_side == "below") else "lower"
        return f"{head} ({label}): {verb} {okd.expr} toward {side} with the helper that feeds it"
    fed = _feeds(run, c)
    if fed is None:
        return f"{head} (household constraint): delete it if you added it"
    name, info = fed
    step = feeders.resolution(info["lo"], info["hi"], info["integer"])
    passes = _passing(run, name, info, c)
    now = _span(info["lo"], info["hi"], step)
    if passes:
        return (
            f"{head} (household constraint): {name} draws {now} and passes it at {passes}: "
            f"draw {name} from {passes}, or delete the constraint"
        )
    return f"{head} (household constraint): {name} draws {now} and never passes it: delete it"


def _selector_move(run: _Run, c: str) -> str:
    """A selector that rejects most draws while the key dial is already bad: move its age to
    where the bad-dial draws run out; when they never run out, move the dial further by the
    margin (P1), or on P2, whose dial must stay next to the line, raise the selector by
    SELECTOR_STEP years or delete it."""
    kd = run.defn.key_dial
    m = _SELECTOR_AGE.search(c)
    ages = _try(feeders.series, run.params, "median_depletion_year() - birth_year", default=[])
    dial = _try(feeders.series, run.params, kd.expr, default=[])
    pairs = zip(ages, dial, strict=False)  # either is [] when its expression fails
    bad = [a for a, d in pairs if a is not None and d is not None and kd.is_bad(d)]
    last = _try(feeders.series, run.params, "planning_year - birth_year + 1", default=[])
    lasts = _p(last, 50)
    age = _p(bad, 50)
    if m is None or age is None or (lasts is not None and age >= lasts):
        if run.slot == "P2" and m is not None:
            n = float(m.group(3))
            return (
                f"the draws with {kd.expr} {_ctx_side(kd)} last: raise its age by "
                f"{SELECTOR_STEP} years (to birth_year + {n + SELECTOR_STEP:g}) or delete it"
            )
        ctx = _Ctx(run, {}, {"check": "acceptance", "value": 0, "min": 0})
        step = kd.margin() or 1.0
        shift = -step if kd.bad_side == "below" else step
        return f"the draws with {kd.expr} {_ctx_side(kd)} last: {_to_bad(ctx, shift=shift)}"
    op, n = m.group(1), float(m.group(3))
    new = math.ceil(age) if op in ("<=", "<") else math.floor(age)
    verb = "raise" if new > n else "lower"
    return (
        f"draws with {kd.expr} {_ctx_side(kd)} run out at p50 age {_g(age)}: {verb} its age from "
        f"{n:g} to {new:g}, or delete it"
    )


def _ctx_side(kd: KeyDial) -> str:
    return f"{kd.bad_side} {kd.line:g}"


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
    "hidden_fire_rate": _move_hidden_fire,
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
        try:
            move = fn(_Ctx(run, report, check))
        except Exception as e:  # noqa: BLE001 - a move that cannot be written names the check
            move = f"{check['check']} failed; no move could be written ({type(e).__name__})"
        if move and move not in out:
            out.append(move)
    return out[:MAX_MOVES]


# ---------------------------------------------------------------- checks


def _bound(failed: list, name: str, value, lo=None, hi=None) -> None:
    """Append ``{check, value, min or max}`` when ``value`` is outside the bound given. No
    bound, or no value (nothing was measured), records nothing."""
    if value is None:
        return
    if lo is not None and value < lo:
        failed.append(dict(check=name, value=_r(value), min=lo))
    elif hi is not None and value > hi:
        failed.append(dict(check=name, value=_r(value), max=hi))


def _judge(run: _Run, report: dict, tg: dict, rates: dict) -> tuple[list, list]:
    """(failed checks, warning checks), each ``{check, value, min or max}``. With no projected
    draw only ``errors`` and ``acceptance`` are judged: rates over no draws are not checks."""
    failed: list = []
    warn: list = []
    slot = run.slot
    if run.errors:
        failed.append(dict(check="errors", value=len(run.errors), max=0))
    _bound(failed, "acceptance", report["acceptance"], lo=tg["acceptance_min"])
    if tg["acceptance_min"] <= report["acceptance"] < ACCEPTANCE_WARN:
        warn.append(dict(check="acceptance", value=report["acceptance"], min=ACCEPTANCE_WARN))
    if not run.rows:
        return failed, warn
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
    side = set(side_tests(run.defn))
    for leak, rate in rates.items():  # every rate, so a leak_max under LEAK_REPORT still holds
        if leak in side:
            if rate >= RIDE_WARN and leak not in allowed:
                warn.append(dict(check=f"ride:{leak}", value=rate, max=RIDE_WARN))
        elif leak not in allowed and rate >= tg["leak_max"]:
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
    if twin is not None and twin.get("status") == "fail":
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
    if w["check"].startswith("ride:"):
        test = w["check"].split(":", 1)[1]
        return (
            f"{test} rides along in {_pct(w['value'])} of draws: build adds it as a secondary "
            "via ride_alongs.yaml; confirm with check"
        )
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
    guards = _guards(path)
    key = json.dumps(
        [params, guards, slot, code, cell, draws, seeds, engine.name, engine.version]
        + [d.model_dump(mode="json") for d in defs.values()],
        default=repr,
    )
    if key in _REPORTS:
        _REPORTS.move_to_end(key)
        return copy.deepcopy(_REPORTS[key])
    report = _measure(params, name, defn, defs, cell, slot, draws, seeds, engine, guards)
    _REPORTS[key] = copy.deepcopy(report)
    while len(_REPORTS) > _CACHE_SIZE:
        _REPORTS.popitem(last=False)
    return report


def _measure(params, name, defn, defs, cell, slot, draws, seeds, engine, guards) -> dict:
    run = _Run(defn, defs, cell, slot, engine, params, guards=guards)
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
    run.records = len(records)
    run.key = _key_helper(defn, cell, params)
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
    partner_id = None
    if slot == "P7":
        comp = next(c for c in defn.composites if c.cell == cell)
        report["partner"] = comp.partner
        partner = defs.get(comp.partner)
        partner_id = partner.id if partner else None
        n = run.leak_counts.get(partner_id, 0) if partner else 0
        report["partner_fire_rate"] = _r(n / len(rows)) if rows else None
    dial = [r["dial"] for r in rows]
    report["key_dial"] = (
        {
            "expr": defn.key_dial.expr,
            **{q: _r(_p(dial, k)) for q, k in (("p10", 10), ("p50", 50), ("p90", 90))},
        }
        if rows
        else None
    )
    report["key_helper"] = run.key
    report["misses"] = _misses(run)
    tg = targets(defn, cell, slot)
    rates = {
        k: _r(v / len(rows))
        for k, v in sorted(run.leak_counts.items(), key=lambda kv: -kv[1])
        if rows and k != partner_id
    }
    side = set(side_tests(defn))
    shown = min(LEAK_REPORT, tg["leak_max"])
    report["leaks"] = (
        {k: v for k, v in rates.items() if k not in side and v >= shown} if rows else None
    )
    rides = {k: v for k, v in rates.items() if k in side and v >= LEAK_REPORT}
    report["rides_along"] = rides or None
    report["_summary"] = metrics.summarize(run.metric_rows)
    report["metrics"] = _metric_summary(run.metric_rows) if rows else None
    if slot == "P1" and rows:
        report["alternatives"] = _alternatives(run)
        if run.helper:
            report["twin"] = _twin(run, draws, seeds)
    failed, warn = _judge(run, report, tg, rates)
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
    for key in ("leaks", "rides_along"):
        if size() >= MAX_CHARS and len(report.get(key) or {}) > 4:
            report[key] = dict(list(report[key].items())[:4])
    if size() >= MAX_CHARS:
        report["next_moves"] = [_short(m, 220) for m in report["next_moves"]]
    while size() >= MAX_CHARS and len(report["next_moves"]) > 1:
        report["next_moves"].pop()
    while size() >= MAX_CHARS and report["warnings"]:
        report["warnings"].pop()
    if size() >= MAX_CHARS:
        report.pop("metrics", None)
    return report
