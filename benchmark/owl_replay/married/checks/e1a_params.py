"""Check E1 (a) (married/design.md E): params_from_plan of the married copy gives back the broad module's Params on
every single plan, field by field, and the single setups reproduce.

For each of the 52 single cases of the broad run (status ok in the broad manifest), under the CPU lock and the date
pin: a fresh cases.Setup (Owl's plan solves, Owl as committed: settle the optimized plan, solve the base plan with
zero conversions pinned), then for both plans on the same solved plan object:
1. broad/rules/replay_base.params_from_plan and married/rules/replay_base.params_from_plan, the two modules loaded
   under distinct names (importlib.util.spec_from_file_location, as broad/topup/checks/a_v0_regression.py):
   every field of the broad Params is np.array_equal (NaN equal; dtype and shape equal) in the married Params, and
   the married-only fields (yob2, I, n_d, i_d, i_s, horizons, holder, rmd_on, b_plan, d_plan) are None;
2. broad rules.rule_params and married rules.rule_params on the same plan: every broad RuleParams field equal
   (the married RuleParams' new fields are extra);
3. reproduction: the fresh married RuleParams equal the cached ones (the broad setup cache, copied) in every
   broad field, so the plan facts written aside belong to the plan the replay cells use (tau_exp: the cache,
   built before the 2026-12-06 fix, has None and scenario_inputs fills the BASE means; the fresh plan's own
   rates must equal that fill within 1e-15, Owl's float round-off of the same means);
4. the plan-extra sidecar rules/out/plan_extra/<case>.pkl (G_n, e_n, MAGI_n, M_n, n_d, conversions before
   year 0, under the setup cache key) is written for cases.attach_extras.
Output: checks/out/e1a_params.json. usage: python e1a_params.py [case,case,...]
"""

import dataclasses
import importlib.util
import sys
import time

import mcommon as mc
import numpy as np

import grid  # married/run/grid.py
import cases
import replay_base as rb
import rules

B_RULES = f"{mc.S}/replay_scope/broad/rules"


def load_broad():
    """broad replay_base and rules under distinct names; broad rules binds the broad replay_base."""
    spec = importlib.util.spec_from_file_location("broad_replay_base", f"{B_RULES}/replay_base.py")
    brb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(brb)
    saved = sys.modules.get("replay_base")
    sys.modules["replay_base"] = brb
    try:
        spec = importlib.util.spec_from_file_location("broad_rules", f"{B_RULES}/rules.py")
        brules = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(brules)
    finally:
        sys.modules["replay_base"] = saved
    assert brules.rb is brb and rules.rb is rb and brb is not rb
    return brb, brules


def same(a, b):
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, (int, float, bool, str, np.integer, np.floating, np.bool_)):
        return type(a) is type(b) and (a == b or (a != a and b != b))
    a, b = np.asarray(a), np.asarray(b)
    if a.shape != b.shape or a.dtype != b.dtype:
        return False
    if a.dtype.kind == "f":
        return bool(np.array_equal(a, b, equal_nan=True))
    return bool(np.array_equal(a, b))


def compare_fields(new, old, names):
    return [k for k in names if not same(getattr(new, k), getattr(old, k))]


def tau_exp_check(Rm, Rc):
    """A setup cached before the 2026-12-06 fix has tau_exp None, and cases.scenario_inputs fills it with the
    BASE scenario's means: the fresh plan's own rates must equal that fill."""
    if Rc.tau_exp is not None:
        return [] if same(Rm.tau_exp, Rc.tau_exp) else ["tau_exp"]
    from analyst_agent.counterfactual import BASE
    from analyst_agent.engines.owl import market

    means = np.array([market.owl_library().resolve(BASE).assumptions[k] for k in market.MEAN_KEYS], float)
    # Owl's tau_kn holds the same means up to float round-off (about 3e-18): equal within 1e-15
    d = float(np.max(np.abs(Rm.tau_exp - np.tile(means, (Rm.P.N, 1)))))
    return [] if d <= 1e-15 else [f"tau_exp (against the BASE fill, max diff {d:.3g})"]


def main(argv):
    brb, brules = load_broad()
    ids = argv[0].split(",") if argv else list(grid.single_ok_cases())
    married_only = ("yob2", "I", "n_d", "i_d", "i_s", "horizons", "holder", "rmd_on", "b_plan", "d_plan")
    p_fields = [f.name for f in dataclasses.fields(brb.Params)]
    r_fields = [f.name for f in dataclasses.fields(brules.RuleParams) if f.name != "P"]
    rows = []
    t0 = time.perf_counter()
    with grid.cpu_lock("married E1a fresh single setups"):
        for cid in ids:
            t = time.perf_counter()
            rs = cases.load_run_setup(cid, require_cache=True)  # (audit round 1)
            assert rs.from_cache, f"{cid}: cached setup not found"
            key, arm = cases.setup_key(cid)
            assert arm is None, cid
            s = cases.Setup(cid)
            xo = cases.xmax_option(s.core)
            row = {"case": cid, "solve_s": round(time.perf_counter() - t, 2)}
            plans = {}
            for w in ("optimized", "base"):
                plan = s.plan(w)[1]
                plans[w] = plan
                Pb = brb.params_from_plan(plan, s.target)
                Pm = rb.params_from_plan(plan, s.target)
                Rb = brules.rule_params(plan, s.target, xo)
                Rm = rules.rule_params(plan, s.target, xo)
                Rc = rs.R[w]
                row[w] = {
                    "params_fields": len(p_fields),
                    "params_mismatch": compare_fields(Pm, Pb, p_fields),
                    "married_only_not_none": [k for k in married_only if getattr(Pm, k) is not None],
                    "ruleparams_mismatch": compare_fields(Rm, Rb, r_fields)
                    + [f"P.{k}" for k in compare_fields(Rm.P, Rb.P, p_fields)],
                    "fresh_vs_cached_mismatch": compare_fields(Rm, Rc, [k for k in r_fields if k != "tau_exp"])
                    + [f"P.{k}" for k in compare_fields(Rm.P, Rc.P, p_fields)] + tau_exp_check(Rm, Rc),
                    "target_equal": float(s.target) == float(rs.target),
                }
            path = cases.write_plan_extra(cid, key, plans)
            row["sidecar"] = path.rsplit("/", 1)[-1]
            rows.append(row)
            bad = {w: {k: v for k, v in row[w].items() if isinstance(v, list) and v} for w in ("optimized", "base")}
            print(cid, row["solve_s"], "s", bad if any(bad.values()) else "identical", flush=True)
    summ = {
        "cases": len(rows),
        "plans": 2 * len(rows),
        "params_fields_compared": len(p_fields),
        "plans_params_mismatch": sum(bool(r[w]["params_mismatch"]) for r in rows for w in ("optimized", "base")),
        "plans_married_fields_set": sum(bool(r[w]["married_only_not_none"]) for r in rows for w in ("optimized", "base")),
        "plans_ruleparams_mismatch": sum(bool(r[w]["ruleparams_mismatch"]) for r in rows for w in ("optimized", "base")),
        "plans_fresh_vs_cached_mismatch": sum(bool(r[w]["fresh_vs_cached_mismatch"])
                                              for r in rows for w in ("optimized", "base")),
        "targets_equal": all(r[w]["target_equal"] for r in rows for w in ("optimized", "base")),
    }
    ok = (summ["plans_params_mismatch"] == 0 and summ["plans_married_fields_set"] == 0
          and summ["plans_ruleparams_mismatch"] == 0)
    out = {"check": "E1a", "ok": ok, "date_pin": mc.DATE_PIN,
           "note": "ok gates on items 1-2 (the modules); item 3 (fresh solve against the cached setup) says whether "
                   "the plan facts in the sidecar belong to the cached plans; it is reported, and a mismatch is "
                   "flagged for the cases concerned",
           "summary": summ, "wall_s": round(time.perf_counter() - t0, 1), "rows": rows}
    print(summ, "ok:", ok, "->", mc.jdump(out, "e1a_params.json"))


if __name__ == "__main__":
    main(sys.argv[1:])
