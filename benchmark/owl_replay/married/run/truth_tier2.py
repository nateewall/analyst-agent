"""Owl per-path truth (evaluation yardstick only) for the Tier 2 truth set (grid_married tier2_truth_f03): the
loop of run/truth_phase.py, with the setups read from the Tier 2 setup cache (rules/cases2.load_run_setup2,
strategies only: no solve, no cache write, nothing built under the F03 patch) and each cell marked tier "2".
Importing truth_phase pins cases.date, installs the F03 patch (vpatch) and Owl's decision recording, as for the
Tier 1 cells. One cell at a time.
(Tier 2 audit round 2) The CPU lock is held across consecutive cells for up to --lock-batch seconds (truth_phase's
LockBatch; default 300 here) and released before the next cell after that, so a job that takes the lock in chunks of
minutes no longer starves this one (per-cell locking got one 12-second cell per 6-14 minutes). Each cell's output
file is checked again once the lock is held, so two drivers on the same set do not repeat a cell. --lock-batch 0 is
the old per-cell lock. The cells themselves are unchanged.

usage: CFG=F03 truth_tier2.py [--set tier2_truth_f03] [--cases a,b] [--no-dec] [--lock-batch SECONDS]
       CFG=today truth_tier2.py --set tier2_truth_today      (Tier 2 audit round 1: b_m's first term for couples)
Output: raw/truth/<case>/<plan>__<scenario>__mc100__owl-<CFG>.json (+ .dec.npz for F03)
"""

import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grid  # noqa: E402
import truth_phase as tp  # noqa: E402  (pins the date; with CFG=F03 imports vpatch and the recorder)

import numpy as np  # noqa: E402

import cases2  # noqa: E402
import grid_married as gm  # noqa: E402
import rules2  # noqa: E402

CFG = tp.CFG
BANK = tp.BANK


LOCK_BATCH_DEFAULT = 300.0


def main(argv):
    lock = tp.LockBatch(float(argv[argv.index("--lock-batch") + 1]) if "--lock-batch" in argv else LOCK_BATCH_DEFAULT)
    try:
        return _main(argv, lock)
    finally:
        lock.release(force=True)


def _main(argv, lock):
    name = argv[argv.index("--set") + 1] if "--set" in argv else "tier2_truth_f03"
    assert name in ("tier2_truth_f03", "tier2_truth_today"), f"not a Tier 2 truth set: {name}"
    cells = gm.truth_cells(name)
    bad = {c[3] for c in cells} - {CFG}
    assert not bad, f"set {name} has cells for CFG {bad}; run it with that CFG"
    only = set(argv[argv.index("--cases") + 1].split(",")) if "--cases" in argv else None
    rec = CFG != "today" and "--no-dec" not in argv
    todo = [(c, sc, p) for c, p, sc, _ in cells if (only is None or c in only)
            and not os.path.exists(grid.truth_path(c, p, sc, BANK, CFG))]
    grid.log(f"tier2 truth CFG={CFG} {name}: {len(todo)} cells missing (of {len(cells)})")
    t0 = time.perf_counter()
    rs_cache = {}
    done = err = 0
    for case, sc, p in todo:
        path = grid.truth_path(case, p, sc, BANK, CFG)
        if os.path.exists(path):
            continue
        if case not in rs_cache:
            rs_cache.clear()
            try:
                rs_cache[case] = cases2.load_run_setup2(case, with_rules=False)
            except cases2.cases.CacheMiss as e:
                raise SystemExit(f"{e}; build the Tier 2 setups first (cases/run_tier2.py)") from None
        rs = rs_cache[case]
        lock.acquire(f"tier2 truth {case} {p} {sc}")
        try:
            if os.path.exists(path):  # (round 2) another driver finished it while this one waited for the lock
                continue
            t = time.perf_counter()
            try:
                if rec:
                    tp.vpatch.CALLS.clear()
                    tp.REC["on"] = True
                o = tp.truth_cell.run(rs, p, sc, BANK)
                tp.REC["on"] = False
                o.update(setup_from_cache=True, date_pin=tp.DATE_PIN, married_rev=tp.MARRIED_REV, mapping="tier2",
                         tier="2", tier2_rev=rules2.TIER2_REV)
                if rec and o.get("status") == "ok":
                    calls = list(tp.vpatch.CALLS)
                    dec = tp.decisions(calls, rs.horizon)
                    dpath = path[:-5] + ".dec.npz"
                    os.makedirs(os.path.dirname(dpath), exist_ok=True)
                    np.savez_compressed(dpath + ".tmp.npz", **dec)
                    os.replace(dpath + ".tmp.npz", dpath)
                    o["decisions_file"] = os.path.basename(dpath)
                    o["decisions_note"] = ("per person *_x_i (P, I, N) and *_w_i (P, I, 4, N); *_x and *_w household "
                                           "sums; spend_* the maxSpending batch, beq_* the maxBequest batch (funded "
                                           "paths, in their order); nominal dollars; NaN where unsolved")
                    o["spending_batch_diag"] = tp.diag_summary(calls)
                    o["vpatch"] = tp.vpatch.describe()
                    tp.vpatch.CALLS.clear()
                grid.write_json(path, o)
                done += 1
            except Exception as error:  # noqa: BLE001
                tp.REC["on"] = False
                err += 1
                grid.log(f"ERROR tier2 truth {CFG} {case} {p} {sc}: {type(error).__name__}: {error}\n"
                         f"{traceback.format_exc()}")
                continue
            wall = time.perf_counter() - t
        finally:
            lock.release()
        fig = o.get("figures") or {}
        grid.log(f"tier2 truth {CFG} {case} {p} {sc}: {o.get('status')} {wall:.1f}s "
                 f"success={fig.get('probability_of_success')} [{done + err}/{len(todo)}]")
    grid.log(f"tier2 truth CFG={CFG} {name} finished: {done} cells, {err} errors, "
             f"{(time.perf_counter() - t0) / 60:.1f} min wall")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
