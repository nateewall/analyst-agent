"""The married case list: draws, case ids and arms (married/design.md A, C.4, F.4, F.9).

Record draws use the single run's rule unchanged (catalog.draw_records, a verbatim copy of
broad/cases/catalog.py): benchmark/mccheck_lite/sampler.sample(params, 8, zlib.crc32(spec)), so the
8 records are the first 8 of the spec's screening draws. map/married_draws.json holds the same draws;
verify_draws() checks them value for value.

Case ids (the arm is part of the id, so arms never share a cell file or a setup cache):
  <spec>_r<k>            mapping M1 (all money on p1, both to planning_year, option B SS)
  <spec>_r<k>@single     the record through the single converter, filing single
  <spec>_r<k>@S2         p1 dies at 85, chi 100, $1 pre-tax token on p2
  <spec>_r<k>@S2-60      as S2 with chi 60
  <spec>_r<k>@S1         p2 dies at 85, chi 100, no token
  <spec>_r<k>@xmax167    M1 with maxRothConversion 167 ($k)
Pilot (owner's override of design F.1): IV-1, draws r0-r7, every arm above.
"""

from __future__ import annotations

import json
import os

import catalog  # noqa: F401  sets sys.path and ANALYST_AGENT_ENGINES (verbatim copy of broad's)

HERE = os.path.dirname(os.path.abspath(__file__))
MARRIED = os.path.dirname(HERE)
MAP_DRAWS = os.path.join(MARRIED, "map", "married_draws.json")

MARRIED_SPECS = ("BR-7", "BU-4", "IV-1", "IV-2", "IV-3", "IV-5", "IV-7", "SR-1", "SR-2", "SR-3", "SR-5", "SR-7")
DRAWS = catalog.DRAWS  # 8
PILOT_SPEC = "IV-1"
PILOT_DRAWS = tuple(range(8))

# arm -> how the document is built. "married": convert_married.record_to_doc_married with these flags;
# "single": convert_married.record_to_doc_single_version (the single converter).
ARMS = {
    "M1": {"kind": "married", "flags": {"death": None, "chi": 100.0, "token": False, "xmax_k": 100.0}},
    "single": {"kind": "single", "flags": {}},
    "S2": {"kind": "married", "flags": {"death": "p1@85", "chi": 100.0, "token": True, "xmax_k": 100.0}},
    "S2-60": {"kind": "married", "flags": {"death": "p1@85", "chi": 60.0, "token": True, "xmax_k": 100.0}},
    "S1": {"kind": "married", "flags": {"death": "p2@85", "chi": 100.0, "token": False, "xmax_k": 100.0}},
    "xmax167": {"kind": "married", "flags": {"death": None, "chi": 100.0, "token": False, "xmax_k": 167.0}},
}
ARM_ORDER = ("M1", "single", "S2", "S2-60", "S1", "xmax167")
ARM_NOTE = {
    "M1": "mapping M1: all money on p1, both horizons end in planning_year (no death), option B SS",
    "single": "the same record as a single household (single converter, filing single, one SS stream, one premium)",
    "S2": "survivor arm: p1 dies at the end of the year they turn 85, chi 100%, $1 pre-tax token on p2",
    "S2-60": "survivor arm: as S2 with chi 60% (the survivor spending cut)",
    "S1": "survivor arm: p2 dies at the end of the year they turn 85, chi 100%, no token",
    "xmax167": "plan sensitivity: M1 with a household conversion cap of $167k ($100k / 0.6)",
}


def record_id(spec: str, k: int) -> str:
    return catalog.record_case_id(spec, k)


def case_id(rid: str, arm: str = "M1") -> str:
    if arm not in ARMS:
        raise KeyError(arm)
    return rid if arm == "M1" else f"{rid}@{arm}"


def split_case_id(cid: str) -> tuple[str, str]:
    """'IV-1_r3@S2' -> ('IV-1_r3', 'S2'); 'IV-1_r3' -> ('IV-1_r3', 'M1')."""
    if "@" in cid:
        rid, arm = cid.split("@", 1)
    else:
        rid, arm = cid, "M1"
    if arm not in ARMS:
        raise KeyError(f"unknown arm {arm!r} in {cid!r}")
    return rid, arm


def pilot_case_ids(arms=ARM_ORDER) -> list[str]:
    return [case_id(record_id(PILOT_SPEC, k), a) for a in arms for k in PILOT_DRAWS]


def draw_spec(spec: str) -> list[dict]:
    """The 8 records of a married spec, JSON-safe (the single run's draw rule)."""
    return [{k: catalog.jsonable(v) for k, v in rec.items()} for rec in catalog.draw_records(spec)]


_DRAWN: dict[str, list[dict]] = {}


def record_by_id(rid: str) -> dict:
    spec, k = rid.rsplit("_r", 1)
    if spec not in _DRAWN:
        _DRAWN[spec] = draw_spec(spec)
    return dict(_DRAWN[spec][int(k)])


def verify_draws(specs=MARRIED_SPECS) -> dict:
    """Redraw each spec and compare with map/married_draws.json, value for value (exact equality)."""
    with open(MAP_DRAWS) as f:
        stored = {r["id"]: r["record"] for r in json.load(f)["records"]}
    out = {"rule": "catalog.draw_records = sampler.sample(params, 8, zlib.crc32(spec.encode()))",
           "map_file": MAP_DRAWS, "records": 0, "mismatches": []}
    for spec in specs:
        for k, rec in enumerate(draw_spec(spec)):
            rid = record_id(spec, k)
            out["records"] += 1
            ref = stored.get(rid)
            if ref is None:
                out["mismatches"].append({"id": rid, "why": "missing from married_draws.json"})
                continue
            diff = sorted(f for f in set(rec) | set(ref) if rec.get(f) != ref.get(f))
            if diff:
                out["mismatches"].append({"id": rid, "fields": diff})
    out["match"] = not out["mismatches"]
    return out


# ------------------------------------------------------------------ (full grid) the 11 specs not yet run
# Owner's scope for the full married grid (after the IV-1 pilot):
#   M1: the 11 other specs, draws r0-r7 (88 records);
#   single versions: draws r0-r3 of every one of the 11 specs (44), for the paired married-minus-single test;
#   survivor arms, only on records whose M1 setup is ok: S2 in full on BU-4 r0-r7 (plus S2-60 and S1 on the
#   base scenario, as the pilot ran them on IV-1); S2, S2-60 and S1 on the base scenario on every other
#   feasible record. No xmax167.
FULL_SPECS = ("BU-4", "IV-2", "IV-3", "IV-5", "IV-7", "BR-7", "SR-2", "SR-3", "SR-1", "SR-5", "SR-7")
FULL_DRAWS = tuple(range(8))
FULL_SINGLE_DRAWS = tuple(range(4))
FULL_S2_SPEC = "BU-4"  # S2 in full (all scenarios); every other feasible record: survivor arms on base only
FULL_SURVIVOR_ARMS = ("S2", "S2-60", "S1")
assert set(FULL_SPECS) == set(MARRIED_SPECS) - {PILOT_SPEC}


def full_m1_ids() -> list[str]:
    return [case_id(record_id(s, k)) for s in FULL_SPECS for k in FULL_DRAWS]


def full_single_ids() -> list[str]:
    return [case_id(record_id(s, k), "single") for s in FULL_SPECS for k in FULL_SINGLE_DRAWS]


def full_arm_ids(m1_ok: set[str]) -> list[str]:
    """Survivor-arm case ids of the M1 records in m1_ok (the feasible ones), arm by arm."""
    return [case_id(rid, a) for a in FULL_SURVIVOR_ARMS for rid in full_m1_ids() if rid in m1_ok]
