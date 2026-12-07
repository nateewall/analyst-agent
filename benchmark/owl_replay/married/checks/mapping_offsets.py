"""(audit round 1, issues 1 and 8) The mapping's offsets per pilot record, to read with the survivor arms and with
T6 (married against single, paired). Reported, not gated; the plan mapping is unchanged (owner: M1 and option B
accepted, the doubled pre-65 Medicare gap accepted and reported).

From the cached setups (optimized plans; Social Security and Medicare months do not depend on the plan), in
today's dollars (Owl's nominal arrays divided by gamma_n), per record:
1. Survivor Social Security (issue 1): Owl's survivor benefit at n_d under S2 (p2 survives) and S1 (p1
   survives) against max(1 - s, s) x the record's household SS, the survivor benefit the record's split implies.
   Option B sets Owl's split at s_owl = max(s, s*), so where s < s* the survivor gets (1 - s_owl) SS.
2. T6 offsets, single version minus married M1 (issue 8):
   - pre-65 offset: the married need is netSpending = expenses + health - 2 B0 and the single version's
     expenses + health - B0; Owl adds each person's Medicare premium from their 65th birthday, so in a year
     where p2 is on Medicare for a fraction f2 of the year the single version funds B0 (1 - f2) more (base
     premium, before Owl's medical price growth and IRMAA);
   - planned outflow offset: from Owl's own plans, (spending + Medicare premiums) single minus married, which
     adds IRMAA (single thresholds are lower) and the medical price growth of p2's premium to the pre-65 offset;
   - Social Security offset: single minus married household SS each year; in option-B gap years (one spouse
     paid, the other not yet) the single version gets the full SS and the married household (1 - s_owl) SS;
   - married SS minus the record's stream (record split (1 - s, s), each spouse from their own claim year).
Output: checks/out/mapping_offsets.json and mapping_offsets.csv
"""

import csv
import os
import sys

import mcommon as mc
import numpy as np

import e2_converter as e2

RECORDS = [f"IV-1_r{k}" for k in range(8)]


def survivor(cid, e):
    a = mc.rs(cid).plan_arrays["optimized"]
    m = e["mapping"]
    nd, i_s, N = int(a["n_d"]), int(a["i_s"]), int(a["N_n"])
    s, SS = float(m["spouse_salary_share"]), float(m["ss_annual_record"])
    rec = max(1.0 - s, s) * SS
    z = float(a["zeta_in"][i_s, nd])
    return {"survivor": "p2" if i_s == 1 else "p1", "n_d": nd, "survivor_years": N - nd,
            "owl_survivor_ss_today": mc.r2(z), "record_max_share_ss_today": mc.r2(rec),
            "owl_minus_record_today": mc.r2(z - rec), "owl_minus_record_pct": mc.r2(100 * (z / rec - 1), 2),
            "owl_minus_record_over_survivor_years_today": mc.r2((z - rec) * (N - nd))}


def offsets(rid, es):
    em, es_ = es[rid], es[f"{rid}@single"]
    m = em["mapping"]
    am = mc.rs(rid).plan_arrays["optimized"]
    asg = mc.rs(f"{rid}@single").plan_arrays["optimized"]
    N = int(am["N_n"])
    assert int(asg["N_n"]) == N
    gam = am["gamma_n"][:N]
    years = am["year_n"][:N]
    B0 = float(m["medicare_base_annual"])
    tm, ts = mc.rs(rid).target, mc.rs(f"{rid}@single").target
    months = am["medicare_months_in"][:, :N]
    f2 = months[1] / 12.0
    pre65 = B0 * (1.0 - f2)
    pre65_years = [int(n) for n in np.flatnonzero(pre65 > 0.005)]
    # Owl's planned outflow: spending g_n = g0 gamma_n xi_n, plus Medicare premiums M_n (IRMAA at plan MAGI)
    out_m = tm * am["xi_n"][:N] + am["M_n"][:N] / gam
    out_s = ts * asg["xi_n"][:N] + asg["M_n"][:N] / gam
    outflow = out_s - out_m
    zm = am["zeta_in"][:, :N]
    zs = asg["zeta_in"][0, :N]
    ss_diff = zs - zm.sum(0)
    paid = zm > 0.5
    gap = paid[0] ^ paid[1]
    gap_years = [int(n) for n in np.flatnonzero(gap)]
    rec_stream = e2.record_stream(em["record"], years)
    m_minus_rec = zm.sum(0) - rec_stream
    SS = float(m["ss_annual_record"])
    row = {
        "record": rid, "s_record": mc.r2(m["spouse_salary_share"], 4), "s_owl": mc.r2(m["ss_s_owl"], 4),
        "s_star": mc.r2(m["ss_s_star"], 4), "ss_record_today": mc.r2(SS), "birth_years":
            [int(em["record"]["birth_year"]), int(em["record"]["spouse_birth_year"])],
        "B0_today": mc.r2(B0), "netSpending_married": mc.r2(tm), "netSpending_single": mc.r2(ts),
        "netSpending_single_minus_married": mc.r2(ts - tm),
        "pre65": {"years": pre65_years, "n_years": len(pre65_years),
                  "offset_by_year_today": {int(n): mc.r2(pre65[n]) for n in pre65_years},
                  "offset_total_today": mc.r2(pre65.sum()),
                  "offset_year0_pct_of_married_need": mc.r2(100 * pre65[0] / tm, 3)},
        "planned_outflow_single_minus_married": {
            "total_today": mc.r2(outflow.sum()),
            "first_years_today": [mc.r2(v) for v in outflow[:10]],
            "beyond_pre65_offset_total_today": mc.r2(outflow.sum() - pre65.sum()),
            "note": "Owl's spending plus Medicare premiums at each plan's own MAGI; beyond the pre-65 offset: "
                    "IRMAA (single thresholds) and the medical price growth of p2's premium"},
        "ss": {"gap_years": gap_years, "n_gap_years": len(gap_years),
               "single_minus_married_in_gap_years_today": mc.r2(ss_diff[gap].sum()),
               "single_minus_married_other_years_today": mc.r2(ss_diff[~gap].sum()),
               "single_minus_married_lifetime_today": mc.r2(ss_diff.sum()),
               "largest_gap_year_today": mc.r2(ss_diff[gap].max()) if gap.any() else 0.0,
               "married_minus_record_in_gap_years_today": mc.r2(m_minus_rec[gap].sum()),
               "married_minus_record_lifetime_today": mc.r2(m_minus_rec.sum()),
               "married_minus_record_lifetime_pct": mc.r2(100 * m_minus_rec.sum() / rec_stream.sum(), 3)},
        "single_position_minus_married_total_today": mc.r2(ss_diff.sum() - outflow.sum()),
    }
    return row


def main():
    es = mc.entries()
    rows = []
    for rid in RECORDS:
        row = offsets(rid, es)
        row["survivor"] = {arm: survivor(f"{rid}@{arm}", es[f"{rid}@{arm}"]) for arm in ("S2", "S1")}
        rows.append(row)
    no_gap = [r["record"] for r in rows if r["ss"]["n_gap_years"] == 0]
    s_ge = [r["record"] for r in rows if r["s_record"] >= r["s_star"]]
    summ = {
        "records_without_gap_years": no_gap,
        "records_with_s_at_or_above_s_star": s_ge,
        "pre65_years_range": [min(r["pre65"]["n_years"] for r in rows), max(r["pre65"]["n_years"] for r in rows)],
        "pre65_offset_total_today_range": [min(r["pre65"]["offset_total_today"] for r in rows),
                                           max(r["pre65"]["offset_total_today"] for r in rows)],
        "ss_gap_single_minus_married_today_range": [min(r["ss"]["single_minus_married_in_gap_years_today"] for r in rows),
                                                    max(r["ss"]["single_minus_married_in_gap_years_today"] for r in rows)],
        "survivor_S2_owl_minus_record_pct": {r["record"]: r["survivor"]["S2"]["owl_minus_record_pct"] for r in rows},
        "survivor_S1_owl_minus_record_pct": {r["record"]: r["survivor"]["S1"]["owl_minus_record_pct"] for r in rows},
        "survivor_years": {r["record"]: {"S2": r["survivor"]["S2"]["survivor_years"],
                                         "S1": r["survivor"]["S1"]["survivor_years"]} for r in rows},
        "reading": "T6 and the survivor arms carry these mapping offsets. Replay-against-truth classes on the same "
                   "plan are unaffected. Survivor-level results (S2, S2-60, S1) are cleanest on the records with "
                   "s >= s*; T6 can also be read on the records without gap years, where only the pre-65 and "
                   "IRMAA offsets remain.",
    }
    out = {"check": "mapping_offsets", "date_pin": mc.DATE_PIN, "units": "today's dollars (nominal / gamma_n)",
           "summary": summ, "rows": rows}
    path = mc.jdump(out, "mapping_offsets.json")
    cols = ["record", "s_record", "s_owl", "s_star", "ss_record_today", "n_gap_years",
            "ss_single_minus_married_gap_today", "ss_married_minus_record_lifetime_pct", "pre65_years",
            "pre65_offset_total_today", "planned_outflow_single_minus_married_today",
            "single_position_minus_married_total_today", "S2_survivor_years", "S2_owl_minus_record_pct",
            "S1_survivor_years", "S1_owl_minus_record_pct"]
    with open(os.path.join(mc.OUT, "mapping_offsets.csv"), "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(cols)
        for r in rows:
            wr.writerow([r["record"], r["s_record"], r["s_owl"], r["s_star"], r["ss_record_today"],
                         r["ss"]["n_gap_years"], r["ss"]["single_minus_married_in_gap_years_today"],
                         r["ss"]["married_minus_record_lifetime_pct"], r["pre65"]["n_years"],
                         r["pre65"]["offset_total_today"], r["planned_outflow_single_minus_married"]["total_today"],
                         r["single_position_minus_married_total_today"], r["survivor"]["S2"]["survivor_years"],
                         r["survivor"]["S2"]["owl_minus_record_pct"], r["survivor"]["S1"]["survivor_years"],
                         r["survivor"]["S1"]["owl_minus_record_pct"]])
    print(summ, "->", path)


if __name__ == "__main__":
    sys.exit(main())
