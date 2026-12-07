"""One replay cell (case, plan, scenario, bank, variant) -> JSON: the seven figures, per-path arrays
and the guardrail counters. The entry point the broad run calls.

usage: run_cell.py <case_id> <plan> <scenario> <bank> <variant> [--legacy] [--no-counters]
                   [--no-cache] [--out-dir DIR] [--stdout]
  case_id   a vcases.CASES name, demo_hsa_early / demo_hsa_medicare, or an id that
            replay_scope/broad/cases/load.py get_doc() knows (e.g. BU-1_r0)
  plan      optimized | base            (comma list or "all")
  scenario  base | stress_early | stress_inflation | stress_healthcare | lower_returns |
            higher_inflation | higher_volatility | resampled_history | social_security_cut |
            faster_healthcare_costs | tax_cuts_expire_early      (comma list or "all")
            (longer_life is out of scope: it changes the horizon)
  bank      mc100 | s2002x200 | s1001x1000 | s<SEED>x<N>
  variant   V0 .. V5                    (comma list or "all"); V4 runs on the optimized plan only
  --legacy       rules_hsa's success test (1e-3 of the need) and 10-step bisection (regression only)
  --no-counters  skip the counters (every figure and per-path array is identical either way)
  --no-cache     solve the Owl plans again instead of reading out/setup_cache
  --out-dir      default out/cells; one file per cell: <out>/<case>/<plan>__<scenario>__<bank>__<variant>.json
  --stdout       also print each cell's full JSON on one line

A case the replay cannot run writes a cell with a status and the reason, and runs nothing:
"excluded" (a married record or married spec, an out-of-scope scenario), "unsupported" (the
replay refuses the plan: ACA, pensions, ...), "owl_failed" (Owl cannot solve the plan at the
need); for a broad case the status in broad/cases/manifest.json is used as it stands. V4 on the
base plan writes "skipped". Run under the CPU lock:
  flock <scratch>/perf/cpu.lock .venv/bin/python run_cell.py ...
Stdout: one summary line (JSON) per cell.
"""

import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("ANALYST_AGENT_ENGINES", "owl")

import numpy as np  # noqa: E402

import cases  # noqa: E402
import rules  # noqa: E402

SCHEMA = "broad-replay-cell-1"
# The rule revision a cell was run with. 2026-12-06b: the income cap reads ordinary income at the plan's
# expected taxable yield (start-of-year view); a conversion never takes the room the year's RMD needs.
RULES_REV = "2026-12-06b"
PLANS = ("optimized", "base")
ACCT = rules.ACCT


def _clean(v):
    """JSON-safe: numpy to Python, NaN/inf to None. No rounding (per-path dollars are rounded
    to cents where they are built)."""
    if isinstance(v, dict):
        return {k: _clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    if isinstance(v, np.ndarray):
        return _clean(v.tolist())
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    if isinstance(v, (np.integer, int)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        f = float(v)
        return f if math.isfinite(f) else None
    return v


def _c(a):
    """Dollars to cents."""
    return np.round(np.asarray(a, float), 2)


def _by_acct(a):
    return {name: _c(a[:, j]) for j, name in enumerate(ACCT)}


def cell(rs, plan, scenario, bank, variant, settings=rules.PRIMARY, counters=True, inputs=None):
    """One cell as a dict. inputs: (rates, R, notes) from cases.scenario_inputs, to share them."""
    V = rules.VARIANTS[variant]
    head = {"schema": SCHEMA, "case": rs.case_id, "plan": plan, "scenario": scenario, "bank": bank,
            "variant": variant, "variant_label": V.label, "settings": settings.describe(), "rules_rev": RULES_REV}
    if V.optimized_only and plan != "optimized":
        return {**head, "status": "skipped",
                "reason": f"{variant} runs on the optimized plan only (the base plan converts nothing)"}
    try:
        rates, R, notes = inputs or cases.scenario_inputs(rs, scenario, bank)
    except cases.Excluded as error:
        return {**head, "status": error.status, "reason": str(error)}
    Rp = R[plan]
    t = time.perf_counter()
    fig, extra, pp, cnt = rules.figures_v(Rp, rates, V, settings, per_path=True, counters=counters)
    wall = time.perf_counter() - t
    yob = Rp.P.yob
    ff = pp["first_fail"]
    per_path = {
        "success": pp["success"].astype(int),
        "tie": pp["tie"].astype(int),
        "spending": _c(pp["spending"]),
        "heirs": _c(pp["heirs"]),
        "first_fail_year": ff,
        "first_fail_age": np.where(ff >= 0, rs.year0 + ff - yob, -1),
        "min_spend_ratio": np.round(pp["min_ratio"], 6),
        "stress_healthcare": pp["stress_healthcare"].astype(int),
        "stress_early": pp["stress_early"].astype(int),
        "stress_inflation": pp["stress_inflation"].astype(int),
    }
    if counters:
        per_path.update(
            fail_bal_start=_by_acct(pp["fail_bal_start"]),
            fail_bal_left=_by_acct(pp["fail_bal_left"]),
            stranded_hsa=_c(pp["fail_bal_left"][:, 3]),
            lifetime_tax=_c(pp["lifetime_tax"]),
            lifetime_medicare=_c(pp["lifetime_medicare"]),
            lifetime_conversions=_c(pp["lifetime_conversions"]),
            end_bal=_by_acct(pp["end_bal"]),
            events={k: {"years": e["years"], "usd_real": _c(e["usd_real"])} for k, e in pp["events"].items()},
            stress_healthcare_first_fail_year=pp["stress_healthcare_first_fail"],
            stress_early_first_fail_year=pp["stress_early_first_fail"],
            stress_inflation_first_fail_year=pp["stress_inflation_first_fail"],
        )
    out = {
        **head, "status": "ok",
        "target": rs.target, "horizon": rs.horizon, "year0": rs.year0, "birth_year": yob,
        "age0": rs.year0 - yob, "n_paths": int(len(rates)), "stress_paths": extra["stress_paths"],
        "xmax": rs.xmax if math.isfinite(rs.xmax) else None,
        "hsa_start": float(Rp.P.b0[3]), "other_medical_k": float(Rp.P.other_med_k),
        "medical_excess": float(Rp.P.med_rate),
        "scenario_notes": notes,
        "figures": fig,
        "ties": extra["ties"], "pass_at_old_test_1e-3": extra["pass_at_old_test_1e-3"],
        "per_path": per_path,
        "counters": cnt,
        "plan_info": rs.plan_info[plan],
        "setup_from_cache": rs.from_cache,
        "wall_s": round(wall, 3),
    }
    return _clean(out)


def _list(arg, allowed):
    if arg == "all":
        return list(allowed)
    items = arg.split(",")
    return items


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    flags = [a for a in argv if a.startswith("--")]
    out_dir = os.path.join(HERE, "out", "cells")
    if "--out-dir" in argv:
        i = argv.index("--out-dir")
        out_dir = argv[i + 1]
        args = [a for a in args if a != out_dir]
    if len(args) != 5:
        print(__doc__)
        return 2
    case_id, plan_a, scen_a, bank, var_a = args
    settings = rules.LEGACY if "--legacy" in flags else rules.PRIMARY
    counters = "--no-counters" not in flags
    plans = _list(plan_a, PLANS)
    scenarios = _list(scen_a, cases.SCENARIOS)
    variants = _list(var_a, rules.VARIANTS)
    for v in variants:
        if v not in rules.VARIANTS:
            raise SystemExit(f"unknown variant {v!r}")
    os.makedirs(os.path.join(out_dir, case_id), exist_ok=True)

    def write(c):
        name = f"{c['plan']}__{c['scenario']}__{c['bank']}__{c['variant']}"
        if "--legacy" in flags:
            name += "__legacy"
        path = os.path.join(out_dir, case_id, f"{name}.json")
        with open(path + ".tmp", "w") as f:
            json.dump(c, f, separators=(",", ":"))
        os.replace(path + ".tmp", path)
        summary = {k: c.get(k) for k in ("case", "plan", "scenario", "bank", "variant", "status", "reason",
                                         "figures", "ties", "wall_s")}
        summary["file"] = path
        print(json.dumps({k: v for k, v in summary.items() if v is not None}), flush=True)
        if "--stdout" in flags:
            print(json.dumps(c, separators=(",", ":")), flush=True)

    t0 = time.perf_counter()
    try:
        rs = cases.load_run_setup(case_id, use_cache="--no-cache" not in flags)
    except cases.Excluded as error:
        for p in plans:
            for sc in scenarios:
                for v in variants:
                    write({"schema": SCHEMA, "case": case_id, "plan": p, "scenario": sc, "bank": bank,
                           "variant": v, "status": error.status, "reason": str(error)})
        return 0
    setup_s = time.perf_counter() - t0
    for sc in scenarios:
        try:
            inputs = cases.scenario_inputs(rs, sc, bank)
        except cases.Excluded as error:
            inputs = None
            reason = str(error)
        for p in plans:
            for v in variants:
                if inputs is None:
                    c = {"schema": SCHEMA, "case": case_id, "plan": p, "scenario": sc, "bank": bank, "variant": v,
                         "status": "excluded", "reason": reason}
                else:
                    c = cell(rs, p, sc, bank, v, settings, counters, inputs)
                c["setup_s"] = round(setup_s, 3)
                write(c)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
