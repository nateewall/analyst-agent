"""Read-only probe: build married Owl plans from one drawn record through the adapter and solve ONE.

Case: IV-1_r3 (catalog seed rule). Mapping tried here (not a converter, a probe):
  - both people end in planning_year (life_expectancy_i = planning_year - birth_year_i): no death
  - every account owned by p1; p2 holds zeros; spousal_surplus_deposit_fraction 0 (all surplus to p1)
  - PIAs: forced split s_owl = max(s, s*) (probe_ss.py option B)
  - netSpending = expenses + health - 2 B0; other_medical = health - 2 B0
Variant D (built, not solved): each person to age 95, so p1 dies first, to show n_d, i_d, the
filing-status switch, the IRMAA table switch, chi and the survivor benefit.
Writes probe_plan.json. Run with PYTHONDONTWRITEBYTECODE=1 and ANALYST_AGENT_ENGINES=owl.
"""
import json
import math
import os
import sys
import time

SCR = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
sys.path.insert(0, f"{SCR}/integrate")
sys.path.insert(0, f"{SCR}/integrate/src")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("ANALYST_AGENT_ENGINES", "owl")

import numpy as np  # noqa: E402
from owlplanner import socialsecurity as socsec  # noqa: E402
from owlplanner import tax_federal as tx  # noqa: E402

import probe_ss  # noqa: E402
from analyst_agent.contracts import PlanDocument  # noqa: E402
from analyst_agent.engines.owl.case import OWL_SCHEMA, OwlCase  # noqa: E402
from analyst_agent.engines.owl.core import OwlCore  # noqa: E402

B0 = float(tx.partB_irmaa_fees[0] + tx.partD_irmaa_fees[0])


def married_doc(rec, case_id, le=None, eta=0.0, survivor_pct=100):
    b1, b2 = int(rec["birth_year"]), int(rec["spouse_birth_year"])
    age = probe_ss.snap(rec["ss_age"])
    _, f1 = probe_ss.factor(b1, age)
    fra2, f2 = probe_ss.factor(b2, age)
    fsp2 = float(socsec.getSpousalFactor(fra2, age, False))
    s = float(rec["spouse_salary_share"] or 0.0)
    s_owl = max(s, probe_ss.threshold_share(f1, f2, fsp2))
    SS = float(rec["ss_income"])
    pias = [int(round((1 - s_owl) * SS / 12 / f1)), int(math.ceil(s_owl * SS / 12 / f2))]
    end = int(rec["planning_year"])
    le = le or [end - b1, end - b2]
    k = 1000.0
    stock = 10 * (int(rec["target_asset_mix"]) + 1)
    alloc = [stock, 100 - stock, 0, 0]
    health = float(rec["health_expenses"])
    case = {
        "case_name": f"{case_id} probe", "description": "married mapping probe",
        "basic_info": {"names": ["P1", "P2"], "sexes": ["M", "F"],
                       "date_of_birth": [f"{b1}-01-15", f"{b2}-01-15"], "life_expectancy": le,
                       "state": rec["state"]},
        "savings_assets": {
            "taxable_savings_balances": [float(rec["balance_taxable"]) / k, 0.0],
            "tax_deferred_savings_balances": [float(rec["balance_pre"]) / k, 0.0],
            "tax_free_savings_balances": [float(rec["balance_roth"]) / k, 0.0],
            "hsa_savings_balances": [float(rec["balance_hsa"]) / k, 0.0],
            "spousal_surplus_deposit_fraction": eta,
        },
        "fixed_income": {"social_security_pia_amounts": pias, "social_security_ages": [age, age]},
        "rates_selection": {"heirs_rate_on_tax_deferred_estate": 30.0},
        "asset_allocation": {"interpolation_method": "linear", "type": "individual",
                             "generic": [[alloc, list(alloc)], [alloc, list(alloc)]]},
        "optimization_parameters": {"spending_profile": "flat", "objective": "maxBequest",
                                    "surviving_spouse_spending_percent": survivor_pct,
                                    "other_medical_expenses": max(0.0, health - 2 * B0) / k},
        "solver_options": {"netSpending": (float(rec["expenses"]) + health - 2 * B0) / k,
                           "maxRothConversion": 100.0},
    }
    return PlanDocument(plan_id=case_id, schema_version=OWL_SCHEMA, body={"case": case}), pias, s_owl


def describe(plan):
    N = int(plan.N_n)
    st = tx.filingStatusIndex_n(plan.N_i, plan.n_d, N)
    months = tx.medicareMonths(plan.yobs, plan.horizons, N, plan.mobs, plan.tobs, int(plan.year_n[0]))
    irm = [tx.irmaaStatus(plan.horizons, n) for n in range(N)]
    return {
        "N_n": N, "horizons": [int(h) for h in plan.horizons], "n_d": int(plan.n_d), "i_d": int(plan.i_d),
        "i_s": int(plan.i_s), "eta": float(plan.eta), "phi_j": [float(v) for v in plan.phi_j],
        "chi": float(plan.chi),
        "filing_status_by_year_first_last": [int(st[0]), int(st[-1])],
        "first_single_filing_year": int(plan.year_n[int(np.argmax(st == 0))]) if np.any(st == 0) else None,
        "first_single_irmaa_table_year": int(plan.year_n[int(np.argmax(np.array(irm) == 0))]) if 0 in irm else None,
        "xi_first_last": [float(plan.xi_n[0]), float(plan.xi_n[N - 1])],
        "medicare_first_year_by_person": [int(plan.year_n[int(np.argmax(months[i] > 0))]) for i in range(2)],
        "rho_nonzero_first_year_by_person": [int(plan.year_n[int(np.argmax(plan.rho_in[i] > 0))])
                                            if np.any(plan.rho_in[i] > 0) else None for i in range(2)],
        "zeta_first10_by_person": [[round(float(v)) for v in plan.zeta_in[i, :10]] for i in range(2)],
        "zeta_last3_by_person": [[round(float(v)) for v in plan.zeta_in[i, -3:]] for i in range(2)],
    }


def main():
    recs = probe_ss.draw("IV-1")
    rec = recs[3]
    out = {"record": {k: rec[k] for k in ("birth_year", "spouse_birth_year", "planning_year", "ss_age", "ss_income",
                                          "spouse_salary_share", "expenses", "health_expenses", "balance_pre",
                                          "balance_roth", "balance_taxable", "balance_hsa", "state", "target_asset_mix")}}
    doc, pias, s_owl = married_doc(rec, "IV-1_r3")
    out["pias"], out["s_owl"] = pias, s_owl
    case = OwlCase.from_document(doc)
    core = OwlCore(case, "probe")
    plan = core.build_base()
    out["equal_horizons"] = describe(plan)
    if "--no-solve" in sys.argv:
        solved = None
    else:
        t0 = time.perf_counter()
        solved = core.solve(plan)
    if solved is None:
        out["solved"] = "skipped (--no-solve)"
        return finish(out, rec)
    out["solve_wall_s"] = round(time.perf_counter() - t0, 2)
    p = solved.plan
    N = int(p.N_n)
    out["solved"] = {
        "status": p.caseStatus, "convergence": str(p.convergenceType), "bequest_today": float(p.bequest),
        "partialBequest": float(getattr(p, "partialBequest", 0.0)),
        "p2_max_abs_w": float(np.max(np.abs(p.w_ijn[1]))), "p2_max_abs_x": float(np.max(np.abs(p.x_in[1]))),
        "p2_max_abs_d": float(np.max(np.abs(p.d_in[1]))), "p2_max_balance": float(np.max(np.abs(p.b_ijn[1]))),
        "p1_conversions_total": float(p.x_in[0, :N].sum()), "p1_conversion_years": int(np.sum(p.x_in[0, :N] > 1)),
        "x_cap_hits": int(np.sum(p.x_in[0, :N] > 100_000 - 1)),
        "M_n_first12": [round(float(v)) for v in p.M_n[:12]],
        "g0": float(p.g_n[0]),
        "sigma_first12": [round(float(v)) for v in p.sigmaBar_n[:12]] if hasattr(p, "sigmaBar_n") else None,
        "strategy_keys": sorted(core.strategy(solved, "s", "probe", "base").decisions)[:10],
    }
    return finish(out, rec)


def finish(out, rec):
    # Variant D: both to 95 (p1 dies first), built only
    docD, _, _ = married_doc(rec, "IV-1_r3_D", le=[95, 95], eta=0.0, survivor_pct=60)
    planD = OwlCore(OwlCase.from_document(docD), "probe").build_base()
    out["both_to_95"] = describe(planD)
    surv = socsec.compute_survivor_stream(planD.ssecAmounts, planD.ssecAges, planD.yobs, planD.mobs, planD.tobs,
                                          planD.horizons, 2, int(planD.N_n), thisyear=int(planD.year_n[0]))
    out["both_to_95"]["survivor"] = {"survivor_idx": surv.survivor_idx, "death_year_n": surv.death_year_n,
                                     "claim_age": surv.claim_age, "annual_at_death": float(surv.annual[surv.death_year_n])}
    name = "probe_plan_nosolve.json" if "--no-solve" in sys.argv else "probe_plan.json"
    with open(os.path.join(HERE, name), "w") as f:
        json.dump(out, f, indent=1, default=float)
    print(json.dumps(out, indent=1, default=float)[:6000])


if __name__ == "__main__":
    main()
