"""Toy engines for the tests and the demo. Nothing here is a firm value.

One client, one decision: how much of a $500,000 pre-tax balance to convert to Roth
today. Conversion is taxed through four brackets. What is left in the pre-tax account
is taxed later at a rate nobody knows yet. This is the worked example in the
playbook, so the regret matrix it produces can be checked by hand.

`ToyOptimizer` is closed form: convert through every bracket whose rate is below the
later rate. `ToySimulator` then spends a fixed after-tax amount each year, pre-tax
account first, over returns from the shock bank.
"""

import numpy as np

from .engines import FixedEvaluation, PathOutcomes, Sensitivity, SolveResult
from .records import RunStore
from .scenarios import Assumption, Change, ResolvedScenario, Scenario, ScenarioLibrary
from .shocks import MarketSetSpec, ShockBank
from .strategies import SIMULATOR_DEFAULT, Carry, Strategy, StrategyForm
from .workbench import Workbench

BALANCE = 500_000.0
# (room in dollars, tax rate on a conversion that lands in it)
TIERS: tuple[tuple[float, float], ...] = (
    (50_000.0, 0.12),
    (100_000.0, 0.22),
    (150_000.0, 0.24),
    (200_000.0, 0.32),
)


def conversion_tax(amount: float, tiers=TIERS) -> float:
    tax, left = 0.0, amount
    for room, rate in tiers:
        used = min(left, room)
        tax += used * rate
        left -= used
    return tax


def conversion(amount: float, label: str, source="other", built_under=None) -> Strategy:
    return Strategy(label, source, {"conversion": (float(amount),)}, built_under)


class ToyOptimizer:
    version = "toy-optimizer-0.1"
    sense = "max"

    def __init__(self, balance: float = BALANCE, tiers=TIERS) -> None:
        self.balance, self.tiers = balance, tiers

    def _value(self, amount: float, later_rate: float) -> float:
        """After-tax value today. Both accounts grow alike, so growth cancels."""
        kept = amount - conversion_tax(amount, self.tiers)
        return kept + (self.balance - amount) * (1 - later_rate)

    def _best(self, later_rate: float) -> float:
        return sum(room for room, rate in self.tiers if rate < later_rate)

    def resolve_under(self, scenario: ResolvedScenario) -> SolveResult:
        rate = scenario.assumptions["later_tax_rate"]
        amount = self._best(rate)
        source = "recommended" if scenario.scenario_id == "base" else "scenario_optimum"
        label = "Recommended" if source == "recommended" else f"Best under {scenario.scenario_id}"
        return SolveResult(
            scenario_id=scenario.scenario_id,
            strategy=conversion(amount, label, source, scenario.scenario_id),
            objective_value=self._value(amount, rate),
            status="optimal",
            gap=0.0,
        )

    def evaluate_fixed(
        self, strategy: Strategy, scenario: ResolvedScenario, carry: Carry
    ) -> FixedEvaluation:
        if carry.form is StrategyForm.RULE:
            raise ValueError("the toy optimizer fixes a conversion amount; it cannot carry a rule")
        # One decision in one year, so the schedule and commit forms coincide here.
        planned = strategy.decisions["conversion"][0]
        funded = min(planned, self.balance)
        return FixedEvaluation(
            scenario_id=scenario.scenario_id,
            objective_value=self._value(funded, scenario.assumptions["later_tax_rate"]),
            unfunded=planned - funded,
            feasible=True,
            gap=0.0,
        )

    def sensitivities(self, scenario: ResolvedScenario) -> tuple[Sensitivity, ...]:
        rate = scenario.assumptions["later_tax_rate"]
        rates = [r for _, r in self.tiers]
        return (
            Sensitivity(
                assumption="later_tax_rate",
                # One more point of later tax costs whatever is still in the pre-tax account.
                marginal_value=-(self.balance - self._best(rate)),
                # The conversion amount does not change between two bracket rates.
                valid_low=max((r for r in rates if r < rate), default=0.0),
                valid_high=min((r for r in rates if r >= rate), default=1.0),
                unique=rate not in rates,
                method="closed_form",
            ),
        )


class ToySimulator:
    version = "toy-simulator-0.2"
    # It spends the planned schedule on every path, whatever the path does.
    carry = SIMULATOR_DEFAULT

    def __init__(self, balance: float = BALANCE, tiers=TIERS) -> None:
        self.balance, self.tiers = balance, tiers

    def _returns(self, scenario: ResolvedScenario, bank: ShockBank) -> np.ndarray:
        a = scenario.assumptions
        if scenario.draw_mode == "parametric":
            return bank.parametric(a["expected_return"], a["volatility"])[:, :, 0]
        return bank.resampled(
            shift=scenario.delta("expected_return"),
            scale=a["volatility"] / scenario.base["volatility"],
        )[:, :, 0]

    def simulate_under(
        self, strategy: Strategy, scenario: ResolvedScenario, bank: ShockBank
    ) -> PathOutcomes:
        a = scenario.assumptions
        rate, spending = a["later_tax_rate"], a["spending"]
        planned = strategy.decisions["conversion"][0]
        amount = min(planned, self.balance)
        returns = self._returns(scenario, bank)
        paths, years = returns.shape

        pretax = np.full(paths, self.balance - amount)
        roth = np.full(paths, amount - conversion_tax(amount, self.tiers))
        funded = np.ones(paths, dtype=bool)
        short = np.zeros(paths)
        for year in range(years):
            need = np.full(paths, spending)
            from_pretax = np.minimum(pretax * (1 - rate), need)
            pretax -= from_pretax / (1 - rate)
            need -= from_pretax
            from_roth = np.minimum(roth, need)
            roth -= from_roth
            need -= from_roth
            short += need
            funded &= need <= 1e-9
            growth = np.maximum(0.0, 1 + returns[:, year])
            pretax *= growth
            roth *= growth
        wealth = roth + pretax * (1 - rate)
        shortfall = short / (spending * years)
        return PathOutcomes(
            scenario_id=scenario.scenario_id,
            strategy_fingerprint=strategy.fingerprint,
            bank=bank.fingerprint,
            draw_mode=scenario.draw_mode,
            per_path={"success": funded, "terminal_wealth": wealth, "shortfall": shortfall},
            per_path_better={"terminal_wealth": "higher", "shortfall": "lower"},
            figures={
                "probability_of_success": float(funded.mean()),
                "median_net_to_heirs": float(np.median(wealth)),
                "shortfall_severity": float(np.median(shortfall[~funded]))
                if (~funded).any()
                else 0.0,
                # The toy does not model these. Fixed values keep the figure set complete.
                "sustainable_spending": float(spending * funded.mean()),
                "healthcare_risk": 0.0,
                "early_retirement_risk": 0.0,
                "inflation_risk": 0.0,
            },
            unfunded_rate=1.0 if planned > self.balance else 0.0,
        )


def toy_library() -> ScenarioLibrary:
    """Placeholder assumptions and scenarios. None is approved, and none is a firm value."""
    return ScenarioLibrary(
        version="toy-0",
        assumptions=(
            Assumption("later_tax_rate", 0.23, "objective_bound_rhs", "law", "key", step=0.01),
            Assumption("expected_return", 0.05, "coefficient", "capital market assumptions"),
            Assumption("volatility", 0.12, None, "capital market assumptions"),
            Assumption("spending", 20_000.0, "objective_bound_rhs", "client", "key"),
        ),
        scenarios=(
            Scenario(
                "lower_later_rate",
                "toy-0",
                "Later tax rate of 15%",
                (Change("later_tax_rate", 0.15),),
            ),
            Scenario(
                "higher_later_rate",
                "toy-0",
                "Later tax rate of 30%",
                (Change("later_tax_rate", 0.30),),
            ),
            Scenario(
                "lower_returns",
                "toy-0",
                "Returns one point lower",
                (Change("expected_return", -0.01, "shift"),),
            ),
            Scenario(
                "resampled_history",
                "toy-0",
                "Markets drawn from history instead of the parametric model",
                draw_mode="resampled",
            ),
        ),
    )


def toy_bank(paths: int = 2_000, years: int = 25, seed: int = 1001) -> ShockBank:
    # A made-up history, so the resampled mode has something to draw from. Not market data.
    history = np.random.default_rng(7).normal(0.05, 0.14, size=(60, 1))
    return ShockBank(MarketSetSpec("toy-loop", paths, years, seed), history=history, block=3)


def toy_workbench(paths: int = 2_000) -> Workbench:
    """For the tests and the demo only. It reads no plan, so it is not a settings choice."""
    return Workbench(
        optimizer=ToyOptimizer(),
        simulator=ToySimulator(),
        library=toy_library(),
        bank=toy_bank(paths),
        store=RunStore(plan_version="toy-plan-1"),
    )
