"""One Owl case: deterministic solves, strategies, and the replay of each plan.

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
  settling found (about 0.6% on a couple's case), which is why Owl's scenario
  optimizer is not ``exact``. A loop that stopped because an iteration could not be
  solved is a failed solve (`NotSettled`), not an optimum.
- **Spending** is first-year spending in today's dollars (Owl's ``g_n[0]``), the amount
  ``netSpending`` sets. Owl's ``basis`` is a different, profile-neutral figure: the
  two differ by about 8% on Owl's default "smile" spending profile.
- **The strategy.** Owl's decisions per year: Roth conversions and withdrawals by
  person and account, in nominal dollars, year 0 being the current calendar year.
  Owl can pin Roth conversions but not withdrawals, so a committed decision is a
  Roth conversion. The base plan as it stands is "no conversions in any year".
- **Simulate** replays each plan on every market path by a fixed rule (`replay`); Owl
  solves nothing per path, so no figure uses hindsight. The optimized plan, or any
  strategy this engine solved, is replayed by V0h, "shares with guardrails": each year
  it draws and converts the solved plan's shares of the path's balances, with the RMD
  as a floor, ordinary income held to the plan's level, and any shortfall topped up
  from taxable, pre-tax, HSA and Roth last (from 65, the HSA only within the year's
  medical costs before Roth; below). The plan's level is the ordinary income of
  its own flows by the exact formulas, taxable Social Security by IRS Pub. 915 on them
  (since 2026-12-09; before, the value Owl's last solve charged). Before the HSA holder
  turns 65 the HSA pays at most the year's medical costs, as Owl caps it. From the year
  they turn 65 (since MVP1 step 2b) it pays for anything: the plan's own share still
  stays within the year's medical costs, but the top-up may draw all of it, the part
  beyond the year's medical costs only after Roth (since 2026-12-10), and each year
  draws at least the HSA's balance beyond what the later years' medical costs will use
  (Medicare with no IRMAA surcharge, at the year's price level), over the plan years
  left, so the HSA keeps what later medical costs will draw from it tax-free and is
  empty at the plan's end (since 2026-12-09; before, the whole balance over the years left). The
  part of a year's draw above its medical costs is taxed as ordinary income. The base
  plan as it stands is replayed by B0h, the fixed order: no conversion, the RMD, then
  taxable, pre-tax beyond the RMD, Roth, and the HSA last. Before the holder turns 65
  the HSA pays at most the year's medical costs; from that year (since 2026-12-09; it
  was capped in every year) it pays for anything, taxed above the medical costs as in
  the optimized plan's rule, with no floor. The replay needs the solved Owl plan behind a
  strategy, not only its decisions, so the core keeps every plan it solved for a
  strategy by the strategy's fingerprint; it can carry nothing else
  (`CannotRepresent`). The case's inputs (taxes, Social
  Security, medical prices, starting balances) come from the scenario simulated, read
  as Owl's solve reads them: balances on 1 January (on each path, taken back from the
  start date at that path's own first-year return, as Owl's Monte Carlo does), Social
  Security after the earnings test. The decisions come from the strategy's own solve.
  Before the holder is 59 1/2, both rules keep Roth draws within Owl's limit. A case the
  replay does not cover is refused (`replay.gate`, `OutOfScope` with a note for the
  advisor) at the first simulation, before that simulation solves anything. A run
  simulates the base plan first, so it hands such a case off before any solve; the
  counterfactual tools solve first and stop at their first simulation.
  The simulator's form is the rule form (`StrategyForm.RULE`), recorded on every
  figure.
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
- **Success.** A path succeeds when the replay funds the spending need in every year:
  the resolved need (above) for a maxBequest case, or for a maxSpending case the base
  plan's maximum first-year spending under the base assumptions. A shortfall within
  the solve's precision on spending counts as funded (`OwlCore.success_tolerance`): a
  path the replay fails at the need is replayed again at the need less that share,
  and is funded ("rescued") if that replay funds every year. The share is 0.1% when
  the need's plan is the largest estate, since that solve holds spending at the need
  and its gap is on the estate; it is the solve's gap, at least 0.1%, when the plan
  was solved for the most it can spend. The three stresses use the same test. The
  unfunded rate stays zero on the replay (owner, 2026-12-11), so no packet carries it;
  the share of paths on which a planned draw met an empty account is reported beside it
  (`PathOutcomes.empty_account_draws`) and monitored in the logs.
- **Yearly rows** (`OwlCore.yearly`, since MVP1 step 3). Each plan the single run
  simulates also gets its years on its mean path: the single path on which every year
  earns the base assumptions' average rates, the rates the plan was solved at. It is
  replayed there by its own rule (B0h for the base plan, V0h for the optimized one), at
  the target, under the base assumptions, so both plans' years are measured on the same
  path with the same tax formulas (the two rules also differ in when the HSA is drawn:
  see `contracts.TaxYear`): what each year spends, draws, converts and pays in
  tax, with that year's brackets, what one more dollar of conversion would cost, and
  the end-of-year balances. They are the replay's figures, not Owl's: on the mean path
  the replay's draws and income cap can differ from Owl's plan, and its taxes are the
  exact formulas on the replay's own flows, where Owl's are its last linear program's
  (``benchmark/mvp1/tax_check.md`` measures both). Each row also says whether its
  year is funded within the success tolerance (see Success, above), and the same replay gives the
  estate the plan ends with there, before and after heirs' tax (`OwlCore.mean_path`,
  since replay5). The counterfactual tools' results carry no rows.
- **Pins.** A strategy pinned whole (the plan as it stands, or a schedule) holds no
  conversion in years beyond the plan it was built for, such as the extra years of a
  longer-life scenario. A person ``noRothConversions`` excludes is never pinned: Owl
  holds their conversions at zero itself, and refuses a pin on them. Pins serve the
  optimizer's solves only; the replay pins nothing.
"""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from ...contracts import MeanPathEstate, TaxYear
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
from . import clock, market, replay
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


@dataclass(frozen=True)
class MeanPathResult:
    """A strategy on its mean path: its years and the estate it ends with there."""

    rows: tuple[TaxYear, ...]
    estate: MeanPathEstate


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

    # The income cap's target for a strategy this engine solved (`replay.plan_inputs`):
    # the exact ordinary income of its own flows. "owl", Owl's charged value, only lets
    # the tests that compare with the replay study run under the study's settings.
    income_target = "exact"

    def __init__(self, case: OwlCase, version: str) -> None:
        self.case = case
        self.version = version
        self._target: float | None = None
        self._target_gap: float | None = None
        self._need: Need | None = None
        self._optimum: Solved | None = None
        self._horizon: int | None = None
        # Every plan solved for a strategy, by the strategy's fingerprint: the replay
        # reads the solved plan, not only the decisions.
        self._solved: dict[str, Solved] = {}
        # The replay's inputs: the case under each scenario, the plan of each strategy.
        self._cases: dict[tuple, replay.CaseInputs] = {}
        self._plans: dict[str, replay.PlanInputs] = {}
        # Each strategy's years and estate on its mean path (`mean_path`), by
        # fingerprint.
        self._mean_paths: dict[str, MeanPathResult] = {}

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
        widened by the oscillation Owl measured. For maxSpending, a share of Owl's
        objective is the same share of first-year spending, since the spending profile
        fixes their ratio. For maxBequest it is a share of the estate, not of spending."""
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
        own = self.strategy(first, "settled", "scenario_optimum", BASE, register=False)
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

    def strategy(
        self,
        solved: Solved,
        label: str,
        source: str,
        built_under: str,
        *,
        register: bool = True,
    ) -> Strategy:
        """The strategy of a solved plan. Unless ``register`` is False, the solved plan is
        kept under the strategy's fingerprint, so the replay can carry the strategy."""
        plan = solved.plan
        n = int(plan.N_n)
        decisions: dict[str, tuple[float, ...]] = {}
        for i, name in enumerate(plan.inames):
            decisions[f"roth_conversion:{name}"] = tuple(float(v) for v in plan.x_in[i, :n])
            for j, account in enumerate(ACCOUNTS):
                decisions[f"withdrawal:{account}:{name}"] = tuple(
                    float(v) for v in plan.w_ijn[i, j, :n]
                )
        strategy = Strategy(label, source, decisions, built_under, first_year=int(plan.year_n[0]))
        if register:
            self._solved.setdefault(strategy.fingerprint, solved)
        return strategy

    def as_it_stands(self) -> Strategy:
        """The base plan as it stands: no Roth conversion in any year."""
        n = self.horizon()
        decisions = {f"roth_conversion:{name}": (0.0,) * n for name in self.case.names}
        return Strategy(
            "Plan as it stands", "current", decisions, BASE, first_year=self.first_year()
        )

    def build_base(self):
        return self.case.build(market.owl_library().resolve(BASE).assumptions)

    def check_first_year(self, strategy: Strategy) -> None:
        """A strategy dated to another year than the planning year is refused."""
        if strategy.first_year is not None and strategy.first_year != self.first_year():
            raise CannotRepresent(
                f"strategy {strategy.label!r} starts in {strategy.first_year}; Owl plans start "
                f"in the planning year, {self.first_year()}. Re-run the plan."
            )

    def pins(self, strategy: Strategy, carry: Carry) -> Callable[[object], None]:
        """Pin the strategy's committed Roth conversions. A strategy of the plan as it
        stands is a standing rule, so it is pinned in every year."""
        self.check_first_year(strategy)
        if carry.form is StrategyForm.RULE:
            raise CannotRepresent(
                "Owl's optimizer pins a strategy's Roth conversions; it cannot carry a "
                "strategy as a rule (the replay simulator does)"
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

    def optimum(self) -> Solved:
        """The recommended plan under the base assumptions, solved once: the need's plan
        for a maxBequest case (see "The need"), otherwise the settled optimum of the
        case's own objective. Its strategy is registered for the replay."""
        if self.case.objective == "maxBequest":
            solved = self.need().optimum
        else:
            if self._optimum is None:
                self._optimum = self.settle(self.build_base)
            solved = self._optimum
        self.strategy(solved, "Recommended", "recommended", BASE)
        return solved

    def target(self) -> float:
        """The spending need a path must fund, in today's dollars per year."""
        if self._target is None:
            if self.case.objective == "maxBequest":
                need = self.need()
                # The estate solve holds spending at the need, so its gap is on the
                # estate, not on spending: the loop's precision on spending is the floor.
                # A plan solved for the most it can spend has its gap on spending.
                gap = need.optimum.gap if need.objective == "maxSpending" else LOOP_TOLERANCE
                self._target, self._target_gap = need.judged_at, gap
            else:
                base = self.build_base()
                solved = self.solve(
                    base, pins=self.pins(self.as_it_stands(), Carry(StrategyForm.SCHEDULE))
                )
                self._target, self._target_gap = solved.objective_value, solved.gap
        return self._target

    def success_tolerance(self) -> float:
        """The share of the target a path may miss in a year and still count as funded:
        the precision on spending of the solve the target came from, at least 0.1%. For
        a maxBequest case whose need's plan is the largest estate, 0.1%: that solve
        holds spending at the need, and its gap is on the estate. For one solved for
        the most it can spend, that solve's gap; for a maxSpending case, the gap of the
        target's own solve."""
        self.target()
        assert self._target_gap is not None
        return max(LOOP_TOLERANCE, self._target_gap)

    def _spending_options(self) -> dict:
        """A maxBequest case solved for the most it can spend: no bequest, no need."""
        return {"bequest": 0, "netSpending": None, "withSSAges": None}

    # the replay --------------------------------------------------------------

    def case_inputs(self, scenario: ResolvedScenario) -> replay.CaseInputs:
        """The case under a scenario, as the replay reads it, from Owl's build of that
        scenario (no solve). Refuses what the replay does not cover (`replay.gate`),
        including a scenario that changes how long the plan runs."""
        key = tuple(sorted(scenario.assumptions.items()))
        case = self._cases.get(key)
        if case is None:
            case = replay.case_inputs(self.build(scenario), horizon=self.horizon())
            self._cases[key] = case
        return case

    def solved_for(self, strategy: Strategy) -> Solved:
        """The solved plan behind a strategy this engine built. A core that was rebuilt
        has lost its earlier solves; the base optimum is solved again, and the strategy
        is carried if it is that one."""
        solved = self._solved.get(strategy.fingerprint)
        if solved is None:
            self.optimum()
            solved = self._solved.get(strategy.fingerprint)
        if solved is None:
            raise CannotRepresent("the replay can carry only a strategy this engine solved")
        return solved

    def plan_inputs(self, strategy: Strategy) -> replay.PlanInputs | None:
        """The strategy's decisions as the replay reads them; None for the plan as it
        stands, which the replay runs by the fixed order and which plans no draw."""
        if strategy.source == "current":
            if any(round(float(v), 2) for values in strategy.decisions.values() for v in values):
                raise CannotRepresent(
                    f"strategy {strategy.label!r} is the plan as it stands with Roth "
                    "conversions; the replay runs the plan as it stands with none"
                )
            return None
        key = strategy.fingerprint
        plan = self._plans.get(key)
        if plan is None:
            plan = replay.plan_inputs(
                self.solved_for(strategy).plan, income_target=self.income_target
            )
            self._plans[key] = plan
        return plan

    def simulate(
        self, strategy: Strategy, scenario: ResolvedScenario, bank: ShockBank, carry: Carry
    ) -> PathOutcomes:
        """The strategy replayed on every path of the bank under the scenario (see
        "Simulate"). ``carry`` must be the rule form: the replay carries a strategy as
        its rule, not as a schedule or a commitment."""
        outcome = self.outcome(strategy, scenario, bank, carry)
        return self.path_outcomes(outcome, strategy, scenario, bank)

    def outcome(
        self,
        strategy: Strategy,
        scenario: ResolvedScenario,
        bank: ShockBank,
        carry: Carry,
        *,
        trace: bool = False,
    ) -> replay.Outcome:
        """`simulate`'s replay outcome itself: the figures and each path's results. With
        ``trace`` it also keeps each path's tax to date and savings (`replay.Outcome`),
        which change no figure."""
        if carry.form is not StrategyForm.RULE:
            raise ValueError(f"the replay carries a strategy as a rule, not as {carry.key}")
        self.check_first_year(strategy)
        # The coverage checks come before any solve, so a plan the replay does not cover
        # is handed off at once.
        case = self.case_inputs(scenario)
        target = self.target()
        tolerance = self.success_tolerance()
        plan = self.plan_inputs(strategy)
        rates = market.paths(scenario, bank, case.N)
        outcome = replay.simulate(
            case, plan, target=target, rates=rates, tolerance=tolerance, trace=trace
        )
        missing = set(METRICS) - set(outcome.figures)
        assert not missing, missing
        return outcome

    @staticmethod
    def path_outcomes(
        outcome: replay.Outcome, strategy: Strategy, scenario: ResolvedScenario, bank: ShockBank
    ) -> PathOutcomes:
        """The counterfactual tools' `PathOutcomes` of a replay outcome."""
        return PathOutcomes(
            scenario_id=scenario.scenario_id,
            strategy_fingerprint=strategy.fingerprint,
            bank=bank.fingerprint,
            draw_mode=scenario.draw_mode,
            # Per-path sustainable spending is left out: funded paths stop at the target
            # (replay.rule.spending_v), so it cannot be paired path by path.
            per_path={
                "success": outcome.success,
                "rescued": outcome.rescued,
                "shortfall": outcome.shortfall,
                "net_to_heirs": outcome.heirs,
            },
            per_path_better={"shortfall": "lower", "net_to_heirs": "higher"},
            figures=dict(outcome.figures),
            unfunded_rate=0.0,
            empty_account_draws=dict(outcome.empty_account_draws),
        )

    def yearly(self, strategy: Strategy) -> tuple[TaxYear, ...]:
        """The strategy's years on its mean path (see "Yearly rows"): replayed by its own
        rule under the base assumptions, at the target, on the single path of the rates
        the plan was solved at. Kept by strategy: they do not depend on the market set.
        Each row says whether its year is funded within the success tolerance."""
        return self.mean_path(strategy).rows

    def mean_path(self, strategy: Strategy) -> MeanPathResult:
        """`yearly`'s rows and the estate the strategy ends with on the same mean path,
        before and after heirs' tax (since replay5). Kept by strategy."""
        found = self._mean_paths.get(strategy.fingerprint)
        if found is None:
            self.check_first_year(strategy)
            case = self.case_inputs(market.replay_library().resolve(BASE))
            target = self.target()
            plan = self.plan_inputs(strategy)
            mean = replay.mean_path(case, plan, target=target, tolerance=self.success_tolerance())
            found = MeanPathResult(
                rows=tuple(TaxYear(**row) for row in mean.rows),
                estate=MeanPathEstate(
                    before_heirs_tax=mean.estate_before_heirs_tax,
                    after_heirs_tax=mean.estate_after_heirs_tax,
                ),
            )
            self._mean_paths[strategy.fingerprint] = found
        return found
