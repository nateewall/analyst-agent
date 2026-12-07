"""Build the Tier 2 setups (the vcases couples and their spouse-reversed versions) and write
cases/manifest_tier2.json.

Each case: Owl as committed through cases.Setup (settle on the base scenario, the base plan with no
conversions), under the CPU lock for that case only, with cases.date pinned to 2026-12-06; the solved arrays go
to rules/out/setup_cache_t2/<case>.pkl (rules/cases2.py). Resumable: a case whose Tier 2 cache is current is
read, not solved. pension_couple is refused before any solve; its document is built (no solve) to show the
reason (Owl's piBar_in nonzero).

usage: run_tier2.py [--cases a,b]      (default: every Tier 2 case, then pension_couple)
"""

import json
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
MARRIED = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(MARRIED, "run"))
sys.path.insert(0, os.path.join(MARRIED, "rules"))
os.environ["ANALYST_AGENT_ENGINES"] = "owl"
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(k, "1")

import numpy as np  # noqa: E402

import grid  # noqa: E402
import cases  # noqa: E402
import cases2  # noqa: E402

DATE_PIN = grid.pin_date(cases)
MANIFEST = os.path.join(HERE, "manifest_tier2.json")


def load_manifest():
    if os.path.exists(MANIFEST):
        with open(MANIFEST) as f:
            return json.load(f)
    return {"cases": {}}


def save_manifest(m):
    m["built"] = time.strftime("%Y-%m-%d %H:%M:%S")
    m["date_pin"] = DATE_PIN
    m["note"] = ("Tier 2 cases (rules/rules2.py): the vcases couples where both spouses hold money, and their "
                 "spouse-reversed versions (<case>@rev) for the spouse-order test. Setups solved by Owl as "
                 "committed (cases.Setup), cached in rules/out/setup_cache_t2/.")
    with open(MANIFEST + ".tmp", "w") as f:
        json.dump(m, f, indent=1, default=float)
    os.replace(MANIFEST + ".tmp", MANIFEST)


def facts(blob):
    out = {}
    for w in ("optimized", "base"):
        a = blob["plan_arrays"][w]
        N = int(a["N_n"])
        out[w] = {"bequest_real": float(a["bequest"]), "g0": float(a["g0"]), "objective_value": a["objective_value"],
                  "gap": a["gap"], "convergence": a["convergence"],
                  "conversions_by_person_nominal": [float(v) for v in np.asarray(a["x_in"])[:, :N].sum(1)],
                  "deceased_after_nd_max": (float(np.abs(np.asarray(a["b_ijn"])[int(a["i_d"]), :, int(a["n_d"]):N]).max())
                                            if int(a["n_d"]) < N else 0.0)}
    a = blob["plan_arrays"]["optimized"]
    out.update(N=int(a["N_n"]), n_d=int(a["n_d"]), i_d=int(a["i_d"]), i_s=int(a["i_s"]),
               horizons=[int(v) for v in a["horizons"]], n595=[int(v) for v in a["n595"]],
               yobs=[int(v) for v in a["yobs"]], eta=float(a["eta"]), chi=float(a["chi"]),
               phi=[float(v) for v in a["phi_j"]], beta_ij=np.asarray(a["beta_ij"]).round(2).tolist(),
               target=blob["target"], xmax=blob["xmax"], horizon=blob["horizon"], year0=blob["year0"],
               solve_s=blob.get("solve_s"), view_check=blob.get("view_check"), key=blob["key"])
    return out


def refused_entry(case_id):
    """Build the refused document (no solve) and record what Owl reads that the replay refuses."""
    e = {"status": "unsupported", "reason": cases2.REFUSED[case_id], "tier": "2"}
    try:
        from analyst_agent.engines.owl.core import OwlCore

        core = OwlCore(cases.check_supported(cases.get_doc(case_id)), "rules")
        plan = cases2.built_plan(core)
        # piBar_in is filled at solve time from pi_in (plan.py _adjustParameters); the built plan holds pi_in
        pi = np.asarray(plan.pi_in, float)
        e["evidence"] = {"pensionAmounts_monthly": [int(v) for v in plan.pensionAmounts],
                         "pi_in_first_year_paid": [int(np.flatnonzero(pi[i])[0]) if pi[i].any() else None
                                                   for i in range(pi.shape[0])],
                         "pi_in_max_nominal": float(pi.max()),
                         "note": "Owl's piBar_in (the LP's pension income) is pi_in indexed; nonzero when pi_in is"}
    except Exception as err:  # noqa: BLE001
        e["evidence_error"] = f"{type(err).__name__}: {err}"
    return e


def main(argv):
    ids = argv[argv.index("--cases") + 1].split(",") if "--cases" in argv else list(cases2.all_cases()) + list(cases2.REFUSED)
    m = load_manifest()
    for cid in ids:
        if cid in cases2.REFUSED:
            m["cases"][cid] = refused_entry(cid)
            save_manifest(m)
            grid.log(f"tier2 setup {cid}: refused ({cases2.REFUSED[cid][:60]}...)")
            continue
        blob, why = cases2.read_blob(cid)
        if blob is not None:
            m["cases"][cid] = {"status": "ok", "tier": "2", "from_cache": True, **facts(blob)}
            save_manifest(m)
            continue
        grid.log(f"tier2 setup {cid}: {why}; solving")
        t = time.perf_counter()
        try:
            with grid.cpu_lock(f"tier2 setup {cid}"):
                blob, check = cases2.build_setup2(cid)
            e = {"status": "ok", "tier": "2", "from_cache": False, **facts(blob)}
            if any(check.values()):
                e["view_check_failed"] = check
        except cases.SolveFailed as err:
            e = {"status": "owl_failed", "tier": "2", "reason": f"Owl cannot solve the plan: {err}"}
        except AssertionError as err:
            e = {"status": "unsupported", "tier": "2", "reason": f"the replay refuses this plan: {err}"}
        except Exception as err:  # noqa: BLE001
            e = {"status": "error", "tier": "2", "reason": f"{type(err).__name__}: {err}",
                 "traceback": traceback.format_exc()[-2000:]}
        e["wall_s"] = round(time.perf_counter() - t, 1)
        m["cases"][cid] = e
        save_manifest(m)
        grid.log(f"tier2 setup {cid}: {e['status']} in {e['wall_s']}s")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
