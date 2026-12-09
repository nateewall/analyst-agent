"""The yearly taxes of every MVP1 record's optimized plan, checked against Owl.

For each record, through the real engines (`owl_engines`, the pinned planning date):
the optimized plan Owl solved, and its years as the engine reports them
(`SimulateResult.yearly`, the replay on the plan's mean path). Four checks, each by tax
and by year, in today's dollars, against what Owl's solve reports:

1. **Pinned formula check.** The replay's tax formulas (`replay.params.year_taxes`) on
   Owl's own solved flows, with the values Owl's last linear program charged pinned:
   its taxable Social Security (Psi_n times the benefit), its federal deduction
   (sigmaBar_n) and its MAGI two years back for Medicare. Not pinned: the room in the
   capital-gains brackets and NIIT, which Owl carries from its previous solve. So a
   difference in capital-gains tax or NIIT is Owl's loop (the check against the tax
   Owl's own plan implies shows the formulas agree; Owl reports its own NIIT residual),
   and any other difference is a difference in the formulas.
2. **Exact formulas on Owl's flows.** The same formulas on the same flows with nothing
   pinned: taxable Social Security by IRS Pub. 915, the deduction and its senior phase-
   out on these flows' own MAGI, and Medicare on that MAGI two years back. Any
   difference is Owl's own loop error: where its self-consistent loop stopped before
   the values it charged matched its plan.
3. **V0 on the mean path.** The study's rule, V0, replaying the plan on its mean path
   (the single path of the average rates it was solved at), at the engine's target.
4. **V0h on the mean path.** The engine's rule: these are the engine's yearly rows.

With them: Owl's loop exit, the replay's Roth conversions against Owl's, the estate
against Owl's bequest, and whether the mean path is funded. Three comparisons on the
same Owl solve, each on the mean path:

- the income cap (the rule's limit at the plan's ordinary income): what it cuts from
  conversions against the same rule without it, at the engine's target (the exact
  ordinary income of the plan's own flows) and at the old one (what Owl charged);
- V0h's HSA spend-down floor from 65: the engine's (beyond what later years' medical
  costs will use) against MVP1 step 2b's (the whole balance over the years left) and
  none;
- the base plan by B0h (the HSA for any use from 65) against B0 (the HSA within the
  year's medical costs in every year): the years it does not fund with HSA money left,
  and the HSA money taxed as ordinary income.

Owl solves under the base assumptions, in which the 2025 tax law has no end date.
Writes ``tax_check.json`` and ``tax_check.md`` next to this file.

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
from .replay_table import _versions_line, engine_versions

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
# V0h's HSA floors from 65, the engine's first (`replay.rule.HSA_SPEND_DOWN`).
FLOORS = ("beyond_medical", "even", "none")
FLOOR_LABELS = {"beyond_medical": "beyond medical", "even": "even", "none": "none"}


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
    from analyst_agent.engines.owl.replay import params

    N = int(p.N_n)
    charged = params.owl_charged(p)
    out = {
        "federal": p.T_n - p.P_n,  # Owl's T_n carries the penalty
        "capital_gains": p.U_n,
        "niit": p.J_n,
        "penalty": p.P_n,
        "state": p.st_T_n,
        "medicare": p.M_n + p.m_n,
    }
    out = {k: np.asarray(v, float)[:N].copy() for k, v in out.items()}
    out["taxable_ss"] = charged["taxable_ss"]
    out["sigma"] = charged["sigma"]
    return out


def owl_flows(p) -> dict[str, np.ndarray]:
    """Owl's solved flows, nominal, summed over the household (`params.owl_flows`)."""
    from analyst_agent.engines.owl.replay import params

    return params.owl_flows(p)


def on_owl_flows(P, p, *, pinned: bool) -> dict[str, np.ndarray]:
    """`year_taxes` year by year on Owl's solved flows, at Owl's own rates and prices,
    nominal: the engine's own computation (`params.on_owl_flows`, which the income cap's
    target reads), the components and MAGI. ``pinned``: with Owl's charged taxable Social
    Security and deduction, and Owl's MAGI two years back for Medicare (check 1).
    Otherwise nothing pinned, Medicare read on these flows' own MAGI two years back
    (check 2). Both start from Owl's MAGI before the plan (prevMAGI) for the first two
    years. ``P`` is the replay's `params.Params` for the plan
    (`replay.rule_inputs(...).P`)."""
    from analyst_agent.engines.owl.replay import params

    out = params.on_owl_flows(P, p, pinned=pinned)
    return {key: out[key] for key in (*COMPONENTS, "magi")}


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


def conversions(rows) -> np.ndarray:
    return np.array([r["roth_conversion"] for r in rows])


def cap_effect(capped, uncapped, nu: float, year0: int) -> dict:
    """What an income cap cuts on the mean path: the rows of a rule with its cap against
    the same rule without it. Conversions cut (in all, the most in a year and when, how
    many years), and the estate's change."""
    cut = conversions(uncapped) - conversions(capped)
    k = int(np.argmax(cut))
    return {
        "conversions_cut": round(float(cut.sum()), 2),
        "max_year_cut": round(float(cut[k]), 2),
        "year": year0 + k,
        "years_cut": int((cut > 1.0).sum()),
        "heirs_effect": round(heirs(capped, nu) - heirs(uncapped, nu), 2),
    }


def floor_effect(rows, nu: float, owl_hsa: np.ndarray, n65: int) -> dict:
    """V0h's rows under one HSA floor: the mean path, the estate, the HSA left at the
    end, the last year (the share of the need it funds, its shortfall, its HSA and
    pre-tax draws), and the years from 65 in which the replay drew less from the HSA than
    Owl planned (``owl_hsa``, today's dollars a year), by more than $1."""
    last = rows[-1]
    hsa = np.array([r["hsa_withdrawal"] for r in rows])
    below = [i for i in range(n65, len(rows)) if owl_hsa[i] > 1.0 and hsa[i] < owl_hsa[i] - 1.0]
    return {
        "mean_path": mean_path(rows),
        "heirs": round(heirs(rows, nu), 2),
        "hsa_left": last["hsa_balance"],
        "last_year": {
            "funded_share": round(last["spending"] / last["need"], 5) if last["need"] > 0 else 1.0,
            "shortfall": round(max(0.0, last["need"] - last["spending"]), 2),
            "hsa_withdrawal": last["hsa_withdrawal"],
            "owl_hsa_withdrawal": round(float(owl_hsa[-1]), 2),
            "pretax_withdrawal": last["pretax_withdrawal"],
        },
        "planned_hsa_years_below_owl": len(below),
    }


def base_effect(rows, nu: float) -> dict:
    """The base plan's rows under one rule: the mean path, the years it does not fund
    with HSA money still there at the year's end (and the most), the HSA draws above the
    year's medical costs (taxed as ordinary income: years, in all), and the estate."""
    short_hsa = [r["hsa_balance"] for r in rows if not r["funded"] and r["hsa_balance"] > 1]
    taxed = [r["hsa_taxable"] for r in rows if r["hsa_taxable"] > 0]
    return {
        "mean_path": mean_path(rows),
        "unfunded_years_with_hsa_left": len(short_hsa),
        "most_hsa_left": round(max(short_hsa, default=0.0), 2),
        "hsa_taxable_years": len(taxed),
        "hsa_taxable": round(sum(taxed), 2),
        "heirs": round(heirs(rows, nu), 2),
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
    owl_hsa = np.asarray(p.w_ijn[:, 3, :N], float).sum(axis=0) / g
    # The income cap's old target on the same Owl solve: what Owl's last linear program
    # charged (G_n + e_n), with the taxable Social Security its loop fixed from the
    # iteration before. The engine's target (plan_in) is the exact ordinary income of
    # the plan's own flows.
    plan_owl = replay.plan_inputs(p, income_target="owl")
    owl_target = difference(plan_owl.O_plan / g, plan_in.O_plan / g, year0)
    rules = {"v0": rule.V0, "v0h": rule.V0H}
    replayed = {}
    for name, variant in rules.items():
        x = conversions(rows[name])
        uncapped = replay.yearly(
            case,
            plan_in,
            target=target,
            variant=dataclasses.replace(variant, name=f"{variant.name}-uncapped", income_cap=False),
        )
        at_owl_target = replay.yearly(case, plan_owl, target=target, variant=variant)
        estate = heirs(rows[name], case.nu)
        # At Owl's own first-year spending, which is above the target when the target is
        # the base plan's most spending (a case solved for the most it can spend).
        own = replay.yearly(case, plan_in, target=owl_spending, variant=variant)
        replayed[name] = {
            "conversions": difference(x, owl_x, year0),
            "conversions_lifetime": round(float(x.sum()), 2),
            "heirs": round(estate, 2),
            "heirs_vs_owl": round(estate - owl_heirs, 2),
            "mean_path": mean_path(rows[name]),
            "mean_path_at_owl_spending": mean_path(own),
            "income_cap": cap_effect(rows[name], uncapped, case.nu, year0),
            "income_cap_owl_target": cap_effect(at_owl_target, uncapped, case.nu, year0),
        }
    # V0h's HSA floor from 65: the engine's (beyond_medical, its rows), MVP1 step 2b's
    # (even) and none, on the same plan at the same target.
    assert rule.V0H.hsa_spend_down == "beyond_medical"
    floors = {"beyond_medical": rows["v0h"]}
    for floor in ("even", "none"):
        variant = dataclasses.replace(rule.V0H, name=f"V0h-{floor}", hsa_spend_down=floor)
        floors[floor] = list(replay.yearly(case, plan_in, target=target, variant=variant))
    n65 = int(P.n65)
    replayed["v0h"]["floors"] = {
        floor: floor_effect(f_rows, case.nu, owl_hsa, n65) for floor, f_rows in floors.items()
    }
    # The base plan's rows by the engine's rule (B0h, the engine's yearly rows) and by
    # the study's B0, which keeps HSA draws within the year's medical costs in every year.
    b0h_rows = list(replay.yearly(case, None, target=target))
    assert [r["year"] for r in b0h_rows] == [r["year"] for r in base_rows]
    assert all(
        a["hsa_balance"] == b["hsa_balance"] and a["funded"] == b["funded"]
        for a, b in zip(b0h_rows, base_rows, strict=True)
    )
    b0_rows = list(replay.yearly(case, None, target=target, variant=rule.B0))
    base = {
        "B0h": base_effect(base_rows, case.nu),
        "B0": base_effect(b0_rows, case.nu),
        "B0h_equals_B0": b0h_rows == b0_rows,
    }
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
        "owl_target_vs_exact": owl_target,
        "base": base,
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


def _owl_target_line(rows: list[dict], name: str, label: str) -> str:
    """The headline's line on the income cap at Owl's charged target against the exact
    target, on the same Owl solve."""
    old = sorted(
        (r for r in rows if r[name]["income_cap_owl_target"]["conversions_cut"] > 1.0),
        key=lambda r: -r[name]["income_cap_owl_target"]["conversions_cut"],
    )
    big = [r for r in old if r[name]["income_cap_owl_target"]["max_year_cut"] > 1000]
    more = [
        r
        for r in rows
        if r[name]["income_cap_owl_target"]["conversions_cut"]
        > r[name]["income_cap"]["conversions_cut"] + 1.0
    ]
    return (
        f"- {label} income cap at Owl's charged target instead (the old one, same Owl "
        f"solve): it would cut conversions on {_count(len(old), 'record')}, "
        f"{_money(sum(r[name]['income_cap_owl_target']['conversions_cut'] for r in old))} "
        f"in all, more than $1,000 in a year on {len(big)}; it cuts more than the exact "
        f"target on {_count(len(more), 'record')}"
        + (". Largest " if old else ".")
        + ", ".join(
            f"{r['record_id']} {_money(r[name]['income_cap_owl_target']['conversions_cut'])} "
            f"(most in a year {_money(r[name]['income_cap_owl_target']['max_year_cut'])} in "
            f"{r[name]['income_cap_owl_target']['year']}; exact target "
            f"{_money(r[name]['income_cap']['conversions_cut'])})"
            for r in old[:4]
        )
        + ("." if old else "")
    )


def _floor_lines(rows: list[dict]) -> list[str]:
    """The headline's lines on V0h's HSA floor: each floor's mean paths, and the last
    year of the plans solved for the most they can spend."""
    spenders = [r for r in rows if r["objective"] == "maxSpending"]
    lines = []
    for floor in FLOORS:
        f = {r["record_id"]: r["v0h"]["floors"][floor] for r in rows}
        short = [rid for rid, v in f.items() if not v["mean_path"]["funded"]]
        last = [r for r in spenders if f[r["record_id"]]["last_year"]["shortfall"] > 1.0]
        worst = min(rows, key=lambda r: f[r["record_id"]]["last_year"]["funded_share"])
        w = f[worst["record_id"]]["last_year"]
        below = [rid for rid, v in f.items() if v["planned_hsa_years_below_owl"]]
        reach = [r for r in rows if r["v0h"]["floors"][floor]["hsa_left"] > 1.0]
        lines.append(
            f"- V0h, HSA floor {FLOOR_LABELS[floor]}: mean path not funded on "
            f"{_count(len(short), 'record')}; of the {len(spenders)} plans solved for the "
            f"most they can spend, {len(last)} short in their last year (lowest last "
            f"year of any plan: {worst['record_id']}, {w['funded_share']:.1%} of the need, "
            f"HSA draw {_money(w['hsa_withdrawal'])} against Owl's "
            f"{_money(w['owl_hsa_withdrawal'])}); a year "
            f"from 65 draws less from the HSA than Owl planned on {len(below)} records; "
            f"HSA left at the end on {len(reach)} records"
            + (
                f" (most {_money(max(r['v0h']['floors'][floor]['hsa_left'] for r in reach))})"
                if reach
                else ""
            )
            + "."
        )
    return lines


def _base_lines(rows: list[dict]) -> list[str]:
    """The headline's lines on the base plan by B0h against B0."""
    lines = []
    for name in ("B0h", "B0"):
        b = [r["base"][name] for r in rows]
        short = [v for v in b if not v["mean_path"]["funded"]]
        taxed = [v for v in b if v["hsa_taxable_years"]]
        lines.append(
            f"- {name} (the base plan) mean path not funded on {_count(len(short), 'record')}, "
            + _count(sum(v["mean_path"]["unfunded_years"] for v in short), "year")
            + f" in all; in {sum(v['unfunded_years_with_hsa_left'] for v in b)} of those "
            "years the HSA still holds money at the year's end"
            + (
                f", up to {_money(max(v['most_hsa_left'] for v in b))}"
                if any(v["unfunded_years_with_hsa_left"] for v in b)
                else ""
            )
            + f". HSA money taxed as ordinary income on {_count(len(taxed), 'record')}"
            + (
                f", {_count(sum(v['hsa_taxable_years'] for v in taxed), 'year')}, "
                f"{_money(sum(v['hsa_taxable'] for v in taxed))} in all"
                if taxed
                else ""
            )
            + "."
        )
    same = sum(bool(r["base"]["B0h_equals_B0"]) for r in rows)
    lines.append(
        f"- B0h's rows equal B0's on {same} of {len(rows)} records: the base plan needs no HSA "
        "money beyond the year's medical costs on their mean path."
    )
    return lines


def _markdown(rows: list[dict], planning_date: str, versions: dict | None = None) -> str:
    answered = [r for r in rows if r["status"] == "answered"]
    refused = [r for r in rows if r["status"] != "answered"]
    lines = [
        "# Yearly taxes on the mean path, checked against Owl",
        "",
        f"Owl plans pinned to {planning_date}; base assumptions, under which the 2025 tax "
        "law has no end date (Owl's senior bonus deduction still ends after 2028); "
        "written by `benchmark/mvp1/tax_check.py`." + _versions_line(versions) + " Each "
        "record's optimized plan, as Owl solved it, and its years as the engine reports "
        "them (`SimulateResult.yearly`). All amounts are in today's dollars; a difference "
        "is ours less Owl's.",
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
        "the room in the capital-gains brackets and NIIT, which Owl carries from its "
        "previous solve, so a capital-gains or NIIT difference here is Owl's loop (see "
        "the line on the tax Owl's own plan implies; Owl reports its own NIIT residual); "
        "any other difference is in the formulas.",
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
        "The cap's target is the ordinary income of the plan's own flows by the exact "
        "formulas (taxable Social Security by Publication 915 on them). **Owl's charged "
        "target** is the one the engine used before 2026-12-09: what Owl's last linear "
        "program charged, whose taxable Social Security is the share Owl fixed from its "
        "loop's previous iteration. Both are shown on the same Owl solve.",
        "- **Funded:** whether the mean path funds the target in every year, within the "
        "replay's own precision (the 1,000-path figures also count a path short by less "
        "than the solve's precision as funded). For a plan solved for the most it can "
        "spend, the target is the most the plan as it stands can spend, from its own "
        "solve, and Owl's own first-year spending in the optimized plan can differ from "
        "it (the headline names where), so its draws and taxes differ for that reason "
        "too.",
        "- **HSA floor:** V0h's floor on each year's HSA draw from the year the HSA "
        "holder turns 65. **Beyond medical** (the engine's, since 2026-12-09): the "
        "balance beyond what the later plan years' medical costs will use, over the years "
        "left. **Even** (MVP1 step 2b's): the whole balance over the years left. **None:** "
        "no floor (the HSA still pays for anything from 65). The last year is the plan's "
        "last; Owl's planned HSA draw is in its plan at its own spending.",
        "- **B0h / B0:** the base plan's rows by the engine's rule, B0h (from 65 the HSA, "
        "still drawn last, pays for anything, the part above the year's medical costs "
        "taxed as ordinary income), and by the study's B0 (the HSA within the year's "
        "medical costs in every year). B0h's are the engine's yearly rows for the plan as "
        "it stands.",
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
    off = sorted(
        (r for r in answered if r["owl_target_vs_exact"]["max_year"] > MATERIAL),
        key=lambda r: -r["owl_target_vs_exact"]["max_year"],
    )
    lines.append(
        "- The income cap's target: Owl's charged ordinary income differs from the exact "
        f"ordinary income of its own flows by more than $50 in a year on {len(off)} records"
        + (
            "; largest "
            + ", ".join(
                f"{r['record_id']} {_money(r['owl_target_vs_exact']['signed'])} in "
                f"{r['owl_target_vs_exact']['year']} (Owl's loop: {r['owl_loop']})"
                for r in off[:4]
            )
            if off
            else ""
        )
        + "."
    )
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
            _owl_target_line(answered, name, label),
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
    lines += _floor_lines(answered)
    lines += _base_lines(answered)
    lines += [
        "",
        "## By record",
        "",
        "Largest difference in a year, ours less Owl's: federal tax and the total "
        "(taxes and Medicare) under each check, then V0h's conversions and heirs "
        "against Owl's, the income cap's cut on V0h's conversions at the exact target and "
        "at Owl's charged target, whether the mean path is funded (V0 / V0h), V0h's last "
        "year under each HSA floor (the share of the need funded: beyond medical / even / "
        "none) and whether the base plan's mean path is funded (B0h / B0).",
        "",
        "| Record | Filing | State | Solved for | Owl's loop | Federal, exact | "
        "Total, exact | Total, V0 | Total, V0h | Conversions V0h | Heirs V0h | "
        "Cap cut V0h, exact / Owl's | Funded V0 / V0h | Last year V0h by floor | "
        "Funded B0h / B0 |",
        "|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|",
    ]

    def signed(d: dict) -> str:
        return f"{d['signed']:+,.0f} ({d['year']})" if d["max_year"] >= 0.5 else "0"

    def yes(r: dict, name: str) -> str:
        return "yes" if r[name]["mean_path"]["funded"] else "no"

    def base_yes(r: dict, name: str) -> str:
        return "yes" if r["base"][name]["mean_path"]["funded"] else "no"

    def last_years(r: dict) -> str:
        floors = r["v0h"]["floors"]
        return " / ".join(f"{floors[f]['last_year']['funded_share']:.1%}" for f in FLOORS)

    for r in answered:
        c = r["checks"]
        lines.append(
            f"| {r['record_id']} | {r['filing_status']} | {r['state']} | {r['objective']} "
            f"| {r['owl_loop']} | {signed(c['exact']['federal'])} "
            f"| {signed(c['exact']['total'])} | {signed(c['v0']['total'])} "
            f"| {signed(c['v0h']['total'])} | {signed(r['v0h']['conversions'])} "
            f"| {r['v0h']['heirs_vs_owl']:+,.0f} "
            f"| {r['v0h']['income_cap']['conversions_cut']:,.0f} / "
            f"{r['v0h']['income_cap_owl_target']['conversions_cut']:,.0f} "
            f"| {yes(r, 'v0')} / {yes(r, 'v0h')} | {last_years(r)} "
            f"| {base_yes(r, 'B0h')} / {base_yes(r, 'B0')} |"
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
        (HERE / "tax_check.md").write_text(
            _markdown(saved["rows"], saved["planning_date"], saved.get("versions"))
        )
        return 0
    from analyst_agent.config import Settings

    ids = records.record_ids(args.draws)
    started = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        rows = list(pool.map(_one, ids))
    planning_date = Settings().planning_date
    versions = engine_versions()
    (HERE / "tax_check.json").write_text(
        json.dumps(
            {
                "planning_date": planning_date,
                "versions": versions,
                "workers": args.workers,
                "total_s": round(time.monotonic() - started, 1),
                "rows": rows,
            },
            indent=1,
        )
        + "\n"
    )
    text = _markdown(rows, planning_date, versions)
    (HERE / "tax_check.md").write_text(text)
    print(text.split("\n## By record")[0])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
