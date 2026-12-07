"""Tables for the report from out/eval_<case>.json, out/pinned_<case>.json and out/timing_<case>.json.

usage: summarize.py   ->  out/tables.md
"""

import glob
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
CASES = ["demo", "widow72_FL", "modest_single", "torpedo_single", "late_claim_62_70", "other_inc_single", "demo_ns58"]
BANKS = ("mc100", "s2002x200")
PLANS = ("optimized", "base")
ev = {c: json.load(open(f"{OUT}/eval_{c}.json")) for c in CASES if os.path.exists(f"{OUT}/eval_{c}.json")}
RULES = next(iter(ev.values()))["rules"] if ev else []
lines = []


def P(s=""):
    lines.append(s)


def short(c):
    return {"late_claim_62_70": "late_claim", "other_inc_single": "other_inc", "torpedo_single": "torpedo",
            "modest_single": "modest", "widow72_FL": "widow72"}.get(c, c)


def pct(a, b):
    return 100.0 * (a / b - 1.0) if b else float("nan")


# ---------------------------------------------------------------- aggregate per rule
P("### Summary per rule over every case x plan x bank")
P()
P("Signed figures are rule minus Owl. Success and risks in points; spending, heirs in %. "
  f"{len(ev)} cases x 2 plans x 2 banks = {len(ev) * 4} rows.")
P()
P("Heirs: rows where Owl's median heirs is under $20k are left out (modest base on mc100: $787; demo_ns58: $0), "
  "since a median that sits on the zero-heirs mass is not a meaningful percentage.")
P()
P("| rule | success err (pts): mean signed, mean abs, max abs | paths Owl-only / rule-only | gain err (pts): mean abs, max abs | sust. p10 err %: mean, worst | median heirs err %: median, range | shortfall err (pts): mean | stress err (pts): mean abs, max abs |")
P("|---|---|---|---|---|---|---|---|")
for r in RULES:
    se, ge, p10, hh, sf, st, oo, ro = [], [], [], [], [], [], 0, 0
    for c, e in ev.items():
        for b in BANKS:
            rr, owl = e[b][r], e[b]["owl"]
            for w in PLANS:
                f, o = rr[w]["figures"], owl[w]
                se.append(100 * (f["probability_of_success"] - o["probability_of_success"]))
                p10.append(pct(f["sustainable_spending"], o["sustainable_spending"]))
                hh.append(pct(f["median_net_to_heirs"], o["median_net_to_heirs"]) if o["median_net_to_heirs"] >= 20000 else np.nan)
                sf.append(100 * (f["shortfall_severity"] - o["shortfall_severity"]))
                for k in ("healthcare_risk", "early_retirement_risk", "inflation_risk"):
                    st.append(100 * (f[k] - o[k]))
                oo += rr[w]["agreement"]["owl_only"]
                ro += rr[w]["agreement"]["rule_only"]
            ge.append(100 * (rr["gain_rule"] - rr["gain_owl"]))
    se, ge, p10, hh, sf, st = map(np.array, (se, ge, p10, hh, sf, st))
    P(f"| {r} | {np.mean(se):+.2f}, {np.mean(np.abs(se)):.2f}, {np.max(np.abs(se)):.1f} | {oo} / {ro} | "
      f"{np.mean(np.abs(ge)):.2f}, {np.max(np.abs(ge)):.1f} | {np.nanmean(p10):+.2f}, {np.nanmin(p10):+.2f} | "
      f"{np.nanmedian(hh):+.1f}, {np.nanmin(hh):+.1f} to {np.nanmax(hh):+.1f} | "
      f"{np.mean(sf):+.2f} | {np.mean(np.abs(st)):.2f}, {np.max(np.abs(st)):.0f} |")
P()

# ---------------------------------------------------------------- success and agreement
for b in BANKS:
    P(f"### Probability of success, {b}: rule (Owl-only paths / rule-only paths)")
    P()
    P("| case | plan | Owl | " + " | ".join(RULES) + " |")
    P("|---|---|---|" + "---|" * len(RULES))
    for c, e in ev.items():
        for w in PLANS:
            row = [short(c), w, f"{e[b]['owl'][w]['probability_of_success']:.3f}"]
            for r in RULES:
                a = e[b][r][w]["agreement"]
                row.append(f"{e[b][r][w]['figures']['probability_of_success']:.3f} ({a['owl_only']}/{a['rule_only']})")
            P("| " + " | ".join(row) + " |")
    P()

P("### Optimized minus base gain in success (points): Owl, then each rule")
P()
P("| case | bank | Owl | " + " | ".join(RULES) + " |")
P("|---|---|---|" + "---|" * len(RULES))
for c, e in ev.items():
    for b in BANKS:
        P(f"| {short(c)} | {b} | {100 * e[b][RULES[0]]['gain_owl']:+.1f} | " +
          " | ".join(f"{100 * e[b][r]['gain_rule']:+.1f}" for r in RULES) + " |")
P()


def fig_table(title, key, fmt, rel):
    P(f"### {title}")
    P()
    P("| case | plan | bank | Owl | " + " | ".join(RULES) + " |")
    P("|---|---|---|---|" + "---|" * len(RULES))
    for c, e in ev.items():
        for w in PLANS:
            for b in BANKS:
                o = e[b]["owl"][w][key]
                cells = []
                for r in RULES:
                    v = e[b][r][w]["figures"][key]
                    cells.append(f"{pct(v, o):+.1f}%" if rel and o else f"{100 * (v - o):+.1f}")
                P(f"| {short(c)} | {w} | {b} | {fmt(o)} | " + " | ".join(cells) + " |")
    P()


fig_table("Sustainable spending p10: Owl ($), rule error (%)", "sustainable_spending", lambda v: f"{v:,.0f}", True)
fig_table("Median net to heirs: Owl ($), rule error (%)", "median_net_to_heirs", lambda v: f"{v:,.0f}", True)
fig_table("Shortfall severity: Owl, rule minus Owl (points)", "shortfall_severity", lambda v: f"{v:.3f}", False)
for k, t in (("healthcare_risk", "Healthcare"), ("early_retirement_risk", "Early-retirement"), ("inflation_risk", "Inflation")):
    fig_table(f"{t} risk: Owl, rule minus Owl (points)", k, lambda v: f"{v:.2f}", False)

# ---------------------------------------------------------------- where the disagreements sit
P("### Where the success disagreements sit (both banks, both plans)")
P()
P("Owl-only paths: the rule's sustainable spending over the need (%), pooled. Rule-only paths: Owl's. "
  "Band: rule-failing paths within m% below the need (paths to re-solve) and the Owl-only paths they contain.")
P()
P("| rule | Owl-only paths: rule margin % (n, median, worst) | rule-only: Owl margin % (n, median) | band 1%: re-solve / catches | 2% | 3% | 5% | Owl-only total |")
P("|---|---|---|---|---|---|---|---|")
for r in RULES:
    oo, ro, band, tot = [], [], {m: [0, 0] for m in ("1%", "2%", "3%", "5%")}, 0
    for c, e in ev.items():
        for b in BANKS:
            for w in PLANS:
                d = e[b][r][w]
                oo += d["owl_only_rule_margin_pct"]
                ro += d["rule_only_owl_margin_pct"]
                tot += d["agreement"]["owl_only"]
                for m in band:
                    band[m][0] += d["band"][m][0]
                    band[m][1] += d["band"][m][1]
    P(f"| {r} | {len(oo)}, {np.median(oo) if oo else 0:+.2f}, {min(oo) if oo else 0:+.2f} | "
      f"{len(ro)}, {np.median(ro) if ro else 0:+.2f} | " +
      " | ".join(f"{band[m][0]} / {band[m][1]}" for m in band) + f" | {tot} |")
P()

# ---------------------------------------------------------------- heirs per path and spending per path
P("### Per path, against Owl (pooled medians over cases, plans, banks)")
P()
P("| rule | heirs ratio rule/Owl on paths both fund: median of medians | p10 of p10s | spending err % on paths both fail: median of medians |")
P("|---|---|---|---|")
for r in RULES:
    hm, hp, sm = [], [], []
    for c, e in ev.items():
        for b in BANKS:
            for w in PLANS:
                d = e[b][r][w]
                if d["heirs_ratio_on_both_funded"]:
                    hm.append(d["heirs_ratio_on_both_funded"]["0.5"])
                    hp.append(d["heirs_ratio_on_both_funded"]["0.1"])
                if d["spending_err_on_both_failing_pct"]:
                    sm.append(d["spending_err_on_both_failing_pct"]["0.5"])
    P(f"| {r} | {np.median(hm):.3f} | {np.median(hp):.3f} | {np.median(sm):+.2f} |")
P()

# ---------------------------------------------------------------- mean path
P("### Mean-path check (Owl's own mean-rate path)")
P()
P("Heirs at the need vs Owl's solved plan (%); conversions: largest yearly error ($) and total (rule / Owl, $k); "
  "sustainable spending (16-step bisection) vs Owl's maxSpending on that path with the simulation's pins (%).")
P()
P("| case | plan | " + " | ".join(RULES) + " |")
P("|---|---|" + "---|" * len(RULES))
for c, e in ev.items():
    for w in PLANS:
        cells = []
        for r in RULES:
            m = e["mean_path"][r][w]
            ok = "" if m["success_at_need"] else " FAIL"
            cells.append(f"heirs {m['heirs_err_pct_vs_plan']:+.1f}%, x {m['conv_max_abs_year_err']:,}"
                         f" ({m['conv_total_rule'] / 1000:.0f}/{m['conv_total_owl'] / 1000:.0f}k), "
                         f"g {m['sustainable_err_pct_vs_owl']:+.1f}%{ok}")
        P(f"| {short(c)} | {w} | " + " | ".join(cells) + " |")
P()

# ---------------------------------------------------------------- Owl pinned to each rule's decisions
pinned = {c: json.load(open(f"{OUT}/pinned_{c}.json")) for c in CASES if os.path.exists(f"{OUT}/pinned_{c}.json")}
if pinned:
    P("### Owl fully pinned to each rule's mean-path decisions (maxSpending)")
    P()
    P("Owl first-year spending minus the need ($), and replay heirs vs Owl's bequest for the same decisions (%).")
    P()
    P("| case | plan | " + " | ".join(RULES) + " |")
    P("|---|---|" + "---|" * len(RULES))
    for c, d in pinned.items():
        for w in PLANS:
            cells = []
            for r in RULES:
                v = d[w].get(r)
                if v is None:
                    cells.append("-")
                elif v["owl_g0_minus_need"] is None:
                    cells.append(v["owl"])
                else:
                    cells.append(f"{v['owl_g0_minus_need']:+.0f}, {v['heirs_diff_pct']:+.2f}%" +
                                 ("" if v["owl"].startswith("oscillatory") or v["owl"] == "monotonic" else f" [{v['owl']}]"))
            P(f"| {short(c)} | {w} | " + " | ".join(cells) + " |")
    P()

# ---------------------------------------------------------------- timing
for path in sorted(glob.glob(f"{OUT}/timing_*.json")):
    t = json.load(open(path))
    P(f"### Wall time per plan, all seven figures, cheap bisection ({t['case']}, median of {t['reps']}, seconds)")
    P()
    P("| rule | optimized 100 | base 100 | optimized 1,000 | base 1,000 | success only, optimized 100 / 1,000 | tax evaluations per year (main replay, optimized 100) |")
    P("|---|---|---|---|---|---|---|")
    for r in RULES:
        if r not in t:
            continue
        d = t[r]
        P(f"| {r} | {d['optimized_100']['all7_median_s']:.2f} | {d['base_100']['all7_median_s']:.2f} | "
          f"{d['optimized_1000']['all7_median_s']:.2f} | {d['base_1000']['all7_median_s']:.2f} | "
          f"{d['optimized_100']['success_only_s']:.3f} / {d['optimized_1000']['success_only_s']:.3f} | "
          f"{d['optimized_100']['tax_evals_per_year_main'] if r != 'R0' else 'n/a (legacy loop)'} |")
    P()

# ---------------------------------------------------------------- Owl ground-truth wall
P("### Owl ground truth wall time per plan (as committed, 4 threads)")
P()
P("| case | mc100 optimized | mc100 base | s2002x200 optimized | s2002x200 base |")
P("|---|---|---|---|---|")
for c in CASES:
    cells = []
    for b in BANKS:
        f = f"{OUT}/truth_{b}_{c}.json"
        if os.path.exists(f):
            m = json.load(open(f))
            cells += [f"{m['optimized']['wall_s']:.1f}", f"{m['base']['wall_s']:.1f}"]
        else:
            cells += ["-", "-"]
    P(f"| {short(c)} | " + " | ".join(cells) + " |")
P()
open(f"{OUT}/tables.md", "w").write("\n".join(lines))
print("\n".join(lines))
