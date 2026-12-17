"""The cashflow phases of every MVP1 record (cashflow phases, build step 2).

Each record runs as the harness runs it: the Owl engines on market set ``loop-v0``, the
interim weakness library and the scripted policy (no model call), into an in-memory log.
For each answered record the table keeps the comparison's phases (`Comparison.phases`,
`changes`, `rollup`): the cut, each plan's sums in each phase, how each line moved
against its floor, the bracket in most years, the swaps, and how the phases add up; and
checks the identities the phases rest on (taxable income is ordinary income less the
deduction, total tax is its five parts, the phases' tax adds to lifetime tax, the phases
partition the plan's years). It holds no weakness count: placing weaknesses in phases
is build step 3.

The totals are printed beside the counts measured when the phases were designed. Those
were measured with the outline's floors (shares of the need); this run uses the floors
of `analyst_agent.phases.rules`, so a count a floor decides may differ, and every other
count must match. The spec's three worked examples are printed figure for figure.

Writes ``phase_table.json`` and ``phase_table.md`` next to this file and exits non-zero
when an identity fails or a count no floor decides differs from the design's.

    OMP_NUM_THREADS=1 uv run --group owl python -m benchmark.mvp1.phase_table --draws 14
    uv run python -m benchmark.mvp1.phase_table --markdown-only   # rewrite the .md only

No model tokens.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from pathlib import Path

from . import records
from .convert import ConvertRefused, record_to_plan
from .replay_table import _versions_line, engine_versions

HERE = Path(__file__).resolve().parent
MARKET_SET = "loop-v0"
SUBJECTS = ("base", "optimized")
KINDS = ("pre_ss", "partial_benefit", "full_benefit", "early_rmd", "last_ten")
SHORT = {
    "pre_ss": "pre-SS",
    "partial_benefit": "partial",
    "full_benefit": "full",
    "early_rmd": "early RMD",
    "last_ten": "last ten",
    "working": "working",
    "penalty": "penalty",
    "survivor": "survivor",
}
DECISION = ("roth_conversion", "pretax_withdrawal", "taxable_withdrawal", "roth_withdrawal")
LINE_NAMES = {
    "roth_conversion": "Roth conversions",
    "pretax_withdrawal": "Pre-tax withdrawals",
    "rmd": "Of which RMD",
    "taxable_withdrawal": "Taxable-account withdrawals",
    "roth_withdrawal": "Roth withdrawals",
    "hsa_withdrawal": "HSA withdrawals",
    "taxable_deposit": "Surplus reinvested",
    "taxable_income": "Taxable income",
    "bracket": "Bracket in most years",
    "total_tax": "Tax",
    "effective_rate": "Effective tax rate",
    "surcharge_years": "Medicare surcharge years",
    "short_years": "Years short of the need",
    "paths_funded": "Paths funded through the phase",
    "pretax_entering": "Pre-tax balance entering",
    "tax_paid_to_date": "Tax paid to date",
    "savings_held": "Savings held",
    "held_pretax": "Of which pre-tax",
    "held_taxable": "Of which taxable (market value)",
    "held_roth": "Of which Roth",
    "held_hsa": "Of which HSA",
}
# The spec's worked examples, printed figure for figure.
EXAMPLES = ("IV-1_r0", "BU-1_r0", "BR-7_r3")
# Identities: taxable income within a cent; total tax within 0.0201 of its five parts
# (each part is rounded to the cent); the phases' tax within a cent of lifetime tax.
TOL = {"taxable_income": 0.01, "tax_parts": 0.0201, "phases_tax": 0.01}

# The counts measured when the phases were designed (docs/agent-spec/cashflow-phases.md
# and the plan's expected counts), on the same 252 records. ``floor`` marks the ones a
# floor decides: they were measured with the outline's floors.
DESIGN = {
    "need": {"value": {"short": 57, "funded": 195}},
    "phases": {"value": 1055, "floor": False},
    "phases_by_kind": {"value": dict(zip(KINDS, (178, 124, 249, 252, 252), strict=True))},
    "lengths": {
        "value": dict(
            zip(KINDS, ([1, 4.5, 10], [2, 3, 5], [1, 5, 13], [11, 11, 13], [10] * 3), strict=True)
        )
    },
    "plan_years": {"value": dict(zip(KINDS, (895, 410, 1254, 2912, 2520), strict=True))},
    "plans_by_phases": {"value": {"3": 63, "4": 79, "5": 110}},
    "merged": {"value": 64},
    "markers_differ": {"value": 0},
    "no_full_benefit": {"value": ["IV-1_r12", "IV-1_r4", "IV-5_r6"]},
    "one_year": {"value": {"pre_ss": 22, "full_benefit": 12}},
    "short_plans": {"value": {"base": 57, "optimized": 19}},
    "swaps": {"value": dict(zip(KINDS, (3, 0, 0, 44, 22), strict=True))},
    "swaps_with_run_out": {"value": 66},
    "converted_share": {"value": dict(zip(KINDS, (48.4, 11.2, 19.7, 14.6, 6.1), strict=True))},
    "changed": {"value": dict(zip(KINDS, (178, 103, 204, 213, 238), strict=True)), "floor": True},
    "rmd_only": {"value": {"early_rmd": 32, "last_ten": 12}, "floor": True},
    "impact_only": {"value": 14, "floor": True},
    "must_say": {"value": 986, "floor": True},
    # The bracket readings use the bracket allowance, which is not a change floor.
    "bracket": {"value": {"lower": 423, "higher": 303, "tie_only": 20}},
    "no_strict_majority": {"value": 82},
    "lifetime_tax": {"value": {"lower": 211, "higher": 24, "same": 17}, "floor": True},
    "estate": {"value": {"higher": 195, "same": 57, "lower": 0}, "floor": True},
    "running_tax_year": {"value": 167, "floor": True},
    "lead": {
        "value": {
            "pre_ss": {"roth_conversion": 164, "pretax_withdrawal": 14},
            "partial_benefit": {
                "roth_conversion": 55,
                "pretax_withdrawal": 47,
                "taxable_withdrawal": 1,
            },
            "full_benefit": {
                "roth_conversion": 88,
                "pretax_withdrawal": 114,
                "roth_withdrawal": 2,
            },
            "early_rmd": {"roth_conversion": 1, "pretax_withdrawal": 212},
            "last_ten": {"pretax_withdrawal": 229, "roth_withdrawal": 9},
        },
        "floor": True,
    },
}


@cache
def _engines():
    from analyst_agent.config import Settings
    from analyst_agent.engines.owl import owl_engines

    return owl_engines(Settings())


def _settings():
    from analyst_agent.config import Settings

    return Settings(engines="owl", weaknesses="interim", policy="scripted", market_set=MARKET_SET)


def _deps(log=None):
    from analyst_agent.bootstrap import build_deps
    from analyst_agent.logs import MemoryLog

    return build_deps(_settings(), engines=_engines(), log=log or MemoryLog())


def _r(x: float | None, places: int = 2) -> float | None:
    return None if x is None else round(x, places)


def _side(figures) -> dict:
    """What the totals read of one plan's figures in a phase (the full figures are on
    the comparison the run logs)."""
    return {
        "roth_conversion": _r(figures.sums["roth_conversion"]),
        "short_years": figures.short_years,
        "surcharge_years": figures.surcharge_years,
        "paths_funded": figures.paths_funded,
        "pretax_runs_out": figures.pretax_runs_out,
    }


def _reading(reading) -> dict:
    return {"rates": list(reading.rates), "years": reading.years, "strict": reading.strict}


def _change(change) -> dict:
    return {
        "changed": change.changed,
        "lead": change.lead,
        "impact_moved": change.impact_moved,
        "moved": {line.line_id: line.moved for line in change.lines if line.moved != "same"},
        "bracket": {
            "base": _reading(change.bracket.base),
            "optimized": _reading(change.bracket.optimized),
            "moved": change.bracket.moved,
            "tie_only": change.bracket.tie_only,
        },
        "swaps": [
            {
                "line": s.line_id,
                "years_higher": s.years_higher,
                "years_lower": s.years_lower,
                "runs_out_by": s.runs_out_by,
                "spans": [
                    [p.first_year, p.last_year, _r(p.base), _r(p.optimized)] for p in s.spans
                ],
            }
            for s in change.swaps
        ],
    }


def _line(line) -> dict | None:
    if line is None:
        return None
    return {"base": _r(line.base, 6), "optimized": _r(line.optimized, 6), "moved": line.moved}


def _rollup(rollup) -> dict:
    return {
        "years": rollup.years,
        "lifetime_tax": _line(rollup.lifetime_tax),
        "first_rmd_year": rollup.first_rmd_year,
        "tax_before_first_rmd": _line(rollup.tax_before_first_rmd),
        "tax_from_first_rmd": _line(rollup.tax_from_first_rmd),
        "lifetime_rate": _line(rollup.lifetime_rate),
        "running_tax_below_after": rollup.running_tax_below_after,
        "estate_before_heirs_tax": _line(rollup.estate_before_heirs_tax),
        "estate_after_heirs_tax": _line(rollup.estate_after_heirs_tax),
    }


def printed_table(comparison) -> list[dict]:
    """Each phase's printed lines as the phase table shows them, optimized first."""
    from analyst_agent.phases import rules

    out = []
    for phase, change in zip(comparison.phases, comparison.changes, strict=True):
        lines = []
        for line in change.lines:
            if line.printed:
                lines.append(
                    [
                        line.line_id,
                        rules.show(line, line.optimized),
                        rules.show(line, line.base),
                        line.moved,
                    ]
                )
            # The bracket is shown after taxable income.
            if line.line_id == "taxable_income" and change.bracket.printed:
                lines.append(
                    [
                        "bracket",
                        rules.show_bracket(change.bracket.optimized),
                        rules.show_bracket(change.bracket.base),
                        change.bracket.moved,
                    ]
                )
        out.append(
            {
                "phase": phase.phase_id,
                "first": phase.first_year,
                "last": phase.last_year,
                "part_year": phase.part_year,
                "lines": lines,
            }
        )
    return out


def identities(rows_by_subject: dict, comparison) -> dict:
    """The largest error of each identity over both plans' rows, and whether the phases
    partition the plan's years."""
    errors = {"taxable_income": 0.0, "tax_parts": 0.0, "phases_tax": 0.0}
    for subject, rows in rows_by_subject.items():
        for r in rows:
            ti = max(0.0, r.ordinary_income - r.deduction) - r.taxable_income
            parts = r.federal_tax + r.capital_gains_tax + r.niit + r.penalty + r.state_tax
            errors["taxable_income"] = max(errors["taxable_income"], abs(ti))
            errors["tax_parts"] = max(errors["tax_parts"], abs(parts - r.total_tax))
        lifetime = sum(r.total_tax for r in rows)
        phases_tax = sum(getattr(p, subject).sums["total_tax"] for p in comparison.phases)
        errors["phases_tax"] = max(errors["phases_tax"], abs(phases_tax - lifetime))
    years = [y for p in comparison.phases for y in range(p.first_year, p.last_year + 1)]
    return {
        **{k: round(v, 6) for k, v in errors.items()},
        "partition": years == [r.year for r in rows_by_subject["base"]],
    }


def _one(rid: str) -> dict:
    from analyst_agent import Analyst
    from analyst_agent.contracts import TaxYear

    spec, _ = records.split_id(rid)
    row: dict = {"record_id": rid, "spec": spec}
    try:
        plan = record_to_plan(records.record(rid), rid, spec=spec).plan
    except ConvertRefused as error:
        return row | {"status": "convert_refused", "note": str(error)}
    deps = _deps()
    response = Analyst(deps).run(plan)
    if response.status != "answered":
        return row | {"status": response.reason_code, "note": response.note}
    comparison = response.comparison
    runs = deps.log.of("engine_run")
    optimize = next(r.body for r in runs if r.body["run_kind"] == "optimize")
    sims = {
        r.body["subject"]: [TaxYear.model_validate(y) for y in r.body["yearly"]]
        for r in runs
        if r.body["run_kind"] == "simulate"
    }
    need = optimize["need"]
    phases = []
    for phase, change in zip(comparison.phases, comparison.changes, strict=True):
        phases.append(
            {
                "id": phase.phase_id,
                "first": phase.first_year,
                "last": phase.last_year,
                "years": phase.years,
                "part_year": phase.part_year,
                "settled_by": phase.settled_by,
                "differs": [[m.marker, m.base, m.optimized] for m in phase.differs],
                "base": _side(phase.base),
                "optimized": _side(phase.optimized),
                "change": _change(change),
            }
        )
    row |= {
        "status": "answered",
        "need": None
        if need is None
        else {"stated": need["stated"], "judged_at": need["judged_at"], "short": need["short"]},
        "comparison_rules": comparison.comparison_rules,
        "identities": identities(sims, comparison),
        "phases": phases,
        "rollup": _rollup(comparison.rollup),
    }
    if rid in EXAMPLES:
        row["table"] = printed_table(comparison)
    return row


# Totals ------------------------------------------------------------------------------


def _phases(rows: list[dict]):
    for r in rows:
        for p in r.get("phases", ()):
            yield r, p


def _mmm(values: list) -> list:
    return [min(values), statistics.median(values), max(values)] if values else []


def _must_say(p: dict) -> bool:
    c = p["change"]
    return c["changed"] or c["impact_moved"] or "rmd" in c["moved"]


def totals(rows: list[dict]) -> dict:
    from analyst_agent.phases import rules

    answered = [r for r in rows if r["status"] == "answered"]
    by_kind = Counter(p["id"] for _, p in _phases(answered))
    lengths = {k: [p["years"] for _, p in _phases(answered) if p["id"] == k] for k in by_kind}
    changed = Counter(p["id"] for _, p in _phases(answered) if p["change"]["changed"])
    lead = Counter((p["id"], p["change"]["lead"]) for _, p in _phases(answered))
    rmd_only = Counter(
        p["id"]
        for _, p in _phases(answered)
        if not p["change"]["changed"] and "rmd" in p["change"]["moved"]
    )
    rule_only = sum(
        1
        for _, p in _phases(answered)
        if not p["change"]["changed"]
        and {"hsa_withdrawal", "taxable_deposit"} & set(p["change"]["moved"])
        and "rmd" not in p["change"]["moved"]
    )
    impact_only = [
        p
        for _, p in _phases(answered)
        if p["change"]["impact_moved"] and not p["change"]["changed"]
    ]
    directions = {}
    for kind in KINDS:
        ph = [p for _, p in _phases(answered) if p["id"] == kind]
        converts = [
            p["optimized"]["roth_conversion"] / p["years"]
            for p in ph
            if p["optimized"]["roth_conversion"] / p["years"] > rules.DOLLAR_FLOOR
        ]
        directions[kind] = {
            "phases": len(ph),
            "converts": len(converts),
            "converts_median": round(statistics.median(converts)) if converts else 0,
            **{
                f"{line}_{way}": sum(p["change"]["moved"].get(line) == way for p in ph)
                for line in ("pretax_withdrawal", "taxable_income", "total_tax", "effective_rate")
                for way in ("higher", "lower")
            },
        }
    bracket = Counter()
    bracket_by_kind = {k: Counter() for k in KINDS}
    no_strict = 0
    for _, p in _phases(answered):
        b = p["change"]["bracket"]
        bracket[b["moved"]] += 1
        bracket["tie_only"] += b["tie_only"]
        bracket_by_kind.setdefault(p["id"], Counter())[b["moved"]] += 1
        no_strict += (not b["base"]["strict"]) + (not b["optimized"]["strict"])
    swaps = Counter(p["id"] for _, p in _phases(answered) if p["change"]["swaps"])
    run_out = sum(
        1 for _, p in _phases(answered) if any(s["runs_out_by"] for s in p["change"]["swaps"])
    )
    converted = Counter()
    for _, p in _phases(answered):
        converted[p["id"]] += p["optimized"]["roth_conversion"]
    all_converted = sum(converted.values())
    lifetime = Counter(r["rollup"]["lifetime_tax"]["moved"] for r in answered)
    estate = Counter(
        r["rollup"]["estate_after_heirs_tax"]["moved"]
        for r in answered
        if r["rollup"]["estate_after_heirs_tax"]
    )
    worse_rate = Counter(
        r["rollup"]["lifetime_rate"]["moved"]
        for r in answered
        if r["rollup"]["lifetime_tax"]["moved"] == "higher"
    )
    short_plans = {
        s: sum(any(p[s]["short_years"] for p in r["phases"]) for r in answered) for s in SUBJECTS
    }
    paths_moved = sum("paths_funded" in p["change"]["moved"] for _, p in _phases(answered))
    paths_differ = sum(
        p["base"]["paths_funded"] != p["optimized"]["paths_funded"] for _, p in _phases(answered)
    )
    fails = [
        r["record_id"]
        for r in answered
        if not r["identities"]["partition"]
        or any(r["identities"][k] > tol for k, tol in TOL.items())
    ]
    no_full = sorted(
        r["record_id"] for r in answered if not any(p["id"] == "full_benefit" for p in r["phases"])
    )
    return {
        "records": len(rows),
        "answered": len(answered),
        "need": {
            "short": sum(bool(r["need"] and r["need"]["short"]) for r in answered),
            "funded": sum(bool(r["need"] and not r["need"]["short"]) for r in answered),
        },
        "comparison_rules": sorted({r["comparison_rules"] for r in answered}),
        "phases": sum(by_kind.values()),
        "phases_by_kind": {k: by_kind[k] for k in KINDS + tuple(sorted(set(by_kind) - set(KINDS)))},
        "lengths": {k: _mmm(v) for k, v in lengths.items()},
        "plan_years": {k: sum(v) for k, v in lengths.items()},
        "plans_by_phases": dict(sorted(Counter(str(len(r["phases"])) for r in answered).items())),
        "merged": sum(p["part_year"] is not None for _, p in _phases(answered)),
        "markers_differ": sum(any(p["differs"] for p in r["phases"]) for r in answered),
        "no_full_benefit": no_full,
        "one_year": dict(
            sorted(Counter(p["id"] for _, p in _phases(answered) if p["years"] == 1).items())
        ),
        "changed": {k: changed[k] for k in KINDS},
        "changed_total": sum(changed.values()),
        "plans_with_a_changed_phase": sum(
            any(p["change"]["changed"] for p in r["phases"]) for r in answered
        ),
        "rmd_only": {k: rmd_only[k] for k in KINDS if rmd_only[k]},
        "rule_only": rule_only,
        "impact_only": len(impact_only),
        "impact_only_rmd": sum("rmd" in p["change"]["moved"] for p in impact_only),
        "must_say": sum(_must_say(p) for _, p in _phases(answered)),
        "lead": {k: {line: lead[(k, line)] for line in DECISION if lead[(k, line)]} for k in KINDS},
        "directions": directions,
        "bracket": {k: bracket[k] for k in ("lower", "same", "higher", "tie_only")},
        "bracket_by_kind": {
            k: {w: bracket_by_kind[k][w] for w in ("lower", "same", "higher")} for k in KINDS
        },
        "no_strict_majority": no_strict,
        "phase_sides": 2 * sum(by_kind.values()),
        "swaps": {k: swaps[k] for k in KINDS},
        "swaps_total": sum(swaps.values()),
        "swaps_with_run_out": run_out,
        "converted_share": {
            k: round(100 * converted[k] / all_converted, 1) if all_converted else 0.0 for k in KINDS
        },
        "lifetime_tax": {k: lifetime[k] for k in ("lower", "higher", "same")},
        "lifetime_rate_where_tax_higher": {k: worse_rate[k] for k in ("lower", "same", "higher")},
        "estate": {k: estate[k] for k in ("higher", "same", "lower")},
        "running_tax_year": sum(
            r["rollup"]["running_tax_below_after"] is not None for r in answered
        ),
        "short_plans": short_plans,
        "paths_funded": {"moved": paths_moved, "differ": paths_differ},
        "identities": {
            **{k: max((r["identities"][k] for r in answered), default=0.0) for k in TOL},
            "partition": sum(r["identities"]["partition"] for r in answered),
            "fails": fails,
        },
    }


def problems(rows: list[dict]) -> list[str]:
    """An identity that fails, or a count no floor decides that differs from the
    design's."""
    t = totals(rows)
    found = [f"identities fail on {rid}" for rid in t["identities"]["fails"]]
    for key, design in DESIGN.items():
        if design.get("floor"):
            continue
        got = t[key]
        if key == "bracket":
            got = {k: got[k] for k in design["value"]}
        if key == "converted_share":
            if any(abs(got[k] - v) > 0.05 for k, v in design["value"].items()):
                found.append(f"{key}: {got} against the design's {design['value']}")
        elif got != design["value"]:
            found.append(f"{key}: {got} against the design's {design['value']}")
    return found


# Markdown -----------------------------------------------------------------------------


def _by_kind(d: dict, keys=KINDS) -> str:
    return ", ".join(f"{SHORT[k]} {d.get(k, 0):,}" for k in keys)


def _present(d: dict) -> tuple[str, ...]:
    """The kinds a count holds, in phase order."""
    return tuple(k for k in SHORT if k in d)


def _ways(d: dict, keys) -> str:
    return " / ".join(f"{d.get(k, 0):,}" for k in keys)


def _legend() -> list[str]:
    from analyst_agent.phases import rules

    return [
        "A phase is a run of consecutive plan years cut at events no strategy moves: "
        "pre-Social Security (pre-SS), partial-benefit (partial), full-benefit (full), "
        "early RMD and last ten years. A line has moved when the plans differ by more "
        f"than its floor: ${rules.DOLLAR_FLOOR:,.0f} a year for a yearly dollar line "
        "(compared as its yearly average), the same amount for a total, half a point for "
        "the effective rate, a share of the paths for paths funded, any difference for a "
        "count of years. A phase has changed when a decision line moved (conversions, "
        "pre-tax, taxable-account or Roth withdrawals); its lead is the decision line with "
        "the largest change. Figures are on the average-return path, in today's dollars, "
        "optimized plan first.",
        "",
        "The design-time counts were measured on the same 252 records with the outline's "
        "floors, shares of the need; a count marked * is one a floor decides, so it may "
        "differ here. Every other count must match.",
    ]


def _design(key: str, render) -> str:
    design = DESIGN.get(key)
    if design is None:
        return ""
    return render(design["value"]) + (" *" if design.get("floor") else "")


def _example(row: dict) -> list[str]:
    from analyst_agent.phases.rules import LABELS

    out = [f"### {row['record_id']}", ""]
    for phase in row["table"]:
        span = f"{phase['first']}–{phase['last']}"
        part = f"; {phase['part_year']} is a part year of benefits" if phase["part_year"] else ""
        out += [
            f"**{LABELS[phase['phase']]}, {span}{part}**",
            "",
            "| Line | Optimized | Base | Moved |",
            "|---|---:|---:|---|",
        ]
        out += [
            f"| {LINE_NAMES[line]} | {opt} | {base} | {moved} |"
            for line, opt, base, moved in phase["lines"]
        ]
        out.append("")
    roll = row["rollup"]
    lt = roll["lifetime_tax"]
    out.append(
        f"Lifetime tax ${lt['optimized']:,.0f} against ${lt['base']:,.0f} ({lt['moved']})"
        + (
            f"; the running tax is below the base plan's for good after "
            f"{roll['running_tax_below_after']}"
            if roll["running_tax_below_after"]
            else ""
        )
        + "."
    )
    est = roll["estate_after_heirs_tax"]
    if est:
        out.append(
            f"Estate after heirs' tax ${est['optimized']:,.0f} against ${est['base']:,.0f} "
            f"({est['moved']})."
        )
    out.append("")
    return out


def _markdown(rows: list[dict], planning_date: str, versions: dict | None = None) -> str:
    t = totals(rows)
    answered = [r for r in rows if r["status"] == "answered"]
    lines = [
        "# The cashflow phases of each MVP1 record",
        "",
        f"Owl plans pinned to {planning_date}; market set `{MARKET_SET}`; comparison rules "
        + ", ".join(f"`{v}`" for v in t["comparison_rules"])
        + "; written by `benchmark/mvp1/phase_table.py`."
        + _versions_line(versions),
        "",
        *_legend(),
        "",
    ]
    if not answered:
        return "\n".join(lines + ["No record was answered."]) + "\n"
    ident = t["identities"]
    lead_rows = [
        f"| {SHORT[k]} | "
        + " | ".join(f"{t['lead'][k].get(line, 0):,}" for line in DECISION)
        + " | "
        + " / ".join(f"{DESIGN['lead']['value'][k].get(line, 0)}" for line in DECISION)
        + " |"
        for k in KINDS
    ]
    direction_rows = []
    for k in KINDS:
        d = t["directions"][k]
        direction_rows.append(
            f"| {SHORT[k]} | {d['converts']} of {d['phases']} (${d['converts_median']:,}) | "
            + " | ".join(
                f"{d[f'{line}_higher']} / {d[f'{line}_lower']}"
                for line in ("pretax_withdrawal", "taxable_income", "total_tax", "effective_rate")
            )
            + f" | {_ways(t['bracket_by_kind'][k], ('lower', 'same', 'higher'))} |"
        )
    lines += [
        "## Totals",
        "",
        "| What | This run | At design time |",
        "|---|---|---|",
        f"| Records | {t['records']}: {t['answered']} answered | |",
        f"| Plans judged below / at the stated need | {t['need']['short']} / "
        f"{t['need']['funded']} | "
        + _design("need", lambda v: f"{v['short']} / {v['funded']}")
        + " |",
        f"| Phases | {t['phases']:,}: {_by_kind(t['phases_by_kind'])} | "
        + _design("phases_by_kind", _by_kind)
        + " |",
        "| Plans with three / four / five phases | "
        + _ways(t["plans_by_phases"], ("3", "4", "5"))
        + " | "
        + _design("plans_by_phases", lambda v: _ways(v, ("3", "4", "5")))
        + " |",
        f"| One-year partial-benefit phases told with the next | {t['merged']} | "
        + _design("merged", str)
        + " |",
        f"| Plans whose two plans differ on a marker | {t['markers_differ']} | "
        + _design("markers_differ", str)
        + " |",
        "| Plans with no full-benefit phase | "
        + ", ".join(t["no_full_benefit"])
        + " | "
        + _design("no_full_benefit", ", ".join)
        + " |",
        "| One-year phases after the merge | "
        + _by_kind(t["one_year"], _present(t["one_year"]))
        + " | "
        + _design("one_year", lambda v: _by_kind(v, _present(v)))
        + " |",
        f"| Changed phases | {t['changed_total']:,}: {_by_kind(t['changed'])}; at least "
        f"one on {t['plans_with_a_changed_phase']} plans | "
        + _design("changed", lambda v: f"{sum(v.values()):,}: {_by_kind(v)}")
        + " |",
        f"| Phases where only the RMD line moved | {sum(t['rmd_only'].values())}: "
        + _by_kind(t["rmd_only"], _present(t["rmd_only"]))
        + " | "
        + _design("rmd_only", lambda v: f"{sum(v.values())}: " + _by_kind(v, _present(v)))
        + " |",
        f"| Phases where only an HSA or surplus line moved | {t['rule_only']} | 0 * |",
        f"| Phases where an impact moved and no decision line did | {t['impact_only']}, "
        f"{t['impact_only_rmd']} of them with the RMD line moved | "
        + _design("impact_only", str)
        + " |",
        f"| Phases told in the prose (changed, impact or RMD moved) | {t['must_say']:,} of "
        f"{t['phases']:,} | " + _design("must_say", lambda v: f"{v:,}") + " |",
        "| Bracket in most years lower / higher / only a tie differs | "
        + _ways(t["bracket"], ("lower", "higher", "tie_only"))
        + " | "
        + _design("bracket", lambda v: _ways(v, ("lower", "higher", "tie_only")))
        + " |",
        f"| Phase sides with no strict majority | {t['no_strict_majority']} of "
        f"{t['phase_sides']:,} | " + _design("no_strict_majority", str) + " |",
        f"| Swaps | {t['swaps_total']}: {_by_kind(t['swaps'])}; {t['swaps_with_run_out']} with "
        "a pre-tax account running out inside the phase | "
        + _design("swaps", lambda v: f"{sum(v.values())}: {_by_kind(v)}")
        + f"; {DESIGN['swaps_with_run_out']['value']} |",
        "| Share of converted dollars, by phase (%) | "
        + _by_kind(t["converted_share"])
        + " | "
        + _design("converted_share", _by_kind)
        + " |",
        "| Lifetime tax lower / higher / about the same | "
        + _ways(t["lifetime_tax"], ("lower", "higher", "same"))
        + " | "
        + _design("lifetime_tax", lambda v: _ways(v, ("lower", "higher", "same")))
        + " |",
        "| Where lifetime tax is higher, the lifetime rate lower / about the same / higher | "
        + _ways(t["lifetime_rate_where_tax_higher"], ("lower", "same", "higher"))
        + " | |",
        "| Estate after heirs' tax higher / about the same / lower | "
        + _ways(t["estate"], ("higher", "same", "lower"))
        + " | "
        + _design("estate", lambda v: _ways(v, ("higher", "same", "lower")))
        + " |",
        f"| A year after which the running tax stays below the base plan's | "
        f"{t['running_tax_year']} plans | " + _design("running_tax_year", str) + " |",
        "| Plans with a year short of the need, base / optimized (within the path "
        "tolerance) | "
        + _ways(t["short_plans"], SUBJECTS)
        + " | "
        + _design("short_plans", lambda v: _ways(v, SUBJECTS))
        + " |",
        f"| Phase lines where paths funded moved / differ at all | "
        f"{t['paths_funded']['moved']} / {t['paths_funded']['differ']} | |",
        f"| Identities: largest error of taxable income, total tax against its parts, the "
        f"phases' tax against lifetime tax | {ident['taxable_income']}, {ident['tax_parts']}, "
        f"{ident['phases_tax']}; the phases partition the years on {ident['partition']} of "
        f"{t['answered']} | |",
        "",
        "## Phases",
        "",
        "| Phase | Plans | Years (shortest / median / longest) | Plan-years |",
        "|---|---:|---|---:|",
        *(
            f"| {SHORT[k]} | {t['phases_by_kind'][k]} | "
            + " / ".join(f"{v:g}" for v in t["lengths"][k])
            + f" | {t['plan_years'][k]:,} |"
            for k in t["phases_by_kind"]
            if t["phases_by_kind"][k]
        ),
        "",
        "## The lead decision of a changed phase",
        "",
        "Conversions, pre-tax, taxable-account and Roth withdrawals; at design time in the "
        "last column, in the same order.",
        "",
        "| Phase | Conversions | Pre-tax | Taxable | Roth | At design time * |",
        "|---|---:|---:|---:|---:|---|",
        *lead_rows,
        "",
        "## What the optimized plan does, by phase",
        "",
        "Phases converting more than the floor a year (median a year), then higher / lower "
        "against the base plan; the bracket in most years lower / same / higher.",
        "",
        "| Phase | Converts | Pre-tax withdrawals | Taxable income | Tax | Effective rate "
        "| Bracket |",
        "|---|---|---|---|---|---|---|",
        *direction_rows,
        "",
        "## The worked examples",
        "",
        "The spec's three worked examples, each printed line as the phase table shows it.",
        "",
    ]
    for r in answered:
        if "table" in r:
            lines += _example(r)
    lines += [
        "## Records",
        "",
        "| Record | Phases | Changed | Lead, by phase | Lifetime tax | Estate after heirs' "
        "tax | Running tax below after | Swaps |",
        "|---|---|---:|---|---|---|---|---:|",
    ]
    for r in rows:
        if r["status"] != "answered":
            lines.append(f"| {r['record_id']} | handed off: {r['status']} | | | | | | |")
            continue
        spans = ", ".join(f"{SHORT[p['id']]} {p['first']}–{p['last']}" for p in r["phases"])
        leads = ", ".join(
            (p["change"]["lead"] or "–").replace("_withdrawal", "").replace("_conversion", "")
            for p in r["phases"]
        )
        roll = r["rollup"]
        lt, est = roll["lifetime_tax"], roll["estate_after_heirs_tax"]
        estate = f"{est['moved']}" if est else "n/a"
        lines.append(
            f"| {r['record_id']} | {spans} | "
            f"{sum(p['change']['changed'] for p in r['phases'])} of {len(r['phases'])} | "
            f"{leads} | {lt['moved']} | {estate} | "
            f"{roll['running_tax_below_after'] or ''} | "
            f"{sum(len(p['change']['swaps']) for p in r['phases'])} |"
        )
    return "\n".join(lines) + "\n"


def table_versions() -> dict:
    """The engines' versions and the comparison rules the run's manifest names."""
    from analyst_agent import Analyst

    return {**engine_versions(), "comparison_rules": Analyst(_deps()).manifest.comparison_rules}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--draws", type=int, default=14)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument(
        "--markdown-only",
        action="store_true",
        help="rewrite phase_table.md from phase_table.json without running",
    )
    args = parser.parse_args(argv)
    if args.markdown_only:
        saved = json.loads((HERE / "phase_table.json").read_text())
        (HERE / "phase_table.md").write_text(
            _markdown(saved["rows"], saved["planning_date"], saved.get("versions"))
        )
        return 0
    from analyst_agent.config import Settings

    ids = records.record_ids(args.draws)
    started = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        rows = list(pool.map(_one, ids))
    planning_date = Settings().planning_date
    versions = table_versions()
    (HERE / "phase_table.json").write_text(
        json.dumps(
            {
                "planning_date": planning_date,
                "versions": versions,
                "market_set": MARKET_SET,
                "draws": args.draws,
                "workers": args.workers,
                "total_s": round(time.monotonic() - started, 1),
                "totals": totals(rows),
                "rows": rows,
            },
            indent=1,
        )
        + "\n"
    )
    text = _markdown(rows, planning_date, versions)
    (HERE / "phase_table.md").write_text(text)
    print(text.split("\n## Phases")[0])
    found = problems(rows)
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
