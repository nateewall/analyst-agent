"""The MVP1 benchmark set: records drawn from the 18 retiree specs.

The specs are the ones `benchmark.ranges.retirees` keeps for the prototype: everyone
retired before 2026, no data gap, nothing Owl cannot model. Six are one-person
households (four widowed: BU-1, BU-2, BU-3, BU-5; two single: IV-4, SR-4), twelve are
married.

Records are drawn by the replay study's rule (``benchmark/owl_replay/broad/cases/
catalog.py``): ``mccheck_lite``'s sampler seeded with ``zlib.crc32(spec)``. The sampler
draws in sequence, so record ``<spec>_r<k>`` is the same however many are drawn, and
``r0`` to ``r7`` are the records the study ran.
"""

from __future__ import annotations

import zlib
from functools import cache
from pathlib import Path
from typing import Any

import yaml

from ..mccheck_lite.sampler import sample

SPECS_DIR = Path(__file__).resolve().parent.parent / "ranges" / "specs"

SINGLE_SPECS = ("BU-1", "BU-2", "BU-3", "BU-5", "IV-4", "SR-4")
MARRIED_SPECS = (
    "BR-7",
    "BU-4",
    "IV-1",
    "IV-2",
    "IV-3",
    "IV-5",
    "IV-7",
    "SR-1",
    "SR-2",
    "SR-3",
    "SR-5",
    "SR-7",
)
SPECS = tuple(sorted(SINGLE_SPECS + MARRIED_SPECS))


def _plain(value: Any) -> Any:
    """A JSON-safe value: numpy scalars become Python ones."""
    item = getattr(value, "item", None)
    return item() if callable(item) else value


@cache
def _params(spec: str) -> dict:
    return yaml.safe_load((SPECS_DIR / f"{spec}_record_params.yaml").read_text())


@cache
def _sampled(spec: str, n: int) -> tuple[tuple[dict, dict], ...]:
    """The sampler's first ``n`` draws of a spec: each record's values and its hidden
    values."""
    records, _, _ = sample(_params(spec), n, zlib.crc32(spec.encode()))
    if len(records) < n:
        raise ValueError(f"{spec}: only {len(records)} of {n} records could be drawn")
    return tuple(records)


@cache
def _drawn(spec: str, n: int) -> tuple[dict, ...]:
    return tuple({k: _plain(v) for k, v in values.items()} for values, _ in _sampled(spec, n))


# Draw at least this many at once, so looking records up one by one draws each spec once.
_BATCH = 16


def draw(spec: str, n: int) -> list[dict]:
    """The first ``n`` records of a spec, as plain dicts (copies)."""
    if spec not in SPECS:
        raise KeyError(f"{spec!r} is not one of the MVP1 specs")
    batch = max(n, _BATCH)
    return [dict(r) for r in _drawn(spec, batch)[:n]]


def record_id(spec: str, k: int) -> str:
    return f"{spec}_r{k}"


def split_id(rid: str) -> tuple[str, int]:
    spec, _, k = rid.rpartition("_r")
    if not spec or not k.isdigit():
        raise KeyError(f"{rid!r} is not a record id like 'IV-1_r3'")
    return spec, int(k)


def record(rid: str) -> dict:
    """One record by id, e.g. ``IV-1_r3``."""
    spec, k = split_id(rid)
    return draw(spec, k + 1)[k]


def checker_inputs(rid: str) -> tuple[dict, dict]:
    """One record as the sampler drew it, with its hidden values: what the light checker
    reads (``mccheck_lite.signatures.Ctx(values, hidden)``). Copies."""
    spec, k = split_id(rid)
    if spec not in SPECS:
        raise KeyError(f"{spec!r} is not one of the MVP1 specs")
    values, hidden = _sampled(spec, max(k + 1, _BATCH))[k]
    return dict(values), dict(hidden)


def record_ids(draws: int, specs: tuple[str, ...] = SPECS) -> list[str]:
    return [record_id(spec, k) for spec in specs for k in range(draws)]
