"""Assumptions, the Owl scenario library, and market paths from the shock bank.

Owl models four yearly series: S&P 500 returns, Baa corporate bond returns, 10-year
Treasury note returns, and inflation (the cash class earns inflation). Every path the
simulator runs is a row of the shared `ShockBank`, transformed by the scenario's
assumption values, so all strategies and scenarios run on the same paired draws.

PLACEHOLDERS. None of the values below is a firm value:
- expected returns and inflation: Owl's "conservative" preset (6.0%, 4.0%, 3.3%, 2.8%);
- volatility and correlation: Owl's annual history, 1928 to 2025;
- the scenarios: suggestions to put in front of compliance and the investment office.

Tax law: the base assumes current law, the 2025 tax law (OBBBA) with no end date
(`OBBBA_NEVER_EXPIRES`, since library 1, 2026-12-09). Owl still ends the senior bonus
deduction after 2028, as the law does. The risk that the lower rates end is a scenario,
``tax_cuts_expire``.
"""

from functools import cache

import numpy as np

from ...counterfactual import (
    Assumption,
    Change,
    ResolvedScenario,
    Scenario,
    ScenarioLibrary,
    ShockBank,
)

SERIES = ("S&P 500", "Bonds Baa", "T-Notes", "Inflation")
MEAN_KEYS = ("return_sp500", "return_bonds_baa", "return_tnotes", "inflation")
# 1 (2026-12-09): the 2025 tax law never expires in the base; the tax-rise scenario is
# tax_cuts_expire (2032), which replaced tax_cuts_expire_early (2028 instead of 2032).
LIBRARY_VERSION = "owl-placeholder-1"
# Owl's year for "the 2025 tax law never expires": owlplanner.tax_federal._YEAR_FAR_FUTURE,
# the default expiry year of its taxParams and taxBrackets. Mirrored, not imported, since
# owlplanner is an optional dependency and this library is read without it;
# tests/test_owl.py checks the two agree. Any year after the plan's last does the same.
OBBBA_NEVER_EXPIRES = 2099
# The year the tax_cuts_expire scenario ends the 2025 law: the year Owl's own case files
# default to (owlplanner.config.defaults.DEFAULT_OBBBA_YEAR), the base before library 1.
OBBBA_SUNSET_YEAR = 2032
CMA = "capital market assumptions"
# The bank is longer than the plan, so a scenario with a longer plan would still have
# draws (the replay refuses one today: replay_library).
EXTRA_YEARS = 10
# Assumptions that cannot go below a value, so a sensitivity steps forward from it.
LOWER_BOUNDS = {"ss_benefit_cut": 0.0, "medical_inflation_excess": 0.0}


@cache
def history() -> np.ndarray:
    """Owl's annual history of the four series, as decimals, shape (years, 4)."""
    from owlplanner import rates

    frame = rates.df
    return frame[list(SERIES)].to_numpy(dtype=float) / 100.0


@cache
def volatility_and_correlation() -> tuple[np.ndarray, np.ndarray]:
    data = history()
    return data.std(axis=0, ddof=1), np.corrcoef(data, rowvar=False)


def owl_library() -> ScenarioLibrary:
    """The scenario library for Owl, library 1 (`LIBRARY_VERSION`). Placeholder values;
    none is approved."""
    return ScenarioLibrary(
        version=LIBRARY_VERSION,
        assumptions=(
            Assumption("return_sp500", 0.060, "coefficient", CMA, "key", 0.01),
            Assumption("return_bonds_baa", 0.040, "coefficient", CMA, "key", 0.01),
            Assumption("return_tnotes", 0.033, "coefficient", CMA, "key", 0.01),
            Assumption("inflation", 0.028, "coefficient", CMA, "key", 0.005),
            # Scales every series' volatility. The optimizer plans on means only.
            Assumption("volatility_scale", 1.0, None, CMA, "protected"),
            Assumption("ss_benefit_cut", 0.0, "objective_bound_rhs", "law", "key", 0.05),
            Assumption("ss_cut_year", 2034.0, "objective_bound_rhs", "law", "key"),
            # The first year under the tax rules from before 2018 (Owl's yOBBBA).
            Assumption(
                "obbba_expiration_year", float(OBBBA_NEVER_EXPIRES), "structure", "law", "key"
            ),
            Assumption("medical_inflation_excess", 0.0, "objective_bound_rhs", CMA, "key", 0.01),
            Assumption("life_expectancy_shift", 0.0, "structure", "firm default", "key", 1.0),
        ),
        scenarios=(
            Scenario(
                "lower_returns",
                "v0",
                "Returns one point lower on stocks and half a point lower on bonds",
                (
                    Change("return_sp500", -0.01, "shift"),
                    Change("return_bonds_baa", -0.005, "shift"),
                    Change("return_tnotes", -0.005, "shift"),
                ),
            ),
            Scenario(
                "higher_inflation",
                "v0",
                "Inflation one point higher",
                (Change("inflation", 0.01, "shift"),),
            ),
            Scenario(
                "social_security_cut",
                "v0",
                "Social Security benefits cut by 23% from 2034",
                (Change("ss_benefit_cut", 0.23),),
            ),
            Scenario(
                "longer_life",
                "v0",
                "Everyone lives three years longer",
                (Change("life_expectancy_shift", 3.0),),
            ),
            # Owl's sunset (tax_federal.taxParams): from the expiry year, the federal rates
            # and brackets from before 2018 (10% to 39.6%) and their smaller standard
            # deduction ($8,580 single, $17,160 joint in 2026 dollars), indexed to inflation
            # as the 2025 law's are. The extra deduction at 65 stays; personal exemptions
            # do not come back; the senior bonus has ended after 2028 either way.
            Scenario(
                "tax_cuts_expire",
                "v0",
                "The 2025 tax law's lower rates end in 2032 and the rates and smaller "
                "standard deduction from before 2018 return",
                (Change("obbba_expiration_year", float(OBBBA_SUNSET_YEAR)),),
            ),
            Scenario(
                "faster_healthcare_costs",
                "v0",
                "Medical prices grow two points a year faster than inflation",
                (Change("medical_inflation_excess", 0.02),),
            ),
            Scenario(
                "higher_volatility",
                "v0",
                "Markets 25% more volatile, same averages",
                (Change("volatility_scale", 1.25),),
            ),
            Scenario(
                "resampled_history",
                "v0",
                "Markets drawn from history instead of the parametric model",
                draw_mode="resampled",
            ),
        ),
    )


# Assumptions that change how many years the plan runs. The replay has no decision for
# a year the plan did not solve, so it refuses a scenario that moves one.
HORIZON_ASSUMPTIONS = ("life_expectancy_shift",)


def replay_library() -> ScenarioLibrary:
    """The scenario library (`owl_library`) as the counterfactual tools use it with the
    replay: every scenario except those that change how long the plan runs
    (longer_life). The assumptions are all kept, so the optimizer's sensitivities still
    cover them."""
    full = owl_library()
    return ScenarioLibrary(
        version=full.version,
        assumptions=full.assumptions,
        scenarios=tuple(
            scenario
            for scenario in full.scenarios
            if not any(change.assumption in HORIZON_ASSUMPTIONS for change in scenario.changes)
        ),
        base_draw_mode=full.base_draw_mode,
        base_probability=full.base_probability,
    )


def bank_for(market_set, horizon: int) -> ShockBank:
    """The stored draws for a plan of this horizon on one of the run's market sets."""
    return ShockBank.for_market_set(
        market_set, years=horizon + EXTRA_YEARS, factors=SERIES, history=history(), block=1
    )


def paths(scenario: ResolvedScenario, bank: ShockBank, years: int) -> np.ndarray:
    """Yearly rates for every path, shape (paths, years, 4), decimals.

    Parametric mode: the scenario's means and scaled volatilities over the stored
    normal shocks, with the historical correlation. Resampled mode: the stored history
    draws, shifted by the scenario's change in each mean and stretched by its
    volatility scale, so the base case returns the history exactly.
    """
    a = scenario.assumptions
    means = np.array([a[k] for k in MEAN_KEYS])
    vol, corr = volatility_and_correlation()
    scale = a["volatility_scale"]
    if scenario.draw_mode == "parametric":
        drawn = bank.parametric(means, vol * scale, corr)
    else:
        shift = np.array([scenario.delta(k) for k in MEAN_KEYS])
        drawn = bank.resampled(shift=shift, scale=scale)
    if drawn.shape[1] < years:
        raise ValueError(f"the bank has {drawn.shape[1]} years; the plan needs {years}")
    return drawn[:, :years, :]
