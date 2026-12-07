"""A married 29-field benchmark record -> an Owl PlanDocument (schema owl-case-1) for a couple.

Mapping M1 (married/design.md section A). It reuses the single converter (convert.py, a verbatim
copy of broad/cases/convert.py): mapping, record_to_doc, snap_age, ss_factor, medicare_base_annual.
Every other input is the single converter's (rates, heirs' rate 30%, maxBequest, flat profile,
allocation from target_asset_mix, linear glide, XMAX_K 100). What changes for a couple:

- people: names ["Client", "Spouse"], sexes ["M", "F"] (stored only), born on 15 January of
  birth_year and spouse_birth_year (the single converter's convention; avoids Owl's born-on-the-1st
  rules);
- horizons: life_expectancy = [planning_year - birth_year, planning_year - spouse_birth_year], so
  both horizons end in planning_year: no death, MFJ every year, n_d = N_n (the record has no death);
- money: every account on p1, p2 holds zero (taxable, pre-tax, Roth, HSA = [x, 0]);
  spousal_surplus_deposit_fraction (eta) = 0, so every surplus deposit stays on p1;
  surviving_spouse_spending_percent (chi) = 100 (not used while n_d = N_n; set so a survivor arm
  changes one field); beneficiary fractions left at Owl's default [1, 1, 1, 1];
- Social Security, option B: s_owl = max(s, s*), s* = k / (1 + k) the smallest p2 share Owl pays
  with no automatic spousal top-up at these claim ages, k = 0.5 fsp2 f2 / (f1 (fsp2 + max(0, f2 - 1)));
  PIA1 = round((1 - s_owl) SS / 12 / f1), PIA2 = ceil(s_owl SS / 12 / f2); both claim at
  snap(ss_age), each in their own year (map/probe_ss.py);
- spending: netSpending = expenses + health - 2 B0 (Owl adds each person's Part B/D premium from
  their own 65th birthday), other_medical_expenses = max(0, health - 2 B0);
- maxRothConversion 100 ($k): Owl caps each person; under M1 only p1 holds pre-tax, so this is a
  household cap of $100k.

Arms (design C.4, F.4), each a separate case id and an explicit flag, recorded in the mapping:
  --death p1@85 | p2@85   life_expectancy of that person = 85 (death at the end of the year they
                          turn 85; the other person still ends in planning_year)
  --chi 100 | 60          surviving_spouse_spending_percent
  --token                 p2 gets a $1 pre-tax token (0.001 $k), so Owl writes RMD rows for the
                          survivor (Owl writes them only for a person with starting pre-tax)
  --xmax K                maxRothConversion in $k (xmax167: 167)
The single version of a record (<record>@single) goes through convert.record_to_doc with
filing_status single and no spouse (same money and need; one SS stream, one premium).

Refused (ConvertRefused), before any solve: every single refusal except "married" (a data gap,
still working, contributions, an inherited IRA, basis in pre-tax, a claim age outside 62-70, an asset
mix outside 2-7, an unknown state, a past planning year, negative money); plus, for couples, an
inconsistent record (married with no spouse_birth_year, or not married / single with one) and a
spouse_salary_share that is null or outside [0, 1]; and an arm death that falls outside the plan.

usage: convert_married.py <record_id e.g. IV-1_r3> [--death p1@85|p2@85] [--chi 100|60] [--token]
                          [--xmax K] [--single]       (prints the document body as JSON)
"""

from __future__ import annotations

import copy
import math
import sys

import convert
from analyst_agent.contracts import PlanDocument
from analyst_agent.engines.owl.case import OWL_SCHEMA
from convert import ConvertRefused

RECORD_YEAR = convert.RECORD_YEAR
NAMES = ["Client", "Spouse"]
SEXES = ["M", "F"]
XMAX_K = convert.XMAX_K
HEIRS_RATE = convert.HEIRS_RATE
TOKEN_K = 0.001  # $1 pre-tax token on p2 (S2 arms)
MAPPING_ID = "M1"
SS_OPTION = "B"


# ------------------------------------------------------------------------------ refusals


def check_record_married(rec: dict, plan_year: int = RECORD_YEAR) -> None:
    """Raise ConvertRefused with the reason when the married mapping cannot represent the record."""
    married = rec.get("filing_status") == "married"
    sby = rec.get("spouse_birth_year")
    if married and sby is None:
        raise ConvertRefused("inconsistent record: married with no spouse_birth_year")
    if not married:
        if sby is not None:
            raise ConvertRefused(f"inconsistent record: filing status {rec.get('filing_status')!r} "
                                 f"with a spouse_birth_year")
        raise ConvertRefused(f"not a married record (filing status {rec.get('filing_status')!r}): "
                             f"use convert.py")
    s = rec.get("spouse_salary_share")
    if s is None:
        raise ConvertRefused("spouse_salary_share is null: the Social Security split is undefined")
    if not (isinstance(s, (int, float)) and math.isfinite(float(s)) and 0.0 <= float(s) <= 1.0):
        raise ConvertRefused(f"spouse_salary_share {s!r} outside [0, 1]")
    probe = dict(rec)
    probe["filing_status"] = "single"
    probe["spouse_birth_year"] = None
    convert.check_record(probe, plan_year)  # every single refusal except "married"


# ------------------------------------------------------------------------------ Social Security


def ss_option_b(rec: dict) -> dict:
    """Option B PIAs and the numbers behind them (map/probe_ss.py, threshold_share)."""
    from owlplanner import socialsecurity as socsec

    b1, b2 = int(rec["birth_year"]), int(rec["spouse_birth_year"])
    age = convert.snap_age(rec["ss_age"])
    fra1, f1 = convert.ss_factor(b1, age)
    fra2, f2 = convert.ss_factor(b2, age)
    day = int(convert.BIRTH_MONTH_DAY.split("-")[1])
    fsp2 = float(socsec.getSpousalFactor(fra2, age, day == 1))
    s = float(rec["spouse_salary_share"] or 0.0)
    split_p2 = s if s > 0 else 0.0  # mcc/project.py 91-94: s = 0 gives p1 everything
    k = 0.5 * fsp2 * f2 / (f1 * (fsp2 + max(0.0, f2 - 1.0)))
    s_star = k / (1.0 + k)
    s_owl = max(split_p2, s_star)
    SS = float(rec["ss_income"])
    pia1 = int(round((1.0 - s_owl) * SS / 12.0 / f1))
    pia2 = int(math.ceil(s_owl * SS / 12.0 / f2))
    return {"ss_claim_age_raw": float(rec["ss_age"]), "ss_claim_age": age, "ss_fra": [fra1, fra2],
            "ss_factor": [f1, f2], "ss_spousal_factor_p2": fsp2, "spouse_salary_share": s,
            "ss_split_record": {"p1": 1.0 - split_p2, "p2": split_p2}, "ss_s_star": s_star, "ss_s_owl": s_owl,
            "ss_pia_monthly": [pia1, pia2],
            "ss_annual_owl_own": [12.0 * pia1 * f1, 12.0 * pia2 * f2],
            "ss_annual_record": SS,
            "ss_claim_year_record": [math.floor(b1 + float(rec["ss_age"])), math.floor(b2 + float(rec["ss_age"]))]}


# ------------------------------------------------------------------------------ mapping


def parse_death(death: str | None):
    """'p1@85' -> (0, 85); None -> None."""
    if death in (None, "", "none"):
        return None
    who, age = death.split("@")
    if who not in ("p1", "p2"):
        raise ValueError(f"--death {death!r}: person must be p1 or p2")
    return (0 if who == "p1" else 1), int(age)


def married_mapping(rec: dict, *, death: str | None = None, chi: float = 100.0, token: bool = False,
                    xmax_k: float = XMAX_K) -> dict:
    """The derived Owl inputs, with the numbers that justify them (stored in the manifest)."""
    b1, b2 = int(rec["birth_year"]), int(rec["spouse_birth_year"])
    py = int(rec["planning_year"])
    le = [py - b1, py - b2]
    d = parse_death(death)
    if d is not None:
        i, age = d
        if (b1, b2)[i] + age >= py:
            raise ConvertRefused(f"death {death}: {(b1, b2)[i] + age} is not before planning_year {py}")
        le[i] = age
    horizons = [(b1, b2)[i] + le[i] - RECORD_YEAR + 1 for i in range(2)]
    N = py - RECORD_YEAR + 1
    n_d = min(horizons)
    b0 = convert.medicare_base_annual()
    health = float(rec["health_expenses"])
    stock = 10 * (int(rec["target_asset_mix"]) + 1)
    m = {
        "mapping": MAPPING_ID,
        "ss_option": SS_OPTION,
        "arm_flags": {"death": death, "chi": float(chi), "token": bool(token), "xmax_k": float(xmax_k)},
        "names": list(NAMES),
        "sexes": list(SEXES),
        "date_of_birth": [f"{b1}-{convert.BIRTH_MONTH_DAY}", f"{b2}-{convert.BIRTH_MONTH_DAY}"],
        "life_expectancy": le,
        "age_in_record_year": [RECORD_YEAR - b1, RECORD_YEAR - b2],
        "plan_years": N,
        "horizons_expected": horizons,
        "n_d_expected": n_d,
        "survivor_years_expected": N - n_d,
        **ss_option_b(rec),
        "medicare_base_annual": b0,
        "net_spending": float(rec["expenses"]) + health - 2.0 * b0,
        "other_medical": max(0.0, health - 2.0 * b0),
        "health_below_two_medicare_base": health < 2.0 * b0,
        "pre_medicare_years": [max(0, b1 + 65 - RECORD_YEAR), max(0, b2 + 65 - RECORD_YEAR)],
        # (audit round 1) one B0 per person still under 65 in the record year (was: 2 B0 whenever the younger one
        # was, the older one's age not read)
        "pre_medicare_gap_year0": b0 * ((b1 + 65 > RECORD_YEAR) + (b2 + 65 > RECORD_YEAR)),
        "stock_pct": stock,
        "accounts_on": "p1",
        "pretax_token_p2_k": TOKEN_K if token else 0.0,
        "spousal_surplus_deposit_fraction": 0.0,
        "surviving_spouse_spending_percent": float(chi),
        "filing_status_owl": "married filing jointly" if n_d >= N else
        f"married filing jointly for plan years 0-{n_d - 1}, single from {RECORD_YEAR + n_d}",
        "max_roth_conversion_k": float(xmax_k),
        "heirs_rate_pct": HEIRS_RATE,
    }
    return m


def record_to_doc_married(rec: dict, case_id: str, *, death: str | None = None, chi: float = 100.0,
                          token: bool = False, xmax_k: float = XMAX_K,
                          plan_year: int = RECORD_YEAR) -> tuple[PlanDocument, dict]:
    """(PlanDocument, mapping) for one married record under M1 (and an arm's flags). Raises ConvertRefused."""
    check_record_married(rec, plan_year)
    m = married_mapping(rec, death=death, chi=chi, token=token, xmax_k=xmax_k)
    k = 1000.0
    stock = m["stock_pct"]
    alloc = [stock, 100 - stock, 0, 0]
    case = {
        "case_name": f"{case_id} (benchmark record, married, mapping {MAPPING_ID})",
        "description": "Converted from a 29-field benchmark record by replay_scope/married/cases/convert_married.py",
        "basic_info": {
            "names": list(NAMES),
            "sexes": list(SEXES),
            "date_of_birth": list(m["date_of_birth"]),
            "life_expectancy": list(m["life_expectancy"]),
            "state": rec["state"],
        },
        "savings_assets": {
            "taxable_savings_balances": [round(float(rec["balance_taxable"]) / k, 6), 0.0],
            "tax_deferred_savings_balances": [round(float(rec["balance_pre"]) / k, 6), TOKEN_K if token else 0.0],
            "tax_free_savings_balances": [round(float(rec["balance_roth"]) / k, 6), 0.0],
            "hsa_savings_balances": [round(float(rec["balance_hsa"]) / k, 6), 0.0],
            "spousal_surplus_deposit_fraction": 0.0,
        },
        "fixed_income": {
            "social_security_pia_amounts": list(m["ss_pia_monthly"]),
            "social_security_ages": [m["ss_claim_age"], m["ss_claim_age"]],
        },
        "rates_selection": {"heirs_rate_on_tax_deferred_estate": HEIRS_RATE},
        "asset_allocation": {
            "interpolation_method": "linear",
            "type": "individual",
            "generic": [[alloc, list(alloc)], [list(alloc), list(alloc)]],
        },
        "optimization_parameters": {
            "spending_profile": "flat",
            "objective": "maxBequest",
            "surviving_spouse_spending_percent": float(chi),
            "other_medical_expenses": round(m["other_medical"] / k, 6),
        },
        "solver_options": {"netSpending": round(m["net_spending"] / k, 6), "maxRothConversion": float(xmax_k)},
    }
    if not math.isfinite(case["solver_options"]["netSpending"]) or case["solver_options"]["netSpending"] <= 0:
        raise ConvertRefused("spending need is not positive")
    return PlanDocument(plan_id=case_id, schema_version=OWL_SCHEMA, body={"case": case}), m


def single_version(rec: dict) -> dict:
    """The record as a single household (F.4): filing status single, no spouse; same money and need."""
    r = copy.deepcopy(rec)
    r["filing_status"] = "single"
    r["spouse_birth_year"] = None
    return r


def record_to_doc_single_version(rec: dict, case_id: str, *, plan_year: int = RECORD_YEAR):
    """(PlanDocument, mapping) of the single version, through the single converter unchanged."""
    if rec.get("filing_status") != "married":
        raise ConvertRefused("single version: the source record is not married")
    doc, m = convert.record_to_doc(single_version(rec), case_id, xmax_k=XMAX_K, plan_year=plan_year)
    m = {**m, "mapping": "single", "source_filing_status": "married",
         "note": "the married record through convert.py with filing_status single and no spouse"}
    return doc, m


def main(argv):
    import json

    import catalog_married as cm

    args = [a for a in argv if not a.startswith("--")]
    rid = args[0]
    rec = cm.record_by_id(rid)
    if "--single" in argv:
        doc, m = record_to_doc_single_version(rec, f"{rid}@single")
    else:
        kw = {}
        if "--death" in argv:
            kw["death"] = argv[argv.index("--death") + 1]
        if "--chi" in argv:
            kw["chi"] = float(argv[argv.index("--chi") + 1])
        if "--xmax" in argv:
            kw["xmax_k"] = float(argv[argv.index("--xmax") + 1])
        kw["token"] = "--token" in argv
        doc, m = record_to_doc_married(rec, rid, **kw)
    print(json.dumps({"document_body": doc.body, "mapping": m}, indent=1, default=float))


if __name__ == "__main__":
    main(sys.argv[1:])
