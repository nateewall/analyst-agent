"""The married pilot grid: every replay and truth cell of the pilot, by set (married/design.md F.3, F.4, with
the owner's overrides for the one-spec pilot).

Overrides to the design (owner, for this pilot):
- pilot records: IV-1 r0-r7 only (8 records; BU-4 goes to the full married grid later);
- single versions (<record>@single) of the 8 records, as F.4;
- the single side grid on the 52 broad single cases, as F.4 (E1 cells + VM1/VM5/VM4), against the stored
  single truth (no new single truth);
- S2 in full on IV-1 r0-r7 (V0, V7, VS1 on mc100 x 10 scenarios x 2 plans + V0 base s1001x1000 x 2 = 62
  replay, 20 F03 each); S2-60 and S1 on the base scenario (6 replay + 2 F03 each); xmax167 on the base
  scenario, optimized plan (V0, V7 mc100 + 1 F03 each);
- "today" truth: base scenario x 2 plans for the 8 married (M1) records only;
- no Tier 2 cells (rules2.py and the two-person vcases belong to the full-grid step).
Added in audit round 1 (not in the owner's cell counts, kept as its own set so it can be run or dropped):
- s2_dir: VS1 and V7 on the base scenario s1001x1000 x 2 plans for the 8 IV-1@S2 records (32 cells), so the
  direction check of design D.3 item 5 can be applied to VS1 (the S2 set has only V0 on s1001x1000).

faster_healthcare_costs duplicates stress_healthcare path for path: it keeps its replay cells in the single
grid (grid.replay_cells, schema parity) and is left out of every new set and of every total (SCEN10).

Replay cells are (case, plan, scenario, bank, variant), written by run/replay_married.py to
raw/replay/<case>/<plan>__<scenario>__<bank>__<variant>.json. Truth cells are (case, plan, scenario, cfg),
run by CFG=<cfg> run/truth_phase.py --set <set>, written to raw/truth/<case>/... . A cell whose file exists is
done (every driver skips it).

(full grid) Sets named full_* (distinct from the pilot sets) hold the full married grid, built from the married
manifest's entries with grid_step "full" and status ok (cases/run_married.py), so a record Owl cannot fund
(owl_failed) or the replay refuses has no cell:
- full_m1: per ok M1 record of the 11 other specs, the pilot's per-record set (m1_cells: grid.replay_cells 252 +
  VM1 22 + VM5 22 + VM4 11 = 307); full_truth_m1_f03: F03, 10 scenarios x 2 plans (20); full_truth_m1_today:
  "today", base scenario x 2 plans, for draws r0 and r1 of every spec;
- full_single_version: <record>@single, draws r0-r3, only where both the single version and the M1 record are
  ok (the pair is what T6 uses): single_version_cells (110) + full_truth_single_version F03 (20);
- full_s2, full_s2_dir: S2 in full on BU-4 (s2_cells 62, s2_dir_cells 4) + full_truth_s2 F03 (20);
- full_s2_base: S2 on every other ok record, base scenario (s_base_cells 6) + full_truth_s2_base F03 (2);
- full_s2_60, full_s1: S2-60 and S1 on every ok record (BU-4 included), base scenario (6) + F03 (2).
No xmax167 in the full grid.

usage: grid_married.py            prints the cell counts by set (and how many exist)
       grid_married.py --full     (full grid) the full_* sets only, with the expected compute from the pilot's
                                  measured per-cell times (raw/replay and raw/truth wall_s of the pilot cells)
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grid  # noqa: E402

PILOT_SPEC = "IV-1"
PILOT_RECORDS = tuple(f"{PILOT_SPEC}_r{k}" for k in range(8))
SCEN11 = grid.SCENARIOS
SCEN10 = tuple(s for s in grid.SCENARIOS if s != "faster_healthcare_costs")
PLANS = grid.PLANS
SMALL, BIG = grid.BANK_SMALL, grid.BANK_BIG


def arm(record, a):
    return record if a == "M1" else f"{record}@{a}"


def single_cases():
    """The 52 single cases of the broad run (status ok in the broad manifest)."""
    return tuple(grid.single_ok_cases())


# ------------------------------------------------------------------ replay sets


def _vm_cells(case, plans_vm4=("optimized",)):
    """VM1 and VM5 on mc100 x 10 scenarios x 2 plans and on s1001x1000 base x 2 plans; VM4 (optimized plan
    only) on mc100 x 10 scenarios and s1001x1000 base."""
    out = []
    for sc in SCEN10:
        for p in PLANS:
            out += [(case, p, sc, SMALL, "VM1"), (case, p, sc, SMALL, "VM5")]
        for p in plans_vm4:
            out.append((case, p, sc, SMALL, "VM4"))
    for p in PLANS:
        out += [(case, p, "base", BIG, "VM1"), (case, p, "base", BIG, "VM5")]
    for p in plans_vm4:
        out.append((case, p, "base", BIG, "VM4"))
    return out


def m1_cells(case):
    """F.3, per married record: the single grid (252, grid.replay_cells), VM1 and VM5 (22 each), VM4 (11)."""
    return [(case, p, sc, b, v) for p, sc, b, v in grid.replay_cells(case)] + _vm_cells(case)


def single_version_cells(case):
    """F.4 single version: V0, V6, V7, VM1, VM5 on mc100 x 10 scenarios x 2 plans (100) + VM4 optimized (10)."""
    out = []
    for sc in SCEN10:
        for p in PLANS:
            out += [(case, p, sc, SMALL, v) for v in ("V0", "V6", "V7", "VM1", "VM5")]
        out.append((case, "optimized", sc, SMALL, "VM4"))
    return out


def side_e1_cells(case):
    """F.4 single side grid, the E1 part: V0 on mc100 x 11 scenarios x 2 plans; V1-V7 on base mc100 x 2 plans
    (V4 on the optimized plan only); V0 on base s1001x1000 x 2 plans. 37 cells a case (1,924 for 52)."""
    out = [(case, p, sc, SMALL, "V0") for sc in SCEN11 for p in PLANS]
    for p in PLANS:
        out += [(case, p, "base", SMALL, v) for v in grid.ALL_VARIANTS[1:] if not (v == "V4" and p != "optimized")]
    out += [(case, p, "base", BIG, "V0") for p in PLANS]
    return out


def side_vm_cells(case):
    """F.4 single side grid, the new variants: VM1, VM5 (20 each) and VM4 (10) on mc100 x 10 scenarios, and
    VM1/VM5/VM4 on base s1001x1000 (5). 55 cells a case (2,860 for 52)."""
    return _vm_cells(case)


def s2_cells(case):
    """F.4 S2 in full (override): V0, V7, VS1 on mc100 x 10 scenarios x 2 plans (60) + V0 base s1001x1000 x 2."""
    out = [(case, p, sc, SMALL, v) for sc in SCEN10 for p in PLANS for v in ("V0", "V7", "VS1")]
    return out + [(case, p, "base", BIG, "V0") for p in PLANS]


def s2_dir_cells(case):
    """(audit round 1) D.3 item 5 for VS1 (and V7, for parity): VS1, V7 on base s1001x1000 x 2 plans (4)."""
    return [(case, p, "base", BIG, v) for p in PLANS for v in ("VS1", "V7")]


def s_base_cells(case):
    """F.4 S2-60 and S1: base scenario, V0, V7, VS1 on mc100 x 2 plans (6)."""
    return [(case, p, "base", SMALL, v) for p in PLANS for v in ("V0", "V7", "VS1")]


def xmax_cells(case):
    """F.4 xmax 167: base scenario, optimized plan, V0 and V7 on mc100 (2)."""
    return [(case, "optimized", "base", SMALL, v) for v in ("V0", "V7")]


REPLAY_SETS = {
    "m1": lambda: [c for r in PILOT_RECORDS for c in m1_cells(r)],
    "single_version": lambda: [c for r in PILOT_RECORDS for c in single_version_cells(arm(r, "single"))],
    "side_e1": lambda: [c for k in single_cases() for c in side_e1_cells(k)],
    "side_vm": lambda: [c for k in single_cases() for c in side_vm_cells(k)],
    "s2": lambda: [c for r in PILOT_RECORDS for c in s2_cells(arm(r, "S2"))],
    "s2_dir": lambda: [c for r in PILOT_RECORDS for c in s2_dir_cells(arm(r, "S2"))],  # (audit round 1)
    "s2_60": lambda: [c for r in PILOT_RECORDS for c in s_base_cells(arm(r, "S2-60"))],
    "s1": lambda: [c for r in PILOT_RECORDS for c in s_base_cells(arm(r, "S1"))],
    "xmax167": lambda: [c for r in PILOT_RECORDS for c in xmax_cells(arm(r, "xmax167"))],
}

# ------------------------------------------------------------------ truth sets (cfg F03 or today)


def _truth(cases_, plans, scenarios, cfg):
    return [(c, p, sc, cfg) for c in cases_ for p in plans for sc in scenarios]


TRUTH_SETS = {
    "truth_m1_f03": lambda: _truth(PILOT_RECORDS, PLANS, SCEN10, "F03"),
    "truth_m1_today": lambda: _truth(PILOT_RECORDS, PLANS, ("base",), "today"),
    "truth_single_version": lambda: _truth([arm(r, "single") for r in PILOT_RECORDS], PLANS, SCEN10, "F03"),
    "truth_s2": lambda: _truth([arm(r, "S2") for r in PILOT_RECORDS], PLANS, SCEN10, "F03"),
    "truth_s2_60": lambda: _truth([arm(r, "S2-60") for r in PILOT_RECORDS], PLANS, ("base",), "F03"),
    "truth_s1": lambda: _truth([arm(r, "S1") for r in PILOT_RECORDS], PLANS, ("base",), "F03"),
    "truth_xmax167": lambda: _truth([arm(r, "xmax167") for r in PILOT_RECORDS], ("optimized",), ("base",), "F03"),
}


# ------------------------------------------------------------------ (full grid) the full_* sets

FULL_S2_SPEC = "BU-4"  # S2 in full (catalog_married.FULL_S2_SPEC; not imported here: no Owl before a fork)
FULL_TODAY_DRAWS = (0, 1)
_MAN = {}


def _manifest_cached():
    """grid.manifest(), re-read when manifest.json changes (mtime)."""
    path = os.path.join(grid.CASES_DIR, "manifest.json")
    mt = os.path.getmtime(path)
    if _MAN.get("mtime") != mt:
        _MAN.update(mtime=mt, m=grid.manifest())
    return _MAN["m"]


def full_ok(arm):
    """The full grid's ok case ids under an arm, in manifest order."""
    return tuple(e["id"] for e in _manifest_cached()["cases"]
                 if e.get("grid_step") == "full" and e["arm"] == arm and e["status"] == "ok")


def _rid(case):
    return case.split("@", 1)[0]


def full_m1():
    return full_ok("M1")


def full_single_pairs():
    """Single versions that are ok and whose M1 record is ok (the T6 pairs)."""
    m1 = set(full_m1())
    return tuple(c for c in full_ok("single") if _rid(c) in m1)


def full_s2_in_full():
    return tuple(c for c in full_ok("S2") if c.startswith(FULL_S2_SPEC + "_"))


def full_s2_base():
    return tuple(c for c in full_ok("S2") if not c.startswith(FULL_S2_SPEC + "_"))


def full_today_records():
    return tuple(r for r in full_m1() if int(r.rsplit("_r", 1)[1]) in FULL_TODAY_DRAWS)


REPLAY_SETS.update({
    "full_m1": lambda: [c for r in full_m1() for c in m1_cells(r)],
    "full_single_version": lambda: [c for k in full_single_pairs() for c in single_version_cells(k)],
    "full_s2": lambda: [c for k in full_s2_in_full() for c in s2_cells(k)],
    "full_s2_dir": lambda: [c for k in full_s2_in_full() for c in s2_dir_cells(k)],
    "full_s2_base": lambda: [c for k in full_s2_base() for c in s_base_cells(k)],
    "full_s2_60": lambda: [c for k in full_ok("S2-60") for c in s_base_cells(k)],
    "full_s1": lambda: [c for k in full_ok("S1") for c in s_base_cells(k)],
})
TRUTH_SETS.update({
    "full_truth_m1_f03": lambda: _truth(full_m1(), PLANS, SCEN10, "F03"),
    "full_truth_m1_today": lambda: _truth(full_today_records(), PLANS, ("base",), "today"),
    "full_truth_single_version": lambda: _truth(full_single_pairs(), PLANS, SCEN10, "F03"),
    "full_truth_s2": lambda: _truth(full_s2_in_full(), PLANS, SCEN10, "F03"),
    "full_truth_s2_base": lambda: _truth(full_s2_base(), PLANS, ("base",), "F03"),
    "full_truth_s2_60": lambda: _truth(full_ok("S2-60"), PLANS, ("base",), "F03"),
    "full_truth_s1": lambda: _truth(full_ok("S1"), PLANS, ("base",), "F03"),
})
FULL_SETS = tuple(k for k in list(REPLAY_SETS) + list(TRUTH_SETS) if k.startswith("full_"))
# which pilot set's measured cell times stand in for a full set
PILOT_TIME_SOURCE = {"full_m1": "m1", "full_single_version": "single_version", "full_s2": "s2", "full_s2_dir": "s2_dir",
                     "full_s2_base": "s2", "full_s2_60": "s2_60", "full_s1": "s1",
                     "full_truth_m1_f03": "truth_m1_f03", "full_truth_m1_today": "truth_m1_today",
                     "full_truth_single_version": "truth_single_version", "full_truth_s2": "truth_s2",
                     "full_truth_s2_base": "truth_s2", "full_truth_s2_60": "truth_s2_60", "full_truth_s1": "truth_s1"}


def _cell_wall(path):
    import json

    with open(path) as f:
        d = json.load(f)
    return d.get("status"), d.get("wall_s"), d.get("horizon")


def pilot_cell_times():
    """The pilot's measured per-cell wall time (s), from its cell files: replay by (set, bank, variant), truth by
    set; skipped cells (V4 on the base plan) are left out. Also each set's mean horizon."""
    import statistics as st

    rep, tru, hz = {}, {}, {}
    for name in ("m1", "single_version", "s2", "s2_dir", "s2_60", "s1"):
        for c in replay_cells(name):
            status, w, h = _cell_wall(grid.replay_path(*c))
            if status == "ok" and w is not None:
                rep.setdefault((name, c[3], c[4]), []).append(float(w))
                hz.setdefault(name, []).append(h)
    for name in ("truth_m1_f03", "truth_m1_today", "truth_single_version", "truth_s2", "truth_s2_60", "truth_s1"):
        for case, p, sc, cfg in truth_cells(name):
            status, w, h = _cell_wall(grid.truth_path(case, p, sc, grid.BANK_SMALL, cfg))
            if status == "ok" and w is not None:
                tru.setdefault(name, []).append(float(w))
    return ({k: st.mean(v) for k, v in rep.items()}, {k: st.mean(v) for k, v in tru.items()},
            {k: st.mean(v) for k, v in hz.items() if v and v[0] is not None})


def full_compute(workers=4):
    """(full grid) Expected compute of each full_* set from the pilot's measured per-cell times. Replay cells run
    on `workers` processes (wall = summed cell time / workers); a truth cell's wall_s is already the wall of its
    own 4-process Owl pool (cells run one after another). Returns {set: {...}} and totals."""
    rep_t, tru_t, _ = pilot_cell_times()
    out = {}
    for name in FULL_SETS:
        src = PILOT_TIME_SOURCE[name]
        if name in REPLAY_SETS:
            cells = replay_cells(name)
            fallback = {}
            for (s_, b, v), t in rep_t.items():
                fallback.setdefault((b, v), []).append(t)
            cpu = 0.0
            for c in cells:
                t = rep_t.get((src, c[3], c[4]))
                if t is None:  # e.g. a variant the source set lacks: the mean over every pilot set
                    t = sum(fallback[(c[3], c[4])]) / len(fallback[(c[3], c[4])])
                cpu += t
            out[name] = {"kind": "replay", "cells": len(cells), "done": sum(map(replay_done, cells)),
                         "pilot_source": src, "cell_s": round(cpu, 1), "wall_s": round(cpu / workers, 1)}
        else:
            cells = truth_cells(name)
            t = tru_t[src]
            out[name] = {"kind": f"truth {cells[0][3] if cells else '?'}", "cells": len(cells),
                         "done": sum(map(truth_done, cells)), "pilot_source": src,
                         "pilot_s_per_cell": round(t, 2), "cell_s": round(t * len(cells), 1),
                         "wall_s": round(t * len(cells), 1)}
    tot = {"replay_wall_h": round(sum(v["wall_s"] for v in out.values() if v["kind"] == "replay") / 3600, 2),
           "truth_wall_h": round(sum(v["wall_s"] for v in out.values() if v["kind"] != "replay") / 3600, 2)}
    tot["total_wall_h"] = round(tot["replay_wall_h"] + tot["truth_wall_h"], 2)
    tot["replay_cells"] = sum(v["cells"] for v in out.values() if v["kind"] == "replay")
    tot["truth_cells"] = sum(v["cells"] for v in out.values() if v["kind"] != "replay")
    return out, tot


def replay_cells(set_name):
    return REPLAY_SETS[set_name]()


def truth_cells(set_name):
    return TRUTH_SETS[set_name]()


def replay_done(c):
    return os.path.exists(grid.replay_path(*c))


def truth_done(c):
    case, p, sc, cfg = c
    return os.path.exists(grid.truth_path(case, p, sc, grid.BANK_SMALL, cfg))


def counts():
    rows = {}
    for name in REPLAY_SETS:
        cells = replay_cells(name)
        assert len(set(cells)) == len(cells), f"{name}: duplicate cells"
        rows[name] = {"kind": "replay", "cells": len(cells), "done": sum(map(replay_done, cells)),
                      "cases": len({c[0] for c in cells})}
    for name in TRUTH_SETS:
        cells = truth_cells(name)
        assert len(set(cells)) == len(cells), f"{name}: duplicate cells"
        rows[name] = {"kind": f"truth {cells[0][3] if cells else '?'}", "cells": len(cells),  # (full grid) may be empty
                      "done": sum(map(truth_done, cells)),
                      "cases": len({c[0] for c in cells})}
    return rows


def main_full():
    """(full grid) The full_* sets: cells, done, cases, expected compute from the pilot's per-cell times."""
    rows, tot = full_compute()
    print(f"{'set':28s} {'kind':12s} {'cases':>5s} {'cells':>6s} {'done':>6s} {'pilot set':>22s} {'cell h':>7s} {'wall h':>7s}")
    for name, r in rows.items():
        cells = replay_cells(name) if name in REPLAY_SETS else truth_cells(name)
        print(f"{name:28s} {r['kind']:12s} {len({c[0] for c in cells}):5d} {r['cells']:6d} {r['done']:6d} "
              f"{r['pilot_source']:>22s} {r['cell_s'] / 3600:7.2f} {r['wall_s'] / 3600:7.2f}")
    print(f"TOTAL replay {tot['replay_cells']} cells, {tot['replay_wall_h']} h wall on 4 workers; truth "
          f"{tot['truth_cells']} cells, {tot['truth_wall_h']} h wall; all {tot['total_wall_h']} h")
    return rows, tot


def main():
    rows = counts()
    print(f"{'set':22s} {'kind':12s} {'cases':>5s} {'cells':>6s} {'done':>6s}")
    tot = {}
    for name, r in rows.items():
        print(f"{name:22s} {r['kind']:12s} {r['cases']:5d} {r['cells']:6d} {r['done']:6d}")
        t = tot.setdefault(r["kind"], [0, 0])
        t[0] += r["cells"]
        t[1] += r["done"]
    for k, (c, d) in tot.items():
        print(f"{'TOTAL ' + k:35s} {c:12d} {d:6d}")
    return rows


# (Tier 2) the vcases couples (rules/rules2.py): sets tier2, tier2_rev and tier2_truth_f03, defined in run/grid_tier2.py;
# run by run/replay_tier2.py and CFG=F03 run/truth_tier2.py (replay_married.py and truth_phase.py read the Tier 1
# setup cache only, so they stop at a cache miss on these sets). Not full_* sets: FULL_SETS leaves them out.
import grid_tier2  # noqa: E402

REPLAY_SETS.update(grid_tier2.REPLAY_SETS2)
TRUTH_SETS.update(grid_tier2.TRUTH_SETS2)


if __name__ == "__main__":
    main_full() if "--full" in sys.argv else main()
