"""The yearly taxes of every MVP1 record's optimized plan, checked against Owl.

For each record, through the real engines (`owl_engines`, the pinned planning date):
the optimized plan Owl solved, and its years as the engine reports them
(`SimulateResult.yearly`, the replay on the plan's mean path). Four checks, each by tax
and by year, in today's dollars, against what Owl's solve reports:

1. **Pinned formula check.** The replay's tax formulas (`replay.params.year_taxes`) on
   Owl's own solved flows, with the values Owl's last linear program charged pinned:
   its taxable Social Security (Psi_n times the benefit), its federal deduction
   (sigmaBar_n) and its MAGI two years back for Medicare. Not pinned: the room in the
   capital-gains brackets, which Owl carries from its previous solve. So a difference
   in capital-gains tax is Owl's loop (the check against the tax Owl's own plan implies
   shows the formulas agree), and any other difference is a difference in the formulas.
2. **Exact formulas on Owl's flows.** The same formulas on the same flows with nothing
   pinned: taxable Social Security by IRS Pub. 915, the deduction and its senior phase-
   out on these flows' own MAGI, and Medicare on that MAGI two years back. Any
   difference is Owl's own loop error: where its self-consistent loop stopped before
   the values it charged matched its plan.
3. **V0 on the mean path.** The study's rule, V0, replaying the plan on its mean path
   (the single path of the average rates it was solved at), at the engine's target.
4. **V0h on the mean path.** The engine's rule: these are the engine's yearly rows.

With them: Owl's loop exit, the replay's Roth conversions against Owl's, the estate
against Owl's bequest, whether the mean path is funded (for V0h also without its HSA
spend-down floor, and for the base plan by B0, with the HSA money left in the years it
does not fund), and how much the income cap (the rule's limit at the plan's ordinary
income) cuts conversions on the mean path, against the same rule without it. Writes
``tax_check.json`` and ``tax_check.md`` next to this file.

    OMP_NUM_THREADS=1 uv run --group owl python -m benchmark.mvp1.tax_check [--workers 4]
    uv run python -m benchmark.mvp1.tax_check --markdown-only   # rewrite the .md only

Owl solves each record once (no simulated paths); no model tokens; a few minutes on
four workers.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import statistics
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from . import records
from .convert import ConvertRefused, record_to_plan

HERE = Path(__file__).resolve().parent
# Taxes and Medicare premiums, then taxable Social Security; "total" is the six charges.
COMPONENTS = ("federal", "capital_gains", "niit", "penalty", "state", "medicare", "taxable_ss")
CHARGES = COMPONENTS[:-1]
CHECKS = ("pinned", "exact", "v0", "v0h")
CHECK_LABELS = {
    "pinned": "Pinned formula check (Owl's flows, Owl's charged values)",
    "exact": "Exact formulas on Owl's flows (Owl's loop error)",
    "v0": "V0 on the mean path",
    "v0h": "V0h on the mean path (the engine's rows)",
}
LABELS = {
    "federal": "federal",
    "capital_gains": "capital gains",
    "niit": "NIIT",
    "penalty": "penalty",
    "state": "state",
    "medicare": "Medicare",
    "taxable_ss": "taxable SS",
    "total": "total",
}
# The rows' names for each component (`contracts.TaxYear`).
ROW_FIELDS = {
    "federal": "federal_tax",
    "capital_gains": "capital_gains_tax",
    "niit": "niit",
    "penalty": "penalty",
    "state": "state_tax",
    "medicare": "medicare_premiums",
    "taxable_ss": "taxable_social_security",
}
MATERIAL = 50.0  # today's dollars in a year


def loop_exit(convergence: str) -> str:
    """Owl's loop exit, from its convergenceType: converged ("monotonic" or
    "oscillatory"), a cycle, stagnation, or the iteration cap."""
    if convergence in ("monotonic", "oscillatory"):
        return "converged"
    if convergence.startswith("oscillatory (cycle"):
        return "cycle"
    if convergence == "oscillatory (stagnation)":
        return "stagnation"
    if convergence == "max iteration":
        return "max iterations"
    return convergence


def owl_reported(p) -> dict[str, np.ndarray]:
    """What Owl's solve reports for each year, nominal: the values its last linear
    program charged (``medicare`` is Owl's medicare_n, M_n + m_n)."""
    N = int(p.N_n)
    ss = np.asarray(p.zetaBar_in, float).sum(axis=0)[:N]
    out = {
        "federal": p.T_n - p.P_n,  # Owl's T_n carries the penalty
        "capital_gains": p.U_n,
        "niit": p.J_n,
        "penalty": p.P_n,
        "state": p.st_T_n,
        "medicare": p.M_n + p.m_n,
        "taxable_ss": p.Psi_n * ss,
    }
    out = {k: np.asarray(v, float)[:N].copy() for k, v in out.items()}
    out["sigma"] = np.asarray(p.sigmaBar_n, float)[:N].copy()
    return out


def owl_flows(p) -> dict[str, np.ndarray]:
    """Owl's solved flows, nominal, summed over the household (the replay covers a couple
    whose money is on one spouse): the taxable start-of-year balance, withdrawals from
    taxable and pre-tax, Roth conversions and deposits to taxable."""
    N = int(p.N_n)
    return {
        "b_tx": np.asarray(p.b_ijn[:, 0, :N], float).sum(axis=0),
        "w0": np.asarray(p.w_ijn[:, 0, :N], float).sum(axis=0),
        "w1": np.asarray(p.w_ijn[:, 1, :N], float).sum(axis=0),
        "x": np.asarray(p.x_in[:, :N], float).sum(axis=0),
        "d": np.asarray(p.d_in[:, :N], float).sum(axis=0),
    }


def on_owl_flows(P, p, *, pinned: bool) -> dict[str, np.ndarray]:
    """`year_taxes` year by year on Owl's solved flows, at Owl's own rates and prices,
    nominal. ``pinned``: with Owl's charged taxable Social Security and deduction, and
    Owl's MAGI two years back for Medicare (check 1). Otherwise nothing pinned, Medicare
    read on these flows' own MAGI two years back (check 2). Both start from Owl's
    MAGI before the plan (prevMAGI) for the first two years. ``P`` is the replay's
    `params.Params` for the plan (`replay.rule_inputs(...).P`)."""
    from analyst_agent.engines.owl.replay import params

    N = int(p.N_n)
    f = owl_flows(p)
    reported = owl_reported(p)
    tau = np.asarray(p.tau_kn[:, :N], float).T
    gamma = np.asarray(p.gamma_n, float)[None, :]
    stock_prev = np.roll(tau[:, 0], 1)  # as the replay reads it (year 0: the last year's)
    out = {k: np.zeros(N) for k in (*COMPONENTS, "magi")}
    for n in range(N):
        g = gamma[:, n]
        fak = np.array([float(P.alpha[0, 1:, n] @ np.maximum(0.0, tau[n, 1:]))])
        cgr = np.array([max(0.0, float(stock_prev[n]) - P.mu)])
        if n < 2:
            lag = float(p.prevMAGI[n])
        else:
            lag = float(p.MAGI_n[n - 2]) if pinned else out["magi"][n - 2]
        pins = {}
        if pinned:
            pins = {
                "pin_taxable_ss": np.array([reported["taxable_ss"][n]]),
                "pin_sigma": np.array([reported["sigma"][n]]),
            }
        flows = (np.array([f[k][n]]) for k in ("b_tx", "w0", "w1", "x", "d"))
        _, magi, parts = params.year_taxes(
            P, n, g, gamma, fak, cgr, *flows, np.array([lag]), **pins
        )
        for key, value in zip(COMPONENTS, (*parts[:6], parts[7]), strict=True):
            out[key][n] = float(np.asarray(value).reshape(-1)[0])
        out["magi"][n] = float(magi[0])
    return out


def from_rows(rows) -> dict[str, np.ndarray]:
    """The components of yearly rows (dicts with `contracts.TaxYear`'s fields), today's
    dollars."""
    return {k: np.array([r[field] for r in rows], float) for k, field in ROW_FIELDS.items()}


def _with_total(values: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    return {**values, "total": sum(values[k] for k in CHARGES)}


def difference(ours: np.ndarray, owl: np.ndarray, year0: int) -> dict:
    """Ours less Owl's, today's dollars: the largest in a year (and when), the lifetime
    sum, and how many years differ by more than `MATERIAL`."""
    d = np.asarray(ours, float) - np.asarray(owl, float)
    i = int(np.argmax(np.abs(d)))
    return {
        "max_year": round(float(abs(d[i])), 2),
        "signed": round(float(d[i]), 2),
        "year": year0 + i,
        "lifetime": round(float(d.sum()), 2),
        "years_over_50": int((np.abs(d) > MATERIAL).sum()),
    }


def heirs(rows, nu: float) -> float:
    """The estate after the last year, today's dollars, as the replay counts it: the
    heirs pay their rate on tax-deferred and HSA money."""
    last = rows[-1]
    return (
        last["taxable_balance"]
        + last["tax_deferred_balance"] * (1 - nu)
        + last["roth_balance"]
        + last["hsa_balance"] * (1 - nu)
    )


def mean_path(rows) -> dict:
    """Whether the mean path funds every year, the first year it does not, whether the
    plan's last year is the only one it does not, and the lowest share of the need it
    funds."""
    short = [r["year"] for r in rows if not r["funded"]]
    ratios = [r["spending"] / r["need"] for r in rows if r["need"] > 0]
    return {
        "funded": not short,
        "first_unfunded_year": short[0] if short else None,
        "unfunded_years": len(short),
        "last_year_only": short == [rows[-1]["year"]],
        "min_ratio": round(min(ratios), 5),
    }


def _one(rid: str) -> dict:
    from analyst_agent.config import Settings
    from analyst_agent.counterfactual import BASE, SolveFailed, strategy_from_optimize
    from analyst_agent.engines import CannotRepresent
    from analyst_agent.engines.owl import owl_engines, replay
    from analyst_agent.engines.owl.replay import rule

    engines = owl_engines(Settings())
    spec, _ = records.split_id(rid)
    rec = records.record(rid)
    row: dict = {
        "record_id": rid,
        "spec": spec,
        "filing_status": rec["filing_status"],
        "state": rec["state"],
    }
    try:
        plan = record_to_plan(rec, rid, spec=spec).plan
    except ConvertRefused as error:
        return row | {"status": "convert_refused", "note": str(error)}
    try:
        solution = engines.optimizer.optimize(plan, "s1")
    except CannotRepresent as error:
        return row | {"status": error.reason_code, "note": str(error)}
    # The core the optimizer used, through the counterfactual seam (it is shared).
    _, scenario_simulator = engines.counterfactual.for_plan(plan)
    core = scenario_simulator.core
    strategy = strategy_from_optimize(solution)
    try:
        case = core.case_inputs(engines.counterfactual.library().resolve(BASE))
        plan_in = core.plan_inputs(strategy)
        target = core.target()
        engine_rows = [year.model_dump() for year in core.yearly(strategy)]
        base_rows = [year.model_dump() for year in core.yearly(core.as_it_stands())]
    except CannotRepresent as error:
        return row | {"status": error.reason_code, "note": str(error)}
    except SolveFailed as error:
        return row | {"status": "cannot_represent", "note": str(error)}
    p = core.solved_for(strategy).plan
    N, year0 = int(p.N_n), int(p.year_n[0])
    g = np.asarray(p.gamma_n, float)[:N]
    P = replay.rule_inputs(case, plan_in, target).P
    owl = _with_total({k: v / g for k, v in owl_reported(p).items() if k in COMPONENTS})
    rows = {"v0": list(replay.yearly(case, plan_in, target=target, variant=rule.V0))}
    rows["v0h"] = engine_rows
    ours = {
        "pinned": _with_total({k: v / g for k, v in on_owl_flows(P, p, pinned=True).items()}),
        "exact": _with_total({k: v / g for k, v in on_owl_flows(P, p, pinned=False).items()}),
        "v0": _with_total(from_rows(rows["v0"])),
        "v0h": _with_total(from_rows(rows["v0h"])),
    }
    checks = {
        check: {k: difference(ours[check][k], owl[k], year0) for k in (*COMPONENTS, "total")}
        for check in CHECKS
    }
    # Owl's capital-gains tax as its own plan implies it, stacked exactly on its charged
    # taxable Social Security and deduction: where Owl's loop left the charge unsettled,
    # the pinned check differs from the charge, not from this.
    implied = np.asarray(p._ltcg_tax_implied(), float)[:N] / g
    capital_gains_implied = difference(ours["pinned"]["capital_gains"], implied, year0)
    owl_x = owl_flows(p)["x"] / g
    owl_heirs = float(p.bequest)
    owl_spending = float(p.g_n[0] / p.gamma_n[0])
    rules = {"v0": rule.V0, "v0h": rule.V0H}
    replayed = {}
    for name, variant in rules.items():
        x = np.array([r["roth_conversion"] for r in rows[name]])
        uncapped = replay.yearly(
            case,
            plan_in,
            target=target,
            variant=dataclasses.replace(variant, name=f"{variant.name}-uncapped", income_cap=False),
        )
        x_free = np.array([r["roth_conversion"] for r in uncapped])
        cut = x_free - x
        k = int(np.argmax(cut))
        estate = heirs(rows[name], case.nu)
        # At Owl's own first-year spending, which is above the target when the target is
        # the base plan's most spending (a case solved for the most it can spend).
        own = replay.yearly(case, plan_in, target=owl_spending, variant=variant)
        if name == "v0h":
            # The same rule without its spend-down floor: what the floor alone changes.
            no_floor = dataclasses.replace(variant, name="V0h-no-floor", hsa_spend_down=False)
            without_floor = replay.yearly(case, plan_in, target=target, variant=no_floor)
        replayed[name] = {
            "conversions": difference(x, owl_x, year0),
            "conversions_lifetime": round(float(x.sum()), 2),
            "heirs": round(estate, 2),
            "heirs_vs_owl": round(estate - owl_heirs, 2),
            "mean_path": mean_path(rows[name]),
            "mean_path_at_owl_spending": mean_path(own),
            **({"mean_path_without_floor": mean_path(without_floor)} if name == "v0h" else {}),
            "income_cap": {
                "conversions_cut": round(float(cut.sum()), 2),
                "max_year_cut": round(float(cut[k]), 2),
                "year": year0 + k,
                "years_cut": int((cut > 1.0).sum()),
                "heirs_effect": round(estate - heirs(uncapped, case.nu), 2),
            },
        }
    # The base plan's rows (B0): years it does not fund, and the HSA money left in them
    # (B0 keeps HSA draws within the year's medical costs, so money can be left).
    short_hsa = [r["hsa_balance"] for r in base_rows if not r["funded"] and r["hsa_balance"] > 1]
    return row | {
        "status": "answered",
        "objective": solution.objective,
        "need": "short" if solution.need is not None and solution.need.short else "funded",
        "N": N,
        "target": round(target, 2),
        "owl_spending": round(owl_spending, 2),
        "owl_convergence": str(p.convergenceType),
        "owl_loop": loop_exit(str(p.convergenceType)),
        "owl_fixed_point_residual": {
            family: round(values["max_abs"], 2)
            for family, values in (getattr(p, "fixedPointResidual", None) or {}).items()
        },
        "owl_conversions_lifetime": round(float(owl_x.sum()), 2),
        "owl_heirs": round(owl_heirs, 2),
        "checks": checks,
        "pinned_capital_gains_vs_owl_implied": capital_gains_implied,
        "b0": {
            "mean_path": mean_path(base_rows),
            "unfunded_years_with_hsa_left": len(short_hsa),
            "most_hsa_left": round(max(short_hsa, default=0.0), 2),
        },
        **replayed,
    }


# the report -------------------------------------------------------------------------


def _count(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def _money(value: float) -> str:
    """Dollars, the sign first: "$1,675", "-$1,675", "$4.50"."""
    sign, value = ("-" if value < 0 else ""), abs(value)
    return sign + (f"${value:,.0f}" if value >= 10 else f"${value:,.2f}")


def spending_line(rows: list[dict]) -> str:
    """The headline's line on the records whose Owl first-year spending differs from the
    target by more than $1, either way."""
    differ = [r for r in rows if abs(r["owl_spending"] - r["target"]) > 1.0]
    named = ", ".join(
        f"{r['record_id']} {_money(abs(r['owl_spending'] - r['target']))} "
        + ("above" if r["owl_spending"] > r["target"] else "below")
        for r in differ
    )
    return (
        "- Owl's own first-year spending differs from the target by more than $1 on "
        + _count(len(differ), "record")
        + (f": {named}" if differ else "")
        + "."
    )


def _worst(rows: list[dict], check: str, key: str) -> dict:
    return max(rows, key=lambda r: r["checks"][check][key]["max_year"])


def _component_line(rows: list[dict], check: str) -> str:
    parts = []
    for key in (*COMPONENTS, "total"):
        if check == "pinned" and key == "taxable_ss":
            continue  # pinned to Owl's, so 0 by construction
        worst = _worst(rows, check, key)
        d = worst["checks"][check][key]
        over = sum(r["checks"][check][key]["max_year"] > MATERIAL for r in rows)
        where = f" ({worst['record_id']} {d['year']})" if d["max_year"] >= 0.01 else ""
        parts.append(f"{LABELS[key]} {_money(d['max_year'])}{where}, {over} over $50")
    return "; ".join(parts)


def _markdown(rows: list[dict], planning_date: str) -> str:
    answered = [r for r in rows if r["status"] == "answered"]
    refused = [r for r in rows if r["status"] != "answered"]
    lines = [
        "# Yearly taxes on the mean path, checked against Owl",
        "",
        f"Owl plans pinned to {planning_date}; base assumptions; written by "
        "`benchmark/mvp1/tax_check.py`. Each record's optimized plan, as Owl solved it, "
        "and its years as the engine reports them (`SimulateResult.yearly`). All amounts "
        "are in today's dollars; a difference is ours less Owl's.",
        "",
        "- **Owl's reported taxes** are what its last linear program charged. Owl solves "
        "inside a self-consistent loop: taxable Social Security, the deduction's senior "
        "phase-out, NIIT, Medicare premiums and the capital-gains brackets are fixed in "
        "each solve from the previous one. **Owl's loop** says how it stopped: "
        "converged; a cycle between plans; or the iteration cap. When it stops before "
        "settling, the values it charged can differ from what its own plan implies.",
        "- **Pinned formula check:** our tax formulas on Owl's own flows (its draws, "
        "conversions and deposits, at its rates), with the values Owl charged pinned: "
        "its taxable Social Security, its deduction and its MAGI two years back for "
        "Medicare. Taxable Social Security is pinned, so it is not shown. Not pinned: "
        "the room in the capital-gains brackets, which Owl carries from its previous "
        "solve, so a capital-gains difference here is Owl's loop (see the line on the "
        "tax Owl's own plan implies); any other difference is in the formulas.",
        "- **Exact formulas on Owl's flows:** the same, with nothing pinned: taxable "
        "Social Security by IRS Publication 915, the senior deduction's phase-out and "
        "Medicare on these flows' own income. A difference is Owl's loop error.",
        "- **V0 / V0h on the mean path:** the plan replayed on its mean path, the single "
        "market path on which every year earns the average rates the plan was solved "
        "at (6% stocks, 4% Baa bonds, 3.3% Treasury notes, 2.8% inflation), at the "
        "spending the engine judges every path at (the target). V0 is the study's rule; "
        "V0h is the engine's, and its rows are the engine's yearly rows. Here the "
        "replay makes its own draws, so differences add the rule's choices (its income "
        "cap, the HSA from 65) to the formulas and Owl's loop error.",
        "- **Max in a year:** the largest difference in any one year, and the record and "
        "year; **over $50:** how many records have a year that differs by more than $50. "
        "**Lifetime:** the sum over the plan's years.",
        "- **Conversions:** the replay's Roth conversions against Owl's plan. **Heirs:** "
        "the estate after the last year (the heirs pay their rate on tax-deferred and "
        "HSA money) against Owl's bequest.",
        "- **Income cap:** the rule holds each year's ordinary income to the plan's, "
        "cutting a conversion first. Its effect is the replay against the same rule "
        "without the cap, on the mean path: conversions cut, and the estate's change. "
        "The cap targets Owl's planned ordinary income, which carries Owl's taxable "
        "Social Security; this report only measures it.",
        "- **Funded:** whether the mean path funds the target in every year, within the "
        "replay's own precision (the 1,000-path figures also count a path short by less "
        "than the solve's precision as funded). For a plan solved for the most it can "
        "spend, the target is the most the plan as it stands can spend, from its own "
        "solve, and Owl's own first-year spending in the optimized plan can differ from "
        "it (the headline names where), so its draws and taxes differ for that reason "
        "too. **Without the floor:** V0h with its HSA spend-down floor turned off (the "
        "HSA still pays for anything from 65). **B0:** the base plan's own rows, the "
        "engine's yearly rows for the plan as it stands.",
        "",
    ]
    if not answered:
        return "\n".join(lines + ["No record was answered."]) + "\n"
    loops: dict[str, int] = {}
    for r in answered:
        loops[r["owl_loop"]] = loops.get(r["owl_loop"], 0) + 1
    lines += [
        "## Headline",
        "",
        f"- Records: {len(rows)}; checked {len(answered)}; handed off {len(refused)}.",
        "- Owl's loop: " + ", ".join(f"{k} {v}" for k, v in sorted(loops.items())) + ".",
    ]
    for check in CHECKS:
        lines.append(f"- {CHECK_LABELS[check]}, max in a year: {_component_line(answered, check)}.")
    for check in CHECKS:
        life = sorted(answered, key=lambda r: -abs(r["checks"][check]["total"]["lifetime"]))
        lines.append(
            f"- {CHECK_LABELS[check]}, total over the plan: largest "
            + ", ".join(
                f"{r['record_id']} {_money(r['checks'][check]['total']['lifetime'])}"
                for r in life[:3]
            )
            + "."
        )
    implied = max(answered, key=lambda r: r["pinned_capital_gains_vs_owl_implied"]["max_year"])
    gap = implied["pinned_capital_gains_vs_owl_implied"]["max_year"]
    lines.append(
        "- Pinned capital gains against the tax Owl's own plan implies (its exact stacking "
        f"on the same charged values), max in a year: {_money(gap)}"
        + (f" ({implied['record_id']})" if gap >= 0.01 else "")
        + "; so a difference from Owl's charge is its loop's."
    )
    settled = [r for r in answered if r["owl_loop"] == "converged"]
    unsettled = [r for r in answered if r["owl_loop"] != "converged"]
    for name, group in (("converged", settled), ("did not converge", unsettled)):
        if group:
            worst = max(r["checks"]["exact"]["taxable_ss"]["max_year"] for r in group)
            fed = max(r["checks"]["exact"]["federal"]["max_year"] for r in group)
            lines.append(
                f"- Owl's loop error on the {len(group)} records whose loop {name}: taxable "
                f"Social Security up to {_money(worst)} in a year, federal tax up to "
                f"{_money(fed)}."
            )
    lines.append(spending_line(answered))
    for name in ("v0", "v0h"):
        label = "V0" if name == "v0" else "V0h"
        x = [r for r in answered if abs(r[name]["conversions"]["lifetime"]) > 100]
        cut = sorted(
            (r for r in answered if r[name]["income_cap"]["conversions_cut"] > 1.0),
            key=lambda r: -r[name]["income_cap"]["conversions_cut"],
        )
        h = [r[name]["heirs_vs_owl"] for r in answered]
        short = [r for r in answered if not r[name]["mean_path"]["funded"]]
        own_short = [r for r in answered if not r[name]["mean_path_at_owl_spending"]["funded"]]
        last = [r for r in short if r[name]["mean_path"]["last_year_only"]]
        lines += [
            f"- {label} conversions differ from Owl's over the plan by more than $100 on "
            f"{len(x)} records; the largest in a year: "
            + ", ".join(
                f"{r['record_id']} {_money(r[name]['conversions']['signed'])} in "
                f"{r[name]['conversions']['year']}"
                for r in sorted(x, key=lambda r: -r[name]["conversions"]["max_year"])[:3]
            )
            + ".",
            f"- {label} income cap: cuts conversions on the mean path on {len(cut)} records, "
            f"{_money(sum(r[name]['income_cap']['conversions_cut'] for r in cut))} in all; "
            "largest "
            + ", ".join(
                f"{r['record_id']} {_money(r[name]['income_cap']['conversions_cut'])} "
                f"(most in a year {_money(r[name]['income_cap']['max_year_cut'])} in "
                f"{r[name]['income_cap']['year']}; heirs "
                f"{_money(r[name]['income_cap']['heirs_effect'])})"
                for r in cut[:4]
            )
            + ".",
            f"- {label} heirs less Owl's bequest: median {_money(statistics.median(h))}, "
            f"range {_money(min(h))} to {_money(max(h))}.",
            f"- {label} mean path not funded on {_count(len(short), 'record')}"
            + (
                f" ({len(last)} short in the plan's last year only): "
                + ", ".join(
                    f"{r['record_id']} ({r['objective']}, from "
                    f"{r[name]['mean_path']['first_unfunded_year']}, "
                    f"{_count(r[name]['mean_path']['unfunded_years'], 'year')}, lowest "
                    f"{r[name]['mean_path']['min_ratio']:.1%} of the need)"
                    for r in short
                )
                if short
                else ""
            )
            + ".",
            f"- {label} at Owl's own first-year spending: mean path not funded on "
            f"{_count(len(own_short), 'record')}"
            + (
                ": "
                + ", ".join(
                    f"{r['record_id']} (from "
                    f"{r[name]['mean_path_at_owl_spending']['first_unfunded_year']}, lowest "
                    f"{r[name]['mean_path_at_owl_spending']['min_ratio']:.1%})"
                    for r in own_short
                )
                if own_short
                else ""
            )
            + ".",
        ]
    base_short = [r for r in answered if not r["b0"]["mean_path"]["funded"]]
    lines.append(
        f"- B0 (the base plan) mean path not funded on {_count(len(base_short), 'record')}, "
        + _count(sum(r["b0"]["mean_path"]["unfunded_years"] for r in base_short), "year")
        + f" in all; in {sum(r['b0']['unfunded_years_with_hsa_left'] for r in answered)} of "
        + "those years the HSA still holds money at the year's end, up to "
        + _money(max((r["b0"]["most_hsa_left"] for r in answered), default=0.0))
        + " (B0 keeps HSA draws within the year's medical costs)."
    )
    v0h_short = {r["record_id"] for r in answered if not r["v0h"]["mean_path"]["funded"]}
    kept = [r for r in answered if not r["v0h"]["mean_path_without_floor"]["funded"]]
    lines.append(
        f"- V0h without the floor: mean path not funded on {_count(len(kept), 'record')}"
        + (": " + ", ".join(r["record_id"] for r in kept) if kept else "")
        + ". Short only with the floor: "
        + f"{_count(len(v0h_short - {r['record_id'] for r in kept}), 'record')}."
    )
    lines += [
        "",
        "## By record",
        "",
        "Largest difference in a year, ours less Owl's: federal tax and the total "
        "(taxes and Medicare) under each check, then V0h's conversions and heirs "
        "against Owl's, the income cap's cut on V0h's conversions, and whether the mean "
        "path is funded (V0 / V0h).",
        "",
        "| Record | Filing | State | Solved for | Owl's loop | Federal, exact | "
        "Total, exact | Total, V0 | Total, V0h | Conversions V0h | Heirs V0h | "
        "Cap cut V0h | Funded V0 / V0h |",
        "|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]

    def signed(d: dict) -> str:
        return f"{d['signed']:+,.0f} ({d['year']})" if d["max_year"] >= 0.5 else "0"

    def yes(r: dict, name: str) -> str:
        return "yes" if r[name]["mean_path"]["funded"] else "no"

    for r in answered:
        c = r["checks"]
        lines.append(
            f"| {r['record_id']} | {r['filing_status']} | {r['state']} | {r['objective']} "
            f"| {r['owl_loop']} | {signed(c['exact']['federal'])} "
            f"| {signed(c['exact']['total'])} | {signed(c['v0']['total'])} "
            f"| {signed(c['v0h']['total'])} | {signed(r['v0h']['conversions'])} "
            f"| {r['v0h']['heirs_vs_owl']:+,.0f} "
            f"| {r['v0h']['income_cap']['conversions_cut']:,.0f} "
            f"| {yes(r, 'v0')} / {yes(r, 'v0h')} |"
        )
    if refused:
        lines += ["", "## Handed off", ""]
        for r in refused:
            lines.append(f"- {r['record_id']} ({r['status']}): {r['note']}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--draws", type=int, default=8)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument(
        "--markdown-only",
        action="store_true",
        help="rewrite tax_check.md from tax_check.json without solving",
    )
    args = parser.parse_args(argv)
    if args.markdown_only:
        saved = json.loads((HERE / "tax_check.json").read_text())
        (HERE / "tax_check.md").write_text(_markdown(saved["rows"], saved["planning_date"]))
        return 0
    from analyst_agent.config import Settings

    ids = records.record_ids(args.draws)
    started = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        rows = list(pool.map(_one, ids))
    planning_date = Settings().planning_date
    (HERE / "tax_check.json").write_text(
        json.dumps(
            {
                "planning_date": planning_date,
                "workers": args.workers,
                "total_s": round(time.monotonic() - started, 1),
                "rows": rows,
            },
            indent=1,
        )
        + "\n"
    )
    text = _markdown(rows, planning_date)
    (HERE / "tax_check.md").write_text(text)
    print(text.split("\n## By record")[0])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
