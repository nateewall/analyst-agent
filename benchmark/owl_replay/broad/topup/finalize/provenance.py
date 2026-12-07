"""Provenance of the V0, V6 and V7 replay cells (review finding: the cells carry rules_rev '2026-12-06b' from
before the change, so record which code wrote them). Reads only file metadata and the cells' rules_rev field.
Writes topup/checks/out/provenance.json."""
import datetime as dt
import glob
import hashlib
import json
import os

BROAD = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad"


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def ts(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


out = {"code": {}, "cells": {}}
for rel in ("rules/rules.py", "rules/run_cell.py", "rules/cases.py", "run/grid.py", "run/replay_phase.py",
            "topup/run_topup.py", "archive/2026-12-07_before_topup/rules/rules.py"):
    p = os.path.join(BROAD, rel)
    out["code"][rel] = {"sha256": sha(p), "mtime": ts(os.path.getmtime(p))}
for v in ("V0", "V6", "V7"):
    fs = glob.glob(os.path.join(BROAD, "raw", "replay", "*", f"*__{v}.json"))
    mt = [os.path.getmtime(f) for f in fs]
    revs = {}
    for f in fs:
        r = json.load(open(f)).get("rules_rev")
        revs[r] = revs.get(r, 0) + 1
    out["cells"][v] = {"files": len(fs), "mtime_min": ts(min(mt)), "mtime_max": ts(max(mt)), "rules_rev": revs}
out["tmp_files_left"] = len(glob.glob(os.path.join(BROAD, "raw", "replay", "*", "*.tmp")))
out["rules_py_older_than_every_cell"] = all(
    os.path.getmtime(os.path.join(BROAD, "rules/rules.py")) < min(
        os.path.getmtime(f) for f in glob.glob(os.path.join(BROAD, "raw", "replay", "*", f"*__{v}.json")))
    for v in ("V0", "V6", "V7"))
p = os.path.join(BROAD, "topup", "checks", "out", "provenance.json")
json.dump(out, open(p, "w"), indent=1)
print(json.dumps(out, indent=1))
