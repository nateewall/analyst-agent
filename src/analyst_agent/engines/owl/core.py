"""One Owl case: deterministic solves, strategies, and the path runner.

Both engine seams use this, so the single run's figures and the counterfactual
tools' base column come from the same code on the same draws.

How Owl is used, and what that means for the figures:

- **Optimize.** One Owl solve of the case's objective with the scenario's mean
  rates. Owl is a linear program solved inside a self-consistent loop (Medicare,
  Social Security taxability and capital-gains brackets are updated between solves).
  The loop settles to about 0.1% of the objective, which is reported as the gap.
- **The strategy.** Owl's decisions per year: Roth conversions and withdrawals by
  person and account, in nominal dollars, year 0 being the current calendar year.
  Owl can pin Roth conversions but not withdrawals, so a committed decision is a
  Roth conversion. The base plan as it stands is "no conversions in any year".
- **Simulate.** Owl cannot replay a fixed strategy on a new market path: every one of
  its multi-path tools re-optimizes each path. So each path is an Owl solve on that
  path's rates, with the strategy's committed conversions pinned and Social Security
  claiming ages held at the plan's values; everything else is re-planned knowing the
  whole path. That is commit and recourse with hindsight, and it is optimistic next
  to a fixed schedule. The simulator's form is recorded on every figure.
- **Success.** A path succeeds when Owl can still fund the spending need on it: the
  case's ``netSpending`` for a maxBequest case, or for a maxSpending case the base
  plan's maximum spending under the base assumptions. Owl never leaves a planned
  withdrawal unfunded (it re-plans instead), so the unfunded rate is always zero.
"""

import copy
import os
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date

import numpy as np

from ...counterfactual import (
    BASE,
    Carry,
    PathOutcomes,
    ResolvedScenario,
    ShockBank,
    SolveFailed,
    Strategy,
    StrategyForm,
)
from ...placeholders import METRICS
from ..base import CannotRepresent
from . import market
from .case import OwlCase

ACCOUNTS = ("taxable", "tax_deferred", "tax_free", "hsa")
# Owl's self-consistent loop settles to about this share of the objective.
LOOP_TOLERANCE = 1e-3
# Stress tests for the three stress metrics, on the first paths of the bank.
EARLY_SHOCK = -0.05  # S&P 500, each of the first ten years
EARLY_YEARS = 10
INFLATION_SHOCK = 0.02  # every year
HEALTHCARE_SHOCK = 0.02  # medical prices above inflation


def _workers() -> int:
    return max(1, min(8, os.cpu_count() or 1))


@dataclass(frozen=True)
class Solved:
    plan: object  # owlplanner.Plan
    objective_value: float


class OwlCore:
    """Everything the two seams need for one case."""

    def __init__(self, case: OwlCase, version: str) -> None:
        self.case = case
        self.version = version
        self._target: float | None = None
        self._horizon: int | None = None

    # building and solving ----------------------------------------------------

    def build(self, scenario: ResolvedScenario):
        return self.case.build(scenario.assumptions)

    def first_year(self) -> int:
        return date.today().year

    def horizon(self) -> int:
        """Plan years under the base assumptions (Owl's N_n)."""
        if self._horizon is None:
            self._horizon = int(self.build_base().N_n)
        return self._horizon

    def _options(self, **override) -> dict:
        options = dict(self.case.options)
        options.update(override)
        return {k: v for k, v in options.items() if v is not None}

    def solve(
        self,
        plan,
        *,
        objective: str | None = None,
        pins: Callable[[object], None] | None = None,
        **options,
    ) -> Solved:
        objective = objective or self.case.objective
        if pins is not None:
            pins(plan)
        # Owl reads plan.objective when it scales its duals; set it first (Owl issue).
        plan.objective = objective
        plan.solve(objective, self._options(**options))
        if plan.caseStatus != "solved":
            raise SolveFailed(f"Owl status {plan.caseStatus!r}: {plan.solverMessage}")
        return Solved(plan, self.objective_value(plan, objective))

    @staticmethod
    def objective_value(plan, objective: str) -> float:
        """maxSpending: first-year spending in today's dollars. maxBequest: the after-tax
        bequest in today's dollars."""
        return float(plan.basis if objective == "maxSpending" else plan.bequest)

    # strategies --------------------------------------------------------------

    def strategy(self, solved: Solved, label: str, source: str, built_under: str) -> Strategy:
        plan = solved.plan
        n = int(plan.N_n)
        decisions: dict[str, tuple[float, ...]] = {}
        for i, name in enumerate(plan.inames):
            decisions[f"roth_conversion:{name}"] = tuple(float(v) for v in plan.x_in[i, :n])
            for j, account in enumerate(ACCOUNTS):
                decisions[f"withdrawal:{account}:{name}"] = tuple(
                    float(v) for v in plan.w_ijn[i, j, :n]
                )
        return Strategy(label, source, decisions, built_under, first_year=int(plan.year_n[0]))

    def as_it_stands(self) -> Strategy:
        """The base plan as it stands: no Roth conversion in any year."""
        n = self.horizon()
        decisions = {f"roth_conversion:{name}": (0.0,) * n for name in self.case.names}
        return Strategy(
            "Plan as it stands", "current", decisions, BASE, first_year=self.first_year()
        )

    def build_base(self):
        return self.case.build(market.owl_library().resolve(BASE).assumptions)

    def pins(self, strategy: Strategy, carry: Carry) -> Callable[[object], None]:
        """Pin the strategy's committed Roth conversions. A strategy of the plan as it
        stands is a standing rule, so it is pinned in every year."""
        if strategy.first_year is not None and strategy.first_year != self.first_year():
            raise CannotRepresent(
                f"strategy {strategy.label!r} starts in {strategy.first_year}; Owl plans start "
                f"in the current year, {self.first_year()}. Re-run the plan."
            )
        whole = strategy.source == "current" or carry.form is StrategyForm.SCHEDULE
        committed = None if whole else carry.committed_years

        def apply(plan) -> None:
            for i, name in enumerate(plan.inames):
                values = strategy.decisions.get(f"roth_conversion:{name}")
                if values is None:
                    raise SolveFailed(
                        f"strategy {strategy.label!r} has no Roth conversions for {name!r}"
                    )
                years = min(len(values), int(plan.horizons[i]))
                if committed is not None:
                    years = min(years, committed)
                plan.myRothX_in[i, :years] = values[:years]
                plan.rothXfixed_in[i, :years] = True

        return apply

    # the spending need -------------------------------------------------------

    def target(self) -> float:
        """The spending need a path must fund, in today's dollars per year."""
        if self._target is None:
            if self.case.objective == "maxBequest":
                self._target = float(self.case.options["netSpending"]) * self.case.unit
            else:
                base = self.build_base()
                solved = self.solve(
                    base, pins=self.pins(self.as_it_stands(), Carry(StrategyForm.SCHEDULE))
                )
                self._target = solved.objective_value
        return self._target

    # paths -------------------------------------------------------------------

    def _spending_options(self) -> dict:
        floor = self.case.options.get("bequest") if self.case.objective == "maxSpending" else 0
        return {"bequest": floor or 0, "netSpending": None, "withSSAges": None}

    def _bequest_options(self) -> dict:
        return {"netSpending": self.target() / self.case.unit, "bequest": None, "withSSAges": None}

    def _on_path(self, template, rates: np.ndarray, objective: str, options: dict) -> float | None:
        """One Owl solve on one path's rates. None when Owl finds no feasible plan."""
        from owlplanner import rates as owl_rates

        plan = copy.deepcopy(template)
        tau = np.ascontiguousarray(rates[: int(plan.N_n)].T)
        plan.tau_kn = tau
        plan.gamma_n = owl_rates.gen_gamma_n(tau)
        plan._adjustedParameters = False
        plan.caseStatus = "modified"
        plan.objective = objective
        plan.solve(objective, self._options(**options))
        if plan.caseStatus != "solved":
            return None
        return self.objective_value(plan, objective)

    def _many(self, template, path_rates: Sequence[np.ndarray], objective: str, options: dict):
        with ThreadPoolExecutor(max_workers=_workers()) as pool:
            return list(
                pool.map(lambda r: self._on_path(template, r, objective, options), path_rates)
            )

    def simulate(
        self, strategy: Strategy, scenario: ResolvedScenario, bank: ShockBank, carry: Carry
    ) -> PathOutcomes:
        target = self.target()
        pin = self.pins(strategy, carry)
        template = self.build(scenario)
        pin(template)
        years = int(template.N_n)
        rates = market.paths(scenario, bank, years)
        n_paths = rates.shape[0]

        spending = np.array(
            [
                g or 0.0
                for g in self._many(template, list(rates), "maxSpending", self._spending_options())
            ]
        )
        success = spending >= target * (1 - 1e-6)
        heirs = np.zeros(n_paths)
        funded = np.flatnonzero(success)
        bequests = self._many(
            template, [rates[k] for k in funded], "maxBequest", self._bequest_options()
        )
        heirs[funded] = [b or 0.0 for b in bequests]
        shortfall = np.where(success, 0.0, np.clip((target - spending) / target, 0.0, 1.0))

        stress = self._stress(strategy, carry, scenario, rates, success, template)
        failing = ~success
        figures = {
            "probability_of_success": float(success.mean()),
            "shortfall_severity": float(np.median(shortfall[failing])) if failing.any() else 0.0,
            # Spending the plan can fund on nine paths in ten.
            "sustainable_spending": float(np.quantile(spending, 0.10)),
            "median_net_to_heirs": float(np.median(heirs)),
            **stress,
        }
        missing = set(METRICS) - set(figures)
        assert not missing, missing
        return PathOutcomes(
            scenario_id=scenario.scenario_id,
            strategy_fingerprint=strategy.fingerprint,
            bank=bank.fingerprint,
            draw_mode=scenario.draw_mode,
            per_path={
                "success": success,
                "spending": spending,
                "shortfall": shortfall,
                "net_to_heirs": heirs,
            },
            per_path_better={"spending": "higher", "shortfall": "lower", "net_to_heirs": "higher"},
            figures=figures,
            unfunded_rate=0.0,
        )

    def _stress(
        self,
        strategy: Strategy,
        carry: Carry,
        scenario: ResolvedScenario,
        rates: np.ndarray,
        success: np.ndarray,
        template,
    ) -> dict[str, float]:
        """Drop in the success rate under each stress, on the first quarter of the paths.

        The unstressed rate on those paths comes from the main run, so only the
        stressed paths are solved.
        """
        k = min(len(rates), max(10, len(rates) // 4))
        subset = rates[:k]
        target = self.target()
        options = self._spending_options()
        pin = self.pins(strategy, carry)

        def rate(paths: Sequence[np.ndarray], plan) -> float:
            values = self._many(plan, list(paths), "maxSpending", options)
            return float(np.mean([(g or 0.0) >= target * (1 - 1e-6) for g in values]))

        early = subset.copy()
        early[:, :EARLY_YEARS, 0] += EARLY_SHOCK
        inflation = subset.copy()
        inflation[:, :, 3] += INFLATION_SHOCK
        stressed = dict(scenario.assumptions)
        stressed["medical_inflation_excess"] = (
            scenario.assumptions["medical_inflation_excess"] + HEALTHCARE_SHOCK
        )
        healthcare_plan = self.case.build(stressed)
        pin(healthcare_plan)

        base_rate = float(success[:k].mean())
        return {
            "healthcare_risk": base_rate - rate(subset, healthcare_plan),
            "early_retirement_risk": base_rate - rate(early, template),
            "inflation_risk": base_rate - rate(inflation, template),
        }
