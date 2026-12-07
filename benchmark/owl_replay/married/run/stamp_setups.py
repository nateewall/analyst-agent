"""(audit round 1) Re-solve every cached setup, compare it with the cache field by field, and stamp the setup code
revision (cases.setup_code_rev) into the blob, so that replay, truth and check jobs (which read the cache with
require_cache=True) only ever use a setup the current code reproduces.

For each case (default: the 52 broad single cases, every ok case of the married manifest, every ok probe case),
under the CPU lock and the date pin:
1. the cached blob (same key: document hash, owlplanner version, pinned date, arm) is read as a RunSetup and
   given the plan facts (cases.attach_extras), exactly as load_run_setup does;
2. a fresh setup is built with Owl as committed (cases.load_run_setup(use_cache=False): no cache write; a broad
   single case rewrites its plan-extra sidecar from the fresh plans, as check E1a does);
3. the two are compared: doc hash, target, horizon, year0, xmax; every RuleParams field and every Params field
   (np.array_equal, NaN equal); both strategies (decisions); plan_info; for a married-manifest case every cached
   plan array. A broad single blob built before the 2026-12-06 fix has tau_exp None (scenario_inputs fills the
   BASE means): the fresh plan's own rates must equal that fill within 1e-12.
Outcome per case:
- "stamped": everything equal; the blob gets code_rev and nothing else changes;
- "refreshed": equal except plan arrays the fresh setup adds (st_T_n, audit round 1); the blob gets the fresh
  plan arrays and code_rev;
- "mismatch": something differs; the blob is not touched (it stays unusable for require_cache readers), the
  differences are listed, exit status 1. A married case is then rebuilt with cases/run_married.py --solve ID
  --force after its cache file is removed; a broad single case would need a decision (E1b compares against the
  stored broad cells).
The xmax167 cases are not stamped by default: the extra M1 start (audit round 1) changes their setup, so they are
rebuilt with run_married.py.
Output: checks/out/stamp_setups.json. usage: stamp_setups.py [case,case,...]
"""

import dataclasses
import json
import os
import pickle
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grid  # noqa: E402

assert "CFG" not in os.environ or os.environ["CFG"] == "today", "setups use Owl as committed"
os.environ["ANALYST_AGENT_ENGINES"] = "owl"
sys.path.insert(0, grid.RULES)
import cases  # noqa: E402
import numpy as np  # noqa: E402

DATE_PIN = grid.pin_date(cases)
OUT = os.path.join(grid.MARRIED, "checks", "out", "stamp_setups.json")


def same(a, b):
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, (str, bool)) or isinstance(b, (str, bool)):
        return a == b
    if isinstance(a, (int, float, np.integer, np.floating)) and isinstance(b, (int, float, np.integer, np.floating)):
        return a == b or (a != a and b != b)
    a, b = np.asarray(a), np.asarray(b)
    if a.shape != b.shape:
        return False
    if a.dtype.kind in "fc" and b.dtype.kind in "fc":
        return bool(np.array_equal(a, b, equal_nan=True))
    return bool(np.array_equal(a, b))


def diff_dataclass(x, y, prefix, out):
    for f in dataclasses.fields(x):
        a, b = getattr(x, f.name), getattr(y, f.name)
        if dataclasses.is_dataclass(a) and dataclasses.is_dataclass(b):
            diff_dataclass(a, b, f"{prefix}.{f.name}", out)
        elif not same(a, b):
            out.append(f"{prefix}.{f.name}")


def from_blob(cid, blob, key):
    doc = cases.get_doc(cid)
    core = cases.OwlCore(cases.check_supported(doc), "rules")
    rs = cases.RunSetup(cid, blob["doc_hash"], core, blob["target"], blob["horizon"], blob["year0"], blob["xmax"],
                        blob["R"], blob["strategies"], blob["plan_info"], from_cache=True,
                        plan_arrays=blob.get("plan_arrays"), meta=blob.get("meta"))
    return cases.attach_extras(rs, key)


def compare(fresh, cached):
    diffs, added, notes = [], [], []
    for k in ("doc_hash", "target", "horizon", "year0", "xmax"):
        if not same(getattr(fresh, k), getattr(cached, k)):
            diffs.append(k)
    for w in ("optimized", "base"):
        Rf, Rc = fresh.R[w], cached.R[w]
        if Rc.tau_exp is None and Rf.tau_exp is not None:  # broad cache built before the 2026-12-06 fix
            base_sc = cases.market.owl_library().resolve(cases.BASE)
            means = np.array([base_sc.assumptions[k] for k in cases.market.MEAN_KEYS], float)
            fill = np.tile(means, (Rf.P.N, 1))
            if not np.allclose(Rf.tau_exp, fill, rtol=0, atol=1e-12):
                diffs.append(f"R[{w}].tau_exp (fresh vs the BASE-means fill)")
            else:
                notes.append(f"R[{w}].tau_exp: cache None, fresh equals the BASE-means fill within 1e-12")
            Rc = dataclasses.replace(Rc, tau_exp=Rf.tau_exp)
        d = []
        diff_dataclass(Rf, Rc, f"R[{w}]", d)
        diffs += d
        sf, sc = fresh.strategies[w], cached.strategies[w]
        if not (same(dict(sf.decisions), dict(sc.decisions)) and sf.label == sc.label and sf.source == sc.source
                and sf.built_under == sc.built_under and sf.first_year == sc.first_year):
            diffs.append(f"strategies[{w}]")
        if not same(fresh.plan_info[w], cached.plan_info[w]):
            ks = sorted(set(fresh.plan_info[w]) ^ set(cached.plan_info[w])) or sorted(
                k for k in fresh.plan_info[w] if not same(fresh.plan_info[w][k], cached.plan_info[w].get(k)))
            diffs.append(f"plan_info[{w}] {ks[:6]}")
    if cached.plan_arrays is not None or fresh.plan_arrays is not None:
        for w in ("optimized", "base"):
            af, ac = (fresh.plan_arrays or {}).get(w, {}), (cached.plan_arrays or {}).get(w, {})
            for k in sorted(set(af) | set(ac)):
                if k not in ac:
                    added.append(f"plan_arrays[{w}].{k}")
                elif k not in af:
                    diffs.append(f"plan_arrays[{w}].{k} (missing in fresh)")
                elif not same(af[k], ac[k]):
                    diffs.append(f"plan_arrays[{w}].{k}")
    return diffs, added, notes


def write_blob(path, blob):
    with open(path + ".tmp", "wb") as f:
        pickle.dump(blob, f)
    os.replace(path + ".tmp", path)


def stamp(cid):
    key, arm = cases.setup_key(cid)
    path = os.path.join(cases.CACHE, f"{cid}.pkl")
    rev = cases.setup_code_rev()
    row = {"case": cid, "arm": arm, "key": key}
    if not os.path.exists(path):
        row["outcome"] = "no cache file"
        return row
    with open(path, "rb") as f:
        blob = pickle.load(f)
    if blob.get("key") != key:
        row.update(outcome="key differs", cached_key=blob.get("key"))
        return row
    row["had_code_rev"] = (blob.get("code_rev") or {}).get("rev")
    cached = from_blob(cid, blob, key)
    t = time.perf_counter()
    fresh = cases.load_run_setup(cid, use_cache=False)
    row["solve_s"] = round(time.perf_counter() - t, 2)
    # the fresh RunSetup's R went through attach_extras too; plan_extras of a fresh single case were rewritten
    diffs, added, notes = compare(fresh, cached)
    row.update(diffs=diffs, added=added, notes=notes)
    if not diffs and not added:
        blob["code_rev"] = rev
        write_blob(path, blob)
        row["outcome"] = "stamped"
    elif not diffs:
        blob["plan_arrays"] = fresh.plan_arrays
        blob["code_rev"] = rev
        write_blob(path, blob)
        row["outcome"] = "refreshed"
    else:
        row["outcome"] = "mismatch"  # not replaced: a married case is rebuilt with run_married.py --solve --force
    return row


def main(argv):
    if argv:
        ids = argv[0].split(",")
    else:
        sys.path.insert(0, grid.CASES_DIR)
        import load

        ids = (grid.single_ok_cases() + [c for c in grid.ok_cases() if not c.endswith("@xmax167")]
               + [e["id"] for e in load.probe_manifest()["cases"] if e["status"] == "ok"])
    rows = []
    t0 = time.perf_counter()
    for cid in ids:
        with grid.cpu_lock(f"stamp setup {cid}"):
            try:
                row = stamp(cid)
            except Exception as err:  # noqa: BLE001
                import traceback

                row = {"case": cid, "outcome": "error", "error": f"{type(err).__name__}: {err}",
                       "traceback": traceback.format_exc()[-1500:]}
        rows.append(row)
        print(cid, row["outcome"], row.get("diffs", [])[:4], row.get("added", [])[:2], row.get("solve_s"), flush=True)
    counts = {}
    for r in rows:
        counts[r["outcome"]] = counts.get(r["outcome"], 0) + 1
    prev = {}
    if os.path.exists(OUT):
        with open(OUT) as f:
            prev = {r["case"]: r for r in json.load(f).get("rows", [])}
    prev.update({r["case"]: r for r in rows})
    allrows = list(prev.values())
    ok = all(r["outcome"] in ("stamped", "refreshed") for r in allrows)
    out = {"check": "stamp_setups", "ok": ok, "date_pin": DATE_PIN, "code_rev": cases.setup_code_rev(),
           "counts_this_run": counts,
           "counts": {k: sum(r["outcome"] == k for r in allrows) for k in sorted({r["outcome"] for r in allrows})},
           "wall_s_this_run": round(time.perf_counter() - t0, 1), "rows": allrows}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    grid.write_json(OUT, out)
    grid.log(f"stamp setups: {len(rows)} cases, {counts}")
    print(counts, "ok:", ok, "->", OUT)
    return 0 if all(r["outcome"] in ("stamped", "refreshed") for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
