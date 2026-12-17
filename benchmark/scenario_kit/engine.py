"""The engine interface: everything in scenario_kit that needs a projection goes through it.

An engine projects one benchmark record (hidden values already substituted) along its median
path, optionally with one simple fix applied, and estimates the share of market paths on which
the plan never runs short. Engines are deterministic: the same record and fix give the same
result. ``load_engine()`` picks the engine from an import string, so a full Monte Carlo engine
plugs in without edits to the rest of the kit.
"""

from __future__ import annotations

import importlib
import os
from dataclasses import dataclass
from typing import Protocol

ENV_VAR = "SCENARIO_KIT_ENGINE"
DEFAULT_ENGINE = "benchmark.scenario_kit.engines.mccheck_lite:make_engine"

FIX_KINDS = frozenset(
    {
        "extra_taxable_saving",  # $ a year of new saving while working, into taxable
        "retire_later",  # whole years of extra work
        "spend_override",  # total retirement spending (expenses + health), 2026 $
        "claim_age",  # Social Security claim age
        "extra_pretax_deferral",  # move $ a year of taxable saving into pre-tax
        "switch_to_roth",  # amount ignored; pre-tax deferrals go Roth
        "annuity_income",  # real income bought at `year`
    }
)


@dataclass(frozen=True)
class Fix:
    """One simple change to a plan. ``amount`` is in the unit its kind implies: $ a year,
    years, an age or $ of income; ``year`` is the purchase year for ``annuity_income`` only.
    The kind is not checked here; an engine raises ``CannotRepresent`` for kinds it lacks."""

    kind: str
    amount: float = 0.0
    year: int | None = None


@dataclass
class Evaluation:
    """One median-path projection. Engines may hand the same object to several callers (a
    cache of base evaluations), so callers treat it as read-only."""

    rows: list[dict]  # one per plan year; keys at least: year, age, working, unmet, penalty
    shortfall: float  # total unmet spending over the plan, 2026 $
    depletion_year: int | None  # first year with unmet > 1 and year < planning_year, else None
    end_balances: dict  # pre, roth, taxable, hsa, inherited at the end of planning_year
    engine: str  # engine name and version


class Engine(Protocol):
    name: str
    version: str
    fields_read: frozenset[str]  # record fields evaluate() and success_probability() read

    def evaluate(self, record: dict, fix: Fix | None = None) -> Evaluation: ...

    def success_probability(self, record: dict) -> float: ...  # share of paths never short


class CannotRepresent(Exception):
    """The engine cannot apply this fix to this record, or cannot project the record."""


_REQUIRED = ("name", "version", "fields_read", "evaluate", "success_probability")


def load_engine(spec: str | None = None) -> Engine:
    """Build the engine named by ``spec``, else by the ``SCENARIO_KIT_ENGINE`` environment
    variable, else the default mccheck_lite adapter. The name is an import string
    ``"pkg.module:factory"``; ``factory()`` is called with no arguments and must return an
    object with the Engine attributes. An empty or blank ``spec`` is an error (only ``None``
    falls back); an empty environment variable counts as unset.

    Raises ValueError naming the string and the problem: a malformed string, a module that
    cannot be imported or raises while importing (a SyntaxError included), no such factory, a
    factory that is not callable or raises, or a result that lacks an Engine attribute. Each
    call builds a new engine, so callers load once and pass the engine around."""
    if spec is not None:
        where = f"engine {spec!r}"
    elif os.environ.get(ENV_VAR, "").strip():
        spec = os.environ[ENV_VAR].strip()
        where = f"{ENV_VAR}={spec!r}"
    else:
        spec, where = DEFAULT_ENGINE, f"default engine {DEFAULT_ENGINE!r}"
    if not isinstance(spec, str):
        raise ValueError(f"{where}: expected an import string 'pkg.module:factory'")
    module_name, sep, attr = spec.partition(":")
    if not sep or not module_name.strip() or not attr.strip() or ":" in attr:
        raise ValueError(f"{where}: expected an import string 'pkg.module:factory'")
    module_name, attr = module_name.strip(), attr.strip()
    try:
        module = importlib.import_module(module_name)
    except Exception as e:  # ImportError, a relative name's TypeError, errors raised on import
        raise ValueError(
            f"{where}: cannot import module {module_name!r} ({type(e).__name__}: {e})"
        ) from e
    factory = getattr(module, attr, None)
    if factory is None:
        raise ValueError(f"{where}: module {module_name!r} has no attribute {attr!r}")
    if not callable(factory):
        raise ValueError(f"{where}: {attr!r} is not callable")
    try:
        engine = factory()
    except Exception as e:
        raise ValueError(f"{where}: {attr}() raised {type(e).__name__}: {e}") from e
    missing = [a for a in _REQUIRED if not hasattr(engine, a)]
    if missing:
        raise ValueError(
            f"{where}: factory returned {type(engine).__name__}, which lacks " + ", ".join(missing)
        )
    return engine
