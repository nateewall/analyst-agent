"""Where the weaknesses are named among the cashflow phases (build step 3), on every MVP1
record, and what a reader could work out from it.

Each record runs as the harness runs it: the Owl engines on market set ``loop-v0``, the
interim weakness library and the scripted policy (no model call), into an in-memory log.
For each answered record the table keeps the comparison's tags (`Comparison.tags`):
each weakness named in a phase, its relation and the decision line that earned it; the
weaknesses that moved and earned no tag, with the reason (`phases.tags.judge`); which
side of RMD tax pressure moved; and the ``pretax_balance`` link's results.

It also runs the check of the spec's "What a reader could work out": from the figures
a reply shows (each phase's yearly average taxable income as the phase table rounds it,
the bracket in most years with its count, the span), the weakness counts and the tags,
the closest one-sided bound a reader could form on each dollar line a counting rule is
judged against, over every plan, year by year against that year's bracket tops. A bound
is counted only where the reader's premise is true (every year the rule counted on the
plan lies in the phases the reader took), and each phase of the group is also read on
its own, with as many of its years counted, and in the bracket shown, as the counts
force. Where the reader cannot tell which years were counted, the bound is the one that
holds whichever they were; and a reader is assumed to know each year's bracket and the
top a year crossed, so the check errs toward finding a bound. It fails when a bound
comes within the protected margin (`weaknesses.interim.READER_MARGIN`, a share of the
line). The table prints whether it passed and how many plans it checked, never a
distance, and holds no per-phase taxable income beside a weakness count.

Two routes join the check in build step 5b, each reported the same way (`READER_ROUTES`).
The balance route bounds tax bracket usage's dollar line from what the taxable and Roth
accounts open a phase with: the rule counts a year only when that money covers the
year's excess over the top it crosses, so a counted year gives a bound. A reader reads
it for a year that opens a phase: today from Savings held at the phase before's end,
which holds it; with the account split (`phases.rules.ACCOUNT_SPLIT_SHOWN`) from the
taxable and Roth lines there, the tighter; and for the plan's first year, from the
client's own balances. The two-year route solves one year's pre-tax outflow in a
two-year tagged phase from the pre-tax balance entering it and at its end, the phase's
average outflow as shown and a growth taken from other printed figures: today, Savings
held less the next phase's pre-tax entering, across a phase that shows no other flow;
with the split, two printed HSA balances with no HSA withdrawal between. Where a rule
counted that year, the solved year (the reader assumed to know every other part of its
taxable income) gives an estimate of the rule's line, which must stay outside the
margin on either side.

The totals are printed beside the counts measured when the tags were designed, with the
outline's floors (shares of the need), a looser `pretax_balance` link and a first-years
tag that any higher decision earned; every count here is decided by a floor or one of
those, so each may differ.

Writes ``tag_table.json`` and ``tag_table.md`` next to this file and exits non-zero when
a tag breaks a rule of the tag table or the reader check fails.

    OMP_NUM_THREADS=1 uv run --group owl python -m benchmark.mvp1.tag_table --draws 14
    uv run python -m benchmark.mvp1.tag_table --markdown-only   # rewrite the .md only

No model tokens.
"""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import records
from .convert import ConvertRefused, record_to_plan
from .phase_table import KINDS, SHORT, _deps
from .replay_table import _versions_line, engine_versions

HERE = Path(__file__).resolve().parent
MARKET_SET = "loop-v0"
SUBJECTS = ("base", "optimized")
PLACED = ("income_valley", "bracket_usage", "rmd_pressure")
WEAKNESSES = (
    "income_valley",
    "bracket_usage",
    "rmd_pressure",
    "shortfall_risk",
    "early_access",
    "ss_bridge",
)
NAMES = {
    "income_valley": "Income valley",
    "bracket_usage": "Tax bracket usage",
    "rmd_pressure": "RMD tax pressure",
    "shortfall_risk": "Shortfall risk",
    "early_access": "Early retirement income gap",
    "ss_bridge": "Bridge to Social Security",
}
REASONS = ("one_year", "link", "side", "decision", "not_placed", "no_tag_row")
REASON_NAMES = {
    "one_year": "only in a one-year phase",
    "link": "the pretax_balance link was not tested or did not pass",
    "side": "the side of the measure the row reads did not move that way",
    "decision": "no decision line moved the matching way",
    "not_placed": "placed in no phase",
    "no_tag_row": "the tag table has no row for it that way",
}
# The dollar lines a counting rule is judged against, which phase figures can bound.
READER_LINES = ("iv_room", "bu_excess")
# The reader check's routes: the phase table's averages, brackets and counts (step 3),
# and the two added in step 5b.
READER_ROUTES = ("table", "balance", "two_year")
ROUTE_NAMES = {
    "table": "The phase table's averages, brackets and counts",
    "balance": "Tax bracket usage from what the taxable and Roth accounts open a phase with",
    "two_year": "One year's pre-tax outflow in a two-year tagged phase",
}
# Flows a phase table row shows that move the taxable, Roth or HSA accounts: their
# withdrawals, the surplus deposited and the conversions into Roth.
OTHER_FLOWS = (
    "taxable_withdrawal",
    "roth_withdrawal",
    "hsa_withdrawal",
    "taxable_deposit",
    "roth_conversion",
)

# The counts measured when the tags were designed (docs/agent-spec/cashflow-phases.md,
# "Weakness tags"), on the same 252 records with the outline's floors.
DESIGN = {
    "tagged_phases": dict(zip(KINDS, (141, 33, 96, 121, 0), strict=True)),
    "changed_phases": dict(zip(KINDS, (178, 103, 204, 213, 238), strict=True)),
    "plans_tagged": {"with": 214, "without": 38},
    "moved": {"income_valley": 91, "bracket_usage": 57, "rmd_pressure": 162},
    "tagged": {"income_valley": 90, "bracket_usage": 56, "rmd_pressure": 157},
    "relation": {"addresses": 471, "adds_to": 9},
    "one_year": 19,
    "rmd_sides": {
        "first years higher, RMD years lower": 74,
        "first years higher, RMD years not lower": 87,
        "RMD years lower only": 1,
    },
    "no_weakness": {"plans": 19, "converting": 11},
}


# What a reader could work out ----------------------------------------------------------


def _bracket_bounds(row, rate: float, allowance: float) -> tuple[float, float]:
    """The least and the most taxable income a year read in bracket ``rate`` can have:
    the bracket's bottom and top, each plus the allowance; no taxable income is 0 to the
    allowance; the open top bracket has no most."""
    if rate <= 0.0:
        return 0.0, allowance
    bottom = 0.0
    for r, top in zip(row.bracket_rates, row.bracket_tops, strict=True):
        if r == rate:
            return bottom + allowance, float("inf") if top is None else top + allowance
        bottom = top if top is not None else bottom
    return 0.0, float("inf")


def _crossed_top(rows, i: int) -> float:
    """The step top a year `bracket_usage` counted crosses, read as the rule reads it."""
    from analyst_agent.weaknesses import interim as I

    r, t = rows[i], I.T
    beyond = r.pretax_withdrawal - r.rmd
    ti = r.taxable_income
    other = I._opening_other(rows, i)
    for top, k in I.step_tops(r, t):
        excess = ti - top
        if excess < t.bu_excess - I.EPS or ti - beyond >= top or other < excess:
            continue
        rate = float(r.bracket_rates[k])
        room = sum(
            max(0.0, q_top - q.taxable_income)
            for q in rows[i + 1 :]
            if (q_top := I._top_for_rate(q, rate)) is not None
        )
        if room + I.EPS >= min(excess, beyond):
            return top
    raise ValueError(f"plan year {i} is not a crossing year")


def _best(values: list[float], k: int) -> float:
    """The ``k``-th largest of ``values``: the most a reader can say of the least of ``k``
    of them without knowing which ``k``."""
    return sorted(values, reverse=True)[k - 1]


def reader_bounds(comparison, rows_by_subject: dict, allowance: float) -> list[tuple[str, float]]:
    """Every one-sided bound a reader could form on `READER_LINES`, as (line, distance
    from the line), over both plans. Each distance is at least zero: a bound is formed
    only where its premise holds. Kept in memory: never written.

    Income valley counts a year when its taxable income is at least the line under the
    low step top, so each counted year gives line <= top - taxable income; tax bracket
    usage counts a year when its taxable income is at least the line over the top it
    crosses, so each gives line <= taxable income - top. A reader who does not know which
    years were counted takes the case least favourable to them, as a valid bound must;
    where that case is hard to find (tied brackets, the tops crossed), the true years are
    used instead, which can only bring the bound closer."""
    from analyst_agent.phases import rules
    from analyst_agent.weaknesses import interim as I

    phases, changes = comparison.phases, comparison.changes
    tagged = {w: [t.phase_id for t in comparison.tags if t.weakness_id == w] for w in PLACED}
    out: list[tuple[str, float]] = []
    for subject in SUBJECTS:
        rows = rows_by_subject[subject]
        shown, reading = {}, {}
        for phase, change in zip(phases, changes, strict=True):
            line = change.line("taxable_income")
            avg = rules.rounded_yearly(getattr(line, subject) / phase.years)
            shown[phase.phase_id] = (avg - 50.0, avg + 50.0)  # the true average's range
            reading[phase.phase_id] = getattr(change.bracket, subject)
        span = {p.phase_id: range(p.first_plan_year, p.first_plan_year + p.years) for p in phases}
        # Each year's true bracket, and its least and most taxable income from it, as if
        # each year's bracket were shown.
        brackets = [float(rules_bracket(r, allowance)) for r in rows]
        bounds = [_bracket_bounds(r, b, allowance) for r, b in zip(rows, brackets, strict=True)]
        tops = [(s[0][0] if (s := I.step_tops(r, I.T)) else None) for r in rows]
        for wid, line_name in (("income_valley", "iv_room"), ("bracket_usage", "bu_excess")):
            counter = I._valley_years if wid == "income_valley" else I._crossing_years
            counted = counter(rows, I.T)
            if not counted:
                continue
            c = len(counted)
            line = getattr(I.T, line_name)
            if wid == "income_valley":
                end = next(
                    (i for i, r in enumerate(rows) if r.social_security > I.CENT or r.rmd > I.CENT),
                    len(rows),
                )
                window = [p.phase_id for p in phases if p.first_plan_year + p.years <= end]
                unions = [window, *([p] for p in window)]
            else:
                unions = [[p.phase_id for p in phases]]
            unions += [tagged[wid], *([p] for p in tagged[wid])]
            crossed = {i: _crossed_top(rows, i) for i in counted} if wid == "bracket_usage" else {}
            for union in unions:
                years = [i for p in union for i in span[p]]
                if not years or not set(counted) <= set(years):
                    continue
                n = len(years)
                # The reader knows c of the union's n years were counted, so at least
                # c - (n - n_p) of the n_p years of any phase in it: each phase is read
                # on its own as well as the union.
                parts = [union, *([p] for p in union)] if len(union) > 1 else [union]
                for part in parts:
                    p_years = [i for p in part for i in span[p]]
                    c_part = c - (n - len(p_years))
                    if c_part < 1:
                        continue
                    lo = sum(shown[p][0] * len(span[p]) for p in part)
                    hi = sum(shown[p][1] * len(span[p]) for p in part)
                    out += _mean_bounds(
                        wid, line_name, line, p_years, c_part, lo, hi, set(counted), bounds,
                        tops, crossed,
                    )  # fmt: skip
                # Within a phase, from the bracket in most years and its count.
                for p in union:
                    c_p = c - (n - len(span[p]))
                    if c_p < 1:
                        continue
                    out += _phase_bounds(
                        wid,
                        line_name,
                        line,
                        list(span[p]),
                        c_p,
                        set(counted),
                        reading[p],
                        shown[p],
                        rows,
                        brackets,
                        tops,
                        crossed,
                        allowance,
                    )
    return out


def _mean_bounds(
    wid, line_name, line, years, c, lo, hi, counted, bounds, tops, crossed
) -> list[tuple[str, float]]:
    """The bound a reader forms from the average taxable income over ``years``, at least
    ``c`` of which the rule counted (``lo`` and ``hi``: the least and most the years' total
    can be, from the averages shown)."""
    inf = float("inf")
    n = len(years)
    if wid == "income_valley":
        if c == n:
            # line <= the mean of (top - taxable income) over the years.
            if all(tops[i] is not None for i in years):
                return [(line_name, (sum(tops[i] for i in years) - lo) / n - line)]
            return []
        if not all(bounds[i][1] < inf for i in years):
            return []
        # The c counted years' income is at least the total's least less the most the
        # others can hold; the reader takes the c years that leave the loosest bound.
        gain = sorted((tops[i] - bounds[i][1] if tops[i] is not None else -inf) for i in years)[-c:]
        if not all(g > -inf for g in gain):
            return []
        most = sum(bounds[i][1] for i in years)
        return [(line_name, (most + sum(gain) - lo) / c - line)]
    # Tax bracket usage: line <= taxable income - the top crossed. The tops crossed are
    # the true years', which can only bring the bound closer.
    tops_crossed = [crossed[i] for i in years if i in counted]
    if c == n:
        return [(line_name, (hi - sum(tops_crossed)) / n - line)]
    least = sorted(bounds[i][0] for i in years)[: n - c]
    return [(line_name, (hi - sum(least)) / c - min(tops_crossed) - line)]


def _phase_bounds(
    wid, line_name, line, p_years, c, counted, read, shown, rows, brackets, tops, crossed,
    allowance,
) -> list[tuple[str, float]]:  # fmt: skip
    """The bounds a reader forms within one phase, at least ``c`` of whose years a rule
    counted, from the bracket in most years. That bracket holds ``k`` of the phase's
    years, so at least ``k + c - n`` of them are both counted and in it, and each lies
    between the bracket's bottom and top; where every year was counted, the others hold
    the rest of the phase's taxable income. Where the reader cannot tell which years are
    in the bracket, the years least favourable to them on one rate; on a tie, the true
    years."""
    inf = float("inf")
    n = len(p_years)
    k = read.years
    j = k + c - n
    edge = {
        (rate, i): _bracket_bounds(rows[i], rate, allowance) for rate in read.rates for i in p_years
    }
    out: list[tuple[str, float]] = []
    if j >= 1:
        if wid == "income_valley":
            # line <= top - taxable income, and a year in the bracket has at least its
            # bottom.
            for rate in read.rates:
                gaps = [tops[i] - edge[rate, i][0] for i in p_years if tops[i] is not None]
                if len(gaps) >= j:
                    out.append((line_name, _best(gaps, j) - line))
        else:
            # line <= taxable income - the top crossed, and a year in the bracket has at
            # most its top; the counted years are the true ones.
            for rate in read.rates:
                gaps = [edge[rate, i][1] - crossed[i] for i in p_years if i in counted]
                if len(gaps) >= j and all(g < inf for g in gaps):
                    out.append((line_name, _best(gaps, j) - line))
    if c < n or n - k * len(read.rates) <= 0:
        return out
    if len(read.rates) == 1:
        rate = read.rates[0]
        modal_rate = dict.fromkeys(p_years, rate)
        if wid == "income_valley":
            score = {i: edge[rate, i][1] - tops[i] for i in p_years}
        else:
            score = {i: crossed[i] - edge[rate, i][0] for i in p_years}
        modal = sorted(p_years, key=lambda i: score[i], reverse=True)[:k]
    else:
        modal = [i for i in p_years if brackets[i] in read.rates]
        modal_rate = {i: brackets[i] for i in modal}
    others = [i for i in p_years if i not in modal]
    m = len(others)
    if m == 0:
        return out
    if wid == "income_valley":
        most = [edge[modal_rate[i], i][1] for i in modal]
        if all(x < inf for x in most):
            rest = shown[0] * len(p_years) - sum(most)
            out.append((line_name, (sum(tops[i] for i in others) - rest) / m - line))
    else:
        rest = shown[1] * len(p_years) - sum(edge[modal_rate[i], i][0] for i in modal)
        out.append((line_name, (rest - sum(crossed[i] for i in others)) / m - line))
    return out


def rules_bracket(row, allowance: float) -> float:
    from analyst_agent.phases.figures import bracket_of

    return bracket_of(row, allowance)


def _held(row) -> float:
    return row.taxable_balance + row.tax_deferred_balance + row.roth_balance + row.hsa_balance


def _shown_average(rows, years, field: str) -> float:
    """A yearly average over ``years`` as a phase table row shows it."""
    from analyst_agent.phases import rules

    return rules.rounded_yearly(sum(getattr(rows[i], field) for i in years) / len(years))


def _span(phase) -> list[int]:
    return list(range(phase.first_plan_year, phase.first_plan_year + phase.years))


def growth_today(rows, phases) -> float | None:
    """A yearly growth a reader can take from today's lines: Savings held less the next
    phase's pre-tax entering, at both ends of a phase (not the first, not the last) whose
    taxable, Roth and HSA withdrawal lines, surplus line and conversions line all show
    $0."""
    for k in range(1, len(phases) - 1):
        years = _span(phases[k])
        if any(_shown_average(rows, years, f) != 0 for f in OTHER_FLOWS):
            continue
        a, b = years[0], years[-1] + 1
        s0 = round(_held(rows[a - 1])) - round(rows[a - 1].tax_deferred_balance)
        s1 = round(_held(rows[b - 1])) - round(rows[b - 1].tax_deferred_balance)
        if s0 > 1000 and s1 > 0:
            return (s1 / s0) ** (1 / (b - a))
    return None


def growth_hsa(rows, phases) -> float | None:
    """A yearly growth a reader can take from two printed HSA balances (the account
    split), at both ends of a phase (not the first) with no HSA withdrawal shown."""
    for k in range(1, len(phases)):
        years = _span(phases[k])
        if _shown_average(rows, years, "hsa_withdrawal") != 0:
            continue
        a, b = years[0], years[-1] + 1
        h0, h1 = round(rows[a - 1].hsa_balance), round(rows[b - 1].hsa_balance)
        if h0 > 1000 and h1 > 0:
            return (h1 / h0) ** (1 / (b - a))
    return None


def balance_bounds(comparison, rows_by_subject: dict) -> list[tuple[str, float]]:
    """The balance route: every bound a reader could form on tax bracket usage's dollar
    line from what the taxable and Roth accounts open a phase with, as (line, distance).
    The rule counts a year only when that money is at least the year's excess over the
    top it crosses, and the excess at least the line, so each counted year gives line <=
    its opening taxable and Roth money. A reader reads it only for a year that opens a
    phase (today from Savings held at the phase before's end, with the split from the
    taxable and Roth lines there, the tighter) or the plan's first (the client's own
    balances). Where the reader knows only that ``c`` of some years were counted, the
    bound is the ``c``-th largest they can read, which holds whichever years they were;
    the unions read are those of the step-3 check. Kept in memory: never written."""
    from analyst_agent.phases import rules
    from analyst_agent.weaknesses import interim as I

    phases = comparison.phases
    tagged = [t.phase_id for t in comparison.tags if t.weakness_id == "bracket_usage"]
    span = {p.phase_id: _span(p) for p in phases}
    line = I.T.bu_excess
    out: list[tuple[str, float]] = []
    for subject in SUBJECTS:
        rows = rows_by_subject[subject]
        counted = I._crossing_years(rows, I.T)
        if not counted:
            continue
        readable: dict[int, float] = {}
        for p in phases:
            i = p.first_plan_year
            if i == 0:
                readable[0] = I._opening_other(rows, 0)
                continue
            prev = rows[i - 1]
            # Today's form: Savings held less the next phase's pre-tax entering, which is
            # taxable, Roth and HSA together.
            today = float(round(_held(prev)) - round(prev.tax_deferred_balance))
            split = float(round(prev.taxable_balance) + round(prev.roth_balance))
            readable[i] = min(today, split) if rules.ACCOUNT_SPLIT_SHOWN else today
        c = len(counted)
        for union in [[p.phase_id for p in phases], tagged, *([p] for p in tagged)]:
            years = [i for p in union for i in span[p]]
            if not years or not set(counted) <= set(years):
                continue
            n = len(years)
            parts = [union, *([p] for p in union)] if len(union) > 1 else [union]
            for part in parts:
                p_years = [i for p in part for i in span[p]]
                c_part = c - (n - len(p_years))
                if c_part < 1:
                    continue
                best = _best([readable.get(i, float("inf")) for i in p_years], c_part)
                if best < float("inf"):
                    out.append(("bu_excess", best - line))
    return out


def two_year_bounds(comparison, rows_by_subject: dict) -> list[tuple[str, float]]:
    """The two-year route, as (line, distance): in a two-year phase tagged with income
    valley or tax bracket usage, a reader solves the first year's pre-tax outflow
    (withdrawals and conversions) from the pre-tax balance entering the phase and at its
    end (the next phase's pre-tax entering; with the split, the phase's own pre-tax line,
    so the last phase too), the phase's average outflow as shown, and a growth from
    `growth_today` or, with the split, `growth_hsa`; the second year is the rest. Each
    year the rule counted then gives an estimate of its line: its taxable income, off by
    the solve's error alone (the reader is assumed to know every other part of it), from
    the low step top for income valley, over the top it crossed for tax bracket usage.
    An estimate is not a bound, so the distance is how far it lies from the line on
    either side. Kept in memory: never written."""
    from analyst_agent.phases import rules
    from analyst_agent.weaknesses import interim as I

    phases = comparison.phases
    split = rules.ACCOUNT_SPLIT_SHOWN
    tagged = {(t.weakness_id, t.phase_id) for t in comparison.tags}
    out: list[tuple[str, float]] = []
    for subject in SUBJECTS:
        rows = rows_by_subject[subject]
        growths = [
            g
            for g in (growth_today(rows, phases), growth_hsa(rows, phases) if split else None)
            if g is not None and abs(g * g - g) > 1e-12
        ]
        if not growths:
            continue
        counted = {
            "income_valley": set(I._valley_years(rows, I.T) or ()),
            "bracket_usage": set(I._crossing_years(rows, I.T) or ()),
        }
        tops = [(s[0][0] if (s := I.step_tops(r, I.T)) else None) for r in rows]
        for k, phase in enumerate(phases):
            a = phase.first_plan_year
            if phase.years != 2 or a == 0 or (k == len(phases) - 1 and not split):
                continue

            def outflow(i: int, rows=rows) -> float:
                return rows[i].pretax_withdrawal + rows[i].roth_conversion

            p0 = round(rows[a - 1].tax_deferred_balance)
            p2 = round(rows[a + 1].tax_deferred_balance)
            total = 2 * _shown_average(rows, [a, a + 1], "pretax_withdrawal") + 2 * (
                _shown_average(rows, [a, a + 1], "roth_conversion")
            )
            for wid, line_name in (("income_valley", "iv_room"), ("bracket_usage", "bu_excess")):
                years = [i for i in (a, a + 1) if i in counted[wid]]
                if (wid, phase.phase_id) not in tagged or not years:
                    continue
                line = getattr(I.T, line_name)
                crossed = (
                    {i: _crossed_top(rows, i) for i in years} if wid == "bracket_usage" else {}
                )
                for g in growths:
                    first = (p0 * g * g - total * g - p2) / (g * g - g)
                    error = {a: first - outflow(a), a + 1: (total - first) - outflow(a + 1)}
                    for i in years:
                        income = rows[i].taxable_income + error[i]
                        if wid == "income_valley":
                            if tops[i] is None:
                                continue
                            estimate = tops[i] - income
                        else:
                            estimate = income - crossed[i]
                        out.append((line_name, abs(estimate - line)))
    return out


def reader_check(distances: list[tuple[str, float]]) -> bool:
    """Whether every bound stays at least the margin from its line."""
    from analyst_agent.weaknesses.interim import READER_MARGIN, T

    return all(d >= READER_MARGIN * getattr(T, line) for line, d in distances)


# One record ----------------------------------------------------------------------------


def _untagged_reason(refused: list[list]) -> str:
    reasons = {r for _, _, r in refused}
    return next(r for r in REASONS if r in reasons) if reasons else "not_placed"


def _breaks(tag, comparison) -> str | None:
    """The rule of the tag table ``tag`` breaks, read back from the comparison on its
    own and not from `phases.tags.judge`'s path; None where it keeps them all."""
    from analyst_agent.phases import tags

    if tag.weakness_id not in PLACED:
        return "not a placed rule"
    change = next(w for w in comparison.weaknesses if w.weakness_id == tag.weakness_id)
    way = tags.direction(change)
    if (way, tag.relation) not in (("improved", "addresses"), ("worsened", "adds_to")):
        return "relation"
    phase = next(p for p in comparison.phases if p.phase_id == tag.phase_id)
    if phase.years == 1:
        return "one-year phase"
    placement = next(p for p in comparison.placements if p.weakness_id == tag.weakness_id)
    roles = [p.role for p in placement.acts_in if p.phase_id == tag.phase_id]
    line = next(c for c in comparison.changes if c.phase_id == tag.phase_id).line(tag.line_id)
    sides = {s.side: s.moved for s in placement.sides}
    first_rmd = next((p.phase_id for p in placement.acts_in if p.role == "rmd_years"), None)
    link = next(
        (k for k in comparison.links if k.link_id == "pretax_balance" and k.phase_id == first_rmd),
        None,
    )
    for role in roles:
        row = tags.TABLE.get((tag.weakness_id, role))
        if row is None or tag.line_id not in row[0]:
            continue
        if line.moved != (row[1] if way == "improved" else row[2]):
            continue
        if role in tags.SIDES and sides.get(tags.SIDES[role][0]) != tags.SIDES[role][1]:
            continue
        if role in tags.NEEDS_LINK and (link is None or not link.passed):
            continue
        return None
    return "no role in the phase allows it" if roles else "not placed in the phase"


def _one(rid: str, keep_distances: bool = False) -> dict:
    from analyst_agent import Analyst
    from analyst_agent.contracts import TaxYear
    from analyst_agent.phases import rules, tags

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
    need = optimize["need"]["judged_at"] if optimize["need"] else sims["base"][0].need
    judged = tags.judge(
        comparison.weaknesses,
        comparison.placements,
        comparison.phases,
        comparison.changes,
        comparison.links,
    )
    assert judged.tags == comparison.tags, rid
    change_by = {c.phase_id: c for c in comparison.changes}
    moved = {w.weakness_id: tags.direction(w) for w in comparison.weaknesses}
    refused = [[r.weakness_id, r.phase_id, r.reason] for r in judged.refused]
    tagged_w = {t.weakness_id for t in comparison.tags}
    untagged = {
        wid: _untagged_reason([r for r in refused if r[0] == wid])
        for wid, way in moved.items()
        if way is not None and wid not in tagged_w
    }
    # Each tag against the rules of the tag table, read back from the comparison.
    broken = [
        [t.weakness_id, t.phase_id, why]
        for t in comparison.tags
        if (why := _breaks(t, comparison)) is not None
    ]
    placed = sorted(p.weakness_id for p in comparison.placements)
    rmd = next((p for p in comparison.placements if p.weakness_id == "rmd_pressure"), None)
    routes = {
        "table": reader_bounds(comparison, sims, rules.bracket_allowance(need)),
        "balance": balance_bounds(comparison, sims),
        "two_year": two_year_bounds(comparison, sims),
    }
    distances = [d for name in READER_ROUTES for d in routes[name]]
    row |= {
        "status": "answered",
        "phases": [[p.phase_id, p.years, change_by[p.phase_id].changed] for p in comparison.phases],
        "tags": [
            [t.weakness_id, t.phase_id, t.relation, t.line_id, t.status] for t in comparison.tags
        ],
        "moved": {w: way for w, way in moved.items() if way is not None},
        "present": sorted(w.weakness_id for w in comparison.weaknesses if w.status != "absent"),
        "untagged": untagged,
        "refused": refused,
        "placed": placed,
        "rmd_sides": None if rmd is None else {s.side: s.moved for s in rmd.sides},
        "links": [
            [k.phase_id, k.passed] for k in comparison.links if k.link_id == "pretax_balance"
        ],
        "first_rmd_link": None
        if rmd is None
        else next(
            (
                k.passed
                for k in comparison.links
                if k.link_id == "pretax_balance"
                and k.phase_id
                == next((p.phase_id for p in rmd.acts_in if p.role == "rmd_years"), None)
            ),
            None,
        ),
        "converts": any(c.line("roth_conversion").moved != "same" for c in comparison.changes),
        "broken": broken,
        "reader": {
            "bounds": len(distances) > 0,
            "pass": reader_check(distances),
            "routes": {
                name: {"bounds": len(routes[name]) > 0, "pass": reader_check(routes[name])}
                for name in READER_ROUTES
            },
        },
    }
    if keep_distances:
        row["_distances"] = distances
    return row


# Totals ------------------------------------------------------------------------------


def totals(rows: list[dict]) -> dict:
    answered = [r for r in rows if r["status"] == "answered"]
    tagged_phases = Counter()
    changed_phases = Counter()
    for r in answered:
        with_tag = {t[1] for t in r["tags"]}
        for phase_id, _, changed in r["phases"]:
            if changed:
                changed_phases[phase_id] += 1
                tagged_phases[phase_id] += phase_id in with_tag
    by_tag = Counter(f"{t[0]}@{t[1]}:{t[2]}" for r in answered for t in r["tags"])
    sides, side_pairs = Counter(), Counter()
    for r in answered:
        if r["moved"].get("rmd_pressure") and r["rmd_sides"]:
            first = r["rmd_sides"].get("first_years")
            later = r["rmd_sides"].get("rmd_years")
            side_pairs[f"{first} / {later}"] += 1
            sides[
                {
                    (True, True): "first years higher, RMD years lower",
                    (True, False): "first years higher, RMD years not lower",
                    (False, True): "RMD years lower only",
                    (False, False): "neither",
                }[(first == "higher", later == "lower")]
            ] += 1
    untagged = {
        w: dict(Counter(r["untagged"][w] for r in answered if w in r["untagged"]))
        for w in WEAKNESSES
    }
    no_weakness = [r for r in answered if not r["present"]]
    links = [k for r in answered for k in r["links"]]
    return {
        "records": len(rows),
        "status": dict(Counter(r["status"] for r in rows)),
        "tagged_phases": {k: tagged_phases[k] for k in KINDS},
        "changed_phases": {k: changed_phases[k] for k in KINDS},
        "tagged_phases_other": {
            k: tagged_phases[k] for k in tagged_phases if k not in KINDS and tagged_phases[k]
        },
        "tags": sum(len(r["tags"]) for r in answered),
        "plans_tagged": {
            "with": sum(1 for r in answered if r["tags"]),
            "without": sum(1 for r in answered if not r["tags"]),
        },
        "moved": {w: sum(1 for r in answered if w in r["moved"]) for w in WEAKNESSES},
        "tagged": {
            w: sum(1 for r in answered if any(t[0] == w for t in r["tags"])) for w in WEAKNESSES
        },
        "by_tag": dict(sorted(by_tag.items())),
        "relation": dict(Counter(t[2] for r in answered for t in r["tags"])),
        "lines": dict(Counter(f"{t[0]}:{t[3]}" for r in answered for t in r["tags"])),
        "one_year": sum(1 for r in answered for x in r["refused"] if x[2] == "one_year"),
        "untagged": untagged,
        "rmd_sides": dict(sides),
        "rmd_side_pairs": dict(sorted(side_pairs.items())),
        "pretax_balance": {
            "phases": len(links),
            "passed": sum(1 for _, ok in links if ok),
            "first_rmd_phase": dict(
                Counter(
                    {True: "passed", False: "failed", None: "not tested, RMDs not lower"}[
                        r["first_rmd_link"]
                    ]
                    for r in answered
                    if r["moved"].get("rmd_pressure")
                )
            ),
        },
        "no_weakness": {
            "plans": len(no_weakness),
            "converting": sum(1 for r in no_weakness if r["converts"]),
        },
        "placed_other": sorted({w for r in answered for w in r["placed"] if w not in PLACED}),
        "broken": [[r["record_id"], *b] for r in answered for b in r["broken"]],
        "reader": {
            "plans": sum(1 for r in answered if r["reader"]["bounds"]),
            "pass": all(r["reader"]["pass"] for r in answered),
            "routes": {
                name: {
                    "plans": sum(1 for r in answered if r["reader"]["routes"][name]["bounds"]),
                    "pass": all(r["reader"]["routes"][name]["pass"] for r in answered),
                }
                for name in READER_ROUTES
            },
        },
    }


def problems(rows: list[dict]) -> list[str]:
    """A tag that breaks a rule of the tag table, a weakness placed that should not be,
    or a reader's bound inside the margin."""
    t = totals(rows)
    found = [f"tag breaks the tag table: {b}" for b in t["broken"]]
    if t["placed_other"]:
        found.append(f"placed outside the three rules: {t['placed_other']}")
    if not t["reader"]["pass"]:
        found.append("the reader check fails: a bound comes within the margin")
    return found


# Markdown -----------------------------------------------------------------------------


def _by_kind(d: dict) -> str:
    return " | ".join(str(d.get(k, 0)) for k in KINDS)


def _markdown(rows: list[dict], planning_date: str, versions: dict | None = None) -> str:
    t = totals(rows)
    lines = [
        "# Weakness tags by cashflow phase (build step 3)",
        "",
        f"Owl plans pinned to {planning_date}; market set `{MARKET_SET}`; the interim weakness "
        "library; the scripted policy, so no model was called; written by "
        "`benchmark/mvp1/tag_table.py` (see its docstring).",
        "",
    ]
    if versions:
        lines += [
            _versions_line(versions).strip()
            + f" Weakness library `{versions['weaknesses']}`, weakness contract "
            f"`{versions['weakness_contract']}`, comparison rules "
            f"`{versions['comparison_rules']}`.",
            "",
        ]
    lines += [
        f"{t['records']} records; answered {t['status'].get('answered', 0)}. A weakness is "
        "named in a phase only when it moved, the library places it there, and the decision "
        "it responds to moved the matching way there above its floor; never in a one-year "
        "phase. The design's counts were measured with the outline's floors, a looser "
        "pretax_balance link and a first-years tag any higher decision earned, so each may "
        "differ.",
        "",
        "## Tagged phases",
        "",
        "| | " + " | ".join(SHORT[k] for k in KINDS) + " |",
        "| --- |" + " ---: |" * len(KINDS),
        f"| Changed | {_by_kind(t['changed_phases'])} |",
        f"| Tagged | {_by_kind(t['tagged_phases'])} |",
        f"| Design: changed | {_by_kind(DESIGN['changed_phases'])} |",
        f"| Design: tagged | {_by_kind(DESIGN['tagged_phases'])} |",
        "",
        f"Tagged phases: {sum(t['tagged_phases'].values())} of "
        f"{sum(t['changed_phases'].values())} changed (design: "
        f"{sum(DESIGN['tagged_phases'].values())} of {sum(DESIGN['changed_phases'].values())})."
        f" Plans with a tag: {t['plans_tagged']['with']}, without: "
        f"{t['plans_tagged']['without']} (design: {DESIGN['plans_tagged']['with']} and "
        f"{DESIGN['plans_tagged']['without']}).",
        "",
        "## By weakness",
        "",
        "| Weakness | Moved | Tagged | Design: moved | Design: tagged |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for w in WEAKNESSES:
        lines.append(
            f"| {NAMES[w]} | {t['moved'][w]} | {t['tagged'][w]} | "
            f"{DESIGN['moved'].get(w, '')} | {DESIGN['tagged'].get(w, '')} |"
        )
    lines += [
        "",
        f"{t['tags']} tags: "
        + ", ".join(f"{k} {v}" for k, v in sorted(t["relation"].items()))
        + f" (design: {sum(DESIGN['relation'].values())}: addresses "
        f"{DESIGN['relation']['addresses']}, adds_to {DESIGN['relation']['adds_to']}). "
        f"Would-be tags on a one-year phase: {t['one_year']} (design: {DESIGN['one_year']}).",
        "",
        "| Tag | Count |",
        "| --- | ---: |",
        *(f"| `{k}` | {v} |" for k, v in t["by_tag"].items()),
        "",
        "Decision lines named: "
        + ", ".join(f"`{k}` {v}" for k, v in sorted(t["lines"].items()))
        + ".",
        "",
        "## Moved and not tagged",
        "",
        "| Weakness | Reason | Plans |",
        "| --- | --- | ---: |",
    ]
    for w in WEAKNESSES:
        for reason in REASONS:
            n = t["untagged"][w].get(reason)
            if n:
                lines.append(f"| {NAMES[w]} | {REASON_NAMES[reason]} | {n} |")
    rs = t["rmd_sides"]
    pb = t["pretax_balance"]
    lines += [
        "",
        "## RMD tax pressure",
        "",
        "Which side of the measure moved, where it moved: "
        + ", ".join(f"{k} {v}" for k, v in sorted(rs.items()))
        + " (design: "
        + ", ".join(f"{k} {v}" for k, v in DESIGN["rmd_sides"].items())
        + "). The first-years side and the RMD-years side, each against the base plan: "
        + ", ".join(f"{k} {v}" for k, v in t["rmd_side_pairs"].items())
        + ". The `pretax_balance` link on the phase holding the first RMD year, where the "
        "weakness moved: "
        + ", ".join(f"{k} {v}" for k, v in sorted(pb["first_rmd_phase"].items()))
        + f". Over every phase with lower RMDs it was tested {pb['phases']} times and passed "
        f"{pb['passed']}.",
        "",
        "## No weakness",
        "",
        f"{t['no_weakness']['plans']} plans have no weakness on either plan, and "
        f"{t['no_weakness']['converting']} of them convert above the floor in some phase "
        f"(design: {DESIGN['no_weakness']['plans']} and "
        f"{DESIGN['no_weakness']['converting']}).",
        "",
        "## What a reader could work out",
        "",
        f"{'Passed' if t['reader']['pass'] else 'FAILED'}: the closest one-sided bound a "
        "reader could form on a counting rule's dollar line, from the phase table's figures, "
        "the weakness counts and the tags, stays outside the protected margin from that line "
        f"on every plan. Plans with a bound to check: {t['reader']['plans']}.",
        "",
        "| Route | Plans with a bound or estimate | Stays outside the margin |",
        "| --- | --- | --- |",
        *(
            f"| {ROUTE_NAMES[name]} | {t['reader']['routes'][name]['plans']} | "
            f"{'pass' if t['reader']['routes'][name]['pass'] else 'FAIL'} |"
            for name in READER_ROUTES
        ),
        "",
        "## Tags by plan",
        "",
        "| Record | Tags | Moved, no tag |",
        "| --- | --- | --- |",
    ]
    for r in rows:
        if r["status"] != "answered":
            lines.append(f"| {r['record_id']} | {r['status']} | |")
            continue
        tag_text = ", ".join(f"{w}@{SHORT[p]}:{rel}:{line}" for w, p, rel, line, _ in r["tags"])
        untag = ", ".join(f"{w} ({reason})" for w, reason in sorted(r["untagged"].items()))
        lines.append(f"| {r['record_id']} | {tag_text} | {untag} |")
    return "\n".join(lines) + "\n"


def table_versions() -> dict:
    """The engines' versions, the weakness library and contract, and the comparison rules
    the run's manifest names."""
    from analyst_agent import Analyst
    from analyst_agent.weaknesses import WEAKNESS_CONTRACT_VERSION

    manifest = Analyst(_deps()).manifest
    return {
        **engine_versions(),
        "weaknesses": manifest.weaknesses,
        "weakness_contract": WEAKNESS_CONTRACT_VERSION,
        "comparison_rules": manifest.comparison_rules,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--draws", type=int, default=14)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument(
        "--markdown-only",
        action="store_true",
        help="rewrite tag_table.md from tag_table.json without running",
    )
    args = parser.parse_args(argv)
    if args.markdown_only:
        saved = json.loads((HERE / "tag_table.json").read_text())
        (HERE / "tag_table.md").write_text(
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
    (HERE / "tag_table.json").write_text(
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
    (HERE / "tag_table.md").write_text(text)
    print(text.split("\n## Tags by plan")[0])
    found = problems(rows)
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
