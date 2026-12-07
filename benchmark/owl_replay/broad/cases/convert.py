"""A 29-field benchmark record -> an Owl PlanDocument (schema owl-case-1) for one retiree.

The record is described in benchmark/skills/retirement-scenario-synth/SKILL.md ("The record"):
money in 2026 dollars as of 2026-01, one household, shares as decimals. Owl's case format is
owlplanner/config/schema.py, built through the adapter (analyst_agent/engines/owl/case.py).

Mapping (every choice is listed in convert_report.md with the Owl source it rests on):

- person: one person named "Client", sex "F" (Owl's default for one person; the record has no
  sex and Owl only stores it). Born on 15 January of `birth_year`: the record gives a year only;
  a January birthday keeps Owl's ages equal to the record's age(y) = y - birth_year, and the
  15th avoids Owl's born-on-the-1st/2nd Social Security rules.
- horizon: life_expectancy = planning_year - birth_year (Owl runs to birth year + expectancy,
  inclusive, so the last plan year is planning_year).
- state: as given (Owl knows all 50 states and DC).
- filing status: Owl files a one-person plan as single. A widowed record files as single
  (SKILL.md: "Widowed files as single").
- balances: balance_pre -> tax_deferred, balance_roth -> tax_free, balance_taxable -> taxable,
  balance_hsa -> hsa_savings_balances, all in $k, as of 1 January (the adapter's start date).
  Taxable cost basis is left to Owl's legacy approximation: setting taxable_cost_basis switches
  Owl to its gain-fraction model, which the replay refuses (replay_base.params_from_plan).
- asset mix: stock share (target_asset_mix + 1) / 10 in every account (SKILL.md), the rest in
  Owl's Baa corporate bond class, constant over the plan (linear glide from x to x).
- Social Security: ss_income is the yearly benefit at ss_age in 2026 dollars. Owl takes a
  monthly PIA in today's dollars (an integer: Owl casts it to int32) and a claiming age snapped
  to whole months, and pays PIA x getSelfFactor(FRA, age) x 12 a year from the month after the
  claim. So PIA = round(ss_income / 12 / factor), with Owl's own FRA and factor for this birth
  date. A claim before 2026 is already in payment in year 0.
- spending: Owl's netSpending is spending after tax AND after Medicare premiums (Owl's cash-flow
  row puts the Part B/D premiums M_n on the outflow side next to g_n; plan.py
  _add_net_cash_flow). The record's expenses exclude health, and health_expenses is the whole
  health bill, premiums included. So
      netSpending = expenses + health_expenses - B0,
  with B0 = Owl's own base (no-IRMAA) Medicare premium for a full year at today's prices:
  Part B $202.90 x 12 plus Owl's base Part D (0 unless medicarePartDBasePremium is set, which the
  replay refuses). Before 65 Owl charges no Medicare premium, so in those years this need is B0
  below the record's (a known gap; the replay refuses both ACA premiums and big-ticket items,
  the two ways to add it back).
- other_medical_expenses = health_expenses - B0 ($k): the non-Medicare qualified medical
  spending. In Owl it only caps HSA withdrawals (cap = M_n + other_medical_n; plan.py
  _add_hsa_medical_cap, setMedicalExpenses); it adds nothing to spending, so it double counts
  nothing.
- objective maxBequest with that netSpending, spending profile flat (the record's spending is
  flat in real terms). maxRothConversion 100 ($k/yr), heirs' rate 30%: the record has neither;
  both are the values of the demo fixture (analyst_agent/fixtures.py job_loss_at_58_owl).
- no wages, no contributions, no timeseries: every in-scope record has retired.

Refused (ConvertRefused, with the reason): married or with a spouse, a data gap (a null field
other than the nullable ones), still working in the plan year, any contribution, an inherited
IRA, after-tax basis inside the pre-tax account, a claiming age outside 62 to 70, an asset mix
outside 2 to 7, a state Owl does not know, a planning year already past.
"""

from __future__ import annotations

import math

from analyst_agent.contracts import PlanDocument
from analyst_agent.engines.owl.case import OWL_SCHEMA

RECORD_YEAR = 2026  # the records are written "as of 2026-01"
BIRTH_MONTH_DAY = "01-15"
NAME = "Client"
XMAX_K = 100.0  # maxRothConversion, $k a year (demo fixture value)
HEIRS_RATE = 30.0  # heirs' rate on tax-deferred estate, % (demo fixture value; Owl default)
NULLABLE = {"spouse_birth_year", "original_owner_birth_year", "original_owner_deceased_year"}
CONTRIBUTION_FIELDS = ("contribution_pre", "contribution_roth", "contribution_hsa",
                       "contributions_taxable", "match_percent", "profit_share_percent")


class ConvertRefused(ValueError):
    """The single-person replay cannot represent this record."""


def medicare_base_annual() -> float:
    """Owl's base Medicare premium for one person, one full year, today's dollars, no IRMAA:
    Part B tier 0 plus Part D tier 0 (Part D's base premium is 0 unless the solver option
    medicarePartDBasePremium is set). owlplanner/tax_federal.py partB_irmaa_fees, partD_irmaa_fees."""
    from owlplanner import tax_federal as tx

    return float(tx.partB_irmaa_fees[0] + tx.partD_irmaa_fees[0])


def snap_age(age: float) -> float:
    """Owl snaps claiming ages to whole months (plan.py setSocialSecurity)."""
    return round(float(age) * 12.0) / 12.0


def ss_factor(birth_year: int, claim_age: float) -> tuple[float, float]:
    """(FRA, Owl's own-benefit factor) for a 15 January birth claiming at claim_age."""
    from owlplanner import socialsecurity as socsec

    month, day = (int(v) for v in BIRTH_MONTH_DAY.split("-"))
    fra = float(socsec.getFRAs([birth_year], [month], [day])[0])
    return fra, float(socsec.getSelfFactor(fra, claim_age, day == 1))


def check_record(rec: dict, plan_year: int = RECORD_YEAR) -> None:
    """Raise ConvertRefused with the reason when the record is outside the replay's reach."""
    gaps = sorted(k for k, v in rec.items() if v is None and k not in NULLABLE)
    if gaps:
        raise ConvertRefused(f"data gap: {', '.join(gaps)} is empty")
    if rec.get("filing_status") == "married" or rec.get("spouse_birth_year") is not None:
        raise ConvertRefused("married household: the replay covers one person only")
    if rec["filing_status"] not in ("single", "widowed"):
        raise ConvertRefused(f"filing status {rec['filing_status']!r}")
    if int(rec["retirement_year"]) >= plan_year:
        raise ConvertRefused(f"still working in {plan_year} (retirement_year {rec['retirement_year']})")
    paying = [k for k in CONTRIBUTION_FIELDS if float(rec.get(k) or 0) != 0]
    if paying:
        raise ConvertRefused(f"contributions in retirement: {', '.join(paying)}")
    if float(rec.get("inherited_ira_balance") or 0) > 0:
        raise ConvertRefused("inherited IRA: Owl has no inherited-IRA account")
    if float(rec.get("basis_balance") or 0) > 0:
        raise ConvertRefused("after-tax basis inside the pre-tax account: Owl has no pro-rata basis")
    if not 62.0 <= float(rec["ss_age"]) <= 70.0:
        raise ConvertRefused(f"claiming age {rec['ss_age']} outside 62 to 70")
    if int(rec["target_asset_mix"]) not in range(2, 8):
        raise ConvertRefused(f"target_asset_mix {rec['target_asset_mix']} outside 2 to 7")
    from owlplanner import tax_state

    if rec["state"] not in tax_state.valid_states():
        raise ConvertRefused(f"state {rec['state']!r} unknown to Owl")
    if int(rec["planning_year"]) <= plan_year:
        raise ConvertRefused(f"planning_year {rec['planning_year']} is not after {plan_year}")
    for k in ("balance_pre", "balance_roth", "balance_taxable", "balance_hsa", "expenses",
              "health_expenses", "ss_income"):
        if float(rec[k]) < 0:
            raise ConvertRefused(f"{k} is negative")


def mapping(rec: dict) -> dict:
    """The derived Owl inputs, with the numbers that justify them (stored in the manifest)."""
    by = int(rec["birth_year"])
    age = snap_age(rec["ss_age"])
    fra, factor = ss_factor(by, age)
    pia = int(round(float(rec["ss_income"]) / 12.0 / factor))
    b0 = medicare_base_annual()
    health = float(rec["health_expenses"])
    stock = 10 * (int(rec["target_asset_mix"]) + 1)
    medicare_year = by + 65  # Owl's Medicare starts in the 65th-birthday month
    return {
        "date_of_birth": f"{by}-{BIRTH_MONTH_DAY}",
        "life_expectancy": int(rec["planning_year"]) - by,
        "age_in_record_year": RECORD_YEAR - by,
        "ss_claim_age_raw": float(rec["ss_age"]),
        "ss_claim_age": age,
        "ss_fra": fra,
        "ss_factor": factor,
        "ss_pia_monthly": pia,
        "ss_annual_owl": 12.0 * pia * factor,
        "ss_annual_record": float(rec["ss_income"]),
        "medicare_base_annual": b0,
        "net_spending": float(rec["expenses"]) + health - b0,
        "other_medical": max(0.0, health - b0),
        "health_below_medicare_base": health < b0,
        "pre_medicare_years": max(0, medicare_year - RECORD_YEAR),
        "stock_pct": stock,
        "filing_status_owl": "single",
    }


def record_to_doc(rec: dict, case_id: str, *, xmax_k: float = XMAX_K,
                  plan_year: int = RECORD_YEAR) -> tuple[PlanDocument, dict]:
    """(PlanDocument, mapping) for one record. Raises ConvertRefused."""
    check_record(rec, plan_year)
    m = mapping(rec)
    k = 1000.0
    stock = m["stock_pct"]
    alloc = [stock, 100 - stock, 0, 0]
    case = {
        "case_name": f"{case_id} (benchmark record, {rec['filing_status']})",
        "description": "Converted from a 29-field benchmark record by replay_scope/broad/cases/convert.py",
        "basic_info": {
            "names": [NAME],
            "sexes": ["F"],
            "date_of_birth": [m["date_of_birth"]],
            "life_expectancy": [m["life_expectancy"]],
            "state": rec["state"],
        },
        "savings_assets": {
            "taxable_savings_balances": [round(float(rec["balance_taxable"]) / k, 6)],
            "tax_deferred_savings_balances": [round(float(rec["balance_pre"]) / k, 6)],
            "tax_free_savings_balances": [round(float(rec["balance_roth"]) / k, 6)],
            "hsa_savings_balances": [round(float(rec["balance_hsa"]) / k, 6)],
        },
        "fixed_income": {
            "social_security_pia_amounts": [m["ss_pia_monthly"]],
            "social_security_ages": [m["ss_claim_age"]],
        },
        "rates_selection": {"heirs_rate_on_tax_deferred_estate": HEIRS_RATE},
        "asset_allocation": {
            "interpolation_method": "linear",
            "type": "individual",
            "generic": [[alloc, list(alloc)]],
        },
        "optimization_parameters": {
            "spending_profile": "flat",
            "objective": "maxBequest",
            "other_medical_expenses": round(m["other_medical"] / k, 6),
        },
        "solver_options": {"netSpending": round(m["net_spending"] / k, 6), "maxRothConversion": float(xmax_k)},
    }
    if not math.isfinite(case["solver_options"]["netSpending"]) or case["solver_options"]["netSpending"] <= 0:
        raise ConvertRefused("spending need is not positive")
    m["max_roth_conversion_k"] = float(xmax_k)
    m["heirs_rate_pct"] = HEIRS_RATE
    return PlanDocument(plan_id=case_id, schema_version=OWL_SCHEMA, body={"case": case}), m
