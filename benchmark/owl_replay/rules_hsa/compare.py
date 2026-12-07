"""Compare R7 with Roth-then-HSA (rules/out) against HSA-then-Roth (rules_hsa/out), both vs Owl."""
import json, sys
CASES = "demo,widow72_FL,modest_single,torpedo_single,late_claim_62_70,other_inc_single,demo_ns58".split(",")
F = ["probability_of_success", "sustainable_spending", "median_net_to_heirs", "shortfall_severity",
     "healthcare_risk", "early_retirement_risk", "inflation_risk"]
rows, agg = [], {"old": {}, "new": {}}
changed = 0
for c in CASES:
    o, n = json.load(open(f"rules/out/eval_{c}.json")), json.load(open(f"rules_hsa/out/eval_{c}.json"))
    for bank in ("mc100", "s2002x200"):
        for w in ("optimized", "base"):
            owl = o[bank]["owl"][w]["figures"] if "figures" in o[bank]["owl"][w] else o[bank]["owl"][w]
            fo, fn = o[bank]["R7"][w]["figures"], n[bank]["R7"][w]["figures"]
            diff = {k: (fo[k], fn[k]) for k in F if abs(fo[k] - fn[k]) > 1e-9}
            if diff:
                changed += 1
                print(c, bank, w)
                for k, (a, b) in diff.items():
                    print(f"   {k}: old {a:.4g} -> new {b:.4g}  (Owl {owl[k]:.4g})")
            for tag, f in (("old", fo), ("new", fn)):
                for k in F:
                    if k in ("sustainable_spending", "median_net_to_heirs"):
                        e = 100 * (f[k] / owl[k] - 1) if owl[k] else 0.0
                    else:
                        e = 100 * (f[k] - owl[k])
                    agg[tag].setdefault(k, []).append(e)
            ag = n[bank]["R7"][w]["agreement"]
            if ag != o[bank]["R7"][w]["agreement"]:
                print("   agreement", o[bank]["R7"][w]["agreement"], "->", ag)
print(f"\ncells changed: {changed} of 28")
for k in F:
    a, b = agg["old"][k], agg["new"][k]
    mabs = lambda v: sum(map(abs, v)) / len(v)
    print(f"{k:24s} mean abs err vs Owl: old {mabs(a):.3f}  new {mabs(b):.3f} | worst old {max(map(abs,a)):.2f} new {max(map(abs,b)):.2f}")
