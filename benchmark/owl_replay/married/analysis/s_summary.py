"""S. Key numbers of the married pilot in one file (tables/S_key_numbers.json), read from the other tables, plus the
power of the adoption test: the smallest number of V0 rule failures a variant must remove (with none added) to pass
item 2 at each band. Writes tables/S_key_numbers.json and S.md.
"""

import json

import pandas as pd

from common import TABLES, binom_two_sided, load_json, save_json, write_md


def need_r(n0):
    """Smallest r (with k = 0) that passes item 2 on n0 V0 rule failures: p < 0.05 and r >= 25% of n0."""
    for r in range(1, n0 + 1):
        if binom_two_sided(r, 0) < 0.05 and r >= 0.25 * n0:
            return r
    return None


def main():
    t = lambda n: pd.read_csv(f"{TABLES}/{n}.csv")
    A = load_json("A_summary")
    bmj = load_json("B_bm")
    P = t("B_m1_pooled")
    C = t("C_class_bands")
    G = t("G_adoption")
    out = {"setups": A, "b_m": bmj}
    out["fail_rates"] = P[["variant", "plan", "paths", "rule_fail_pct", "owl_fail_pct", "gap_pp", "fail1000_pct",
                           "scen1000"]].to_dict(orient="records")
    keep = C[(C.set == "m1") & (C.plan == "both") & C.variant.isin(["V0", "V6", "V7", "VM1", "VM5"])]
    out["classes_both_plans"] = keep.to_dict(orient="records")
    out["T"] = {"T1_married": load_json("G_triggers")["T1_married"]["T1_fires"],
                "T2_married": load_json("G_triggers")["T2_married"]["T2_fires"],
                "T5": load_json("F_t5")["T5_fires"], "T6": load_json("E_t6")["T6_fires"]}
    out["adopted_anywhere"] = G[G.adopt].assign(key=lambda d: d.data + ":" + d.variant + "@" + d.band).key.tolist()
    power = []
    for _, r in G[(G.data == "married M1") & (G.variant == "VM1")].iterrows():
        n0 = int(r.V0_rule_failures)
        power.append({"set": "married M1 (16,000 paths)", "band": r.band, "V0_rule_failures": n0,
                      "min_r_with_k0_to_pass_item2": need_r(n0)})
    for _, r in G[(G.data == "single 52 (broad)") & (G.variant == "VM1")].iterrows():
        n0 = int(r.V0_rule_failures)
        power.append({"set": "single 52 (104,000 paths)", "band": r.band, "V0_rule_failures": n0,
                      "min_r_with_k0_to_pass_item2": need_r(n0)})
    for _, r in G[(G.data == "S2") & (G.variant == "VS1")].iterrows():
        n0 = int(r.V0_rule_failures)
        power.append({"set": "S2 (16,000 paths)", "band": r.band, "V0_rule_failures": n0,
                      "min_r_with_k0_to_pass_item2": need_r(n0)})
    out["power"] = power
    save_json(out, "S_key_numbers")
    lines = ["## S. Key numbers", "", "Power of item 2 (tables/S_key_numbers.json, power):", ""]
    lines += [f"- {p['set']}, {p['band']}: {p['V0_rule_failures']} V0 rule failures; a variant must remove at least "
              f"{p['min_r_with_k0_to_pass_item2']} with none added" if p["min_r_with_k0_to_pass_item2"] else
              f"- {p['set']}, {p['band']}: {p['V0_rule_failures']} V0 rule failures; no variant can pass item 2"
              for p in power]
    lines += ["", f"Adopted anywhere: {out['adopted_anywhere'] or 'none'}", "", f"Triggers: {json.dumps(out['T'])}"]
    write_md("S", "\n".join(lines))


if __name__ == "__main__":
    main()
