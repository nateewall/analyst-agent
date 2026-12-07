"""Check E1 (b) (married/design.md E): the single regression through the married copy, after the variant code
has landed.

The cells: grid_married set side_e1 (V0 on every single case x both plans x 11 scenarios on mc100, 1,144;
V1-V7 on the base scenario mc100, 676 (V4 on the optimized plan only); V0 on the base scenario s1001x1000,
104), written by run/replay_married.py side_e1 to married/raw/replay through run_cell.cell (counters on), the
date pinned to 2026-12-06. Each is compared with the stored broad cell (broad/raw/replay, read only) with
broad/topup/checks/a_v0_regression.compare's exact recursive rule (values equal and of the same type, after a
JSON round trip), skipping wall_s, setup_s, setup_from_cache and rules_rev at the top. Added keys are allowed
only where the design allows them:
- at the top: the married head keys (married_rev, mapping, tier, date_pin);
- under .../events: the four top-up events (missing from the stored V1-V5 cells) and the step's B.5 events;
- under /plan_info: the plan facts of the new variants (head_n, irmaa_plan_tier, irmaa_plan_tier_fixes,
  plan_years_at_bracket_edge, plan_years_G_zero, plan_years_head_ge_5k, roth_x_past, plan_extra).
rules_rev is also checked to be "2026-12-06b" on every new cell (unchanged on single cells).
Output: checks/out/e1b_regression.json. usage: python e1b_compare.py
"""

import json
import os
import sys
import time

import mcommon as mc

import grid  # married/run/grid.py
import grid_married as gm
import rules

TOPUP_EVENTS = ("topup_pretax_in_room", "topup_pretax_over_cap", "roth_while_pretax_left", "topup_raised_income_over_cap")
EVENTS_OK = set(TOPUP_EVENTS) | set(rules.B5_EVENTS)
HEAD_OK = {"married_rev", "mapping", "tier", "date_pin"}
PLAN_INFO_OK = {"head_n", "irmaa_plan_tier", "irmaa_plan_tier_fixes", "plan_years_at_bracket_edge", "plan_years_G_zero",
                "plan_years_head_ge_5k", "roth_x_past", "plan_extra"}
SKIP_TOP = {"wall_s", "setup_s", "setup_from_cache", "rules_rev"}


def compare(new, old, path="", out=None, added=None):
    """a_v0_regression.compare (exact, recursive), with the allowed added keys of this check."""
    out = [] if out is None else out
    added = [] if added is None else added
    if isinstance(old, dict):
        if not isinstance(new, dict):
            out.append((path, "type", type(new).__name__))
            return out, added
        for k in old:
            if path == "" and k in SKIP_TOP:
                continue
            if k not in new:
                out.append((f"{path}/{k}", "missing in new", None))
                continue
            compare(new[k], old[k], f"{path}/{k}", out, added)
        for k in new:
            if path == "" and k in SKIP_TOP:
                continue
            if k not in old:
                if (path.endswith("/events") and k in EVENTS_OK) or (path == "" and k in HEAD_OK) or (
                        path == "/plan_info" and k in PLAN_INFO_OK):
                    added.append(f"{path}/{k}")
                else:
                    out.append((f"{path}/{k}", "unexpected new key", None))
        return out, added
    if isinstance(old, list):
        if not isinstance(new, list) or len(new) != len(old):
            out.append((path, "list length", (len(old), len(new) if isinstance(new, list) else None)))
            return out, added
        if old and not isinstance(old[0], (dict, list)):
            bad = [i for i, (a, b) in enumerate(zip(new, old)) if not (a == b and type(a) is type(b))]
            if bad:
                out.append((path, f"{len(bad)} elements differ", [(i, old[i], new[i]) for i in bad[:3]]))
            return out, added
        for i, (a, b) in enumerate(zip(new, old)):
            compare(a, b, f"{path}[{i}]", out, added)
        return out, added
    if not (new == old and type(new) is type(old)):
        out.append((path, "value", (old, new)))
    return out, added


def main():
    t0 = time.perf_counter()
    cells = gm.replay_cells("side_e1")
    rows, missing = [], []
    added_seen = set()
    for c in cells:
        newp = grid.replay_path(*c)
        oldp = os.path.join(grid.BROAD_RAW, "replay", c[0], os.path.basename(newp))
        if not os.path.exists(newp):
            missing.append(list(c))
            continue
        with open(newp) as f:
            new = json.load(f)
        with open(oldp) as f:
            old = json.load(f)
        diffs, added = compare(new, old)
        keys = {a.rsplit("/", 1)[-1] for a in added}
        added_seen |= keys
        rows.append({"cell": list(c), "status": new.get("status"), "n_diffs": len(diffs),
                     "diffs": [list(map(str, d)) for d in diffs[:5]], "rules_rev": new.get("rules_rev"),
                     "date_pin": new.get("date_pin")})
    by = {}
    for r in rows:
        k = f"{r['cell'][3]} {r['cell'][4] if r['cell'][4] == 'V0' else 'V1-V7'}"
        b = by.setdefault(k, {"cells": 0, "with_diffs": 0})
        b["cells"] += 1
        b["with_diffs"] += r["n_diffs"] > 0
    summ = {"cells_listed": len(cells), "cells_compared": len(rows), "cells_missing": len(missing),
            "cells_with_diffs": sum(r["n_diffs"] > 0 for r in rows), "by_bank_variant": by,
            "added_keys_seen": sorted(added_seen),
            "rules_rev_values": sorted({str(r["rules_rev"]) for r in rows}),
            "date_pin_values": sorted({str(r["date_pin"]) for r in rows})}
    ok = (summ["cells_missing"] == 0 and summ["cells_with_diffs"] == 0 and summ["rules_rev_values"] == ["2026-12-06b"]
          and summ["date_pin_values"] == ["2026-12-06"])
    out = {"check": "E1b", "ok": ok, "summary": summ, "missing": missing[:50],
           "rows_with_diffs": [r for r in rows if r["n_diffs"]][:50], "wall_s": round(time.perf_counter() - t0, 1)}
    print(summ, "ok:", ok, "->", mc.jdump(out, "e1b_regression.json"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
