"""One Tier 2 replay cell (case, plan, scenario, bank, variant) -> JSON, the run_cell.py entry point for the
vcases couples (rules/rules2.py; setups from rules/out/setup_cache_t2 through cases2.load_run_setup2).

The cell has run_cell.py's schema (broad-replay-cell-1) and keys, plus: tier "2", tier2_rev, mapping "tier2",
the first-death facts (n_d, i_d, i_s, survivor_years, first_fail_vs_nd), per path first_fail_age_p2, per person
end balances (end_bal_p1/p2) and the Tier 2 counters (rules2.EVENTS2). Variants: V0-V7, VM1, VM4, VM5, VS1 (per
person, as rules.py defines them) and VM2, VM3 (two holders only). main() pins cases.date to 2026-12-06.

usage: run_cell2.py <case_id> <plan> <scenario> <bank> <variant> [--no-counters] [--out-dir DIR] [--stdout]
  case_id   couple_doc | tests_couple | couple50 | big_ira_couple | modest_couple | age_gap_couple, or one of
            them with @rev (spouse-reversed); pension_couple writes an "unsupported" cell
  plan, scenario, variant: comma lists or "all" (as run_cell.py); default out-dir out/cells_t2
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
import cases2  # noqa: E402
import rules2  # noqa: E402
import run_cell  # noqa: E402

SCHEMA = run_cell.SCHEMA
RULES_REV = run_cell.RULES_REV
PLANS = ("optimized", "base")
_c, _clean, _by_acct = run_cell._c, run_cell._clean, run_cell._by_acct


def head2(rs):
    return {"married_rev": run_cell.MARRIED_REV, "mapping": "tier2", "tier": "2", "tier2_rev": rules2.TIER2_REV,
            "date_pin": run_cell._date_pin(), "reversed": bool(rs.case_id.endswith(cases2.REV))}


def couple_keys2(P, ff):
    """The first-death facts and where the rule's first failures fall against n_d (T5 window n_d - 1 .. n_d + 3)."""
    N = P.N
    nd = int(P.n_d)
    fails = ff[ff >= 0]
    out = {"n_d": nd, "i_d": int(P.i_d), "i_s": int(P.i_s), "survivor_years": int(N - min(nd, N)),
           "horizons": [int(h) for h in P.horizons], "n595": [int(v) for v in P.n595],
           "age_order_oldest_first": list(P.age_order)}
    if nd < N:
        lo, hi = nd - 1, nd + 3
        out["first_fail_vs_nd"] = {
            "window": [lo, hi], "paths_failing": int(len(fails)),
            "before_window": int(np.sum(fails < lo)), "in_window": int(np.sum((fails >= lo) & (fails <= hi))),
            "after_window": int(np.sum(fails > hi)),
            "years_before": int(max(0, lo)), "years_in": int(min(hi, N - 1) - max(lo, 0) + 1),
            "years_after": int(max(0, N - 1 - hi))}
    return out


def cell2(rs, plan, scenario, bank, variant, settings=rules2.PRIMARY, counters=True, inputs=None):
    """One Tier 2 cell as a dict. inputs: (rates, R, notes) from cases.scenario_inputs on the Tier 2 RunSetup."""
    V = rules2.VARIANTS2[variant]
    head = {"schema": SCHEMA, "case": rs.case_id, "plan": plan, "scenario": scenario, "bank": bank,
            "variant": variant, "variant_label": V.label, "settings": settings.describe(), "rules_rev": RULES_REV}
    head.update(head2(rs))
    if V.irmaa_guard:
        head["irmaa_guard_rule"] = run_cell.IRMAA_GUARD_RULE
    if V.optimized_only and plan != "optimized":
        return {**head, "status": "skipped",
                "reason": f"{variant} runs on the optimized plan only (the base plan converts nothing)"}
    try:
        rates, R, notes = inputs or cases.scenario_inputs(rs, scenario, bank)
    except cases.Excluded as error:
        return {**head, "status": error.status, "reason": str(error)}
    Rp = R[plan]
    t = time.perf_counter()
    fig, extra, pp, cnt = rules2.figures_v2(Rp, rates, V, settings, per_path=True, counters=counters)
    wall = time.perf_counter() - t
    P = Rp.P
    yob = P.yob
    ff = np.asarray(pp["first_fail"])
    per_path = {
        "success": pp["success"].astype(int),
        "tie": pp["tie"].astype(int),
        "spending": _c(pp["spending"]),
        "heirs": _c(pp["heirs"]),
        "first_fail_year": ff,
        "first_fail_age": np.where(ff >= 0, rs.year0 + ff - yob, -1),
        "first_fail_age_p2": np.where(ff >= 0, rs.year0 + ff - P.yob2, -1),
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
            end_bal_p1=_by_acct(pp["end_bal_in"][:, 0, :]),
            end_bal_p2=_by_acct(pp["end_bal_in"][:, 1, :]),
            events={k: {"years": e["years"], "usd_real": _c(e["usd_real"])} for k, e in pp["events"].items()},
            stress_healthcare_first_fail_year=pp["stress_healthcare_first_fail"],
            stress_early_first_fail_year=pp["stress_early_first_fail"],
            stress_inflation_first_fail_year=pp["stress_inflation_first_fail"],
        )
    out = {
        **head, "status": "ok",
        "target": rs.target, "horizon": rs.horizon, "year0": rs.year0, "birth_year": yob, "birth_year_p2": P.yob2,
        "age0": rs.year0 - yob, "age0_p2": rs.year0 - P.yob2, "n_paths": int(len(rates)),
        "stress_paths": extra["stress_paths"],
        "xmax": rs.xmax if math.isfinite(rs.xmax) else None,
        "hsa_start": float(P.b0[:, 3].sum()), "other_medical_k": float(P.other_med_k),
        "medical_excess": float(P.med_rate),
        "scenario_notes": notes,
        "figures": fig,
        "ties": extra["ties"], "pass_at_old_test_1e-3": extra["pass_at_old_test_1e-3"],
        "per_path": per_path,
        "counters": cnt,
        "plan_info": rs.plan_info[plan],
        "setup_from_cache": rs.from_cache,
        "wall_s": round(wall, 3),
    }
    out.update(couple_keys2(P, ff))
    return _clean(out)


def _pin():
    import datetime

    class FixedDate(datetime.date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 6)

    cases.date = FixedDate


def _list(arg, allowed):
    return list(allowed) if arg == "all" else arg.split(",")


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    flags = [a for a in argv if a.startswith("--")]
    out_dir = os.path.join(HERE, "out", "cells_t2")
    if "--out-dir" in argv:
        out_dir = argv[argv.index("--out-dir") + 1]
        args = [a for a in args if a != out_dir]
    if len(args) != 5:
        print(__doc__)
        return 2
    case_id, plan_a, scen_a, bank, var_a = args
    _pin()
    counters = "--no-counters" not in flags
    plans = _list(plan_a, PLANS)
    scenarios = _list(scen_a, cases.SCENARIOS)
    variants = _list(var_a, rules2.VARIANTS2)
    for v in variants:
        if v not in rules2.VARIANTS2:
            raise SystemExit(f"unknown variant {v!r}")
    os.makedirs(os.path.join(out_dir, case_id), exist_ok=True)

    def write(c):
        path = os.path.join(out_dir, case_id, f"{c['plan']}__{c['scenario']}__{c['bank']}__{c['variant']}.json")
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
        rs = cases2.load_run_setup2(case_id)
    except cases.Excluded as error:
        for p in plans:
            for sc in scenarios:
                for v in variants:
                    write({"schema": SCHEMA, "case": case_id, "plan": p, "scenario": sc, "bank": bank, "variant": v,
                           "status": error.status, "reason": str(error), "married_rev": run_cell.MARRIED_REV,
                           "tier": "2", "date_pin": run_cell._date_pin()})
        return 0
    setup_s = time.perf_counter() - t0
    for sc in scenarios:
        try:
            inputs = cases.scenario_inputs(rs, sc, bank)
        except cases.Excluded as error:
            inputs, reason = None, str(error)
        for p in plans:
            for v in variants:
                if inputs is None:
                    c = {"schema": SCHEMA, "case": case_id, "plan": p, "scenario": sc, "bank": bank, "variant": v,
                         "status": "excluded", "reason": reason, "tier": "2"}
                else:
                    c = cell2(rs, p, sc, bank, v, rules2.PRIMARY, counters, inputs)
                c["setup_s"] = round(setup_s, 3)
                write(c)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
