"""Both plans of every MVP1 record, as the Owl engine simulates them with the replay.

For each record, through the real engines (`owl_engines`, market set ``loop-v0``):
the optimized plan replayed by its rule (V0h) and the base plan by the fixed order (B0h),
with the seven figures of each, success V0h minus B0h, how many paths were funded only
within the solve's precision ("rescued"), the share of paths on which a planned draw
met an empty account, by kind, the HSA money left at the end of the plan, and the wall
time of each simulation. A record the replay does not cover is listed with the note the
advisor would get. Writes ``replay_table.json`` and ``replay_table.md`` next to this
file.

    OMP_NUM_THREADS=1 uv run --group owl python -m benchmark.mvp1.replay_table [--workers 4]
    uv run python -m benchmark.mvp1.replay_table --markdown-only   # rewrite the .md only

Each record also runs both plans through the counterfactual tools' simulator, for the
paths it rescued, and checks that its figures are the single run's (stage 0). No model
tokens; about ten minutes on four workers.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from . import records
from .convert import ConvertRefused, record_to_plan

HERE = Path(__file__).resolve().parent
MARKET_SET = "loop-v0"
KINDS = ("taxable", "tax_deferred", "tax_free", "hsa", "roth_conversion", "any")


def hsa_left(core, strategy, scenario, bank) -> dict:
    """The HSA money a plan leaves at the end, on the paths the engine counts as funded
    (`hsa_left_on`), for a strategy of ``core`` replayed by the engine's rule for it."""
    from analyst_agent.engines.owl import market, replay

    case = core.case_inputs(scenario)
    plan = core.plan_inputs(strategy)
    target, tolerance = core.target(), core.success_tolerance()
    rates = market.paths(scenario, bank, case.N)
    R = replay.rule_inputs(case, plan, target)
    return hsa_left_on(R, rates, replay.variant_for(plan), target, tolerance)


def hsa_left_on(R, rates, variant, target: float, tolerance: float) -> dict:
    """The HSA money a plan leaves at the end, on the paths the engine counts as funded:
    the main replay's funded paths, and the paths rescued within the solve's precision,
    from the rescue replay (`replay.rule.figures_v`). Today's dollars, through the replay
    with its yearly flows on the simulation's own paths. ``R`` is the plan's rule inputs
    (`replay.rule_inputs`), ``rates`` the paths and ``variant`` the rule."""
    from analyst_agent.engines.owl.replay import rule

    N = R.P.N
    main = rule.replay_v(R, rates, variant, rule.PRIMARY, detail=True)
    funded = main["success"].copy()
    nominal = main["bal_n"][:, 3, N].copy()
    left = nominal / main["gamma"][:, N]
    failing = np.flatnonzero(~funded)
    if tolerance > 0 and len(failing):
        again = rule.replay_v(
            R, rates[failing], variant, rule.PRIMARY, need_real=target * (1 - tolerance),
            detail=True,
        )  # fmt: skip
        rescued = failing[again["success"]]
        funded[rescued] = True
        nominal[rescued] = again["bal_n"][again["success"], 3, N]
        left[rescued] = nominal[rescued] / again["gamma"][again["success"], N]
    reaches_65 = int(R.P.n65) < N
    if not funded.any():
        return {"rule": variant.name, "funded": 0, "reaches_65": reaches_65}
    return {
        "rule": variant.name,
        "funded": int(funded.sum()),
        "reaches_65": reaches_65,
        "median": float(np.median(left[funded])),
        "over_1k": float((left[funded] > 1000.0).mean()),
        "max_nominal": float(nominal[funded].max()),
    }


def _one(rid: str) -> dict:
    from analyst_agent.config import Settings
    from analyst_agent.counterfactual import BASE, strategy_from_optimize
    from analyst_agent.engines import CannotRepresent
    from analyst_agent.engines.owl import owl_engines
    from analyst_agent.placeholders import MARKET_SETS

    engines = owl_engines(Settings())
    market_set = MARKET_SETS[MARKET_SET]
    spec, _ = records.split_id(rid)
    rec = records.record(rid)
    row: dict = {"record_id": rid, "spec": spec, "filing_status": rec["filing_status"]}
    try:
        plan = record_to_plan(rec, rid, spec=spec).plan
    except ConvertRefused as error:
        return row | {"status": "convert_refused", "note": str(error)}
    simulator = engines.simulator
    # The run's order: the base plan first, so a refusal comes before any solve.
    started = time.monotonic()
    try:
        base = simulator.simulate(plan, None, market_set)
    except CannotRepresent as error:
        return row | {"status": error.reason_code, "note": str(error)}
    base_s = time.monotonic() - started
    try:
        solution = engines.optimizer.optimize(plan, "s1")
    except CannotRepresent as error:
        return row | {"status": error.reason_code, "note": str(error)}
    started = time.monotonic()
    try:
        optimized = simulator.simulate(plan, solution, market_set)
    except CannotRepresent as error:
        return row | {"status": error.reason_code, "note": str(error)}
    optimized_s = time.monotonic() - started

    # The counterfactual tools' simulator on the same draws: the paths each plan
    # rescued, and a check that its figures are the single run's.
    optimizer, scenario_simulator = engines.counterfactual.for_plan(plan)
    core = scenario_simulator.core
    bank = engines.counterfactual.bank(plan, market_set)
    scenario = engines.counterfactual.library().resolve(BASE)
    strategies = {"base": core.as_it_stands(), "optimized": strategy_from_optimize(solution)}
    paired = {
        key: scenario_simulator.simulate_under(strategy, scenario, bank)
        for key, strategy in strategies.items()
    }
    hsa = {key: hsa_left(core, strategy, scenario, bank) for key, strategy in strategies.items()}
    need = solution.need
    return row | {
        "status": "answered",
        "objective": solution.objective,
        "need": "short" if need is not None and need.short else "funded",
        "target": core.target(),
        "tolerance": core.success_tolerance(),
        "base": {
            "metrics": base.metrics,
            "empty_account_draws": base.empty_account_draws,
            "rescued": int(paired["base"].per_path["rescued"].sum()),
            "hsa_left": hsa["base"],
            "wall_s": round(base_s, 2),
        },
        "optimized": {
            "metrics": optimized.metrics,
            "empty_account_draws": optimized.empty_account_draws,
            "rescued": int(paired["optimized"].per_path["rescued"].sum()),
            "hsa_left": hsa["optimized"],
            "wall_s": round(optimized_s, 2),
        },
        "stage_0": dict(paired["base"].figures) == base.metrics
        and dict(paired["optimized"].figures) == optimized.metrics,
    }


def _versions_line(versions: dict | None) -> str:
    """The engine and scenario library a table was made with, for its header."""
    if not versions:
        return ""
    return f" Engine `{versions['engine']}`, scenario library `{versions['library']}`."


def engine_versions() -> dict:
    """The engine's version (Owl, the adapter and the replay) and the version of the
    scenario library in use (`market.owl_library`, which `benchmark.mvp1.study` may have
    replaced), as the tables record them."""
    from analyst_agent.config import Settings
    from analyst_agent.engines.owl import market, owl_engines

    return {
        "engine": owl_engines(Settings()).simulator.version,
        "library": market.owl_library().version,
    }


def _stats(values: list[float]) -> str:
    return (
        f"mean {statistics.fmean(values):.3f}, median {statistics.median(values):.3f}, "
        f"range {min(values):.3f} to {max(values):.3f}"
    )


def tolerance_stats(values: list[float]) -> str:
    """The success tolerances over the records, in percent to three places, so one just
    above 0.1% does not print as 0.1%."""
    return (
        f"mean {statistics.fmean(values):.3%}, median {statistics.median(values):.3%}, "
        f"range {min(values):.3%} to {max(values):.3%}"
    )


def _markdown(rows: list[dict], planning_date: str, versions: dict | None = None) -> str:
    answered = [r for r in rows if r["status"] == "answered"]
    refused = [r for r in rows if r["status"] != "answered"]
    lines = [
        "# Both plans of each MVP1 record, replayed",
        "",
        f"Owl plans pinned to {planning_date}; base assumptions, under which the 2025 tax "
        f"law has no end date; market set `{MARKET_SET}` (1,000 paths, seed 1001); written "
        "by `benchmark/mvp1/replay_table.py`." + _versions_line(versions),
        "",
        "- **V0h:** the optimized plan, replayed by its own rule (shares with guardrails): "
        "Owl's planned shares, the RMD floor, and an income cap that holds each year's "
        "ordinary income to the exact ordinary income of the plan's own flows (taxable "
        "Social Security by IRS Publication 915 on them), cutting conversions first. "
        "From the year the HSA holder turns 65 the HSA pays for anything: the plan's own "
        "share stays within the year's medical costs, the top-up may draw all of it (the "
        "part beyond the year's medical costs only after Roth), and each year draws at "
        "least the HSA's balance beyond what the later years' medical costs will use, "
        "over the plan years left, so it is empty at the plan's end. The part of a year's "
        "draw above its medical costs is taxed as ordinary income. Before 65 it pays at "
        "most the year's medical costs.",
        "- **B0h:** the base plan as it stands, replayed by the fixed order: no Roth "
        "conversion; the RMD, then taxable, pre-tax beyond the RMD, Roth, and the HSA "
        "last. Before the HSA holder turns 65 the HSA pays at most the year's medical "
        "costs; from that year it pays for anything, the part above the year's medical "
        "costs taxed as ordinary income, with no spend-down.",
        "- **Plan solved for:** what Owl solved the optimized plan for. `maxBequest` is "
        "the largest estate that funds the need. `maxSpending` is the most the plan can "
        "spend, with no bequest: the need is short, or Owl could not settle the estate "
        "solve.",
        "- **Need:** funded means the plan funds the stated need. Short means it cannot, "
        "and every figure of both plans is judged at the most it can fund (see "
        "`need_table.md`).",
        "- **Target:** the spending each path must fund, today's dollars a year: Owl's "
        "need when funded, the most the plan can fund when short.",
        "- **Success:** share of paths on which the plan funds the target in every year. A "
        "path that misses by less than the tolerance is funded; **Rescued** counts those "
        "paths, of 1,000. The tolerance is the solve's precision on spending: 0.1% for "
        "the largest estate, which holds spending at the need, and the solve's gap, at "
        "least 0.1%, for the most the plan can spend.",
        "- **Empty-account draws:** share of paths on which a planned draw (or Roth "
        "conversion) met an empty account at least once, V0h only (B0h plans no draw). "
        "From the year the HSA holder turns 65, V0h's HSA is not counted: the rule "
        "spends it down on purpose.",
        "- **HSA left:** the HSA money at the end of the plan on the funded paths (rescued "
        "ones included), today's dollars: the median, and the share of funded paths with "
        "more than $1,000 left. The heirs pay their tax rate on it.",
        "- **Wall:** seconds for one simulation (seven figures), on one of the run's "
        "workers (`workers` in the JSON). B0h's includes resolving the need with Owl, "
        "which the run's first simulation does.",
        "- **Stage 0:** the counterfactual tools' simulator gives the single run's figures "
        "on the same draws.",
        "- **Risks:** the drop in success under each stress: healthcare, early "
        "retirement, inflation.",
        "",
    ]
    if not answered:
        return "\n".join(lines + ["No record was answered."]) + "\n"
    v0 = [r["optimized"]["metrics"]["probability_of_success"] for r in answered]
    b0 = [r["base"]["metrics"]["probability_of_success"] for r in answered]
    hsa = {
        plan: [r[plan]["hsa_left"] for r in answered if r[plan]["hsa_left"]["funded"]]
        for plan in ("optimized", "base")
    }
    reach = [h for h in hsa["optimized"] if h["reaches_65"]]
    diff = [a - b for a, b in zip(v0, b0, strict=True)]
    walls = [r[p]["wall_s"] for r in answered for p in ("base", "optimized")]
    tolerance = [r["tolerance"] for r in answered]
    rescued_v0 = [r["optimized"]["rescued"] for r in answered]
    rescued_b0 = [r["base"]["rescued"] for r in answered]
    shares = {
        kind: [r["optimized"]["empty_account_draws"][kind] for r in answered] for kind in KINDS
    }
    base_any = sum(1 for r in answered if r["base"]["empty_account_draws"].get("any"))
    lines += [
        "## Headline",
        "",
        f"- Records: {len(rows)}; answered {len(answered)}; handed off {len(refused)}.",
        f"- Success, V0h: {_stats(v0)}.",
        f"- Success, B0h: {_stats(b0)}.",
        f"- V0h minus B0h: {_stats(diff)}; V0h below B0h on {sum(d < 0 for d in diff)} of "
        f"{len(answered)} records, equal on {sum(d == 0 for d in diff)}.",
        "- HSA left at the end, funded paths, today's dollars: V0h median over records "
        f"{statistics.median(h['median'] for h in hsa['optimized']):,.0f} (most "
        f"{max(h['median'] for h in hsa['optimized']):,.0f}), more than $1,000 left on "
        f"{statistics.fmean(h['over_1k'] for h in hsa['optimized']):.1%} of funded paths; "
        f"B0h median {statistics.median(h['median'] for h in hsa['base']):,.0f}, more "
        f"than $1,000 left on {statistics.fmean(h['over_1k'] for h in hsa['base']):.1%}. "
        f"The HSA holder is 65 before the plan ends on {len(reach)} records; on those, V0h "
        f"leaves at most ${max((h['max_nominal'] for h in reach), default=0.0):,.2f} on "
        "any funded path.",
        f"- Tolerance: {tolerance_stats(tolerance)}; above 0.1% on "
        f"{sum(t > 1e-3 for t in tolerance)} of {len(answered)} records.",
        f"- Rescued paths, V0h: {sum(rescued_v0)} on {sum(n > 0 for n in rescued_v0)} records "
        f"(at most {max(rescued_v0)}); B0h: {sum(rescued_b0)} on "
        f"{sum(n > 0 for n in rescued_b0)} records (at most {max(rescued_b0)}).",
        "- Empty-account draws, V0h, mean share of paths by kind: "
        + ", ".join(f"{k} {statistics.fmean(v):.3f}" for k, v in shares.items())
        + f"; B0h above zero on {base_any} records.",
        f"- Wall time per simulation: median {statistics.median(walls):.2f} s, "
        f"max {max(walls):.2f} s.",
        f"- Counterfactual simulator equals the single run (stage 0) on "
        f"{sum(bool(r['stage_0']) for r in answered)} of {len(answered)} records.",
        "",
        "## Success, rescues, empty accounts and time",
        "",
        "| Record | Filing | Plan solved for | Need | Target ($/yr) | Tolerance | Success V0h "
        "| Success B0h | V0h - B0h | Rescued V0h | Rescued B0h | Empty, any | Empty, conversion "
        "| Wall V0h (s) | Wall B0h (s) |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in answered:
        o, b = r["optimized"], r["base"]
        sv, sb = o["metrics"]["probability_of_success"], b["metrics"]["probability_of_success"]
        lines.append(
            f"| {r['record_id']} | {r['filing_status']} | {r['objective']} | {r['need']} "
            f"| ${r['target']:,.0f} | {r['tolerance']:.4f} | {sv:.3f} | {sb:.3f} "
            f"| {sv - sb:+.3f} | {o['rescued']} "
            f"| {b['rescued']} | {o['empty_account_draws']['any']:.3f} "
            f"| {o['empty_account_draws']['roth_conversion']:.3f} | {o['wall_s']:.2f} "
            f"| {b['wall_s']:.2f} |"
        )
    lines += [
        "",
        "## The other figures",
        "",
        "Sustainable spending, median heirs and the HSA left in today's dollars; shortfall "
        "severity and the risks as shares (risks: the drop in success under the "
        "healthcare / early retirement / inflation stress). HSA left: the median on "
        "funded paths, and the share of funded paths with more than $1,000 left.",
        "",
        "| Record | Spending V0h | Spending B0h | Heirs V0h | Heirs B0h | Shortfall V0h "
        "| Shortfall B0h | Risks V0h | Risks B0h | HSA left V0h | HSA left B0h |",
        "|---|---:|---:|---:|---:|---:|---:|---|---|---|---|",
    ]

    def risks(m: dict) -> str:
        return " / ".join(
            f"{m[k]:.3f}" for k in ("healthcare_risk", "early_retirement_risk", "inflation_risk")
        )

    def left(h: dict) -> str:
        if not h["funded"]:
            return "no funded path"
        return f"${h['median']:,.0f} / {h['over_1k']:.3f}"

    for r in answered:
        o, b = r["optimized"]["metrics"], r["base"]["metrics"]
        lines.append(
            f"| {r['record_id']} | ${o['sustainable_spending']:,.0f} "
            f"| ${b['sustainable_spending']:,.0f} | ${o['median_net_to_heirs']:,.0f} "
            f"| ${b['median_net_to_heirs']:,.0f} | {o['shortfall_severity']:.3f} "
            f"| {b['shortfall_severity']:.3f} | {risks(o)} | {risks(b)} "
            f"| {left(r['optimized']['hsa_left'])} | {left(r['base']['hsa_left'])} |"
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
        help="rewrite replay_table.md from replay_table.json without simulating",
    )
    args = parser.parse_args(argv)
    if args.markdown_only:
        saved = json.loads((HERE / "replay_table.json").read_text())
        (HERE / "replay_table.md").write_text(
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
    (HERE / "replay_table.json").write_text(
        json.dumps(
            {
                "planning_date": planning_date,
                "versions": versions,
                "market_set": MARKET_SET,
                "workers": args.workers,
                "total_s": round(time.monotonic() - started, 1),
                "rows": rows,
            },
            indent=1,
        )
        + "\n"
    )
    text = _markdown(rows, planning_date, versions)
    (HERE / "replay_table.md").write_text(text)
    print(text.split("\n## Success")[0])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
