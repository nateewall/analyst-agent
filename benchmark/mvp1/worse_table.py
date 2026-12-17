"""What reads worse or larger on every MVP1 record, and what basis code has for it
(cashflow phases, build step 4).

Each record runs as the harness runs it: the Owl engines on market set ``loop-v0``, the
interim weakness library and the scripted policy (no model call), into an in-memory log.
For each answered record the table keeps every metric reading that shows worse or
larger, or that funds fewer paths under a stress, with what the reply says it as and its
treatment (`phases.readings`): an exact link, path facts with a pattern, or the no-cause
sentence. It also keeps lifetime tax where it is higher, with the estate test; each
link's result (`Comparison.links`); and the path tests (`Comparison.path_evidence`).

The readings and the path facts are read back on their own: the directions from the two
figures as the packet shows them; what each reading is said as from those directions,
the funded counts under each stress and the spending change against its floor; the
funded counts, path sets and like-for-like severity from the logged path outcomes; and
the path tests, path by path, from the traces the simulator kept, read again after the
run in the same worker and never saved. The production path tests on those traces must
give what the harness logged. The readings kept are chosen by the read-back; the path
tests are printed as logged, and so are lifetime tax and the phase links' results (a
test holds lifetime tax to the phase table).

The totals are printed beside the expected counts: the design's, measured on the same
records, except where a floor decides a count (marked *) or it reads each path's tax
(marked +). Those were recounted at the $500 floor before the build, by scripts separate
from this one, on the engine's tax; the design's own figure is printed beside them where
it differs. Writes ``worse_table.json`` and ``worse_table.md`` next to this file and exits
non-zero when a reading the reply must say has no treatment, an exact treatment stands on
a link that failed, a "because" stands on a test that failed, a read-back differs from the
comparison, a trace is missing with the switch on, or a count differs from the expected.

    OMP_NUM_THREADS=1 uv run --group owl python -m benchmark.mvp1.worse_table --draws 14
    uv run python -m benchmark.mvp1.worse_table --markdown-only   # rewrite the .md only

No model tokens.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import records
from .convert import ConvertRefused, record_to_plan
from .phase_table import SHORT, _deps, _engines
from .replay_table import _versions_line, engine_versions

HERE = Path(__file__).resolve().parent
MARKET_SET = "loop-v0"
SUBJECTS = ("base", "optimized")
EXAMPLES = ("IV-1_r0", "BU-1_r0", "BR-7_r3")
METRICS = (
    "probability_of_success",
    "shortfall_severity",
    "sustainable_spending",
    "median_net_to_heirs",
    "healthcare_risk",
    "early_retirement_risk",
    "inflation_risk",
)
STRESS = {
    "healthcare_risk": "healthcare",
    "early_retirement_risk": "early",
    "inflation_risk": "inflation",
}
NAMES = {
    "probability_of_success": "Probability of success",
    "shortfall_severity": "Shortfall severity",
    "sustainable_spending": "Sustainable spending",
    "median_net_to_heirs": "Median net to heirs",
    "healthcare_risk": "Healthcare stress",
    "early_retirement_risk": "Early-retirement stress",
    "inflation_risk": "Inflation stress",
}
GROUPS = ("only_base", "only_optimized", "both_fail")
GROUP_NAMES = {
    "only_base": "only the base plan funds",
    "only_optimized": "only the optimized plan funds",
    "both_fail": "both plans fail (severity deeper)",
}
CAUSES = ("exact", "pattern", "none", "not said")
LINK_IDS = (
    "income_parts",
    "bracket_from_income",
    "pretax_balance",
    "account_empty",
    "lifetime_parts",
    "estate_parts",
    "success_paths",
    "severity_mix",
    "stress_arithmetic",
    "path_tax",
)
# A dollar difference within this of a figure is the same figure, read back.
CENTS = 0.01

# The expected counts on the same 252 records: the design's (docs/agent-spec/
# cashflow-phases.md, "When a metric reads worse", "Per-path tax detail" and "Causes"),
# except the flagged entries, recounted before the build by separate scripts on the
# current engine at the $500 floor:
#   floor:    decided by a floor;
#   premiums: reads each path's tax, which the design's measurement summed with Medicare
#             premiums and the engine's total tax leaves out.
# "design" is the design's own figure where it differs. The split of the stress readings
# by stress and the 16 plans of the 21 that fund fewer come from the design's measurement
# (the spec gives 285 and 21). problems() enforces every value.
DESIGN = {
    "shown_worse": {"value": {"readings": 399, "plans": 189}},
    "by_metric": {
        "value": {
            "probability_of_success": 16,
            "shortfall_severity": 63,
            "sustainable_spending": 35,
            "median_net_to_heirs": 0,
            "healthcare_risk": 90,
            "early_retirement_risk": 90,
            "inflation_risk": 105,
        }
    },
    "must_say": {
        "value": {"readings": 368, "plans": 179, "said_worse_plans": 23},
        "floor": True,
        "design": "369 readings at the outline's floor: two spending readings lower",
    },
    # Success, severity and the stresses: 16 + 63 + 288; no floor decides these.
    "must_say_without_spending": {"value": 367},
    "sustainable": {
        "value": {"lower": 1, "same": 165, "higher": 86},
        "floor": True,
        "design": "2 / 158 / 92 at the outline's floor",
    },
    "stress_larger": {"value": {"more": 225, "as_many": 42, "fewer": 18}},
    "stress_fewer": {"value": {"readings": 21, "plans": 16, "by_one_or_two": 18, "not_larger": 3}},
    "stress_set_differs": {"value": 38},
    "severity": {
        "value": {
            "larger": 63,
            "deeper": 22,
            "not_deeper": 41,
            "deeper_ten_or_more": 15,
            "deeper_under_ten": 7,
        }
    },
    "success_lower": {"value": 16},
    "only_base": {"value": {"paths": 37, "plans": 21}},
    "only_optimized": {"value": {"paths": 2865, "plans": 213}},
    "only_base_tax": {
        "value": {"holds": 36, "extra_median": 43652, "held_median": 30994, "last_year": 35},
        "premiums": True,
    },
    "only_optimized_tax": {
        "value": {
            "holds": 2728,
            "pattern_plans": 124,
            "plans_ten_or_more": 125,
            "over_half": 124,
        },
        "premiums": True,
        "design": "holds 2,733",
    },
    "both_fail_tax": {"value": {"plans_ten_or_more": 15, "pattern": 15}, "premiums": True},
    "lifetime_higher": {
        "value": {
            "plans": 35,
            "estate_covers": 32,
            "fails": ["SR-1_r11", "SR-5_r3", "SR-5_r7"],
        },
        "floor": True,
        "design": "24; 22 at the outline's floor",
    },
}


# Read-back helpers -----------------------------------------------------------------------
# Each recomputes a fact from the logged path outcomes, the metrics' figures or the
# traces on its own, never through the production function it checks.


def shown(change) -> str:
    """A metric's direction as its two figures show in the packet."""
    from analyst_agent.explain.claims import _metric_figures, shown_direction

    optimized, base = _metric_figures(change)
    return shown_direction(change.better, base, optimized)


def stress_counts(paths: dict) -> dict[str, list[int]]:
    """For each stress metric: [unstressed base, stressed base, unstressed optimized,
    stressed optimized], the funded counts on the stress paths."""
    found = {}
    for metric, key in STRESS.items():
        counts = []
        for s in SUBJECTS:
            k = paths[s].stress_paths
            counts.append(sum(f is None for f in paths[s].first_short_plan_year[:k]))
            counts.append(sum(paths[s].stress_funded[key]))
        found[metric] = counts
    return found


def path_sets(paths: dict) -> dict[str, int]:
    pairs = list(
        zip(
            paths["base"].first_short_plan_year,
            paths["optimized"].first_short_plan_year,
            strict=True,
        )
    )
    return {
        "both": sum(b is None and o is None for b, o in pairs),
        "only_base": sum(b is None and o is not None for b, o in pairs),
        "only_optimized": sum(b is not None and o is None for b, o in pairs),
        "neither": sum(b is not None and o is not None for b, o in pairs),
    }


def severity_like_for_like(paths: dict) -> dict | None:
    """The paths both plans fail and each plan's median cut on them; the paths only the
    optimized plan funds and how many of them the base plan cut by less than its median."""
    import numpy as np

    b, o = paths["base"], paths["optimized"]
    fails_b = np.array([f is not None for f in b.first_short_plan_year])
    fails_o = np.array([f is not None for f in o.first_short_plan_year])
    if not fails_b.any() and not fails_o.any():
        return None
    cut_b, cut_o = np.array(b.shortfall), np.array(o.shortfall)
    both = fails_b & fails_o
    rescued = fails_b & ~fails_o
    base_median = float(np.median(cut_b[fails_b])) if fails_b.any() else None
    return {
        "shared": int(both.sum()),
        "base": float(np.median(cut_b[both])) if both.any() else None,
        "optimized": float(np.median(cut_o[both])) if both.any() else None,
        "only_optimized": int(rescued.sum()),
        "under_median": 0 if base_median is None else int((cut_b[rescued] < base_median).sum()),
    }


def path_tests(paths: dict, traces: dict, years: int) -> dict:
    """Each path test, read at the year the failing plan first falls short (on paths both
    fail, the earlier of the two): the paths, how many the failing plan paid over $500
    more tax on before that year, and the least, median and most of that difference and
    of what the funding plan still held."""
    import numpy as np

    from analyst_agent.phases.rules import DOLLAR_FLOOR

    first = {
        s: np.array([years if f is None else f for f in paths[s].first_short_plan_year])
        for s in SUBJECTS
    }
    fails = {s: first[s] < years for s in SUBJECTS}
    groups = {
        "only_base": (~fails["base"] & fails["optimized"], first["optimized"], "optimized"),
        "only_optimized": (fails["base"] & ~fails["optimized"], first["base"], "base"),
        "both_fail": (
            fails["base"] & fails["optimized"],
            np.minimum(first["base"], first["optimized"]),
            "optimized",
        ),
    }
    found = {}
    for group, (chosen, at, failing) in groups.items():
        index = np.flatnonzero(chosen)
        when = at[index]
        test: dict = {"paths": int(index.size)}
        if group == "only_base":
            test["last_year"] = int((when == years - 1).sum())
        if index.size and traces["base"] is not None and traces["optimized"] is not None:
            tax = {s: traces[s].tax_to_date[index, when] for s in SUBJECTS}
            held = {s: traces[s].savings[index, when] for s in SUBJECTS}
            funding = "base" if failing == "optimized" else "optimized"
            extra = tax[failing] - tax[funding]
            test |= {
                "holds": int((extra > DOLLAR_FLOOR).sum()),
                "extra": [float(extra.min()), float(np.median(extra)), float(extra.max())],
            }
            if group != "both_fail":
                h = held[funding]
                test["held"] = [float(h.min()), float(np.median(h)), float(h.max())]
            if group == "only_base":
                test["rows"] = [
                    [int(p), int(w), float(e), float(h)]
                    for p, w, e, h in zip(index, when, extra, held["base"], strict=True)
                ]
        found[group] = test
    return found


def _close(a: float | None, b: float | None, tol: float = CENTS) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tol


def _mmm(values: list[float] | None) -> list[int] | None:
    return None if values is None else [round(v) for v in values]


# One record ------------------------------------------------------------------------------


def _one(rid: str) -> dict:
    from analyst_agent import Analyst
    from analyst_agent.contracts import SimulatedPaths, TaxYear
    from analyst_agent.engines.base import path_trace_of
    from analyst_agent.harness.run import STRATEGY_ID
    from analyst_agent.phases import paths as path_links_of
    from analyst_agent.phases import readings, rules
    from analyst_agent.placeholders import MARKET_SETS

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
    bodies = {
        r.body["subject"]: r.body
        for r in deps.log.of("engine_run")
        if r.body["run_kind"] == "simulate"
    }
    outcomes = {s: SimulatedPaths.model_validate(bodies[s]["paths"]) for s in SUBJECTS}
    years = {s: [TaxYear.model_validate(y) for y in bodies[s]["yearly"]] for s in SUBJECTS}
    n = len(years["base"])

    # The traces, read again: the optimizer's core is cached, so this solves nothing.
    market = MARKET_SETS[MARKET_SET]
    simulator = _engines().simulator
    solution = _engines().optimizer.optimize(plan, STRATEGY_ID)
    traces = {
        "base": path_trace_of(simulator, plan, None, market),
        "optimized": path_trace_of(simulator, plan, solution, market),
    }
    # The production path tests on the same traces give what the harness logged.
    plan_links, evidence = path_links_of.path_links(
        outcomes["base"],
        outcomes["optimized"],
        (bodies["base"]["metrics"], bodies["optimized"]["metrics"]),
        (traces["base"], traces["optimized"]),
        years["base"],
    )

    said = readings.readings(comparison)
    life = readings.lifetime(comparison)
    by_metric = {m.metric: m for m in comparison.metrics}
    by_link = {(k.link_id, k.about): k for k in comparison.links if k.phase_id is None}
    by_group = {e.group: e for e in comparison.path_evidence}

    read_back: list[list] = []

    def check(what: str, logged, read, equal=None) -> None:
        if not (equal(logged, read) if equal else logged == read):
            read_back.append([what, logged, read])

    check("path_evidence", evidence == comparison.path_evidence, True)
    check("path_links", all(k in comparison.links for k in plan_links), True)
    shows = {m: shown(by_metric[m]) for m in METRICS}
    stress = stress_counts(outcomes)
    spending = by_metric["sustainable_spending"]
    spend_moved = rules.moved(spending.base, spending.optimized, rules.SPENDING_FLOOR)
    expected = {m: _said_as(m, shows[m], stress, spend_moved) for m in METRICS}
    for r in said:
        check(f"shows:{r.metric}", r.shows, shows[r.metric])
        check(f"said:{r.metric}", [r.reads, r.worse, r.must_say], expected[r.metric])
    for metric, counts in stress.items():
        link = by_link.get(("stress_arithmetic", metric))
        logged = None
        if link is not None:
            t = link.terms
            logged = [round(t[f"{w}_{s}"]) for s in SUBJECTS for w in ("unstressed", "stressed")]
        check(f"stress:{metric}", logged, counts)
    sets = path_sets(outcomes)
    success = by_link[("success_paths", None)].terms
    check(
        "sets",
        [round(success[k]) for k in ("only_base", "only_optimized", "both_fail")],
        [sets["only_base"], sets["only_optimized"], sets["neither"]],
    )
    severity = severity_like_for_like(outcomes)
    mix = by_link.get(("severity_mix", None))
    if mix is not None and severity is not None:
        t = mix.terms
        check("severity:shared", round(t["both_fail"]), severity["shared"])
        check("severity:only_optimized", round(t["only_optimized"]), severity["only_optimized"])
        check("severity:under_median", round(t["under_base_median"]), severity["under_median"])
        check(
            "severity:like",
            [t.get("like_base"), t.get("like_optimized")],
            [severity["base"], severity["optimized"]],
            lambda a, b: all(_close(x, y, 1e-12) for x, y in zip(a, b, strict=True)),
        )
    else:
        check("severity:link", mix is None, severity is None)

    severity_row = None
    if severity is not None:
        from analyst_agent.formatting import show

        deeper = None
        if severity["base"] is not None:
            b, o = show("percent", severity["base"]), show("percent", severity["optimized"])
            deeper = (
                "same"
                if b == o
                else ("deeper" if severity["optimized"] > severity["base"] else "shallower")
            )
        severity_row = {
            "shared": severity["shared"],
            "like": [
                None if severity["base"] is None else round(severity["base"], 4),
                None if severity["optimized"] is None else round(severity["optimized"], 4),
            ],
            "deeper": deeper,
            "only_optimized": severity["only_optimized"],
            "under_median": severity["under_median"],
        }

    tests = path_tests(outcomes, traces, n)
    for group, test in tests.items():
        e = by_group.get(group)
        if group == "both_fail":
            # Read only where severity reads larger and, like for like, deeper.
            read = (
                shows["shortfall_severity"] == "worse"
                and severity_row is not None
                and severity_row["deeper"] == "deeper"
                and test["paths"] > 0
            )
            check("both_fail:read", e is not None, read)
        if e is None:
            if group != "both_fail":
                check(f"{group}:paths", 0, test["paths"])
            continue
        check(f"{group}:paths", e.paths, test["paths"])
        check(f"{group}:holds", e.holds, test.get("holds"))
        check(f"{group}:extra", _three(e, "extra"), test.get("extra"), _all_close)
        check(f"{group}:held", _three(e, "held"), test.get("held"), _all_close)
        if group == "only_base":
            logged_rows = [
                [
                    r.path,
                    r.plan_year,
                    None
                    if r.tax_before_base is None
                    else r.tax_before_optimized - r.tax_before_base,
                    r.held_base,
                ]
                for r in e.rows
            ]
            read_rows = test.get("rows") or [[p, w, None, None] for p, w in _only_base(outcomes)]
            check(
                "only_base:rows",
                logged_rows,
                read_rows,
                lambda a, b: (
                    len(a) == len(b)
                    and all(
                        x[:2] == y[:2] and _all_close(x[2:], y[2:])
                        for x, y in zip(a, b, strict=True)
                    )
                ),
            )

    kept = [r for r in said if shows[r.metric] == "worse" or expected[r.metric][2]]
    pick = {
        "readings": [
            [
                r.metric,
                r.shows,
                r.reads,
                r.worse,
                r.must_say,
                r.cause if r.must_say else "not said",
                [k.link_id for k in r.links]
                + [
                    f"{e.group}:{e.paths}:{e.holds}:{'pattern' if e.pattern else 'no pattern'}"
                    for e in r.evidence
                ],
                [[k.passed, k.because] for k in r.links],
            ]
            for r in kept
        ],
    }
    u_b, u_o = stress["healthcare_risk"][0], stress["healthcare_risk"][2]
    funded_b, funded_o = sets["both"] + sets["only_base"], sets["both"] + sets["only_optimized"]
    phases = {p.phase_id: p for p in comparison.phases}
    changes = {c.phase_id: c for c in comparison.changes}
    row |= {
        "status": "answered",
        "shows": shows,
        **pick,
        "spending_change": round(spending.optimized - spending.base, 2),
        "spending_moved": spend_moved,
        "stress": stress,
        "stress_set_differs": (u_o > u_b) - (u_o < u_b)
        != (funded_o > funded_b) - (funded_o < funded_b),
        "sets": sets,
        "severity": severity_row,
        "path_tests": {g: _logged_test(by_group[g], n) for g in GROUPS if g in by_group},
        "lifetime": None
        if life is None
        else {
            "moved": life.moved,
            "extra": round(life.extra_tax, 2),
            "estate_gain": None if life.estate_gain is None else round(life.estate_gain, 2),
            "covers": life.estate_covers,
        },
        "links": [
            [
                k.link_id,
                k.phase_id,
                k.about,
                _way(k),
                k.passed,
                k.because,
                _detail(k, phases.get(k.phase_id), changes.get(k.phase_id), years),
            ]
            for k in comparison.links
        ],
        "trace": traces["base"] is not None and traces["optimized"] is not None,
        "switch": simulator.path_tax_detail,
        "read_back": read_back,
    }
    if rid in EXAMPLES:
        row["example"] = _example_facts(comparison)
    return row


def _said_as(metric: str, shows: str, stress: dict, spend_moved: str) -> list:
    """What a reading is said as, from the table's own facts: [reads, worse, must say]."""
    larger = {"worse": "larger", "better": "smaller", "same": "same"}[shows]
    if metric in STRESS:
        c = stress[metric]
        fewer = c[3] < c[1]
        return [larger, fewer, shows == "worse" or fewer]
    if metric == "shortfall_severity":
        return [larger, False, shows == "worse"]
    if metric == "sustainable_spending":
        lower = spend_moved == "lower"
        return [{"same": "about the same"}.get(spend_moved, spend_moved), lower, lower]
    return [shows, shows == "worse", shows == "worse"]


def _only_base(paths: dict) -> list[tuple[int, int]]:
    """The paths only the base plan funds and the year the optimized plan first falls
    short on each, from the path outcomes alone."""
    return [
        (i, o)
        for i, (b, o) in enumerate(
            zip(
                paths["base"].first_short_plan_year,
                paths["optimized"].first_short_plan_year,
                strict=True,
            )
        )
        if b is None and o is not None
    ]


def _three(e, name: str) -> list[float] | None:
    least = getattr(e, f"{name}_least")
    if least is None:
        return None
    return [least, getattr(e, f"{name}_median"), getattr(e, f"{name}_most")]


def _all_close(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return len(a) == len(b) and all(map(_close, a, b))


def _logged_test(e, years: int) -> dict:
    """A path test as the harness logged it, rounded to the dollar; each path only the
    base plan funds also says whether the statement holds on it, on the unrounded
    figures."""
    from analyst_agent.phases import rules

    found = {
        "paths": e.paths,
        "holds": e.holds,
        "pattern": e.pattern,
        "extra": _mmm(_three(e, "extra")),
        "held": _mmm(_three(e, "held")),
    }
    if e.group == "only_base":
        found["last_year"] = sum(r.plan_year == years - 1 for r in e.rows)
        found["rows"] = [
            [
                r.path,
                r.plan_year,
                None if extra is None else round(extra),
                None if r.held_base is None else round(r.held_base),
                None if extra is None else extra > rules.DOLLAR_FLOOR,
            ]
            for r in e.rows
            for extra in (
                None if r.tax_before_base is None else r.tax_before_optimized - r.tax_before_base,
            )
        ]
    return found


def _detail(link, phase, change, years: dict) -> str | None:
    """What the spec says of a phase link beyond its result. `income_parts`: the way
    conversions and pre-tax withdrawals together moved, by more than the dollar floor a
    year, else "same". `bracket_from_income`: the way the phase's taxable income moved
    and the way the deduction used moved, by more than the floor a year."""
    from analyst_agent.phases import rules

    if phase is None or link.link_id not in ("income_parts", "bracket_from_income"):
        return None
    span = slice(phase.first_plan_year, phase.first_plan_year + phase.years)

    def way(fields: tuple[str, ...]) -> str:
        b, o = (sum(getattr(r, f) for r in years[s][span] for f in fields) for s in SUBJECTS)
        return rules.moved(b / phase.years, o / phase.years, rules.DOLLAR_FLOOR)

    if link.link_id == "income_parts":
        return way(("roth_conversion", "pretax_withdrawal"))
    return f"taxable {change.line('taxable_income').moved}, deduction {way(('deduction',))}"


def _way(link) -> str | None:
    """Which way the link reads: the taxable income it tests for `income_parts`, the
    impact for `bracket_from_income`; None for the others."""
    t = link.terms
    pair = {
        "income_parts": ("taxable_income_base", "taxable_income_optimized"),
        "bracket_from_income": ("impact_base", "impact_optimized"),
    }.get(link.link_id)
    if pair is None:
        return None
    return "higher" if t[pair[1]] > t[pair[0]] else "lower"


def _example_facts(comparison) -> dict:
    """The worked examples' link and path facts, rounded as the spec prints them."""
    facts: dict = {}
    for k in comparison.links:
        t = k.terms
        if k.link_id == "income_parts" and k.phase_id == "pre_ss":
            facts["pre_ss_parts"] = {
                name: round(t[f"{name}_optimized"] - t[f"{name}_base"])
                for name in (
                    "ordinary_income",
                    "roth_conversion",
                    "pretax_withdrawal",
                    "interest",
                    "deduction",
                    "taxable_income",
                )
            }
            facts["pre_ss_parts_link"] = [k.passed, k.because]
        if k.link_id == "account_empty":
            facts.setdefault("account_empty", []).append(
                [k.about, k.phase_id, round(t["year"]), k.passed]
            )
        if k.link_id == "severity_mix":
            facts["severity_mix"] = {
                "only_optimized": round(t["only_optimized"]),
                "under_base_median": round(t["under_base_median"]),
                "both_fail": round(t["both_fail"]),
                "like": [
                    round(100 * t["like_base"], 1) if "like_base" in t else None,
                    round(100 * t["like_optimized"], 1) if "like_optimized" in t else None,
                ],
                "passed": k.passed,
                "because": k.because,
            }
    return facts


# Totals: JSON-stable (str keys, lists) -----------------------------------------------------


def _median(values: list[float]) -> float | None:
    return round(statistics.median(values)) if values else None


def _link_key(link_id: str, about: str | None, way: str | None) -> str:
    """A link's row in the totals: its id, the way it reads where it has one, and what it
    is about where a plan or phase has one of each."""
    key = link_id if way is None else f"{link_id}:{way}"
    if link_id in ("bracket_from_income", "stress_arithmetic", "path_tax", "account_empty"):
        key = f"{key}:{about}"
    return key


def totals(rows: list[dict]) -> dict:
    answered = [r for r in rows if r["status"] == "answered"]
    readings = [(r["record_id"], x) for r in answered for x in r["readings"]]
    worse_shown = [(rid, x) for rid, x in readings if x[1] == "worse"]
    must = [(rid, x) for rid, x in readings if x[4]]
    floor_free = [x for _, x in must if x[0] != "sustainable_spending"]
    stress_rows = [
        (r["record_id"], m, r["stress"][m], r["shows"][m]) for r in answered for m in STRESS
    ]
    fewer = [(rid, m, c, s) for rid, m, c, s in stress_rows if c[3] < c[1]]
    larger = [(rid, m, c, s) for rid, m, c, s in stress_rows if s == "worse"]
    sev = [r for r in answered if r["shows"]["shortfall_severity"] == "worse"]
    deeper = [r for r in sev if r["severity"] and r["severity"]["deeper"] == "deeper"]
    lower_success = [r for r in answered if r["shows"]["probability_of_success"] == "worse"]
    spend = Counter(r["spending_moved"] for r in answered)

    def group(g: str) -> dict:
        tests = [(r["record_id"], r["path_tests"][g]) for r in answered if g in r["path_tests"]]
        found = {
            "paths": sum(t["paths"] for _, t in tests),
            "plans": len(tests),
            "holds": sum(t["holds"] or 0 for _, t in tests),
            "pattern": sum(1 for _, t in tests if t["pattern"]),
        }
        if g == "only_base":
            rows_ = [x for _, t in tests for x in (t["rows"] or [])]
            found |= {
                "extra_median": _median([x[2] for x in rows_]),
                "held_median": _median([x[3] for x in rows_]),
                "last_year": sum(t["last_year"] for _, t in tests),
                "fails": [
                    [rid, x[0], x[2]] for rid, t in tests for x in t["rows"] or [] if x[4] is False
                ],
            }
        else:
            big = [t for _, t in tests if t["paths"] >= 10]
            found |= {
                "plans_ten_or_more": len(big),
                "over_half": sum(1 for t in big if 2 * (t["holds"] or 0) > t["paths"]),
            }
        return found

    links: dict = {}
    decided: dict = {}
    lower_fails: dict = {}
    fail_phases: dict = {}
    for r in answered:
        for link_id, phase_id, about, way, passed, because, detail in r["links"]:
            key = _link_key(link_id, about, way)
            entry = links.setdefault(key, {"tested": 0, "passed": 0, "because": 0, "plans": 0})
            entry["tested"] += 1
            entry["passed"] += int(passed)
            entry["because"] += int(because)
            if link_id == "income_parts":
                decided[way] = decided.get(way, 0) + int(detail == way)
            if link_id == "bracket_from_income" and way == "lower" and not passed:
                split = lower_fails.setdefault(about, {})
                split[detail] = split.get(detail, 0) + 1
                fail_phases[(r["record_id"], phase_id)] = detail
        for key in {_link_key(k[0], k[2], k[3]) for k in r["links"]}:
            links[key]["plans"] += 1
    lifetime = [r for r in answered if r["lifetime"] and r["lifetime"]["moved"] == "higher"]
    return {
        "records": len(rows),
        "status": dict(Counter(r["status"] for r in rows)),
        "shown_worse": {
            "readings": len(worse_shown),
            "plans": len({rid for rid, _ in worse_shown}),
        },
        "by_metric": {
            m: {
                w: sum(1 for r in answered if r["shows"][m] == w)
                for w in ("better", "worse", "same")
            }
            for m in METRICS
        },
        "must_say": {
            "readings": len(must),
            "plans": len({rid for rid, _ in must}),
            "said_worse_plans": len({rid for rid, x in must if x[3]}),
            "without_spending": len(floor_free),
        },
        "treatments": {m: dict(Counter(x[5] for _, x in readings if x[0] == m)) for m in METRICS},
        "reads": {m: dict(Counter(x[2] for _, x in readings if x[0] == m)) for m in METRICS},
        "sustainable": {
            "lower": spend.get("lower", 0),
            "same": spend.get("same", 0),
            "higher": spend.get("higher", 0),
            "shown_worse_under_floor": sum(
                1
                for _, x in readings
                if x[0] == "sustainable_spending" and x[1] == "worse" and not x[4]
            ),
        },
        "stress": {
            "readings": len(stress_rows),
            "larger": {
                "more": sum(1 for *_, c, _s in larger if c[3] > c[1]),
                "as_many": sum(1 for *_, c, _s in larger if c[3] == c[1]),
                "fewer": sum(1 for *_, c, _s in larger if c[3] < c[1]),
            },
            "fewer": {
                "readings": len(fewer),
                "plans": len({rid for rid, *_ in fewer}),
                "by_one_or_two": sum(1 for *_, c, _s in fewer if c[1] - c[3] <= 2),
                "not_larger": sum(1 for *_, s in fewer if s != "worse"),
                "list": [[rid, STRESS[m], c[1], c[3], s] for rid, m, c, s in fewer],
            },
            "set_differs": sum(1 for r in answered if r["stress_set_differs"]),
        },
        "severity": {
            "larger": len(sev),
            "deeper": len(deeper),
            "not_deeper": len(sev) - len(deeper),
            "deeper_ten_or_more": sum(1 for r in deeper if r["severity"]["shared"] >= 10),
            "deeper_under_ten": [
                [r["record_id"], r["severity"]["shared"]]
                for r in deeper
                if r["severity"]["shared"] < 10
            ],
            "all_rescued_under_median": sum(
                1
                for r in sev
                if r["severity"]["only_optimized"]
                and r["severity"]["under_median"] == r["severity"]["only_optimized"]
            ),
            "with_rescued": sum(1 for r in sev if r["severity"]["only_optimized"]),
        },
        "success": {
            "lower": len(lower_success),
            "only_base_per_plan": dict(
                sorted(
                    Counter(
                        str(r["path_tests"].get("only_base", {}).get("paths", 0))
                        for r in lower_success
                    ).items()
                )
            ),
        },
        "paths": {g: group(g) for g in GROUPS},
        "lifetime": {
            "higher": len(lifetime),
            "lower": sum(
                1 for r in answered if r["lifetime"] and r["lifetime"]["moved"] == "lower"
            ),
            "same": sum(1 for r in answered if r["lifetime"] and r["lifetime"]["moved"] == "same"),
            "estate_covers": sum(1 for r in lifetime if r["lifetime"]["covers"]),
            "fails": [r["record_id"] for r in lifetime if not r["lifetime"]["covers"]],
            "extra": [
                min((r["lifetime"]["extra"] for r in lifetime), default=None),
                max((r["lifetime"]["extra"] for r in lifetime), default=None),
            ],
        },
        "links": dict(sorted(links.items())),
        "income_parts_decided": dict(sorted(decided.items())),
        "bracket_lower_fails": {
            about: dict(sorted(split.items())) for about, split in sorted(lower_fails.items())
        },
        "bracket_lower_fail_phases": dict(sorted(Counter(fail_phases.values()).items())),
        "no_basis": [[rid, x[0]] for rid, x in must if x[5] not in ("exact", "pattern", "none")],
        "read_back": [[r["record_id"], b[0]] for r in answered for b in r["read_back"]],
        "trace_missing": [r["record_id"] for r in answered if r["switch"] and not r["trace"]],
    }


def problems(rows: list[dict]) -> list[str]:
    """A must-say reading with no treatment; an exact treatment with no link or on a link
    that did not pass, or a severity cause with no "because"; a pattern on evidence with
    none; a "because" on a failed link; a read-back that differs; a missing trace with the
    switch on; path sets that do not partition the paths; spending read lower other than
    where it fell by more than its floor; or a count that differs from the expected."""
    t = totals(rows)
    found = [f"{rid}: {m} must be said and has no treatment" for rid, m in t["no_basis"]]
    found += [f"{rid}: the read-back of {what} differs" for rid, what in t["read_back"]]
    found += [f"{rid}: no trace with the switch on" for rid in t["trace_missing"]]
    for r in rows:
        if r["status"] != "answered":
            continue
        rid = r["record_id"]
        for metric, _shows, _reads, _worse, must, cause, basis, links in r["readings"]:
            if not must:
                continue
            if cause == "exact" and not (links and all(passed for passed, _ in links)):
                found.append(f"{rid}: {metric} is exact with no link, or on one that failed")
            if (
                cause == "exact"
                and metric == "shortfall_severity"
                and not all(because for _, because in links)
            ):
                found.append(f"{rid}: severity's mix is its cause with no 'because'")
            if cause == "pattern" and not any(b.endswith(":pattern") for b in basis):
                found.append(f"{rid}: {metric} is a pattern on evidence with none")
        for link_id, phase_id, about, _way, passed, because, _detail in r["links"]:
            if because and not passed:
                found.append(f"{rid}: {link_id} ({phase_id or about}) says because and failed")
        paths = sum(r["sets"].values())
        if paths != 1000:
            found.append(f"{rid}: the path sets hold {paths} paths")
    said_lower = t["reads"]["sustainable_spending"].get("lower", 0)
    if said_lower != t["sustainable"]["lower"]:
        found.append(
            f"sustainable spending reads lower on {said_lower}, "
            f"and fell by more than its floor on {t['sustainable']['lower']}"
        )
    p, life = t["paths"], t["lifetime"]
    checks = {
        "shown_worse": t["shown_worse"],
        "by_metric": {m: t["by_metric"][m]["worse"] for m in METRICS},
        "must_say": {k: t["must_say"][k] for k in ("readings", "plans", "said_worse_plans")},
        "must_say_without_spending": t["must_say"]["without_spending"],
        "sustainable": {k: t["sustainable"][k] for k in ("lower", "same", "higher")},
        "stress_larger": t["stress"]["larger"],
        "stress_fewer": {k: v for k, v in t["stress"]["fewer"].items() if k != "list"},
        "stress_set_differs": t["stress"]["set_differs"],
        "severity": {
            **{k: t["severity"][k] for k in ("larger", "deeper", "not_deeper")},
            "deeper_ten_or_more": t["severity"]["deeper_ten_or_more"],
            "deeper_under_ten": len(t["severity"]["deeper_under_ten"]),
        },
        "success_lower": t["success"]["lower"],
        "only_base": {k: p["only_base"][k] for k in ("paths", "plans")},
        "only_optimized": {k: p["only_optimized"][k] for k in ("paths", "plans")},
        "only_base_tax": {
            k: p["only_base"][k] for k in ("holds", "extra_median", "held_median", "last_year")
        },
        "only_optimized_tax": {
            "holds": p["only_optimized"]["holds"],
            "pattern_plans": p["only_optimized"]["pattern"],
            "plans_ten_or_more": p["only_optimized"]["plans_ten_or_more"],
            "over_half": p["only_optimized"]["over_half"],
        },
        "both_fail_tax": {
            "plans_ten_or_more": p["both_fail"]["plans_ten_or_more"],
            "pattern": p["both_fail"]["pattern"],
        },
        "lifetime_higher": {
            "plans": life["higher"],
            "estate_covers": life["estate_covers"],
            "fails": life["fails"],
        },
    }
    for key, got in checks.items():
        if got != DESIGN[key]["value"]:
            found.append(f"{key}: {got} against the expected {DESIGN[key]['value']}")
    return found


# Markdown --------------------------------------------------------------------------------


def _design(key: str, render=str) -> str:
    design = DESIGN.get(key)
    if design is None:
        return ""
    mark = " *" if design.get("floor") else " +" if design.get("premiums") else ""
    own = f" (design: {design['design']})" if "design" in design else ""
    return render(design["value"]) + mark + own


def _slash(d: dict, keys) -> str:
    return " / ".join(f"{d.get(k, 0):,}" for k in keys)


def _money(v, cents: bool = False) -> str:
    if v is None:
        return ""
    text = f"${abs(v):,.2f}" if cents else f"${abs(v):,.0f}"
    return f"-{text}" if v < 0 else text


def _legend() -> list[str]:
    from analyst_agent.phases import rules

    return [
        "A reading shows better, worse or the same by its two figures as the packet shows "
        "them. What the reply says it as differs by metric: probability of success and "
        "median net to heirs read as they show; shortfall severity reads larger or smaller, "
        "never worse; sustainable spending reads lower or higher only by more than "
        f"${rules.SPENDING_FLOOR:,.0f} a year, else about the same; a stress reads larger or "
        "smaller as it shows, and is worse only when the optimized plan funds fewer of the "
        "stress paths under the stress, whatever it shows. The stress paths are the first "
        "250 of the 1,000.",
        "",
        "A reading that must be said carries one treatment: exact (a passed exact link "
        "gives its cause), pattern (path facts on enough paths, over half of them holding) "
        "or none (the no-cause sentence follows its figures; the counts may still be "
        f"stated). A path test says the failing plan paid more than ${rules.DOLLAR_FLOOR:,.0f} "
        "more tax before the year it first fell short, against the plan that funds the path; "
        "on the paths both plans fail, the optimized plan against the base plan, before the "
        "earlier of their first short years. Higher and lower are not better and worse.",
        "",
        "The expected counts are the design's, measured on the same 252 records, except "
        "where a floor decides a count (marked *) or it reads each path's tax (marked +). "
        f"Those were recounted at the ${rules.DOLLAR_FLOOR:,.0f} floor before the build, by "
        "scripts separate from this table, on the engine's total tax, which leaves out "
        "Medicare premiums; the design's measurement summed taxes with them. The design's "
        "own figure follows in brackets where it differs. Every count must match the "
        "expected.",
    ]


def _example_lines(rows: list[dict]) -> list[str]:
    by = {r["record_id"]: r for r in rows if r["status"] == "answered"}
    lines = ["## The worked examples", ""]
    iv = by.get("IV-1_r0")
    if iv and "example" in iv:
        e = iv["example"]
        parts = e.get("pre_ss_parts", {})
        mix = e.get("severity_mix", {})
        link = e.get("pre_ss_parts_link", [None, None])
        c = iv["stress"]["inflation_risk"]
        lines += [
            "**IV-1_r0.** Pre-Social Security, optimized against base: "
            + ", ".join(f"{name.replace('_', ' ')} {v:+,}" for name, v in parts.items())
            + f" (`income_parts` passed {link[0]}, because {link[1]}). Severity: "
            f"{mix.get('only_optimized')} paths only the optimized plan funds, "
            f"{mix.get('under_base_median')} of them cut "
            f"under the base plan's median; on the {mix.get('both_fail')} paths both fail "
            f"{mix.get('like', [None, None])[1]}% against {mix.get('like', [None, None])[0]}%. "
            f"Inflation stress: the optimized plan funds {c[2]} without the stress and {c[3]} "
            f"under it; the base plan {c[0]} and {c[1]}.",
            "",
        ]
    bu = by.get("BU-1_r0")
    if bu and "example" in bu:
        empties = bu["example"].get("account_empty", [])
        lines += [
            "**BU-1_r0.** `account_empty`: "
            + (
                "; ".join(
                    f"the {about} plan's pre-tax account from {year} (phase {SHORT.get(p, p)}, "
                    f"passed {ok})"
                    for about, p, year, ok in empties
                )
                or "none"
            )
            + ".",
            "",
        ]
    br = by.get("BR-7_r3")
    if br:
        ob = br["path_tests"].get("only_base", {})
        rows_ = ob.get("rows") or []
        lines += [
            f"**BR-7_r3.** {ob.get('paths', 0)} paths only the base plan funds, "
            f"{ob.get('last_year', 0)} of them in the plan's last year (plan year "
            + ", ".join(sorted({str(x[1]) for x in rows_}))
            + f"); the optimized plan paid {_money((ob.get('extra') or [None])[0])} to "
            f"{_money((ob.get('extra') or [None] * 3)[2])} more tax before it, and the base "
            f"plan still held {_money((ob.get('held') or [None])[0])} to "
            f"{_money((ob.get('held') or [None] * 3)[2])}. Sustainable spending moved "
            f"{_money(br['spending_change'], cents=True)} a year.",
            "",
        ]
    return lines


def _markdown(rows: list[dict], planning_date: str, versions: dict | None = None) -> str:
    t = totals(rows)
    lines = [
        "# What reads worse or larger, and why (build step 4)",
        "",
        f"Owl plans pinned to {planning_date}; market set `{MARKET_SET}`; the interim weakness "
        "library; the scripted policy, so no model was called; written by "
        "`benchmark/mvp1/worse_table.py` (see its docstring).",
        "",
    ]
    if versions:
        lines += [
            _versions_line(versions).strip()
            + f" Comparison rules `{versions['comparison_rules']}`.",
            "",
        ]
    lines += [*_legend(), ""]
    answered = t["status"].get("answered", 0)
    lines += [f"{t['records']} records; answered {answered}.", ""]
    if not answered:
        lines.append("No record was answered.")
        return "\n".join(lines) + "\n"
    s, st, sev, p, life = t["sustainable"], t["stress"], t["severity"], t["paths"], t["lifetime"]
    lines += [
        "## Totals",
        "",
        "| What | This run | Expected |",
        "| --- | --- | --- |",
        f"| Readings that show worse or larger | {t['shown_worse']['readings']} on "
        f"{t['shown_worse']['plans']} plans | "
        + _design("shown_worse", lambda v: f"{v['readings']} on {v['plans']} plans")
        + " |",
        "| Shown worse: success / severity / spending / heirs / healthcare / early / inflation | "
        + _slash({m: t["by_metric"][m]["worse"] for m in METRICS}, METRICS)
        + " | "
        + _design("by_metric", lambda v: _slash(v, METRICS))
        + " |",
        f"| Readings the reply must say | {t['must_say']['readings']} on "
        f"{t['must_say']['plans']} plans; said as worse on {t['must_say']['said_worse_plans']} "
        "| "
        + _design(
            "must_say",
            lambda v: (
                f"{v['readings']} on {v['plans']} plans; said as worse on {v['said_worse_plans']}"
            ),
        )
        + " |",
        f"| Of those, success, severity and the stresses (no floor decides them) | "
        f"{t['must_say']['without_spending']} | {_design('must_say_without_spending')} |",
        "| Sustainable spending lower / about the same / higher | "
        + _slash(s, ("lower", "same", "higher"))
        + " | "
        + _design("sustainable", lambda v: _slash(v, ("lower", "same", "higher")))
        + " |",
        f"| Shown worse but within the floor | {s['shown_worse_under_floor']} | |",
        "| Larger stress readings: more / as many / fewer funded under the stress | "
        + _slash(st["larger"], ("more", "as_many", "fewer"))
        + " | "
        + _design("stress_larger", lambda v: _slash(v, ("more", "as_many", "fewer")))
        + " |",
        f"| Stress readings funding fewer under the stress | {st['fewer']['readings']} on "
        f"{st['fewer']['plans']} plans; {st['fewer']['by_one_or_two']} by one or two paths; "
        f"{st['fewer']['not_larger']} not larger | "
        + _design(
            "stress_fewer",
            lambda v: (
                f"{v['readings']} on {v['plans']} plans; {v['by_one_or_two']} by one or "
                f"two paths; {v['not_larger']} not larger"
            ),
        )
        + " |",
        f"| Plans where the stress paths and all paths move success differently | "
        f"{st['set_differs']} | {_design('stress_set_differs')} |",
        f"| Severity larger: deeper like for like / not deeper | {sev['deeper']} / "
        f"{sev['not_deeper']} of {sev['larger']} | "
        + _design("severity", lambda v: f"{v['deeper']} / {v['not_deeper']} of {v['larger']}")
        + " |",
        f"| Deeper on ten or more shared paths / fewer | {sev['deeper_ten_or_more']} / "
        f"{len(sev['deeper_under_ten'])} | "
        + _design("severity", lambda v: f"{v['deeper_ten_or_more']} / {v['deeper_under_ten']}")
        + " |",
        f"| Success lower | {t['success']['lower']} | {_design('success_lower')} |",
        f"| Paths only the base plan funds | {p['only_base']['paths']:,} on "
        f"{p['only_base']['plans']} plans | "
        + _design("only_base", lambda v: f"{v['paths']:,} on {v['plans']} plans")
        + " |",
        f"| Paths only the optimized plan funds | {p['only_optimized']['paths']:,} on "
        f"{p['only_optimized']['plans']} plans | "
        + _design("only_optimized", lambda v: f"{v['paths']:,} on {v['plans']} plans")
        + " |",
        f"| Lifetime tax higher; the estate gain exceeds the extra tax | {life['higher']}; "
        f"{life['estate_covers']} | "
        + _design("lifetime_higher", lambda v: f"{v['plans']}; {v['estate_covers']}")
        + " |",
        "",
        "## Readings that show worse or larger, by treatment",
        "",
        "| Metric | Shown worse | Reads | Exact | Pattern | None | Not said |",
        "| --- | ---: | --- | ---: | ---: | ---: | ---: |",
    ]
    for m in METRICS:
        tr = t["treatments"][m]
        reads = ", ".join(f"{k} {v}" for k, v in sorted(t["reads"][m].items()))
        lines.append(
            f"| {NAMES[m]} | {t['by_metric'][m]['worse']} | {reads} | "
            + " | ".join(str(tr.get(c, 0)) for c in CAUSES)
            + " |"
        )
    lines += [
        "",
        "A reading counts here when it shows worse or larger, or funds fewer paths under a "
        'stress. "Not said" is a reading the reply does not say as worse: sustainable '
        "spending within its floor.",
        "",
        "## Stress readings that fund fewer paths under the stress",
        "",
        "| Plan | Stress | Stressed funded, base to optimized | Shows |",
        "| --- | --- | --- | --- |",
        *(
            f"| {rid} | {key} | {b} to {o} | {shows} |"
            for rid, key, b, o, shows in st["fewer"]["list"]
        ),
        "",
        "## Shortfall severity, like for like",
        "",
        f"Severity reads larger on {sev['larger']} plans. On {sev['with_rescued']} of them "
        "some paths are funded only by the optimized plan; on "
        f"{sev['all_rescued_under_median']} every such path was cut under the base plan's "
        f"median. Deeper on the paths both plans fail: {sev['deeper']}; of those, "
        f"{sev['deeper_ten_or_more']} on ten or more shared paths, and under ten on "
        + (", ".join(f"{rid} ({n})" for rid, n in sev["deeper_under_ten"]) or "none")
        + ".",
        "",
        "## Path tests",
        "",
        "| Group | Paths | Plans | Paid more | Pattern plans | Median extra tax | "
        "Median held | Expected |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for g in GROUPS:
        x = p[g]
        design = {
            "only_base": _design(
                "only_base_tax",
                lambda v: f"holds {v['holds']}, ${v['extra_median']:,}, ${v['held_median']:,}",
            ),
            "only_optimized": _design(
                "only_optimized_tax",
                lambda v: f"holds {v['holds']:,}; {v['pattern_plans']} pattern plans",
            ),
            "both_fail": _design(
                "both_fail_tax",
                lambda v: f"{v['pattern']} of {v['plans_ten_or_more']} plans a pattern",
            ),
        }[g]
        lines.append(
            f"| {GROUP_NAMES[g]} | {x['paths']:,} | {x['plans']} | {x['holds']:,} | "
            f"{x['pattern']} | {_money(x.get('extra_median'))} | "
            f"{_money(x.get('held_median'))} | {design} |"
        )
    ob, oo = p["only_base"], p["only_optimized"]
    lines += [
        "",
        f"Of the paths only the base plan funds, {ob['last_year']} fall short in the plan's "
        "last year; the statement fails on "
        + (
            ", ".join(f"{rid} path {path} ({_money(extra)})" for rid, path, extra in ob["fails"])
            or "none"
        )
        + f". Of the {oo['plans_ten_or_more']} plans with ten or more paths only the "
        f"optimized plan funds, it holds on over half on {oo['over_half']}.",
        "",
        "## Lifetime tax where higher",
        "",
        f"Higher on {life['higher']}, lower on {life['lower']}, the same on {life['same']}; "
        f"higher by {_money(life['extra'][0])} to {_money(life['extra'][1])}. The estate gain "
        f"after heirs' tax exceeds the extra tax on {life['estate_covers']}; it does not on "
        + (", ".join(life["fails"]) or "none")
        + ".",
        "",
        "| Plan | Extra lifetime tax | Estate gain after heirs' tax | Exceeds |",
        "| --- | ---: | ---: | --- |",
    ]
    for r in rows:
        if r["status"] == "answered" and r["lifetime"] and r["lifetime"]["moved"] == "higher":
            lt = r["lifetime"]
            lines.append(
                f"| {r['record_id']} | {_money(lt['extra'])} | {_money(lt['estate_gain'])} | "
                f"{'yes' if lt['covers'] else 'no'} |"
            )
    lines += [
        "",
        "## Links",
        "",
        "| Link | Tested | Passed | Because | Plans |",
        "| --- | ---: | ---: | ---: | ---: |",
        *(
            f"| `{k}` | {v['tested']:,} | {v['passed']:,} | {v['because']:,} | {v['plans']} |"
            for k, v in t["links"].items()
        ),
        "",
        "Phase links are counted once per phase, plan links once per plan; a key's second "
        "part is the way the link reads (taxable income or the impact) or what it is about.",
        "",
        "Conversions and pre-tax withdrawals together moved the way taxable income did, by "
        "more than the floor a year, in "
        + " and ".join(
            f"{n} of the {t['links'].get(f'income_parts:{way}', {}).get('tested', 0)} phases "
            f"where `income_parts` reads {way}"
            for way, n in t["income_parts_decided"].items()
        )
        + ". Where `bracket_from_income` reads lower and fails, by the way the "
        "phase's taxable income moved and the way the deduction used moved (by more than "
        "the floor a year):",
        "",
        "| About | Taxable income, deduction | Phases |",
        "| --- | --- | ---: |",
        *(
            f"| {about} | {split} | {n} |"
            for about, splits in t["bracket_lower_fails"].items()
            for split, n in splits.items()
        ),
        "",
        f"Those {sum(sum(v.values()) for v in t['bracket_lower_fails'].values())} links fall "
        f"on {sum(t['bracket_lower_fail_phases'].values())} phases: "
        + "; ".join(f"{split} on {n}" for split, n in t["bracket_lower_fail_phases"].items())
        + ".",
        "",
        *_example_lines(rows),
        "## Records",
        "",
        "| Record | Readings shown worse or larger, or said worse (metric: reads, treatment) |",
        "| --- | --- |",
    ]
    for r in rows:
        if r["status"] != "answered":
            lines.append(f"| {r['record_id']} | handed off: {r['status']} |")
            continue
        text = "; ".join(f"{NAMES[x[0]]}: {x[2]}, {x[5]}" for x in r["readings"])
        lines.append(f"| {r['record_id']} | {text} |")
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
        help="rewrite worse_table.md from worse_table.json without running",
    )
    args = parser.parse_args(argv)
    if args.markdown_only:
        saved = json.loads((HERE / "worse_table.json").read_text())
        (HERE / "worse_table.md").write_text(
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
    (HERE / "worse_table.json").write_text(
        json.dumps(
            {
                "planning_date": planning_date,
                "versions": versions,
                "market_set": MARKET_SET,
                "draws": args.draws,
                "workers": args.workers,
                "path_tax_detail": _engines().simulator.path_tax_detail,
                "total_s": round(time.monotonic() - started, 1),
                "totals": totals(rows),
                "rows": rows,
            },
            indent=1,
        )
        + "\n"
    )
    text = _markdown(rows, planning_date, versions)
    (HERE / "worse_table.md").write_text(text)
    print(text.split("\n## Records")[0])
    found = problems(rows)
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
