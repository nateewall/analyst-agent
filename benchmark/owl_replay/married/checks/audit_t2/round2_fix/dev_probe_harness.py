"""Dev harness (round 2): exercises e9_split_probe's replay pool and comparisons without Owl solves or the lock: the
'alternatives' are the original plan itself (so every agreement must be 1.0 and every effect equal), with a reduced
variant list. Output checks/out/dev_split_probe_test.json (deleted after the test)."""
import contextlib, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import mcommon  # noqa
import e9_split_probe as sp
import numpy as np
import cases2, cases, grid

sp.ALL_VARS = ("V0", "VM1", "VM2", "VM2r", "VM3")
sp.FIXED = (("control", 0.0), ("move_tenth", 0.1))
sp.grid.cpu_lock = lambda what="": contextlib.nullcontext()


def fake_solves(cid):
    rs = cases2.load_run_setup2(cid)
    R0 = rs.R["optimized"]
    rates, _, _ = cases.scenario_inputs(rs, "base", grid.BANK_SMALL)
    row = {"need": float(rs.target), "gap_original": 1e-3, "alternatives": {}}
    Rs = {"original": R0}
    for t, f in sp.FIXED:
        row["alternatives"][t] = {"frac": f, "status": "solved", "objective_rel_diff": 0.0, "within_gap": True}
        Rs[t] = R0
    row["gap_sized_step"] = {}
    return row, Rs, rates, float(rs.target)


sp.probe_solves = fake_solves
sp.WORKERS = 2
sp.main(["--couples", "couple_doc", "--out", "dev_split_probe_test.json"])
sp.main(["--couples", "couple_doc", "--out", "dev_split_probe_test.json", "--from-raw"])
