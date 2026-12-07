"""Full V0 regression after the top-up run: every V0 cell the grid wrote (raw/replay, both banks, all 11
scenarios, every ok case, both plans: 2,288 cells) against the archived cell of the same name
(archive/2026-12-07_before_topup/raw/replay).

Both sides are read from JSON, so the comparison is exact on the stored values: every figure, every per-path
array element (per_path, including per_path.events and the per-account dicts), every counter, and every other
key of the cell, value and type. Only wall_s and setup_s are skipped. A key present in the new cell and not in
the old one is allowed only for the four new events (rules.py, 2026-12-07) under an ".../events" dict; any other
new key, and any missing key, is a difference. A self-test first shows the comparer catches a 1-ulp change in a
figure, a 1-ulp change in one per-path element, a removed counter key and an unexpected new key.

Writes topup/checks/out/v0_full_regression.json. Light work (JSON reads); run under the CPU lock.
"""
import copy
import glob
import json
import math
import multiprocessing as mp
import os
import sys
import time

S = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
B = f"{S}/replay_scope/broad"
NEW_DIR = f"{B}/raw/replay"
OLD_DIR = f"{B}/archive/2026-12-07_before_topup/raw/replay"
OUT = f"{B}/topup/checks/out"
SKIP_TOP = {"wall_s", "setup_s"}
NEW_EVENTS = ("topup_pretax_in_room", "topup_pretax_over_cap", "roth_while_pretax_left",
              "topup_raised_income_over_cap")
SECTIONS = ("figures", "per_path", "counters", "other")


def section(path):
    top = path.split("/")[1].split("[")[0] if path.count("/") >= 1 else ""
    return top if top in ("figures", "per_path", "counters") else "other"


def compare(new, old, path, st):
    """Exact recursive comparison. st: dict with diffs, added, leaves, elements (per section)."""
    if isinstance(old, dict):
        if not isinstance(new, dict):
            st["diffs"].append((path, "type", type(new).__name__))
            return
        for k in old:
            if path == "" and k in SKIP_TOP:
                continue
            if k not in new:
                st["diffs"].append((f"{path}/{k}", "missing in new", None))
                continue
            compare(new[k], old[k], f"{path}/{k}", st)
        for k in new:
            if path == "" and k in SKIP_TOP:
                continue
            if k not in old:
                if path.endswith("/events") and k in NEW_EVENTS:
                    st["added"].append(f"{path}/{k}")
                else:
                    st["diffs"].append((f"{path}/{k}", "unexpected new key", None))
        return
    sec = section(path)
    if isinstance(old, list):
        if not isinstance(new, list) or len(new) != len(old):
            st["diffs"].append((path, "list length", (len(old), len(new) if isinstance(new, list) else None)))
            return
        if old and not isinstance(old[0], (dict, list)):
            st["leaves"][sec] += 1
            st["elements"][sec] += len(old)
            bad = [i for i, (a, b) in enumerate(zip(new, old)) if not (a == b and type(a) is type(b))]
            if bad:
                st["diffs"].append((path, f"{len(bad)} of {len(old)} elements differ",
                                    [(i, old[i], new[i]) for i in bad[:3]]))
            return
        for i, (a, b) in enumerate(zip(new, old)):
            compare(a, b, f"{path}[{i}]", st)
        return
    st["leaves"][sec] += 1
    st["elements"][sec] += 1
    if not (new == old and type(new) is type(old)):
        st["diffs"].append((path, "value", (old, new)))


def compare_cells(new, old):
    st = {"diffs": [], "added": [], "leaves": dict.fromkeys(SECTIONS, 0), "elements": dict.fromkeys(SECTIONS, 0)}
    compare(new, old, "", st)
    return st


def work(rel):
    with open(f"{NEW_DIR}/{rel}") as f:
        new = json.load(f)
    with open(f"{OLD_DIR}/{rel}") as f:
        old = json.load(f)
    st = compare_cells(new, old)
    by_sec = dict.fromkeys(SECTIONS, 0)
    for d in st["diffs"]:
        by_sec[section(d[0])] += 1
    return {"file": rel, "bank": old.get("bank"), "scenario": old.get("scenario"), "plan": old.get("plan"),
            "status_old": old.get("status"), "status_new": new.get("status"),
            "rules_rev_old": old.get("rules_rev"), "rules_rev_new": new.get("rules_rev"),
            "n_diffs": len(st["diffs"]), "diffs_by_section": by_sec,
            "diff_examples": [list(map(str, d)) for d in st["diffs"][:5]],
            "added": sorted({a.split("/")[-1] for a in st["added"]}), "n_added": len(st["added"]),
            "added_where": sorted({"/".join(a.split("/")[:-1]).split("[")[0] for a in st["added"]}),
            "leaves": st["leaves"], "elements": st["elements"]}


def self_test(rel):
    """The comparer must catch small changes."""
    with open(f"{OLD_DIR}/{rel}") as f:
        old = json.load(f)
    out = {"file": rel, "identical_copy_diffs": len(compare_cells(copy.deepcopy(old), old)["diffs"])}
    t = copy.deepcopy(old)
    k = next(iter(t["figures"]))
    t["figures"][k] = math.nextafter(t["figures"][k], math.inf)
    out["figure_1ulp_caught"] = len(compare_cells(t, old)["diffs"]) == 1
    t = copy.deepcopy(old)
    t["per_path"]["spending"][7] = math.nextafter(t["per_path"]["spending"][7], math.inf)
    out["per_path_element_1ulp_caught"] = len(compare_cells(t, old)["diffs"]) == 1
    t = copy.deepcopy(old)
    del t["counters"]["main"]["events"]["topup_any"]
    out["removed_counter_key_caught"] = len(compare_cells(t, old)["diffs"]) == 1
    t = copy.deepcopy(old)
    t["counters"]["main"]["bogus"] = 1
    out["unexpected_new_key_caught"] = len(compare_cells(t, old)["diffs"]) == 1
    t = copy.deepcopy(old)
    t["per_path"]["success"][0] = float(t["per_path"]["success"][0])
    out["int_to_float_type_change_caught"] = len(compare_cells(t, old)["diffs"]) == 1
    out["ok"] = (out["identical_copy_diffs"] == 0 and all(v for k, v in out.items() if k.endswith("_caught")))
    return out


def main():
    t0 = time.perf_counter()
    old_files = sorted(os.path.relpath(f, OLD_DIR) for f in glob.glob(f"{OLD_DIR}/*/*__V0.json"))
    new_files = sorted(os.path.relpath(f, NEW_DIR) for f in glob.glob(f"{NEW_DIR}/*/*__V0.json"))
    both = sorted(set(old_files) & set(new_files))
    st = self_test("demo/optimized__base__mc100__V0.json")
    with mp.get_context("fork").Pool(4) as pool:
        res = pool.map(work, both, chunksize=8)
    out = {
        "what": "every V0 replay cell after the top-up run (raw/replay) against the archived V0 cell "
                "(archive/2026-12-07_before_topup/raw/replay), exact on value and type after JSON; wall_s and "
                "setup_s skipped; new keys allowed only for the four new events under .../events",
        "comparer_self_test": st,
        "cells_old": len(old_files), "cells_new": len(new_files), "cells_compared": len(both),
        "missing_in_new": sorted(set(old_files) - set(new_files)),
        "missing_in_old": sorted(set(new_files) - set(old_files)),
        "status_ok_both": sum(r["status_old"] == "ok" and r["status_new"] == "ok" for r in res),
        "cells_with_any_diff": sum(r["n_diffs"] > 0 for r in res),
        "cells_identical_except_new_event_keys": sum(r["n_diffs"] == 0 for r in res),
        "by_section": {
            sec: {"cells_identical": sum(r["diffs_by_section"][sec] == 0 for r in res),
                  "cells_with_diffs": sum(r["diffs_by_section"][sec] > 0 for r in res),
                  "leaf_values_or_arrays_compared": sum(r["leaves"][sec] for r in res),
                  "scalar_elements_compared": sum(r["elements"][sec] for r in res)}
            for sec in SECTIONS},
        "by_bank": {b: {"cells": sum(r["bank"] == b for r in res),
                        "cells_identical": sum(r["bank"] == b and r["n_diffs"] == 0 for r in res)}
                    for b in ("mc100", "s1001x1000")},
        "added_event_keys_cells": {k: sum(k in r["added"] for r in res) for k in NEW_EVENTS},
        "added_key_locations": sorted({w for r in res for w in r["added_where"]}),
        "added_keys_total": sum(r["n_added"] for r in res),
        "rules_rev": sorted({(r["rules_rev_old"], r["rules_rev_new"]) for r in res}),
        "diff_examples": [{"file": r["file"], "diffs": r["diff_examples"]} for r in res if r["n_diffs"]][:20],
    }
    out["ok"] = (st["ok"] and len(both) == 2288 and not out["missing_in_new"] and not out["missing_in_old"]
                 and out["cells_with_any_diff"] == 0 and out["status_ok_both"] == len(both))
    out["wall_s"] = round(time.perf_counter() - t0, 1)
    os.makedirs(OUT, exist_ok=True)
    path = f"{OUT}/v0_full_regression.json"
    with open(path + ".tmp", "w") as f:
        json.dump(out, f, indent=1)
    os.replace(path + ".tmp", path)
    print(path)
    print(json.dumps({k: v for k, v in out.items() if k not in ("diff_examples",)}, indent=1))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
