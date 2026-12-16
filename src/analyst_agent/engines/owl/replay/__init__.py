"""The replay: Owl's plan played forward on every market path by a fixed rule.

Ported from the replay study in ``benchmark/owl_replay/married/rules/`` (rules revision
2026-12-06b; the study's reports are in ``benchmark/owl_replay/``). The optimized plan
is replayed by V0h; the base plan, the plan as it stands, by B0h, the fixed order. Each
path costs a few array operations a year, not an Owl solve. See `rule` for the rules
and `params` for what is read from Owl.

V0h is the study's V0, "shares with guardrails", and B0h the study's B0, with the HSA
from the year its holder turns 65 changed in both (`RULE_REVISION`). In both the HSA
then pays for anything, and the part of a draw above the year's medical costs is
taxed as ordinary income (V0h since MVP1 step 2b, B0h since 2026-12-09). V0h also
spends the HSA down by the plan's end, and since 2026-12-09 spends only the balance
beyond what later years' medical costs will use (`rule.hsa_reserve`). Its top-up draws
taxable, pre-tax, the HSA within the year's medical costs, Roth, and only then the HSA
beyond them (since 2026-12-10; before, all of the HSA came before Roth). B0h draws the
HSA last, as B0 does, with no floor. V0 and B0 are kept as the study has them
(`STUDY_REVISION`); the goldens run them by name.

Three steps, each a plain function, so a caller can cache the parts:

1. `case_inputs(plan)`: the case under one scenario, from the Owl plan built for it.
2. `plan_inputs(solved)`: the strategy's decisions, from its solved Owl plan, with the
   income cap's target: the ordinary income of its flows under the exact formulas
   (since 2026-12-09; it was Owl's charged value).
3. `simulate(case, plan, target=..., rates=...)`: the seven figures and the per-path
   results, by V0h; with ``plan=None``, by B0h (`variant_for`).

`replay` does all three from Owl plans. Steps 1 and 2 refuse what the replay does not
cover (`gate`), raising `OutOfScope` with a note for the advisor. Nothing here reads the
clock: the planning year is the plan's own first year.

`yearly(case, plan, target=...)` gives one plan's years on its mean path, the single
path of the constant rates the plan was solved at, replayed by the same rule: what it
spends, draws, converts and pays in tax each year (since MVP1 step 3). No market set
enters, and recording them changes no figure. `mean_path` gives the same rows with the
estate the plan ends with there, before and after heirs' tax (since replay5).

With ``trace=True``, `simulate` also keeps each path's tax paid to date and savings held
at the start of every year (`Outcome.trace`, since replay5), for the comparison's path
tests; recording them changes no figure.

Where the study read a case differently from Owl's solve, the replay follows Owl (since
MVP1 step 2): balances entered after 1 January are taken back to 1 January
(`params.jan1_balances`; on each path at its own first-year return,
`rule.start_balances`), Social Security is read after the earnings test on wages from
before the plan (`params.social_security`), and Roth draws before 59 1/2 stay within
Owl's limit (`rule.roth_room`). None of these touches a case the study covered (a
holder 59 1/2 or older, a 1 January start, no wages before the plan), so its figures
are the study's.
"""

import dataclasses

import numpy as np

from . import gate
from . import params as _params
from .params import CaseInputs, PlanInputs, base_plan_inputs
from .rule import (
    B0,
    B0H,
    DRAW_KINDS,
    EARLY_SHOCK,
    EARLY_YEARS,
    HEALTHCARE_SHOCK,
    INFLATION_SHOCK,
    PRIMARY,
    V0,
    V0H,
    Outcome,
    RuleParams,
    Settings,
    Variant,
    figures_v,
    replay_v,
    rule_params,
)

# The study's rules revision, which V0 and B0 follow bit for bit (the goldens).
STUDY_REVISION = "2026-12-06b"
# The engine's rules: V0h for a strategy (since MVP1 step 2b), B0h for the plan as it
# stands. 2026-12-09: V0h's HSA floor spends only the balance beyond what later years'
# medical costs will use, and the base plan's rule is B0h, B0 with the HSA for any use
# from 65 (it was B0). 2026-12-10: V0h's top-up draws the HSA beyond the year's medical
# costs only after Roth (it drew all of the HSA before Roth).
RULE_REVISION = "2026-12-10"

__all__ = [
    "B0",
    "B0H",
    "DRAW_KINDS",
    "EARLY_SHOCK",
    "EARLY_YEARS",
    "HEALTHCARE_SHOCK",
    "INFLATION_SHOCK",
    "PRIMARY",
    "RULE_REVISION",
    "STUDY_REVISION",
    "V0",
    "V0H",
    "CaseInputs",
    "MeanPath",
    "Outcome",
    "PlanInputs",
    "RuleParams",
    "Settings",
    "Variant",
    "case_inputs",
    "mean_path",
    "plan_inputs",
    "replay",
    "rule_inputs",
    "simulate",
    "variant_for",
    "yearly",
    "yearly_rows",
]


def case_inputs(plan, horizon: int | None = None) -> CaseInputs:
    """The case part from an Owl plan built for one scenario (solved or not), after the
    coverage checks. With ``horizon`` (the base plan's years), a scenario that changes
    how long the plan runs is refused."""
    gate.check_case(plan)
    if horizon is not None:
        gate.check_horizon(plan, horizon)
    return _params.case_inputs(plan)


def plan_inputs(solved, *, income_target: str = "exact") -> PlanInputs:
    """The plan part from the strategy's solved Owl plan, after the holder checks. The
    income cap's target is the exact ordinary income of the plan's own flows; ``"owl"``,
    Owl's charged value, is for the replay study's goldens only (`params.plan_inputs`)."""
    holder = gate.check_solved(solved)
    return _params.plan_inputs(solved, holder, income_target)


def rule_inputs(case: CaseInputs, plan: PlanInputs | None, target: float) -> RuleParams:
    """What the year loop reads for one plan in one case: ``plan`` is the optimized
    plan's part, or None for the base plan. ``target`` is first-year spending in today's
    dollars. For `rule.replay_v`, which gives the yearly flows with ``detail=True``."""
    if plan is None:
        plan = base_plan_inputs(case)
    P = _params.params(case, plan, float(target))
    return rule_params(P, plan, case.xmax)


def variant_for(plan: PlanInputs | None) -> Variant:
    """The engine's rule for a plan: V0h for a strategy Owl solved, B0h for the plan as
    it stands (``plan=None``)."""
    return B0H if plan is None else V0H


def simulate(
    case: CaseInputs,
    plan: PlanInputs | None,
    *,
    target: float,
    rates: np.ndarray,
    tolerance: float = 0.0,
    variant: Variant | None = None,
    settings: Settings = PRIMARY,
    trace: bool = False,
) -> Outcome:
    """One plan on a set of market paths.

    ``plan`` is the optimized plan's part, replayed by V0h, or None for the base plan,
    replayed by B0h (`variant_for`; ``variant`` overrides it, as the study's V0 and B0
    do for the goldens). ``target`` is first-year spending in today's dollars. ``rates`` is
    (paths, years, 4): S&P 500, Baa bonds, T-notes, inflation, as `market.paths` gives.
    ``tolerance`` is the share of the target a path may miss and still count as funded
    (0 reproduces the study; see `rule.figures_v`). With ``trace`` the outcome keeps each
    path's tax to date and savings (`Outcome.trace`)."""
    variant = _rule_for(plan, variant)
    if rates.ndim != 3 or rates.shape[1] < case.N or rates.shape[2] != 4:
        raise ValueError(f"rates must be (paths, at least {case.N} years, 4), not {rates.shape}")
    R = rule_inputs(case, plan, target)
    return figures_v(R, rates, variant, settings, tolerance=float(tolerance), trace=trace)


def _rule_for(plan: PlanInputs | None, variant: Variant | None) -> Variant:
    """The rule a plan is replayed by: ``variant``, or the engine's (`variant_for`)."""
    if variant is None:
        variant = variant_for(plan)
    if plan is None and variant.step1 != "none":
        raise ValueError(f"{variant.name} replays a plan's own draws: pass the plan")
    if plan is not None and variant.step1 == "none":
        raise ValueError(f"{variant.name} is the base plan, which plans no draws: pass plan=None")
    return variant


@dataclasses.dataclass(frozen=True)
class MeanPath:
    """One plan on its mean path: its rows (`yearly`) and the estate it ends with, in
    today's dollars to the cent: the four balances after the last year, and what heirs
    keep once the pre-tax and HSA balances are taxed at the heirs' rate (the replay's
    own estate on that path, taken as the estate less the heirs' tax rounded to the cent,
    so the two differ by exactly that tax, and never below nothing)."""

    rows: tuple[dict, ...]
    estate_before_heirs_tax: float
    estate_after_heirs_tax: float


def mean_path(
    case: CaseInputs,
    plan: PlanInputs | None,
    *,
    target: float,
    tolerance: float | None = None,
    variant: Variant | None = None,
    settings: Settings = PRIMARY,
) -> MeanPath:
    """`yearly`'s rows and the estate on the same replay of the mean path. With
    ``tolerance`` each row also says whether its year is funded within it."""
    variant = _rule_for(plan, variant)
    return mean_path_of(case, rule_inputs(case, plan, target), variant, settings, tolerance)


def mean_path_of(
    case: CaseInputs,
    R: RuleParams,
    variant: Variant,
    settings: Settings = PRIMARY,
    tolerance: float | None = None,
) -> MeanPath:
    """`mean_path` from rule inputs already built (`rule_inputs`)."""
    out = replay_v(R, R.tau_exp[None], variant, settings, detail=True)
    rows = tuple(_year_row(case, R, out, n, tolerance) for n in range(case.N))
    end, g_end = out["bal_n"][0, :, case.N], float(out["gamma"][0, case.N])
    # The sum of the last row's four balances as the row rounds them, so the two agree to
    # the cent.
    before = _cents(sum(_cents(v / g_end) for v in end))
    # The heirs' tax is what the replay's estate takes off the four balances, rounded
    # once: what heirs keep is then the estate less that tax, never more than the estate
    # and equal to it when heirs owe nothing (rounding the replay's estate on its own
    # could put it a cent above), and never below nothing.
    heirs_tax = max(0.0, float(end.sum()) / g_end - float(out["bequest_real"][0]))
    return MeanPath(
        rows=rows,
        estate_before_heirs_tax=before,
        estate_after_heirs_tax=_cents(max(0.0, before - _cents(heirs_tax))),
    )


def yearly(
    case: CaseInputs,
    plan: PlanInputs | None,
    *,
    target: float,
    variant: Variant | None = None,
    settings: Settings = PRIMARY,
    tolerance: float | None = None,
) -> tuple[dict, ...]:
    """One plan's years on its mean path: a row a year, as plain dicts with the fields of
    `analyst_agent.contracts.TaxYear` (which defines each).

    The mean path is the single path of the constant rates the plan was solved at
    (`RuleParams.tau_exp`: the strategy's own, or the case's for the base plan), so no
    market set enters. The plan is replayed on it as on any simulated path: by its own
    rule (`variant_for`, or ``variant``), at ``target`` (first-year spending in today's
    dollars), from the case's inputs. Dollar amounts are in today's dollars, rounded to
    the cent: a year's flows over the path's price level that year (``price_index``),
    end-of-year balances over the next year's. Rates and the price index are kept
    whole.

    ``tolerance`` is the share of the need a simulated path may miss in a year and still
    count as funded; with it each row's ``funded_within_tolerance`` says whether the
    year's spending reached the need less that share. Without it the field is None."""
    variant = _rule_for(plan, variant)
    return yearly_rows(case, rule_inputs(case, plan, target), variant, settings, tolerance)


def yearly_rows(
    case: CaseInputs,
    R: RuleParams,
    variant: Variant,
    settings: Settings = PRIMARY,
    tolerance: float | None = None,
) -> tuple[dict, ...]:
    """`yearly`'s rows from rule inputs already built (`rule_inputs`): ``variant``
    replayed on the mean path of ``R`` (``R.tau_exp``). For a caller that changes the
    inputs first, such as a test; `yearly` checks that the rule fits the plan."""
    return mean_path_of(case, R, variant, settings, tolerance).rows


def _cents(value) -> float:
    return round(float(value), 2) + 0.0  # + 0.0: no negative zero


def _again(R: RuleParams, out: dict, n: int, more) -> tuple[tuple, dict]:
    """Year n of the mean path (path 0 of ``out``, `rule.replay_v` with ``detail``) taxed
    again by `params.year_taxes`, with ``more`` (nominal, one value per evaluation) Roth
    conversion on top of the year's and every other flow as the year had it. Returns
    the parts and the detail `year_taxes` gives, one value per evaluation. With ``more``
    0 they are the year's own to a fraction of a cent: the replay settles the year's
    deposit once more after the tax evaluation it records."""
    more = np.atleast_1d(np.asarray(more, float))

    def each(value):
        return np.full(more.size, float(value))

    gamma = np.repeat(out["gamma"][:1], more.size, axis=0)
    w = out["w_n"][0, :, n]
    detail: dict = {}
    _, _, parts = _params.year_taxes(
        R.P, n, gamma[:, n], gamma, each(out["fak_n"][0, n]), each(out["cgr_n"][0, n]),
        each(out["bal_n"][0, 0, n]), each(w[0]), each(w[1]), out["x_n"][0, n] + more,
        each(out["d_n"][0, n]), each(out["magi2_n"][0, n]),
        hsa=each(out["hsa_taxed_n"][0, n]), detail=detail,
    )  # fmt: skip
    return parts, detail


def _next_dollar(R: RuleParams, out: dict, n: int, g: float) -> tuple[float, float]:
    """The federal income tax (ordinary, capital gains, NIIT) and the state tax on one
    more dollar (today's) of Roth conversion in year n, per dollar."""
    (fed, ltcg, niit, _, st, *_), _ = _again(R, out, n, [0.0, g])
    federal = fed + ltcg + niit
    state = np.broadcast_to(st, (2,))
    return (
        round(float(federal[1] - federal[0]) / g, 6) + 0.0,
        round(float(state[1] - state[0]) / g, 6) + 0.0,
    )


def _conversion_to(R: RuleParams, out: dict, n: int, top: float) -> float:
    """The least Roth conversion (nominal) on top of year n's that brings taxable income
    to ``top`` (nominal), every other flow as the year had it. Taxable income never falls
    as a conversion grows, and once the deduction is used up it rises by at least the
    conversion (more with Social Security still being phased in, or the senior deduction
    phasing out). So a conversion of ``top`` less the year's ordinary income over its
    deduction reaches it, and the least one lies below: found on a grid of 64 steps,
    narrowed until it is known within a tenth of a cent."""
    _, detail = _again(R, out, n, 0.0)
    if detail["taxable"][0] >= top:
        return 0.0
    lo = 0.0
    hi = max(0.0, top - float(detail["ordinary"][0] - detail["sigma"][0])) + 1.0
    while hi - lo > 1e-3:
        grid = np.linspace(lo, hi, 65)
        reached = _again(R, out, n, grid)[1]["taxable"] >= top  # the last always is
        i = int(np.argmax(reached))
        lo, hi = float(grid[max(i - 1, 0)]), float(grid[i])
    return hi


def _year_row(
    case: CaseInputs, R: RuleParams, out: dict, n: int, tolerance: float | None = None
) -> dict:
    """Year n of the mean path (path 0 of ``out``, `rule.replay_v` with ``detail``).
    ``tolerance``: see `yearly`."""
    P = R.P
    g, g_end = float(out["gamma"][0, n]), float(out["gamma"][0, n + 1])
    tax = {key: float(values[0, n]) for key, values in out["taxes_n"].items()}
    w, end = out["w_n"][0, :, n], out["bal_n"][0, :, n + 1]
    year = case.year0 + n
    # That year's federal ordinary schedule, in today's dollars; the top bracket is open
    # (Owl closes it at an unreachable $10 million). The next dollar's bracket is read
    # in cents, as the row reports them: a plan that fills a bracket to its top (as
    # Owl's conversions do) pays the next bracket's rate on the next dollar.
    rates = P.theta[:, n]
    tops = [_cents(top) for top in np.cumsum(P.delta_unit[:-1, n] * g) / g]
    taxable = _cents(tax["taxable"] / g)
    k = int(np.searchsorted(tops, taxable, side="right"))
    open_top = k == len(tops)
    total = tax["federal"] + tax["capital_gains"] + tax["niit"] + tax["penalty"] + tax["state"]
    # What the next dollar of income costs, and how much of it fits in the bracket.
    effective, state = _next_dollar(R, out, n, g)
    room = None if open_top else _cents(_conversion_to(R, out, n, tops[k] * g) / g)
    funded = bool(out["funded_n"][0, n])
    if tolerance is None:
        within = None
    else:
        need_real = float(out["need_n"][0, n]) / g
        within = funded or float(out["spend_real"][0, n]) >= need_real * (1 - tolerance)
    return {
        "year": year,
        "plan_year": n,
        "ages": tuple(
            year - int(born) if n < int(lives) else None
            for born, lives in zip(case.yobs_i, case.horizons_i, strict=True)
        ),
        "price_index": g,
        "need": _cents(out["need_n"][0, n] / g),
        "spending": _cents(out["spend_real"][0, n]),
        "funded": funded,
        "funded_within_tolerance": within,
        "social_security": _cents(out["ss_n"][0, n] / g),
        "other_income": _cents(P.other_inc[n] / g),
        "rmd": _cents(out["rmd_n"][0, n] / g),
        "pretax_withdrawal": _cents(w[1] / g),
        "roth_conversion": _cents(out["x_n"][0, n] / g),
        "taxable_withdrawal": _cents(w[0] / g),
        "roth_withdrawal": _cents(w[2] / g),
        "hsa_withdrawal": _cents(w[3] / g),
        "hsa_taxable": _cents(out["hsa_taxed_n"][0, n] / g),
        "taxable_deposit": _cents(out["d_n"][0, n] / g),
        "interest": _cents(tax["interest"] / g),
        "dividends_and_gains": _cents(tax["gains"] / g),
        "taxable_social_security": _cents(tax["taxable_ss"] / g),
        "ordinary_income": _cents(tax["ordinary"] / g),
        "deduction_available": _cents(tax["sigma"] / g),
        "deduction": _cents(tax["deduction"] / g),
        "taxable_income": taxable,
        "magi": _cents(tax["magi"] / g),
        "federal_tax": _cents(tax["federal"] / g),
        "capital_gains_tax": _cents(tax["capital_gains"] / g),
        "niit": _cents(tax["niit"] / g),
        "penalty": _cents(tax["penalty"] / g),
        "state_tax": _cents(tax["state"] / g),
        "total_tax": _cents(total / g),
        "medicare_premiums": _cents(tax["medicare"] / g),
        "irmaa_surcharge": _cents((tax["medicare"] - tax["medicare_base"]) / g),
        "irmaa_tier": int(round(tax["irmaa_tier"])),
        "marginal_rate": float(rates[k]),
        "bracket_rates": tuple(float(r) for r in rates),
        "bracket_tops": (*tops, None),
        "bracket_room": None if open_top else _cents(tops[k] - taxable),
        "effective_marginal_rate": effective,
        "state_marginal_rate": state,
        "conversion_room": room,
        "taxable_balance": _cents(end[0] / g_end),
        "tax_deferred_balance": _cents(end[1] / g_end),
        "roth_balance": _cents(end[2] / g_end),
        "hsa_balance": _cents(end[3] / g_end),
    }


def replay(
    case_plan,
    solved=None,
    *,
    target: float,
    rates: np.ndarray,
    tolerance: float = 0.0,
    horizon: int | None = None,
    variant: Variant | None = None,
) -> Outcome:
    """`simulate` from Owl plans: ``case_plan`` built under the scenario simulated, and
    ``solved`` the strategy's solved plan (None for the base plan, B0h). ``horizon`` is
    the base plan's years, to refuse a scenario that changes them."""
    case = case_inputs(case_plan, horizon)
    plan = None if solved is None else plan_inputs(solved)
    return simulate(case, plan, target=target, rates=rates, tolerance=tolerance, variant=variant)
