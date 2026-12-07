"""(married copy of broad/run/prep_setup.py; change: cases.date pinned to 2026-12-06; married setups are
built by cases/run_married.py, which also records the feasibility results)

Build the run-setup cache (Owl's plan solves, Owl as committed, no patch) for every ok case,
so the replay workers and the F03 truth runs read the same plans. Run under the CPU lock.

usage: prep_setup.py [case ...]
Writes raw/setup_check.json: per case, whether the cache was built or reused, its key, and the
target, horizon and conversions of both plans.
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grid as common  # noqa: E402

assert "CFG" not in os.environ or os.environ["CFG"] == "today", "the setup must use Owl as committed"
os.environ["ANALYST_AGENT_ENGINES"] = "owl"
sys.path.insert(0, common.RULES)
import cases  # noqa: E402

common.pin_date(cases)  # (married) the setup cache key's date (design F.2 step 2)


def main(ids):
    ids = ids or common.ok_cases()
    out = {}
    for cid in ids:
        t = time.perf_counter()
        try:
            rs = cases.load_run_setup(cid)
            rs2 = cases.load_run_setup(cid)
            assert rs2.from_cache, f"{cid}: cache not readable after build"
            out[cid] = {"status": "ok", "built": not rs.from_cache, "doc_hash": rs.doc_hash, "target": rs.target,
                        "horizon": rs.horizon, "year0": rs.year0, "xmax": rs.xmax,
                        "conversions_total_nominal": {p: rs.plan_info[p]["conversions_total_nominal"]
                                                      for p in rs.plan_info},
                        "wall_s": round(time.perf_counter() - t, 2)}
        except cases.Excluded as error:
            out[cid] = {"status": error.status, "reason": str(error)}
        common.log(f"setup {cid}: {out[cid].get('status')} built={out[cid].get('built')} "
                   f"{out[cid].get('wall_s')}s")
    path = os.path.join(common.RAW, "setup_check.json")
    if os.path.exists(path):
        import json

        with open(path) as f:
            prev = json.load(f)
        prev.update(out)
        out = prev
    common.write_json(path, out)


if __name__ == "__main__":
    main(sys.argv[1:])
