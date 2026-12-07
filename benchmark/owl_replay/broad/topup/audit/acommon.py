"""Audit helpers (independent of topup/checks): pinned date, single-thread BLAS, broad/rules imports."""
import datetime
import json
import os
import sys

S = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
B = f"{S}/replay_scope/broad"
OUT = f"{B}/topup/audit/out"
os.environ["ANALYST_AGENT_ENGINES"] = "owl"
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[k] = "1"
os.environ.pop("CFG", None)
sys.path.insert(0, f"{B}/rules")
import numpy as np  # noqa
import cases  # noqa
import rules  # noqa
import run_cell  # noqa


class FixedDate(datetime.date):
    @classmethod
    def today(cls):
        return cls(2026, 12, 6)


cases.date = FixedDate


def setup(cid):
    rs = cases.load_run_setup(cid)
    assert rs.from_cache
    return rs


def stored(cid, plan, scen, bank, var):
    return json.load(open(f"{B}/raw/replay/{cid}/{plan}__{scen}__{bank}__{var}.json"))


def write(name, obj):
    os.makedirs(OUT, exist_ok=True)
    p = f"{OUT}/{name}"
    with open(p, "w") as f:
        json.dump(obj, f, indent=1, default=float)
    return p
