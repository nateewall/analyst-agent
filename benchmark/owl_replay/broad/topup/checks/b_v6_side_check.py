"""Check (b): rules.VARIANTS["V6"] reproduces rerun/topup_order_check.py's V6 exactly.

Every ok case x both plans x the 10 scenarios, mc100, main replay with counters on (as the side check ran):
per-path success, first failing year, lifetime tax, bequest (and min spending ratio) of V6 against
raw/checks/topup_order_paths.parquet, exact float equality. V0 is compared the same way (unrounded V0
regression on all 104,000 paths). V7 runs alongside as a sanity read only (no Owl classes here).
Writes out/b_v6_vs_side_check.json and out/b_paths_v0_v6_v7.parquet.
usage: flock <lock> python b_v6_side_check.py
"""
import multiprocessing as mp
import sys
import time

sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad/topup/checks")
import pandas as pd  # noqa: E402
from tchk_common import B, NEW_EVENTS, OUT, PLANS, SCEN10, cases, np, ok_cases, rules, setup, write_json  # noqa: E402

COLS = ("success", "first_fail", "min_ratio", "lifetime_tax", "bequest_real")


def work(cid):
    rs = setup(cid)
    frames, ev = [], []
    for sc in SCEN10:
        rates, R, _ = cases.scenario_inputs(rs, sc, "mc100")
        for plan in PLANS:
            n = len(rates)
            d = {"case": [cid] * n, "plan": [plan] * n, "scenario": [sc] * n, "path": np.arange(n)}
            for vn in ("V0", "V6", "V7"):
                V = rules.VARIANTS[vn]
                C = rules.Counters(n, R[plan].P.N)
                r = rules.replay_v(R[plan], rates, V, rules.PRIMARY, C=C)
                for k in COLS:
                    d[f"{vn.lower()}_{k}"] = r[k].astype(np.int8) if k == "success" else r[k]
                summ = C.summary(V)["events"]
                for e in NEW_EVENTS + ("topup_pretax", "topup_roth", "cap_cut_then_topup_pretax", "topup_any"):
                    ev.append({"case": cid, "plan": plan, "scenario": sc, "variant": vn, "event": e,
                               "path_years": summ[e]["path_years"], "paths": summ[e]["paths"],
                               "usd_real": summ[e]["usd_real"], "path_years_total": n * R[plan].P.N})
            frames.append(pd.DataFrame(d))
    return pd.concat(frames, ignore_index=True), ev


def main():
    t0 = time.perf_counter()
    ids = ok_cases()
    with mp.get_context("fork").Pool(4) as pool:
        res = pool.map(work, ids, chunksize=1)
    df = pd.concat([r[0] for r in res], ignore_index=True)
    ev = pd.DataFrame([e for r in res for e in r[1]])
    side = pd.read_parquet(f"{B}/raw/checks/topup_order_paths.parquet")
    key = ["case", "plan", "scenario", "path"]
    m = side.merge(df, on=key, how="outer", suffixes=("_side", ""), indicator=True)
    out = {"paths_new": len(df), "paths_side": len(side), "unmatched_rows": int((m["_merge"] != "both").sum())}
    m = m[m["_merge"] == "both"]
    side_names = {"success": "success", "first_fail": "first_fail_year", "min_ratio": "min_ratio",
                  "lifetime_tax": "lifetime_tax", "bequest_real": "bequest_real"}
    for vn in ("v0", "v6"):
        for k, sk in side_names.items():
            a, b = m[f"{vn}_{k}"].to_numpy(), m[f"{vn}_{sk}" + ("_side" if f"{vn}_{sk}" in df.columns else "")].to_numpy()
            ne = ~((a == b) | (np.isnan(a.astype(float)) & np.isnan(b.astype(float))))
            out[f"{vn}_{k}_mismatches"] = int(ne.sum())
            if ne.any():
                out[f"{vn}_{k}_max_abs_diff"] = float(np.max(np.abs(a[ne].astype(float) - b[ne].astype(float))))
    v0f, v6f, v7f = df.v0_success == 0, df.v6_success == 0, df.v7_success == 0
    out["counts_mc100_10_scenarios"] = {
        "v0_fails": int(v0f.sum()), "v6_fails": int(v6f.sum()), "v7_fails": int(v7f.sum()),
        "v6_funds_where_v0_fails": int((v0f & ~v6f).sum()), "v6_fails_where_v0_funds": int((~v0f & v6f).sum()),
        "v7_funds_where_v0_fails": int((v0f & ~v7f).sum()), "v7_fails_where_v0_funds": int((~v0f & v7f).sum()),
        "v7_funds_where_v6_fails": int((v6f & ~v7f).sum()), "v7_fails_where_v6_funds": int((~v6f & v7f).sum()),
        "note": "sanity read only; the Owl classes (rule failure, tie, market) are for the run agent"}
    side_json = {"v0_fails": 34843, "v6_fails": 33559, "v6_funds_where_v0_fails": 1323, "v6_fails_where_v0_funds": 39}
    out["side_check_json_totals"] = side_json
    out["totals_match_side_check_json"] = all(out["counts_mc100_10_scenarios"][k] == v for k, v in side_json.items())
    tot = ev.groupby(["variant", "event"])[["path_years", "paths", "usd_real", "path_years_total"]].sum()
    out["events_main_replay_totals"] = {f"{v}/{e}": {k: (round(float(x), 2) if k == "usd_real" else int(x))
                                                     for k, x in row.items()} for (v, e), row in tot.iterrows()}
    out["ok"] = (out["unmatched_rows"] == 0 and all(out[f"{vn}_{k}_mismatches"] == 0 for vn in ("v0", "v6")
                                                     for k in side_names))
    out["wall_s"] = round(time.perf_counter() - t0, 1)
    df.to_parquet(f"{OUT}/b_paths_v0_v6_v7.parquet")
    ev.to_csv(f"{OUT}/b_events_by_cell.csv", index=False)
    print(write_json("b_v6_vs_side_check.json", out))
    print({k: v for k, v in out.items() if k != "events_main_replay_totals"})


if __name__ == "__main__":
    main()
