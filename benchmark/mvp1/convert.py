"""A 29-field benchmark record -> an Owl plan for the MVP1 experiment.

The mapping is the replay study's, unchanged: ``benchmark/owl_replay/broad/cases/
convert.py`` for one person and ``married/cases/convert_married.py`` (mapping M1) for a
couple. The tests check that the case each builds is the study's, record for record,
so the replay study's results carry over. The record is described in
``benchmark/skills/retirement-scenario-synth/SKILL.md``: money in 2026 dollars as of
2026-01, household totals, shares as decimals.

What every plan gets:

- **Objective:** the largest estate at the client's spending need (Owl's maxBequest
  with ``netSpending``), on a flat spending profile, since the record's spending is
  flat in real terms. When Owl cannot fund the need, the engine falls back to the most
  it can fund (engines/owl/core.py, `OwlCore.need`); the converter does not decide that.
- **Need:** Owl's ``netSpending`` is spending after tax and after Medicare premiums,
  while the record's ``expenses`` leave health out and ``health_expenses`` is the
  whole health bill, premiums included. So the need is
  ``expenses + health_expenses - B0`` for one person and ``- 2 B0`` for a couple, where
  B0 is Owl's base (no-IRMAA) Medicare premium for a year at today's prices. Before 65
  Owl charges no premium, so in those years the need is B0 per person below the
  record's (a known gap). ``other_medical_expenses`` is what is left of the health bill
  (it only caps HSA withdrawals in Owl).
- **Roth conversions** up to $100k a year for the household (``maxRothConversion``:
  Owl caps each person, and a couple's accounts are all on the first person), and a 30%
  tax rate for heirs on the tax-deferred estate. The record has neither.
- **Taxable cost basis** unset (Owl's legacy approximation): the replay simulator reads
  only that model.
- **People** are born on 15 January of the record's years, so Owl's ages match the
  record's and Owl's born-on-the-1st Social Security rules never apply. Plans run to
  the record's ``planning_year`` for everyone: there is no death.
- **Asset mix:** stock share (target_asset_mix + 1) / 10 in every account, the rest in
  Owl's corporate bonds, constant over the plan.
- **Social Security:** ``ss_income`` is the yearly benefit at ``ss_age`` in 2026
  dollars. Owl takes a monthly PIA and pays PIA x factor x 12 a year, so the PIA is
  ``ss_income / 12 / factor`` with Owl's own factor for the birth date and claiming age
  (snapped to whole months). A couple's benefit is split by ``spouse_salary_share``,
  raised where needed to the smallest second share Owl pays without a spousal top-up
  (the study's option B), and both claim at ``ss_age`` in their own years.
- **A couple's money** is all on the first person (the study's mapping M1): the record
  holds household totals with no split, and the replay simulator covers one holder.

Each plan also carries a ``source`` section the engine does not read: the record id,
the mapping, the year the balances are as of (the engine checks it is the plan's first
year), and the need in the record's own terms, so a reply can state it as the client
gave it.

Refused (`ConvertRefused`, with the reason): a data gap, still working in 2026, any
contribution, an inherited IRA, after-tax basis inside the pre-tax account, a claiming
age outside 62 to 70, an asset mix outside 2 to 7, a state Owl does not know, a planning
year already past, negative money, an inconsistent married record, a need that is not
positive.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from analyst_agent.contracts import PlanDocument
from analyst_agent.engines.owl.case import OWL_SCHEMA

CONVERTER_VERSION = "mvp1-1"
RECORD_YEAR = 2026  # the records are written "as of 2026-01"
BIRTH_MONTH_DAY = "01-15"
XMAX_K = 100.0  # maxRothConversion, $k a year
HEIRS_RATE = 30.0  # heirs' tax rate on the tax-deferred estate, %
SINGLE_NAMES, SINGLE_SEXES = ["Client"], ["F"]
COUPLE_NAMES, COUPLE_SEXES = ["Client", "Spouse"], ["M", "F"]
NULLABLE = {"spouse_birth_year", "original_owner_birth_year", "original_owner_deceased_year"}
CONTRIBUTION_FIELDS = (
    "contribution_pre",
    "contribution_roth",
    "contribution_hsa",
    "contributions_taxable",
    "match_percent",
    "profit_share_percent",
)
MONEY_FIELDS = (
    "balance_pre",
    "balance_roth",
    "balance_taxable",
    "balance_hsa",
    "expenses",
    "health_expenses",
    "ss_income",
)


class ConvertRefused(ValueError):
    """The record is outside what the MVP1 plan can represent."""


@dataclass(frozen=True)
class Converted:
    plan: PlanDocument
    # The derived Owl inputs and the numbers behind them, for the log.
    mapping: dict[str, Any]


# ------------------------------------------------------------------ Owl's own numbers


def medicare_base_annual() -> float:
    """Owl's base Medicare premium for one person for a full year, today's dollars, no
    IRMAA: Part B tier 0 plus Part D tier 0 (0 unless ``medicarePartDBasePremium`` is
    set). owlplanner/tax_federal.py ``partB_irmaa_fees``, ``partD_irmaa_fees``."""
    from owlplanner import tax_federal

    return float(tax_federal.partB_irmaa_fees[0] + tax_federal.partD_irmaa_fees[0])


def snap_age(age: float) -> float:
    """Owl snaps claiming ages to whole months (plan.py setSocialSecurity)."""
    return round(float(age) * 12.0) / 12.0


def _birth_day() -> int:
    return int(BIRTH_MONTH_DAY.split("-")[1])


def ss_factor(birth_year: int, claim_age: float) -> tuple[float, float]:
    """(FRA, Owl's own-benefit factor) for a 15 January birth claiming at ``claim_age``."""
    from owlplanner import socialsecurity

    month, day = (int(v) for v in BIRTH_MONTH_DAY.split("-"))
    fra = float(socialsecurity.getFRAs([birth_year], [month], [day])[0])
    return fra, float(socialsecurity.getSelfFactor(fra, claim_age, day == 1))


# ------------------------------------------------------------------ refusals


def check_record(rec: dict) -> None:
    """Raise `ConvertRefused` with the reason when the record cannot be represented."""
    gaps = sorted(k for k, v in rec.items() if v is None and k not in NULLABLE)
    if gaps:
        raise ConvertRefused(f"data gap: {', '.join(gaps)} is empty")
    status = rec.get("filing_status")
    if status not in ("single", "widowed", "married"):
        raise ConvertRefused(f"filing status {status!r}")
    spouse_born = rec.get("spouse_birth_year")
    if status == "married" and spouse_born is None:
        raise ConvertRefused("inconsistent record: married with no spouse_birth_year")
    if status != "married" and spouse_born is not None:
        raise ConvertRefused(f"inconsistent record: filing status {status!r} with a spouse")
    if status == "married":
        share = rec.get("spouse_salary_share")
        if not isinstance(share, (int, float)) or not 0.0 <= float(share) <= 1.0:
            raise ConvertRefused(f"spouse_salary_share {share!r} outside [0, 1]")
    if int(rec["retirement_year"]) >= RECORD_YEAR:
        raise ConvertRefused(
            f"still working in {RECORD_YEAR} (retirement_year {rec['retirement_year']})"
        )
    paying = [k for k in CONTRIBUTION_FIELDS if float(rec.get(k) or 0) != 0]
    if paying:
        raise ConvertRefused(f"contributions in retirement: {', '.join(paying)}")
    if float(rec.get("inherited_ira_balance") or 0) > 0:
        raise ConvertRefused("inherited IRA: Owl has no inherited-IRA account")
    if float(rec.get("basis_balance") or 0) > 0:
        raise ConvertRefused(
            "after-tax basis inside the pre-tax account: Owl has no pro-rata basis"
        )
    if not 62.0 <= float(rec["ss_age"]) <= 70.0:
        raise ConvertRefused(f"claiming age {rec['ss_age']} outside 62 to 70")
    if int(rec["target_asset_mix"]) not in range(2, 8):
        raise ConvertRefused(f"target_asset_mix {rec['target_asset_mix']} outside 2 to 7")
    from owlplanner import tax_state

    if rec["state"] not in tax_state.valid_states():
        raise ConvertRefused(f"state {rec['state']!r} unknown to Owl")
    if int(rec["planning_year"]) <= RECORD_YEAR:
        raise ConvertRefused(f"planning_year {rec['planning_year']} is not after {RECORD_YEAR}")
    for k in MONEY_FIELDS:
        if float(rec[k]) < 0:
            raise ConvertRefused(f"{k} is negative")


# ------------------------------------------------------------------ the mapping


def _social_security_single(rec: dict) -> dict:
    born = int(rec["birth_year"])
    age = snap_age(rec["ss_age"])
    fra, factor = ss_factor(born, age)
    pia = int(round(float(rec["ss_income"]) / 12.0 / factor))
    return {
        "ss_claim_age_raw": float(rec["ss_age"]),
        "ss_claim_age": age,
        "ss_fra": fra,
        "ss_factor": factor,
        "ss_pia_monthly": [pia],
        "ss_annual_owl": 12.0 * pia * factor,
        "ss_annual_record": float(rec["ss_income"]),
    }


def _social_security_couple(rec: dict) -> dict:
    """The study's option B: the record's split, with the second share raised where
    needed to the smallest one Owl pays with no automatic spousal top-up at these
    claiming ages (married/map/probe_ss.py)."""
    from owlplanner import socialsecurity

    born1, born2 = int(rec["birth_year"]), int(rec["spouse_birth_year"])
    age = snap_age(rec["ss_age"])
    fra1, f1 = ss_factor(born1, age)
    fra2, f2 = ss_factor(born2, age)
    spousal2 = float(socialsecurity.getSpousalFactor(fra2, age, _birth_day() == 1))
    share = float(rec["spouse_salary_share"] or 0.0)
    k = 0.5 * spousal2 * f2 / (f1 * (spousal2 + max(0.0, f2 - 1.0)))
    least = k / (1.0 + k)
    owl_share = max(share, least)
    total = float(rec["ss_income"])
    pia1 = int(round((1.0 - owl_share) * total / 12.0 / f1))
    pia2 = int(math.ceil(owl_share * total / 12.0 / f2))
    return {
        "ss_claim_age_raw": float(rec["ss_age"]),
        "ss_claim_age": age,
        "ss_fra": [fra1, fra2],
        "ss_factor": [f1, f2],
        "ss_spousal_factor_p2": spousal2,
        "spouse_salary_share": share,
        "ss_least_second_share": least,
        "ss_second_share_owl": owl_share,
        "ss_pia_monthly": [pia1, pia2],
        "ss_annual_owl_own": [12.0 * pia1 * f1, 12.0 * pia2 * f2],
        "ss_annual_record": total,
    }


def mapping(rec: dict) -> dict[str, Any]:
    """The derived Owl inputs, with the numbers that justify them."""
    married = rec["filing_status"] == "married"
    born = [int(rec["birth_year"])] + ([int(rec["spouse_birth_year"])] if married else [])
    planning_year = int(rec["planning_year"])
    premium = medicare_base_annual()
    people = len(born)
    health = float(rec["health_expenses"])
    need_record = float(rec["expenses"]) + health
    return {
        "mapping": "M1" if married else "single",
        "names": list(COUPLE_NAMES if married else SINGLE_NAMES),
        "sexes": list(COUPLE_SEXES if married else SINGLE_SEXES),
        "date_of_birth": [f"{b}-{BIRTH_MONTH_DAY}" for b in born],
        "life_expectancy": [planning_year - b for b in born],
        "age_in_record_year": [RECORD_YEAR - b for b in born],
        "plan_years": planning_year - RECORD_YEAR + 1,
        **(_social_security_couple(rec) if married else _social_security_single(rec)),
        "medicare_base_annual": premium,
        "need_record": need_record,
        "need_medicare_offset": people * premium,
        "net_spending": need_record - people * premium,
        "other_medical": max(0.0, health - people * premium),
        "pre_medicare_years": [max(0, b + 65 - RECORD_YEAR) for b in born],
        "stock_pct": 10 * (int(rec["target_asset_mix"]) + 1),
        "accounts_on": "Client",
        "filing_status_owl": "married filing jointly" if married else "single",
        "max_roth_conversion_k": XMAX_K,
        "heirs_rate_pct": HEIRS_RATE,
    }


def _k(dollars: float) -> float:
    return round(float(dollars) / 1000.0, 6)


def record_to_plan(rec: dict, plan_id: str, *, spec: str | None = None) -> Converted:
    """The Owl plan for one record. Raises `ConvertRefused`."""
    check_record(rec)
    m = mapping(rec)
    married = m["mapping"] == "M1"
    alloc = [m["stock_pct"], 100 - m["stock_pct"], 0, 0]
    zero = [0.0] if married else []
    case: dict[str, Any] = {
        "case_name": f"{plan_id} (benchmark record, {rec['filing_status']})",
        "description": (
            f"Converted from a 29-field benchmark record by benchmark/mvp1/convert.py "
            f"({CONVERTER_VERSION}, mapping {m['mapping']})"
        ),
        "basic_info": {
            "names": list(m["names"]),
            "sexes": list(m["sexes"]),
            "date_of_birth": list(m["date_of_birth"]),
            "life_expectancy": list(m["life_expectancy"]),
            "state": rec["state"],
        },
        "savings_assets": {
            "taxable_savings_balances": [_k(rec["balance_taxable"]), *zero],
            "tax_deferred_savings_balances": [_k(rec["balance_pre"]), *zero],
            "tax_free_savings_balances": [_k(rec["balance_roth"]), *zero],
            "hsa_savings_balances": [_k(rec["balance_hsa"]), *zero],
        },
        "fixed_income": {
            "social_security_pia_amounts": list(m["ss_pia_monthly"]),
            "social_security_ages": [m["ss_claim_age"]] * len(m["names"]),
        },
        "rates_selection": {"heirs_rate_on_tax_deferred_estate": HEIRS_RATE},
        "asset_allocation": {
            "interpolation_method": "linear",
            "type": "individual",
            "generic": [[list(alloc), list(alloc)] for _ in m["names"]],
        },
        "optimization_parameters": {
            "spending_profile": "flat",
            "objective": "maxBequest",
            "other_medical_expenses": _k(m["other_medical"]),
        },
        "solver_options": {"netSpending": _k(m["net_spending"]), "maxRothConversion": XMAX_K},
    }
    if married:
        # Surplus deposits stay on the first person; the survivor keeps all spending
        # (not used while both live to the planning year, set so a survivor case
        # changes one field).
        case["savings_assets"]["spousal_surplus_deposit_fraction"] = 0.0
        case["optimization_parameters"] = {
            "spending_profile": "flat",
            "objective": "maxBequest",
            "surviving_spouse_spending_percent": 100.0,
            "other_medical_expenses": _k(m["other_medical"]),
        }
    need = case["solver_options"]["netSpending"]
    if not math.isfinite(need) or need <= 0:
        raise ConvertRefused("the spending need after Medicare premiums is not positive")
    source = {
        "kind": "benchmark_record",
        "record_id": plan_id,
        "spec": spec,
        "filing_status": rec["filing_status"],
        "mapping": m["mapping"],
        "converter": CONVERTER_VERSION,
        "as_of_year": RECORD_YEAR,
        "need_record": round(m["need_record"], 2),
        "need_medicare_offset": round(m["need_medicare_offset"], 2),
    }
    document = PlanDocument(
        plan_id=plan_id, schema_version=OWL_SCHEMA, body={"case": case, "source": source}
    )
    return Converted(document, m)


def main(argv: list[str] | None = None) -> int:
    """Print the plan for one record: ``python -m benchmark.mvp1.convert IV-1_r3``."""
    import json
    import sys

    from . import records

    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: python -m benchmark.mvp1.convert RECORD_ID (e.g. IV-1_r3)")
        return 2
    rid = args[0]
    spec, _ = records.split_id(rid)
    converted = record_to_plan(records.record(rid), rid, spec=spec)
    print(
        json.dumps(
            {"plan": converted.plan.model_dump(mode="json"), "mapping": converted.mapping},
            indent=1,
            default=float,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
