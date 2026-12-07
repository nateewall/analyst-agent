"""Throwaway, read-only: build (no solve) every two-person case of perf/damping/verify/vcases.py
and list what a married replay would meet. Writes vcases_couples.json next to this file.
Run: PYTHONDONTWRITEBYTECODE=1 ANALYST_AGENT_ENGINES=owl <venv python> -B vcases_couples.py
"""

from __future__ import annotations

import json
import os
import sys

SCR = "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
os.environ.setdefault("ANALYST_AGENT_ENGINES", "owl")
for p in (f"{SCR}/integrate", f"{SCR}/perf/damping/verify"):
    if p not in sys.path:
        sys.path.insert(0, p)

import numpy as np  # noqa: E402

import vcases  # noqa: E402
from analyst_agent.engines.owl.case import OwlCase  # noqa: E402
from analyst_agent.engines.owl.core import OwlCore  # noqa: E402


def r(x, d=1):
    return round(float(x), d)


def main():
    out = {}
    for name, make in vcases.CASES.items():
        doc = make()
        case = doc.body["case"]
        bi = case["basic_info"]
        if len(bi["names"]) != 2:
            continue
        oc = OwlCase.from_document(doc)
        core = OwlCore(oc, "vcases-couples")
        p = core.build_base()
        N = int(p.N_n)
        y0 = int(p.year_n[0])
        hz = [int(h) for h in p.horizons]
        n_d = int(p.n_d)
        fi = case.get("fixed_income", {})
        sa = case["savings_assets"]
        refusals = []
        for nm in ("omega_in", "netinv_in", "piBar_in", "spiaBar_in", "Lambda_in", "qcd_in"):
            if np.any(getattr(p, nm)):
                refusals.append(f"{nm} nonzero (replay_base.py:96-97)")
        if np.any(p.kappa_ijn):
            refusals.append("contributions kappa_ijn (replay_base.py:99)")
        if p.gain_fraction_in is not None:
            refusals.append("gain_fraction_in set (replay_base.py:100)")
        if float(getattr(p, "slcsp_annual", 0) or 0) != 0:
            refusals.append("ACA slcsp (replay_base.py:137)")
        if np.any(p.other_inc_in < 0):
            refusals.append("negative other income (replay_base.py:98)")
        from owlplanner import tax_state

        states = p._states_n()
        pe = None
        if any(states):
            s1 = tax_state.st_schedule(states, p.N_i, p.n_d, N, np.ones(N + 1), p.yobs, mobs=p.mobs, i_d=p.i_d)
            pe = bool(np.any(s1["pe_cap_in"]))
            if pe:
                refusals.append("state pension exemption (replay_base.py:121)")
        out[name] = {
            "names": bi["names"],
            "date_of_birth": bi["date_of_birth"],
            "ages_first_year": [y0 - int(p.yobs[i]) for i in range(2)],
            "life_expectancy": bi["life_expectancy"],
            "horizons": hz,
            "N_n": N,
            "n_d": n_d,
            "i_d (dies first)": int(p.i_d),
            "i_s (survivor)": int(p.i_s),
            "survivor_years": N - n_d,
            "first_death_last_year": y0 + n_d - 1,
            "plan_last_year": y0 + N - 1,
            "chi_survivor_spending": float(p.chi),
            "eta_surplus_to_p2": float(p.eta),
            "state": bi.get("state"),
            "taxable_k": sa.get("taxable_savings_balances"),
            "tax_deferred_k": sa.get("tax_deferred_savings_balances"),
            "roth_k": sa.get("tax_free_savings_balances"),
            "hsa_k": sa.get("hsa_savings_balances"),
            "beta_ij_k": [[r(v / 1000) for v in p.beta_ij[i]] for i in range(2)],
            "pia_monthly": fi.get("social_security_pia_amounts"),
            "ss_ages": fi.get("social_security_ages"),
            "pension_monthly": fi.get("pension_monthly_amounts"),
            "zeta_first_year_by_person": [r(p.zeta_in[i, 0], 0) for i in range(2)],
            "zeta_first_paid_year_by_person": [int(p.year_n[int(np.argmax(p.zeta_in[i, :N] > 0))])
                                               if np.any(p.zeta_in[i, :N] > 0) else None for i in range(2)],
            "zeta_year_before_death": [r(p.zeta_in[i, n_d - 1], 0) for i in range(2)] if n_d < N else None,
            "zeta_year_after_death": [r(p.zeta_in[i, n_d], 0) for i in range(2)] if n_d < N else None,
            "rho_first_year_by_person": [int(p.year_n[int(np.argmax(p.rho_in[i, :N] > 0))])
                                         if np.any(p.rho_in[i, :N] > 0) else None for i in range(2)],
            "n595": [int(v) for v in p.n595],
            "netSpending_k": case["solver_options"].get("netSpending"),
            "maxRothConversion_k": case["solver_options"].get("maxRothConversion"),
            "objective": case["optimization_parameters"].get("objective"),
            "timeseries": bool(doc.body.get("timeseries")),
            "state_pension_exemption": pe,
            "replay_refusals_other_than_two_people": refusals,
        }
    with open(os.path.join(HERE, "vcases_couples.json"), "w") as f:
        json.dump(out, f, indent=1, default=float)
    print(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
