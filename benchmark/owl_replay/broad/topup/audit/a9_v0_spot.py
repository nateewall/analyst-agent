"""Independent spot check: 60 random V0 cells (both banks) new vs archive; strip the 4 new event keys from the new
cell, drop wall_s/setup_s, then compare canonical JSON dumps byte for byte."""
import glob, json, random, os
B = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad"
NEW = ("topup_pretax_in_room", "topup_pretax_over_cap", "roth_while_pretax_left", "topup_raised_income_over_cap")
files = sorted(os.path.relpath(f, f"{B}/raw/replay") for f in glob.glob(f"{B}/raw/replay/*/*__V0.json"))
random.seed(11)
pick = random.sample(files, 60)


def strip(d):
    d = dict(d)
    d.pop("wall_s", None); d.pop("setup_s", None)
    for k in ("main", "stress_healthcare", "stress_early", "stress_inflation"):
        for e in NEW:
            d["counters"][k]["events"].pop(e, None)
    for e in NEW:
        d["per_path"]["events"].pop(e, None)
    return d


bad = []
for rel in pick:
    a = strip(json.load(open(f"{B}/raw/replay/{rel}")))
    b = strip(json.load(open(f"{B}/archive/2026-12-07_before_topup/raw/replay/{rel}")))
    if json.dumps(a, sort_keys=True) != json.dumps(b, sort_keys=True):
        bad.append(rel)
banks = {}
for rel in pick:
    banks[rel.split("__")[2]] = banks.get(rel.split("__")[2], 0) + 1
res = {"cells": len(pick), "by_bank": banks, "mismatching": bad}
print(res)
json.dump(res, open(f"{B}/topup/audit/out/a9_v0_spot.json", "w"), indent=1)
