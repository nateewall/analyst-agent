"""The Tier 2 cell sets (the vcases couples, rules/rules2.py), registered in grid_married.py under the names
below. No Owl import here (drivers fork after reading the sets).

- tier2: per couple, the per-case set the single vcases had in the broad run (grid.replay_cells: 252) plus
  VM1, VM5 (22 each: mc100 x 10 scenarios x 2 plans + s1001x1000 base x 2 plans), VM4, VM2 and VM2r (11 each, the
  optimized plan only) and VM3 (22), and VS1 (22) for a couple whose first death falls inside the plan (all six).
  373 cells a couple, 2,238 for six. (VM2r added in Tier 2 audit round 1: VM2 moving conversion only into a spouse
  with no planned Roth draw in the next four years.)
- tier2_rev: the spouse-order test (design E9): each couple's spouse-reversed version <case>@rev, base scenario
  mc100, V0, VM2 (optimized plan only) and VM3, both plans (5 cells a couple).
- tier2_truth_f03: Owl F03 per-path truth, 10 scenarios x 2 plans per couple (120 cells).
- tier2_truth_today: Owl "today" per-path truth, base scenario x 2 plans per couple (12 cells; Tier 2 audit round 1:
  b_m's first term for the couples, as full_truth_m1_today gives it for the records).
faster_healthcare_costs keeps its cells in grid.replay_cells only (as every married set; SCEN10).

Cells are written where every other cell is: raw/replay/<case>/<plan>__<scenario>__<bank>__<variant>.json and
raw/truth/<case>/<plan>__<scenario>__mc100__owl-F03.json; the couples' case ids appear in no other set.
Drivers: run/replay_tier2.py (replay) and CFG=F03 run/truth_tier2.py (truth). run/replay_married.py and
run/truth_phase.py read only the Tier 1 setup cache, so a tier2 set given to them stops at a cache miss.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grid  # noqa: E402

TIER2_CASES = ("couple_doc", "tests_couple", "couple50", "big_ira_couple", "modest_couple", "age_gap_couple")
REV = "@rev"
SCEN10 = tuple(s for s in grid.SCENARIOS if s != "faster_healthcare_costs")
PLANS = grid.PLANS
SMALL, BIG = grid.BANK_SMALL, grid.BANK_BIG
MAP = os.path.join(grid.MARRIED, "map", "vcases_couples.json")


def death_inside(case):
    """Whether the couple's first death falls inside the plan (map/vcases_couples.json: n_d < N_n)."""
    with open(MAP) as f:
        m = json.load(f)
    e = m[case.split("@", 1)[0]]
    return int(e["n_d"]) < int(e["N_n"])


def _both(case, v):
    out = [(case, p, sc, SMALL, v) for sc in SCEN10 for p in PLANS]
    return out + [(case, p, "base", BIG, v) for p in PLANS]


def _opt(case, v):
    out = [(case, "optimized", sc, SMALL, v) for sc in SCEN10]
    return out + [(case, "optimized", "base", BIG, v)]


def tier2_cells(case):
    out = [(case, p, sc, b, v) for p, sc, b, v in grid.replay_cells(case)]
    out += _both(case, "VM1") + _both(case, "VM5") + _opt(case, "VM4") + _opt(case, "VM2") + _both(case, "VM3")
    out += _opt(case, "VM2r")
    if death_inside(case):
        out += _both(case, "VS1")
    return out


def rev_cells(case):
    rc = case + REV
    out = [(rc, p, "base", SMALL, v) for p in PLANS for v in ("V0", "VM3")]
    return out + [(rc, "optimized", "base", SMALL, "VM2")]


REPLAY_SETS2 = {
    "tier2": lambda: [c for k in TIER2_CASES for c in tier2_cells(k)],
    "tier2_rev": lambda: [c for k in TIER2_CASES for c in rev_cells(k)],
}
TRUTH_SETS2 = {
    "tier2_truth_f03": lambda: [(k, p, sc, "F03") for k in TIER2_CASES for p in PLANS for sc in SCEN10],
    "tier2_truth_today": lambda: [(k, p, "base", "today") for k in TIER2_CASES for p in PLANS],
}
TIER2_SETS = tuple(REPLAY_SETS2) + tuple(TRUTH_SETS2)
