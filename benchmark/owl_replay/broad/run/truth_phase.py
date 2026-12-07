"""Owl per-path truth (evaluation yardstick only, no re-solve logic) for a list of cells, one cell at
a time, each under the CPU lock. Uses rules/truth_cell.run unchanged; the plans come from the
run-setup cache built by prep_setup.py with Owl as committed (asserted: from_cache), so the F03
patch never touches the plans the replay uses.

usage: CFG=F03|today truth_phase.py <scenarios> [--cases a,b] [--plans optimized,base] [--no-dec]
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
                    d["dec_x"] = np.array(self.x_in[0, :n], dtype=float)
                    d["dec_w"] = np.array(self.w_ijn[0, :, :n], dtype=float)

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
        for k, d in enumerate(diags):
            if "dec_x" in d:
                x[k] = d["dec_x"][:n_years]
                w[k] = d["dec_w"][:, :n_years]
        out[f"{tag}_x"] = np.round(x, 2)
        out[f"{tag}_w"] = np.round(w, 2)
    return out


def diag_summary(calls):
    """Per path, the maxSpending batch's convergence facts (vpatch diagnostics)."""
    if not calls:
        return None
    diags = calls[0]["diags"]
    return {k: [d.get(k) for d in diags] for k in ("cv", "osc", "iters", "walkback", "fallback")}


def main(argv):
    scen_a = argv[0]
    scenarios = {"base": ["base"], "scen": list(grid.SCENARIOS[1:]), "all": list(grid.SCENARIOS)}.get(
        scen_a, scen_a.split(","))
    cases_ = argv[argv.index("--cases") + 1].split(",") if "--cases" in argv else grid.ok_cases()
    plans = argv[argv.index("--plans") + 1].split(",") if "--plans" in argv else list(grid.PLANS)
    rec = CFG != "today" and "--no-dec" not in argv
    todo = [(c, sc, p) for sc in scenarios for c in cases_ for p in plans
            if not os.path.exists(grid.truth_path(c, p, sc, BANK, CFG))]
    grid.log(f"truth CFG={CFG} {scen_a}: {len(todo)} cells missing (of {len(scenarios) * len(cases_) * len(plans)})")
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
            rs = cases.load_run_setup(case)
            if not rs.from_cache:
                raise SystemExit(f"{case}: setup not read from the cache; run prep_setup.py (Owl as committed) first")
            rs_cache[case] = rs
        rs = rs_cache[case]
        with grid.cpu_lock(f"truth {case} {p} {sc}"):
            t = time.perf_counter()
            try:
                if rec:
                    vpatch.CALLS.clear()
                    REC["on"] = True
                o = truth_cell.run(rs, p, sc, BANK)
                REC["on"] = False
                o["setup_from_cache"] = True
                if rec and o.get("status") == "ok":
                    calls = list(vpatch.CALLS)
                    dec = decisions(calls, rs.horizon)
                    dpath = path[:-5] + ".dec.npz"
                    os.makedirs(os.path.dirname(dpath), exist_ok=True)
                    np.savez_compressed(dpath + ".tmp.npz", **dec)
                    os.replace(dpath + ".tmp.npz", dpath)
                    o["decisions_file"] = os.path.basename(dpath)
                    o["decisions_note"] = ("Owl's per-path decisions, nominal dollars: spend_* from the maxSpending "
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
