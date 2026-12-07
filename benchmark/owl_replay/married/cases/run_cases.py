"""Build every broad-run case through the adapter, solve it in Owl as the replay prototype does,
and write manifest.json.

usage: run_cases.py [--only ID,ID] [--assemble]   (from this directory, with the venv python)
  Per case (holding perf/cpu.lock while Owl solves):
    OwlCase.from_document -> OwlCore; target (core.target); optimized plan = core.settle on the
    BASE scenario; base plan = core.solve with zero conversions pinned in every year
    (core.as_it_stands, Carry(SCHEDULE)) -- the calls of replay_scope/rules_hsa/cases.Setup.
    Then, without solving anything: replay readiness (rules.rule_params, which asserts what the
    replay cannot carry) and a one-path sanity check (rule R7 on Owl's own mean-rate path, which
    Owl funds by construction).
    When the optimized solve is infeasible at the need: one extra maxSpending solve (same case,
    unpinned) to report the spending Owl can fund at mean rates.
  Per-case results go to out/<id>.json; --assemble (or a full run) writes manifest.json.
"""

from __future__ import annotations

import fcntl
import json
import os
import sys
import time
import traceback
from datetime import date

import catalog
import convert

sys.path.insert(0, os.path.join(catalog.SCR, "replay_scope", "rules_hsa"))
import numpy as np  # noqa: E402

LOCK = f"{catalog.SCR}/perf/cpu.lock"
OUT = os.path.join(catalog.HERE, "out")
MANIFEST = os.path.join(catalog.HERE, "manifest.json")


# ------------------------------------------------------------------------------------ the list


def case_list() -> tuple[list[dict], dict]:
    """Entries before solving, and the spec-level facts (in-scope specs, married exclusions)."""
    from benchmark.ranges import retirees

    import vcases

    manifest_rows = catalog.spec_manifest()
    in_scope = retirees.retiree_specs()
    spec_facts = {}
    entries = []
    for spec in in_scope:
        recs = catalog.draw_records(spec)
        statuses = sorted({r["filing_status"] for r in recs})
        row = manifest_rows.get(spec, {})
        spec_facts[spec] = {"claim": row.get("claim"), "slot": row.get("slot"), "persona": row.get("persona"),
                            "filing_statuses_in_8_draws": statuses,
                            "single": spec in catalog.SINGLE_SPECS}
        if spec not in catalog.SINGLE_SPECS:
            continue
        for i, rec in enumerate(recs):
            cid = catalog.record_case_id(spec, i)
            rec = {k: catalog.jsonable(v) for k, v in rec.items()}
            e = {"id": cid, "source_kind": "record", "source": spec, "draw_index": i,
                 "spec_claim": row.get("claim"), "spec_slot": row.get("slot"), "persona": row.get("persona"),
                 "record": rec}
            try:
                doc, m = convert.record_to_doc(rec, cid)
                e["build"] = {"kind": "record", "max_roth_conversion_k": convert.XMAX_K,
                              "document_body": json.loads(json.dumps(doc.body)), "how": (
                                  "convert.record_to_doc(record, id) -> PlanDocument")}
                e["mapping"] = m
                e["status"] = "pending"
            except convert.ConvertRefused as err:
                e["build"] = {"kind": "refused"}
                e["status"] = "refused"
                e["error"] = str(err)
            entries.append(e)
    singles = [n for n, f in vcases.CASES.items() if len(f().body["case"]["basic_info"]["names"]) == 1]
    assert set(singles) == set(catalog.VCASES_SINGLE) | set(catalog.VCASES_EXCLUDED), singles
    for name in catalog.VCASES_SINGLE:
        e = {"id": name, "source_kind": "vcases", "source": "vcases", "build": {
            "kind": "vcases", "name": name, "how": f"perf/damping/verify/vcases.CASES[{name!r}]()"}}
        body = vcases.CASES[name]().body
        e["record"] = {"case": body["case"], "timeseries": body.get("timeseries")}
        e["status"] = "pending"
        entries.append(e)
    for name, why in catalog.VCASES_EXCLUDED.items():
        entries.append({"id": name, "source_kind": "vcases", "source": "vcases",
                        "build": {"kind": "excluded"}, "status": "excluded", "error": why})
    return entries, spec_facts


# ------------------------------------------------------------------------------------ one case


def _r(x, d=2):
    return None if x is None else round(float(x), d)


def plan_summary(plan, solved, target) -> dict:
    N = int(plan.N_n)
    x = plan.x_in[0, :N]
    w = plan.w_ijn[0, :, :N]
    conv_years = [int(plan.year_n[n]) for n in range(N) if x[n] > 1.0]
    cap = plan.M_n[:N] + plan.other_medical_n[:N]
    hsa_w = w[3]
    return {
        "objective_value": _r(solved.objective_value),
        "gap": float(solved.gap),
        "convergence": str(getattr(plan, "convergenceType", "")),
        "bequest_today": _r(plan.bequest),
        "first_year_spending_today": _r(plan.g_n[0]),
        "first_year_conversion": _r(x[0]),
        "total_conversions_nominal": _r(x.sum()),
        "converts": bool(len(conv_years) > 0),
        "conversion_years": [conv_years[0], conv_years[-1]] if conv_years else None,
        "n_conversion_years": len(conv_years),
        "first_year_withdrawals": {a: _r(w[j, 0]) for j, a in enumerate(("taxable", "tax_deferred", "roth", "hsa"))},
        "hsa_withdrawals_total_nominal": _r(hsa_w.sum()),
        "hsa_years_at_medical_cap": int(np.sum((hsa_w > 1.0) & (hsa_w >= cap - 1.0))),
        "medicare_first_year_nominal": _r(plan.M_n[0]),
    }


def readiness(plan, target, xmax):
    """rules.rule_params runs every assertion of replay_base.params_from_plan."""
    import rules

    try:
        R = rules.rule_params(plan, target, xmax)
        return R, None
    except AssertionError as err:
        return None, f"replay refuses: {err}"


def mean_path_check(R, plan) -> dict:
    import rules

    N = R.P.N
    mean = plan.tau_kn[:, :N].T[None, :, :].copy()
    r = rules.replay(R, mean, "R7", detail=True)
    beq = float(r["bequest_real"][0])
    return {
        "r7_funds_need": bool(r["success"][0]),
        "r7_first_fail_year_index": int(r["first_fail"][0]),
        "r7_bequest_today": round(beq),
        "owl_bequest_today": round(float(plan.bequest)),
        "bequest_err_pct": round(100 * (beq / float(plan.bequest) - 1), 2) if abs(float(plan.bequest)) > 1 else None,
        "r7_total_conversions": round(float(r["x_n"][0].sum())),
        "owl_total_conversions": round(float(plan.x_in[0, :N].sum())),
        "r7_hsa_withdrawals": round(float(r["w_n"][0, 3].sum())),
    }


def solve_case(e: dict) -> dict:
    from analyst_agent.counterfactual import BASE, Carry, SolveFailed, StrategyForm
    from analyst_agent.engines.base import CannotRepresent, OutOfScope
    from analyst_agent.engines.owl import market
    from analyst_agent.engines.owl.case import OwlCase
    from analyst_agent.engines.owl.core import OwlCore

    import load

    out = {"id": e["id"]}
    t0 = time.perf_counter()
    doc = load.get_doc(e["id"]) if e["build"]["kind"] in ("record", "vcases") else None
    try:
        case = OwlCase.from_document(doc)
    except (CannotRepresent, OutOfScope) as err:
        return {**out, "status": "adapter_refused", "error": str(err)}
    core = OwlCore(case, "broad")
    scenario = market.owl_library().resolve(BASE)
    p0 = core.build(scenario)
    N = int(p0.N_n)
    y0 = int(p0.year_n[0])
    zeta = p0.zeta_in[0, :N]
    full = [n for n in range(N) if zeta[n] > 0 and (n + 1 < N and abs(zeta[n + 1] - zeta[n]) < 1e-6)]
    medicare = [int(p0.year_n[n]) for n in range(N) if p0.yobs[0] + 65 <= p0.year_n[n]]
    opts = core._options()
    out["facts"] = {
        "plan_first_year": y0, "plan_last_year": int(p0.year_n[N - 1]), "horizon_years": N,
        "birth_year": int(p0.yobs[0]), "age_first_year": y0 - int(p0.yobs[0]),
        "state": case.case["basic_info"].get("state", ""), "filing_status": "single" if p0.N_i == 1 else "married",
        "objective": case.objective, "net_spending_option_k": opts.get("netSpending"),
        "max_roth_conversion_k": opts.get("maxRothConversion"),
        "balances_start": {a: round(float(p0.beta_ij[0, j])) for j, a in
                           enumerate(("taxable", "tax_deferred", "roth", "hsa"))},
        "hsa_balance": round(float(p0.beta_ij[0, 3])),
        "other_medical_expenses_today": round(float(p0.other_medical_k), 2),
        "ss_claim_age": float(p0.ssecAges[0]),
        "ss_first_full_year_today": round(float(zeta[full[0]]), 2) if full else None,
        "ss_first_payment_year": int(p0.year_n[int(np.argmax(zeta > 0))]) if (zeta > 0).any() else None,
        "medicare_first_year": medicare[0] if medicare else None,
        "stock_share_first_year": round(float(p0.alpha_ijkn[0, 0, 0, 0]), 3),
        "aca_slcsp": float(getattr(p0, "slcsp_annual", 0.0) or 0.0),
    }
    res = {}
    # target, optimized (settled), base (zero conversions pinned): the prototype's Setup
    with open(LOCK) as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            t = time.perf_counter()
            try:
                target = core.target()
                res["target"] = {"ok": True, "value": round(target, 2)}
            except (SolveFailed, CannotRepresent) as err:
                target = None
                res["target"] = {"ok": False, "error": f"{type(err).__name__}: {err}"}
            res["target"]["wall_s"] = round(time.perf_counter() - t, 2)
            solved = {}
            if target is not None:
                t = time.perf_counter()
                try:
                    solved["optimized"] = core.settle(lambda: core.build(scenario))
                    res["optimized"] = {"ok": True}
                except (SolveFailed, CannotRepresent) as err:
                    res["optimized"] = {"ok": False, "error": f"{type(err).__name__}: {err}"}
                res["optimized"]["wall_s"] = round(time.perf_counter() - t, 2)
                t = time.perf_counter()
                try:
                    pins = core.pins(core.as_it_stands(), Carry(StrategyForm.SCHEDULE))
                    solved["base"] = core.solve(core.build(scenario), pins=pins)
                    res["base"] = {"ok": True}
                except (SolveFailed, CannotRepresent) as err:
                    res["base"] = {"ok": False, "error": f"{type(err).__name__}: {err}"}
                res["base"]["wall_s"] = round(time.perf_counter() - t, 2)
            if case.objective == "maxBequest" and not (res.get("optimized") or {}).get("ok", False):
                t = time.perf_counter()
                try:
                    ms = core.solve(core.build(scenario), objective="maxSpending", netSpending=None)
                    res["max_spending_probe"] = {"ok": True, "first_year_spending_today": round(ms.objective_value, 2),
                                                 "share_of_need": round(ms.objective_value / (core.target()), 4)}
                except (SolveFailed, CannotRepresent) as err:
                    res["max_spending_probe"] = {"ok": False, "error": f"{type(err).__name__}: {err}"}
                res["max_spending_probe"]["wall_s"] = round(time.perf_counter() - t, 2)
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN)
    from cases import xmax_option  # rules_hsa/cases.py

    xmax = xmax_option(core)
    out["xmax_nominal"] = None if not np.isfinite(xmax) else xmax
    refusals = []
    for which, s in solved.items():
        res[which].update(plan_summary(s.plan, s, target))
        R, why = readiness(s.plan, target, xmax)
        res[which]["replay_ready"] = why is None
        if why:
            refusals.append(f"{which}: {why}")
        else:
            res[which]["mean_path_r7"] = mean_path_check(R, s.plan)
    if "optimized" in solved and "base" in solved:
        o, b = solved["optimized"].objective_value, solved["base"].objective_value
        # the optimizer's objective over the zero-conversion plan's; below 0 means Owl's loop
        # settled the optimized plan below a plan it could have chosen (core.py, settle)
        res["optimized_minus_base_pct"] = round(100 * (o / b - 1), 3) if abs(b) > 1 else None
        res["optimized_below_base_beyond_gap"] = bool(o < b * (1 - max(solved["optimized"].gap,
                                                                        solved["base"].gap)))
    out["owl"] = res
    out["wall_s"] = round(time.perf_counter() - t0, 2)
    if target is None or not res.get("optimized", {}).get("ok") or not res.get("base", {}).get("ok"):
        out["status"] = "owl_failed"
        errs = [f"{k}: {v['error']}" for k, v in res.items() if isinstance(v, dict) and v.get("ok") is False]
        out["error"] = "; ".join(errs)
    elif refusals:
        out["status"] = "unsupported"
        out["error"] = "; ".join(refusals)
    else:
        out["status"] = "ok"
    return out


# ------------------------------------------------------------------------------------ main


def assemble(entries, spec_facts):
    cases = []
    for e in entries:
        path = os.path.join(OUT, f"{e['id']}.json")
        if e["status"] == "pending" and os.path.exists(path):
            with open(path) as f:
                r = json.load(f)
            e = {**e, **{k: v for k, v in r.items() if k != "id"}}
        if e["id"] in catalog.VCASES_UNSUPPORTED and e["status"] in ("ok", "unsupported"):
            e["status"] = "unsupported"
            e["error"] = catalog.VCASES_UNSUPPORTED[e["id"]] + (f" [{e['error']}]" if e.get("error") else "")
        cases.append(e)
    married = {s: f for s, f in spec_facts.items() if not f["single"]}
    counts = {}
    for c in cases:
        counts.setdefault(c["source_kind"], {}).setdefault(c["status"], 0)
        counts[c["source_kind"]][c["status"]] += 1
    m = {
        "built": date.today().isoformat(),
        "plan_start_year": date.today().year,
        "owl": __import__("owlplanner").__version__,
        "draws_per_spec": catalog.DRAWS,
        "seed_rule": "zlib.crc32(spec.encode())",
        "in_scope_specs": spec_facts,
        "married_specs_excluded": sorted(married),
        "counts": counts,
        "status_meaning": {
            "ok": "built, Owl solved the optimized and base plans, and the replay accepts both plans",
            "unsupported": "built and solved, but the replay refuses the plan (reason in error)",
            "owl_failed": "Owl could not solve it at the need under the base scenario (error kept)",
            "refused": "the converter refused the record (reason in error)",
            "adapter_refused": "the adapter refused the document",
            "excluded": "left out on purpose (reason in error)",
        },
        "cases": cases,
    }
    with open(MANIFEST, "w") as f:
        json.dump(m, f, indent=1, default=catalog.jsonable)
    return m


def main():
    # (married copy) broad's single-case driver, kept for reference only: it would overwrite the married
    # manifest.json with the single cases. The single manifest is manifest_single.json (verbatim copy).
    raise SystemExit("married copy of broad/cases/run_cases.py: reference only; use run_married.py")
    os.makedirs(OUT, exist_ok=True)
    only = None
    if "--only" in sys.argv:
        only = set(sys.argv[sys.argv.index("--only") + 1].split(","))
    entries, spec_facts = case_list()
    # write the manifest of the builds first (merging results already in out/), so
    # load.get_doc works while solving
    assemble(entries, spec_facts)
    if "--assemble" not in sys.argv:
        import load

        load.manifest.cache_clear()
        for e in entries:
            if e["status"] != "pending" or (only and e["id"] not in only):
                continue
            try:
                r = solve_case(e)
            except Exception as err:  # keep going; the error is the result
                r = {"id": e["id"], "status": "crashed", "error": f"{type(err).__name__}: {err}",
                     "traceback": traceback.format_exc()}
            with open(os.path.join(OUT, f"{e['id']}.json"), "w") as f:
                json.dump(r, f, indent=1, default=catalog.jsonable)
            o = r.get("owl", {})
            print(f"{e['id']:<18} {r['status']:<12} {r.get('wall_s', '-')}s "
                  f"opt={o.get('optimized', {}).get('objective_value')} "
                  f"conv1={o.get('optimized', {}).get('first_year_conversion')} "
                  f"base={o.get('base', {}).get('objective_value')} {r.get('error', '')[:120]}", flush=True)
    m = assemble(entries, spec_facts)
    print(json.dumps(m["counts"]))


if __name__ == "__main__":
    main()
