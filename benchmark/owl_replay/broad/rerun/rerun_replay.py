"""Re-run the replay grid after the 2026-12-06 rule fixes (run/replay_phase.py, unchanged), with the
date pinned to 2026-12-06 so the setup cache (keyed by date) is read even after midnight.
The old cells are in archive/2026-12-06_before_fixes/raw/replay. usage: rerun_replay.py all"""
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

sys.path.insert(0, grid.RULES)
import cases  # noqa: E402


class FixedDate(datetime.date):
    @classmethod
    def today(cls):
        return cls(2026, 12, 6)


cases.date = FixedDate
import replay_phase  # noqa: E402

grid.log("rerun after the 2026-12-06 rule fixes (rules_rev 2026-12-06b), date pinned to 2026-12-06")
sys.exit(replay_phase.main(sys.argv[1:]))
