"""Shared paths, the grid, logging and the CPU lock for the broad run.

The grid (the broad run, shares with guardrails, no re-solve logic of any kind):
- cases: every manifest case with status ok (52); the others are reported with their status.
- plans: optimized, base.
- scenarios: the 11 below.
- replay: V0..V5 on mc100 for every scenario; V0 on s1001x1000 for every scenario;
  V1..V5 on s1001x1000 for the base scenario only. V4 on the base plan is a "skipped" cell.
  (topup, 2026-12-07) V6 and V7 (the top-up variants, rules.VARIANTS) run like V0: both banks,
  every scenario, both plans. Driver: broad/topup/run_topup.py (V0 re-run, V6, V7).
- Owl per-path truth (evaluation only): CFG=F03 on mc100, both plans, every scenario;
  CFG=today on mc100, base scenario, the persona record cases.
"""

import fcntl
import json
import os
import time
from contextlib import contextmanager

SCR = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
BROAD = os.path.join(SCR, "replay_scope", "broad")
RULES = os.path.join(BROAD, "rules")
CASES_DIR = os.path.join(BROAD, "cases")
RAW = os.path.join(BROAD, "raw")
REPLAY_OUT = os.path.join(RAW, "replay")
TRUTH_OUT = os.path.join(RAW, "truth")
LOG = os.path.join(RAW, "run.log")
LOCK = os.path.join(SCR, "perf", "cpu.lock")
PY = os.path.join(SCR, "integrate", ".venv", "bin", "python")

PLANS = ("optimized", "base")
SCENARIOS = ("base", "stress_early", "stress_inflation", "stress_healthcare", "lower_returns",
             "higher_inflation", "higher_volatility", "resampled_history", "social_security_cut",
             "faster_healthcare_costs", "tax_cuts_expire_early")
VARIANTS = ("V0", "V1", "V2", "V3", "V4", "V5")
TOPUP_VARIANTS = ("V6", "V7")  # (topup, 2026-12-07) run like V0: both banks, every scenario
ALL_VARIANTS = VARIANTS + TOPUP_VARIANTS
BANK_SMALL, BANK_BIG = "mc100", "s1001x1000"


def manifest():
    with open(os.path.join(CASES_DIR, "manifest.json")) as f:
        return json.load(f)


def ok_cases():
    return [e["id"] for e in manifest()["cases"] if e["status"] == "ok"]


def persona_ok_cases():
    return [e["id"] for e in manifest()["cases"] if e["status"] == "ok" and e["source_kind"] == "record"]


def replay_cells(case, scenarios=SCENARIOS):
    """Every replay cell of one case: (plan, scenario, bank, variant)."""
    out = []
    for sc in scenarios:
        for p in PLANS:
            for v in VARIANTS:
                out.append((p, sc, BANK_SMALL, v))
            out.append((p, sc, BANK_BIG, "V0"))
            if sc == "base":
                for v in VARIANTS[1:]:
                    out.append((p, sc, BANK_BIG, v))
            for v in TOPUP_VARIANTS:  # (topup, 2026-12-07)
                out.append((p, sc, BANK_SMALL, v))
                out.append((p, sc, BANK_BIG, v))
    return out


def replay_path(case, plan, scenario, bank, variant):
    return os.path.join(REPLAY_OUT, case, f"{plan}__{scenario}__{bank}__{variant}.json")


def truth_path(case, plan, scenario, bank, cfg):
    return os.path.join(TRUTH_OUT, case, f"{plan}__{scenario}__{bank}__owl-{cfg}.json")


def log(msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} [{os.getpid()}] {msg}"
    os.makedirs(RAW, exist_ok=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")
    print(line, flush=True)


LOCK_FD = None  # descriptor of the held lock, so forked workers can drop their inherited copy


def drop_inherited_lock():
    """In a forked child: close the inherited lock descriptor, so the lock is released when the
    parent ends even if a child lingers."""
    if LOCK_FD is not None:
        try:
            os.close(LOCK_FD)
        except OSError:
            pass


@contextmanager
def cpu_lock(what=""):
    """The shared CPU lock (flock(2) on perf/cpu.lock, the same lock `flock` takes)."""
    t = time.perf_counter()
    global LOCK_FD
    with open(LOCK, "a") as fd:
        fcntl.flock(fd, fcntl.LOCK_EX)
        LOCK_FD = fd.fileno()
        waited = time.perf_counter() - t
        if waited > 5:
            log(f"lock: waited {waited:.0f}s for the CPU lock ({what})")
        try:
            yield
        finally:
            LOCK_FD = None
            fcntl.flock(fd, fcntl.LOCK_UN)


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w") as f:
        json.dump(obj, f, separators=(",", ":"), default=float)
    os.replace(path + ".tmp", path)
