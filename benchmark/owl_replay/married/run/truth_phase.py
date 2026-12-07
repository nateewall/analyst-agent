"""(married copy of broad/run/truth_phase.py) Changes: cases.date is pinned to 2026-12-06 (grid.pin_date)
(audit round 1: setups are read with require_cache=True, so a missing or stale cache exits before any solve or
cache write) and each cell records date_pin and married_rev; the decision recording keeps, for a couple, Owl's per-person
x_in and w_ijn (dec_x_i, dec_w_i; spend_x_i/spend_w_i, beq_x_i/beq_w_i in the .dec.npz) and the existing
keys become household sums (equal to person 0's under M1). A single case is recorded as before.

Owl per-path truth (evaluation yardstick only, no re-solve logic) for a list of cells, one cell at
a time, each under the CPU lock. Uses rules/truth_cell.run unchanged; the plans come from the
run-setup cache built by prep_setup.py with Owl as committed (asserted: from_cache), so the F03
patch never touches the plans the replay uses.

usage: CFG=F03|today truth_phase.py <scenarios> [--cases a,b] [--plans optimized,base] [--no-dec]
       CFG=F03|today truth_phase.py --set <grid_married truth set>[,<set>...] [--cases a,b] [--no-dec]
                                    [--lock-batch SECONDS]
  --lock-batch S (full grid run): keep the CPU lock across consecutive cells until S seconds have passed since it was
  taken, then release it before the next cell (default 0: the lock is taken and released for each cell, as before).
  With another job taking the lock in chunks of minutes, a per-cell lock gets one cell between that job's chunks;
  a batch of a few minutes shares the CPU about evenly. The cells themselves are unchanged.
  scenarios: comma list, "base", "scen" (the 10 non-base scenarios) or "all"
Output: raw/truth/<case>/<plan>__<scenario>__mc100__owl-<CFG>.json (+ .dec.npz with Owl's
per-path conversions and withdrawals by account, F03 only).

Decision recording (F03 only, read only): Plan.solve is wrapped outside vpatch's own wrapper;
after each solve that ends "solved" it copies x_in (conversions) and w_ijn (withdrawals by
account), nominal dollars, into the per-solve diagnostics vpatch already returns from the pool.
Nothing Owl computes is changed.
"""

import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grid  # noqa: E402

CFG = os.environ.get("CFG", "today")
assert CFG in ("today", "F03"), CFG
os.environ["ANALYST_AGENT_ENGINES"] = "owl"
sys.path.insert(0, grid.RULES)
import truth_cell  # noqa: E402  (imports vpatch first when CFG != today)

import numpy as np  # noqa: E402

import cases  # noqa: E402

DATE_PIN = grid.pin_date(cases)  # (married) the setup cache key's date
MARRIED_REV = "married1"
BANK = grid.BANK_SMALL
REC = {"on": False}
if CFG != "today":
    import vpatch  # noqa: E402  (already imported by truth_cell)
    from owlplanner.plan import Plan  # noqa: E402

    assert vpatch.CFG == CFG
    _inner = Plan.solve

    def _rec_solve(self, objective, options=None):
        try:
            return _inner(self, objective, options)
        finally:
            if REC["on"]:
                d = getattr(vpatch._tl, "last", None)
                if d is not None and str(getattr(self, "caseStatus", "")) == "solved":
                    n = int(self.N_n)
                    if int(self.N_i) == 1:
                        d["dec_x"] = np.array(self.x_in[0, :n], dtype=float)
                        d["dec_w"] = np.array(self.w_ijn[0, :, :n], dtype=float)
                    else:  # (married) household sums, plus each person's rows
                        d["dec_x_i"] = np.array(self.x_in[:, :n], dtype=float)
                        d["dec_w_i"] = np.array(self.w_ijn[:, :, :n], dtype=float)
                        d["dec_x"] = d["dec_x_i"].sum(axis=0)
                        d["dec_w"] = d["dec_w_i"].sum(axis=0)

    Plan.solve = _rec_solve


def decisions(calls, n_years):
    """From vpatch.CALLS of one cell: the maxSpending batch (all paths) and the maxBequest batch
    (funded paths), per path conversions (P, N) and withdrawals (P, 4, N); NaN where unsolved."""
    out = {}
    for tag, c in zip(("spend", "beq"), calls[:2], strict=False):
        diags = c["diags"]
        P = len(diags)
        x = np.full((P, n_years), np.nan)
        w = np.full((P, 4, n_years), np.nan)
        people = max([d["dec_x_i"].shape[0] for d in diags if "dec_x_i" in d] or [0])
        if people:  # (married) per person: x (P, I, N), w (P, I, 4, N)
            xi = np.full((P, people, n_years), np.nan)
            wi = np.full((P, people, 4, n_years), np.nan)
        for k, d in enumerate(diags):
            if "dec_x" in d:
                x[k] = d["dec_x"][:n_years]
                w[k] = d["dec_w"][:, :n_years]
            if people and "dec_x_i" in d:
                xi[k] = d["dec_x_i"][:, :n_years]
                wi[k] = d["dec_w_i"][:, :, :n_years]
        out[f"{tag}_x"] = np.round(x, 2)
        out[f"{tag}_w"] = np.round(w, 2)
        if people:
            out[f"{tag}_x_i"] = np.round(xi, 2)
            out[f"{tag}_w_i"] = np.round(wi, 2)
    return out


def diag_summary(calls):
    """Per path, the maxSpending batch's convergence facts (vpatch diagnostics)."""
    if not calls:
        return None
    diags = calls[0]["diags"]
    return {k: [d.get(k) for d in diags] for k in ("cv", "osc", "iters", "walkback", "fallback")}


class LockBatch:
    """(full grid run) The CPU lock held across consecutive cells for up to `batch_s` seconds (0: per cell)."""

    def __init__(self, batch_s):
        self.batch_s, self.cm, self.t = batch_s, None, None

    def acquire(self, what):
        if self.cm is None:
            self.cm = grid.cpu_lock(what)
            self.cm.__enter__()
            self.t = time.perf_counter()

    def release(self, force=False):
        if self.cm is not None and (force or self.batch_s <= 0 or time.perf_counter() - self.t >= self.batch_s):
            cm, self.cm = self.cm, None
            cm.__exit__(None, None, None)


def main(argv):
    rec = CFG != "today" and "--no-dec" not in argv
    lock = LockBatch(float(argv[argv.index("--lock-batch") + 1]) if "--lock-batch" in argv else 0.0)
    try:
        return _main(argv, rec, lock)
    finally:
        lock.release(force=True)


def _main(argv, rec, lock):
    if "--set" in argv:  # (married, step 2) the cells of grid_married truth sets (comma list), this CFG only
        import grid_married as gm

        scen_a = argv[argv.index("--set") + 1]
        cells = [c for name in scen_a.split(",") for c in gm.truth_cells(name)]
        if "--cases" in argv:  # (full grid run) only these cases of the set(s), so a set can run spec by spec
            only = set(argv[argv.index("--cases") + 1].split(","))
            cells = [c for c in cells if c[0] in only]
            scen_a += f" [{len(only)} cases]"
        bad = {c[3] for c in cells} - {CFG}
        assert not bad, f"set {scen_a} has cells for CFG {bad}; run it with that CFG"
        n_all = len(cells)
        todo = [(c, sc, p) for c, p, sc, _ in cells if not os.path.exists(grid.truth_path(c, p, sc, BANK, CFG))]
    else:
        scen_a = argv[0]
        scenarios = {"base": ["base"], "scen": list(grid.SCENARIOS[1:]), "all": list(grid.SCENARIOS)}.get(
            scen_a, scen_a.split(","))
        cases_ = argv[argv.index("--cases") + 1].split(",") if "--cases" in argv else grid.ok_cases()
        plans = argv[argv.index("--plans") + 1].split(",") if "--plans" in argv else list(grid.PLANS)
        n_all = len(scenarios) * len(cases_) * len(plans)
        todo = [(c, sc, p) for sc in scenarios for c in cases_ for p in plans
                if not os.path.exists(grid.truth_path(c, p, sc, BANK, CFG))]
    grid.log(f"truth CFG={CFG} {scen_a}: {len(todo)} cells missing (of {n_all})")
    t0 = time.perf_counter()
    rs_cache = {}
    done = err = 0
    total_wall = 0.0
    for case, sc, p in todo:
        path = grid.truth_path(case, p, sc, BANK, CFG)
        if os.path.exists(path):
            continue
        if case not in rs_cache:
            rs_cache.clear()
            try:  # (audit round 1) read the cache only: no setup is built or written under the F03 patch
                rs = cases.load_run_setup(case, require_cache=True)
            except cases.CacheMiss as err:
                raise SystemExit(f"{err}; build the setup with Owl as committed (cases/run_married.py or "
                                 f"run/stamp_setups.py) first") from None
            assert rs.from_cache
            rs_cache[case] = rs
        rs = rs_cache[case]
        lock.acquire(f"truth {case} {p} {sc}")
        try:
            t = time.perf_counter()
            try:
                if rec:
                    vpatch.CALLS.clear()
                    REC["on"] = True
                o = truth_cell.run(rs, p, sc, BANK)
                REC["on"] = False
                o["setup_from_cache"] = True
                o["date_pin"] = DATE_PIN  # (married)
                o["married_rev"] = MARRIED_REV
                if rs.meta:
                    o["mapping"] = rs.meta.get("mapping")
                o["tier"] = "1" if getattr(next(iter(rs.R.values())).P, "I", None) == 2 else "single"  # (step 2)
                if rec and o.get("status") == "ok":
                    calls = list(vpatch.CALLS)
                    dec = decisions(calls, rs.horizon)
                    dpath = path[:-5] + ".dec.npz"
                    os.makedirs(os.path.dirname(dpath), exist_ok=True)
                    np.savez_compressed(dpath + ".tmp.npz", **dec)
                    os.replace(dpath + ".tmp.npz", dpath)
                    o["decisions_file"] = os.path.basename(dpath)
                    o["decisions_note"] = ("(married: *_x_i (P, I, N) and *_w_i (P, I, 4, N) are per person; *_x and *_w "
                                           "are household sums) "
                                           "Owl's per-path decisions, nominal dollars: spend_* from the maxSpending "
                                           "batch (all paths, at each path's own max spending), beq_* from the "
                                           "maxBequest batch (funded paths only, in the order of the funded "
                                           "paths, at the need); x = conversions (P, N), w = withdrawals by "
                                           "account taxable/pretax/roth/hsa (P, 4, N); NaN where unsolved")
                    o["spending_batch_diag"] = diag_summary(calls)
                    o["vpatch"] = vpatch.describe()
                    vpatch.CALLS.clear()
                grid.write_json(path, o)
                done += 1
            except Exception as error:  # noqa: BLE001
                REC["on"] = False
                err += 1
                grid.log(f"ERROR truth {CFG} {case} {p} {sc}: {type(error).__name__}: {error}\n{traceback.format_exc()}")
                continue
            wall = time.perf_counter() - t
        finally:
            lock.release()
        total_wall += wall
        fig = o.get("figures") or {}
        grid.log(f"truth {CFG} {case} {p} {sc}: {o.get('status')} {wall:.1f}s "
                 f"success={fig.get('probability_of_success')} [{done + err}/{len(todo)}, "
                 f"eta {(time.perf_counter() - t0) / (done + err) * (len(todo) - done - err) / 60:.0f} min]")
    grid.log(f"truth CFG={CFG} {scen_a} finished: {done} cells, {err} errors, {total_wall / 60:.1f} min in cells, "
             f"{(time.perf_counter() - t0) / 60:.1f} min wall")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
