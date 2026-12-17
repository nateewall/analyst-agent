"""Which drawn helpers feed an expression: helper discovery for the harness's moves.

``feeders(candidate_params, expr)`` draws ``n`` records from the candidate with the light
checker's own sampler (``sampler.draw_once``, the draw ``sampler.sample`` makes, without the
constraint check: a draw a constraint rejects still counts, so a constraint that rejects every
draw can be traced) and ranks the candidate's drawn helpers (``uniform``, ``uniform_int``,
``choice``) by the Spearman rank correlation between the helper's draw and the expression's
value. A boolean expression (a constraint) counts as 0 or 1. The cell templates' computed dials
(``_dial_`` helpers written as an ``expr``, such as ``_dial_claim_age``, which ``ss_age``
reads) are ranked with them (``computed_dials``). Deterministic and cached.

The harness uses it to infer a cell's key-dial helper (``key_helper``), to name the helpers
behind a rejecting constraint or a leaking scenario, and to turn a target band of an
expression into a range of a helper (``helper_band``). See DESIGN.md, "Feeders".
"""

from __future__ import annotations

import json
import math
from collections import OrderedDict

import numpy as np

from benchmark.mccheck_lite import sampler

DRAWN = ("uniform", "uniform_int", "choice")
DIAL_PREFIX = "_dial_"  # the cell templates' dials (cells.DIAL_PREFIX)
KEY_RHO = 0.5  # a key-dial helper correlates at least this strongly with the dial
_CACHE_SIZE = 32
_DRAWS: OrderedDict = OrderedDict()  # (params json, n, seed) -> unconstrained draws
_SERIES: OrderedDict = OrderedDict()  # (params json, expr, n, seed) -> values per draw
_FEEDERS: OrderedDict = OrderedDict()  # (params json, expr, n, seed, fields) -> ranking


def _key(params: dict) -> str:
    return json.dumps(params, sort_keys=True, default=repr)


def _remember(cache: OrderedDict, key, value):
    cache[key] = value
    while len(cache) > _CACHE_SIZE:
        cache.popitem(last=False)
    return value


def _number(v) -> float | None:
    if isinstance(v, bool):
        return float(v)
    if isinstance(v, int | float) and math.isfinite(v):
        return float(v)
    return None


def drawn(params: dict, fields: bool = False) -> dict[str, dict]:
    """The candidate's drawn helpers (and with ``fields`` its drawn fields), name -> ``{kind,
    lo, hi, integer}``: ``lo`` and ``hi`` are the leaf's own range (a ``choice``'s smallest and
    largest option). A ``choice`` with a non-numeric option is left out."""
    out = {}
    sections = [params.get("helpers") or {}] + ([params.get("fields") or {}] if fields else [])
    for section in sections:
        for name, leaf in section.items():
            if not isinstance(leaf, dict):
                continue
            kind = next((k for k in DRAWN if k in leaf), None)
            if kind == "choice":
                opts = [_number(o) for o in leaf["choice"] or []]
                if not opts or any(o is None for o in opts):
                    continue
                lo, hi = min(opts), max(opts)
                integer = all(float(o).is_integer() for o in opts)
            elif kind is not None:
                lo, hi = (float(x) for x in leaf[kind])
                integer = kind == "uniform_int"
            else:
                continue
            out[name] = dict(kind=kind, lo=lo, hi=hi, integer=integer)
    return out


def computed_dials(params: dict, n: int = 200, seed: int = 1) -> dict[str, dict]:
    """The candidate's computed dials: helpers named ``_dial_...`` whose leaf is an ``expr``
    (the cell templates' ``_dial_claim_age``, which consumes no random draw), name -> ``{kind:
    "expr", lo, hi, integer}``: ``lo`` and ``hi`` the smallest and largest value over ``n``
    unconstrained draws, rounded outward to the dial's step. A dial that never computes to a
    number is left out. A candidate that overrides the dial with a drawn leaf lists it in
    ``drawn`` instead."""
    out = {}
    for name, leaf in (params.get("helpers") or {}).items():
        if not (str(name).startswith(DIAL_PREFIX) and isinstance(leaf, dict) and "expr" in leaf):
            continue
        vals = [v for v in helper_values(params, name, n, seed) if v is not None]
        if not vals:
            continue
        integer = all(float(v).is_integer() for v in vals)
        lo, hi = min(vals), max(vals)
        if not integer:
            step = resolution(lo, hi, False)
            lo = snap(math.floor(round(lo / step, 9)) * step, step)
            hi = snap(math.ceil(round(hi / step, 9)) * step, step)
        out[name] = dict(kind="expr", lo=float(lo), hi=float(hi), integer=integer)
    return out


def draws(params: dict, n: int = 200, seed: int = 1) -> list:
    """``n`` unconstrained draws ``(values, helpers, screen)``, as ``sampler.sample`` draws
    them before its constraint check (same generator, same order). Cached."""
    key = (_key(params), n, seed)
    if key in _DRAWS:
        _DRAWS.move_to_end(key)
        return _DRAWS[key]
    rng = np.random.default_rng(seed)
    out = [sampler.draw_once(params, rng) for _ in range(n)]
    return _remember(_DRAWS, key, out)


def value(expr: str, values: dict, hvals: dict, screen) -> float | None:
    """An expression (record fields, helpers, screen functions) on one draw, as a number
    (True/False as 1/0); None when it cannot be computed."""
    ns = sampler.Namespace(screen, values, hvals, set())
    try:
        return _number(eval(expr, {"__builtins__": {}}, ns))  # noqa: S307 - spec expressions
    except Exception:  # noqa: BLE001 - a draw the expression fails on is left out
        return None


def series(params: dict, expr: str, n: int = 200, seed: int = 1) -> list[float | None]:
    """The expression's value on each unconstrained draw. Cached."""
    key = (_key(params), expr, n, seed)
    if key in _SERIES:
        _SERIES.move_to_end(key)
        return _SERIES[key]
    out = [value(expr, v, h, s) for v, h, s in draws(params, n, seed)]
    return _remember(_SERIES, key, out)


def _draw_of(name: str, values: dict, hvals: dict) -> float | None:
    return _number(hvals[name] if name in hvals else values.get(name))


def helper_values(params: dict, name: str, n: int = 200, seed: int = 1) -> list[float | None]:
    """A helper's (or field's) draw on each unconstrained draw."""
    return [_draw_of(name, v, h) for v, h, _s in draws(params, n, seed)]


def _ranks(x: np.ndarray) -> np.ndarray:
    order = np.argsort(x, kind="mergesort")
    ranks = np.empty(len(x))
    ranks[order] = np.arange(len(x), dtype=float)
    _vals, inv, counts = np.unique(x, return_inverse=True, return_counts=True)
    return (np.bincount(inv, weights=ranks) / counts)[inv]


def spearman(x, y) -> float:
    """Spearman's rank correlation (ties averaged); 0 when either side does not vary."""
    a, b = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if len(a) < 3:
        return 0.0
    ra, rb = _ranks(a), _ranks(b)
    if ra.std() == 0 or rb.std() == 0:
        return 0.0
    return float(np.corrcoef(ra, rb)[0, 1])


def _pairs(params, name, expr, n, seed):
    xs, ys = [], []
    hv, ev = helper_values(params, name, n, seed), series(params, expr, n, seed)
    for x, y in zip(hv, ev, strict=True):
        if x is not None and y is not None:
            xs.append(x)
            ys.append(y)
    return xs, ys


def feeders(
    candidate_params: dict, expr: str, n: int = 200, seed: int = 1, fields: bool = False
) -> list[dict]:
    """The candidate's drawn helpers and computed dials ranked by ``|rho|``, the Spearman
    correlation between the helper's value and ``expr`` over ``n`` unconstrained draws:
    ``[{helper, rho, lo, hi, kind}]`` (``lo``, ``hi``: the helper's current range; a computed
    dial's kind is ``expr``, its range the one its draws span). ``fields`` adds the drawn
    record fields (``salary: {uniform: ...}``). Helpers that never vary with the expression
    come last with rho 0; on a tie a drawn helper comes first. Deterministic (same candidate,
    expression, n and seed, same list) and cached."""
    key = (_key(candidate_params), expr, n, seed, fields)
    if key in _FEEDERS:
        _FEEDERS.move_to_end(key)
        return [dict(f) for f in _FEEDERS[key]]
    out = []
    ranked = {**drawn(candidate_params, fields), **computed_dials(candidate_params, n, seed)}
    for name, info in ranked.items():
        xs, ys = _pairs(candidate_params, name, expr, n, seed)
        rho = spearman(xs, ys)
        out.append(
            dict(helper=name, rho=round(rho, 3), lo=info["lo"], hi=info["hi"], kind=info["kind"])
        )
    out.sort(key=lambda f: -abs(f["rho"]))
    _remember(_FEEDERS, key, out)
    return [dict(f) for f in out]


def key_helper(params: dict, expr: str, n: int = 200, seed: int = 1, min_rho: float = KEY_RHO):
    """The helper that feeds ``expr`` most (``|rho| >= min_rho``), as a feeders entry, else
    None."""
    ranked = feeders(params, expr, n, seed)
    return ranked[0] if ranked and abs(ranked[0]["rho"]) >= min_rho else None


def fit(params: dict, name: str, expr: str, n: int = 200, seed: int = 1):
    """``(a, b)`` of the least-squares line ``expr ~ a + b * name`` over the unconstrained
    draws, or None when the helper does not vary or the slope is 0."""
    xs, ys = _pairs(params, name, expr, n, seed)
    if len(xs) < 3 or max(xs) == min(xs):  # np.std of equal floats can be dust, not 0
        return None
    b, a = np.polyfit(np.asarray(xs), np.asarray(ys), 1)
    return (float(a), float(b)) if abs(b) > 1e-12 else None


def passing_band(params: dict, name: str, constraint: str, n: int = 200, seed: int = 1):
    """``(lo, hi)``: the helper's 5th to 95th percentile over the unconstrained draws that pass
    ``constraint``; None when fewer than three pass."""
    hv, ok = helper_values(params, name, n, seed), series(params, constraint, n, seed)
    xs = [x for x, passed in zip(hv, ok, strict=True) if x is not None and passed]
    if len(xs) < 3:
        return None
    return float(np.percentile(xs, 5)), float(np.percentile(xs, 95))


def resolution(lo: float, hi: float, integer: bool) -> float:
    """A helper's step: 1 for a whole-number helper, else a tenth of the order of magnitude of
    its range's width (0.01 for a range 0.05-0.45, 1,000 for 60,000-150,000)."""
    if integer:
        return 1.0
    width = abs(hi - lo) or abs(hi) or 1.0
    return 10.0 ** (math.floor(math.log10(width)) - 1)


def snap(x: float, step: float) -> float:
    """``x`` rounded to a multiple of ``step``, without float dust."""
    v = round(x / step) * step
    nd = max(0, -math.floor(math.log10(step))) if step < 1 else 0
    return round(v, nd)


def helper_band(params: dict, name: str, expr: str, lo: float, hi: float, n=200, seed=1):
    """The helper range that puts ``expr`` in ``[lo, hi]`` on the line ``fit`` gives, or
    None when the helper does not move the expression."""
    line = fit(params, name, expr, n, seed)
    if line is None:
        return None
    a, b = line
    h1, h2 = (lo - a) / b, (hi - a) / b
    return min(h1, h2), max(h1, h2)
