"""Build the married pilot cases (manifest.json) and run their feasibility setups.

usage (venv python, from anywhere):
  run_married.py --build                 convert the pilot records (IV-1 r0-r7, every arm) and write
                                         manifest.json with status "pending" (results in out/ merged)
  run_married.py --solve ID[,ID...]|m1|arms|all [--force]
                                         for each case, in the order given (all = IV-1_r2 first, then the
                                         other M1 records, then the arms): rules/cases.load_run_setup builds
                                         the case's Setup (Owl: optimized plan settled, base plan solved with
                                         zero conversions pinned) and writes the setup cache
                                         rules/out/setup_cache/<id>.pkl; a case Owl cannot fund at its need
                                         is owl_failed, with one maxSpending probe (same case, unpinned) for
                                         the spending Owl can fund at mean rates. Per-case results go to
                                         out/<id>.json; manifest.json is re-assembled after every case.
                                         Resumable: a case with a final result in out/ is skipped.
  run_married.py --assemble              re-assemble manifest.json from out/
(full grid) The manifest also lists the full married grid (catalog_married.FULL_*; entries carry
"grid_step": "full"): M1 for the 11 other specs r0-r7, their single versions r0-r3, and the survivor arms
S2, S2-60, S1 of every record whose M1 setup is ok (an arm entry appears once its M1 result is in out/).
  run_married.py --solve full_m1|full_single|full_arms [--force]
                                         the full grid's setups, phase by phase (run full_m1 first: the
                                         arms are listed only for M1 records that are ok)
The pilot entries are built by the same code and are unchanged.
The CPU lock (perf/cpu.lock) is held for each case's solves; cases.date is pinned to 2026-12-06
(run/grid.py pin_date), and the pin is recorded per case. Log: married/raw/run.log.
"""

from __future__ import annotations

import json
import os
import sys
import time
import traceback
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
MARRIED = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(MARRIED, "run"))
sys.path.insert(2, os.path.join(MARRIED, "rules"))
os.environ["ANALYST_AGENT_ENGINES"] = "owl"
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(k, "1")

import catalog  # noqa: E402
import catalog_married as cm  # noqa: E402
import convert_married as cv  # noqa: E402
import grid  # noqa: E402
import numpy as np  # noqa: E402

OUT = os.path.join(HERE, "out")
MANIFEST = os.path.join(HERE, "manifest.json")
MARRIED_REV = "married1"
FINAL = ("ok", "owl_failed", "unsupported", "refused", "adapter_refused", "crashed")


# ------------------------------------------------------------------------------ the entries


def _entry(spec: str, k: int, arm: str, row: dict) -> dict:
    """One manifest entry (built document or refusal) for record <spec>_r<k> under an arm."""
    rid = cm.record_id(spec, k)
    cid = cm.case_id(rid, arm)
    rec = cm.record_by_id(rid)
    a = cm.ARMS[arm]
    e = {"id": cid, "source_kind": "married", "source": spec, "draw_index": k, "record_id": rid,
         "arm": arm, "arm_note": cm.ARM_NOTE[arm], "married_rev": MARRIED_REV,
         "spec_claim": row.get("claim"), "spec_slot": row.get("slot"), "persona": row.get("persona"),
         "record": rec}
    try:
        if a["kind"] == "married":
            doc, m = cv.record_to_doc_married(rec, cid, **a["flags"])
            build = {"kind": "married_record", "flags": dict(a["flags"]),
                     "how": "convert_married.record_to_doc_married(record, id, **flags) -> PlanDocument"}
        else:
            doc, m = cv.record_to_doc_single_version(rec, cid)
            build = {"kind": "single_version", "flags": {},
                     "how": "convert_married.record_to_doc_single_version(record, id): convert.record_to_doc "
                            "on the record with filing_status single and no spouse"}
        build["document_body"] = json.loads(json.dumps(doc.body))
        e.update(build=build, mapping=m, status="pending")
    except cv.ConvertRefused as err:
        e.update(build={"kind": "refused"}, status="refused", error=str(err))
    return e


def pilot_entries() -> list[dict]:
    rows = catalog.spec_manifest()
    spec = cm.PILOT_SPEC
    row = rows.get(spec, {})
    return [_entry(spec, k, arm, row) for arm in cm.ARM_ORDER for k in cm.PILOT_DRAWS]


def _status_in_out(cid: str):
    path = os.path.join(OUT, f"{cid}.json")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f).get("status")


def full_m1_ok() -> set[str]:
    """(full grid) The full grid's M1 records whose setup result in out/ is ok."""
    return {c for c in cm.full_m1_ids() if _status_in_out(c) == "ok"}


def full_entries() -> list[dict]:
    """(full grid) M1 r0-r7 of the 11 specs, single versions r0-r3, and the survivor arms of the M1 records that
    are ok so far (an arm is listed once its M1 result is in out/). Each entry carries grid_step "full"."""
    rows = catalog.spec_manifest()
    ids = cm.full_m1_ids() + cm.full_single_ids() + cm.full_arm_ids(full_m1_ok())
    out = []
    for cid in ids:
        rid, arm = cm.split_case_id(cid)
        spec, k = rid.rsplit("_r", 1)
        e = _entry(spec, int(k), arm, rows.get(spec, {}))
        e["grid_step"] = "full"
        out.append(e)
    return out


def entries() -> list[dict]:
    """The pilot entries, then the full grid's (grid_step "full")."""
    return pilot_entries() + full_entries()


def assemble(es: list[dict]) -> dict:
    import owlplanner

    cases_ = []
    for e in es:
        path = os.path.join(OUT, f"{e['id']}.json")
        if e["status"] == "pending" and os.path.exists(path):
            with open(path) as f:
                r = json.load(f)
            e = {**e, **{k: v for k, v in r.items() if k != "id"}}
        cases_.append(e)
    counts, counts_full = {}, {}
    for c in cases_:
        counts.setdefault(c["arm"], {}).setdefault(c["status"], 0)
        counts[c["arm"]][c["status"]] += 1
        if c.get("grid_step") == "full":  # (full grid)
            counts_full.setdefault(c["arm"], {}).setdefault(c["status"], 0)
            counts_full[c["arm"]][c["status"]] += 1
    m = {
        "built": date.today().isoformat(),
        "plan_start_year": 2026,
        "owl": owlplanner.__version__,
        "married_rev": MARRIED_REV,
        "mapping": cv.MAPPING_ID,
        "ss_option": cv.SS_OPTION,
        "draws_per_spec": cm.DRAWS,
        "seed_rule": "zlib.crc32(spec.encode())",
        "pilot": {"spec": cm.PILOT_SPEC, "draws": list(cm.PILOT_DRAWS), "arms": list(cm.ARM_ORDER),
                  "note": "owner's override of design F.1: IV-1 r0-r7 only (BU-4 goes to the full married grid)"},
        "full_grid": {"specs": list(cm.FULL_SPECS), "m1_draws": list(cm.FULL_DRAWS),
                      "single_version_draws": list(cm.FULL_SINGLE_DRAWS),
                      "survivor_arms": list(cm.FULL_SURVIVOR_ARMS), "s2_in_full": cm.FULL_S2_SPEC,
                      "note": "entries with grid_step 'full': M1 r0-r7 of the 11 other specs, single versions "
                              "r0-r3, survivor arms S2/S2-60/S1 only on records whose M1 setup is ok (S2 runs in "
                              "full on BU-4, base scenario only elsewhere; S2-60 and S1 base scenario only); "
                              "no xmax167",
                      "counts": counts_full},
        "arms": {a: {**cm.ARMS[a], "note": cm.ARM_NOTE[a]} for a in cm.ARM_ORDER},
        "draws_verified_against": os.path.relpath(cm.MAP_DRAWS, MARRIED),
        "date_pin": grid.DATE_PIN,
        "single_manifest": "manifest_single.json (broad/cases/manifest.json, verbatim)",
        "status_meaning": {
            "pending": "built (document stored), not solved yet",
            "ok": "built, Owl solved the optimized and base plans, and the replay (Tier 1) accepts both plans",
            "unsupported": "built and solved, but the replay refuses the plan (reason in error)",
            "owl_failed": "Owl could not solve it at the need under the base scenario (error kept; "
                          "max_spending_probe gives what Owl can fund)",
            "refused": "the converter refused the record (reason in error)",
            "crashed": "the setup raised an unexpected error (traceback kept)",
        },
        "counts": counts,
        "cases": cases_,
    }
    with open(MANIFEST + ".tmp", "w") as f:
        json.dump(m, f, indent=1, default=catalog.jsonable)
    os.replace(MANIFEST + ".tmp", MANIFEST)
    return m


# ------------------------------------------------------------------------------ one case


def _r(x, d=2):
    return None if x is None else round(float(x), d)


def plan_summary(a: dict, xmax: float | None) -> dict:
    """Owl's plan from the cached plan arrays (household sums, plus per-person columns)."""
    N = a["N_n"]
    x = a["x_in"][:, :N].sum(0)
    w = a["w_ijn"][:, :, :N].sum(0)
    conv_years = [int(a["year_n"][n]) for n in range(N) if x[n] > 1.0]
    cap = a["M_n"][:N] + a["other_medical_n"][:N]
    return {
        "objective_value": _r(a["objective_value"]), "gap": a["gap"], "convergence": a["convergence"],
        "bequest_today": _r(a["bequest"]), "first_year_spending_today": _r(a["g0"]),
        "first_year_conversion": _r(x[0]), "total_conversions_nominal": _r(x.sum()),
        "converts": bool(conv_years), "conversion_years": [conv_years[0], conv_years[-1]] if conv_years else None,
        "n_conversion_years": len(conv_years),
        "conversion_cap_years": int(np.sum(x > (xmax or np.inf) - 1.0)) if xmax else 0,
        "first_year_withdrawals": {acc: _r(w[j, 0]) for j, acc in enumerate(("taxable", "tax_deferred", "roth", "hsa"))},
        "hsa_withdrawals_total_nominal": _r(w[3].sum()),
        "hsa_years_at_medical_cap": int(np.sum((w[3] > 1.0) & (w[3] >= cap - 1.0))),
        "medicare_first_year_nominal": _r(a["M_n"][0]),
        "per_person": {
            "conversions_total_nominal": [_r(v) for v in a["x_in"][:, :N].sum(1)],
            "withdrawals_total_nominal": [_r(v) for v in a["w_ijn"][:, :, :N].sum((1, 2))],
            "deposits_total_nominal": [_r(v) for v in a["d_in"][:, :N].sum(1)],
            "balance_max_nominal": [_r(v) for v in a["b_ijn"][:, :, :N].sum(1).max(1)],
        },
    }


def facts(rs, a: dict) -> dict:
    N = a["N_n"]
    y0 = int(a["year_n"][0])
    zeta = a["zeta_in"][:, :N]
    months = a["medicare_months_in"]
    opts = rs.core._options()
    first_pay = [int(a["year_n"][int(np.argmax(zeta[i] > 0))]) if (zeta[i] > 0).any() else None
                 for i in range(a["N_i"])]
    med = [int(a["year_n"][int(np.argmax(months[i] > 0))]) if (months[i] > 0).any() else None
           for i in range(a["N_i"])]
    return {
        "plan_first_year": y0, "plan_last_year": int(a["year_n"][N - 1]), "horizon_years": N,
        "people": a["N_i"], "birth_years": [int(v) for v in a["yobs"]],
        "ages_first_year": [y0 - int(v) for v in a["yobs"]],
        "horizons": [int(v) for v in a["horizons"]], "n_d": a["n_d"], "i_d": a["i_d"], "i_s": a["i_s"],
        "survivor_years": N - min(a["n_d"], N), "eta": a["eta"], "chi": a["chi"],
        "phi_j": [float(v) for v in a["phi_j"]],
        "filing_status_first_last": [int(a["filing_status_n"][0]), int(a["filing_status_n"][-1])],
        "objective": rs.core.case.objective, "net_spending_option_k": opts.get("netSpending"),
        "max_roth_conversion_k": opts.get("maxRothConversion"),
        "balances_start": [[round(float(v)) for v in a["beta_ij"][i]] for i in range(a["N_i"])],
        "ss_claim_ages": [float(v) for v in a["ss_ages"]], "ss_pias": [float(v) for v in a["ss_pias"]],
        "ss_first_payment_year": first_pay, "medicare_first_year": med,
        "stock_share_first_year": round(float(a["alpha_ijkn"][0, 0, 0, 0]), 3),
    }


def max_spending_probe(cid: str) -> dict:
    """One maxSpending solve, unpinned, under the BASE scenario (as broad's run_cases does)."""
    import cases
    from analyst_agent.counterfactual import BASE, SolveFailed
    from analyst_agent.engines.base import CannotRepresent
    from analyst_agent.engines.owl import market
    from analyst_agent.engines.owl.core import OwlCore

    core = OwlCore(cases.check_supported(cases.get_doc(cid)), "married")
    t = time.perf_counter()
    try:
        ms = core.solve(core.build(market.owl_library().resolve(BASE)), objective="maxSpending", netSpending=None)
        out = {"ok": True, "first_year_spending_today": round(ms.objective_value, 2),
               "share_of_need": round(ms.objective_value / core.target(), 4)}
    except (SolveFailed, CannotRepresent) as err:
        out = {"ok": False, "error": f"{type(err).__name__}: {err}"}
    out["wall_s"] = round(time.perf_counter() - t, 2)
    return out


def solve_case(cid: str) -> dict:
    import cases

    pin = grid.pin_date(cases)
    out = {"id": cid, "date_pin": pin, "married_rev": MARRIED_REV}
    t0 = time.perf_counter()
    with grid.cpu_lock(f"married setup {cid}"):
        try:
            rs = cases.load_run_setup(cid)
        except cases.Excluded as err:
            out.update(status=err.status, error=str(err))
            if err.status == "owl_failed":
                out["max_spending_probe"] = max_spending_probe(cid)
            out["wall_s"] = round(time.perf_counter() - t0, 2)
            return out
    out["setup"] = {"built": not rs.from_cache, "cache_file": os.path.relpath(
        os.path.join(cases.CACHE, f"{cid}.pkl"), MARRIED), "key": (rs.meta or {}).get("key"),
        "doc_hash": rs.doc_hash, "target": rs.target, "horizon": rs.horizon, "year0": rs.year0}
    xmax = None if not np.isfinite(rs.xmax) else rs.xmax
    out["xmax_nominal"] = xmax
    out["facts"] = facts(rs, rs.plan_arrays["optimized"])
    out["owl"] = {w: plan_summary(rs.plan_arrays[w], xmax) for w in ("optimized", "base")}
    o, b = rs.plan_arrays["optimized"]["objective_value"], rs.plan_arrays["base"]["objective_value"]
    out["owl"]["optimized_minus_base_pct"] = round(100 * (o / b - 1), 3) if abs(b) > 1 else None
    out["owl"]["optimized_below_base_beyond_gap"] = bool(
        o < b * (1 - max(rs.plan_arrays["optimized"]["gap"], rs.plan_arrays["base"]["gap"])))
    out["plan_info"] = rs.plan_info
    out["status"] = "ok"
    out["wall_s"] = round(time.perf_counter() - t0, 2)
    return out


def order(arg: str) -> list[str]:
    if arg == "full_m1":  # (full grid) the feasibility phase
        return cm.full_m1_ids()
    if arg == "full_single":
        return cm.full_single_ids()
    if arg == "full_arms":
        return cm.full_arm_ids(full_m1_ok())
    m1 = [cm.case_id(cm.record_id(cm.PILOT_SPEC, k)) for k in cm.PILOT_DRAWS]
    first = "IV-1_r2"  # the hardest record (funded ratio 0.69): feasibility first (design F.2 step 5)
    m1 = [first] + [c for c in m1 if c != first]
    arms = [cm.case_id(cm.record_id(cm.PILOT_SPEC, k), a) for a in cm.ARM_ORDER[1:] for k in cm.PILOT_DRAWS]
    if arg == "m1":
        return m1
    if arg == "arms":
        return arms
    if arg == "all":
        return m1 + arms
    return arg.split(",")


def main(argv):
    os.makedirs(OUT, exist_ok=True)
    es = entries()
    if "--build" in argv or not os.path.exists(MANIFEST):
        m = assemble(es)
        grid.log(f"married manifest: {len(es)} cases, counts {json.dumps(m['counts'])}")
    if "--solve" in argv:
        import load  # married/cases/load.py: re-read the manifest after each case

        ids = order(argv[argv.index("--solve") + 1])
        force = "--force" in argv
        grid.log(f"married setups: {len(ids)} cases ({','.join(ids[:3])}...), force={force}")
        for cid in ids:
            path = os.path.join(OUT, f"{cid}.json")
            if os.path.exists(path) and not force:
                with open(path) as f:
                    if json.load(f).get("status") in FINAL:
                        continue
            try:
                r = solve_case(cid)
            except Exception as err:  # noqa: BLE001  keep going; the error is the result
                r = {"id": cid, "status": "crashed", "error": f"{type(err).__name__}: {err}",
                     "traceback": traceback.format_exc()}
            with open(path + ".tmp", "w") as f:
                json.dump(r, f, indent=1, default=catalog.jsonable)
            os.replace(path + ".tmp", path)
            o = r.get("owl", {})
            grid.log(f"married setup {cid:<20} {r['status']:<11} {r.get('wall_s', '-')}s "
                     f"opt={o.get('optimized', {}).get('objective_value')} "
                     f"conv1={o.get('optimized', {}).get('first_year_conversion')} "
                     f"base={o.get('base', {}).get('objective_value')} "
                     f"probe={r.get('max_spending_probe', {}).get('share_of_need')} {r.get('error', '')[:160]}")
            assemble(es)
            load.clear()
            sys.modules.get("married_cases_load") and sys.modules["married_cases_load"].clear()
    if "--assemble" in argv:
        m = assemble(es)
        print(json.dumps(m["counts"]))


if __name__ == "__main__":
    main(sys.argv[1:])
