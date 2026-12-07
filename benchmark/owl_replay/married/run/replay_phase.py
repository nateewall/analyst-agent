"""(married copy of broad/run/replay_phase.py; change: cases.date pinned to 2026-12-06 in each worker)

Run the replay cells of one phase in a pool of worker processes, holding the CPU lock for the
whole phase (the workers are this process's children). Resumable: a cell whose JSON exists is
skipped. Cells are written exactly as run_cell.py writes them (run_cell.cell), to
raw/replay/<case>/<plan>__<scenario>__<bank>__<variant>.json.

usage: replay_phase.py <phase> [--workers 4] [--cases a,b] [--banks mc100,s1001x1000] [--no-lock]
  phase: base (the base scenario) | scen (the other 10 scenarios) | all
"""

import multiprocessing as mp
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grid  # noqa: E402

for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[k] = "1"
os.environ["ANALYST_AGENT_ENGINES"] = "owl"
assert os.environ.get("CFG", "today") == "today"

_W = {}


def _init():
    grid.drop_inherited_lock()
    sys.path.insert(0, grid.RULES)
    import numpy as np

    np.seterr(all="ignore")
    import warnings

    warnings.filterwarnings("ignore")
    import cases
    import rules
    import run_cell

    grid.pin_date(cases)  # (married) the setup cache key's date (design F.2 step 2)
    _W.update(cases=cases, rules=rules, run_cell=run_cell, rs={})


def _rs(case):
    if case not in _W["rs"]:
        _W["rs"].clear()
        t = time.perf_counter()
        rs = _W["cases"].load_run_setup(case, require_cache=True)  # (audit round 1) CacheMiss: no solve, no write
        assert rs.from_cache, f"{case}: setup not read from the cache (run prep_setup.py first)"
        _W["rs"][case] = (rs, time.perf_counter() - t)
    return _W["rs"][case]


def work(job):
    """job: (case, scenario, bank, [(plan, variant), ...]). Returns per-cell summaries."""
    case, scenario, bank, pv = job
    run_cell = _W["run_cell"]
    out = []
    try:
        rs, setup_s = _rs(case)
        inputs = _W["cases"].scenario_inputs(rs, scenario, bank)
    except Exception as error:  # noqa: BLE001
        msg = f"{type(error).__name__}: {error}"
        grid.log(f"ERROR replay {case} {scenario} {bank}: {msg}\n{traceback.format_exc()}")
        return [(case, p, scenario, bank, v, "error", msg, 0.0) for p, v in pv]
    for p, v in pv:
        path = grid.replay_path(case, p, scenario, bank, v)
        if os.path.exists(path):
            continue
        t = time.perf_counter()
        try:
            c = run_cell.cell(rs, p, scenario, bank, v, _W["rules"].PRIMARY, True, inputs)
            c["setup_s"] = round(setup_s, 3)
            grid.write_json(path, c)
            out.append((case, p, scenario, bank, v, c["status"], None, time.perf_counter() - t))
        except Exception as error:  # noqa: BLE001
            msg = f"{type(error).__name__}: {error}"
            grid.log(f"ERROR replay {case} {p} {scenario} {bank} {v}: {msg}\n{traceback.format_exc()}")
            out.append((case, p, scenario, bank, v, "error", msg, time.perf_counter() - t))
    return out


def jobs_for(phase, cases_, banks):
    scen = {"base": ("base",), "scen": grid.SCENARIOS[1:], "all": grid.SCENARIOS}[phase]
    jobs = []
    for case in cases_:
        cells = [c for c in grid.replay_cells(case, scen) if c[2] in banks]
        groups = {}
        for p, sc, b, v in cells:
            if not os.path.exists(grid.replay_path(case, p, sc, b, v)):
                groups.setdefault((sc, b), []).append((p, v))
        for (sc, b), pv in groups.items():
            jobs.append((case, sc, b, pv))
    # big bank first (longest jobs), then by scenario order, cases interleaved
    jobs.sort(key=lambda j: (j[2] != grid.BANK_BIG, grid.SCENARIOS.index(j[1])))
    return jobs


def main(argv):
    phase = argv[0]
    workers = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 4
    cases_ = argv[argv.index("--cases") + 1].split(",") if "--cases" in argv else grid.ok_cases()
    banks = argv[argv.index("--banks") + 1].split(",") if "--banks" in argv else [grid.BANK_SMALL, grid.BANK_BIG]
    jobs = jobs_for(phase, cases_, banks)
    n_cells = sum(len(j[3]) for j in jobs)
    grid.log(f"replay phase {phase}: {len(jobs)} jobs, {n_cells} cells missing, {workers} workers, banks {banks}")
    if not jobs:
        return 0

    def run():
        t0 = time.perf_counter()
        done = err = 0
        cpu = 0.0
        with mp.get_context("fork").Pool(workers, initializer=_init) as pool:
            for res in pool.imap_unordered(work, jobs, chunksize=1):
                for case, p, sc, b, v, status, msg, wall in res:
                    done += 1
                    cpu += wall
                    err += status == "error"
                if done and (done % 200 < len(res) or done == n_cells):
                    el = time.perf_counter() - t0
                    eta = el / done * (n_cells - done)
                    grid.log(f"replay phase {phase}: {done}/{n_cells} cells, {err} errors, "
                             f"{el / 60:.1f} min elapsed, cell cpu {cpu:.0f}s, eta {eta / 60:.1f} min")
        grid.log(f"replay phase {phase} finished: {done} cells, {err} errors, "
                 f"{(time.perf_counter() - t0) / 60:.1f} min wall, {cpu:.0f}s summed cell time")

    if "--no-lock" in argv:
        run()
    else:
        with grid.cpu_lock(f"replay phase {phase}"):
            run()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
