"""Throwaway, read-only: ONE Owl solve. Is the hardest SR-2 draw (highest funded_ratio) fundable at
its need? maxSpending on the married mapping of probe_plan.married_doc (M1: every account with p1,
both people end in planning_year, forced SS split, need net of two base Medicare premiums), the
same call run_cases.py uses for its max_spending_probe. Holds perf/cpu.lock while solving.
Writes probe_sr2.json next to this file.
Run: PYTHONDONTWRITEBYTECODE=1 ANALYST_AGENT_ENGINES=owl <venv python> -B probe_sr2.py
"""

from __future__ import annotations

import fcntl
import json
import os
import sys
import time

SCR = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
os.environ.setdefault("ANALYST_AGENT_ENGINES", "owl")
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

import probe_plan  # noqa: E402  (sibling probe in this folder: married_doc only, main() not run)
from analyst_agent.engines.owl.case import OwlCase  # noqa: E402
from analyst_agent.engines.owl.core import OwlCore  # noqa: E402

LOCK = f"{SCR}/perf/cpu.lock"


def main():
    with open(os.path.join(HERE, "married_draws.json")) as f:
        draws = json.load(f)
    sr2 = [r for r in draws["records"] if r["spec"] == "SR-2"]
    pick = max(sr2, key=lambda r: r["derived"]["funded_ratio"])
    rec = pick["record"]
    doc, pias, s_owl = probe_plan.married_doc(rec, pick["id"])
    core = OwlCore(OwlCase.from_document(doc), "probe-sr2")
    target = core.target()
    plan = core.build_base()
    out = {"id": pick["id"], "funded_ratio": pick["derived"]["funded_ratio"], "pias": pias, "s_owl": s_owl,
           "need_today": target}
    with open(LOCK) as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            t0 = time.perf_counter()
            try:
                ms = core.solve(plan, objective="maxSpending", netSpending=None)
                out["max_spending_today"] = ms.objective_value
                out["share_of_need"] = ms.objective_value / target
                out["gap"] = ms.gap
                p = ms.plan
                N = int(p.N_n)
                out["conversions_total_nominal"] = float(p.x_in[0, :N].sum())
                out["conversion_years"] = int(np.sum(p.x_in[0, :N] > 1))
                out["bequest_today"] = float(p.bequest)
            except Exception as err:  # the error is the result
                out["error"] = f"{type(err).__name__}: {err}"
            out["wall_s"] = round(time.perf_counter() - t0, 2)
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN)
    with open(os.path.join(HERE, "probe_sr2.json"), "w") as f:
        json.dump(out, f, indent=1, default=float)
    print(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
