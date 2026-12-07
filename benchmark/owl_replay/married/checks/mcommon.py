"""Shared helpers for the married checks (E2, E4, E10): paths, the date pin, the cached setups.
(audit round 1) The probe cases (cases/manifest_probe.json) are read too: E2, E3, E4, E7 and E11 take --probe.
(full grid) --full: the full grid's cases (manifest entries with grid_step "full"); output checks/out/full_<check>.json.
ok_ids() keeps its pilot meaning (entries without grid_step), so a re-run of a pilot check reads the same cases.

Every check reads the solved plans from the setup cache (rules/out/setup_cache/<id>.pkl, built by
cases/run_married.py under the date pin): the cached plan_arrays are Owl's solved arrays, and the cached
RuleParams hold what params_from_plan made of them. No check re-solves a plan; E10 runs Owl on one path
(the plan's own rates) and one truth cell per arm through run/truth_phase.py.
"""

from __future__ import annotations

import json
import os
import sys

S = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
MARRIED = f"{S}/replay_scope/married"
MAP = f"{MARRIED}/map"
OUT = f"{MARRIED}/checks/out"
os.environ["ANALYST_AGENT_ENGINES"] = "owl"
for p in (f"{MARRIED}/run", f"{MARRIED}/rules", f"{MARRIED}/cases"):
    if p not in sys.path:
        sys.path.insert(0, p)

import numpy as np  # noqa: E402

import grid  # noqa: E402  (married/run/grid.py)

import cases  # noqa: E402  (married/rules/cases.py)

DATE_PIN = grid.pin_date(cases)


def manifest():
    with open(f"{MARRIED}/cases/manifest.json") as f:
        return json.load(f)


def probe_manifest():
    """(audit round 1) cases/manifest_probe.json (cases/run_probe.py): probe setups outside the pilot."""
    path = f"{MARRIED}/cases/manifest_probe.json"
    if not os.path.exists(path):
        return {"cases": []}
    with open(path) as f:
        return json.load(f)


def entries():
    """Married-manifest entries, and the probe entries (audit round 1; a married id wins)."""
    out = {e["id"]: e for e in probe_manifest()["cases"]}
    out.update({e["id"]: e for e in manifest()["cases"]})
    return out


def probe_ok_ids():
    """(audit round 1) The probe cases Owl solved (status ok)."""
    return [e["id"] for e in probe_manifest()["cases"] if e["status"] == "ok"]


def probe_flag(argv):
    """(audit round 1) (probe?, output-name suffix) from a check's command line."""
    return ("--probe" in argv), ("_probe" if "--probe" in argv else "")


def ok_ids(arms=None):
    """The pilot's ok cases ((full grid) entries with grid_step "full" are left out: see full_ok_ids)."""
    return [e["id"] for e in manifest()["cases"] if e["status"] == "ok" and (arms is None or e["arm"] in arms)
            and e.get("grid_step", "pilot") == "pilot"]


def full_entries_list():
    """(full grid) The full grid's manifest entries (grid_step "full"), in manifest order."""
    return [e for e in manifest()["cases"] if e.get("grid_step") == "full"]


def full_ok_ids(arms=None):
    """(full grid) The full grid's ok cases."""
    return [e["id"] for e in full_entries_list() if e["status"] == "ok" and (arms is None or e["arm"] in arms)]


def mode_of(argv):
    """(full grid) "probe", "full" or "pilot" from a check's command line."""
    if "--full" in argv:
        assert "--probe" not in argv, "--full and --probe exclude each other"
        return "full"
    return "probe" if "--probe" in argv else "pilot"


def out_name(base, argv):
    """(full grid) The check's output file name: <base>.json, <base>_probe.json or full_<base>.json."""
    m = mode_of(argv)
    return {"pilot": f"{base}.json", "probe": f"{base}_probe.json", "full": f"full_{base}.json"}[m]


_RS = {}


def rs(cid):
    """The cached RunSetup (asserted: read from the cache, so no solve)."""
    if cid not in _RS:
        r = cases.load_run_setup(cid, require_cache=True)  # (audit round 1) no solve, no write on a miss
        assert r.from_cache, f"{cid}: setup not read from the cache"
        _RS[cid] = r
    return _RS[cid]


def probe_ss():
    """map/probe_ss.py, imported read only (no bytecode written into map/)."""
    sys.dont_write_bytecode = True
    if MAP not in sys.path:
        sys.path.insert(0, MAP)
    import probe_ss as ps

    return ps


def jdump(obj, name):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    with open(path + ".tmp", "w") as f:
        json.dump(obj, f, indent=1, default=_default)
    os.replace(path + ".tmp", path)
    return path


def _default(v):
    if isinstance(v, np.generic):
        return v.item()
    if isinstance(v, np.ndarray):
        return v.tolist()
    raise TypeError(type(v))


def r2(x, d=2):
    return None if x is None else round(float(x), d)
