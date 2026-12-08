"""What the replay covers, checked before it runs.

The replay study (``benchmark/owl_replay/married/rules/``, rules revision 2026-12-06b)
refused what it does not model with bare asserts. Here each refusal is an `OutOfScope`
whose text is a note for the advisor, so the run is handed off instead of answered
wrongly. Three stages:

- `check_case`, on an Owl plan built for one scenario, before any solve: the case's
  income, accounts, objective, solver options and household.
- `check_solved`, on the strategy's solved plan: who holds the money in each year.
- `check_horizon`, on a scenario's build: a scenario that changes how long the plan
  runs.

Owl's defaults (owlplanner 2026.11.19) are accepted, with one exception: a couple's
surplus split at Owl's default (``spousal_surplus_deposit_fraction`` 0.5) is refused,
since half of each surplus would go to the spouse who holds no savings. Since MVP1
step 2b the Owl case adapter sets a split the case leaves unset to the spouse who holds
the savings, when exactly one spouse does (`case.py`). So this refusal meets a split set
in the case, or a couple with no savings on either spouse. Otherwise only a value that
changes what Owl solves, or what the replay would have to model, is refused.
"""

import numpy as np

from ...base import OutOfScope
from .params import HOLDER_TOL, holders, state_schedules

# Mode options the replay follows only at Owl's default, "loop": the year's taxes and
# premiums settled on the year's own income. ("none" is Owl's alias for "loop", except
# for withMedicare, where it leaves the premiums out.)
LOOP_MODES = (
    "withMedicare",
    "withSSTaxability",
    "withLTCG",
    "withNIIT",
    "withSeniorBonus",
    "withACA",
)

# Owl's yearly arrays the replay has no place for, with the feature each one carries.
# Any nonzero value in a plan year is refused. Owl fills the nominal pension and annuity
# arrays (piBar_in, spiaBar_in) only when it solves, so a built plan is read through
# pi_in and its list of annuities.
_UNCOVERED = (
    ("omega_in", "wages in the plan's years"),
    ("pi_in", "pension income"),
    ("piBar_in", "pension income"),
    ("spiaBar_in", "annuity income"),
    ("spia_premiums_in", "buying an annuity"),
    ("netinv_in", "net investment income entered by year"),
    ("qcd_in", "qualified charitable distributions"),
    ("Lambda_in", "big-ticket items (one-off spending or receipts)"),
    ("debt_payments_n", "debt payments"),
    ("fixed_assets_ordinary_income_n", "the sale of a fixed asset"),
    ("fixed_assets_capital_gains_n", "the sale of a fixed asset"),
    ("fixed_assets_tax_free_n", "the sale of a fixed asset"),
    ("payroll_n", "payroll taxes"),
)


def refusal(feature: str) -> OutOfScope:
    """The note an advisor reads when the replay hands a plan off."""
    return OutOfScope(
        f"The fast simulator does not yet cover {feature}, so this plan needs an advisor's review."
    )


def _nonzero(plan, name: str, N: int) -> bool:
    value = getattr(plan, name, None)
    if value is None:
        return False
    return bool(np.any(np.asarray(value, float)[..., :N] != 0))


def _mode(options, key):
    from owlplanner.utils import normalize_mode_option

    return normalize_mode_option(key, options.get(key))


def _bequest_floor(options) -> float:
    """The bequest a maxSpending plan must leave (Owl's ``bequest`` option), in dollars;
    0 when unset."""
    if options.get("bequest") is None:
        return 0.0
    from owlplanner import utils

    return float(utils.get_monetary_option(options, "bequest", 0))


def _check_options(options, objective) -> None:
    # A maxSpending plan solved with a bequest floor spends less so as to leave it; the
    # replay judges a path by its spending only, so it would count a path that leaves
    # less than the floor as funded. (Owl ignores the option for maxBequest.)
    if objective == "maxSpending" and _bequest_floor(options) > 0:
        raise refusal("a bequest the plan must leave while spending the most it can")
    for key in LOOP_MODES:
        value = _mode(options, key)
        if value is not None and value != "loop":
            raise refusal(f"the Owl setting {key}={options[key]!r}")
    if options.get("previousMAGIs") is not None:
        from owlplanner import utils

        if any(v != 0 for v in utils.get_monetary_list_option(options, "previousMAGIs", 2)):
            raise refusal("Medicare surcharges set by income from before the plan (previousMAGIs)")
    if options.get("minTaxableBalance") is not None:
        values = np.atleast_1d(np.asarray(options["minTaxableBalance"], float))
        if np.any(values > 0):
            raise refusal("a minimum balance kept in the taxable account")
    if options.get("noLateSurplus", False):
        raise refusal("a rule against surplus in the plan's last years (noLateSurplus)")
    if float(options.get("oppCostX", 0.0) or 0.0) != 0:
        raise refusal("an opportunity cost on Roth conversions (oppCostX)")
    if options.get("medicarePartDBasePremium") not in (None, 0):
        raise refusal("a Medicare Part D base premium")


def check_case(plan) -> None:
    """Refuse a case the replay does not cover, from an Owl plan built for one scenario
    (solved or not). Raises `OutOfScope` with a note for the advisor."""
    people = int(plan.N_i)
    if people not in (1, 2):
        raise refusal("a household of more than two people")
    N = int(plan.N_n)
    if getattr(plan, "_spia_list", None):
        raise refusal("annuity income")
    for name, feature in _UNCOVERED:
        if _nonzero(plan, name, N):
            raise refusal(feature)
    # Owl keeps five years of history after the plan years in this table.
    if np.any(np.asarray(plan.kappa_ijn, float)[:, :, :N] != 0):
        raise refusal("contributions to an account in the plan's years")
    if np.any(np.asarray(plan.other_inc_in, float)[:, :N] < 0):
        raise refusal("negative other income")
    # Owl tracks the taxable account's cost basis when one is given (taxable_basis_i), and
    # fills gain_fraction_in from it when it solves.
    basis = getattr(plan, "taxable_basis_i", None)
    if basis is not None or getattr(plan, "gain_fraction_in", None) is not None:
        raise refusal("a cost basis for the taxable account")
    if float(getattr(plan, "slcsp_annual", 0.0) or 0.0) != 0:
        raise refusal("ACA health insurance premiums")
    if np.any(np.asarray(getattr(plan, "prevMAGI", np.zeros(2)), float) != 0):
        raise refusal("Medicare surcharges set by income from before the plan (previousMAGIs)")
    _check_options(plan.solverOptions, getattr(plan, "objective", None))
    schedules = state_schedules(plan, N)
    if schedules is not None and np.any(np.asarray(schedules[0]["pe_cap_in"], float) != 0):
        raise refusal("a state tax exemption for pension income")
    if people == 2:
        _check_couple(plan, N)


def _check_couple(plan, N: int) -> None:
    held = np.asarray(plan.beta_ij, float).sum(axis=1) > HOLDER_TOL
    if held.all():
        raise refusal("a couple with savings held by both spouses")
    if int(plan.n_d) < N or len(set(np.asarray(plan.horizons, int).tolist())) > 1:
        raise refusal("a couple where one spouse dies before the plan ends")
    # Owl reads the beneficiary fractions and the surplus split only for a couple.
    if np.any(np.asarray(plan.phi_j, float) < 1.0):
        raise refusal("a spouse inheriting less than all of an account (beneficiary fractions)")
    if bool(getattr(plan, "etaOptimize", False)):
        raise refusal("a couple's surplus split between the spouses by the optimizer")
    # Owl deposits a share eta of each surplus with the second spouse: all of it must go
    # to the spouse who holds the money. Owl's default, 0.5, splits it.
    holder = int(np.argmax(held)) if held.any() else 0
    if float(plan.eta) != float(holder):
        raise refusal(
            "a couple's surplus deposited partly or wholly with the spouse who holds no savings"
        )


def check_solved(plan) -> np.ndarray:
    """Who holds the money in each plan year of the strategy's solved plan, refusing a
    plan the replay cannot carry: for a couple, money with both spouses in a year, money
    moving from one to the other, or the other spouse drawing, converting or saving."""
    holder, held = holders(plan)
    if int(plan.N_i) == 1:
        return holder
    N = int(plan.N_n)
    if held.all(axis=0).any():
        raise refusal("a plan that keeps savings with both spouses")
    if np.any(holder[1:] != holder[:-1]):
        raise refusal("a plan that moves savings from one spouse to the other")
    other = 1 - holder
    nn = np.arange(N)
    flows = (
        np.abs(plan.w_ijn[other, :, nn]).max(axis=1),
        np.abs(plan.x_in[other, nn]),
        np.abs(plan.d_in[other, nn]),
    )
    if any(np.any(flow > HOLDER_TOL) for flow in flows):
        raise refusal("a plan that draws, converts or saves on both spouses")
    return holder


def check_horizon(plan, horizon: int) -> None:
    """Refuse a scenario whose plan runs a different number of years from the base
    plan's (Owl's N_n under the base assumptions)."""
    if int(plan.N_n) != int(horizon):
        raise refusal("a scenario that changes how long the plan runs")
