"""Tier 2 audit round 1: a tier2-2 cell against the tier2-1 cell of the same (case, plan, scenario, bank, variant).

The tier2-1 cells were moved, unchanged, to raw/replay_tier2-1/<case>/ before the grid was re-run with tier2-2
(rules2.py: new counters and VM2r only). Every key must be identical except the keys tier2-2 adds (the new events
in counters and per_path.events, plan_info's convergence/objective_value/owl_gap/loop_gap) and the run keys
(tier2_rev, wall_s, setup_s). Reads only.
usage: cell_identity.py [--sample case,plan,scenario,bank,variant ...]   (no argument: every tier2-1 cell that has
       a tier2-2 cell)   Output: checks/audit_t2/out/cell_identity.json
"""

import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MARRIED = os.path.dirname(os.path.dirname(HERE))
OLD = os.path.join(MARRIED, "raw", "replay_tier2-1")
NEW = os.path.join(MARRIED, "raw", "replay")
RUN_KEYS = {"tier2_rev", "wall_s", "setup_s"}
NEW_EVENTS = {"rmd_over_cap_lead_p1", "rmd_over_cap_lead_p2", "rmd_over_cap_pre_nd_p1", "rmd_over_cap_pre_nd_p2",
              "xmax_other_room_net", "vm2_net_added", "vm2r_blocked", "roth_retainer_breach_p1",
              "roth_retainer_breach_p2"}
NEW_PLAN_INFO = {"convergence", "objective_value", "owl_gap", "loop_gap"}


def diff(a, b, path=""):
    """Paths where a (old) and b (new) differ, ignoring keys b adds that are allowed."""
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in a:
            if path == "" and k in RUN_KEYS:
                continue
            if k not in b:
                out.append(f"{path}/{k}: missing in new")
                continue
            out += diff(a[k], b[k], f"{path}/{k}")
        for k in b:
            if k in a:
                continue
            ok = ((path == "" and k in RUN_KEYS) or (path.endswith("/events") and k in NEW_EVENTS)
                  or (path.endswith("/plan_info") and k in NEW_PLAN_INFO))
            if not ok:
                out.append(f"{path}/{k}: added in new")
        return out
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [f"{path}: length {len(a)} != {len(b)}"]
        for i, (x, y) in enumerate(zip(a, b)):
            d = diff(x, y, f"{path}[{i}]")
            if d:
                return d[:3]
        return out
    if a != b and not (isinstance(a, float) and isinstance(b, float) and a != a and b != b):
        return [f"{path}: {a!r} != {b!r}"]
    return out


def main(argv):
    pairs = []
    for f in sorted(glob.glob(os.path.join(OLD, "*", "*.json"))):
        rel = os.path.relpath(f, OLD)
        g = os.path.join(NEW, rel)
        if os.path.exists(g):
            pairs.append((rel, f, g))
    res = {"compared": 0, "identical": 0, "differ": {}, "old_cells": len(glob.glob(os.path.join(OLD, "*", "*.json")))}
    for rel, f, g in pairs:
        with open(f) as fh:
            a = json.load(fh)
        with open(g) as fh:
            b = json.load(fh)
        assert a.get("tier2_rev") == "tier2-1" and b.get("tier2_rev") == "tier2-2", rel
        d = diff(a, b)
        res["compared"] += 1
        if d:
            res["differ"][rel] = d[:10]
        else:
            res["identical"] += 1
    res["ok"] = bool(res["compared"] and not res["differ"])
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    with open(os.path.join(HERE, "out", "cell_identity.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    print({k: (v if k != "differ" else len(v)) for k, v in res.items()})


if __name__ == "__main__":
    main(sys.argv[1:])
