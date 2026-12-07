"""Run Tier 2 replay cells (grid_married sets tier2, tier2_rev) in a pool of worker processes, through
rules/run_cell2.cell2, with every setup read from the Tier 2 setup cache (rules/cases2.load_run_setup2: no Owl
solve, no cache write) and cases.date pinned to 2026-12-06 in each worker. Resumable: a cell whose JSON exists
is skipped. The CPU lock is held per chunk of jobs (--chunk jobs, a fresh pool each) and released between
chunks, so another job can take it. No rule here calls Owl or any optimizer.

usage: replay_tier2.py <set>[,<set>...] [--workers 4] [--chunk 24] [--cases a,b] [--banks mc100] [--variants V0,VM2]
                       [--no-lock]
"""

import multiprocessing as mp
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grid  # noqa: E402
import grid_married as gm  # noqa: E402

for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[k] = "1"
os.environ["ANALYST_AGENT_ENGINES"] = "owl"
TIER2_SETS = ("tier2", "tier2_rev")
_W = {}


def _init():
    grid.drop_inherited_lock()
    sys.path.insert(0, grid.RULES)
    import warnings

    import numpy as np

    np.seterr(all="ignore")
    warnings.filterwarnings("ignore")
    import cases
    import cases2
    import rules2
    import run_cell2

    grid.pin_date(cases)
    _W.update(cases=cases, cases2=cases2, rules2=rules2, run_cell2=run_cell2, rs={})


def _rs(case):
    if case not in _W["rs"]:
        _W["rs"].clear()
        t = time.perf_counter()
        rs = _W["cases2"].load_run_setup2(case)
        _W["rs"][case] = (rs, time.perf_counter() - t)
    return _W["rs"][case]


def work(job):
    case, scenario, bank, pv = job
    out = []
    try:
        rs, setup_s = _rs(case)
        inputs = _W["cases"].scenario_inputs(rs, scenario, bank)
    except Exception as error:  # noqa: BLE001
        msg = f"{type(error).__name__}: {error}"
        grid.log(f"ERROR tier2 replay {case} {scenario} {bank}: {msg}\n{traceback.format_exc()}")
        return [(case, p, scenario, bank, v, "error", msg, 0.0) for p, v in pv]
    for p, v in pv:
        path = grid.replay_path(case, p, scenario, bank, v)
        if os.path.exists(path):
            continue
        t = time.perf_counter()
        try:
            c = _W["run_cell2"].cell2(rs, p, scenario, bank, v, _W["rules2"].PRIMARY, True, inputs)
            c["setup_s"] = round(setup_s, 3)
            grid.write_json(path, c)
            out.append((case, p, scenario, bank, v, c["status"], None, time.perf_counter() - t))
        except Exception as error:  # noqa: BLE001
            msg = f"{type(error).__name__}: {error}"
            grid.log(f"ERROR tier2 replay {case} {p} {scenario} {bank} {v}: {msg}\n{traceback.format_exc()}")
            out.append((case, p, scenario, bank, v, "error", msg, time.perf_counter() - t))
    return out


def _arg(argv, flag):
    return argv[argv.index(flag) + 1] if flag in argv else None


def jobs_for_sets(sets, cases_=None, banks=None, variants=None):
    groups = {}
    for s in sets:
        for c in gm.replay_cells(s):
            case, p, sc, b, v = c
            if (cases_ and case not in cases_) or (banks and b not in banks) or (variants and v not in variants):
                continue
            if os.path.exists(grid.replay_path(*c)):
                continue
            g = groups.setdefault((case, sc, b), [])
            if (p, v) not in g:
                g.append((p, v))
    jobs = [(case, sc, b, pv) for (case, sc, b), pv in groups.items()]
    jobs.sort(key=lambda j: (j[2] != grid.BANK_BIG, grid.SCENARIOS.index(j[1]), j[0]))
    return jobs


def main(argv):
    sets = argv[0].split(",")
    for s in sets:
        assert s in TIER2_SETS, f"not a Tier 2 replay set: {s!r}; one of {TIER2_SETS}"
    workers = int(_arg(argv, "--workers") or 4)
    chunk = int(_arg(argv, "--chunk") or 24)
    cases_ = set(_arg(argv, "--cases").split(",")) if _arg(argv, "--cases") else None
    banks = set(_arg(argv, "--banks").split(",")) if _arg(argv, "--banks") else None
    variants = set(_arg(argv, "--variants").split(",")) if _arg(argv, "--variants") else None
    jobs = jobs_for_sets(sets, cases_, banks, variants)
    n_cells = sum(len(j[3]) for j in jobs)
    grid.log(f"tier2 replay: sets {','.join(sets)}; {n_cells} cells missing in {len(jobs)} jobs, {workers} workers, "
             f"chunks of {chunk} jobs")
    t0 = time.perf_counter()
    done = err = 0
    cpu = 0.0
    for k in range(0, len(jobs), chunk):
        part = jobs[k:k + chunk]

        def run(part=part):
            nonlocal done, err, cpu
            with mp.get_context("fork").Pool(workers, initializer=_init) as pool:
                for res in pool.imap_unordered(work, part, chunksize=1):
                    for case, p, sc, b, v, status, msg, wall in res:
                        done += 1
                        cpu += wall
                        err += status == "error"

        if "--no-lock" in argv:
            run()
        else:
            with grid.cpu_lock(f"tier2 replay chunk {k // chunk + 1}"):
                run()
        el = time.perf_counter() - t0
        grid.log(f"tier2 replay: {done}/{n_cells} cells, {err} errors, {el / 60:.1f} min elapsed, cell cpu {cpu:.0f}s")
    grid.log(f"tier2 replay finished: {done} cells, {err} errors, {(time.perf_counter() - t0) / 60:.1f} min wall")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
