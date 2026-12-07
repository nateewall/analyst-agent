"""Year-by-year detail for selected mc100 paths under V0, V6 and V7 (section C: the paths V7 breaks; also the
paths V6 breaks, for contrast). No Owl solve, no change to broad/rules: each cell's 100 paths are replayed again
with rules.replay_v (detail=True, counters on) from the setup cache, with the date pinned to 2026-12-06. To read
the rule's own per-year quantities (the income cap's room L, the top-up rooms and takes, V7's five slots, the
income excess), rules._record is wrapped in this process only; the wrapper copies arrays and then calls the
original, so no replay number changes.

Consistency check: for every selected path, success, first failing year and lifetime tax must equal the grid cell
in raw/replay (lifetime tax to the cent). The result is in data/detail_check.json.

Selected paths: from data/paths_mc100.parquet (extract.py), 10 scenarios, every path where V7 fails and V0 funds,
and every path where V6 fails and V0 funds.
Writes data/detail_years.parquet (one row per path x variant x year, real dollars) and data/detail_check.json.
Run under the CPU lock: flock <scratch>/perf/cpu.lock python c_detail.py
"""

import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "checks"))
from tchk_common import cases, rules, setup  # noqa: E402  (pins the date, single-threaded BLAS, setup cache)

from tu_common import DATA, KEY, SCEN, VARS, load  # noqa: E402

CAPTURE = []


def _wrap():
    orig = rules._record

    def rec(C, Y, V, s, g, w, x, d, spend, need, fail, info):
        R, n = Y.R, Y.n
        row = {"n": n, "g": g.copy(), "need": need.copy(), "spend": spend.copy(), "d": d.copy(), "x": x.copy(),
               "w": w.copy(), "b": Y.b.copy(), "fail": fail.copy(), "take": info["take"].copy(),
               "E": info["E"].copy(), "rooms": info["rooms"].copy(), "rmd": info["rmd"].copy(),
               "cap_target": R.O_plan[n] * s}
        if V.income_cap:
            row.update(L=info["L"].copy(), cut=info["cut"].copy(), wcut=info["wcut"].copy(),
                       income_excess=info["income_excess"].copy())
        if V.topup == "cap_room":
            row["e5"] = info["e5"].copy()
        CAPTURE.append(row)
        return orig(C, Y, V, s, g, w, x, d, spend, need, fail, info)

    rules._record = rec


def main():
    _wrap()
    p = load("paths_mc100", columns=[*KEY, "variant", "success", "first_fail_year", "lifetime_tax"])
    p = p[p.scenario.isin(SCEN)]
    w = p.pivot_table(index=KEY, columns="variant", values="success").reset_index()
    sel = w[((w.V0 == 1) & (w.V7 == 0)) | ((w.V0 == 1) & (w.V6 == 0))]
    sel = sel.assign(set=np.where((sel.V7 == 0) & (sel.V6 == 0), "both", np.where(sel.V7 == 0, "V7", "V6")))
    print("selected paths", len(sel), sel.set.value_counts().to_dict(), flush=True)
    stored = p.set_index([*KEY, "variant"])
    rows, checks = [], []
    for case, cg in sel.groupby("case"):
        rs = setup(case)
        for (plan, scen), x in cg.groupby(["plan", "scenario"]):
            rates, R, _ = cases.scenario_inputs(rs, scen, "mc100")
            Rp = R[plan]
            idx = x.path.to_numpy()
            age0 = rs.year0 - Rp.P.yob
            for var in VARS:
                V = rules.VARIANTS[var]
                CAPTURE.clear()
                C = rules.Counters(len(rates), Rp.P.N)
                r = rules.replay_v(Rp, rates, V, rules.PRIMARY, C=C, detail=True)
                for i in idx:
                    st = stored.loc[(case, plan, scen, i, var)]
                    chk = {"case": case, "plan": plan, "scenario": scen, "path": int(i), "variant": var,
                           "success_ok": bool(int(r["success"][i]) == int(st.success)),
                           "first_fail_ok": bool(int(r["first_fail"][i]) == int(st.first_fail_year)),
                           "tax_diff": float(round(r["lifetime_tax"][i], 2) - st.lifetime_tax)}
                    checks.append(chk)
                    for Y in CAPTURE:
                        n = Y["n"]
                        g = Y["g"][i]
                        o = {"case": case, "plan": plan, "scenario": scen, "path": int(i), "variant": var,
                             "year": n, "age": age0 + n, "horizon": Rp.P.N, "target": rs.target,
                             "need": Y["need"][i] / g, "spend": Y["spend"][i] / g, "fail": bool(Y["fail"][i]),
                             "deposit": Y["d"][i] / g, "x": Y["x"][i] / g, "topup": Y["E"][i] / g,
                             "rmd": Y["rmd"][i] / g, "cap_target": Y["cap_target"][i] / g,
                             "tax": r["tax_n"][i, n] / g, "ordinary_income": r["O_n"][i, n] / g,
                             "medicare": r["med_n"][i, n] / g,
                             "plan_w_taxable": Rp.P.w_plan[0, n] / Rp.P.gamma_plan[n],
                             "tx_gone": bool(Rp.P.w_plan[0, n] > rules.EPS and Y["b"][i, 0] <= rules.EPS)}
                        for j, a in enumerate(rules.ACCT):
                            o[f"bal_{a}"] = Y["b"][i, j] / g
                            o[f"w_{a}"] = Y["w"][i, j] / g
                            o[f"take_{a}"] = Y["take"][i, j] / g
                            o[f"room_{a}"] = Y["rooms"][i, j] / g
                        if "L" in Y:
                            o["L"] = Y["L"][i] / g
                            o["cap_cut"] = (Y["cut"][i] + Y["wcut"][i]) / g
                            o["income_excess"] = Y["income_excess"][i] / g
                        if "e5" in Y:
                            for k, nm in enumerate(rules.CAP_ROOM_SLOTS):
                                o[f"slot_{nm}"] = Y["e5"][i, k] / g
                        rows.append(o)
            print(case, plan, scen, len(idx), flush=True)
    D = pd.DataFrame(rows)
    D.to_parquet(os.path.join(DATA, "detail_years.parquet"))
    ck = pd.DataFrame(checks)
    out = {"paths": int(len(sel)), "path_variant_rows": int(len(ck)),
           "success_mismatches": int((~ck.success_ok).sum()), "first_fail_mismatches": int((~ck.first_fail_ok).sum()),
           "tax_max_abs_diff": float(ck.tax_diff.abs().max()), "sets": sel.set.value_counts().to_dict()}
    out["ok"] = out["success_mismatches"] == 0 and out["first_fail_mismatches"] == 0 and out["tax_max_abs_diff"] < 0.006
    with open(os.path.join(DATA, "detail_check.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
