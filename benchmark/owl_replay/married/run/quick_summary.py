"""Light summary of the broad run for the hand-off (reads raw/, no Owl, no lock):
- F03 against today (Owl as committed) on the base scenario, mc100: per-path success flips, and
  how far each flipped path's spending is from the need;
- V0 against Owl F03 per path on every scenario (both fund, both fail, only Owl funds, only V0 funds).
Writes raw/checks/f03_flips.json and raw/checks/v0_vs_owl_f03.json.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grid  # noqa: E402


def load(path):
    with open(path) as f:
        return json.load(f)


def flips():
    out = {"cells": [], "totals": {}}
    tot = {"cells": 0, "paths": 0, "flips": 0, "today_funds_f03_fails": 0, "f03_funds_today_fails": 0,
           "stress_paths": 0, "stress_flips": 0}
    worst = 0.0
    for case in grid.ok_cases():
        for p in grid.PLANS:
            a = grid.truth_path(case, p, "base", "mc100", "today")
            b = grid.truth_path(case, p, "base", "mc100", "F03")
            if not (os.path.exists(a) and os.path.exists(b)):
                continue
            ta, tb = load(a), load(b)
            T = ta["target"]
            sa, sb = ta["per_path"]["success"], tb["per_path"]["success"]
            ga, gb = ta["per_path"]["spending"], tb["per_path"]["spending"]
            fl = [k for k in range(len(sa)) if sa[k] != sb[k]]
            rel = [abs(gb[k] - ga[k]) / T for k in range(len(ga))]
            worst = max(worst, max(rel))
            sf = 0
            sp = 0
            for s in ("stress_healthcare", "stress_early", "stress_inflation"):
                xa, xb = ta["stress_per_path"][s]["success"], tb["stress_per_path"][s]["success"]
                sp += len(xa)
                sf += sum(1 for x, y in zip(xa, xb, strict=True) if x != y)
            cell = {"case": case, "plan": p, "reused_today": bool(ta.get("reused_from")),
                    "success_today": ta["figures"]["probability_of_success"],
                    "success_F03": tb["figures"]["probability_of_success"],
                    "flipped_paths": fl,
                    "flip_detail": [{"path": k, "today_success": sa[k], "F03_success": sb[k],
                                     "today_spending_vs_need_pct": round(100 * (ga[k] / T - 1), 4),
                                     "F03_spending_vs_need_pct": round(100 * (gb[k] / T - 1), 4)} for k in fl],
                    "max_abs_spending_diff_pct_of_need": round(100 * max(rel), 4),
                    "stress_flips": sf}
            out["cells"].append(cell)
            tot["cells"] += 1
            tot["paths"] += len(sa)
            tot["flips"] += len(fl)
            tot["today_funds_f03_fails"] += sum(1 for k in fl if sa[k] and not sb[k])
            tot["f03_funds_today_fails"] += sum(1 for k in fl if sb[k] and not sa[k])
            tot["stress_paths"] += sp
            tot["stress_flips"] += sf
    tot["max_abs_spending_diff_pct_of_need"] = round(100 * worst, 4)
    out["totals"] = tot
    grid.write_json(os.path.join(grid.RAW, "checks", "f03_flips.json"), out)
    return tot


def v0_vs_owl():
    res = {}
    for sc in grid.SCENARIOS:
        t = {"cells": 0, "paths": 0, "both_fund": 0, "both_fail": 0, "only_owl_funds": 0, "only_v0_funds": 0,
             "missing_cells": 0}
        for case in grid.ok_cases():
            for p in grid.PLANS:
                a = grid.replay_path(case, p, sc, "mc100", "V0")
                b = grid.truth_path(case, p, sc, "mc100", "F03")
                if not (os.path.exists(a) and os.path.exists(b)):
                    t["missing_cells"] += 1
                    continue
                r, o = load(a)["per_path"]["success"], load(b)["per_path"]["success"]
                t["cells"] += 1
                t["paths"] += len(r)
                for x, y in zip(r, o, strict=True):
                    if x and y:
                        t["both_fund"] += 1
                    elif not x and not y:
                        t["both_fail"] += 1
                    elif y:
                        t["only_owl_funds"] += 1
                    else:
                        t["only_v0_funds"] += 1
        res[sc] = t
    grid.write_json(os.path.join(grid.RAW, "checks", "v0_vs_owl_f03.json"), res)
    return res


if __name__ == "__main__":
    print(json.dumps({"f03_flips": flips(), "v0_vs_owl_f03": v0_vs_owl()}, indent=1))
