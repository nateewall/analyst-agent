"""Shared setup for the top-up checks (broad/topup/checks): paths, the pinned date (2026-12-06, the setup
cache key, as rerun/rerun_replay.py), single-threaded BLAS, and imports of broad/rules (cases, rules,
run_cell). No Owl solve: every case comes from the setup cache (asserted). Run each script under the
shared CPU lock: flock <scratch>/perf/cpu.lock <python> <script>."""

import datetime
import json
import os
import sys

S = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
B = f"{S}/replay_scope/broad"
OUT = f"{B}/topup/checks/out"
os.environ["ANALYST_AGENT_ENGINES"] = "owl"
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[k] = "1"
os.environ.pop("CFG", None)
sys.path.insert(0, f"{B}/rules")

import numpy as np  # noqa: E402

import cases  # noqa: E402
import rules  # noqa: E402
import run_cell  # noqa: E402


class FixedDate(datetime.date):
    @classmethod
    def today(cls):
        return cls(2026, 12, 6)


cases.date = FixedDate
np.seterr(all="ignore")

SCEN10 = ["base", "stress_early", "stress_inflation", "stress_healthcare", "lower_returns", "higher_inflation",
          "higher_volatility", "resampled_history", "social_security_cut", "tax_cuts_expire_early"]
SCEN11 = SCEN10 + ["faster_healthcare_costs"]
PLANS = ("optimized", "base")
NEW_EVENTS = ("topup_pretax_in_room", "topup_pretax_over_cap", "roth_while_pretax_left",
              "topup_raised_income_over_cap")


def ok_cases():
    m = json.load(open(f"{B}/cases/manifest.json"))
    return [e["id"] for e in m["cases"] if e["status"] == "ok"]


def setup(cid):
    rs = cases.load_run_setup(cid)
    assert rs.from_cache, f"{cid}: setup not read from the cache"
    return rs


def stored_cell(cid, plan, scen, bank, variant):
    with open(f"{B}/raw/replay/{cid}/{plan}__{scen}__{bank}__{variant}.json") as f:
        return json.load(f)


def write_json(name, obj):
    os.makedirs(OUT, exist_ok=True)
    path = f"{OUT}/{name}"
    with open(path + ".tmp", "w") as f:
        json.dump(obj, f, indent=1, default=float)
    os.replace(path + ".tmp", path)
    return path
