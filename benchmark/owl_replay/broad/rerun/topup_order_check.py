"""Side check (not part of the main grid): does the top-up's pre-tax-before-Roth order cause rule failures?

V6 = V0 with pre-tax moved to the END of the shortfall top-up: taxable, HSA, Roth, pre-tax (V0: taxable,
pre-tax, HSA, Roth). Everything else as V0. Main replay only (success, first failing year, lifetime tax, bequest),
mc100, every ok case, both plans, the 10 distinct scenarios. No Owl solve.
Writes raw/checks/topup_order_paths.parquet (one row per path) and raw/checks/topup_order_check.json.
Date pinned to 2026-12-06 (the setup cache key). Run under the CPU lock.
"""
import dataclasses
import datetime
import json
import os
import sys
import time

S = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
B = f"{S}/replay_scope/broad"
os.environ["ANALYST_AGENT_ENGINES"] = "owl"
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[k] = "1"
sys.path.insert(0, f"{B}/rules")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import cases  # noqa: E402
import rules  # noqa: E402


class FixedDate(datetime.date):
    @classmethod
    def today(cls):
        return cls(2026, 12, 6)


cases.date = FixedDate
SCEN = ["base", "stress_early", "stress_inflation", "stress_healthcare", "lower_returns", "higher_inflation",
        "higher_volatility", "resampled_history", "social_security_cut", "tax_cuts_expire_early"]
V0 = rules.VARIANTS["V0"]
V6 = dataclasses.replace(V0, name="V6", label="V0 with pre-tax last in the top-up (taxable, HSA, Roth, pre-tax)",
                         order=(0, 3, 2, 1))


def main():
    m = json.load(open(f"{B}/cases/manifest.json"))
    ids = [e["id"] for e in m["cases"] if e["status"] == "ok"]
    frames = []
    t0 = time.perf_counter()
    for cid in ids:
        rs = cases.load_run_setup(cid)
        assert rs.from_cache
        for sc in SCEN:
            rates, R, _ = cases.scenario_inputs(rs, sc, "mc100")
            for plan in ("optimized", "base"):
                out = {}
                for V in (V0, V6):
                    C = rules.Counters(len(rates), R[plan].P.N)
                    r = rules.replay_v(R[plan], rates, V, rules.PRIMARY, C=C)
                    out[V.name] = r
                n = len(rates)
                frames.append(pd.DataFrame({
                    "case": [cid] * n, "plan": [plan] * n, "scenario": [sc] * n, "path": np.arange(n),
                    "v0_success": out["V0"]["success"].astype(np.int8),
                    "v6_success": out["V6"]["success"].astype(np.int8),
                    "v0_first_fail_year": out["V0"]["first_fail"], "v6_first_fail_year": out["V6"]["first_fail"],
                    "v0_min_ratio": out["V0"]["min_ratio"], "v6_min_ratio": out["V6"]["min_ratio"],
                    "v0_lifetime_tax": out["V0"]["lifetime_tax"], "v6_lifetime_tax": out["V6"]["lifetime_tax"],
                    "v0_bequest_real": out["V0"]["bequest_real"], "v6_bequest_real": out["V6"]["bequest_real"],
                    "target": [rs.target] * n}))
        print(cid, f"{time.perf_counter() - t0:.0f}s", flush=True)
    df = pd.concat(frames, ignore_index=True)
    os.makedirs(f"{B}/raw/checks", exist_ok=True)
    df.to_parquet(f"{B}/raw/checks/topup_order_paths.parquet")
    tot = {"variant": V6.label, "paths": len(df), "v0_fails": int((df.v0_success == 0).sum()),
           "v6_fails": int((df.v6_success == 0).sum()),
           "v6_funds_where_v0_fails": int(((df.v0_success == 0) & (df.v6_success == 1)).sum()),
           "v6_fails_where_v0_funds": int(((df.v0_success == 1) & (df.v6_success == 0)).sum()),
           "rules_rev": "2026-12-06b", "wall_s": round(time.perf_counter() - t0, 1)}
    with open(f"{B}/raw/checks/topup_order_check.json", "w") as f:
        json.dump(tot, f, indent=1)
    print(json.dumps(tot, indent=1))


if __name__ == "__main__":
    main()
