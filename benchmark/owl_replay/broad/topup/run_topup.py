"""Run the top-up grid: V0 (again, for the new counters and as a full regression), V6 and V7, through
run/replay_phase.py unchanged (run_cell.cell writes every cell, 4 worker processes, the CPU lock held for
the whole run, resumable: a cell whose JSON exists is skipped).

Grid (run/grid.replay_cells, extended 2026-12-07): every ok case, both plans, all 11 scenarios, both banks
(mc100 and s1001x1000), variants V0, V6, V7 only (V1-V5 cells stay where they are and are not touched).
The old V0 cells are in archive/2026-12-07_before_topup/raw/replay. The date is pinned to 2026-12-06
(the setup cache key), as rerun/rerun_replay.py does, so every case is read from the setup cache; no Owl
solve runs. Log: topup/run_topup.log.

usage: run_topup.py [--workers 4] [--cases a,b] [--banks mc100,s1001x1000] [--variants V0,V6,V7]
"""
import datetime
import os
import sys

S = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
B = f"{S}/replay_scope/broad"
os.environ["ANALYST_AGENT_ENGINES"] = "owl"
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[k] = "1"
os.environ.pop("CFG", None)
sys.path.insert(0, f"{B}/run")
import grid  # noqa: E402

grid.LOG = f"{B}/topup/run_topup.log"  # this run's log (forked workers inherit it)

sys.path.insert(0, grid.RULES)
import cases  # noqa: E402


class FixedDate(datetime.date):
    @classmethod
    def today(cls):
        return cls(2026, 12, 6)


cases.date = FixedDate
import replay_phase  # noqa: E402
import rules  # noqa: E402
import run_cell  # noqa: E402

RUN_VARIANTS = ("V0", "V6", "V7")


def jobs_for(phase, cases_, banks):
    """replay_phase.jobs_for restricted to RUN_VARIANTS (same grouping and ordering)."""
    scen = {"base": ("base",), "scen": grid.SCENARIOS[1:], "all": grid.SCENARIOS}[phase]
    jobs = []
    for case in cases_:
        cells = [c for c in grid.replay_cells(case, scen) if c[2] in banks and c[3] in RUN_VARIANTS]
        groups = {}
        for p, sc, b, v in cells:
            if not os.path.exists(grid.replay_path(case, p, sc, b, v)):
                groups.setdefault((sc, b), []).append((p, v))
        for (sc, b), pv in groups.items():
            jobs.append((case, sc, b, pv))
    jobs.sort(key=lambda j: (j[2] != grid.BANK_BIG, grid.SCENARIOS.index(j[1])))
    return jobs


def main(argv):
    global RUN_VARIANTS
    if "--variants" in argv:
        i = argv.index("--variants")
        RUN_VARIANTS = tuple(argv[i + 1].split(","))
        argv = argv[:i] + argv[i + 2:]
    for v in RUN_VARIANTS:
        assert v in rules.VARIANTS and v in grid.ALL_VARIANTS, v
    replay_phase.jobs_for = jobs_for
    grid.log(f"top-up run: variants {','.join(RUN_VARIANTS)}, every ok case ({len(grid.ok_cases())}), both plans, "
             f"11 scenarios, banks mc100 and s1001x1000; rules_rev {run_cell.RULES_REV} (run_cell constant, "
             f"not changed); date pinned to 2026-12-06")
    return replay_phase.main(["all"] + argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
