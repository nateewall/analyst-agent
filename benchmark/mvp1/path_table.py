"""What each simulated path did, for both plans of every MVP1 record (cashflow phases,
build step 1).

For each record, through the real engines (`owl_engines`, market set ``loop-v0``): the
paths funded by each plan, by both, and by only one; whether the engine's path outcomes
(`SimulatedPaths`) reproduce its own metrics (the probability of success, the shortfall
severity and the three stress risks); the estate on the mean path before and after
heirs' tax; the mean-path years short of the need, at the simulator's precision and
within the success tolerance; and what the tax-detail switch costs: seconds and peak
memory of a simulation with it on and off, whether the results are the same either way,
and the size of the path outcomes the log holds. Writes ``path_table.json`` and
``path_table.md`` next to this file.

    OMP_NUM_THREADS=1 uv run --group owl python -m benchmark.mvp1.path_table --draws 14
    uv run python -m benchmark.mvp1.path_table --markdown-only   # rewrite the .md only

No model tokens; about 70 to 85 minutes on three workers at 14 draws (252 records). The
timings are measured on a worker while the others run, so they are comparable within a
record, on and off, more than between records.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
import tracemalloc
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from . import records
from .convert import ConvertRefused, record_to_plan
from .replay_table import _versions_line, engine_versions

HERE = Path(__file__).resolve().parent
MARKET_SET = "loop-v0"
SUBJECTS = ("base", "optimized")
RISKS = {
    "healthcare": "healthcare_risk",
    "early": "early_retirement_risk",
    "inflation": "inflation_risk",
}
# Timed simulations a plan with the switch on and with it off, taken in turn; the
# fastest of each is kept.
REPEATS = 2


def equalities(paths, metrics: dict) -> dict:
    """Whether the path outcomes reproduce the engine's metrics, exactly: the share of
    paths never short is the probability of success, the median cut over the failing
    paths is the shortfall severity, and each stress risk is the unstressed funded
    share on the stress paths less the stressed one."""
    funded = np.array([year is None for year in paths.first_short_plan_year])
    shortfall = np.array(paths.shortfall)
    failing = ~funded
    severity = float(np.median(shortfall[failing])) if failing.any() else 0.0
    k = paths.stress_paths
    base_rate = float(funded[:k].mean())
    risks = {
        metric: base_rate - float(np.array(paths.stress_funded[stress]).mean()) == metrics[metric]
        for stress, metric in RISKS.items()
    }
    return {
        "success": float(funded.mean()) == metrics["probability_of_success"],
        "severity": severity == metrics["shortfall_severity"],
        "risks": all(risks.values()),
    }


def _timed(simulator, plan, solution, market_set) -> dict:
    """One plan simulated ``REPEATS`` times with the switch on and off in turn: each
    way's last result and fastest time in seconds. The switch is left on."""
    out: dict = {True: [None, float("inf")], False: [None, float("inf")]}
    try:
        for _ in range(REPEATS):
            for detail in (True, False):
                simulator.path_tax_detail = detail
                started = time.perf_counter()
                result = simulator.simulate(plan, solution, market_set)
                out[detail] = [result, min(out[detail][1], time.perf_counter() - started)]
    finally:
        simulator.path_tax_detail = True
    return out


def _peak(simulator, plan, solution, market_set, detail: bool) -> int:
    """The peak memory of one simulation with the switch as given, in bytes, by Python's
    allocation tracer (slow, so only on a record's first draw). The switch is left on."""
    simulator.path_tax_detail = detail
    tracemalloc.start()
    try:
        simulator.simulate(plan, solution, market_set)
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
        simulator.path_tax_detail = True


def _one(rid: str) -> dict:
    from analyst_agent.config import Settings
    from analyst_agent.engines import CannotRepresent
    from analyst_agent.engines.owl import owl_engines
    from analyst_agent.placeholders import MARKET_SETS

    engines = owl_engines(Settings())
    market_set = MARKET_SETS[MARKET_SET]
    spec, draw = records.split_id(rid)
    rec = records.record(rid)
    row: dict = {"record_id": rid, "spec": spec, "filing_status": rec["filing_status"]}
    try:
        plan = record_to_plan(rec, rid, spec=spec).plan
    except ConvertRefused as error:
        return row | {"status": "convert_refused", "note": str(error)}
    simulator = engines.simulator
    # The run's order, the base plan first, which also resolves the need and solves
    # the plans, so the timed simulations below replay only.
    try:
        first = {"base": simulator.simulate(plan, None, market_set)}
        solution = engines.optimizer.optimize(plan, "s1")
        first["optimized"] = simulator.simulate(plan, solution, market_set)
    except CannotRepresent as error:
        return row | {"status": error.reason_code, "note": str(error)}
    solutions = {"base": None, "optimized": solution}
    out = row | {
        "status": "answered",
        "need": "short" if solution.need is not None and solution.need.short else "funded",
    }
    for subject in SUBJECTS:
        # The trace the run's own simulation kept, before the timed ones replace it.
        trace = simulator.path_trace(plan, solutions[subject], market_set)
        timed = _timed(simulator, plan, solutions[subject], market_set)
        (on, on_s), (off, off_s) = timed[True], timed[False]
        if draw == 0:
            peaks = [
                _peak(simulator, plan, solutions[subject], market_set, d) for d in (True, False)
            ]
        else:
            peaks = None
        result = first[subject]
        n = len(result.yearly)
        logged = json.dumps(result.paths.model_dump(mode="json")) + json.dumps(
            result.estate.model_dump(mode="json")
        )
        out[subject] = {
            "metrics": result.metrics,
            "equalities": equalities(result.paths, result.metrics),
            "same_on_and_off": on == result and off == result,
            "trace_shape": list(trace.tax_to_date.shape) if trace is not None else None,
            "trace_ok": trace is not None
            and trace.tax_to_date.shape == trace.savings.shape == (market_set.paths, n + 1)
            and bool((np.diff(trace.tax_to_date, axis=1) >= -1e-9).all()),
            "estate": result.estate.model_dump(),
            "years": n,
            "short_years": sum(not y.funded for y in result.yearly),
            "short_years_within_tolerance": sum(
                not y.funded_within_tolerance for y in result.yearly
            ),
            "on_s": round(on_s, 4),
            "off_s": round(off_s, 4),
            "on_peak_mb": round(peaks[0] / 2**20, 2) if peaks else None,
            "off_peak_mb": round(peaks[1] / 2**20, 2) if peaks else None,
            "logged_bytes": len(logged.encode()),
        }
    # Paired path by path (the per-path years are not saved: a thousand a plan).
    base = np.array([y is None for y in first["base"].paths.first_short_plan_year])
    optimized = np.array([y is None for y in first["optimized"].paths.first_short_plan_year])
    out["funded"] = {
        "base": int(base.sum()),
        "optimized": int(optimized.sum()),
        "both": int((base & optimized).sum()),
        "only_base": int((base & ~optimized).sum()),
        "only_optimized": int((optimized & ~base).sum()),
        "neither": int((~base & ~optimized).sum()),
    }
    return out


def _stats(values: list[float], unit: str = "", places: int = 2) -> str:
    def f(v: float) -> str:
        return f"{v:,.{places}f}{unit}"

    return (
        f"median {f(statistics.median(values))}, mean {f(statistics.fmean(values))}, "
        f"range {f(min(values))} to {f(max(values))}"
    )


def _markdown(rows: list[dict], planning_date: str, versions: dict | None = None) -> str:
    answered = [r for r in rows if r["status"] == "answered"]
    refused = [r for r in rows if r["status"] != "answered"]
    lines = [
        "# What each path did, both plans of each MVP1 record",
        "",
        f"Owl plans pinned to {planning_date}; base assumptions; market set `{MARKET_SET}` "
        "(1,000 paths, seed 1001); written by `benchmark/mvp1/path_table.py` (cashflow "
        "phases, build step 1)." + _versions_line(versions),
        "",
        "- **Funded:** paths on which a plan funds the need in every year, within the "
        "success tolerance (the engine's probability of success, as a count of 1,000). "
        "**Both**, **only base** and **only optimized** pair the two plans path by path.",
        "- **Equalities:** the engine's path outcomes reproduce its own metrics exactly: "
        "the share of paths never short is the probability of success, the median cut "
        "over failing paths is the shortfall severity, and each stress risk is the "
        "unstressed funded share on the stress paths less the stressed one.",
        "- **Same on and off:** the result with the tax-detail switch on equals the result "
        "with it off, and both equal the run's first simulation.",
        "- **Estate:** on the mean path, today's dollars: the balances after the last year "
        "(before heirs' tax) and what heirs keep once taxed (after).",
        "- **Short years:** mean-path years whose spending is below the need, at the "
        "simulator's own precision (`funded`) and within the success tolerance "
        "(`funded_within_tolerance`).",
        "- **Seconds, memory:** one simulation of one plan with the switch on and off, "
        f"taken in turn, the fastest of {REPEATS} each way; and, on each spec's first "
        "record, its peak memory (Python's allocation tracer). **Logged:** the size of "
        "the path outcomes and the estate in an `engine_run` record, as JSON.",
        "",
    ]
    if not answered:
        return "\n".join(lines + ["No record was answered."]) + "\n"
    sims = [r[s] for r in answered for s in SUBJECTS]
    held = {
        name: sum(all(s["equalities"][name] for s in (r["base"], r["optimized"])) for r in answered)
        for name in ("success", "severity", "risks")
    }
    same = sum(r["base"]["same_on_and_off"] and r["optimized"]["same_on_and_off"] for r in answered)
    traced = sum(r["base"]["trace_ok"] and r["optimized"]["trace_ok"] for r in answered)
    on = [s["on_s"] for s in sims]
    off = [s["off_s"] for s in sims]
    extra = [100 * (s["on_s"] - s["off_s"]) / s["off_s"] for s in sims]
    on_total, off_total = sum(on), sum(off)
    measured = [s for s in sims if s["on_peak_mb"] is not None]
    peak_extra = [s["on_peak_mb"] - s["off_peak_mb"] for s in measured]
    logged = [s["logged_bytes"] / 1000 for s in sims]
    totals = {key: sum(r["funded"][key] for r in answered) for key in answered[0]["funded"]}
    some_only_base = sum(r["funded"]["only_base"] > 0 for r in answered)
    short = {
        s: (
            sum(r[s]["short_years"] > 0 for r in answered),
            sum(r[s]["short_years_within_tolerance"] > 0 for r in answered),
        )
        for s in SUBJECTS
    }
    lines += [
        "## Headline",
        "",
        f"- Records: {len(rows)}; answered {len(answered)}; handed off {len(refused)}.",
        f"- Equalities, both plans: success on {held['success']}, shortfall severity on "
        f"{held['severity']}, the three stress risks on {held['risks']}, of "
        f"{len(answered)} records.",
        f"- Same result with the switch on and off on {same} of {len(answered)} records; "
        f"the trace kept, both arrays shaped (1,000, years + 1) and its tax to date never "
        f"falling, on {traced}.",
        f"- Paths funded, summed over records: base {totals['base']:,}, optimized "
        f"{totals['optimized']:,}; by both {totals['both']:,}, only the base plan "
        f"{totals['only_base']:,}, only the optimized plan {totals['only_optimized']:,}, "
        f"neither {totals['neither']:,}. Some path funded only by the base plan on "
        f"{some_only_base} records.",
        f"- Mean-path years short, records with any: base {short['base'][0]} at the "
        f"simulator's precision, {short['base'][1]} within the tolerance; optimized "
        f"{short['optimized'][0]} and {short['optimized'][1]}.",
        f"- Seconds a simulation, switch on: {_stats(on, ' s')}; off: {_stats(off, ' s')}. "
        f"In all, on {on_total:,.1f} s and off {off_total:,.1f} s, "
        f"{100 * (on_total - off_total) / off_total:+.1f}%; per simulation "
        f"{_stats(extra, '%', 1)}.",
        f"- Peak memory a simulation, on each spec's first record ({len(measured)} "
        f"simulations), on less off: {_stats(peak_extra, ' MB')}; on: "
        f"{_stats([s['on_peak_mb'] for s in measured], ' MB', 1)}.",
        f"- Path outcomes and estate as logged: {_stats(logged, ' KB', 1)} a simulation.",
        "",
        "## Records",
        "",
        "| Record | Need | Funded base | Funded optimized | Both | Only base | Only optimized "
        "| Equalities | Same on/off | Estate before / after, base | Estate before / after, "
        "optimized | Short years base (tol.) | Short years opt. (tol.) | s on / off, base "
        "| s on / off, opt. |",
        "|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|",
    ]

    def ok(r: dict) -> str:
        return (
            "yes"
            if all(all(r[s]["equalities"].values()) for s in SUBJECTS)
            else "NO: "
            + ", ".join(
                f"{s} {k}" for s in SUBJECTS for k, v in r[s]["equalities"].items() if not v
            )
        )

    def estate(s: dict) -> str:
        e = s["estate"]
        return f"${e['before_heirs_tax']:,.0f} / ${e['after_heirs_tax']:,.0f}"

    for r in answered:
        f, b, o = r["funded"], r["base"], r["optimized"]
        lines.append(
            f"| {r['record_id']} | {r['need']} | {f['base']} | {f['optimized']} | {f['both']} "
            f"| {f['only_base']} | {f['only_optimized']} | {ok(r)} "
            f"| {'yes' if b['same_on_and_off'] and o['same_on_and_off'] else 'NO'} "
            f"| {estate(b)} | {estate(o)} "
            f"| {b['short_years']} ({b['short_years_within_tolerance']}) "
            f"| {o['short_years']} ({o['short_years_within_tolerance']}) "
            f"| {b['on_s']:.2f} / {b['off_s']:.2f} | {o['on_s']:.2f} / {o['off_s']:.2f} |"
        )
    if refused:
        lines += ["", "## Handed off", ""]
        for r in refused:
            lines.append(f"- {r['record_id']} ({r['status']}): {r['note']}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--draws", type=int, default=14)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument(
        "--markdown-only",
        action="store_true",
        help="rewrite path_table.md from path_table.json without simulating",
    )
    args = parser.parse_args(argv)
    if args.markdown_only:
        saved = json.loads((HERE / "path_table.json").read_text())
        (HERE / "path_table.md").write_text(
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
    (HERE / "path_table.json").write_text(
        json.dumps(
            {
                "planning_date": planning_date,
                "versions": versions,
                "market_set": MARKET_SET,
                "draws": args.draws,
                "workers": args.workers,
                "total_s": round(time.monotonic() - started, 1),
                "rows": rows,
            },
            indent=1,
        )
        + "\n"
    )
    text = _markdown(rows, planning_date, versions)
    (HERE / "path_table.md").write_text(text)
    print(text.split("\n## Records")[0])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
