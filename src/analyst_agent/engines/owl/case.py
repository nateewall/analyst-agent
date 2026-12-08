"""An Owl case as the scaffold's plan body: validated strictly, built into an Owl plan.

The plan body for Owl (``PlanDocument.schema_version == "owl-case-1"``) is:

    {
      "case": { ... },        # an Owl case in Owl's own TOML/dict schema
      "timeseries": {         # optional: other income and one-off items by person and year
        "<name>": {"years": [2026, 2027], "other inc": [12000, 12000], ...}
      },
      "source": { ... }       # optional: where the plan came from, which Owl does not read
    }

``source`` records where the plan came from, such as the benchmark record it was
converted from (benchmark/mvp1/convert.py). The adapter reads one key of it: when
``as_of_year`` is given, the plan's money is as of that year, and the plan is refused
unless Owl's plans start in that year (the planning date's), since its ages and
balances would otherwise be a year or more out.

The prototype covers people in retirement only. A case with wages, months worked or a
contribution to any account in a plan year is out of scope (`OutOfScope`), and the run
is handed to the advisor. Pay for work, including part-time, consulting and
self-employment, belongs in ``anticipated wages``, so it is refused; the adapter cannot
tell work income that someone enters as ``other inc``.

Where a retiree's income goes: pensions and Social Security in the case's
``fixed_income``; rent and trust distributions in ``net inv`` (Owl counts it toward the
net investment income tax); other income not from work, such as royalties, in
``other inc``. The five years before the plan are history Owl reads (past wages and
months worked for the Social Security earnings test, Roth contributions for the
five-year rule), so they may hold wages and contributions.

Owl itself does not validate a case: a misspelled key silently falls back to a default
and a missing birth date becomes 1965-01-15. So this module checks every key against
Owl's schema and refuses anything it does not know.

It also refuses what the plan may not set, because the harness sets it from the
scenario library (the firm's assumptions, never the caller's):

- market returns and inflation, and how they are drawn (``rates_selection`` except the
  heirs, liquidation and dividend rates);
- tax-law timing (``obbba_expiration_year``), Social Security cuts, and excess
  medical inflation;
- Roth conversion pins (``Roth conv`` and ``Roth conv fixed``): those are strategy.

And it refuses the solver options whose mixed-integer solves take tens of seconds to
minutes, which every simulated path would repeat.

A couple's case that leaves ``savings_assets.spousal_surplus_deposit_fraction`` unset,
with savings held by one spouse only, has it set to that spouse (0 or 1), so each
surplus is deposited with the spouse who holds the money. Owl's own default, 0.5, would
put half of it with the other spouse, which the replay refuses. A value the case sets is
kept.

The balances are as of ``basic_info.start_date`` (month and day; Owl ignores the year).
Missing or null, Owl uses the day of the run and back-projects the balances from it to
1 January over the part of the year already gone, so the same plan gives different
figures from day to day; blank, Owl refuses the date. The adapter sets 1 January for
all three, and refuses "today" and any date that is not a valid month and day in every
year (so 29 February is refused).
"""

import copy
import io
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any

from ...contracts import PlanDocument
from ..base import CannotRepresent, OutOfScope
from . import clock
from .replay.params import HOLDER_TOL

OWL_SCHEMA = "owl-case-1"
UNITS = {"1": 1.0, "k": 1_000.0, "M": 1_000_000.0}

# Keys in rates_selection a plan may set. Everything else there is the firm's.
_PLAN_RATE_KEYS = {
    "heirs_rate_on_tax_deferred_estate",
    "liquidation_tax_rate",
    "liquidation_capgains_rate",
    "dividend_rate",
}
_FIRM_KEYS = {
    "fixed_income": {"social_security_trim_pct", "social_security_trim_year"},
    "optimization_parameters": {"medical_inflation_excess"},
}
# Options that start a search or a mixed-integer solve, with the values that do not
# (Owl's defaults). Any other value is refused.
_SLOW_OPTIONS = {
    "withSSAges": (
        ("fixed", "none", ()),
        "claiming-age optimization runs one solve per claiming month",
    ),
    "withdrawalOrder": (("optimal",), "taxable-first ordering is a mixed-integer solve of 20-50 s"),
    "mipStrategy": (("branch-and-bound",), "local search runs extra mixed-integer solves"),
    "breakpointMethod": (("loop",), "a mixed-integer breakpoint method"),
    "localSearchTime": ((), "local search"),
    "localSearchStepTime": ((), "local search"),
    "localSearchRadius": ((), "local search"),
    "localSearchStepNodes": ((), "local search"),
}
# Per-family modes Owl can set to "optimize": a mixed-integer solve every simulated
# path would repeat (withLTCG="optimize" takes about 23 s a solve). "loop", a number
# for withSSTaxability, and "none" for withMedicare stay allowed.
_MIXED_INTEGER_MODES = (
    "withSSTaxability", "withLTCG", "withNIIT", "withSeniorBonus", "withMedicare", "withACA",
)  # fmt: skip
DEFAULT_START_DATE = "01-01"
# Owl's balance keys (config/constants.py ACCOUNT_KEY_MAP). Owl reads them in thousands
# of dollars whatever solver_options.units says (Plan.setAccountBalances).
_BALANCE_KEYS = (
    "taxable_savings_balances", "tax_deferred_savings_balances",
    "tax_free_savings_balances", "hsa_savings_balances",
)  # fmt: skip
_BALANCE_UNIT = 1_000.0
# Every solve() option Owl 2026.11.19 knows (plan.py, Plan.solve knownOptions).
_KNOWN_SOLVER_OPTIONS = {
    "absTol", "bequest", "epsilon", "gap", "maxIter", "maxRothConversion",
    "minTaxableBalance", "netSpending", "noLateSurplus", "noRothConversions", "oppCostX",
    "previousMAGIs", "relTol", "residualTol", "solver", "spendingSlack", "timePreference",
    "startRothConversions", "stopRothConversions", "swapRothConverters", "maxTime",
    "mipMaxNodes", "includeMedicarePartD", "medicarePartDBasePremium", "numThreads",
    "units", "verbose", "withACA", "withLTCG", "withNIIT", "withSeniorBonus", "withMedicare",
    "withSSTaxability", "withSSAges", "withDuals", "withdrawalOrder", "mipStrategy",
    "breakpointMethod", "localSearchTime", "localSearchStepTime", "localSearchRadius",
    "localSearchStepNodes", "partialBequestWeight", "mipScaleOrder",
}  # fmt: skip
# Columns only someone still working has. Above zero in any plan year, the case is out
# of the prototype's scope.
_WORKING_COLUMNS = {
    "anticipated wages", "months worked", "taxable ctrb", "401k ctrb", "employer ctrb",
    "Roth 401k ctrb", "IRA ctrb", "Roth IRA ctrb", "HSA ctrb",
}  # fmt: skip
# Owl's tables start five years before the plan: history it reads, not plan years.
LEAD_IN_YEARS = 5
_TIMESERIES_COLUMNS = {
    "anticipated wages", "months worked", "other inc", "net inv", "taxable ctrb",
    "401k ctrb", "employer ctrb", "Roth 401k ctrb", "IRA ctrb", "Roth IRA ctrb",
    "HSA ctrb", "QCD", "big-ticket items",
}  # fmt: skip


class _Discard(io.TextIOBase):
    """Owl logs every solve. The scaffold keeps its own log, so Owl's is dropped."""

    def write(self, text: str) -> int:
        return len(text)


def _section_keys() -> dict[str, set[str]]:
    """The keys Owl's schema knows, by section, aliases included."""
    from owlplanner.config import schema

    def keys(model) -> set[str]:
        return {f.alias or name for name, f in model.model_fields.items()} | set(model.model_fields)

    return {
        "basic_info": keys(schema.BasicInfo),
        "savings_assets": keys(schema.SavingsAssets),
        "household_financial_profile": keys(schema.HouseholdFinancialProfile),
        "fixed_income": keys(schema.FixedIncome),
        "rates_selection": keys(schema.RatesSelection),
        "asset_allocation": keys(schema.AssetAllocation),
        "optimization_parameters": keys(schema.OptimizationParameters),
        "results": keys(schema.Results),
        "aca_settings": keys(schema.ACASettings),
    }


def _refuse(detail: str) -> CannotRepresent:
    return CannotRepresent(f"the Owl case is not usable: {detail}")


@dataclass(frozen=True)
class OwlCase:
    """A validated Owl case. Building it into a plan never reads a file."""

    plan_id: str
    case: Mapping[str, Any]
    timeseries: Mapping[str, Mapping[str, list]]
    names: tuple[str, ...]
    objective: str
    options: Mapping[str, Any]
    unit: float

    @classmethod
    def from_document(cls, plan: PlanDocument) -> "OwlCase":
        if plan.schema_version != OWL_SCHEMA:
            raise CannotRepresent(
                f"the Owl engine reads plans in schema {OWL_SCHEMA!r}, not {plan.schema_version!r}"
            )
        body = plan.body
        unknown = set(body) - {"case", "timeseries", "source"}
        if unknown or "case" not in body:
            raise _refuse(
                "the body holds 'case' and optionally 'timeseries' and 'source', not "
                f"{sorted(unknown)}"
            )
        case = copy.deepcopy(dict(body["case"]))
        _check_sections(case)
        basic = case["basic_info"]
        names = tuple(basic.get("names") or ())
        if not 1 <= len(names) <= 2:
            raise _refuse("basic_info.names must name one or two people")
        for key in ("date_of_birth", "life_expectancy"):
            values = basic.get(key)
            if not isinstance(values, list) or len(values) != len(names):
                raise _refuse(f"basic_info.{key} must have one entry per person")
        if any(not float(x).is_integer() for x in basic["life_expectancy"]):
            raise _refuse("basic_info.life_expectancy must be whole years")
        basic["start_date"] = _start_date(basic.get("start_date"))
        objective = case["optimization_parameters"].get("objective")
        if objective not in ("maxSpending", "maxBequest"):
            raise _refuse("optimization_parameters.objective must be maxSpending or maxBequest")
        options = dict(case.get("solver_options") or {})
        unit = UNITS.get(str(options.get("units", "k")))
        if unit is None:
            raise _refuse(f"solver_options.units must be one of {sorted(UNITS)}")
        if objective == "maxBequest" and "netSpending" not in options:
            raise _refuse("a maxBequest case needs solver_options.netSpending, the spending need")
        if options.get("solver", "HiGHS") not in ("HiGHS", "default"):
            raise _refuse("the prototype solves with HiGHS only")
        if len(names) == 2:
            _surplus_to_the_holder(case["savings_assets"])
        timeseries = body.get("timeseries") or {}
        # Owl plans start in the year it reads as today (the pinned planning date, see
        # clock) and run to each person's birth year plus life expectancy.
        first_year = clock.today().year
        try:
            last_years = {
                name: int(str(born)[:4]) + int(expectancy)
                for name, born, expectancy in zip(
                    names, basic["date_of_birth"], basic["life_expectancy"], strict=True
                )
            }
        except ValueError:
            raise _refuse("basic_info.date_of_birth must be YYYY-MM-DD dates") from None
        _check_timeseries(timeseries, names, first_year, last_years)
        _check_source(body.get("source"), first_year)
        return cls(plan.plan_id, case, timeseries, names, objective, options, unit)

    def build(self, assumptions: Mapping[str, float]):
        """An Owl plan for this case under these assumption values. Rates are the
        assumed means; the simulator replaces them with each path's draws."""
        from owlplanner.config import config_to_plan

        a = assumptions
        case = copy.deepcopy(dict(self.case))
        rates = dict(case.get("rates_selection") or {})
        rates.update(
            method="user",
            values=[
                100 * a[name]
                for name in ("return_sp500", "return_bonds_baa", "return_tnotes", "inflation")
            ],
            obbba_expiration_year=int(a["obbba_expiration_year"]),
        )
        case["rates_selection"] = rates
        fixed = dict(case["fixed_income"])
        cut = int(round(100 * a["ss_benefit_cut"]))
        fixed["social_security_trim_pct"] = cut
        fixed["social_security_trim_year"] = int(a["ss_cut_year"]) if cut else None
        case["fixed_income"] = fixed
        optimization = dict(case["optimization_parameters"])
        optimization["medical_inflation_excess"] = 100 * a["medical_inflation_excess"]
        case["optimization_parameters"] = optimization
        basic = dict(case["basic_info"])
        basic["start_date"] = _start_date(basic.get("start_date"))
        shift = int(round(a["life_expectancy_shift"]))
        basic["life_expectancy"] = [int(x) + shift for x in basic["life_expectancy"]]
        case["basic_info"] = basic
        case["household_financial_profile"] = {"HFP_file_name": "None"}
        try:
            plan = config_to_plan(case, "", verbose=False, logstreams=[_Discard()], loadHFP=False)
        except (KeyError, ValueError, TypeError) as error:
            raise _refuse(f"Owl could not build it: {error}") from None
        if self.timeseries:
            _apply_timeseries(plan, self.timeseries)
        return plan


def _surplus_to_the_holder(savings: dict) -> None:
    """Set a couple's surplus split (Owl's ``spousal_surplus_deposit_fraction``, the share
    of each surplus deposited with the second spouse) to the spouse who holds the savings,
    0 or 1, when the case leaves it unset and exactly one spouse holds more than
    `HOLDER_TOL` dollars, the replay's test (`replay.gate`). Otherwise it is left as it
    is: a value set is kept, and a split the replay does not cover is refused there."""
    if savings.get("spousal_surplus_deposit_fraction") is not None:
        return
    held = []
    for i in range(2):
        total = 0.0
        for key in _BALANCE_KEYS:
            values = savings.get(key)
            if values is None:
                continue
            if not isinstance(values, list | tuple):
                return  # not one balance per spouse; Owl refuses it
            if i < len(values):
                value = values[i]
                if isinstance(value, bool) or not isinstance(value, int | float):
                    return  # not a balance Owl can read; Owl refuses it
                total += float(value) * _BALANCE_UNIT
        held.append(total > HOLDER_TOL)
    if sum(held) == 1:
        savings["spousal_surplus_deposit_fraction"] = float(held.index(True))


def _check_source(source: object, first_year: int) -> None:
    if source is None:
        return
    if not isinstance(source, Mapping):
        raise _refuse("the body's 'source' must be a mapping")
    as_of = source.get("as_of_year")
    if as_of is None:
        return
    if isinstance(as_of, bool) or not isinstance(as_of, int):
        raise _refuse(f"source.as_of_year must be a year, not {as_of!r}")
    if as_of != first_year:
        raise _refuse(
            f"the plan's money is as of {as_of}, but Owl plans start in the planning year, "
            f"{first_year}: age the household and restate the balances, or set the planning "
            f"date in {as_of}"
        )


def _check_sections(case: dict) -> None:
    known = _section_keys()
    allowed_top = {"case_name", "description", "solver_options", *known}
    unknown = set(case) - allowed_top
    if unknown:
        raise _refuse(f"unknown top-level keys {sorted(unknown)}")
    for section in (
        "basic_info",
        "savings_assets",
        "fixed_income",
        "asset_allocation",
        "optimization_parameters",
    ):
        if not isinstance(case.get(section), dict):
            raise _refuse(f"the [{section}] section is required")
    for section, keys in known.items():
        values = case.get(section)
        if values is None:
            continue
        if not isinstance(values, dict):
            raise _refuse(f"[{section}] must be a table")
        unknown = set(values) - keys
        if unknown:
            raise _refuse(f"unknown keys in [{section}]: {sorted(unknown)}")
        firm = (set(values) & _FIRM_KEYS.get(section, set())) | (
            set(values) - _PLAN_RATE_KEYS if section == "rates_selection" else set()
        )
        if firm:
            raise _refuse(
                f"[{section}] sets {sorted(firm)}, which the scenario library sets, not the plan"
            )
    hfp = (case.get("household_financial_profile") or {}).get("HFP_file_name", "None")
    if str(hfp) not in ("None", "", "none"):
        raise _refuse("wages and contributions go in the body's 'timeseries', not an HFP file")
    options = case.get("solver_options") or {}
    unknown = set(options) - _KNOWN_SOLVER_OPTIONS
    if unknown:
        raise _refuse(f"unknown solver options {sorted(unknown)} (Owl would ignore them)")
    for option, (allowed, why) in _SLOW_OPTIONS.items():
        value = _mode(option, options.get(option))
        if isinstance(value, list):
            value = tuple(value)
        if value is not None and value not in allowed:
            raise _refuse(
                f"solver option {option}={options[option]!r} is not supported in the "
                f"prototype: {why}"
            )
    # Options that change what Owl maximizes, so the figure reported (first-year
    # spending, or the bequest) would no longer be what was optimized. Owl's defaults
    # are small tie-breaks and stay allowed.
    if _number(options, "spendingSlack", 0.0) != 0:
        raise _refuse(
            "solver option spendingSlack is not supported in the prototype: with slack, "
            "first-year spending is no longer a fixed share of the spending Owl maximizes"
        )
    gap = _number(options, "gap", 1e-4)
    if _number(options, "partialBequestWeight", 0.0) > max(0.01, 2 * gap):
        raise _refuse(
            "solver option partialBequestWeight above Owl's default is not supported in the "
            "prototype: Owl would trade the objective for the bequest at the first death"
        )
    if _number(options, "epsilon", 0.0) > 5e-7:
        raise _refuse(
            "solver option epsilon above Owl's default is not supported in the prototype: "
            "the penalty would distort the conversions it is meant to tie-break"
        )
    for option in _MIXED_INTEGER_MODES:
        if _mode(option, options.get(option)) == "optimize":
            raise _refuse(
                f"solver option {option}='optimize' is not supported in the prototype: a "
                "mixed-integer solve that every simulated path would repeat"
            )


def _number(options: Mapping, option: str, default: float) -> float:
    """A numeric solver option, refused (not crashed on) when it is not a number."""
    value = options.get(option)
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise _refuse(f"solver option {option}={value!r} must be a number")
    return float(value)


def _mode(option: str, value: object) -> object:
    """A mode option as Owl reads it: Owl ignores case and spaces in withdrawalOrder and
    the per-family modes, and refuses values it does not know."""
    from owlplanner.utils import normalize_mode_option

    try:
        return normalize_mode_option(option, value)
    except ValueError as error:
        raise _refuse(f"solver option {option}={value!r}: {error}") from None


def _start_date(value: object) -> str:
    """The date the balances are known, as Owl reads it. Missing, null or blank is
    1 January. "today" is refused, and so is a date that is not a valid month and day in
    every year: either would make the figures depend on when the plan is run."""
    if value is None or not str(value).strip():
        return DEFAULT_START_DATE
    text = str(value).strip()
    if text.lower() == "today":
        raise _refuse(
            "basic_info.start_date must be the date the balances are known (MM-DD), "
            "not 'today': the figures would change with the day of the run"
        )
    parts = text.replace("/", "-").split("-")
    try:
        if len(parts) not in (2, 3):
            raise ValueError(text)
        date(2001, int(parts[-2]), int(parts[-1]))  # 2001: not a leap year
    except ValueError:
        raise _refuse(
            f"basic_info.start_date {text!r} must be a month and day (MM-DD or YYYY-MM-DD) "
            "that every year has"
        ) from None
    return text


def _check_timeseries(
    timeseries: Mapping, names: tuple[str, ...], first_year: int, last_years: Mapping[str, int]
) -> None:
    for name, columns in timeseries.items():
        if name not in names:
            raise _refuse(f"timeseries names {name!r}, who is not in basic_info.names")
        years = columns.get("years")
        if not isinstance(years, list) or not years:
            raise _refuse(f"timeseries for {name!r} needs a 'years' list")
        try:
            years = [int(year) for year in years]
        except (TypeError, ValueError):
            raise _refuse(f"timeseries years for {name!r} must be whole years") from None
        start, end = first_year - LEAD_IN_YEARS, last_years[name]
        outside = [year for year in years if not start <= year <= end]
        if outside:
            raise _refuse(
                f"timeseries year {outside[0]} is outside {name!r}'s years ({start} to {end})"
            )
        for column, values in columns.items():
            if column == "years":
                continue
            if column not in _TIMESERIES_COLUMNS:
                raise _refuse(f"timeseries column {column!r} is not one the prototype accepts")
            if len(values) != len(years):
                raise _refuse(
                    f"timeseries {name!r}.{column!r} has {len(values)} values "
                    f"for {len(years)} years"
                )
            if column in _WORKING_COLUMNS:
                working = [
                    y
                    for y, v in zip(years, values, strict=True)
                    if y >= first_year and float(v) != 0
                ]
                if working:
                    raise OutOfScope(
                        f"the prototype covers people in retirement only: {name} has "
                        f"{column!r} in {working[0]}"
                    )


def _apply_timeseries(plan, timeseries: Mapping) -> None:
    tables = plan.zeroWagesAndContributions()
    for name, columns in timeseries.items():
        table = tables[name]
        for column, values in columns.items():
            if column == "years":
                continue
            for year, value in zip(columns["years"], values, strict=True):
                rows = table["year"] == int(year)
                if not rows.any():
                    raise _refuse(f"timeseries year {year} is outside {name!r}'s plan years")
                table.loc[rows, column] = float(value)
    plan.setContributions(tables)
