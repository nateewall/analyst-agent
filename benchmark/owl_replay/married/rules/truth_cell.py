"""(married copy of broad/rules/truth_cell.py) Change: main() pins cases.date to 2026-12-06 (the setup
cache key's date) and each cell written by main() records date_pin, married_rev, mapping and tier. run() is
unchanged: it has no person-specific code (Owl's core.simulate on the household; the adapter pins each
person's conversions on the paths). The married grid runs truth cells through run/truth_phase.py.

Owl's per-path ground truth for one (case, plan, scenario, bank): the evaluation yardstick only.

usage: [CFG=today|F03] truth_cell.py <case_id> <plan> <scenario> <bank> [--out-dir DIR]
  plan, scenario: comma lists or "all", as run_cell.py.

It tells whether a rule failure is caused by the markets (Owl, re-planning every path with
hindsight, also fails it) or by the rule (Owl funds it). It is not a re-solve step of any rule.

- base and the library scenarios: OwlCore.simulate(strategy, scenario, bank, OWL_SIMULATOR_CARRY),
  unchanged, with the strategy built under the BASE scenario (as run_cell). Every batch of path
  solves it makes is recorded (core._many wrapped on the instance, read only): the maxSpending
  batch, the maxBequest batch on funded paths, and the three stress batches on the first quarter.
- stress_early, stress_inflation, stress_healthcare (the stress on every path, as run_cell): the
  same solves _stress makes, on every path (same template and pins; maxSpending, then maxBequest
  on funded paths).
CFG unset or "today": Owl as committed. CFG=F03 imports perf/damping/verify/vpatch.py first
(warm start, relTol 1e-3, 4-process pool), which moves path answers by up to 0.09%.
Output: <out>/<case>/<plan>__<scenario>__<bank>__owl-<CFG>.json (default out/truth)
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCR = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CFG = os.environ.get("CFG", "today")
if CFG != "today":
    sys.path.insert(0, f"{SCR}/perf/damping/verify")
    import vpatch  # noqa: F401,E402  installs CFG on Owl and the adapter
sys.path.insert(0, HERE)
os.environ.setdefault("ANALYST_AGENT_ENGINES", "owl")

import json  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402

import cases  # noqa: E402
from analyst_agent.engines.owl import OWL_SIMULATOR_CARRY, market  # noqa: E402
from analyst_agent.engines.owl import core as owl_core  # noqa: E402

PLANS = ("optimized", "base")


def run(rs, plan, scenario, bank):
    core = rs.core
    strategy = rs.strategies[plan]
    lib = market.owl_library()
    T = rs.target
    head = {"case": rs.case_id, "plan": plan, "scenario": scenario, "bank": bank, "owl_cfg": CFG, "target": T}
    if scenario in cases.OUT_OF_SCOPE:
        return {**head, "status": "excluded", "reason": cases.OUT_OF_SCOPE[scenario]}
    bank_obj = market.bank_for(cases.market_set(bank), rs.horizon)
    t0 = time.perf_counter()
    if scenario not in cases.STRESS_CELLS:
        scen = lib.resolve(cases.BASE if scenario == "base" else scenario)
        calls = []
        orig = core._many

        def recording(template, path_rates, objective, options):
            out = orig(template, path_rates, objective, options)
            calls.append({"objective": objective, "values": [None if v is None else float(v) for v in out]})
            return out

        core._many = recording
        try:
            res = core.simulate(strategy, scen, bank_obj, OWL_SIMULATOR_CARRY)
        finally:
            core._many = orig
        assert len(calls) == 5, len(calls)
        pp = res.per_path
        stress = {k: [v or 0.0 for v in c["values"]] for k, c in
                  zip(("stress_healthcare", "stress_early", "stress_inflation"), calls[2:], strict=True)}
        out = {**head, "status": "ok", "figures": res.figures, "n_paths": int(len(pp["success"])),
               "per_path": {"success": pp["success"].astype(int).tolist(), "spending": pp["spending"].tolist(),
                            "heirs": pp["net_to_heirs"].tolist(),
                            "bequest_infeasible_on_funded": int(sum(v is None for v in calls[1]["values"]))},
               "stress_per_path": {k: {"spending": v, "success": [int(x >= T * (1 - 1e-6)) for x in v]}
                                   for k, v in stress.items()}}
    else:
        base_sc = lib.resolve(cases.BASE)
        rates = market.paths(base_sc, bank_obj, rs.horizon)
        pin = core.pins(strategy, OWL_SIMULATOR_CARRY)
        if scenario == "stress_healthcare":
            a = dict(base_sc.assumptions)
            a["medical_inflation_excess"] += owl_core.HEALTHCARE_SHOCK
            template = core.case.build(a)
        else:
            template = core.build(base_sc)
            rates = rates.copy()
            if scenario == "stress_early":
                rates[:, :owl_core.EARLY_YEARS, 0] += owl_core.EARLY_SHOCK
            else:
                rates[:, :, 3] += owl_core.INFLATION_SHOCK
        pin(template)
        spending = np.array([g or 0.0 for g in core._many(template, list(rates), "maxSpending", core._spending_options())])
        success = spending >= T * (1 - 1e-6)
        heirs = np.zeros(len(rates))
        funded = np.flatnonzero(success)
        beq = core._many(template, [rates[k] for k in funded], "maxBequest", core._bequest_options())
        heirs[funded] = [b or 0.0 for b in beq]
        out = {**head, "status": "ok", "n_paths": int(len(rates)),
               "figures": {"probability_of_success": float(success.mean()),
                           "sustainable_spending": float(np.quantile(spending, 0.10)),
                           "median_net_to_heirs": float(np.median(heirs))},
               "note": "stress on every path: success, p10 spending and median heirs only (no nested stresses)",
               "per_path": {"success": success.astype(int).tolist(), "spending": spending.tolist(),
                            "heirs": heirs.tolist(), "bequest_infeasible_on_funded": int(sum(b is None for b in beq))}}
    out["wall_s"] = round(time.perf_counter() - t0, 2)
    return out


def main(argv):
    out_dir = os.path.join(HERE, "out", "truth")
    if "--out-dir" in argv:
        i = argv.index("--out-dir")
        out_dir = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    case_id, plan_a, scen_a, bank = argv[:4]
    import run_cell  # (married) the date pin and the married head keys

    run_cell._pin()
    plans = list(PLANS) if plan_a == "all" else plan_a.split(",")
    scenarios = list(cases.SCENARIOS) if scen_a == "all" else scen_a.split(",")
    os.makedirs(os.path.join(out_dir, case_id), exist_ok=True)
    try:
        rs = cases.load_run_setup(case_id, require_cache=True)  # (audit round 1) the truth never builds a setup
    except cases.Excluded as error:
        print(json.dumps({"case": case_id, "status": error.status, "reason": str(error)}))
        return 0
    for sc in scenarios:
        for p in plans:
            o = run(rs, p, sc, bank)
            o.update(run_cell.married_head(rs))  # (married)
            path = os.path.join(out_dir, case_id, f"{p}__{sc}__{bank}__owl-{CFG}.json")
            with open(path + ".tmp", "w") as f:
                json.dump(o, f, separators=(",", ":"), default=float)
            os.replace(path + ".tmp", path)
            print(json.dumps({k: o.get(k) for k in ("case", "plan", "scenario", "bank", "status", "figures", "wall_s")}
                             | {"file": path}), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
