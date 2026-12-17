"""The interim weakness rules (MVP1 step 4): library ``interim``, version ``interim-0.4``.

Six rules that read what an engine reports about a plan, for the prototype on Owl until
the supplied library arrives. ``ANALYST_AGENT_WEAKNESSES=interim`` selects them; the
default stays ``stub``.

Each rule reads three things and nothing else:

- the plan's years on its mean path (`SimulateResult.yearly`, one `contracts.TaxYear` row
  a year), as TaxYear objects or as dicts with TaxYear's field names. They are empty when
  the simulator does not compute them, as on the stub engine;
- the simulation's metrics;
- the plan facts (`plan_facts`): the savings at the start, and the birth years, claim
  ages and benefits. Of the rules, only ``ss_bridge`` reads them: the savings at the
  start for its value, and the birth years, claim ages and benefits to choose the options
  in its text. `plan_facts` is the only code here that knows Owl's keys.

The rows are on one path, so a rule judges each plan on that path.

What each rule measures. Every value is better lower, and every rule measures the base
and the optimized plan the same way:

- ``income_valley`` (years): the valley years before Social Security and RMDs. A valley
  year is lived on taxable or Roth savings, its taxable income is well under the low step
  top (`step_tops`), and its tax on one more dollar (`next_rate`) is well under the tax
  on the last dollar of the first RMD years (`last_rate`).
- ``bracket_usage`` (years): the years whose pre-tax draws beyond the RMD push taxable
  income well over a step top, where that draw is what crosses the top, the year's
  opening taxable and Roth money could have covered the excess, and the later years
  leave room under the same top to take it.
- ``shortfall_risk`` (percent): one minus the probability of success.
- ``rmd_pressure`` (points): how far the tax on the last dollar of the first RMD years
  is above the tax on one more dollar in the plan's first years; 0 when it is not above,
  and 0 with no RMD year.
- ``early_access`` (years): the years with an early-withdrawal penalty, or unfunded while
  everyone living is 59 or younger.
- ``ss_bridge`` (percent): the spending savings carry before Social Security is paid in
  full, as a share of the savings at the start; a year with part of the household's
  benefit counts in part. No strategy changes it.

``present`` is each rule's verdict, judged on the figure before it is rounded to the
value; ``ss_bridge``'s also needs shortfall risk on the plan. The lines a verdict is
judged against are protected assumptions: they live in `Thresholds` and never appear in
a measure, a label or a message. Any change to a line, a definition, a None rule or the
rounding gives the library a new version.

A rule returns None when the weakness cannot apply to the plan, and only on conditions
no strategy changes: no rows, no pre-tax money at the start, a benefit or an RMD in the
plan's first year, the ages in the first year, the plan facts, the savings at the start,
Social Security never paid or paid in full from the first year, a missing metric. So the
base and the optimized plan are None together. Rows that break TaxYear's contract raise
`RowsError`: an engine bug, not a plan finding.

Since interim-0.3 each measure carries its text (`interim_text`, MVP1 step 5): what its
value means, in words with no figure (`MEANINGS`). The bridge's also says why its share
is the same on both plans, why its verdict can turn, and three options an advisor may
explore (an income annuity, an earlier claim, more years of work). None of the options is
measured: the engines model neither annuities nor wages, and no strategy moves a claim.
The texts change no value and no verdict.

Since interim-0.4 the library places three of its weaknesses among the cashflow phases
(`place`): income valley and tax bracket usage in each phase holding a year the rule
counted on either plan; RMD tax pressure in the phase holding the plan's first year, the
phases before the first RMD year and the phase holding it, with how each of its two
sides moved and a sentence saying so (`SIDES_TEXT`). The years a rule counts stay in the
library: the rules keep them in private helpers (`_valley`, `_crossings`) that the
``detail`` diagnostics never see. Placement changes no value and no verdict.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

from ..contracts import (
    DroppedOption,
    MeasureSide,
    Phase,
    PhaseChange,
    PhasePlace,
    WeaknessMeasure,
    WeaknessOption,
    WeaknessPlacement,
    WeaknessText,
)
from ..contracts.phases import Moved
from .base import PlanSubject, WeaknessLibrary, check_part, check_text

INTERIM_LIBRARY_VERSION = "interim-0.4"
# The plan schema whose body `plan_facts` reads: an Owl case (engines/owl/case.py), its
# savings lists in the adapter's order and unit.
OWL_SCHEMA = "owl-case-1"
OWL_BALANCE_KEYS = (
    "taxable_savings_balances",
    "tax_deferred_savings_balances",
    "tax_free_savings_balances",
    "hsa_savings_balances",
)
OWL_BALANCE_UNIT = 1_000.0  # the case states balances in $k

LABELS = {
    "income_valley": "Income valley",
    "bracket_usage": "Tax bracket usage",
    "shortfall_risk": "Shortfall risk",
    "rmd_pressure": "RMD tax pressure",
    "early_access": "Early retirement income gap",
    "ss_bridge": "Bridge to Social Security",
}
UNITS = {
    "income_valley": "years",
    "bracket_usage": "years",
    "shortfall_risk": "percent",
    "rmd_pressure": "points",
    "early_access": "years",
    "ss_bridge": "percent",
}
# Each value is rounded to what its display shows (formatting.show), so two values that
# show the same are equal. A verdict is judged before the rounding.
DIGITS = {
    "income_valley": 0,
    "bracket_usage": 0,
    "shortfall_risk": 3,  # success is a count of paths over 1,000
    "rmd_pressure": 3,  # a tenth of a point
    "early_access": 0,
    "ss_bridge": 3,  # a tenth of a point
}
# What each value means, in words with no figure: the whole of `WeaknessText.meaning`.
# The bridge's holds its value's display at ``{value}``. No rule reads these.
MEANINGS = {
    "income_valley": (
        "It counts low-tax years left open for Roth conversions: years before Social Security "
        "or RMDs begin that are lived on taxable or Roth savings, with taxable income well "
        "under the top of a low bracket, and one more dollar of conversion taxed well below "
        "the last dollar in the first RMD years."
    ),
    "bracket_usage": (
        "It counts the years in which pre-tax withdrawals beyond the RMD push taxable income "
        "well over the top of a bracket where the rate steps up, although taxable or Roth "
        "money could have covered the excess and later years had room under that top."
    ),
    "shortfall_risk": (
        "It is the share of market paths on which the plan cannot fund its planned spending: "
        "one minus the probability of success."
    ),
    "rmd_pressure": (
        "It is how many percentage points the tax on the last dollar of income in the first "
        "RMD years is above the tax on one more dollar of Roth conversion in the plan's first "
        "years, federal and state together."
    ),
    "early_access": (
        "It counts the years with an early-withdrawal penalty, or with spending left "
        "unfunded while everyone in the household is too young to draw retirement accounts "
        "without a penalty."
    ),
    "ss_bridge": (
        "Until Social Security is paid in full, savings carry living costs equal to {value} "
        "of the savings at the start, before tax; a year with part of the benefit counts in "
        "part. Drawing that much before Social Security is paid in full leaves less savings "
        "for later years, and it counts as a weakness only while the plan also has shortfall "
        "risk."
    ),
}
# The bridge only: why its share cannot differ between plans, why its verdict can turn,
# and the phrases a wording must keep near its label or figure (one of each group).
BRIDGE_SAME = (
    "Both plans spend the same and claim Social Security at the same ages, so the share is "
    "the same on both plans."
)
BRIDGE_TURNED = "It is {status} only because shortfall risk is {status}."
BRIDGE_REQUIRES = (
    ("savings",),
    ("before tax", "before taxes", "before-tax", "before any tax", "pre-tax", "pre tax", "pretax"),
)
# The options an advisor may explore beside the bridge, in this order. None is measured:
# the engines model neither annuities nor wages, and no strategy moves a claim.
ANNUITY = "an income annuity, which turns part of savings into income for life"
EARLIER = (
    "an earlier Social Security claim, which shortens the bridge but pays a smaller benefit "
    "for life"
)
# Added on the optimized plan when it converts before Social Security is paid in full:
# the bridge years are the low-income years in which the optimizer converts.
EARLIER_CONVERSIONS = (
    ", and leaves fewer low-income years for the Roth conversions the optimized plan makes "
    "before Social Security is paid in full"
)
MORE_WORK = "more years of work, full or part time, so that earnings carry part of the bridge"
EARLIEST_CLAIM_AGE = 62.0


@dataclass(frozen=True)
class Thresholds:
    """The lines the rules judge against. Protected: none leaves the library."""

    # income_valley (the benchmark's claims.md, IV; the light checker's income_valley)
    iv_room: float = 40_000.0  # taxable income this far or more under the low step top
    iv_points: float = 10  # the first RMD years' rate this many points above the year's
    iv_years: float = 3  # valley years for present
    # bracket_usage (claims.md, BU)
    bu_excess: float = 5_000.0  # taxable income this far or more over a step top
    bu_years: float = 2  # crossing years for present
    # shortfall_risk: fitted to this engine on loop-v0 (claims.md's line is 0.75)
    sr_success: float = 0.48  # present below this probability of success
    # rmd_pressure (claims.md, RM)
    rm_points: float = 10  # the first RMD years' rate this many points above today's
    # early_access (claims.md, EA)
    ea_years: float = 1  # gap years for present
    ea_last_age: int = 59  # the last whole age that can fall before 59 1/2
    # ss_bridge: present also needs shortfall risk, judged against sr_success
    br_share: float = 0.20  # the bridge's share of the savings at the start, for present
    # shared
    step_points: float = 8  # a step top: a bracket top where the rate rises this much
    rmd_rows: int = 3  # the first RMD years read
    today_rows: int = 3  # the plan's first years read as today


T = Thresholds()
# The reader check (benchmark/mvp1/tag_table.py): no one-sided bound a reader could form on
# a dollar line from the figures a reply shows may come closer to it than this share of
# the line. Set in build step 3 just inside the closest bound on the benchmark, so that a
# change letting a reader come closer fails the check. Protected, like the lines.
READER_MARGIN = 0.2

CENT = 0.005  # amounts are to the cent: more than half a cent counts as nonzero
EPS = 1e-9  # float slack on every comparison with a line
BENEFIT_TOL = 1.00  # a year's Social Security within $1 of the plan's highest is the full benefit
POINT_TOL = 0.005  # rate differences are judged to the whole point: 9.5 reaches 10
# The next-dollar rate at a bracket top is read back to the last dollar when taxable
# income is at most AT_TOP_ABOVE over the top or less than AT_TOP_BELOW under it. One
# more dollar of conversion adds at most about $1.97 of taxable income (the Social
# Security phase-in adds $0.85, the senior deduction's phase-out $0.06 a person), so a
# row further under the top cannot straddle it.
AT_TOP_ABOVE = 1.00
AT_TOP_BELOW = 2.00

Row = Any  # a TaxYear, or a dict with TaxYear's field names
Measure = dict[str, Any]  # WeaknessMeasure's fields


class RowsError(ValueError):
    """The rows break TaxYear's contract: an engine bug, not a plan finding."""


def _g(row: Row, name: str) -> Any:
    return row[name] if isinstance(row, Mapping) else getattr(row, name)


def _f(row: Row, name: str) -> float:
    return float(_g(row, name))


_NUMERIC = (
    "need",
    "spending",
    "social_security",
    "other_income",
    "rmd",
    "pretax_withdrawal",
    "roth_conversion",
    "taxable_withdrawal",
    "roth_withdrawal",
    "taxable_deposit",
    "taxable_income",
    "penalty",
    "medicare_premiums",
    "irmaa_surcharge",
    "effective_marginal_rate",
    "state_marginal_rate",
    "taxable_balance",
    "tax_deferred_balance",
    "roth_balance",
)


# Fields a rule reads that are not numbers: checked only for being there.
_OTHER = ("funded", "irmaa_tier")


def _field(row: Row, i: int, name: str) -> Any:
    """Row ``i``'s field ``name``; `RowsError` when the row has no such field."""
    try:
        return _g(row, name)
    except (KeyError, AttributeError):
        raise RowsError(f"row {i} has no {name}") from None


def check_rows(rows: Sequence[Row]) -> list[Row]:
    """The rows as a list, checked. Raises `RowsError` when a row is out of order, a
    field a rule reads is missing or not finite, a bracket schedule is malformed, or the
    number of people changes."""
    rows = list(rows)
    people = None
    for i, row in enumerate(rows):
        plan_year = _field(row, i, "plan_year")
        if plan_year != i:
            raise RowsError(f"row {i} has plan_year {plan_year}")
        if i and _field(row, i, "year") != _g(rows[i - 1], "year") + 1:
            raise RowsError(f"row {i} is not the year after row {i - 1}")
        for name in _NUMERIC:
            value = _field(row, i, name)
            if value is None or not math.isfinite(float(value)):
                raise RowsError(f"row {i} {name} is {value!r}")
        for name in _OTHER:
            _field(row, i, name)
        rates, tops = _field(row, i, "bracket_rates"), _field(row, i, "bracket_tops")
        if len(rates) < 2 or len(rates) != len(tops) or tops[-1] is not None:
            raise RowsError(f"row {i} has a malformed bracket schedule")
        inner = tops[:-1]
        if any(t is None for t in inner) or any(b <= a for a, b in pairwise(inner)):
            raise RowsError(f"row {i} has bracket tops that do not rise")
        n = len(_field(row, i, "ages"))
        if people is not None and n != people:
            raise RowsError(f"row {i} has {n} people, row 0 has {people}")
        people = n
    return rows


# the plan facts ------------------------------------------------------------------


@dataclass(frozen=True)
class Facts:
    """What the rows cannot say, read from the plan document. No strategy changes them.

    ``ss_bridge`` reads ``start_savings`` for its value: the rows hold only end-of-year
    balances. It also reads the birth years, claim ages and benefits to choose its
    options (`earlier_claim`); no rule's value or verdict reads them. The benchmark's
    diagnostic of its BR label does too (`benchmark.mvp1.weakness_table.claim_timing`)."""

    birth_years: tuple[int, ...]
    claim_ages: tuple[float, ...]  # Social Security claim age per person, in years
    pia_monthly: tuple[float, ...]  # benefit at full retirement age per person; 0: none
    start_savings: float | None  # savings on 1 January of the first year, dollars


def start_savings(case: Mapping) -> float | None:
    """An Owl case's savings at the start, in dollars: the sum of the four balance lists
    of ``savings_assets`` (`OWL_BALANCE_KEYS`, $k a person), a missing list counting as
    none, as the adapter reads them. None when ``savings_assets`` is not a mapping, a
    list is not a list, or a balance is a bool, not a number or not finite."""
    assets = case.get("savings_assets")
    if not isinstance(assets, Mapping):
        return None
    total = 0.0
    for key in OWL_BALANCE_KEYS:
        values = assets.get(key)
        if values is None:
            continue
        if not isinstance(values, list | tuple):
            return None
        for value in values:
            if isinstance(value, bool) or not isinstance(value, int | float):
                return None
            if not math.isfinite(value):
                return None
            total += float(value)
    return total * OWL_BALANCE_UNIT


def plan_facts(schema_version: str, body: Any) -> Facts | None:
    """The facts of an Owl case (schema ``owl-case-1``): the birth year from
    ``basic_info.date_of_birth``, the claim age and monthly benefit from
    ``fixed_income.social_security_ages`` and ``social_security_pia_amounts``, per person,
    and the savings at the start (`start_savings`). None for any other schema, and when
    a claim key is missing, a value is malformed or not finite, or the lists are empty or
    differ in length. Malformed savings leave ``start_savings`` None, not the facts."""
    if schema_version != OWL_SCHEMA or not isinstance(body, Mapping):
        return None
    case = body.get("case")
    if not isinstance(case, Mapping):
        return None
    try:
        births = tuple(int(str(d)[:4]) for d in case["basic_info"]["date_of_birth"])
        fixed = case["fixed_income"]
        ages = tuple(float(a) for a in fixed["social_security_ages"])
        pias = tuple(float(p) for p in fixed["social_security_pia_amounts"])
    except (KeyError, TypeError, ValueError):
        return None
    if not births or not len(births) == len(ages) == len(pias):
        return None
    if not all(math.isfinite(x) for x in (*ages, *pias)):
        return None
    return Facts(
        birth_years=births,
        claim_ages=ages,
        pia_monthly=pias,
        start_savings=start_savings(case),
    )


# what the rules read from a row ------------------------------------------------------


def next_rate(row: Row) -> float:
    """Federal plus state tax on one more dollar of Roth conversion in the year, per
    dollar: what converting more would cost. TaxYear's ``effective_marginal_rate`` plus
    its ``state_marginal_rate``, as they are."""
    return _f(row, "effective_marginal_rate") + _f(row, "state_marginal_rate")


def last_rate(row: Row) -> float:
    """Federal plus state tax on the year's last dollar of ordinary income, per dollar:
    what one dollar less of it would save.

    It is `next_rate` except at a bracket top. Taxable income at a top is in the next
    bracket (TaxYear's convention, to the cent), so a year that fills a bracket shows the
    next bracket's rate on its next dollar although none of its income pays it. At a top
    the federal part is read back to the bracket below, with ``e`` the row's
    ``effective_marginal_rate``, ``lo`` and ``hi`` the rates under and over the top, and
    ``d`` the top less taxable income:

    - at the top or at most $1 over it (``-1 <= d <= 0``): the next dollar adds ``e / hi``
      taxable dollars, all at ``hi``, so the last dollar's rate is ``e / hi * lo``;
    - less than $2 under it (``0 < d < 2``): if ``e > d * lo``, the next dollar straddled
      the top: it added ``m = d + (e - d * lo) / hi`` taxable dollars, and the last
      dollar's rate is ``m * lo``. Otherwise the row did not reach the top and ``e``
      stands;
    - anywhere else ``e`` stands.

    The lowest top that matches is used. The state part is always the row's own.
    """
    e = _f(row, "effective_marginal_rate")
    state = _f(row, "state_marginal_rate")
    ti = _f(row, "taxable_income")
    rates, tops = _g(row, "bracket_rates"), _g(row, "bracket_tops")
    for k, top in enumerate(tops[:-1]):
        lo, hi = float(rates[k]), float(rates[k + 1])
        d = float(top) - ti
        if -AT_TOP_ABOVE <= d <= 0:
            return e / hi * lo + state
        if 0 < d < AT_TOP_BELOW:
            if e > d * lo + EPS:
                m = d + (e - d * lo) / hi
                return m * lo + state
            return e + state
    return e + state


def step_tops(row: Row, t: Thresholds = T) -> list[tuple[float, int]]:
    """``(top, k)`` for each bracket top of the row's schedule where the rate rises
    ``t.step_points`` or more, lowest first. Under the 2025 law, the 12% and the 24% tops;
    under the law before 2018, the 15% top. The first is the low step top."""
    rates, tops = _g(row, "bracket_rates"), _g(row, "bracket_tops")
    out = []
    for k in range(len(rates) - 1):
        if round((float(rates[k + 1]) - float(rates[k])) * 100, 6) >= t.step_points - EPS:
            out.append((float(tops[k]), k))
    return out


def _top_for_rate(row: Row, rate: float) -> float | None:
    """The top of the row's bracket taxed at ``rate``; None if it has none or it is the
    open top bracket."""
    for r, top in zip(_g(row, "bracket_rates"), _g(row, "bracket_tops"), strict=True):
        if abs(float(r) - rate) < EPS:
            return None if top is None else float(top)
    return None


def reaches_points(diff: float, points: float) -> bool:
    """Whether a rate difference reaches ``points``, judged to the whole point: 0.095
    reaches 10 points and 0.0949 does not."""
    return round(diff, 6) >= points / 100 - POINT_TOL - EPS


def _mean(values) -> float:
    values = list(values)
    return sum(values) / len(values)


def _has_rmd(row: Row) -> bool:
    return _f(row, "rmd") > CENT


def _has_benefit(row: Row) -> bool:
    return _f(row, "social_security") > CENT


def pretax_at_start(rows: Sequence[Row]) -> bool:
    """Whether the plan starts with pre-tax money: what is left of it at the end of the
    first year plus what left it that year. The start balance is a plan fact, so both
    plans agree."""
    r = rows[0]
    left = _f(r, "tax_deferred_balance") + _f(r, "pretax_withdrawal") + _f(r, "roth_conversion")
    return left > CENT


def rmd_rows(rows: Sequence[Row], t: Thresholds = T) -> list[Row]:
    """The first ``t.rmd_rows`` rows with an RMD, anywhere in the plan."""
    return [r for r in rows if _has_rmd(r)][: t.rmd_rows]


def _living(row: Row) -> list[int]:
    return [a for a in _g(row, "ages") if a is not None]


def _success(metrics: Mapping[str, float] | None) -> float | None:
    """The probability of success; None when it is missing. Raises ValueError when it
    is not finite or not between 0 and 1."""
    success = metrics.get("probability_of_success") if metrics else None
    if success is None:
        return None
    success = float(success)
    if not math.isfinite(success) or not 0.0 <= success <= 1.0:
        raise ValueError(f"probability_of_success is {success!r}")
    return success


def below_success_line(success: float, t: Thresholds = T) -> bool:
    """Shortfall risk's test: the probability of success, to 6 digits, under
    ``t.sr_success``."""
    return round(success, 6) < t.sr_success - EPS


def spending_gap(row: Row) -> float:
    """What savings carry in the year, before tax: the need plus the base Medicare
    premium (the premiums less any IRMAA surcharge), less Social Security and other
    income, at least 0. The engine's need leaves the base premium out; the surcharge
    depends on the strategy."""
    spend = _f(row, "need") + _f(row, "medicare_premiums") - _f(row, "irmaa_surcharge")
    return max(0.0, spend - _f(row, "social_security") - _f(row, "other_income"))


def bridge_window(rows: Sequence[Row]) -> tuple[float, int, int, list[float]] | None:
    """``(full, first, end, weights)``: the household's full yearly benefit (the highest
    Social Security in the rows), the first plan year with a benefit, the first at the
    full benefit (within `BENEFIT_TOL`; a year with no benefit is never at it), and the
    weight of each year before ``end``: the share of the full benefit not yet paid. None
    with no benefit in any year, or the full benefit in the first."""
    paid = [_f(r, "social_security") for r in rows]
    full = max(paid, default=0.0)
    if full <= CENT:
        return None
    end = next(i for i, x in enumerate(paid) if x > CENT and x >= full - BENEFIT_TOL)
    if end == 0:
        return None
    first = next(i for i, x in enumerate(paid) if x > CENT)
    weights = [max(0.0, 1.0 - x / full) for x in paid[:end]]
    return full, first, end, weights


def _measure(weakness_id: str, present: bool, value: float) -> Measure:
    return {
        "weakness_id": weakness_id,
        "label": LABELS[weakness_id],
        "rule_version": INTERIM_LIBRARY_VERSION,
        "present": bool(present),
        "value": round(float(value), DIGITS[weakness_id]) + 0.0,
        "unit": UNITS[weakness_id],
        "better": "lower",
    }


# the rules -------------------------------------------------------------------------
#
# Each is ``rule(rows, metrics, facts, t=T, detail=None)`` and returns WeaknessMeasure's
# fields, or None when the weakness cannot apply. ``detail``, when a dict is passed, is
# filled with diagnostics for the benchmark tables; they never go into a measure.


def income_valley(
    rows: Sequence[Row],
    metrics: Mapping[str, float] | None,
    facts: Facts | None,
    t: Thresholds = T,
    detail: dict | None = None,
) -> Measure | None:
    """The valley years: years before the first Social Security benefit or RMD, lived on
    taxable or Roth savings, with taxable income ``t.iv_room`` or more under the low step
    top, whose `next_rate` is ``t.iv_points`` or more under the mean `last_rate` of the
    first RMD years. With no RMD year the value is 0. Present at ``t.iv_years``.

    None: no rows, no pre-tax money at the start, or a benefit or an RMD in the first
    year."""
    found = _valley(rows, t)
    if found is None:
        return None
    counted, diagnostics = found
    if detail is not None:
        detail.update(diagnostics)
    valley = len(counted)
    return _measure("income_valley", valley >= t.iv_years - EPS, valley)


def _valley(rows: Sequence[Row], t: Thresholds) -> tuple[list[int], dict] | None:
    """`income_valley`'s reading of the rows: the plan years it counts, and its
    diagnostics. The years stay in the library (see `place`)."""
    if not rows:
        return None
    rows = check_rows(rows)
    if not pretax_at_start(rows):
        return None
    end = next((i for i, r in enumerate(rows) if _has_benefit(r) or _has_rmd(r)), len(rows))
    if end == 0:
        return None
    later = rmd_rows(rows, t)
    rmd_rate = _mean(map(last_rate, later)) if later else None
    low, counted, gaps = 0, [], []
    for i, r in enumerate(rows[:end]):
        tops = step_tops(r, t)
        if not tops or _f(r, "taxable_income") > tops[0][0] - t.iv_room + EPS:
            continue
        if _f(r, "taxable_withdrawal") + _f(r, "roth_withdrawal") <= CENT:
            continue
        low += 1
        if rmd_rate is None:
            continue
        gap = round(rmd_rate - next_rate(r), 6)
        gaps.append(gap)
        if reaches_points(gap, t.iv_points):
            counted.append(i)
    diagnostics = dict(
        window=end, low_years=low, rmd_rate=rmd_rate, rmd_years=len(later), gaps=gaps
    )
    return counted, diagnostics


def _valley_years(rows: Sequence[Row], t: Thresholds = T) -> list[int] | None:
    found = _valley(rows, t)
    return None if found is None else found[0]


def _opening_other(rows: Sequence[Row], i: int) -> float:
    """Taxable plus Roth money at the start of year ``i``: the year before's closing
    balances; for the first year, its closing balances plus what it drew from them, less
    what it put in (the taxable deposit and the Roth conversion)."""
    if i > 0:
        p = rows[i - 1]
        return _f(p, "taxable_balance") + _f(p, "roth_balance")
    r = rows[0]
    return (
        _f(r, "taxable_balance")
        + _f(r, "taxable_withdrawal")
        - _f(r, "taxable_deposit")
        + _f(r, "roth_balance")
        + _f(r, "roth_withdrawal")
        - _f(r, "roth_conversion")
    )


def bracket_usage(
    rows: Sequence[Row],
    metrics: Mapping[str, float] | None,
    facts: Facts | None,
    t: Thresholds = T,
    detail: dict | None = None,
) -> Measure | None:
    """The crossing years: years whose pre-tax draw beyond the RMD pushes taxable income
    ``t.bu_excess`` or more over a step top, where without that draw income would be
    under the top, and the year's opening taxable and Roth money could have covered the
    excess. A crossing counts when the later years leave room under the same top (the
    top of the bracket taxed at the same rate) of at least the smaller of the excess and
    the draw: the rows cannot rerun the plan, so that room stands in for "spreading the
    draw would gain". Present at ``t.bu_years``.

    None: no rows, or no pre-tax money at the start."""
    found = _crossings(rows, t)
    if found is None:
        return None
    counted, crossed = found
    if detail is not None:
        detail.update(crossing_checks=crossed)
    years = len(counted)
    return _measure("bracket_usage", years >= t.bu_years - EPS, years)


def _crossings(rows: Sequence[Row], t: Thresholds) -> tuple[list[int], int] | None:
    """`bracket_usage`'s reading of the rows: the plan years it counts, and how many
    crossings it checked. The years stay in the library (see `place`)."""
    if not rows:
        return None
    rows = check_rows(rows)
    if not pretax_at_start(rows):
        return None
    counted, crossed = [], 0
    for i, r in enumerate(rows):
        beyond = _f(r, "pretax_withdrawal") - _f(r, "rmd")
        if beyond <= CENT:
            continue
        ti = _f(r, "taxable_income")
        other = _opening_other(rows, i)
        for top, k in step_tops(r, t):
            excess = ti - top
            if excess < t.bu_excess - EPS or ti - beyond >= top or other < excess:
                continue
            crossed += 1
            rate = float(_g(r, "bracket_rates")[k])
            room = 0.0
            for q in rows[i + 1 :]:
                q_top = _top_for_rate(q, rate)
                if q_top is not None:
                    room += max(0.0, q_top - _f(q, "taxable_income"))
            if room + EPS >= min(excess, beyond):
                counted.append(i)
                break
    return counted, crossed


def _crossing_years(rows: Sequence[Row], t: Thresholds = T) -> list[int] | None:
    found = _crossings(rows, t)
    return None if found is None else found[0]


def shortfall_risk(
    rows: Sequence[Row],
    metrics: Mapping[str, float] | None,
    facts: Facts | None,
    t: Thresholds = T,
    detail: dict | None = None,
) -> Measure | None:
    """One minus the probability of success on the run's market set. Present when the
    probability of success is under ``t.sr_success``, a line fitted to this engine and
    market set.

    None when the metric is missing. A success that is not finite or not between 0 and
    1 raises ValueError."""
    success = _success(metrics)
    if success is None:
        return None
    if detail is not None:
        detail.update(success=success)
    return _measure("shortfall_risk", below_success_line(success, t), 1.0 - success)


def rmd_pressure(
    rows: Sequence[Row],
    metrics: Mapping[str, float] | None,
    facts: Facts | None,
    t: Thresholds = T,
    detail: dict | None = None,
) -> Measure | None:
    """How many points the mean `last_rate` of the first RMD years is above the mean
    `next_rate` of the plan's first ``t.today_rows`` years: what a dollar converted now
    would save later, less what it costs now. 0 when it is not above, and 0 with no RMD
    year. Present at ``t.rm_points``, judged to the whole point (`reaches_points`) on the
    rise before it is rounded, as `income_valley` judges each year's gap.

    None: no rows, or no pre-tax money at the start."""
    if not rows:
        return None
    rows = check_rows(rows)
    if not pretax_at_start(rows):
        return None
    later = rmd_rows(rows, t)
    if not later:
        if detail is not None:
            detail.update(rmd_years=0, today=None, jump=None, in_24=False, irmaa=False)
        return _measure("rmd_pressure", False, 0.0)
    today, later_rate = _pressure_sides(rows, later, t)
    jump = round(later_rate - today, 6)
    if detail is not None:
        # The benchmark's two other triggers, as diagnostics only, on the first RMD years
        # read above: one whose taxable income is above the top of the bracket over the
        # low step top (so in the 24% bracket or higher under the 2025 law), and an
        # IRMAA tier two years after one of them.
        in_24 = False
        for r in later:
            tops = step_tops(r, t)
            above = _g(r, "bracket_tops")[tops[0][1] + 1] if tops else None
            if above is not None and _f(r, "taxable_income") > float(above) + EPS:
                in_24 = True
        by_year = {_g(r, "plan_year"): r for r in rows}
        irmaa = any(
            int(_g(by_year[_g(r, "plan_year") + 2], "irmaa_tier")) > 0
            for r in later
            if _g(r, "plan_year") + 2 in by_year
        )
        detail.update(rmd_years=len(later), today=today, jump=jump, in_24=in_24, irmaa=irmaa)
    return _measure("rmd_pressure", reaches_points(jump, t.rm_points), max(0.0, jump))


def _pressure_sides(
    rows: Sequence[Row], later: Sequence[Row], t: Thresholds
) -> tuple[float, float | None]:
    """`rmd_pressure`'s two sides: the mean `next_rate` of the plan's first
    ``t.today_rows`` years, and the mean `last_rate` of its first RMD years ``later``
    (None with none)."""
    today = _mean(next_rate(r) for r in rows[: t.today_rows])
    return today, (_mean(map(last_rate, later)) if later else None)


def early_access(
    rows: Sequence[Row],
    metrics: Mapping[str, float] | None,
    facts: Facts | None,
    t: Thresholds = T,
    detail: dict | None = None,
) -> Measure | None:
    """The gap years: years with an early-withdrawal penalty, or not funded while
    everyone living is ``t.ea_last_age`` or younger. Present at ``t.ea_years``.

    None: no rows, or nobody living in the first year is ``t.ea_last_age`` or younger."""
    if not rows:
        return None
    rows = check_rows(rows)
    if not any(a <= t.ea_last_age for a in _living(rows[0])):
        return None
    gap = 0
    for r in rows:
        ages = _living(r)
        penalty = _f(r, "penalty") > CENT
        unfunded = not _g(r, "funded") and bool(ages) and max(ages) <= t.ea_last_age
        gap += penalty or unfunded
    if detail is not None:
        detail.update(gap_years=gap)
    return _measure("early_access", gap >= t.ea_years - EPS, gap)


def ss_bridge(
    rows: Sequence[Row],
    metrics: Mapping[str, float] | None,
    facts: Facts | None,
    t: Thresholds = T,
    detail: dict | None = None,
) -> Measure | None:
    """The bridge's draw on savings: the spending savings carry before Social Security
    is paid in full (`spending_gap`), as a share of the savings at the start. Each year
    before the first year at the household's full benefit counts by the share of that
    benefit not yet paid (`bridge_window`): a year with no benefit counts in full, a
    year with half of it counts half. Present when the share is ``t.br_share`` or more
    and the plan has shortfall risk (`below_success_line`): the rows cannot rerun the
    plan with a shorter bridge, so the plan's own risk stands in for "the drawdown
    raises the shortfall risk".

    None: no rows, no savings at the start, no probability of success, no Social
    Security in any year, or the full benefit in the first year. A success that is not
    finite or not between 0 and 1 raises ValueError."""
    if not rows:
        return None
    rows = check_rows(rows)
    savings = None if facts is None else facts.start_savings
    if savings is None or not math.isfinite(savings) or savings <= CENT:
        return None
    success = _success(metrics)
    if success is None:
        return None
    found = bridge_window(rows)
    if found is None:
        return None
    _, first, end, weights = found
    drawn = sum(spending_gap(r) * w for r, w in zip(rows[:end], weights, strict=True))
    share = drawn / savings
    present = share >= t.br_share - EPS and below_success_line(success, t)
    if detail is not None:
        detail.update(
            years=sum(weights),
            first=first,
            end=end,
            drawn=drawn,
            savings=savings,
            success=success,
        )
    return _measure("ss_bridge", present, share)


Rule = Callable[..., Measure | None]
RULES: dict[str, Rule] = {
    "income_valley": income_valley,
    "bracket_usage": bracket_usage,
    "shortfall_risk": shortfall_risk,
    "rmd_pressure": rmd_pressure,
    "early_access": early_access,
    "ss_bridge": ss_bridge,
}


# the texts ----------------------------------------------------------------------------


def full_retirement_age(birth_year: int) -> float:
    """Social Security's full retirement age by birth year, in years (the law's table):
    65 up to 1937, two months more a year to 1942, 66 to 1954, two months more a year
    to 1959, and 67 from 1960."""
    if birth_year <= 1937:
        return 65.0
    if birth_year <= 1942:
        return 65.0 + (birth_year - 1937) * 2 / 12
    if birth_year <= 1954:
        return 66.0
    if birth_year <= 1959:
        return 66.0 + (birth_year - 1954) * 2 / 12
    return 67.0


def earlier_claim(facts: Facts, first_year: int) -> tuple[bool, str]:
    """Whether an earlier claim is an option for the plan, and why not when it is not.

    The claimants are the people with a benefit; a claim is still to come when the birth
    year plus the claim age is the plan's first year or later. The option is kept when
    a claim still to come is at or after its claimant's full retirement age. Otherwise
    it is left out: every claim already made; every claim still to come at the earliest
    age (62 and a month or earlier); every claim still to come already before full
    retirement age."""
    people = zip(facts.birth_years, facts.claim_ages, facts.pia_monthly, strict=True)
    claimants = [(born, age) for born, age, pia in people if pia > 0]
    to_come = [(born, age) for born, age in claimants if born + age >= first_year]
    if not to_come:
        return False, "every claim already made"
    if any(age >= full_retirement_age(born) - EPS for born, age in to_come):
        return True, ""
    if all(age <= EARLIEST_CLAIM_AGE + 1 / 12 + EPS for _, age in to_come):
        return False, "every claim still to come is at the earliest age"
    return False, "every claim still to come is already before full retirement age"


def converts_before_full_benefit(rows: Sequence[Row], end: int) -> bool:
    """Whether a Roth conversion is made in a year before ``end``, the first year at the
    full benefit (`bridge_window`)."""
    return any(_f(r, "roth_conversion") > CENT for r in rows[:end])


def interim_text(
    weakness_id: str,
    subject: str,
    facts: Facts | None,
    rows: Sequence[Row],
    bridge_end: int | None,
) -> WeaknessText:
    """The words on a measure of ``weakness_id`` for one plan (``subject``, base or
    optimized): its meaning, and for ``ss_bridge`` also `BRIDGE_SAME`, `BRIDGE_TURNED`,
    `BRIDGE_REQUIRES` and its options. The earlier claim is left out (`earlier_claim`),
    with its reason, where no claim still to come is at or after full retirement age; on
    the optimized plan it adds `EARLIER_CONVERSIONS` when the plan converts before
    ``bridge_end``. Only the bridge reads ``facts`` and ``rows``, and only for its
    options."""
    meaning = MEANINGS[weakness_id]
    if weakness_id != "ss_bridge":
        return check_text(WeaknessText(meaning=meaning), weakness_id)
    options = [WeaknessOption(option_id="annuity", text=ANNUITY)]
    dropped = []
    if facts is None:
        keep, why = False, "no plan facts"
    else:
        keep, why = earlier_claim(facts, int(_g(rows[0], "year")))
    if keep:
        text = EARLIER
        if subject == "optimized" and converts_before_full_benefit(rows, bridge_end or 0):
            text += EARLIER_CONVERSIONS
        options.append(WeaknessOption(option_id="earlier_claim", text=text))
    else:
        dropped.append(DroppedOption(option_id="earlier_claim", reason=why))
    options.append(WeaknessOption(option_id="more_work", text=MORE_WORK))
    return check_text(
        WeaknessText(
            meaning=meaning,
            same=BRIDGE_SAME,
            turned=BRIDGE_TURNED,
            requires=BRIDGE_REQUIRES,
            options=tuple(options),
            dropped_options=tuple(dropped),
        ),
        weakness_id,
    )


def inputs(subject: PlanSubject) -> tuple[tuple, Mapping[str, float], Facts | None]:
    """What the rules read of a subject: the rows, the metrics and the plan facts."""
    simulation = subject.simulation
    facts = plan_facts(subject.plan.schema_version, subject.plan.body)
    return tuple(simulation.yearly or ()), simulation.metrics, facts


@dataclass(frozen=True)
class InterimRule:
    """One interim rule behind the `WeaknessRule` contract."""

    weakness_id: str
    label: str

    def evaluate(self, subject: PlanSubject) -> WeaknessMeasure | None:
        rows, metrics, facts = inputs(subject)
        detail: dict = {}
        found = RULES[self.weakness_id](rows, metrics, facts, T, detail)
        if found is None:
            return None
        text = interim_text(self.weakness_id, subject.subject, facts, rows, detail.get("end"))
        return WeaknessMeasure(**found, text=text)


# placement among the cashflow phases -----------------------------------------------------

# A side of RMD tax pressure has moved when the two plans' means differ by more than half
# of the tenth of a point the measure is shown to.
SIDE_TOL = 0.0005
SIDE_WORDS: dict[Moved, str] = {"higher": "higher", "lower": "lower", "same": "about the same"}
SIDES_TEXT = (
    "Against the base plan, the optimized plan's tax on one more dollar in the plan's first "
    "years is {first}, and its tax on the last dollar of the first RMD years is {later}."
)
SIDES_ONE_PLAN = (
    "Against the base plan, the optimized plan's tax on one more dollar in the plan's first "
    "years is {first}, and only the {plan} plan has RMD years."
)
ROLES = ("counted", "first_years", "before_rmd", "rmd_years")


def _side(base: float, optimized: float) -> Moved:
    difference = round(optimized - base, 9)
    if difference > SIDE_TOL:
        return "higher"
    if difference < -SIDE_TOL:
        return "lower"
    return "same"


def _phase_of(phases: Sequence[Phase], plan_year: int) -> str:
    for phase in phases:
        if phase.first_plan_year <= plan_year < phase.first_plan_year + phase.years:
            return phase.phase_id
    raise ValueError(f"plan year {plan_year} is in no phase")


def _acts(phases: Sequence[Phase], places) -> tuple[PhasePlace, ...]:
    """Each (phase id, role) once, in phase order and then `ROLES` order."""
    order = {phase.phase_id: k for k, phase in enumerate(phases)}
    ordered = sorted(set(places), key=lambda p: (order[p[0]], ROLES.index(p[1])))
    return tuple(PhasePlace(phase_id=phase_id, role=role) for phase_id, role in ordered)


def _counted_placement(
    weakness_id: str, counted: Callable, rows_b, rows_o, phases: Sequence[Phase]
) -> WeaknessPlacement | None:
    years_b, years_o = counted(rows_b, T), counted(rows_o, T)
    if years_b is None or years_o is None:
        return None
    places = [(_phase_of(phases, i), "counted") for i in {*years_b, *years_o}]
    return WeaknessPlacement(weakness_id=weakness_id, acts_in=_acts(phases, places))


def _pressure_placement(rows_b, rows_o, phases: Sequence[Phase]) -> WeaknessPlacement | None:
    if not rows_b or not rows_o:
        return None
    rows_b, rows_o = check_rows(rows_b), check_rows(rows_o)
    if not pretax_at_start(rows_b) or not pretax_at_start(rows_o):
        return None
    places = [(_phase_of(phases, 0), "first_years")]
    firsts = [
        i
        for rows in (rows_b, rows_o)
        if (i := next((k for k, r in enumerate(rows) if _has_rmd(r)), None)) is not None
    ]
    if firsts:
        places += [(_phase_of(phases, i), "rmd_years") for i in firsts]
        places += [
            (p.phase_id, "before_rmd") for p in phases if p.first_plan_year + p.years <= min(firsts)
        ]
    today_b, later_b = _pressure_sides(rows_b, rmd_rows(rows_b, T), T)
    today_o, later_o = _pressure_sides(rows_o, rmd_rows(rows_o, T), T)
    first = _side(today_b, today_o)
    sides = [MeasureSide(side="first_years", moved=first)]
    if later_b is not None and later_o is not None:
        later = _side(later_b, later_o)
        sides.append(MeasureSide(side="rmd_years", moved=later))
        text = SIDES_TEXT.format(first=SIDE_WORDS[first], later=SIDE_WORDS[later])
    elif later_b is not None or later_o is not None:
        plan = "base" if later_b is not None else "optimized"
        text = SIDES_ONE_PLAN.format(first=SIDE_WORDS[first], plan=plan)
    else:  # no RMD year on either plan: the measure is nothing on both
        sides, text = [], None
    return WeaknessPlacement(
        weakness_id="rmd_pressure",
        acts_in=_acts(phases, places),
        sides=tuple(sides),
        sides_text=None if text is None else check_part(text, "rmd_pressure"),
    )


def place(
    base: PlanSubject,
    optimized: PlanSubject,
    phases: Sequence[Phase],
    changes: Sequence[PhaseChange],
) -> tuple[WeaknessPlacement, ...]:
    """Where income valley, tax bracket usage and RMD tax pressure act among ``phases``,
    the cashflow phases of the two plans; none where a rule is None on the plans. The
    other three rules are never placed: shortfall risk is the result, the bridge is the
    same on both plans, and no engine reports the early years' penalties yet."""
    if not phases:
        return ()
    rows_b = tuple(base.simulation.yearly or ())
    rows_o = tuple(optimized.simulation.yearly or ())
    found = [
        _counted_placement("income_valley", _valley_years, rows_b, rows_o, phases),
        _counted_placement("bracket_usage", _crossing_years, rows_b, rows_o, phases),
        _pressure_placement(rows_b, rows_o, phases),
    ]
    return tuple(p for p in found if p is not None)


def interim_weaknesses(settings: object | None = None) -> WeaknessLibrary:
    """The six interim rules, in a fixed order, and their placement among the phases."""
    return WeaknessLibrary(
        version=INTERIM_LIBRARY_VERSION,
        rules=tuple(InterimRule(wid, LABELS[wid]) for wid in RULES),
        placer=place,
    )
