"""Check (d): V0, V6 and V7 on Owl's own mean-rate path (rerun/meanpath_v0.py adapted), every ok case, both plans,
from the setup cache (no Owl solve). Per row: does the rule fund the need, min spending ratio, heirs against Owl's
plan, total conversions against Owl's, and the guardrail events that fire. V0's rows are compared with
rerun/meanpath_v0.json (the broad run's file) field by field.
Writes out/meanpath_v0_v6_v7.json. usage: flock <lock> python d_meanpath.py
"""
import json
import sys
import time

sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad/topup/checks")
from tchk_common import B, PLANS, cases, ok_cases, rules, setup, write_json  # noqa: E402

VARS = ("V0", "V6", "V7")


def main():
    t0 = time.perf_counter()
    rows = []
    for cid in ok_cases():
        rs = setup(cid)
        _, R, _ = cases.scenario_inputs(rs, "base", "mc100")
        for plan in PLANS:
            Rp = R[plan]
            N = Rp.P.N
            mean = Rp.tau_exp[None, :, :].copy()  # the plan's own rates (constant BASE means)
            owl_beq = rs.plan_info[plan]["bequest_real"]
            conv_owl = rs.plan_info[plan]["conversions_total_nominal"]
            for vn in VARS:
                V = rules.VARIANTS[vn]
                C = rules.Counters(1, N)
                r = rules.replay_v(Rp, mean, V, rules.PRIMARY, C=C, detail=True)
                ev = {k: {"path_years": v["path_years"], "usd_real": v["usd_real"]}
                      for k, v in C.summary(V)["events"].items() if v["path_years"]}
                beq = float(r["bequest_real"][0])
                rows.append({"case": cid, "plan": plan, "variant": vn, "funds_need": bool(r["success"][0]),
                             "min_spend_ratio": float(r["min_ratio"][0]), "heirs_rule": beq, "heirs_owl": owl_beq,
                             "bequest_err_pct": 100 * (beq / owl_beq - 1) if abs(owl_beq) > 1000 else None,
                             "conv_rule_nominal": float(r["x_n"][0].sum()), "conv_owl_nominal": conv_owl,
                             "events": ev})
    # V0 against the broad run's mean-path file
    old = {(x["case"], x["plan"]): x for x in json.load(open(f"{B}/rerun/meanpath_v0.json"))["rows"]}
    v0_diffs = []
    for x in rows:
        if x["variant"] != "V0":
            continue
        o = old[(x["case"], x["plan"])]
        for k in ("funds_need", "min_spend_ratio", "heirs_rule", "heirs_owl", "bequest_err_pct", "conv_rule_nominal",
                  "conv_owl_nominal"):
            if o[k] != x[k]:
                v0_diffs.append([x["case"], x["plan"], k, o[k], x[k]])
        for e, d in o["events"].items():
            if x["events"].get(e) != d:
                v0_diffs.append([x["case"], x["plan"], f"events.{e}", d, x["events"].get(e)])
        extra = set(x["events"]) - set(o["events"])
        if extra - set(("topup_pretax_in_room", "topup_pretax_over_cap", "roth_while_pretax_left",
                        "topup_raised_income_over_cap")):
            v0_diffs.append([x["case"], x["plan"], "unexpected new events", None, sorted(extra)])

    def summ(vn, plan=None):
        rs_ = [x for x in rows if x["variant"] == vn and (plan is None or x["plan"] == plan)]
        errs = sorted(x["bequest_err_pct"] for x in rs_ if x["bequest_err_pct"] is not None)
        med = errs[len(errs) // 2] if len(errs) % 2 else 0.5 * (errs[len(errs) // 2 - 1] + errs[len(errs) // 2])
        return {"rows": len(rs_), "funded": sum(x["funds_need"] for x in rs_),
                "not_funded": [f'{x["case"]}/{x["plan"]} ({x["min_spend_ratio"]:.6f})' for x in rs_ if not x["funds_need"]],
                "heirs_err_pct_median": round(med, 3), "heirs_err_pct_min": round(errs[0], 3),
                "heirs_err_pct_max": round(errs[-1], 3),
                "heirs_within_1pct": sum(abs(e) <= 1 for e in errs), "heirs_rows_compared": len(errs),
                "heirs_rule_sum": round(sum(x["heirs_rule"] for x in rs_), 2),
                "heirs_owl_sum": round(sum(x["heirs_owl"] for x in rs_), 2)}

    summary = {vn: {"all": summ(vn), "optimized": summ(vn, "optimized"), "base": summ(vn, "base")} for vn in VARS}
    # where V6 / V7 differ from V0 on the mean path
    by = {(x["case"], x["plan"], x["variant"]): x for x in rows}
    changed = {}
    for vn in ("V6", "V7"):
        changed[vn] = [{"case": c, "plan": p, "funds_v0": by[(c, p, "V0")]["funds_need"], f"funds_{vn}": x["funds_need"],
                        "heirs_v0": round(by[(c, p, "V0")]["heirs_rule"], 2), f"heirs_{vn}": round(x["heirs_rule"], 2),
                        "heirs_owl": round(x["heirs_owl"], 2)}
                       for (c, p, v), x in by.items() if v == vn
                       and (x["funds_need"] != by[(c, p, "V0")]["funds_need"]
                            or abs(x["heirs_rule"] - by[(c, p, "V0")]["heirs_rule"]) > 0.005)]
    out = {"rules_rev_code": "broad/rules/rules.py after the 2026-12-07 top-up work (V0 arithmetic unchanged)",
           "settings": rules.PRIMARY.describe(), "summary": summary, "v0_matches_broad_run_file": not v0_diffs,
           "v0_diffs": v0_diffs, "rows_changed_vs_v0": changed, "rows": rows,
           "wall_s": round(time.perf_counter() - t0, 1)}
    print(write_json("meanpath_v0_v6_v7.json", out))
    for vn in VARS:
        print(vn, {k: v for k, v in summary[vn]["all"].items()})
    print("V0 matches rerun/meanpath_v0.json:", not v0_diffs, v0_diffs[:3])
    print({vn: len(v) for vn, v in changed.items()})


if __name__ == "__main__":
    main()
