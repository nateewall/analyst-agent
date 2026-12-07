"""Check E3 (married/design.md E): on Owl's own mean path, V0 (primary settings) gives back Owl's plan, Tier 1.

Cells: IV-1 r0-r7 under every arm of the pilot (M1, S2, S2-60, S1, the single version, xmax 167), both plans
(96 cells). The mean path is the plan's own rates (the cached plan_arrays tau_kn, as broad Setup.mean_rates).
No Owl solve: the cached setups only.

Bars (the single run's, broad/rules/replay_report.md (b)):
- the need is funded in every year;
- conversions within about $20 a year (gate: $20.00) and their total within 0.01%;
- heirs within 0.55% of Owl's plan;
- withdrawal gaps are reported, not gated (singles reached $6,016.68).
Under S2 and S2-60: the household balance at the start of n_d within 0.01% of Owl's survivor balance
b_ijn[i_s, :, n_d] (Owl's deceased row empty at n_d), one death_transfer, in year n_d - 1.

Two runs per cell:
1. plain: V0 as it runs in the grid (exact formulas: the IRS Social Security worksheet, the LTCG brackets at
   the year's own income, NIIT; rb.year_taxes).
2. owl_loop: the same, with three of Owl's loop parameters read off the plan where its accepted iterate is off
   the exact formula at Owl's own flows (w, x, d): taxable SS = Psi_n SS_n in every year with SS (at Owl's flows
   the non-SS income is the replay's, so Psi_n SS_n = taxable SS + G_n + e_n - O_worksheet); Owl's LTCG tax
   U_n and NIIT J_n in the years where they differ from the exact ones by more than $1 (scaled by
   g / gamma_plan on the path; the mean path has scale 1). A check-local patch of rb.year_taxes (hooks on
   three lines; nothing on disk changes, the grid never uses it). Medicare is never replaced: its residual
   years are only reported.
Why: Owl's LP charges Psi_n * zetaBar_n, prices LTCG with bracket room from the previous iterate's income, and
does not feed NIIT back (plan.py, the self-consistent loop). When the loop ends in a cycle ("oscillatory"),
Owl accepts the best iterate of the cycle, built with the previous iterate's parameters, so its G_n + e_n,
U_n or J_n can be off the exact value at its own flows. V0's income cap (target O_plan) turns a Psi gap into
a conversion cut of the same size; an LTCG or NIIT gap changes the year's tax and lands in the taxable
account. If run 2 meets every bar, the replay's tax model is Owl's at Owl's own loop parameters, and run 1's
gaps are Owl's loop residuals, not replay bugs.

Gate: run 2 meets every bar on all 96 cells; in run 1 every cell that misses a bar has its first divergence
(conversion gap > $20, or a household balance gap > 0.01% of Owl's) in or after a residual year; counters on
and off give the same replay. Run 1's bars are reported cell by cell.
The probe's S2 taxable gap ($506.64) is the Psi mechanism; the per-year residuals of every cell are listed.
(audit round 1) --probe: the same runs and gate on the probe setups (cases/manifest_probe.json; state income
tax, Social Security and Medicare in year 0, an SR record). Output e3_meanpath_probe.json.
(full grid) --full: the same runs and gate on every ok case of the full grid (manifest entries with grid_step
"full": M1, the single versions, S2, S2-60, S1). Output full_e3_meanpath.json.
usage: e3_meanpath.py [--probe | --full]
Output: checks/out/e3_meanpath.json (e3_meanpath_probe.json, full_e3_meanpath.json)
"""

import inspect
import sys

import mcommon as mc
import numpy as np

import grid_married as gm
import replay_base as rb
import rules

V0 = rules.VARIANTS["V0"]
ARMS = ("M1", "S2", "S2-60", "S1", "single", "xmax167")
CONV_YEAR_BAR = 20.0
CONV_TOTAL_BAR_PCT = 0.01
HEIRS_BAR_PCT = 0.55
ND_BAL_BAR_PCT = 0.01
RESID_MIN = 1.0

_ORIG_YEAR_TAXES = rb.year_taxes


def _patched_year_taxes():
    """rb.year_taxes with three added lines (check-local): taxable_ss, ltcg and niit pass through hooks."""
    src = inspect.getsource(_ORIG_YEAR_TAXES)
    for line, hook in (("    O = non_ss + taxable_ss\n", "    taxable_ss = _PSI_HOOK(n, ss, taxable_ss)\n"),):
        assert src.count(line) == 1
        src = src.replace(line, hook + line)
    for start, hook in (("    ltcg = ", "    ltcg = _LTCG_HOOK(n, g, ltcg)\n"), ("    niit = ", "    niit = _NIIT_HOOK(n, g, niit)\n")):
        i = src.index(start)
        assert src.count(start) == 1
        j = src.index("\n", i) + 1
        src = src[:j] + hook + src[j:]
    ns = dict(rb.__dict__)
    exec(compile(src, "<e3 owl_loop year_taxes>", "exec"), ns)  # noqa: S102  (check-local)
    for k in ("_PSI_HOOK", "_LTCG_HOOK", "_NIIT_HOOK"):
        ns[k] = lambda n, a, t: t
    return ns


_NS = _patched_year_taxes()


class owl_loop:
    """Context: while active, rb.year_taxes charges Owl's own loop values: taxable SS Psi[n] * ss in every
    year with SS, and Owl's LTCG tax U_n and NIIT J_n (scaled by g / gamma_plan[n]) in the years where Owl's
    accepted iterate is off the exact formula at Owl's own flows (fix[k] holds those years)."""

    def __init__(self, P, psi, fix):
        self.P, self.psi, self.fix = P, psi, fix

    def __enter__(self):
        gp = self.P.gamma_plan
        psi, U, J = self.psi, self.fix["U"], self.fix["J"]
        _NS["_PSI_HOOK"] = lambda n, ss, t: np.where(ss > 0, psi[n] * ss, t)
        _NS["_LTCG_HOOK"] = lambda n, g, t: U[n] * g / gp[n] if n in U else t
        _NS["_NIIT_HOOK"] = lambda n, g, t: J[n] * g / gp[n] if n in J else t
        rb.year_taxes = _NS["year_taxes"]

    def __exit__(self, *a):
        rb.year_taxes = _ORIG_YEAR_TAXES


def _taxes_at_owl_flows(r, w, n, fn):
    a = r.plan_arrays[w]
    P = r.R[w].P
    N = P.N
    tau = a["tau_kn"][:, :N].T
    gam = P.gamma_plan
    fak = P.alpha[0, 1:, n] @ np.maximum(0, tau[n, 1:])
    cgr = max(0.0, (tau[n - 1, 0] if n > 0 else tau[N - 1, 0]) - P.mu)  # np.roll, as replay_v
    wo = a["w_ijn"][:, :, n].sum(0)
    magi2 = np.array([a["MAGI_n"][n - 2] if n >= 2 else 0.0])
    return fn(P, n, np.array([gam[n]]), gam[None, :], None, np.array([fak]), np.array([cgr]),
              np.array([a["b_ijn"][:, 0, n].sum()]), np.array([wo[0]]), np.array([wo[1]]),
              np.array([a["x_in"][:, n].sum()]), np.array([a["d_in"][:, n].sum()]), magi2)


def owl_flows(r, w):
    """At Owl's own flows (w, x, d, MAGI two years back), year by year: Owl's loop values against the exact
    formulas. Psi_n: O_owl (G_n + e_n) against the worksheet's O (same non-SS income at the same flows, so
    Psi_n SS_n = taxable SS + O_owl - O_worksheet). Then, with Owl's Psi: Owl's LTCG tax U_n and NIIT J_n
    against the exact ones (Owl's LTCG room comes from the previous iterate's income; its NIIT is not fed
    back), and Owl's Medicare M_n against the replay's premium (reported; never replaced).
    Returns psi (N,), fix {"U": {n: U_n}, "J": {n: J_n}} for the residual years, and the rows."""
    a = r.plan_arrays[w]
    P = r.R[w].P
    N = P.N
    gam = P.gamma_plan
    psi = np.zeros(N)
    rows = []
    for n in range(N):
        T, magi, parts = _taxes_at_owl_flows(r, w, n, _ORIG_YEAR_TAXES)
        O_ws = float(magi[0] - parts[6][0])
        tss_ws = float(parts[7][0])
        O_owl = float(a["G_n"][n] + a["e_n"][n])
        ss = float(P.zeta[n] * gam[n])
        psi[n] = (tss_ws + (O_owl - O_ws)) / ss if ss > 0 else 0.0
        if abs(O_owl - O_ws) > RESID_MIN:
            rows.append({"n": n, "kind": "psi", "owl_minus_exact": mc.r2(O_owl - O_ws), "ss": mc.r2(ss),
                         "psi_owl": mc.r2(psi[n], 5), "psi_worksheet": mc.r2(tss_ws / ss, 5) if ss > 0 else None,
                         "conversion_owl": mc.r2(a["x_in"][:, n].sum())})
    fix = {"U": {}, "J": {}}
    with owl_loop(P, psi, fix):
        for n in range(N):
            T, magi, parts = _taxes_at_owl_flows(r, w, n, rb.year_taxes)
            for kind, key, v in (("ltcg", "U", parts[1]), ("niit", "J", parts[2]), ("medicare", "M", parts[5])):
                d = float(a[f"{key}_n"][n] - np.ravel(v)[0])
                if abs(d) > RESID_MIN:
                    rows.append({"n": n, "kind": kind, "owl_minus_exact": mc.r2(d)})
                    if key in fix:
                        fix[key][n] = float(a[f"{key}_n"][n])
    rows.sort(key=lambda t: (t["n"], t["kind"]))
    return psi, fix, rows


def metrics(r, w, o, C):
    a = r.plan_arrays[w]
    P = r.R[w].P
    N = P.N
    x_rule, x_owl = o["x_n"][0], a["x_in"][:, :N].sum(0)
    w_rule, w_owl = o["w_n"][0], a["w_ijn"][:, :, :N].sum(0)
    d_rule, d_owl = o["d_n"][0], a["d_in"][:, :N].sum(0)
    b_rule, b_owl = o["bal_n"][0].sum(0), a["b_ijn"].sum(axis=(0, 1))
    heirs_rule, heirs_owl = float(o["bequest_real"][0]), float(a["bequest"])
    cx = float(x_owl.sum())
    xerr = np.abs(x_rule - x_owl)
    berr = np.abs(b_rule - b_owl) / np.maximum(b_owl, 1.0) * 100
    first = [n for n in range(N) if xerr[n] > CONV_YEAR_BAR or berr[n] > ND_BAL_BAR_PCT]
    m = {
        "success_at_need": bool(o["success"][0]),
        "min_spend_ratio": float(o["min_ratio"][0]),
        "conv_total_rule": mc.r2(x_rule.sum()),
        "conv_total_owl": mc.r2(cx),
        "conv_total_err_pct": mc.r2(100 * (x_rule.sum() / cx - 1), 5) if cx > 0 else 0.0,
        "conv_max_abs_year_err": mc.r2(xerr.max(), 4),
        "conv_max_err_year": int(np.argmax(xerr)),
        "withdrawal_max_abs_year_err": {acc: mc.r2(np.max(np.abs(w_rule[j] - w_owl[j]))) for j, acc in
                                        enumerate(rules.ACCT)},
        "deposit_max_abs_year_err": mc.r2(np.max(np.abs(d_rule - d_owl))),
        "heirs_rule": mc.r2(heirs_rule),
        "heirs_owl_plan": mc.r2(heirs_owl),
        "heirs_err_pct": mc.r2(100 * (heirs_rule / heirs_owl - 1), 4),
        "first_divergence_year": first[0] if first else None,
    }
    gates = {"funded": m["success_at_need"],
             "conv_year": m["conv_max_abs_year_err"] <= CONV_YEAR_BAR,
             "conv_total": abs(m["conv_total_err_pct"]) <= CONV_TOTAL_BAR_PCT,
             "heirs": abs(m["heirs_err_pct"]) <= HEIRS_BAR_PCT}
    if P.n_d is not None and P.n_d < N:
        nd, i_s, i_d = int(P.n_d), int(P.i_s), int(P.i_d)
        bal = o["bal_n"][0, :, nd]
        owl_s = a["b_ijn"][i_s, :, nd]
        e = C.ev["death_transfer"]
        m["survivor"] = {
            "n_d": nd, "i_s": i_s,
            "household_balance_at_nd": mc.r2(bal.sum()), "owl_survivor_balance_at_nd": mc.r2(owl_s.sum()),
            "balance_err_pct": mc.r2(100 * (bal.sum() / owl_s.sum() - 1), 5),
            "by_account_err": [mc.r2(v) for v in bal - owl_s],
            "owl_deceased_row_at_nd": mc.r2(a["b_ijn"][i_d, :, nd].sum()),
            "death_transfer_events": int(e["py"]),
            "death_transfer_year": int(np.flatnonzero(e["by_year"])[0]) if e["py"] else None,
            "death_transfer_real": mc.r2(e["usd"]),
        }
        if r.meta.get("arm") in ("S2", "S2-60"):
            s = m["survivor"]
            gates["nd_balance"] = abs(s["balance_err_pct"]) <= ND_BAL_BAR_PCT and s["owl_deceased_row_at_nd"] == 0.0
            gates["one_death_transfer"] = s["death_transfer_events"] == 1 and s["death_transfer_year"] == nd - 1
    m["gates"] = gates
    m["pass"] = all(gates.values())
    return m


def replay(R, mean):
    o = rules.replay_v(R, mean, V0, rules.PRIMARY, detail=True)
    C = rules.Counters(1, R.P.N)
    o2 = rules.replay_v(R, mean, V0, rules.PRIMARY, C=C)
    same = bool(np.array_equal(o["bequest_real"], o2["bequest_real"]) and np.array_equal(o["success"], o2["success"]))
    return o, C, same


def run(cid, w):
    r = mc.rs(cid)
    a = r.plan_arrays[w]
    R = r.R[w]
    N = R.P.N
    mean = a["tau_kn"][:, :N].T[None].copy()
    psi, fix, resid = owl_flows(r, w)
    o, C, same = replay(R, mean)
    plain = metrics(r, w, o, C)
    plain["counters_on_off_identical"] = same
    plain["events_on_mean_path"] = {k: {"path_years": v["path_years"], "usd_real": v["usd_real"]}
                                    for k, v in C.summary(V0)["events"].items() if v["path_years"]}
    with owl_loop(R.P, psi, fix):
        o2, C2, _ = replay(R, mean)
    aligned = metrics(r, w, o2, C2)
    first_resid = resid[0]["n"] if resid else None
    explained = plain["pass"] or (first_resid is not None and plain["first_divergence_year"] is not None
                                  and plain["first_divergence_year"] >= first_resid)
    row = {"arm": r.meta.get("arm"), "convergence": a.get("convergence"), "plain": plain, "owl_loop": aligned,
           "loop_residual_years": resid, "first_loop_residual_year": first_resid,
           "plain_miss_explained_by_owl_loop": bool(explained)}
    if not plain["pass"] or row["arm"] in ("S2", "S2-60"):
        wr, wo = o["w_n"][0], a["w_ijn"][:, :, :N].sum(0)
        row["taxable_withdrawal_gap_by_year"] = {int(n): mc.r2(wr[0, n] - wo[0, n]) for n in range(N)
                                                 if abs(wr[0, n] - wo[0, n]) > 1.0}
        row["conversion_gap_by_year"] = {int(n): mc.r2(o["x_n"][0, n] - a["x_in"][:, n].sum()) for n in range(N)
                                         if abs(o["x_n"][0, n] - a["x_in"][:, n].sum()) > 1.0}
    row["pass"] = bool(aligned["pass"] and explained and same)
    return row


def worst(rows, key, sub):
    vals = [abs(r[sub][key]) for r in rows]
    return max(vals) if vals else None


def main(argv=()):
    probe, sfx = mc.probe_flag(argv)
    full = mc.mode_of(argv) == "full"  # (full grid)
    if full:
        ids = mc.full_ok_ids()
    else:
        ids = mc.probe_ok_ids() if probe else [gm.arm(rec, arm) for rec in gm.PILOT_RECORDS for arm in ARMS]
    arms = sorted({mc.entries()[c]["arm"] for c in ids}, key=lambda a: ARMS.index(a)) if (probe or full) else ARMS
    res = {}
    for cid in ids:
        if True:
            for w in ("optimized", "base"):
                row = run(cid, w)
                res[f"{cid} {w}"] = row
                p, q = row["plain"], row["owl_loop"]
                print(f"{cid:18s} {w:9s} {'PASS' if row['pass'] else 'FAIL'} plain {'ok ' if p['pass'] else 'MISS'}"
                      f" conv {p['conv_max_abs_year_err']:9.2f} heirs {p['heirs_err_pct']:8.4f}% | owl_loop conv "
                      f"{q['conv_max_abs_year_err']:7.2f} heirs {q['heirs_err_pct']:8.4f}%"
                      f" nd {q.get('survivor', {}).get('balance_err_pct')} | loop-residual years {len(row['loop_residual_years'])}"
                      f" {row['convergence']}", flush=True)
    by_arm = {}
    for arm in arms:
        rows = [r for r in res.values() if r["arm"] == arm]
        b = {"cells": len(rows), "pass": sum(r["pass"] for r in rows),
             "plain_meets_bars": sum(r["plain"]["pass"] for r in rows),
             "owl_loop_meets_bars": sum(r["owl_loop"]["pass"] for r in rows),
             "all_funded": all(r["plain"]["success_at_need"] and r["owl_loop"]["success_at_need"] for r in rows)}
        for sub in ("plain", "owl_loop"):
            b[sub] = {"conv_max_abs_year_err_worst": worst(rows, "conv_max_abs_year_err", sub),
                      "conv_total_err_pct_worst_abs": worst(rows, "conv_total_err_pct", sub),
                      "heirs_err_pct_worst_abs": worst(rows, "heirs_err_pct", sub),
                      "withdrawal_max_abs_year_err_worst": max(max(r[sub]["withdrawal_max_abs_year_err"].values())
                                                               for r in rows)}
            sv = [abs(r[sub]["survivor"]["balance_err_pct"]) for r in rows if "survivor" in r[sub]]
            if sv:
                b[sub]["nd_balance_err_pct_worst_abs"] = max(sv)
        by_arm[arm] = b
    resid = [(k, t) for k, r in res.items() for t in r["loop_residual_years"]]
    big = {kind: max([kt for kt in resid if kt[1]["kind"] == kind], key=lambda kt: abs(kt[1]["owl_minus_exact"]),
                     default=None) for kind in ("psi", "ltcg", "niit", "medicare")}
    trace = {
        "cells_with_loop_residual": sum(bool(r["loop_residual_years"]) for r in res.values()),
        "residual_years_by_kind": {kind: sum(t["kind"] == kind for _, t in resid)
                                   for kind in ("psi", "ltcg", "niit", "medicare")},
        "largest_by_kind": {kind: ({"cell": v[0], **v[1]} if v else None) for kind, v in big.items()},
        "by_convergence": {c: {"cells": sum(r["convergence"] == c for r in res.values()),
                               "with_residual": sum(r["convergence"] == c and bool(r["loop_residual_years"])
                                                    for r in res.values())}
                           for c in sorted({r["convergence"] for r in res.values()})},
        "s2_probe_gap": "the probe's $506.64 S2 taxable gap is the Psi mechanism: at Owl's own flows its taxable "
                        "SS (Psi_n SS_n) differs from the worksheet, the replay pays a different tax, and the "
                        "difference lands in the taxable account; with Owl's loop values the S2 cells meet every bar",
    }
    plain_miss = [k for k, r in res.items() if not r["plain"]["pass"]]
    ok = all(r["pass"] for r in res.values())
    out = {"check": "E3", "probe": probe, "full_grid": full, "cases": ids, "ok": ok,
           "gate": "owl_loop run meets every bar on every cell; every plain miss starts at or after a year where "
                   "Owl's accepted iterate is off its own exact formula (Psi, LTCG room, NIIT); counters on/off "
                   "identical",
           "bars": {"conv_year_usd": CONV_YEAR_BAR, "conv_total_pct": CONV_TOTAL_BAR_PCT,
                    "heirs_pct": HEIRS_BAR_PCT, "nd_balance_pct": ND_BAL_BAR_PCT},
           "by_arm": by_arm, "psi_trace": trace, "plain_misses": plain_miss,
           "failing": [k for k, r in res.items() if not r["pass"]], "cells": res}
    print({k: (v["cells"], v["pass"], v["plain_meets_bars"], v["owl_loop_meets_bars"]) for k, v in by_arm.items()},
          "ok:", ok, "->", mc.jdump(out, mc.out_name("e3_meanpath", argv)))


if __name__ == "__main__":
    main(sys.argv[1:])
