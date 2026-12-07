"""Throwaway, read-only: draw the 8 records of each married spec with the single run's rule and
summarize them. No Owl solve. Writes married_draws.json next to this file.

Draw rule (identical to replay_scope/broad/cases/catalog.py draw_records):
    benchmark.mccheck_lite.sampler.sample(yaml params, 8, zlib.crc32(spec.encode()))
Run: PYTHONDONTWRITEBYTECODE=1 <venv python> -B draw_married.py
"""

from __future__ import annotations

import json
import math
import os
import sys
import zlib

SCR = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
INTEGRATE = f"{SCR}/integrate"
BROAD_CASES = f"{SCR}/replay_scope/broad/cases"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
for p in (INTEGRATE, BROAD_CASES):
    if p not in sys.path:
        sys.path.insert(0, p)

import numpy as np  # noqa: E402
import yaml  # noqa: E402

from benchmark.mccheck_lite import rules as R  # noqa: E402
from benchmark.mccheck_lite.sampler import Screen, sample  # noqa: E402

SPECS = ("BR-7", "BU-4", "IV-1", "IV-2", "IV-3", "IV-5", "IV-7", "SR-1", "SR-2", "SR-3", "SR-5", "SR-7")
SINGLE_SPECS = ("BU-1", "BU-2", "BU-3", "BU-5", "IV-4", "SR-4")
DRAWS = 8
Y0 = 2026


def params(spec):
    with open(f"{INTEGRATE}/benchmark/ranges/specs/{spec}_record_params.yaml") as f:
        return yaml.safe_load(f)


def jsonable(v):
    if isinstance(v, np.generic):
        return v.item()
    return v


def owl_state(state):
    from owlplanner import tax_state as ts

    e = ts.get_state_entry(state, 1)  # 1 = married filing jointly
    rates = e.get("rates") or e.get("brackets") or []
    has_tax = bool(e.get("standard_deduction", 0)) or any(
        (r[1] if isinstance(r, (list, tuple)) else r) for r in (rates if isinstance(rates, list) else []))
    return {
        "owl_tax_social_security": bool(e["tax_social_security"]),
        "owl_retirement_income_exemption": e["retirement_income_exemption"],  # -1 = unlimited
        "owl_exemption_age": e.get("exemption_age", 0),
        "owl_pension_exemption": e.get("pension_exemption", 0),
        "owl_roth_conversion": e.get("roth_conversion"),
        "owl_per_filer_items": sorted(k for k in e if k in ("personal_exemption", "senior_exemption",
                                                            "personal_credit", "senior_credit")),
        "mccheck_flat_rate": R.STATE_RATE.get(state, 0.05),
        "income_tax": R.STATE_RATE.get(state, 0.05) > 0,
    }


def other_refusals(rec):
    """Every convert.check_record refusal except 'married': run it on a copy that looks single."""
    import convert

    probe = dict(rec)
    probe["filing_status"] = "single"
    probe["spouse_birth_year"] = None
    try:
        convert.check_record(probe)
        return []
    except convert.ConvertRefused as err:
        return [str(err)]


def summarize(spec, i, values, hvals):
    s = Screen(values, hvals, set())
    f = values.get
    b1, b2 = int(f("birth_year")), f("spouse_birth_year")
    married = f("filing_status") == "married"
    share = float(f("spouse_salary_share") or 0.0)
    ss = float(f("ss_income"))
    ss_age = float(f("ss_age"))
    # mccheck_lite/project.py lines 91-95: split and per-person claim years
    split = {"p1": 1 - share if married and share > 0 else 1.0, "p2": share if married and share > 0 else 0.0}
    cy1 = math.floor(b1 + ss_age)
    cy2 = math.floor(b2 + ss_age) if b2 is not None else None
    rmd1 = b1 + R.rmd_start_age(b1)
    rmd2 = (b2 + R.rmd_start_age(b2)) if b2 is not None else None
    pre, tax, roth, hsa = (float(f(k)) for k in ("balance_pre", "balance_taxable", "balance_roth", "balance_hsa"))
    total = pre + tax + roth + hsa
    need = float(f("expenses")) + float(f("health_expenses"))
    py = int(f("planning_year"))
    out = {
        "id": f"{spec}_r{i}",
        "spec": spec,
        "draw_index": i,
        "record": {k: jsonable(v) for k, v in values.items()},
        "helpers": {k: jsonable(v) for k, v in hvals.items()},
        "derived": {
            "p1_age_2026": Y0 - b1,
            "p2_age_2026": None if b2 is None else Y0 - b2,
            "spouse_gap": None if b2 is None else b2 - b1,
            "plan_years": py - Y0 + 1,
            "p1_age_last_year": py - b1,
            "p2_age_last_year": None if b2 is None else py - b2,
            "ss_age": ss_age,
            "ss_claim_year_p1": cy1,
            "ss_claim_year_p2": cy2,
            "years_to_claim_p1": cy1 - Y0,
            "years_to_claim_p2": None if cy2 is None else cy2 - Y0,
            "years_p1_claimed_p2_not": None if cy2 is None else max(0, cy2 - max(cy1, Y0)),
            "ss_split": split,
            "ss_p1": ss * split["p1"],
            "ss_p2": ss * split["p2"],
            "rmd_start_year_p1": rmd1,
            "years_to_rmd_p1": rmd1 - Y0,
            "rmd_start_year_p2_if_it_held_pretax": rmd2,
            "medicare_year_p1": b1 + 65,
            "medicare_year_p2": None if b2 is None else b2 + 65,
            "pre65_years_p1": max(0, b1 + 65 - Y0),
            "pre65_years_p2": None if b2 is None else max(0, b2 + 65 - Y0),
            "wealth_total": total,
            "pretax_share_of_wealth": pre / total,
            "pretax_share_constraint_def": pre / (pre + tax + roth),
            "roth_share_of_wealth": roth / total,
            "taxable_share_of_wealth": tax / total,
            "need": need,
            "need_over_ss": need / ss,
            "need_minus_ss": need - ss,
            "ss_over_need": ss / need,
            "stock_share": (int(f("target_asset_mix")) + 1) / 10,
            "funded_ratio": s.funded_ratio(),
            "withdrawal_rate": s.withdrawal_rate(),
            "valley_years": s.valley_years(),
            "runway_years": s.runway_years(),
            "est_taxable_income_2026": s.est_taxable_income(2026),
            "est_magi_2026": s.est_magi(2026),
            "marginal_bracket_2026": s.marginal_bracket(2026),
            "taxable_exhausted_year": s.taxable_exhausted_year(),
            "pretax_exhausted_year": s.pretax_exhausted_year(),
            "implied_household_pia": s.implied_household_pia(),
            "rmd_year_magi": s.rmd_year_magi(),
            "bridge_cost": s.bridge_cost(),
            "first_retired_year": s.first_retired_year(),
            "state": f("state"),
            **owl_state(f("state")),
            "other_converter_refusals": other_refusals(values),
        },
    }
    return out


def single_calibration():
    """Funded ratio of the 48 single records next to what Owl did with them (manifest.json)."""
    with open(f"{BROAD_CASES}/manifest.json") as fh:
        m = json.load(fh)
    rows = []
    for c in m["cases"]:
        if c["source_kind"] != "record":
            continue
        rec = c["record"]
        s = Screen(dict(rec), {}, set())
        probe = (c.get("owl") or {}).get("max_spending_probe") or {}
        rows.append({"id": c["id"], "status": c["status"], "funded_ratio": s.funded_ratio(),
                     "owl_share_of_need": probe.get("share_of_need")})
    return rows


def main():
    out = {"rule": "benchmark.mccheck_lite.sampler.sample(params, 8, zlib.crc32(spec.encode())) "
                   "(replay_scope/broad/cases/catalog.py draw_records)",
           "record_year": Y0, "specs": {}, "records": []}
    for spec in SPECS:
        recs, attempts, failures = sample(params(spec), DRAWS, zlib.crc32(spec.encode()))
        out["specs"][spec] = {"seed": zlib.crc32(spec.encode()), "drawn": len(recs), "attempts": attempts,
                              "constraint_failures": failures}
        for i, (values, hvals) in enumerate(recs):
            out["records"].append(summarize(spec, i, dict(values), dict(hvals)))
    out["single_calibration"] = single_calibration()
    with open(os.path.join(HERE, "married_draws.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=jsonable)
    print(len(out["records"]), "records")


if __name__ == "__main__":
    main()
