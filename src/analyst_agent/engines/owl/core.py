"""One Owl case: deterministic solves, strategies, and the path runner.

Both engine seams use this, so the single run's figures and the counterfactual
tools' base column come from the same code on the same draws.

How Owl is used, and what that means for the figures:

- **Optimize.** Owl solves of the case's objective with the scenario's mean rates.
  Owl is a linear program solved inside a self-consistent loop (Medicare, Social
  Security taxability and capital-gains brackets are updated between solves), and the
  loop can settle at different points depending on where it starts: on the demo
  case's longer-life scenario, two such points are about 0.4% apart. So every
  optimum, and every evaluation that re-plans, is settled (`OwlCore.settle`): solved,
  solved again with the first solve's Roth conversions pinned in every year, and the
  better of the two kept. The gap reported, relative to that solve's objective, is the
  wider of the spread between the two and the loop's stopping rule: 0.1%, Owl's
  ``absTol`` ($100 by default) on Owl's own objective, the case's ``relTol`` or
  ``gap`` if it loosens them, and the oscillation Owl measures when the loop cycles,
  stagnates or reaches its iteration cap. The gap is an observed bound, not a proven
  one: another strategy's conversions can lead the loop to a better point than
  settling found (about 0.7% on a couple's case), which is why Owl's scenario
  optimizer is not ``exact``. A loop that stopped because an iteration could not be
  solved is a failed solve (`NotSettled`), not an optimum. On a simulated path, each
  path is solved once and Owl's best iterate is used either way.
- **Spending** is first-year spending in today's dollars (Owl's ``g_n[0]``), the amount
  ``netSpending`` sets. Owl's ``basis`` is a different, profile-neutral figure: the
  two differ by about 8% on Owl's default "smile" spending profile.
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
- **The need** (`OwlCore.need`). A maxBequest case states a spending need
  (``netSpending``), and the recommended plan is the largest estate that funds it
  under the base assumptions. When Owl cannot settle that plan (no plan is feasible,
  or the loop does not settle), the plan is solved for the most it can spend instead
  (maxSpending, no bequest). If that is below the need by more than the solve's
  precision (its gap, at least 0.1%), the plan is short: the spending plan is
  recommended, and every path, for the base plan and the recommended one alike, is
  judged at what the plan can fund. Otherwise the need counts as funded and is still
  the level judged; the spending plan is recommended, since the estate plan did not
  settle. The counterfactual tools then solve for the
  most the plan can spend in every scenario too (`OwlCore.optimum_objective`), so
  every column solves what the optimizer solved.
- **Success.** A path succeeds when Owl can still fund the spending need on it: the
  resolved need (above) for a maxBequest case, or for a maxSpending case the base
  plan's maximum first-year spending under the base assumptions. Owl never leaves a
  planned withdrawal unfunded (it re-plans instead), so the unfunded rate is always
  zero.
- **Pins.** A strategy pinned whole (the plan as it stands, or a schedule) holds no
  conversion in years beyond the plan it was built for, such as the extra years of a
  longer-life scenario. A person ``noRothConversions`` excludes is never pinned: Owl
  holds their conversions at zero itself, and refuses a pin on them.
"""

import copy
import os
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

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
from . import clock, market
from .case import OwlCase

ACCOUNTS = ("taxable", "tax_deferred", "tax_free", "hsa")
# Owl's self-consistent loop settles to about this share of the objective...
LOOP_TOLERANCE = 1e-3
# Owl's absolute tolerance in dollars of its own objective (its ABS_TOL). On a
# maxBequest case that is the bequest; on a maxSpending case it is lifetime spending
# (`_owl_objective`), not first-year spending.
LOOP_ABS_TOLERANCE = 100.0
# Owl's defaults for the loop's relative tolerance and the solver's own gap
# (plan.py REL_TOL and GAP); relTol defaults to max(REL_TOL, gap / 300).
OWL_REL_TOL = 5e-5
OWL_GAP = 1e-4
# Owl's loop settles ("monotonic", "oscillatory") or stops at its best iterate with an
# error bar (oscillationRel): a cycle, stagnation or the iteration cap. These two have
# no error bar: an iteration could not be solved, or the loop never ran.
UNSETTLED = ("unsolvable iterate", "undefined", "")
# Stress tests for the three stress metrics, on the first paths of the bank.
EARLY_SHOCK = -0.05  # S&P 500, each of the first ten years
EARLY_YEARS = 10
INFLATION_SHOCK = 0.02  # every year
HEALTHCARE_SHOCK = 0.02  # medical prices above inflation


def _workers() -> int:
    return max(1, min(8, os.cpu_count() or 1))


class NotSettled(SolveFailed):
    """Owl's self-consistent loop stopped because an iteration could not be solved, or
    never ran. The plan it kept is not an optimum, so it is neither a figure nor proof
    of infeasibility. A loop that cycled, stagnated or reached its iteration cap is
    accepted, with the oscillation Owl measured added to the gap."""


@dataclass(frozen=True)
class Solved:
    plan: object  # owlplanner.Plan
    objective_value: float
    gap: float  # relative: the loop's precision on this objective


@dataclass(frozen=True)
class Need:
    """A maxBequest case's spending need, resolved under the base assumptions."""

    stated: float  # the case's netSpending, today's dollars a year
    judged_at: float  # what every path must fund: stated, or fundable when short
    fundable: float | None  # the most the plan can fund, when it was solved for
    objective: str  # what the recommended plan was solved for
    note: str | None
    optimum: Solved  # the recommended plan, settled under the base assumptions

    @property
    def short(self) -> bool:
        return self.judged_at < self.stated


def _owl_objective(plan, objective: str, options: dict) -> float:
    """Owl's own objective for maxSpending, in dollars: lifetime real spending,
    discounted by ``timePreference``, over the profile's first-year factor (Owl's
    objective vector and its scaling by 1 / xi_n[0]). A partial bequest weight would
    add to it, so leaving it out keeps the gap on the wide side."""
    if objective != "maxSpending":
        return float(plan.bequest)
    n = int(plan.N_n)
    rho = float(options.get("timePreference", 0.0) or 0.0) / 100.0
    discount = (1.0 / (1.0 + rho)) ** np.arange(n)
    lifetime = np.sum(discount * np.asarray(plan.g_n[:n]) / np.asarray(plan.gamma_n[:n]))
    return float(lifetime / plan.xi_n[0])


def _owl_solve(plan, objective: str, options: dict) -> None:
    """Owl raises ValueError for settings it cannot use together (for example a pin on
    a person noRothConversions excludes). That is a plan Owl cannot represent."""
    try:
        plan.solve(objective, options)
    except ValueError as error:
        raise CannotRepresent(f"Owl cannot solve this case: {error}") from None


class OwlCore:
    """Everything the two seams need for one case."""

    def __init__(self, case: OwlCase, version: str) -> None:
        self.case = case
        self.version = version
        self._target: float | None = None
        self._need: Need | None = None
        self._horizon: int | None = None

    # building and solving ----------------------------------------------------

    def build(self, scenario: ResolvedScenario):
        return self.case.build(scenario.assumptions)

    def first_year(self) -> int:
        """The year Owl plans start in: the pinned planning date's year (see clock)."""
        return clock.today().year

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
        merged = self._options(**options)
        _owl_solve(plan, objective, merged)
        if plan.caseStatus != "solved":
            raise SolveFailed(f"Owl status {plan.caseStatus!r}: {plan.solverMessage}")
        convergence = str(getattr(plan, "convergenceType", ""))
        if convergence in UNSETTLED:
            raise NotSettled(f"Owl's loop did not settle ({convergence!r})")
        value = self.objective_value(plan, objective)
        scale = _owl_objective(plan, objective, merged) if objective == "maxSpending" else value
        return Solved(plan, value, self.loop_gap(merged, scale, plan))

    @staticmethod
    def loop_gap(options: dict, owl_objective: float, plan=None) -> float:
        """The loop's stopping rule as a share of the objective. Owl stops when its own
        objective moves by at most max(absTol, relTol x objective), relTol defaulting to
        max(5e-5, gap / 300). ``owl_objective`` is that objective in dollars (for
        maxSpending, lifetime spending: `_owl_objective`). Never tighter than 0.1%, and
        widened by the oscillation Owl measured. A share of Owl's objective is the same
        share of first-year spending, since the spending profile fixes their ratio."""
        solver_gap = float(options.get("gap", OWL_GAP))
        relative = float(options.get("relTol", max(OWL_REL_TOL, solver_gap / 300)))
        absolute = float(options.get("absTol", LOOP_ABS_TOLERANCE))
        return max(
            LOOP_TOLERANCE,
            relative,
            solver_gap,
            absolute / max(1.0, abs(owl_objective)),
            float(getattr(plan, "oscillationRel", 0.0) or 0.0),
        )

    def settle(
        self,
        build: Callable[[], object],
        *,
        pins: Callable[[object], None] | None = None,
        whole: bool = False,
        objective: str | None = None,
        **options,
    ) -> Solved:
        """Solve, then solve again with the first solve's Roth conversions pinned in every
        year, and keep the better. Owl's loop can settle at different points depending on
        where it starts; the second solve starts elsewhere, and the spread between the
        two is added to the gap. A solve already pinned in every year (``whole``) has
        nothing left to re-plan, so it is solved once. ``objective`` and ``options``
        override the case's for both solves."""
        first = self.solve(build(), pins=pins, objective=objective, **options)
        if whole:
            return first
        own = self.strategy(first, "settled", "scenario_optimum", BASE)
        try:
            second = self.solve(
                build(),
                pins=self.pins(own, Carry(StrategyForm.SCHEDULE)),
                objective=objective,
                **options,
            )
        except SolveFailed:
            return first
        if second.objective_value > first.objective_value:
            best, other = second, first
        else:
            best, other = first, second
        spread = abs(best.objective_value - other.objective_value) / max(
            1.0, abs(best.objective_value)
        )
        return Solved(best.plan, best.objective_value, max(best.gap, spread))

    @staticmethod
    def objective_value(plan, objective: str) -> float:
        """maxSpending: first-year spending in today's dollars (Owl's ``g_n[0]``, the
        amount ``netSpending`` sets; not Owl's profile-neutral ``basis``). maxBequest:
        the after-tax bequest in today's dollars."""
        return float(plan.g_n[0] if objective == "maxSpending" else plan.bequest)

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
                f"in the planning year, {self.first_year()}. Re-run the plan."
            )
        whole = self.pinned_whole(strategy, carry)
        committed = None if whole else carry.committed_years
        excluded = self._excluded_from_conversions()

        def apply(plan) -> None:
            for i, name in enumerate(plan.inames):
                if name == excluded:
                    continue  # Owl holds their conversions at zero, and refuses a pin
                values = strategy.decisions.get(f"roth_conversion:{name}")
                if values is None:
                    raise SolveFailed(
                        f"strategy {strategy.label!r} has no Roth conversions for {name!r}"
                    )
                horizon = int(plan.horizons[i])
                values = tuple(values)[:horizon]
                if committed is None:
                    # Pinned whole: no conversion in years beyond the plan the strategy
                    # was built for (the extra years of a longer-life scenario).
                    values += (0.0,) * (horizon - len(values))
                    years = horizon
                else:
                    years = min(len(values), committed)
                plan.myRothX_in[i, :years] = values[:years]
                plan.rothXfixed_in[i, :years] = True

        return apply

    @staticmethod
    def pinned_whole(strategy: Strategy, carry: Carry) -> bool:
        """The plan as it stands is a standing rule, and a schedule is pinned as written:
        both pin every year's Roth conversions."""
        return strategy.source == "current" or carry.form is StrategyForm.SCHEDULE

    def _excluded_from_conversions(self) -> str | None:
        """The person ``noRothConversions`` names, unless ``swapRothConverters`` is set
        (Owl then ignores the exclusion)."""
        options = self.case.options
        excluded = options.get("noRothConversions")
        if excluded in (None, "none", "None") or float(options.get("swapRothConverters") or 0):
            return None
        return str(excluded)

    # the spending need -------------------------------------------------------

    def need(self) -> Need:
        """A maxBequest case's spending need, resolved once under the base assumptions
        (see "The need" above). Raises `SolveFailed` when Owl can neither fund the need
        nor find the most the plan can fund, `NotSettled` if the second solve did not
        settle."""
        if self.case.objective != "maxBequest":
            raise ValueError("only a maxBequest case states a spending need")
        if self._need is None:
            self._need = self._resolve_need()
        return self._need

    def _resolve_need(self) -> Need:
        stated = float(self.case.options["netSpending"]) * self.case.unit
        try:
            estate = self.settle(self.build_base)
        except SolveFailed as error:
            at_need = str(error)
        else:
            return Need(stated, stated, None, "maxBequest", None, estate)
        try:
            spending = self.settle(
                self.build_base, objective="maxSpending", **self._spending_options()
            )
        except SolveFailed as error:
            # Keep the second failure's kind: a loop that did not settle is not proof
            # that the plan is infeasible, and callers tell the two apart.
            raise type(error)(
                f"Owl cannot fund the stated need ({at_need}) or find the most the plan "
                f"can fund ({error})"
            ) from None
        fundable = spending.objective_value
        # A shortfall within the solve's own precision (its gap) is not evidence that
        # the need cannot be funded, so the need still counts as funded.
        if fundable < stated * (1 - spending.gap):
            note = (
                f"the plan cannot fund the stated need under the base assumptions "
                f"({at_need}); it is judged at the most it can fund"
            )
            return Need(stated, fundable, fundable, "maxSpending", note, spending)
        if fundable < stated:
            note = (
                f"Owl could not settle the largest estate at the stated need ({at_need}); "
                f"the plan that spends the most falls short of the need by "
                f"{1 - fundable / stated:.3%}, within the solve's precision of "
                f"{spending.gap:.3%}, so the need counts as funded and that plan is "
                f"recommended"
            )
        else:
            note = (
                f"Owl could not settle the largest estate at the stated need ({at_need}); "
                f"the plan that spends the most funds the need, so it is recommended"
            )
        return Need(stated, stated, fundable, "maxSpending", note, spending)

    def optimum_objective(self) -> tuple[str | None, dict]:
        """The objective and options every optimum of this plan is solved with, in any
        scenario: the plan's own (None, no options), or the most it can spend when its
        need fell back to that under the base assumptions (see "The need")."""
        if self.case.objective == "maxBequest" and self.need().objective == "maxSpending":
            return "maxSpending", self._spending_options()
        return None, {}

    def target(self) -> float:
        """The spending need a path must fund, in today's dollars per year."""
        if self._target is None:
            if self.case.objective == "maxBequest":
                self._target = self.need().judged_at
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
        _owl_solve(plan, objective, self._options(**options))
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
