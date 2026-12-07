"""The case list for the broad run: persona records drawn from the single-person retiree specs,
plus the single-person cases of perf/damping/verify/vcases.py. Read only on everything outside
replay_scope/broad.

Record draws: benchmark/mccheck_lite/sampler.sample(params, 8, zlib.crc32(spec)), the seed
benchmark/ranges/retirees.py uses, so the 8 records are the first 8 of its 200 screening draws.
"""

from __future__ import annotations

import csv
import os
import sys
import zlib

SCR = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
INTEGRATE = f"{SCR}/integrate"
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("ANALYST_AGENT_ENGINES", "owl")
for p in (HERE, INTEGRATE, f"{SCR}/perf/damping/verify"):
    if p not in sys.path:
        sys.path.insert(0, p)

SINGLE_SPECS = ("BU-1", "BU-2", "BU-3", "BU-5", "IV-4", "SR-4")
DRAWS = 8
# Single-person cases of vcases.CASES (checked against the file: one name in basic_info.names).
VCASES_SINGLE = ("demo", "demo_ns42", "demo_ns46", "demo_ns58", "demo_ns64", "demo_maxspend",
                 "demo_aca12", "demo_CA", "widow72_FL", "modest_single", "torpedo_single",
                 "torpedo_maxspend", "late_claim_62_70", "other_inc_single")
# Kept in the manifest but not run by the replay, with the reason.
VCASES_UNSUPPORTED = {
    "demo_aca12": "ACA premium before 65 (slcsp_annual 12): the replay refuses ACA "
                  "(replay_base.params_from_plan asserts slcsp_annual == 0)",
}
# Single-person vcases entries left out of the case list, with the reason.
VCASES_EXCLUDED = {
    "working_bypass": "a working household: vrun.py adds wages and 401(k) contributions past the "
                      "adapter's retirees-only refusal; the document alone would drop them",
}


def spec_params(spec: str) -> dict:
    import yaml

    with open(f"{INTEGRATE}/benchmark/ranges/specs/{spec}_record_params.yaml") as f:
        return yaml.safe_load(f)


def spec_manifest() -> dict[str, dict]:
    with open(f"{INTEGRATE}/benchmark/ranges/manifest.csv", newline="") as f:
        return {row["permutation"]: row for row in csv.DictReader(f)}


def draw_records(spec: str, n: int = DRAWS) -> list[dict]:
    from benchmark.mccheck_lite.sampler import sample

    records, _, _ = sample(spec_params(spec), n, zlib.crc32(spec.encode()))
    return [dict(values) for values, _ in records]


def record_case_id(spec: str, index: int) -> str:
    return f"{spec}_r{index}"


def jsonable(v):
    import numpy as np

    if isinstance(v, np.generic):
        return v.item()
    return v
