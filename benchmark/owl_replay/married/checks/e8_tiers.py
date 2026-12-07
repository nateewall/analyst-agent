"""Check E8: Tier 2 (rules/rules2.py) against Tier 1 (rules/rules.py) on the IV-1 records.

Tier 2 parameters are built with rules2.rule_params2 on a view of each record's cached plan arrays
(cases2.tier2_from_tier1_cache: no solve, no write); Tier 1 runs from the cached RunSetup as in every Tier 1 cell.
The view is validated first: rb.params_from_plan on the same view must reproduce the cached Tier 1 Params field
for field (view_reproduces_tier1).

M1 (IV-1_r0..r7, p2 holds nothing): per record and plan, base scenario on mc100 for V0-V7, VM1, VM4, VM5 and
VS1 (VM4 and other optimized-only variants on the optimized plan only), and V0 on the 9 other scenarios of
SCEN10, every replay with detail. Pass: per path and year, the largest absolute difference of spending, the
household conversion, each withdrawal, the deposit, each balance, the tax and the ordinary income is at most
$0.01, success is identical and heirs differ by at most $0.01. Also V0 base mc100 through figures_v /
figures_v2 with counters: the seven figures and every household event shared with Tier 1 (path-years equal,
dollars within $0.01 x path-years).

S2 (IV-1_r*@S2, p2 holds a $1 pre-tax token): the same replays. Tier 1 carries p2's token as the holder's money
(design A.3); Tier 2 keeps it on p2. Pass: per path and year, real spending within 1e-3 x the need (the tie
band); reported: the household conversion difference per path-year by variant against the token's $1 a year
(design E8), heirs differences and success disagreements.

Under the CPU lock, 4 worker processes. Output: checks/out/e8_tiers.json
"""

import dataclasses
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import mcommon as mc
import numpy as np

import grid
import grid_married as gm

BAR = 0.01
TIE = 1e-3
BASE_VARIANTS = ("V0", "V1", "V2", "V3", "V4", "V5", "V6", "V7", "VM1", "VM4", "VM5", "VS1")
KEYS = ("spend_real", "x_n", "w_n", "d_n", "bal_n", "tax_n", "O_n")


def compare_dc(a, b):
    """Fields of two dataclasses that differ (arrays: exact, NaN equal)."""
    bad = []
    for f in dataclasses.fields(a):
        x, y = getattr(a, f.name), getattr(b, f.name)
        if isinstance(x, np.ndarray) or isinstance(y, np.ndarray):
            x, y = np.asarray(x), np.asarray(y)
            same = x.shape == y.shape and (np.array_equal(x, y, equal_nan=True) if x.dtype.kind in "fc"
                                           else np.array_equal(x, y))
        else:
            try:
                same = bool(x == y)
            except Exception:  # noqa: BLE001
                same = False
        if not same:
            bad.append(f.name)
    return bad


def run(job):
    cid, w = job
    np.seterr(all="ignore")
    import cases
    import cases2
    import rules
    import rules2

    grid.pin_date(cases)
    t0 = time.perf_counter()
    rs, R2, P1 = cases2.tier2_from_tier1_cache(cid)
    view_bad = compare_dc(rs.R[w].P, P1[w])
    rs2 = dataclasses.replace(rs, R=R2)
    s2 = cid.endswith("@S2")
    row = {"case": cid, "plan": w, "arm": "S2" if s2 else "M1", "view_reproduces_tier1": not view_bad,
           "view_fields_differ": view_bad, "replays": {}}
    jobs = [("base", v) for v in BASE_VARIANTS] + [(sc, "V0") for sc in gm.SCEN10 if sc != "base"]
    inputs = {}
    worst = {"max_abs_usd": 0.0, "spend_rel_need": 0.0}
    for sc, v in jobs:
        V1, V2 = rules.VARIANTS[v], rules2.VARIANTS2[v]
        if V1.optimized_only and w != "optimized":
            continue
        if sc not in inputs:
            try:
                r1 = cases.scenario_inputs(rs, sc, grid.BANK_SMALL)
                r2 = cases.scenario_inputs(rs2, sc, grid.BANK_SMALL)
            except cases.Excluded as e:
                inputs[sc] = str(e)
                continue
            assert np.array_equal(r1[0], r2[0])
            inputs[sc] = (r1[0], r1[1][w], r2[1][w])
        if isinstance(inputs[sc], str):
            row["replays"][f"{sc} {v}"] = {"excluded": inputs[sc]}
            continue
        rates, Ra, Rb = inputs[sc]
        a = rules.replay_v(Ra, rates, V1, rules.PRIMARY, detail=True)
        b = rules2.replay_v2(Rb, rates, V2, rules2.PRIMARY, detail=True)
        d = {k: float(np.max(np.abs(a[k] - b[k]))) for k in KEYS}
        need_real = float(Ra.P.need_real)
        rec = {"max_abs": {k: mc.r2(v_, 6) for k, v_ in d.items()},
               "success_disagree": int(np.sum(a["success"] != b["success"])),
               "first_fail_disagree": int(np.sum(a["first_fail"] != b["first_fail"])),
               "heirs_max_abs": mc.r2(np.max(np.abs(a["bequest_real"] - b["bequest_real"])), 6),
               "spend_max_rel_need": float(d["spend_real"] / need_real),
               "conv_total_diff_nominal_max": mc.r2(np.max(np.abs(a["x_n"].sum(1) - b["x_n"].sum(1))), 4),
               "p2_balance_max": mc.r2(np.max(np.abs(b["bal_in_n"][:, 1])), 4)}
        if s2:
            rec["pass"] = bool(rec["spend_max_rel_need"] <= TIE)
        else:
            rec["pass"] = bool(max(d.values()) <= BAR and rec["success_disagree"] == 0
                               and rec["heirs_max_abs"] <= BAR and rec["first_fail_disagree"] == 0)
        worst["max_abs_usd"] = max(worst["max_abs_usd"], max(d.values()))
        worst["spend_rel_need"] = max(worst["spend_rel_need"], rec["spend_max_rel_need"])
        row["replays"][f"{sc} {v}"] = rec
    # figures and counters, V0 base mc100 (M1 only: the S2 token is a known difference)
    if not s2:
        rates, Ra, Rb = inputs["base"]
        f1, e1, p1, c1 = rules.figures_v(Ra, rates, rules.VARIANTS["V0"], rules.PRIMARY, per_path=True, counters=True)
        f2, e2, p2, c2 = rules2.figures_v2(Rb, rates, rules2.VARIANTS2["V0"], rules2.PRIMARY, per_path=True,
                                           counters=True)
        fig_diff = {k: abs(f1[k] - f2[k]) for k in f1}
        ev_bad = []
        for part in c1:
            for name, e in c1[part]["events"].items():
                e2_ = c2[part]["events"].get(name)
                if e2_ is None:
                    ev_bad.append(f"{part} {name} missing")
                    continue
                if e["path_years"] != e2_["path_years"] or abs(e["usd_real"] - e2_["usd_real"]) > BAR * max(
                        1, e["path_years"]):
                    ev_bad.append(f"{part} {name}: {e['path_years']} {e['usd_real']} vs {e2_['path_years']} "
                                  f"{e2_['usd_real']}")
        row["figures_counters_v0"] = {"figures_max_abs_diff": max(fig_diff.values()),
                                      "figures_diff": {k: float(v) for k, v in fig_diff.items() if v},
                                      "events_differ": ev_bad,
                                      "ties_equal": e1["ties"] == e2["ties"],
                                      "pass": bool(max(fig_diff.values()) <= 1e-6 and not ev_bad
                                                   and e1["ties"] == e2["ties"])}
    row["worst"] = worst
    row["pass"] = bool(not view_bad and all(r.get("pass", True) for r in row["replays"].values())
                       and row.get("figures_counters_v0", {}).get("pass", True))
    row["wall_s"] = round(time.perf_counter() - t0, 1)
    return row


def main(argv):
    workers = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 4
    recs = list(gm.PILOT_RECORDS)
    jobs = [(r, w) for r in recs for w in gm.PLANS] + [(gm.arm(r, "S2"), w) for r in recs for w in gm.PLANS]
    if "--only" in argv:
        keep = set(argv[argv.index("--only") + 1].split(","))
        jobs = [j for j in jobs if j[0] in keep]
    t0 = time.perf_counter()
    res = {}
    with grid.cpu_lock("married E8 tiers"):
        with ProcessPoolExecutor(workers, initializer=grid.drop_inherited_lock) as ex:
            for row in ex.map(run, jobs):
                res[f"{row['case']} {row['plan']}"] = row
                print(row["case"], row["plan"], "PASS" if row["pass"] else "FAIL", row["worst"],
                      "view", row["view_reproduces_tier1"], row.get("figures_counters_v0", {}).get("pass"),
                      row["wall_s"], flush=True)
    m1 = [r for r in res.values() if r["arm"] == "M1"]
    s2 = [r for r in res.values() if r["arm"] == "S2"]

    def agg(rows):
        recs_ = [x for r in rows for x in r["replays"].values() if "max_abs" in x]
        return {"cells": len(rows), "pass": sum(r["pass"] for r in rows), "replays": len(recs_),
                "max_abs_usd_any_key": max((max(x["max_abs"].values()) for x in recs_), default=None),
                "max_spend_rel_need": max((x["spend_max_rel_need"] for x in recs_), default=None),
                "max_heirs_abs": max((x["heirs_max_abs"] for x in recs_), default=None),
                "success_disagree_total": sum(x["success_disagree"] for x in recs_),
                "max_conv_total_diff_nominal": max((x["conv_total_diff_nominal_max"] for x in recs_), default=None),
                "view_reproduces_tier1_all": all(r["view_reproduces_tier1"] for r in rows)}

    summ = {"M1": agg(m1), "S2": agg(s2), "wall_s": round(time.perf_counter() - t0, 1)}
    # S2: the household conversion difference per path-year, per variant, against the token's $1 a year
    by_v = {}
    for r in s2:
        for key, x in r["replays"].items():
            if "max_abs" in x:
                v = key.split()[1]
                by_v[v] = max(by_v.get(v, 0.0), x["max_abs"]["x_n"])
    summ["S2"]["conv_per_year_max_by_variant"] = by_v
    summ["S2"]["conv_over_token_1usd"] = sorted(v for v, m in by_v.items() if m > 1.0)
    summ["S2"]["conv_over_token_note"] = (
        "V5 (fixed real dollars) converts whatever pre-tax is left once the plan's fixed conversion exceeds it; "
        "Tier 1 carries p2's $1 token inside the holder's pre-tax balance, where it compounds at the plan's "
        "returns (about $3.6 by year 19 on IV-1_r3@S2), while Tier 2 keeps it on p2, who draws it out early. "
        "The difference is the compounded token, not a rule difference.")
    summ["M1"]["figures_counters_v0_pass"] = sum(r["figures_counters_v0"]["pass"] for r in m1)
    ok = all(r["pass"] for r in res.values())
    import rules2

    out = {"check": "E8", "ok": ok, "tier2_rev": rules2.TIER2_REV, "bar_usd_m1": BAR, "tie_band_s2": TIE, "date_pin": mc.DATE_PIN,
           "summary": summ, "failing": [k for k, r in res.items() if not r["pass"]], "cells": res}
    print(summ, "ok:", ok, "->", mc.jdump(out, "e8_tiers.json"), flush=True)


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    main(sys.argv[1:])
