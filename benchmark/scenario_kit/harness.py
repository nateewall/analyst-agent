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
from functools import cache
from pathlib import Path

import numpy as np
import yaml

from benchmark.mccheck_lite import sampler

from . import cells, feeders, metrics, rules
from . import definition as scenario_definition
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

# Light-checker claim tests that are not definition-driven: the catalog's ways to keep each
# quiet (references/claims.md, the cell templates and the tests' own first steps), in order.
# Each is one edit, written as the agent makes it: ``fix <field> at <v>``, ``draw <field> from
# <a>-<b>`` or ``add the constraint <expr>``. A leak's move skips an edit the candidate already
# holds and names the next; with none left it routes to a stop (a label entry is the owner's).
# ``magi_2026() <= {magi}`` takes 133000 single, 222000 married.
CHECKER_QUIET: dict[str, tuple[str, ...]] = {
    "income_valley": ("add the constraint valley_years() <= 2",),
    "catch_up_gap": (
        "add the constraint contributions_taxable < catch_up_room()",
        "fix contributions_taxable at 0",
    ),
    "bracket_usage": ("fix balance_roth at 0",),
    "capacity_room": (
        "add the constraint contributions_taxable < base_room()",
        "fix contributions_taxable at 0",
    ),
    "capacity_overflow": (
        "fix contributions_taxable at 0",
        "add the constraint contribution_pre + contribution_roth < household_deferral_limit(2026)"
        " - 500",
    ),
    "shortfall_risk": (),  # the Monte Carlo side of a shortfall: drivers list it (a label entry)
    "rmd_pressure": ("add the constraint projected_pre(birth_year + 65) <= 1300000",),
    "roth_phaseout": ("add the constraint magi_2026() <= {magi}",),
    "inherited_10yr": ("fix inherited_ira_balance at 0",),
    "early_access": ("add the constraint retirement_age() >= 59",),
    "income_floor_gap": (
        "fix annuity_ok at false",
        "draw target_asset_mix from 5-6",
        "add the constraint guaranteed_coverage() >= 0.5",
    ),
    "ss_bridge": ("add the constraint ss_age >= 66",),
}
MAGI_CAP = {"single": 133000, "married": 222000}  # the Roth phase-out avoid rule
NARROW_SLICE = 0.20  # a passing slice under this share of a range: delete the constraint first
P2_AIM = 0.60  # P2's fire band is 0.30-0.90: moves and derive aim at its middle
MIN_HITS = 5  # fewer hits than this give no usable hit distribution
REACH_DRAWS = 200  # unconstrained draws per probe when checking that a key dial can go bad
REACH_RHO = 0.05  # reach probes the helpers that vary with the dial at least this much
RECORD_SCHEMA = scenario_definition.SKILL_DIR / "schema" / "output_schema.yaml"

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


def label_lists(defn: Definition, cell: str, slot: str, defs: dict) -> set[str]:
    """The ids this slot's own label lists as present (``allowed_leaks`` without what only
    P1's label lists): build's P3 label does not carry P1's secondaries, so a P3 leak that
    ``allowed_leaks`` allows through P1 is on neither list of the P3 label, and the light
    checker notes it as unexpected."""
    here = defn.label_secondary(cell, slot)
    present = {s["id"] for s in here if s.get("expected") != "absent"}
    p1_only = {s["id"] for s in defn.label_secondary(cell, "P1")} - present
    return allowed_leaks(defn, cell, slot, defs) - p1_only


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
    return records, attempts, count_once(params, failures)


def count_once(params: dict, failures: dict) -> dict:
    """``sampler.sample``'s failure counts with each constraint text counted once per attempt:
    a constraint written twice (a cause that repeats a template guard, EC's ``bridge_years()
    <= 1``) fails twice on the same draw, which would give a share over 1."""
    listed = [str(c) for c in params.get("constraints") or []]
    return {c: k // max(1, listed.count(str(c))) for c, k in failures.items()}


# ---------------------------------------------------------------- feeders, safely


def _try(fn, *args, default=None, **kwargs):
    """A feeders call that never breaks a report: a candidate whose unconstrained draws fail
    gives ``default``."""
    try:
        return fn(*args, **kwargs)
    except Exception:  # noqa: BLE001 - moves fall back to the expression when this fails
        return default


def _drawn(params: dict, name: str) -> dict | None:
    """``{kind, lo, hi, integer}`` of a drawn helper or field (``feeders.drawn``), of one
    fixed at a number (``lo == hi``) or of a computed dial (``feeders.computed_dials``: kind
    ``expr``, the range its draws span, as the templates' ``_dial_claim_age``); None for any
    other computed one."""
    info = _try(feeders.drawn, params, True, default={}).get(name)
    if info is not None:
        return info
    leaf = (params.get("helpers") or {}).get(name, (params.get("fields") or {}).get(name))
    v = leaf.get("fixed") if isinstance(leaf, dict) else None
    if isinstance(v, int | float) and not isinstance(v, bool):
        return dict(kind="fixed", lo=float(v), hi=float(v), integer=float(v).is_integer())
    if str(name).startswith(feeders.DIAL_PREFIX) and isinstance(leaf, dict) and "expr" in leaf:
        return _try(feeders.computed_dials, params, default={}).get(name)
    return None


def _now(info: dict) -> str:
    """A helper's current range for a move's "(now ...)": as the file writes it, or the range
    a computed dial's draws span."""
    span = _span(info["lo"], info["hi"])
    return f"{span} from its expression" if info.get("kind") == "expr" else span


@cache
def _field_ranges() -> dict[str, tuple[float, float]]:
    """Record field -> ``(lo, hi)``, the fields the synth skill's record schema gives a range
    (``ss_age`` 62-70, ``target_asset_mix`` 2-7; ``check_output.py`` rejects a value outside)."""
    try:
        schema = yaml.safe_load(RECORD_SCHEMA.read_text())
    except (OSError, yaml.YAMLError):
        return {}
    out = {}
    for f in schema.get("record_fields") or []:
        r = f.get("range") if isinstance(f, dict) else None
        if isinstance(r, list) and len(r) == 2:
            out[str(f["name"])] = (float(r[0]), float(r[1]))
    return out


def _domain(params: dict, kd: KeyDial, helper: str) -> tuple[float, float] | None:
    """The record schema's range of the key dial when the dial is a record field that has one
    (``ss_age``: 62-70) and ``helper`` is that field or draws its value (equal in UNITS_SHARE of
    the unconstrained draws, as ``ss_age`` reads ``_dial_claim_age``): a move on the helper
    stays inside it. None otherwise."""
    name = kd.expr.strip()
    bounds = _field_ranges().get(name)
    if bounds is None or helper == name:
        return bounds
    hv = _try(feeders.helper_values, params, helper, default=[])
    fv = _try(feeders.helper_values, params, name, default=[])
    pairs = [(h, f) for h, f in zip(hv, fv, strict=False) if h is not None and f is not None]
    if pairs and sum(abs(h - f) <= 1e-9 for h, f in pairs) / len(pairs) >= UNITS_SHARE:
        return bounds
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
    it, or computes it as a template dial (``_drawn``; source ``definition``), else the
    candidate's top feeder of the key dial with |rho| at least ``feeders.KEY_RHO`` (source
    ``inferred``: no helper for the cell, or one the candidate computes, as ES's P2 computes
    ``_spend`` from ``_over``), else None."""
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
    blocked: str | None = None  # why a key-dial move would take the household out of its cell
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
        except Exception as e:  # noqa: BLE001 - CannotRepresent, or a record it cannot read
            run.errors.append(f"{type(e).__name__}: {e}")
            continue
        gap = _protocol_gap(base)  # a record cannot cause this: the engine breaks its protocol
        if gap:
            run.errors.append(f"{ENGINE_FAULT} {_engine_name(engine)} returned {gap}")
            continue
        try:
            info = rules.explain(defn, values, hidden, engine, base=base)
            row_metrics = metrics.record_metrics(rec, base, engine, defn.heir_rate)
        except Exception as e:  # noqa: BLE001 - CannotRepresent, or an expression that fails
            run.errors.append(f"{type(e).__name__}: {e}")
            continue
        info["dial"] = _value(defn.key_dial.expr, rec)
        info["age"] = (
            None if base.depletion_year is None else base.depletion_year - rec["birth_year"]
        )
        info["rec"], info["base"], info["helpers"] = rec, base, hidden
        run.rows.append(info)
        run.metric_rows.append(row_metrics)
        info["leaks"] = set()
        for d in others:  # as the checker sees the draw: needs_data does not fire
            if _fires(d, values, hidden, engine, base):
                run.leak_counts[d.id] = run.leak_counts.get(d.id, 0) + 1
                info["leaks"].add(d.id)
        for name in _checker_fires(values, hidden, checker):
            run.leak_counts[name] = run.leak_counts.get(name, 0) + 1
            info["leaks"].add(name)


ENGINE_FAULT = "the engine"  # an errors move that is the engine's fault starts with this
END_BALANCES = ("pre", "roth", "taxable", "hsa", "inherited")  # Evaluation.end_balances keys


def _engine_name(engine: Engine) -> str:
    return (
        f"{getattr(engine, 'name', type(engine).__name__)} {getattr(engine, 'version', '')}".strip()
    )


def _protocol_gap(base) -> str | None:
    """What a base Evaluation lacks against the Engine protocol (DESIGN.md: ``shortfall``, a
    ``depletion_year``, ``end_balances`` with pre, roth, taxable, hsa and inherited), or
    None: a record cannot cause that, so it is reported as the engine's fault."""
    missing = [
        k for k in ("rows", "shortfall", "depletion_year", "end_balances") if not hasattr(base, k)
    ]
    if missing:
        return f"an Evaluation without {', '.join(missing)}"
    balances = base.end_balances if isinstance(base.end_balances, dict) else {}
    lacking = [k for k in END_BALANCES if k not in balances]
    if lacking:
        return f"an Evaluation whose end_balances lack {', '.join(repr(k) for k in lacking)}"
    return None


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


# ---------------------------------------------------------------- structured edits


class Said(str):
    """A move's text together with the edits it names. ``options`` are the alternatives in
    the order the text gives them ("; or", ", or delete it"), each a list of ops (DESIGN.md,
    "Structured edits"). It is a ``str``, so the text reads and compares as before. The phrase
    builders return one, and the moves join them with ``_cat``, ``_either`` and ``_both``, so
    an op is written by the same call that writes its words."""

    options: list

    def __new__(cls, text: str = "", options=()):
        obj = super().__new__(cls, text)
        obj.options = [[dict(op) for op in option] for option in options]
        return obj


def _opts(phrase) -> list:
    return phrase.options if isinstance(phrase, Said) else []


def _do(text: str, *ops: dict) -> Said:
    """One option: the text names exactly these ops."""
    return Said(text, [list(ops)])


def _stop(text: str, rule: int | None = 3) -> Said:
    """A stop: ``rule`` is the SKILL stop rule the text names (3), or None for a move that
    names no edit code can make (a candidate that cannot be sampled, a shift of the dial with
    no helper). ``_moves`` sets the reason to the whole move text."""
    return Said(text, [[{"op": "stop", "rule": rule}]])


def _cat(*parts) -> Said:
    """Text pieces joined as written; the options are those of the one piece that has any
    (heads and tails are plain strings)."""
    carried = [p for p in parts if _opts(p)]
    if len(carried) > 1:
        raise ValueError("_cat joins one phrase that carries edits; use _either or _both")
    return Said("".join(str(p) for p in parts), _opts(carried[0]) if carried else ())


def _either(*phrases, sep: str = "; or ") -> Said:
    """Alternatives, in the order written: ``a; or b`` (``a or delete it``)."""
    return Said(sep.join(str(p) for p in phrases), [o for p in phrases for o in _opts(p)])


def _both(a: Said, b: Said, sep: str = " and ") -> Said:
    """One option that makes both edits: ``draw x from A-B and add the header line "..."``."""
    (first,), (second,) = _opts(a), _opts(b)
    return Said(f"{a}{sep}{b}", [first + second])


def _retext(phrase: Said, text: str) -> Said:
    """The same edits under reworded text (``set h to the near-miss band A-B``)."""
    return Said(text, _opts(phrase))


def _written(x: float, step: float | None, integer: bool):
    """A bound exactly as a move writes it (``_span``), as a number: the op and the text agree
    to the last digit."""
    text = (_exact(x) if step is None else _num(x, step)).replace(",", "")
    value = float(text)
    return int(round(value)) if integer or re.fullmatch(r"-?\d+", text) else value


def _set_op(name: str, info: dict | None, lo: float, hi: float, step=None, comment=None) -> dict:
    """``{op: set, name, spec}`` for a helper or field drawn from ``lo``-``hi`` as the text
    writes it: ``{uniform_int: [A, B]}`` when it draws whole numbers (``info["integer"]``),
    ``{uniform: [A, B]}`` otherwise, ``{fixed: A}`` for one number."""
    integer = bool(info and info.get("integer"))
    a, b = _written(lo, step, integer), _written(hi, step, integer)
    spec = {"fixed": a} if a == b else {("uniform_int" if integer else "uniform"): [a, b]}
    op = {"op": "set", "name": name, "spec": spec}
    if comment:
        op["comment"] = comment
    return op


def _add_op(expr: str) -> dict:
    return {"op": "add_constraint", "expr": str(expr)}


def _del_op(expr: str) -> dict:
    return {"op": "delete_constraint", "expr": str(expr)}


def _with_age(c: str, age: float) -> str:
    """An outcome selector with its age replaced: ``birth_year + 94`` becomes ``+ <age>``."""
    m = _SELECTOR_AGE.search(c)
    sign = "+" if age >= 0 else "-"
    return (
        c[: m.start(2)] + sign + c[m.end(2) : m.start(3)] + f"{abs(float(age)):g}" + c[m.end(3) :]
    )


def _age_op(c: str, age: float) -> dict:
    return {"op": "replace_constraint", "old": str(c), "new": _with_age(c, age)}


def _shift_op(run, by: float) -> dict:
    """``{op: shift, name, by}``: both bounds of the key helper moved by ``by`` (the dial's
    units, as the text writes it: ``lower <expr> by about 0.05`` is -0.05). ``name`` is the
    run's key helper, or None for the helper the header's ``KEY DIAL:`` line names."""
    written = float(_g(abs(by)).replace(",", ""))
    name = getattr(run, "helper", None) if run is not None else None
    return {"op": "shift", "name": name, "by": written if by > 0 else -written}


def _header(line: str) -> Said:
    """``add the header line "<line>"`` and its op."""
    return _do(f'add the header line "{line}"', {"op": "header", "line": line})


def _literal(text: str):
    """A value as a move writes it after ``fix <field> at``: true, false, a whole or a real
    number, else the text."""
    low = text.strip().lower()
    if low in ("true", "false"):
        return low == "true"
    try:
        value = float(text.replace(",", ""))
    except ValueError:
        return text.strip()
    return int(value) if re.fullmatch(r"-?[\d,]+", text.strip()) else value


def _quiet_said(params: dict, edit: str) -> Said:
    """A ``CHECKER_QUIET`` edit (``fix <field> at <v>``, ``draw <field> from <a>-<b>``, ``add
    the constraint <expr>``) as a phrase with its op."""
    m = re.match(r"^fix (\w+) at (.+)$", edit)
    if m:
        return _do(edit, {"op": "set", "name": m.group(1), "spec": {"fixed": _literal(m.group(2))}})
    d = re.match(r"^draw (\w+) from (-?[\d.,]+)(?:-| to )(-?[\d.,]+)$", edit)
    if d:
        lo, hi = _literal(d.group(2)), _literal(d.group(3))
        info = _drawn(params, d.group(1))
        whole = isinstance(lo, int) and isinstance(hi, int)
        info = {"integer": info["integer"] if info is not None else whole}
        return _do(edit, _set_op(d.group(1), info, lo, hi, 1 if info["integer"] else None))
    c = re.match(r"^add the constraint (.+)$", edit)
    if c:
        return _do(edit, _add_op(c.group(1)))
    raise ValueError(f"not a quiet edit: {edit!r}")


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


def _span(lo: float, hi: float, step: float | None = None) -> str:
    """A range for a sentence: ``0.08-0.14``, one number when ``lo == hi``, and ``-0.01 to
    0.04`` when a bound is negative (so the minus sign cannot be read as a dash). Without a
    step the bounds are written exactly (up to 6 decimals), as a helper's current range."""

    def one(x):
        return _exact(x) if step is None else _num(x, step)

    if lo == hi:
        return one(lo)
    sep = " to " if lo < 0 or hi < 0 else "-"
    return f"{one(lo)}{sep}{one(hi)}"


def _exact(x: float) -> str:
    """A number as written in a file: commas from 1,000 up, else up to 6 decimals."""
    x = float(x)
    if abs(x) >= 1000:
        return f"{x:,.0f}"
    text = f"{x:.6f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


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


def _step(info: dict) -> float:
    return feeders.resolution(info["lo"], info["hi"], info["integer"])


def _windows(info: dict, sides: bool = False) -> list[tuple[float, float]]:
    """Ranges to draw a fixed helper from instead, so ``feeders`` can see what it does (a
    fixed helper does not vary, so its fit is None). Around it: a whole number v from v-3 to
    v+3, then v-10 to v+10; a real one from 0.9v to 1.1v, then v/2 to 3v/2. With ``sides``:
    below it and above it (v-10 to v-1 and v+1 to v+10; v/2 to 0.99v and 1.01v to 3v/2)."""
    v = info["lo"]
    if info["kind"] != "fixed" or v == 0:
        return []
    if info["integer"]:
        if sides:
            return [(v - 10, v - 1), (v + 1, v + 10)]
        return [(v - 3, v + 3), (v - 10, v + 10)]
    pairs = [(0.5, 0.99), (1.01, 1.5)] if sides else [(0.9, 1.1), (0.5, 1.5)]
    return [tuple(sorted((v * a, v * b))) for a, b in pairs]


def _probe(params: dict, name: str, window: tuple[float, float]) -> dict:
    """The candidate with helper (or field) ``name`` drawn from ``window`` instead."""
    info = _drawn(params, name)
    lo, hi = window
    leaf = (
        {"uniform_int": [int(lo), int(hi)]}
        if info is not None and info["integer"]
        else {"uniform": [lo, hi]}
    )
    out = copy.deepcopy(params)
    out["helpers" if name in (out.get("helpers") or {}) else "fields"][name] = leaf
    return out


def _line(params: dict, name: str, expr: str):
    """``(a, b)`` of ``expr ~ a + b * name`` (``feeders.fit``; a fixed helper is drawn from
    its ``_windows`` instead, the first that the candidate can be drawn with), or None."""
    info = _drawn(params, name)
    if info is None or info["kind"] != "fixed":
        return _try(feeders.fit, params, name, expr)
    for window in _windows(info):
        line = _try(feeders.fit, _probe(params, name, window), name, expr)
        if line is not None:
            return line
    return None


def _slope(run: _Run, kd: KeyDial, helper: str) -> float | None:
    """How far ``kd``'s dial moves per unit of the helper: 1 in the dial's units, else the
    fit's slope; None when the helper does not move it."""
    if _in_units(run.params, kd, helper):
        return 1.0
    line = _line(run.params, helper, kd.expr)
    return None if line is None else line[1]


def _reach_windows(info: dict) -> list[tuple[float, float]]:
    """Ranges past a drawn helper's own range, one on each side, for ``reach``: 10 whole
    numbers for an integer helper; for a real one twice its largest size (its width or a
    bound's magnitude). A helper that is never negative is not probed below 0."""
    lo, hi = info["lo"], info["hi"]
    if info["integer"]:
        out = [(lo - 10, lo - 1), (hi + 1, hi + 10)]
    else:
        w = 2 * max(hi - lo, abs(lo), abs(hi))
        out = [(lo - w, lo), (hi, hi + w)]
    if lo >= 0:
        out = [(max(a, 0.0), b) for a, b in out]
    return [(a, b) for a, b in out if a < b]


_REACH: OrderedDict = OrderedDict()  # (params json, dial) -> reach result


def reach(params: dict, kd: KeyDial, first=()) -> dict | None:
    """Whether the key dial can get to its bad side in this candidate: ``{"helper": None,
    "share"}`` when some of its own REACH_DRAWS unconstrained draws already sit there; else the
    first helper or field of ``_reach_names`` that puts it there when drawn from a
    ``_reach_windows`` range instead: ``{helper, window, band, share, info, step}``
    (``band``: the 5th to 95th percentile of its probe draws that put the dial on the bad
    side, on its step; a helper that draws a ranged record field is probed inside the field's
    range, ``_dial_claim_age`` within ss_age's 62-70); None when no probe does (a field
    expression that clamps the dial, as ``ss_age`` within 66-70 did before the templates had
    ``_dial_claim_age``). Cached."""
    key = (json.dumps(params, sort_keys=True, default=repr), kd.expr, kd.line, kd.bad_side)
    key += (kd.line_is_bad, tuple(first))
    if key in _REACH:
        _REACH.move_to_end(key)
        return copy.deepcopy(_REACH[key])
    out = _reach(params, kd, first)
    _REACH[key] = out
    while len(_REACH) > _CACHE_SIZE:
        _REACH.popitem(last=False)
    return copy.deepcopy(out)


def _reach_names(params: dict, kd: KeyDial, first) -> list[str]:
    """What ``reach`` probes, in order: ``first``, the drawn helpers and fields that vary with
    the dial (|rho| >= REACH_RHO), the cell templates' ``_dial_`` helpers, and the helpers
    fixed at a number (``feeders`` cannot rank a helper that does not vary)."""
    ranked = _try(feeders.feeders, params, kd.expr, fields=True, default=[])
    helpers = params.get("helpers") or {}
    order = list(first)
    order += [f["helper"] for f in ranked if abs(f["rho"]) >= REACH_RHO]
    order += [n for n in helpers if n.startswith("_dial_")]
    order += [n for n in helpers if isinstance(helpers[n], dict) and "fixed" in helpers[n]]
    return list(dict.fromkeys(order))


def _reach(params: dict, kd: KeyDial, first) -> dict | None:
    series = _try(feeders.series, params, kd.expr, REACH_DRAWS, default=[])
    vals = [v for v in series if v is not None]
    bad = [v for v in vals if kd.is_bad(v)]
    if bad:
        return {"helper": None, "share": _r(len(bad) / len(vals))}
    for name in _reach_names(params, kd, first):
        info = _drawn(params, name)
        if info is None:
            continue
        windows = _reach_windows(info)
        domain = _domain(params, kd, name)
        if domain is not None:
            windows = [(max(a, domain[0]), min(b, domain[1])) for a, b in windows]
            windows = [(a, b) for a, b in windows if a < b]
        for window in windows:
            probe = _probe(params, name, window)
            dial = _try(feeders.series, probe, kd.expr, REACH_DRAWS, default=[])
            hv = _try(feeders.helper_values, probe, name, REACH_DRAWS, default=[])
            xs = [
                x
                for x, d in zip(hv, dial, strict=False)
                if x is not None and d is not None and kd.is_bad(d)
            ]
            if not xs:
                continue
            wide = _drawn(probe, name) or info
            step = _step(wide)
            lo = max(window[0], _snap(float(np.percentile(xs, 5)), step, math.floor))
            hi = min(window[1], _snap(float(np.percentile(xs, 95)), step, math.ceil))
            share = len(xs) / max(1, sum(d is not None for d in dial))
            return {
                "helper": name,
                "window": [window[0], window[1]],
                "band": [lo, hi],
                "share": _r(share),
                "info": info,
                "step": step,
            }
    return None


def out_of_reach(params: dict, kd: KeyDial, name: str = "") -> str:
    """Why the key dial cannot reach its bad side (``reach`` found nothing), naming the record
    field expression that pins it when the dial reads one (a field written as ``min(70.0,
    max(66.0, ...))``, as ``ss_age`` was before the templates had ``_dial_claim_age``)."""
    side = f"{kd.bad_side} {kd.line:g}" + (f" ({kd.line:g} included)" if kd.line_is_bad else "")
    series = _try(feeders.series, params, kd.expr, REACH_DRAWS, default=[])
    vals = [v for v in series if v is not None]
    lo, hi = (min(vals), max(vals)) if vals else (None, None)
    seen = "" if lo is None else f" (now {_g(lo)})" if lo == hi else f" (now {_g(lo)} to {_g(hi)})"
    pinned = ""
    fields = params.get("fields") or {}
    for field_name in sorted(scenario_definition.expression_names(kd.expr) & set(fields)):
        leaf = fields[field_name]
        if isinstance(leaf, dict) and "expr" in leaf:
            pinned = f"; {field_name} is the field expression {_short(str(leaf['expr']), 80)}"
            break
    where = f" in {name}" if name else ""
    return (
        f"{kd.expr} cannot get {side}{where}{seen}: no drawn helper or field, drawn up to 10 "
        f"whole numbers or twice its size past its range, puts it there in {REACH_DRAWS} "
        f"unconstrained draws{pinned}"
    )


def _set(
    helper: str,
    info: dict,
    nlo: float,
    nhi: float,
    step: float,
    clamp: bool = True,
    domain: tuple[float, float] | None = None,
):
    """``("set h to A-B (now C-D)", (A, B))`` for a helper's new range, snapped to its step
    (whole numbers for an integer helper; with ``clamp`` a non-negative helper stays
    non-negative; with ``domain`` both bounds stay inside it, a record field's range from
    ``_domain``), or None when it does not change. ``now`` is the range as the file writes
    it (``_now``). The text is a ``Said`` carrying the set op."""
    lo, hi = info["lo"], info["hi"]
    if clamp and lo >= 0 > nlo:
        nlo, nhi = 0.0, (0.0 if lo == hi else max(hi - lo, step))
    nlo, nhi = feeders.snap(nlo, step), feeders.snap(nhi, step)
    if domain is not None:
        nlo = min(max(nlo, domain[0]), domain[1])
        nhi = min(max(nhi, domain[0]), domain[1])
    if info["integer"]:
        nlo, nhi = int(round(nlo)), int(round(nhi))
    if nlo > nhi or (nlo, nhi) == (lo, hi):
        return None
    text = f"set {helper} to {_span(nlo, nhi, step)} (now {_now(info)})"
    return _do(text, _set_op(helper, info, nlo, nhi, step)), (nlo, nhi)


def _bad_edge(run: _Run, kd: KeyDial, step: float, slot=None) -> float:
    """The last helper value (in the dial's units) still on the bad side: ``_edge`` toward
    bad, one step in when the edge itself is not allowed."""
    edge, excl = _edge(run, kd, "bad", slot)
    if not excl:
        return edge
    return edge - step if kd.bad_side == "below" else edge + step


def _helper_range(
    run: _Run, kd: KeyDial, helper: str, toward: str, rows=None, slot=None, shift=None
) -> tuple[str, tuple[float, float]] | None:
    """``("set h to A-B (now C-D)", (A, B))``: the helper's range moved so ``kd``'s dial lands
    past ``_edge`` (toward ``bad`` or ``healthy``), keeping its width. A helper in the dial's
    units is placed at the edge directly; any other is shifted along its fit (``_line``, which
    also sees a fixed helper). ``shift`` (dial units) overrides the edge. Rounded to the
    helper's step (whole numbers for an integer helper), and moved by at least one step. None
    when the helper is not drawn or does not move the dial."""
    info = _drawn(run.params, helper)
    if info is None:
        return None
    lo, hi = info["lo"], info["hi"]
    step = _step(info)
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
        slope = _slope(run, kd, helper)
        if slope is None:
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
        moved = shift / slope
        k = max(1, math.ceil(round(abs(moved) / step, 9)))
        delta = math.copysign(k * step, moved)
        nlo, nhi = lo + delta, hi + delta
    if toward == "bad" and nlo < 0 <= lo and _in_units(run.params, kd, helper):
        dial = [v for v in _dial_values(run, kd, rows) if v is not None]
        if dial and min(dial) >= 0:  # a ratio that is never negative: its floor is 0
            if lo <= 0:
                run.blocked = f"{helper} already draws {_span(lo, hi)}, from {kd.expr}'s floor 0"
                return None
            nlo, nhi = 0.0, min(width, hi)
    if toward == "bad":
        kept = _in_cell(run, kd, helper, info, nlo, nhi, step)
        if kept is None:
            return None
        nlo, nhi = kept
    return _set(helper, info, nlo, nhi, step, domain=_domain(run.params, kd, helper))


CELL_DRAWS = 200  # unconstrained draws that find where a helper keeps the cell's own bounds
_CELL_NAMES = re.compile(r"\bage\(|\bretirement_year\b|\bbirth_year\b")


def cell_bounds(cell: str, constraints: list[str]) -> list[str]:
    """The cell template's own bounds on the household that ``constraints`` hold: its
    constraints that are not ``# guard`` lines and bound the age or the retirement year (PS
    and PM: ``age(2026) >= 55 and age(2026) <= 63`` and the retirement window). A move never
    takes the household out of them, and never deletes one."""
    try:
        base = cells.base_cell(cell)
        template = [str(c) for c in cells.load_template(base).get("constraints") or []]
        guards = _guards(cells.template_path(base))
    except Exception:  # noqa: BLE001 - not a template cell
        return []
    held = {_flat(c) for c in constraints}
    return [c for c in template if c not in guards and _flat(c) in held and _CELL_NAMES.search(c)]


def _in_cell(run: _Run, kd: KeyDial, helper: str, info: dict, nlo: float, nhi: float, step):
    """``(nlo, nhi)`` shifted, keeping its width, into the helper values where the cell's
    own bounds (``cell_bounds``) pass, over CELL_DRAWS unconstrained draws of the window from
    the new range to the current one (an end moves only where a bound rejects draws past it);
    None, with ``run.blocked`` saying why, when that leaves the range where it is or the key
    dial is not on its bad side there (in half the draws). Unchanged without bounds."""
    bounds = cell_bounds(run.cell, run.constraints())
    if not bounds:
        return nlo, nhi
    both = " and ".join(f"({c})" for c in bounds)
    window = (min(nlo, info["lo"]), max(nhi, info["hi"]))
    probe = _probe(run.params, helper, window)
    hv = _try(feeders.helper_values, probe, helper, CELL_DRAWS, default=[])
    ok = _try(feeders.series, probe, both, CELL_DRAWS, default=[])
    inside = [x for x, p in zip(hv, ok, strict=False) if x is not None and p]
    leave = f"the household would leave its {cells.base_cell(run.cell)} cell"
    if len(inside) < 3:
        run.blocked = f"no {helper} value from {_span(*window)} keeps {_flat_and(bounds)}: {leave}"
        return None
    out = [x for x, p in zip(hv, ok, strict=False) if x is not None and not p]
    clo, chi = window  # an end moves only where a bound rejects draws beyond it
    if any(x < min(inside) for x in out):
        clo = _snap(min(inside), step, math.ceil)
    if any(x > max(inside) for x in out):
        chi = _snap(max(inside), step, math.floor)
    width = nhi - nlo
    if nlo < clo:
        nlo, nhi = clo, min(clo + width, chi)
    elif nhi > chi:
        nlo, nhi = max(chi - width, clo), chi
    if (_snap(nlo, step, round), _snap(nhi, step, round)) == (info["lo"], info["hi"]):
        run.blocked = (
            f"{helper} already draws {_span(info['lo'], info['hi'])}, the edge of where it keeps "
            f"{_flat_and(bounds)} ({_span(clo, chi, step)}): {leave}"
        )
        return None
    dial = _try(
        feeders.series, _probe(run.params, helper, (nlo, nhi)), kd.expr, CELL_DRAWS, default=[]
    )
    vals = [v for v in dial if v is not None]
    if not vals or sum(kd.is_bad(v) for v in vals) < 0.5 * len(vals):
        run.blocked = (
            f"{helper} keeps {_flat_and(bounds)} only at {_span(clo, chi, step)}, where "
            f"{kd.expr} is not {_ctx_side(kd)}: {leave}"
        )
        return None
    return nlo, nhi


def _flat_and(bounds: list[str]) -> str:
    return " and ".join(f'"{c}"' for c in bounds)


def _nudge(run: _Run, kd: KeyDial, helper: str, toward: str, stay_bad: bool = False):
    """The helper's range shifted a tenth of its width (at least one step) so ``kd``'s dial
    moves toward ``bad`` or ``healthy`` (the direction from the fit's slope for a helper in
    other units). ``stay_bad``: a helper in the dial's units keeps its near end on the bad
    side (P1 and P2). ``("set h to A-B (now C-D)", (A, B))`` or None."""
    info = _drawn(run.params, helper)
    slope = None if info is None else _slope(run, kd, helper)
    if not slope:
        return None
    step = _step(info)
    lo, hi = info["lo"], info["hi"]
    up = (toward == "healthy") == (kd.bad_side == "below")
    k = max(1, math.ceil(round(0.1 * (hi - lo) / step, 9)))
    d = k * step * (1 if up == (slope > 0) else -1)
    nlo, nhi = lo + d, hi + d
    if stay_bad and slope == 1.0 and toward == "healthy":
        last = _bad_edge(run, kd, step, run.slot)
        if kd.bad_side == "below":
            nhi = min(nhi, max(hi, last))
            nlo = min(nlo, nhi)
        else:
            nlo = max(nlo, min(lo, last))
            nhi = max(nhi, nlo)
    return _set(helper, info, nlo, nhi, step, domain=_domain(run.params, kd, helper))


def _band_on_helper(run: _Run, kd: KeyDial, helper: str, band) -> str | None:
    """'set h to A-B (now C-D)' that puts ``kd``'s dial in ``band`` (the near miss): the band
    itself for a helper in the dial's units, else the band mapped through the helper's fit,
    whole numbers inside it for an integer helper and real bounds rounded outward."""
    info = _drawn(run.params, helper)
    if info is None:
        return None
    lo, hi = float(band[0]), float(band[1])
    in_units = _in_units(run.params, kd, helper)
    if in_units:
        hlo, hhi = lo, hi
        step = feeders.resolution(hlo, hhi, info["integer"])
    else:
        line = _line(run.params, helper, kd.expr)
        if line is None:
            return None
        a, b = line
        hlo, hhi = sorted(((lo - a) / b, (hi - a) / b))
        step = _step(info)
    if info["integer"]:
        nlo, nhi = math.ceil(hlo - 1e-9), math.floor(hhi + 1e-9)
        if nlo > nhi:
            nlo = nhi = round((hlo + hhi) / 2)
    else:
        nlo, nhi = _snap(hlo, step, math.floor), _snap(hhi, step, math.ceil)
    domain = _domain(run.params, kd, helper)
    moved = _set(helper, info, nlo, nhi, step, clamp=False, domain=domain)  # may need negatives
    if moved is None:
        return None
    text = _span(lo, hi)
    if in_units:
        near = moved[0].replace(f"set {helper} to ", f"set {helper} to the near-miss band ", 1)
        return _retext(moved[0], near)
    return _cat(
        moved[0],
        f", which puts {kd.expr} in the near-miss band {text} (a fit over the candidate's draws)",
    )


def _closer(run: _Run, kd: KeyDial, here: float | None):
    """P2 (or a P1 with a fire_max): the helper's draws moved halfway from ``here`` (the
    dial's p50) toward the line, at least one step, without leaving the bad side: a whole
    step for an integer helper. ``("set h to A-B (now C-D)", (A, B))`` or None when the
    helper cannot get closer."""
    helper = run.helper
    info = None if helper is None else _drawn(run.params, helper)
    if info is None or here is None:
        return None
    step = _step(info)
    lo, hi = info["lo"], info["hi"]
    below = kd.bad_side == "below"
    if _in_units(run.params, kd, helper):
        last = _bad_edge(run, kd, step, "P2")
        d = max(step, _snap(abs(here - kd.line) / 2, step, math.ceil))
        if below:
            nhi = min(hi + d, max(hi, last))
            nlo = min(lo + d, nhi)
        else:
            nlo = max(lo - d, min(lo, last))
            nhi = max(hi - d, nlo)
        return _set(helper, info, nlo, nhi, step, domain=_domain(run.params, kd, helper))
    line = _line(run.params, helper, kd.expr)
    if line is None:
        return None
    a, b = line
    shift = (kd.line - here) / 2  # dial units, toward the line
    k = max(1, math.ceil(round(abs(shift / b) / step, 9)))
    delta = math.copysign(k * step, shift / b)
    nlo, nhi = lo + delta, hi + delta
    last = (_bad_edge(run, kd, 1e-9, "P2") - a) / b  # the helper value at the line
    if (b > 0) == below:  # raising the helper raises the dial toward an upper line, or ...
        cap = _snap(last, step, math.floor)
        nlo, nhi = min(nlo, cap), min(nhi, cap)
    else:
        cap = _snap(last, step, math.ceil)
        nlo, nhi = max(nlo, cap), max(nhi, cap)
    return _set(helper, info, nlo, nhi, step, domain=_domain(run.params, kd, helper))


def _dial_amount(kd: KeyDial, vals: list, toward: str, run: _Run, slot=None) -> str:
    """'lower <expr> by about X (p50 now Y)': the dial-only move, at least one step, with its
    shift op (both bounds of the key helper moved by X that way; tuning.md's move table). When no
    draw computes the dial there is nothing to move: a stop."""
    below = kd.bad_side == "below"
    up = (toward == "healthy") == below
    verb = "raise" if up else "lower"
    if not vals:
        return _stop(
            f"{kd.expr} cannot be computed on any draw: stop rule 3, report it to the owner"
        )
    edge, excl = _edge(run, kd, toward, slot)
    far = _p(vals, 5 if up else 95)
    whole = all(float(v).is_integer() for v in vals) and float(kd.line).is_integer()
    step = feeders.resolution(min(vals + [kd.line]), max(vals + [kd.line]), whole)
    by = abs(edge - far) + (step if excl else 0) if (edge > far) == up else step
    by = feeders.snap(max(1, math.ceil(round(by / step, 9))) * step, step)
    text = f"{verb} {kd.expr} by about {_g(by)} (p50 now {_g(_p(vals, 50))})"
    return _do(text, _shift_op(run, by if up else -by))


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
    return _cat(moved[0], f", {other.code}'s healthy side ({kd.expr} {sign} {kd.healthy:g})")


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
        return _span(lo, hi)

    def hits(self) -> list:
        return [r for r in self.run.rows if r["would_fire"] is True]

    def misses(self) -> list:
        return [r for r in self.run.rows if r["would_fire"] is not True]

    def head(self) -> str:
        c = self.check
        if "min" in c:
            return f"{c['check']} {_g(c['value'])} < {_g(c['min'])}"
        return f"{c['check']} {_g(c['value'])} > {_g(c['max'])}"


def _pinned(run: _Run, kd: KeyDial, helper: str | None) -> str | None:
    """Why the key helper cannot take the dial further to its bad side: it already draws the
    dial at the edge of the record field's range (``_domain``: ``_dial_claim_age`` at 62, the
    floor of ss_age's 62-70, under a line of 64). None when it does not sit there."""
    info = _drawn(run.params, helper) if helper else None
    domain = _domain(run.params, kd, helper) if info else None
    if domain is None:
        return None
    below = kd.bad_side == "below"
    edge = domain[0] if below else domain[1]
    if (info["lo"] > edge) if below else (info["hi"] < edge):
        return None
    word = "floor" if below else "top"
    return (
        f"{helper} already draws {kd.expr} at {edge:g}, the {word} of its {_span(*domain)} in "
        f"the record schema, so {kd.expr} can go no further {kd.bad_side} {kd.line:g}"
    )


def _key_to_bad(ctx: _Ctx, rows=None, shift=None) -> str | None:
    """``_to_bad``'s move, or None when the key helper cannot move because it sits at its
    record field's edge (``_pinned``): never a move past the field's range."""
    run, kd = ctx.run, ctx.defn.key_dial
    if run.helper:
        run.blocked = None
        moved = _helper_range(run, kd, run.helper, "bad", rows, run.slot, shift)
        if moved:
            return _cat(moved[0], f", so {kd.expr} sits {ctx.side()}")
        if run.blocked:
            return _stop(f"{run.blocked}: stop rule 3, report it to the owner")
        if _pinned(run, kd, run.helper):
            return None
        if not _in_units(run.params, kd, run.helper):  # a shift in the dial's units misleads
            return _stop(
                f"{run.helper} does not take {kd.expr} further {ctx.side()} (a fit over the "
                "candidate's draws): stop rule 3, report it to the owner"
            )
    probed = _reach_move(ctx)
    if probed:
        return probed
    vals = _dial_values(run, kd, rows)
    if shift is not None and vals:
        verb = "lower" if shift < 0 else "raise"
        text = f"{verb} {kd.expr} by about {_g(abs(shift))} (p50 now {_g(_p(vals, 50))})"
        return _do(text, _shift_op(run, abs(shift) if shift > 0 else -abs(shift)))
    return _cat(
        f"move {kd.expr} further {ctx.side()}: ", _dial_amount(kd, vals, "bad", run, run.slot)
    )


def _to_bad(ctx: _Ctx, rows=None, shift=None) -> Said:
    """The key dial moved to its bad side: on the helper's range when the helper is known
    ('set _sr to 0.04-0.10 (now 0.17-0.23)'), else on the dial ('lower savings_rate() by
    about 0.05'); a stop when the helper already sits at its record field's edge."""
    move = _key_to_bad(ctx, rows, shift)
    if move is not None:
        return move
    pinned = _pinned(ctx.run, ctx.defn.key_dial, ctx.run.helper)
    return _stop(f"{pinned}: stop rule 3, report it to the owner")


def bad_side_move(defn: Definition, cell: str, params: dict, defs=None) -> Said:
    """Hand repair step H1's helper edit for a planned P1, which autotune makes (``plan``'s
    ``step6_edits``): the key helper's range moved to the key dial's bad side as measure's
    moves write it (``_to_bad`` over the candidate's unconstrained draws: past the line by the
    definition's margin, keeping its width), else the helper ``reach``'s probe moves there,
    else a stop."""
    defs = _definitions(defs) if defs is not None else {defn.code: defn}
    run = _Run(defn, defs, cell, "P1", None, params)  # type: ignore[arg-type]
    run.key = _key_helper(defn, cell, params)
    return _to_bad(_Ctx(run, {}, {"check": "fire_rate", "value": 0.0, "min": 0.0}))


def _reach_move(ctx: _Ctx) -> str | None:
    """With no key helper and no draw (accepted or unconstrained) on the dial's bad side: the
    helper ``reach`` finds and where it puts the dial there ("set _x to A-B (now C-D), where
    <expr> sits below <line> in N% of 200 unconstrained draws"), or, when nothing does, the
    stop (``out_of_reach``). None otherwise: the dial moves are written as before."""
    run, kd = ctx.run, ctx.defn.key_dial
    if run.helper or any(r.get("dial") is not None and kd.is_bad(r["dial"]) for r in run.rows):
        return None
    found = reach(run.params, kd)
    if found is None:
        return _stop(f"{out_of_reach(run.params, kd)}: stop rule 3, report it to the owner")
    if found["helper"] is None:
        return None
    (lo, hi), info, step = found["band"], found["info"], found["step"]
    return _do(
        f"set {found['helper']} to {_span(lo, hi, step)} (now "
        f"{_now(info)}), where {kd.expr} sits {ctx.side()} in "
        f"{_pct(found['share'])} of {REACH_DRAWS} unconstrained draws",
        _set_op(found["helper"], info, lo, hi, step),
    )


def _last_age(run: _Run) -> float:
    """The age median_depletion_year() gives a household that lasts: the planning age + 1
    (``planning_year - birth_year + 1``, 96 in the catalog's plans)."""
    ages = [r["rec"]["planning_year"] - r["rec"]["birth_year"] + 1 for r in run.rows]
    if not ages:
        ages = _try(feeders.series, run.params, "planning_year - birth_year + 1", default=[])
    age = _p(ages, 50)
    return float(round(age)) if age is not None else 96.0


def _selector_down(ctx: _Ctx) -> str:
    """Outcome misses: a selector that makes more households run out. An existing ``<=``
    selector's age lowered by 2 years (from the age a lasting household gets when it is
    there or past it: the selector then holds for every draw); else one added at the hits'
    median depletion age (MIN_HITS hits or more), or 2 years under the lasting age."""
    run = ctx.run
    last = _last_age(run)
    sel = _selector(run.constraints())
    if sel and sel[1] in ("<=", "<"):
        c, _op, age = sel
        new = int(min(age, last) - 2)
        why = (
            f" (at {age:g} it holds for every draw: a household that lasts counts as running "
            f"out at {last:g})"
            if age >= last
            else ""
        )
        return _do(f'lower its age from {age:g} to {new} in "{c}"{why}', _age_op(c, new))
    ages = [r["age"] for r in ctx.hits() if r["age"] is not None]
    age = int(round(_p(ages, 50))) if len(ages) >= MIN_HITS else int(last - 2)
    expr = f"median_depletion_year() <= birth_year + {min(age, int(last - 2))}"
    return _do(f"add the constraint {expr}", _add_op(expr))


def _deepen(ctx: _Ctx, rows: list) -> str | None:
    """Outcome misses: the key dial moved further to its bad side by a meaningful amount: to
    the hits' p50 when MIN_HITS draws hit, and by at least the accepted dial's spread (p5 to
    p95) or the definition's margin, so the move is never a sub-step shift. None when the key
    helper already sits at its record field's edge (``_pinned``)."""
    kd = ctx.defn.key_dial
    dial = [r["dial"] for r in ctx.run.rows if r["dial"] is not None]
    hits = [r["dial"] for r in ctx.hits() if r["dial"] is not None]
    here = _p([r["dial"] for r in rows], 50)
    spread = (_p(dial, 95) - _p(dial, 5)) if dial else 0.0
    by = max(spread, abs(kd.margin()))
    if len(hits) >= MIN_HITS and here is not None:
        by = max(by, abs(_p(hits, 50) - here))
    if not by:
        return _key_to_bad(ctx, rows)
    return _key_to_bad(ctx, rows, -by if kd.bad_side == "below" else by)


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
        return _cat(f"{head}: ", _to_bad(ctx, ctx.misses()))
    share, step = reasons[0]
    lead = f"{head}; {_pct(share)} of misses"
    kd = ctx.defn.key_dial
    if step == "gate":
        need = "retirement_year >= 2026" if ctx.defn.gate == "working" else "retirement_year < 2026"
        return _do(f"{lead} fail the {ctx.defn.gate} gate: hold {need}", _add_op(need))
    if step.startswith("cause"):
        expr = ctx.defn.cause[int(step[5:])]
        rows = [r for r in ctx.misses() if r["causes"][int(step[5:])] is False]
        if _flat(kd.expr) in _flat(expr):
            return _cat(f"{lead} have {expr} false: ", _to_bad(ctx, rows))
        return _do(f'{lead} have {expr} false: add the constraint "{expr}"', _add_op(expr))
    if step == "outcome":
        rows = [r for r in ctx.misses() if r["outcome"] is False]
        deepen, select = _deepen(ctx, rows), _selector_down(ctx)
        if deepen is None:  # the key dial is at its record field's edge: only a selector
            pinned = _pinned(ctx.run, kd, ctx.run.helper)
            return _cat(f"{lead} last to planning_year, and {pinned}: ", select)
        first, second = (select, deepen) if ctx.run.slot == "P2" else (deepen, select)
        return _cat(f"{lead} last to planning_year: ", _either(first, second))
    if step.startswith("condition"):
        j = int(step[9:])
        expr = ctx.defn.conditions[j]
        screen = _screen_condition(expr)
        held = _held_screen(ctx.run.constraints(), screen)
        if held is not None:  # the screen holds it; the engine's projection does not
            rows = [r for r in ctx.misses() if r["conditions"][j] is False]
            tight = _tighten(held, rows)
            if tight is not None:
                new, gap = tight
                return _do(
                    f"{lead} fail the condition {expr}, though the candidate holds its screen "
                    f"form (the engine runs out p50 {_g(gap)} years later than it allows): "
                    f'tighten it: "{held}" becomes "{new}"',
                    {"op": "replace_constraint", "old": held, "new": new},
                )
            return _stop(
                f'{lead} fail the condition {expr}, though the candidate holds "{held}": '
                "stop rule 3, report it to the owner"
            )
        if screen:
            text = f'{lead} fail the condition {expr}: add the constraint "{screen}"'
            return _do(text, _add_op(screen))
        return _stop(
            f"{lead} fail the condition {expr}, which no constraint can hold (it reads the "
            "projection): stop rule 3, report it to the owner"
        )
    ratio = m.get("fix_ratio_p50")
    deep_rows = [r for r in ctx.misses() if _reached_fix(r)]
    deep = [r["age"] for r in deep_rows if r["age"] is not None]
    ages = f" at p50 age {_g(_p(deep, 50))}" if deep else ""
    left = (
        f" (the fix leaves p50 {_pct(ratio)}, needs <= {_pct(ctx.defn.fix_share)})" if ratio else ""
    )
    age = _selector_late(ctx, deep)
    late = f"median_depletion_year() >= birth_year + {age}"
    too_deep = f"{lead} run out too deeply{ages} for the fix to halve the shortfall{left}: "
    low = _lower_selector(ctx.run.constraints())
    if low is None:
        lead = _do(f"{too_deep}add the constraint {late}", _add_op(late))
    elif age > low[1]:  # one window: its lower bound raised, never a second bound added
        c, was = low
        lead = _do(f'{too_deep}raise its age from {was:g} to {age} in "{c}"', _age_op(c, age))
    else:
        lead = None
    closer = _closer(ctx.run, kd, _p([r["dial"] for r in deep_rows], 50))
    closer = _cat(closer[0], f", closer to {kd.line:g}") if closer else None
    if lead is None:
        if closer is not None:
            return _cat(f"{too_deep}the window's lower bound already holds them: ", closer)
        return _stop(
            f'{too_deep}the window\'s lower bound "{low[0]}" already holds them and the key '
            "helper cannot get closer: stop rule 3, report it to the owner"
        )
    return _either(lead, closer) if closer else lead


def _lower_selector(constraints: list[str]) -> tuple[str, float] | None:
    """The binding lower bound of a depletion window (``median_depletion_year() >=
    birth_year + A``, the highest A), as ``(constraint, A)``, or None."""
    found = []
    for c in constraints:
        m = _SELECTOR_AGE.search(c)
        if m and m.group(1) in (">=", ">"):
            found.append((c, float(m.group(3)) * (1 if m.group(2) == "+" else -1)))
    return max(found, key=lambda x: x[1]) if found else None


_NUMBER = re.compile(r"\d+(?:\.\d+)?")


def _held_screen(constraints: list[str], screen: str | None) -> str | None:
    """The constraint that holds a condition's screen form: the form itself, or the form with
    its numbers changed (a tightened one: ``... <= claim_year() + 4`` for ``+ 5``)."""
    if not screen:
        return None
    shape = _NUMBER.sub("#", _flat(screen))
    exact = next((c for c in constraints if _flat(c) == _flat(screen)), None)
    return exact or next((c for c in constraints if _NUMBER.sub("#", _flat(c)) == shape), None)


def _tighten(held: str, rows: list) -> tuple[str, float] | None:
    """A depletion condition's screen form ``median_depletion_year() <= <expr> + k`` (or
    ``>=``) moved by the p50 of how far the engine's depletion year (the planning year + 1
    for a household that lasts) lies past ``<expr> + k`` in the draws that fail it, rounded up
    to whole years: ``(new constraint, gap)``; None when it is not of that form or nothing
    fails."""
    try:
        node = ast.parse(held, mode="eval").body
    except SyntaxError:
        return None
    if not (isinstance(node, ast.Compare) and len(node.ops) == 1) or _flat(
        ast.unparse(node.left)
    ) != _flat(_SELECTOR):
        return None
    op = _OPS.get(type(node.ops[0]))
    right = node.comparators[0]
    if op is None or not isinstance(right, ast.BinOp) or _const(right.right) is None:
        return None
    sign = 1 if isinstance(right.op, ast.Add) else -1 if isinstance(right.op, ast.Sub) else 0
    if not sign:
        return None
    k = sign * _const(right.right)
    gaps = []
    for r in rows:
        rec = r["rec"]
        year = r["base"].depletion_year
        year = rec["planning_year"] + 1 if year is None else year
        bound = _try(_value, ast.unparse(right), rec)
        if bound is not None:
            gaps.append(year - bound if op in ("<", "<=") else bound - year)
    gaps = [g for g in gaps if g > 0]
    if not gaps:
        return None
    gap = _p(gaps, 50)
    by = max(1, math.ceil(gap))
    k = k - by if op in ("<", "<=") else k + by
    base = ast.unparse(right.left)
    new = f"{_SELECTOR} {op} {base} {'+' if k >= 0 else '-'} {abs(k):g}"
    return new, gap


def _selector_late(ctx: _Ctx, deep: list) -> int:
    """An age for ``median_depletion_year() >= birth_year + age``: past most of the draws that
    run out too deeply, and at least the 25th percentile of the hits' depletion ages."""
    hits = _p([r["age"] for r in ctx.hits()], 25)
    past = _p(deep, 75)
    ages = [a for a in (hits, None if past is None else past + 1) if a is not None]
    return int(round(max(ages))) if ages else 85


def _screen_condition(expr: str) -> str | None:
    """A condition in screen terms (a constraint), when its path facts have screen stand-ins."""
    names = scenario_definition.expression_names(expr)
    if names & {"shortfall", "success", "net_to_heir", "penalized_years"}:
        return None
    out = re.sub(r"\bdepletion_year\b", "median_depletion_year()", expr)
    return re.sub(r"\bfirst_retired_age\b", "(first_retired_year() - birth_year)", out)


def _outcome_feeder(run: _Run):
    """P2 fire too high: the drawn helper (not the key one) whose draw tracks the shortfall
    most over the accepted draws (Spearman |rho| >= 0.2). When some draws miss, the half or
    three quarters of its range where the fewest fire (``_SLICES``), stated as a narrowing;
    when every draw fires (no slice can show where it would not), its range shifted by half
    its width toward a smaller shortfall, stated as a widening. The text, or None."""
    rows = [r for r in run.rows if r.get("helpers") is not None]
    drawn = _try(feeders.drawn, run.params, default={})
    best = None
    for name, info in drawn.items():
        if name == run.helper or info["lo"] == info["hi"]:
            continue
        pairs = [(feeders._number(r["helpers"].get(name)), r["shortfall"]) for r in rows]
        pairs = [(x, y) for x, y in pairs if x is not None and y is not None]
        rho = feeders.spearman([x for x, _ in pairs], [y for _, y in pairs]) if pairs else 0.0
        if abs(rho) >= 0.2 and (best is None or abs(rho) > abs(best[1])):
            best = (name, rho, info)
    if best is None:
        return None
    name, rho, info = best
    step, lo, hi = _step(info), info["lo"], info["hi"]
    now = _span(lo, hi)
    fired = [(feeders._number(r["helpers"].get(name)), r["fired"] is True) for r in rows]
    fired = [(x, f) for x, f in fired if x is not None]
    rate = sum(f for _x, f in fired) / len(fired) if fired else 1.0
    if rate < 1:
        slices = []
        for a, b in _SLICES:
            nlo = _snap(lo + a * (hi - lo), step, round)
            nhi = _snap(lo + b * (hi - lo), step, round)
            inside = [f for x, f in fired if nlo <= x <= nhi]
            if len(inside) >= 0.3 * len(fired):
                slices.append((sum(inside) / len(inside), nlo, nhi))
        if slices and min(slices)[0] < rate - 0.05:
            r_, nlo, nhi = min(slices)
            span = _span(nlo, nhi, step)
            draw = _do(
                f"draw {name} from {span} (now {now}), where P2 fires in {_pct(r_)} of draws",
                _set_op(name, info, nlo, nhi, step),
            )
            return _both(draw, _narrowing_line(name, span, "P2", "fires less there"), ", and ")
    half = max(step, _snap((hi - lo) / 2, step, math.ceil))
    moved = _set(
        name, info, lo - half if rho > 0 else lo + half, hi - half if rho > 0 else hi + half, step
    )
    if moved is None:
        return None
    span = _span(*moved[1], step)
    return _both(
        _cat(moved[0], f", which shrinks the shortfall (rho {rho:+.2f})"),
        _header(f"# Widening, stated: {name} {span} because P2 fires in every draw at {now}."),
        ", and ",
    )


def _raise_by(age: float, last: float) -> float | None:
    """A ``<=`` selector's age raised by SELECTOR_STEP years, at most to the planning age
    (``last - 1``); None when it is there already."""
    new = min(age + SELECTOR_STEP, last - 1)
    return new if new > age else None


def _raise_text(c: str, age: float, last: float) -> Said:
    """The selector ``c`` raised by SELECTOR_STEP years (to the planning age at most), or
    deleted: two options, or the deletion alone when it is at the planning age already."""
    new = _raise_by(age, last)
    delete = _do("delete it", _del_op(c))
    if new is None:
        return delete
    if new == age + SELECTOR_STEP:
        text = f"raise its age by {SELECTOR_STEP} years (to birth_year + {new:g})"
        return _either(_do(text, _age_op(c, new)), delete, sep=" or ")
    text = (
        f"raise its age from {age:g} to {new:g} (the planning age: at {last:g} every draw "
        "counts as running out)"
    )
    return _either(_do(text, _age_op(c, new)), delete, sep=", or ")


def _move_fire_high(ctx: _Ctx) -> str:
    run, kd = ctx.run, ctx.defn.key_dial
    head = ctx.head()
    here = _p([r["dial"] for r in ctx.hits()], 50)
    if run.slot == "P3":
        bad = _rate([r for r in run.rows if r["dial"] is not None], lambda r: kd.is_bad(r["dial"]))
        where = f"{_pct(bad or 0)} of draws sit {ctx.side()}; hits p50 {_g(here)}"
        moved = run.helper and _band_on_helper(run, kd, run.helper, kd.near_miss)
        if moved:
            return _cat(f"{head}: the near miss must not fire ({where}); ", moved)
        return _do(
            f"{head}: the near miss must not fire ({where}); derive {ctx.defn.code} {run.cell} "
            "P3 with overwrite",
            {"op": "derive", "slot": "P3", "overwrite": True},
        )
    if run.slot != "P2":
        closer = _closer(run, kd, here)
        if closer:
            return _cat(
                f"{head}: ", closer[0], f", closer to {kd.line:g}, so fewer draws sit past it"
            )
        return _stop(
            f"{head}: {kd.expr} cannot get closer to {kd.line:g}: stop rule 3, report it to the "
            "owner"
        )
    last = _last_age(run)
    sel = _selector(run.constraints())
    sel = sel if sel and sel[1] in ("<=", "<") else None
    near = here is not None and abs(here - kd.line) <= NEXT_TO_LINE * abs(kd.line) + 1e-9
    if sel and near:
        c, _op, age = sel
        return _cat(
            f"{head} with {kd.expr} already next to {kd.line:g} (hits p50 {_g(here)}): the "
            f'outcome selector "{c}" forces the shortfall; ',
            _raise_text(c, age, last),
        )
    options = []
    closer = _closer(run, kd, here)
    if closer:
        options.append(_cat(closer[0], f", closer to {kd.line:g}"))
    if sel and _raise_by(sel[2], last) is not None:
        new = _raise_by(sel[2], last)
        text = f'raise its age from {sel[2]:g} to {new:g} in "{sel[0]}"'
        options.append(_do(text, _age_op(sel[0], new)))
    feeder = _outcome_feeder(run)
    if feeder:
        options.append(feeder)
    if not options:
        return _stop(
            f"{head}: P2 must be borderline, and neither {kd.expr} nor another drawn helper "
            "can move the shortfall: stop rule 3, report fire_rate to the owner"
        )
    lead = f"{head}: P2 must be borderline"
    if not closer:
        lead += f" and {run.helper or kd.expr} cannot get closer to {kd.line:g}"
    return _cat(f"{lead}; ", _either(*options[:2]))


def _move_fire(ctx: _Ctx) -> str:
    return _move_fire_low(ctx) if "min" in ctx.check else _move_fire_high(ctx)


def _move_hidden_fire(ctx: _Ctx) -> str:
    cell, code = ctx.run.cell, ctx.defn.code
    return _do(
        f"{ctx.head()}: P8 is built by build from {cell}_P1.yaml with its P8 field hidden; "
        f"measure {code}/{cell}_P1.yaml as P1 and repair it there, then build {code}",
        {"op": "measure", "path": f"{code}/{cell}_P1.yaml", "slot": "P1"},
    )


LASTS = "median_depletion_year() > planning_year"


def _move_outcome(ctx: _Ctx) -> str:
    run, kd = ctx.run, ctx.defn.key_dial
    head = f"{ctx.head()}: the near miss must last"
    options = []
    if not any(_flat(c) == _flat(LASTS) for c in run.constraints()):
        options.append(_do(f"add the constraint {LASTS}", _add_op(LASTS)))
    moved = run.helper and _nudge(run, kd, run.helper, "healthy")
    if moved:
        options.append(_cat(moved[0], ", further on the healthy side"))
    if not options:
        return _stop(
            f"{head}, and the candidate already holds {LASTS}: stop rule 3, report "
            "outcome_rate to the owner"
        )
    return _cat(f"{head}; ", _either(*options))


def _move_needs_data(ctx: _Ctx) -> str:
    run, defn = ctx.run, ctx.defn
    field_ = defn.p8_field(run.cell)
    head, cell = ctx.head(), run.cell
    if field_ not in rules.fields_read(defn, run.engine):
        return _stop(
            f"{head}: the hidden field {field_} does not decide the claim: the cause must read "
            f"{field_} (slots.P8 or cell_options.p8): stop rule 3, report it to the owner"
        )
    if (run.params.get("fields") or {}).get(field_) != {"missing": True}:
        return _do(
            f"{head}: this is not a built P8; build {defn.code} makes {defn.code}-8-{cell} from "
            f"{cell}_P1.yaml by hiding {field_}: measure {defn.code}/{cell}_P1.yaml as P1 instead",
            {"op": "measure", "path": f"{defn.code}/{cell}_P1.yaml", "slot": "P1"},
        )
    return _stop(
        f"{head}: the hidden field {field_} does not decide the claim in every draw: the "
        f"cause must read {field_}: stop rule 3, report it to the owner"
    )


def _move_partner(ctx: _Ctx) -> str:
    run = ctx.run
    partner = run.defs[ctx.report["partner"]]
    kd = partner.key_dial
    helper = _feeder_for(run, partner)
    moved = helper and _helper_range(run, kd, helper, "bad")
    p1 = f"{partner.code}/{run.cell}_P1.yaml"
    if moved:
        how = moved[0]
    elif helper:
        how = _do(
            f"set {helper} to its range in {p1} ({partner.code}'s bad side)",
            {"op": "copy", "name": helper, "from": p1},
        )
    else:
        how = _do(
            f"copy the helper on the KEY DIAL line of {p1} into this file with its range "
            f"({partner.code}'s bad side)",
            {"op": "copy", "name": None, "from": p1},
        )
    return _cat(f"{ctx.head()}: the composite needs {partner.code} too; ", how)


# ---------------------------------------------------------------- checker leaks


def _leaf(params: dict, name: str):
    return (params.get("helpers") or {}).get(name, (params.get("fields") or {}).get(name))


def _parse_value(text: str):
    low = text.strip().lower()
    if low in ("true", "false"):
        return low == "true"
    try:
        return float(text.replace(",", ""))
    except ValueError:
        return text.strip()


def _compare(expr: str) -> tuple[str, str, float] | None:
    """``(expression, op, number)`` of a constraint ``expression op number`` (spaces dropped;
    a number first is flipped), else None."""
    try:
        node = ast.parse(str(expr), mode="eval").body
    except SyntaxError:
        return None
    if not isinstance(node, ast.Compare) or len(node.ops) != 1:
        return None
    op = _OPS.get(type(node.ops[0]))
    left, right = node.left, node.comparators[0]
    lc, rc = _const(left), _const(right)
    if op is None or (lc is None) == (rc is None):
        return None
    if rc is not None:
        return _flat(ast.unparse(left)), op, rc
    return _flat(ast.unparse(right)), _FLIP[op], lc


def _holds_already(params: dict, constraints: list[str], edit: str) -> bool:
    """True when the candidate already holds a quiet-keeping edit: a field or helper fixed at
    the value, drawn inside the range, or a constraint at least as tight."""
    m = re.match(r"^fix (\w+) at (.+)$", edit)
    if m:
        leaf, want = _leaf(params, m.group(1)), _parse_value(m.group(2))
        got = leaf.get("fixed") if isinstance(leaf, dict) and "fixed" in leaf else leaf
        if isinstance(want, float) and isinstance(got, int | float) and not isinstance(got, bool):
            return float(got) == want
        return got == want
    m = re.match(r"^draw (\w+) from (-?[\d.,]+)(?:-| to )(-?[\d.,]+)$", edit)
    if m:
        info = _drawn(params, m.group(1))
        lo, hi = _parse_value(m.group(2)), _parse_value(m.group(3))
        return info is not None and lo <= info["lo"] and info["hi"] <= hi
    m = re.match(r"^add the constraint (.+)$", edit)
    if m:
        want = _compare(m.group(1))
        for c in constraints:
            if _flat(c) == _flat(m.group(1)):
                return True
            got = _compare(c)
            if want is None or got is None or got[0] != want[0]:
                continue
            if want[1] in ("<", "<=") and got[1] in ("<", "<="):
                if got[2] < want[2] or (got[2] == want[2] and (got[1] == "<" or want[1] == "<=")):
                    return True
            if want[1] in (">", ">=") and got[1] in (">", ">="):
                if got[2] > want[2] or (got[2] == want[2] and (got[1] == ">" or want[1] == ">=")):
                    return True
    return False


def _contradicts(constraints: list[str], expr: str) -> str | None:
    """The candidate's constraint that leaves no value ``expr`` allows: both compare the same
    expression with a number, from opposite sides, with no overlap (the ``ss_bridge`` quiet
    rule ``ss_age >= 66`` against a cause ``ss_age < 64``). None when there is none."""
    want = _compare(expr)
    if want is None:
        return None
    for c in constraints:
        got = _compare(c)
        if got is None or got[0] != want[0]:
            continue
        lows = [x for x in (want, got) if x[1] in (">", ">=")]
        highs = [x for x in (want, got) if x[1] in ("<", "<=")]
        if len(lows) != 1 or len(highs) != 1:
            continue
        (_e, lop, lv), (_e2, hop, hv) = lows[0], highs[0]
        if hv < lv or (hv == lv and (lop == ">" or hop == "<")):
            return c
    return None


def _quiet_options(run: _Run, test: str) -> tuple[list[str], list[str]]:
    """(the catalog's quiet-keeping edits for a checker test the candidate does not hold yet,
    the ones it holds already)."""
    status = _leaf(run.params, "filing_status")
    status = status.get("fixed") if isinstance(status, dict) else status
    magi = MAGI_CAP.get(str(status), MAGI_CAP["single"])
    todo, done = [], []
    for edit in CHECKER_QUIET.get(test, ()):
        edit = edit.format(magi=magi)
        (done if _holds_already(run.params, run.constraints(), edit) else todo).append(edit)
    return todo, done


_SLICES = ((0.0, 0.5), (0.5, 1.0), (0.0, 0.75), (0.25, 1.0))  # parts of a range to keep
QUIET_ROWS = 10  # accepted draws that must already hold a quiet edit to judge it
QUIET_KEEP = 0.8  # a quiet edit whose draws fire this share of the overall rate is no help


def _quiet_share(run: _Run, test: str, edit: str) -> tuple[float | None, int]:
    """``(rate, n)``: how often ``test`` fires among the ``n`` accepted draws that already
    satisfy a catalog quiet edit (``fix annuity_ok at false``: the draws with annuity_ok
    false); the rate is None when n is under QUIET_ROWS (or the edit is not one it reads). An
    early claim keeps income_floor_gap firing with annuity_ok false, since that test's fix
    delays the claim to 70 first."""
    rows = [r for r in run.rows if "leaks" in r]
    m = re.match(r"^fix (\w+) at (.+)$", edit)
    d = re.match(r"^draw (\w+) from (-?[\d.,]+)(?:-| to )(-?[\d.,]+)$", edit)
    c = re.match(r"^add the constraint (.+)$", edit)
    if m:
        want = _parse_value(m.group(2))

        def holds(r):
            got = r["rec"].get(m.group(1), (r.get("helpers") or {}).get(m.group(1)))
            if isinstance(want, float) and isinstance(got, int | float):
                return not isinstance(got, bool) and float(got) == want
            return got == want
    elif d:
        lo, hi = _parse_value(d.group(2)), _parse_value(d.group(3))

        def holds(r):
            v = _row_value(r, d.group(1))
            return v is not None and lo <= v <= hi
    elif c:

        def holds(r):
            return _holds(c.group(1), r["rec"])
    else:
        return None, len(rows)
    inside = [test in r["leaks"] for r in rows if holds(r)]
    return (sum(inside) / len(inside) if len(inside) >= QUIET_ROWS else None), len(inside)


def _row_value(r: dict, name: str):
    v = r["helpers"].get(name) if name in (r.get("helpers") or {}) else r["rec"].get(name)
    return feeders._number(v)


def _quiet_slice(run: _Run, test: str, most: float):
    """The household slice where a leaking test is quietest, from the accepted draws: for each
    drawn helper or field but the key helper, its lower or upper half or three quarters, kept
    when it holds 30% of the draws or more; the one where ``test`` fires least, if under 80%
    of ``most``. ``("draw X from A-B (now C-D) ...", rate)`` or None."""
    rows = [r for r in run.rows if "leaks" in r]
    if len(rows) < 20:
        return None
    best = None
    for name, info in _try(feeders.drawn, run.params, True, default={}).items():
        if name == run.helper or info["lo"] == info["hi"]:
            continue
        pairs = [(_row_value(r, name), test in r["leaks"]) for r in rows]
        pairs = [(x, hit) for x, hit in pairs if x is not None]
        step, lo, hi = _step(info), info["lo"], info["hi"]
        for a, b in _SLICES:
            nlo = _snap(lo + a * (hi - lo), step, round)
            nhi = _snap(lo + b * (hi - lo), step, round)
            inside = [hit for x, hit in pairs if nlo <= x <= nhi]
            if len(inside) < 0.3 * len(rows):
                continue
            rate = sum(inside) / len(inside)
            if best is None or rate < best[0]:
                best = (rate, name, nlo, nhi, info, step)
    if best is None or best[0] >= 0.8 * most:
        return None
    rate, name, nlo, nhi, info, step = best
    span = _span(nlo, nhi, step)
    draw = _do(
        f"draw {name} from {span} (now {_span(info['lo'], info['hi'])}), where {test} fires in "
        f"{_pct(rate)} of draws",
        _set_op(name, info, nlo, nhi, step),
    )
    return _both(draw, _narrowing_line(name, span, test, "fires less there"), ", and "), rate


def _move_leak(ctx: _Ctx) -> str:
    leak = ctx.check["check"].split(":", 1)[1]
    head = f"{leak} fires {_pct(ctx.check['value'])} (max {_pct(ctx.check['max'])})"
    other = next((d for d in ctx.run.defs.values() if d.id == leak), None)
    stop = f"stop rule 3, report {leak} {_pct(ctx.check['value'])} to the owner"
    held = ctx.run.constraints()
    if other is None:
        todo, done = _quiet_options(ctx.run, leak)
        most = ctx.check["value"]
        shares = {t: _quiet_share(ctx.run, leak, t) for t in todo}
        rows = sum("leaks" in r for r in ctx.run.rows)
        adds = [t for t in todo if t.startswith("add the constraint")]
        blocked = {t: _contradicts(held, t[len("add the constraint ") :]) for t in adds}
        idle = [  # draws that hold it fire as often; a constraint (almost) no draw holds
            t
            for t in todo
            if (shares[t][0] is not None and shares[t][0] >= QUIET_KEEP * most)
            or (
                t in adds
                and blocked[t] is None
                and rows >= QUIET_ROWS
                and shares[t][1] < QUIET_ROWS
            )
        ]
        todo = [t for t in todo if t not in idle]
        adds = [t for t in adds if t not in idle]
        edits = [
            _quiet_said(ctx.run.params, t) for t in todo if not t.startswith("add the constraint")
        ]
        sliced = _quiet_slice(ctx.run, leak, ctx.check["value"])
        edits += [sliced[0]] if sliced else []
        edits += [_quiet_said(ctx.run.params, t) for t in adds if blocked[t] is None]
        if edits:
            return _cat(f"{head}: ", _either(*edits[:2]))
        clash = next(((t, c) for t, c in blocked.items() if c is not None), None)
        if clash:
            rule = clash[0][len("add the constraint ") :]
            return _stop(f'{head}: its quiet rule {rule} contradicts "{clash[1]}": {stop}')
        if done:
            return _stop(f"{head}: the candidate already holds {'; '.join(done)}: {stop}")
        if idle:
            why = "; ".join(
                f"{t} (the draws that hold it fire it in {_pct(shares[t][0])})"
                if shares[t][0] is not None
                else f"{t} (only {shares[t][1]} of {rows} draws hold it)"
                for t in idle
            )
            return _stop(f"{head}: the catalog's edits leave it firing here: {why}: {stop}")
        if leak in CHECKER_QUIET:
            return _stop(
                f"{head}: the catalog keeps {leak} quiet only as a label secondary: {stop}"
            )
        return _stop(f"{head}: the catalog lists no edit that keeps {leak} quiet: {stop}")
    have = {_flat(c) for c in held}
    missing = [c for c in other.isolation if _flat(c) not in have and not _contradicts(held, c)]
    add = (
        _do(
            f"add {other.code}'s isolation as constraints: " + "; ".join(f'"{c}"' for c in missing),
            *[_add_op(c) for c in missing],
        )
        if missing
        else None
    )
    move = _hold_healthy(ctx.run, other, ctx.run.rows)
    options = [o for o in (move, add) if o]
    if not options:
        kd = other.key_dial
        hold = f"{kd.expr} {'>=' if kd.bad_side == 'below' else '<='} {kd.healthy:g}"
        clash = _contradicts(held, hold)
        if clash:
            quoted = f'"{clash}"'
            return _stop(f"{head}: {other.code}'s isolation {hold} contradicts {quoted}: {stop}")
        if not any(_flat(c) == _flat(hold) for c in held):
            return _do(f"{head}: add the constraint {hold}", _add_op(hold))
        return _stop(f"{head}: the candidate already holds {other.code}'s isolation: {stop}")
    return _cat(f"{head}: ", _either(*options))


# ---------------------------------------------------------------- levels and the twin

UP_ON_BAD = frozenset({"median_shortfall", "shortfall_amount"})  # metrics the bad side raises


def _move_level(ctx: _Ctx) -> str:
    run, kd = ctx.run, ctx.defn.key_dial
    c = ctx.check
    v, lo, hi = c["value"], c.get("min"), c.get("max")
    name = c["check"].split(":", 1)[1]
    metric = name.split(".", 1)[0]
    if v is None:
        if metric == "depletion_age":
            return _cat(f"{name} has no value (no draw runs out): ", _to_bad(ctx))
        return _stop(f"{name} has no value on any draw: stop rule 3, report the level to the owner")
    bound, verb = (lo, "raise") if lo is not None and v < lo else (hi, "lower")
    toward = "bad" if (verb == "raise") == (metric in UP_ON_BAD) else "healthy"
    head = f"{name} = {_g(v)} is outside its level ({'min' if verb == 'raise' else 'max'} "
    head += f"{_g(bound)}): to {verb} it"
    moved = run.helper and _nudge(run, kd, run.helper, toward, stay_bad=run.slot != "P3")
    if moved:
        return _cat(f"{head}, ", moved[0], f", a tenth of its width toward the {toward} side")
    pinned = toward == "bad" and _pinned(run, kd, run.helper)
    if pinned:
        return _stop(f"{name} = {_g(v)} is outside its level, and {pinned}: stop rule 3")
    return _stop(f"{name} = {_g(v)} is outside its level and no key helper moves it: stop rule 3")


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
        exprs = [c for d in named for c in d.isolation]
        iso = "; ".join(f'"{c}"' for c in exprs)
        who = " and ".join(d.code for d in named)
        move = _hold_healthy(ctx.run, named[0], ctx.run.rows)
        add = _do(f"add the constraints {iso}", *[_add_op(c) for c in exprs])
        first = _either(move, add) if move else add
        return _cat(f"{head}: {who}'s cause holds there too; ", first)
    return _stop(
        f"{head}: something besides {ctx.defn.key_dial.expr} drives the shortfall (the twin "
        "has no outcome selector): stop rule 3, report twin_outcome_rate to the owner"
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
    if flat in {_flat(x) for x in run.defn.cause}:  # a cause the template also has as a guard
        return "cause", None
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


def _keeps_healthy(other: Definition, c: str) -> bool:
    """True when constraint ``c`` holds ``other``'s key dial on its healthy side (its
    isolation, or a comparison of its dial that excludes the bad side)."""
    if _flat(c) in {_flat(x) for x in other.isolation}:
        return True
    kd = other.key_dial
    t = _threshold(c, kd.expr)
    if t is None:
        return False
    op, x = t
    if kd.bad_side == "below":
        return op in (">", ">=") and x >= kd.line
    return op in ("<", "<=") and x <= kd.line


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


def _bad_share(run: _Run) -> float | None:
    kd = run.defn.key_dial
    vals = _dial_values(run, kd)
    return sum(kd.is_bad(v) for v in vals) / len(vals) if vals else None


def _passing_band(run: _Run, name: str, info: dict, c: str, params=None):
    """``(lo, hi)`` of the helper's draws that pass ``c`` (``feeders.passing_band``, rounded
    outward to the helper's step and kept inside its range), or None."""
    band = _try(feeders.passing_band, params or run.params, name, c)
    if band is None:
        return None
    step = _step(info)
    lo = max(_snap(band[0], step, math.floor), info["lo"])
    hi = min(_snap(band[1], step, math.ceil), info["hi"])
    return (lo, hi) if lo <= hi else None


def _passing(run: _Run, name: str, info: dict, c: str) -> str:
    """'A-B', where the helper's draws pass ``c``, or ''."""
    band = _passing_band(run, name, info, c)
    return "" if band is None else _span(band[0], band[1], _step(info))


def _narrowing_line(name: str, span: str, c: str, why: str = "rejects the rest") -> Said:
    return _header(f"# Narrowing, stated: {name} {span} because '{c}' {why}.")


def _draw_said(name: str, info: dict, band: tuple[float, float], step: float, tail: str = ""):
    """``draw <name> from A-B<tail>`` with its set op (the band as the text writes it)."""
    span = _span(band[0], band[1], step)
    return _do(f"draw {name} from {span}{tail}", _set_op(name, info, band[0], band[1], step))


def _pass_rate(params: dict, c: str, n: int = 200) -> float:
    vals = [v for v in _try(feeders.series, params, c, n, default=[]) if v is not None]
    return sum(vals) / len(vals) if vals else 0.0


def _fixed_culprit(run: _Run, c: str):
    """A helper fixed at a number where (almost) no draw passes ``c``: ``feeders`` cannot see
    it (it does not vary), so each fixed numeric helper is drawn below it and above it
    (``_windows`` with sides) and kept when the constraint then passes at least
    ACCEPTANCE_MIN of the draws and three times as often. ``(helper, value, (lo, hi), step,
    key)``: the band where it passes, and whether the helper drives the key dial; or None."""
    rate = _pass_rate(run.params, c)
    floor = COMMON_TARGETS["acceptance_min"]
    if rate >= floor:
        return None
    for name in run.params.get("helpers") or {}:
        info = _drawn(run.params, name)
        if info is None or info["kind"] != "fixed":
            continue
        for window in _windows(info, sides=True):
            probe = _probe(run.params, name, window)
            if _pass_rate(probe, c) < max(floor, 3 * rate):
                continue
            wide = _drawn(probe, name)
            band = _passing_band(run, name, wide, c, probe)
            if band is not None:
                top = _try(feeders.key_helper, probe, run.defn.key_dial.expr)
                key = name == run.helper or (top is not None and top["helper"] == name)
                return name, info["lo"], band, _step(wide), key
    return None


def _culprit_move(ctx: _Ctx, head: str, c: str) -> str | None:
    """The acceptance move when a fixed helper, not the constraint, is what no draw passes."""
    run = ctx.run
    found = _fixed_culprit(run, c)
    if found is None:
        return None
    name, v, (lo, hi), step, key = found
    span = _span(lo, hi, step)
    lead = f"{head}: {name} is fixed at {_g(v)}, where no draw passes it; it passes at {span}"
    if key and run.slot in ("P2", "P3"):
        return _do(
            f"{lead}, which moves the key dial off the {run.slot} band: derive "
            f"{ctx.defn.code} {run.cell} {run.slot} with overwrite names the alternative",
            {"op": "derive", "slot": run.slot, "overwrite": True},
        )
    kd = ctx.defn.key_dial
    bad = [
        kd.is_bad(v)
        for v in _try(feeders.series, _probe(run.params, name, (lo, hi)), kd.expr, default=[])
        if v is not None
    ]
    if key and bad and sum(bad) < 0.5 * len(bad):  # P1's key dial would leave its bad side
        return _do(
            f"{lead}, where {kd.expr} leaves its bad side ({ctx.side()}): delete the constraint",
            _del_op(c),
        )
    wide = _drawn(_probe(run.params, name, (lo, hi)), name)  # how the probe drew it
    return _cat(f"{lead}: ", _draw_said(name, wide, (lo, hi), step))


def _narrowing(run: _Run, c: str, n: int = 1000):
    """The household slice where a selector passes most often: over ``n`` unconstrained draws,
    the drawn helper or field (not the key helper) whose passing draws' 5th-95th percentile
    band, at most 80% of its range, lifts the pass rate most (at least 1.5 times).
    ``(name, lo, hi, lift, info)`` or None."""
    ok = _try(feeders.series, run.params, c, n, default=[])
    passed = [v for v in ok if v is not None]
    if sum(passed) < MIN_HITS:
        return None
    base = sum(passed) / len(passed)
    best = None
    for name, info in _try(feeders.drawn, run.params, True, default={}).items():
        if name == run.helper or info["lo"] == info["hi"]:
            continue
        hv = _try(feeders.helper_values, run.params, name, n, default=[])
        xs = [x for x, p in zip(hv, ok, strict=False) if x is not None and p]
        if len(xs) < MIN_HITS:
            continue
        step = _step(info)
        lo = max(info["lo"], _snap(float(np.percentile(xs, 5)), step, math.floor))
        hi = min(info["hi"], _snap(float(np.percentile(xs, 95)), step, math.ceil))
        if hi - lo > 0.8 * (info["hi"] - info["lo"]):
            continue
        inside = [
            p
            for x, p in zip(hv, ok, strict=False)
            if x is not None and p is not None and lo <= x <= hi
        ]
        if not inside:
            continue
        lift = (sum(inside) / len(inside)) / base
        if lift >= 1.5 and (best is None or lift > best[3]):
            best = (name, lo, hi, lift, info)
    return best


def _second_line(run: _Run, c: str) -> str:
    """An isolation constraint on another scenario's second line, not its key dial (ES's
    ``savings_need_ratio() <= 0.42`` while ``spending_ratio()`` is ES's dial): where the
    helper or field that feeds it most passes it, stated as a narrowing; a stop when that is
    the key helper, or a slice under NARROW_SLICE of its range."""
    fed = _feeds(run, c)
    if fed is None or fed[0] == run.helper:
        why = "only the key dial helper feeds it" if fed else "no drawn helper or field feeds it"
        return _stop(f"{why}: stop rule 3, report it to the owner")
    name, info = fed
    now = _span(info["lo"], info["hi"])
    band = _passing_band(run, name, info, c)
    if band is None:
        return _stop(
            f"{name} feeds it, draws {now} and never passes it: stop rule 3, report it to the owner"
        )
    passes = _span(band[0], band[1], _step(info))
    share = (band[1] - band[0]) / (info["hi"] - info["lo"]) if info["hi"] > info["lo"] else 1.0
    if share < NARROW_SLICE:
        return _stop(
            f"{name} feeds it, draws {now} and passes it only at {passes} ({_pct(share)} of its "
            "range): stop rule 3, report it to the owner"
        )
    return _cat(
        f"{name} feeds it, draws {now}, passes it at {passes}: ",
        _both(_draw_said(name, info, band, _step(info)), _narrowing_line(name, passes, c)),
    )


def _goes(run: _Run, kd: KeyDial, helper: str, new: tuple[float, float], toward: str) -> bool:
    """True when the helper's new range moves ``kd``'s dial toward ``toward`` (``bad`` or
    ``healthy``), judged by its midpoint and the fit's slope."""
    info, slope = _drawn(run.params, helper), _slope(run, kd, helper)
    if info is None or not slope:
        return False
    delta = slope * (sum(new) - info["lo"] - info["hi"]) / 2
    up = (toward == "healthy") == (kd.bad_side == "below")
    return delta > 0 if up else delta < 0


def _move_acceptance(ctx: _Ctx) -> str:
    """Which constraint rejects most draws, what it is, which helper feeds it and the edit."""
    run, kd = ctx.run, ctx.defn.key_dial
    worst = sorted(run.failures.items(), key=lambda kv: -kv[1])
    if not worst:
        return _stop(
            f"{ctx.head()}: no constraint rejects a draw, so the leaves themselves fail to "
            "sample: stop rule 3, report acceptance to the owner"
        )
    c, k = worst[0]
    kind, other = _classify(run, c)
    head = f'{ctx.head()}: "{c}" rejects {_pct(k / run.attempts)}'
    bad = _bad_share(run)
    healthy_dial = bad is not None and bad < 0.5
    p50 = _p(_dial_values(run, kd), 50)
    sits = f"{kd.expr} sits on the healthy side (p50 {_g(p50)}; bad {ctx.side()})"
    if kind == "guard":
        return _do(
            f"{head}: it guards {run.helper}, the key dial helper you moved: delete it", _del_op(c)
        )
    if kind in ("selector", "cause") and (healthy_dial or kind == "cause"):
        what = "outcome selector" if kind == "selector" else f"{ctx.defn.code} cause"
        if healthy_dial and run.slot == "P3":
            return _do(
                f"{head} ({what}): P3's {kd.expr} belongs on the healthy side: delete it",
                _del_op(c),
            )
        if healthy_dial:
            to_bad = _to_bad(ctx)
            if "stop rule 3" in to_bad:
                return _cat(f"{head} ({what}): ", to_bad)
            return _cat(f"{head} ({what}) because {sits}: first ", to_bad)
        fed = _feeds(run, c)
        if fed:
            name, info = fed
            band = _passing_band(run, name, info, c)
            now = _span(info["lo"], info["hi"])
            if band is None:
                return _cat(f"{head} ({what}): {name} feeds it and draws {now}: ", _to_bad(ctx))
            passes = _span(band[0], band[1], _step(info))
            edit = _draw_said(name, info, band, _step(info))
            if name != run.helper:
                edit = _both(edit, _narrowing_line(name, passes, c))
            return _cat(
                f"{head} ({what}): {name} feeds it, draws {now}, passes it at {passes}: ", edit
            )
        return _cat(f"{head} ({what}): ", _to_bad(ctx))
    if kind == "selector":
        return _cat(f"{head} (outcome selector): ", _selector_move(run, c))
    if kind == "partner" and run.slot == "P7" and _keeps_healthy(other, c):
        return _do(
            f"{head} ({other.code} isolation): the composite needs {other.code}'s cause: delete it",
            _del_op(c),
        )
    if kind in ("isolation", "partner"):
        toward = "healthy" if kind == "isolation" else "bad"
        okd = other.key_dial
        label = f"{other.code} isolation" if kind == "isolation" else f"{other.code} cause"
        side = "its healthy side" if kind == "isolation" else "its bad side"
        if kind == "isolation" and _flat(okd.expr) not in _flat(c):
            return _cat(f"{head} ({label}): ", _second_line(run, c))
        helper = _feeder_for(run, other)
        if helper is None:
            fed = _feeds(run, c)
            helper = fed[0] if fed else None
        moved = helper and _helper_range(run, okd, helper, toward)
        if moved and not _goes(run, okd, helper, moved[1], toward):
            moved = None  # placing the range at the edge would move it the other way
        if moved:
            return _cat(f"{head} ({label}): ", moved[0], f", {side}")
        return _stop(
            f"{head} ({label}): no drawn helper moves {okd.expr} to {side}: stop rule 3, "
            "report it to the owner"
        )
    house = f"{head} (household constraint)"
    fed = _feeds(run, c)
    band = _passing_band(run, fed[0], fed[1], c) if fed else None
    if _flat(c) in {_flat(x) for x in cell_bounds(run.cell, run.constraints())}:
        base = cells.base_cell(run.cell)
        if fed is None or band is None or fed[0] == run.helper:
            why = f"{fed[0]}, the key helper, feeds it" if fed else "no drawn helper feeds it"
            return _stop(
                f"{house}, the {base} cell's own bound, which no move deletes: {why}: stop "
                "rule 3, report it to the owner"
            )
        name, info = fed
        passes = _span(band[0], band[1], _step(info))
        return _cat(
            f"{house}, the {base} cell's own bound: {name} draws "
            f"{_span(info['lo'], info['hi'])} and passes it at {passes}: ",
            _both(_draw_said(name, info, band, _step(info)), _narrowing_line(name, passes, c)),
        )
    if band is None:
        culprit = _culprit_move(ctx, house, c)
        if culprit:
            return culprit
    if fed is None:
        return _do(f"{house}: no drawn helper or field feeds it: delete it", _del_op(c))
    name, info = fed
    now = _span(info["lo"], info["hi"])
    if band is None:
        return _do(f"{house}: {name} draws {now} and never passes it: delete it", _del_op(c))
    lo, hi = band
    passes = _span(lo, hi, _step(info))
    share = (hi - lo) / (info["hi"] - info["lo"]) if info["hi"] > info["lo"] else 1.0
    narrow = _both(_draw_said(name, info, band, _step(info)), _narrowing_line(name, passes, c))
    if share < NARROW_SLICE:
        return _either(
            _do(
                f"{house}: {name} draws {now} and passes it only at {passes} ({_pct(share)} of "
                f"its range): delete the constraint",
                _del_op(c),
            ),
            narrow,
        )
    return _cat(
        f"{house}: {name} draws {now} and passes it at {passes}: ",
        _either(narrow, _do("delete it", _del_op(c))),
    )


def rejection(
    params: dict,
    defn: Definition,
    defs: dict,
    cell: str,
    slot: str | None,
    guards: dict,
    failures: dict,
    attempts: int,
) -> dict | None:
    """The constraint that rejects most draws, as measure's acceptance move reads it, for the
    ``sample`` tool: ``{constraint, share, kind, of, feeder}`` (``kind``: guard, selector,
    cause, isolation, partner or household; ``of``: the other scenario's code; ``feeder``:
    the helper or field that feeds it most), or None without rejections."""
    if not failures or not attempts:
        return None
    run = _Run(defn, defs, cell, slot or "P1", None, params, guards=guards)  # type: ignore[arg-type]
    run.key = _key_helper(defn, cell, params)
    c, k = max(failures.items(), key=lambda kv: kv[1])
    kind, other = _classify(run, c)
    out = {"constraint": c, "share": _r(k / attempts), "kind": kind}
    if other is not None:
        out["of"] = other.code
    fed = _feeds(run, c)
    if fed:
        out["feeder"] = fed[0]
    return out


def _selector_move(run: _Run, c: str) -> str:
    """A selector that rejects most draws while the key dial is already bad: move its age to
    where the bad-dial draws run out. When they never run out: on P1 move the dial further by
    the margin; on P2, whose dial must stay next to the line, narrow the household to the
    slice where the selector passes (``_narrowing``, stated in the header), else raise its
    age by SELECTOR_STEP years (to the planning age at most) or delete it. A P1 dial already
    at its record field's edge (``_pinned``) gets that narrowing too, else a stop."""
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
        side = f"the draws with {kd.expr} {_ctx_side(kd)}"
        if run.slot == "P2" and m is not None:
            raise_ = _raise_text(c, float(m.group(3)), lasts if lasts is not None else 96.0)
            narrow = _narrowing(run, c)
            if narrow is None:
                return _cat(f"{side} last: ", raise_)
            name, lo, hi, lift, info = narrow
            span = _span(lo, hi, _step(info))
            now = f" (now {_span(info['lo'], info['hi'])})"
            draw = _draw_said(name, info, (lo, hi), _step(info), now)
            return _either(
                _cat(
                    f"{side} mostly last; it passes {lift:.1f}x as often at {name} {span}: ",
                    _both(draw, _narrowing_line(name, span, c, "passes there")),
                ),
                raise_,
            )
        ctx = _Ctx(run, {}, {"check": "acceptance", "value": 0, "min": 0})
        step = kd.margin() or 1.0
        shift = -step if kd.bad_side == "below" else step
        moved = _key_to_bad(ctx, shift=shift)
        if moved is not None:
            return _cat(f"{side} last: ", moved)
        side += f" last, and {_pinned(run, kd, run.helper)}"
        narrow = _narrowing(run, c) if m is not None else None
        if narrow is None:
            return _stop(
                f"{side}: no household slice passes it more often: {kd.expr} does not run "
                "this household short: stop rule 3, report it to the owner"
            )
        name, lo, hi, lift, info = narrow
        span = _span(lo, hi, _step(info))
        now = f" (now {_span(info['lo'], info['hi'])})"
        return _cat(
            f"{side}; it passes {lift:.1f}x as often at {name} {span}: ",
            _both(
                _draw_said(name, info, (lo, hi), _step(info), now),
                _narrowing_line(name, span, c, "passes there"),
            ),
        )
    op, n = m.group(1), float(m.group(3))
    new = math.ceil(age) if op in ("<=", "<") else math.floor(age)
    verb = "raise" if new > n else "lower"
    return _cat(
        f"draws with {kd.expr} {_ctx_side(kd)} run out at p50 age {_g(age)}: ",
        _either(
            _do(f"{verb} its age from {n:g} to {new:g}", _age_op(c, new)),
            _do("delete it", _del_op(c)),
            sep=", or ",
        ),
    )


def _ctx_side(kd: KeyDial) -> str:
    return f"{kd.bad_side} {kd.line:g}"


def _move_errors(ctx: _Ctx) -> str:
    first = ctx.run.errors[0] if ctx.run.errors else ""
    n = ctx.check["value"]
    engine = next((e for e in ctx.run.errors if e.startswith(ENGINE_FAULT)), None)
    if engine is not None:  # the engine breaks its protocol: no edit to the candidate helps
        return _stop(
            f"{_short(engine, 160)} on {n} draws: the candidate is not at fault; fix the engine "
            "SCENARIO_KIT_ENGINE names (DESIGN.md, Engine protocol) or report it to the owner",
            None,
        )
    return _stop(
        f"{n} draws cannot be evaluated ({_short(first, 110)}): fix the fields or "
        "expressions it names",
        None,
    )


def _move_sample(ctx: _Ctx) -> str:
    why = _short(str(ctx.check["value"]), 140)
    return _stop(f"the candidate cannot be sampled ({why}): fix the range spec", None)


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


def _edits(move) -> list:
    """A move's options (``Said.options``), each stop's reason set to the move's text. A move
    that carries no edits is one stop with no rule: it names no edit code can make."""
    options = _opts(move) or [[{"op": "stop", "rule": None}]]
    out = [[dict(op) for op in option] for option in options]
    for option in out:
        for op in option:
            if op["op"] == "stop" and not op.get("reason"):
                op["reason"] = str(move)
    return out


def _moves(run: _Run, report: dict, checks: list[dict]) -> tuple[list[str], list[list]]:
    """``(next_moves, next_edits)``: each failed check's move text, and the same move's edits
    (``_edits``), one entry per move in the same order."""
    out: list[str] = []
    edits: list[list] = []
    for check in checks:
        fn = MOVES.get(check["check"].split(":", 1)[0])
        if fn is None:
            continue
        try:
            move = fn(_Ctx(run, report, check))
        except Exception as e:  # noqa: BLE001 - a move that cannot be written names the check
            move = _stop(
                f"{check['check']} failed; no move could be written ({type(e).__name__})", None
            )
        if move and move not in out:
            out.append(str(move))
            edits.append(_edits(move))
    return out[:MAX_MOVES], edits[:MAX_MOVES]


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
    all_edits: bool = False,
) -> dict:
    """The harness report for one candidate (a record_params path or dict) in one slot.

    ``code`` and ``cell`` default to the candidate's permutation (``LB-1-WS``) or its workspace
    path (``work/LB/WS_P1.yaml``). ``draws`` records are drawn per seed; the engine (default
    ``load_engine()``) is used only through the Engine protocol. ``definitions`` is a mapping
    code -> Definition or an iterable of them (default ``definition.load_all()``); every other
    definition is a leak test. Same arguments, same report. Raises ValueError for a slot the
    harness does not measure, an unknown code or cell, or a candidate that cannot be read;
    a candidate that cannot be sampled comes back as a failed report.

    The report is trimmed under MAX_CHARS (``_fit``), which can leave out the edits of every
    move after the first; ``all_edits`` returns the same report with every move's edits
    (``next_edits`` as long as ``next_moves``), which ``tools.measure`` saves."""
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
    else:
        _REPORTS[key] = _measure(params, name, defn, defs, cell, slot, draws, seeds, engine, guards)
        while len(_REPORTS) > _CACHE_SIZE:
            _REPORTS.popitem(last=False)
    return _fit(copy.deepcopy(_REPORTS[key]), all_edits)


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
        move = _move_sample(_Ctx(run, report, check))
        report["next_moves"], report["next_edits"] = [str(move)], [_edits(move)]
        return report
    run.records = len(records)
    run.key = _key_helper(defn, cell, params)
    _measure_records(run, records)
    rows = run.rows
    report: dict = {**head, "status": "pass", "failed": [], "warnings": [], "next_moves": []}
    report["next_edits"] = []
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
    report["next_moves"], report["next_edits"] = _moves(run, report, failed)
    return {k: v for k, v in report.items() if v is not None}


def _fit(report: dict, all_edits: bool = False) -> dict:
    """Trim the report until its JSON is under MAX_CHARS: the edits of every move after the
    first (``next_edits`` keeps ``next_edits[0]``; ``all_edits`` puts the rest back after the
    trimming, for the report file ``tools.measure`` saves), then the metrics' p10 and p90,
    leaks past the top four, shorter later moves, fewer moves and warnings, then the metrics.
    ``next_moves[0]`` and its edits stay whole: its header line or range is the edit."""

    def size() -> int:
        return len(json.dumps(report))

    edits = report.get("next_edits") or []
    if size() >= MAX_CHARS and len(edits) > 1:
        report["next_edits"] = edits[:1]
    if size() >= MAX_CHARS and "metrics" in report:
        report["metrics"] = {
            k: {s: v for s, v in st.items() if s in ("rate", "p50")}
            for k, st in report["metrics"].items()
        }
    for key in ("leaks", "rides_along"):
        if size() >= MAX_CHARS and len(report.get(key) or {}) > 4:
            report[key] = dict(list(report[key].items())[:4])
    if size() >= MAX_CHARS:  # the first move is the edit to make: it is never cut
        moves = report["next_moves"]
        report["next_moves"] = moves[:1] + [_short(m, 220) for m in moves[1:]]
    while size() >= MAX_CHARS and len(report["next_moves"]) > 1:
        report["next_moves"].pop()
    while size() >= MAX_CHARS and report["warnings"]:
        report["warnings"].pop()
    if size() >= MAX_CHARS:
        report.pop("metrics", None)
    if "next_edits" in report:  # one entry per move left; the first is always whole
        report["next_edits"] = (edits if all_edits else report["next_edits"])[
            : len(report["next_moves"])
        ]
    return report


def quick_rates(
    params: dict, defn: Definition, engine: Engine | None = None, draws: int = 40, seeds=(1, 2)
) -> dict:
    """``{acceptance, fire, draws}`` of a candidate over a small sample, for derive's checks:
    ``draws`` records per seed (at most 20 attempts per record wanted), and the scenario's
    test (``rules.evaluate``) on each. ``fire`` is None when no draw passes the constraints."""
    engine = engine if engine is not None else load_engine()
    records, attempts = [], 0
    for seed in seeds:
        recs, att, _fails = sampler.sample(params, draws, int(seed), max_attempts=20 * draws)
        records += recs
        attempts += att
    fired = 0
    for values, hidden in records:
        try:
            fired += rules.evaluate(defn, values, hidden, engine)[0] is True
        except Exception:  # noqa: BLE001 - a draw the test cannot read does not fire
            continue
    return {
        "acceptance": _r(len(records) / attempts) if attempts else 0.0,
        "fire": _r(fired / len(records)) if records else None,
        "draws": len(records),
    }
