"""Read-only probe: Owl's two-person Social Security against the married record's household SS.

Draws the first 8 records of each married spec (catalog.py's seed rule), then for each record
computes, with owlplanner.socialsecurity.compute_social_security_benefits (a pure function,
no solve):
  A  own PIAs: PIA_i = round(record_i / 12 / f_i), record_1 = (1-s) SS, record_2 = s SS
     (s = spouse_salary_share; s = 0 gives p1 everything, so PIA_2 = 0)
  B  forced split: s_owl = max(s, s*) where s* is the smallest p2 share Owl pays without a spousal
     top-up at these claim ages, PIA_i from s_owl; household total matches once both claimed
both with equal horizons (both end in planning_year: no death in the plan), birth 15 January.
Record stream: year y pays (1-s) SS to p1 from floor(b1 + ss_age), s SS to p2 from floor(b2 + ss_age)
(mccheck_lite/project.py lines 91-95, 157-168), in today's dollars.
Writes probe_ss.json next to this file. Run with PYTHONDONTWRITEBYTECODE=1.
"""
import json
import math
import os
import sys
import zlib

SCR = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
sys.path.insert(0, f"{SCR}/integrate")
import numpy as np  # noqa: E402
import yaml  # noqa: E402
from owlplanner import socialsecurity as socsec  # noqa: E402

from benchmark.mccheck_lite.sampler import sample  # noqa: E402

SPECS = ("BR-7", "BU-4", "IV-1", "IV-2", "IV-3", "IV-5", "IV-7", "SR-1", "SR-2", "SR-3", "SR-5", "SR-7")
Y0 = 2026
MOB, TOB = 1, 15


def draw(spec, n=8):
    with open(f"{SCR}/integrate/benchmark/ranges/specs/{spec}_record_params.yaml") as f:
        params = yaml.safe_load(f)
    recs, _, _ = sample(params, n, zlib.crc32(spec.encode()))
    return [dict(v) for v, _ in recs]


def snap(a):
    return round(float(a) * 12) / 12


def factor(by, age):
    fra = float(socsec.getFRAs([by], [MOB], [TOB])[0])
    return fra, float(socsec.getSelfFactor(fra, age, False))


def owl_stream(pias, ages, yobs, N):
    horizons = np.array([N, N])
    z, _ = socsec.compute_social_security_benefits(
        np.array(pias), np.array(ages, float), np.array(yobs), np.array([MOB, MOB]), np.array([TOB, TOB]),
        horizons, 2, N, thisyear=Y0)
    return z  # (2, N) today's $ a year


def single_stream(pia, age, yob, N):
    z, _ = socsec.compute_social_security_benefits(
        np.array([pia]), np.array([age], float), np.array([yob]), np.array([MOB]), np.array([TOB]),
        np.array([N]), 1, N, thisyear=Y0)
    return z[0]


def threshold_share(f1, f2, fsp2):
    """Smallest p2 share with no spousal top-up paid (equal-PIA-scale reasoning, see notes)."""
    # p2 total = PIA2 f2 + max(0, (0.5 PIA1 - PIA2) fsp2 - PIA2 max(0, f2 - 1)); top-up 0 iff
    # PIA2 * (fsp2 + max(0, f2-1)) >= 0.5 PIA1 fsp2. With PIA_i = r_i / f_i:
    # s/(1-s) >= 0.5 fsp2 f2 / (f1 (fsp2 + max(0, f2 - 1)))
    k = 0.5 * fsp2 * f2 / (f1 * (fsp2 + max(0.0, f2 - 1.0)))
    return k / (1 + k)


def main():
    rows = []
    for spec in SPECS:
        for r, rec in enumerate(draw(spec)):
            b1, b2 = int(rec["birth_year"]), int(rec["spouse_birth_year"])
            end = int(rec["planning_year"])
            N = end - Y0 + 1
            s = float(rec["spouse_salary_share"] or 0.0)
            SS = float(rec["ss_income"])
            age = snap(rec["ss_age"])
            fra1, f1 = factor(b1, age)
            fra2, f2 = factor(b2, age)
            fsp2 = float(socsec.getSpousalFactor(fra2, age, False))
            split = {"p1": 1 - s if s > 0 else 1.0, "p2": s if s > 0 else 0.0}
            years = np.arange(Y0, end + 1)
            rec_n = (np.where(years >= math.floor(b1 + rec["ss_age"]), split["p1"] * SS, 0.0)
                     + np.where(years >= math.floor(b2 + rec["ss_age"]), split["p2"] * SS, 0.0))
            out = {"case": f"{spec}_r{r}", "s": round(s, 4), "ss_income": round(SS, 2), "ss_age": round(age, 4),
                   "b1": b1, "gap": b2 - b1, "f1": round(f1, 4), "f2": round(f2, 4), "fsp2": round(fsp2, 4),
                   "N": N, "record_total": round(float(rec_n.sum()), 2)}
            pA = [int(round(split["p1"] * SS / 12 / f1)), int(round(split["p2"] * SS / 12 / f2))]
            zA = owl_stream(pA, [age, age], [b1, b2], N)
            sstar = threshold_share(f1, f2, fsp2)
            s_b = max(split["p2"], sstar)
            pB = [int(round((1 - s_b) * SS / 12 / f1)), int(math.ceil(s_b * SS / 12 / f2))]
            zB = owl_stream(pB, [age, age], [b1, b2], N)
            # Owl's first full payment year per person (paid from the month after the snapped claim age)
            full = [b + int(age + 1 / 12) + (1 if (age + 1 / 12) % 1.0 > 1e-9 else 0) for b in (b1, b2)]
            both = years >= max(full)
            # T: timing only (each person's own stream, exact record split, no spousal top-up):
            # what the single-person mapping already accepts
            zT = np.vstack([single_stream(pA[i], age, (b1, b2)[i], N) for i in range(2)])
            dT = zT.sum(axis=0) - rec_n
            out["T"] = {"lifetime_diff": round(float(dT.sum()), 2),
                        "lifetime_diff_pct_of_record": round(100 * float(dT.sum()) / max(1.0, float(rec_n.sum())), 3)}
            for tag, p, z in (("A", pA, zA), ("B", pB, zB)):
                tot = z.sum(axis=0)
                d = tot - rec_n
                dm = tot - zT.sum(axis=0)
                out[tag] = {
                    "married_part_lifetime": round(float(dm.sum()), 2),
                    "married_part_pct_of_record": round(100 * float(dm.sum()) / max(1.0, float(rec_n.sum())), 3),
                    "married_part_max_year": round(float(np.max(np.abs(dm))), 2),
                    "married_part_years_over_100": int(np.sum(np.abs(dm) > 100)),
                    "pias": p,
                    "spousal_topup_p2_annual_both_claimed": round(float(z[1][both][0] - 12 * p[1] * f2), 2)
                    if both.any() else None,
                    "diff_per_year_both_claimed_full": round(float(d[both][0]), 2) if both.any() else None,
                    "diff_pct_of_ss_both_claimed": round(100 * float(d[both][0]) / SS, 3) if both.any() else None,
                    "lifetime_diff": round(float(d.sum()), 2),
                    "lifetime_diff_pct_of_record": round(100 * float(d.sum()) / max(1.0, float(rec_n.sum())), 3),
                    "max_abs_year_diff": round(float(np.max(np.abs(d))), 2),
                    "years_abs_diff_over_100": int(np.sum(np.abs(d) > 100)),
                }
            out["s_star"] = round(sstar, 4)
            rows.append(out)
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "probe_ss.json"), "w") as f:
        json.dump(rows, f, indent=1)
    # summary
    t = np.array([r["T"]["lifetime_diff_pct_of_record"] for r in rows])
    print("T timing-only lifetime %% of record: min %.2f med %.2f max %.2f" % (t.min(), np.median(t), t.max()))
    for tag in ("A", "B"):
        m = np.array([r[tag]["married_part_pct_of_record"] for r in rows])
        print(tag, "married part lifetime %% of record: min %.2f med %.2f max %.2f" % (m.min(), np.median(m), m.max()),
              "years>$100: max", max(r[tag]["married_part_years_over_100"] for r in rows))
        d = np.array([r[tag]["diff_pct_of_ss_both_claimed"] for r in rows if r[tag]["diff_pct_of_ss_both_claimed"] is not None])
        lt = np.array([r[tag]["lifetime_diff_pct_of_record"] for r in rows])
        print(tag, "both-claimed diff %% of SS: min %.2f med %.2f max %.2f; >1%%: %d of %d" % (
            d.min(), np.median(d), d.max(), int(np.sum(np.abs(d) > 1)), len(d)),
            "| lifetime %% of record: min %.2f med %.2f max %.2f" % (lt.min(), np.median(lt), lt.max()))
    s = np.array([r["s"] for r in rows])
    print("records", len(rows), "share<s*:", int(sum(r["s"] < r["s_star"] for r in rows)), "share==0:", int(np.sum(s == 0)))


if __name__ == "__main__":
    main()
