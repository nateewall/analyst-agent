"""Engine results and run records. Every figure carries the ID of the run behind it."""

from typing import Literal

from pydantic import Field

from .common import Frozen
from .weaknesses import WeaknessMeasure

Subject = Literal["base", "optimized"]


class YearCashflow(Frozen):
    age: int
    contribution: float
    conversion: float
    withdrawal: float


class SpendingNeed(Frozen):
    """The spending need a plan's figures are judged at, when the plan states one.

    ``stated`` is the plan's need, in today's dollars a year. ``judged_at`` is what
    every simulated path must fund, for the base plan and the optimized one alike: the
    stated need, or, when the engine finds the plan cannot fund it under its base
    assumptions (``short``), the most it can (``fundable``). ``fundable`` is None when
    the engine did not need to solve for it. ``note`` says how the need was resolved
    when it was not simply funded.
    """

    stated: float
    judged_at: float
    short: bool
    fundable: float | None = None
    note: str | None = None


class OptimizeResult(Frozen):
    """The optimizer's recommendation: a strategy of yearly cashflows.

    ``yearly`` is for reading: totals by age. ``decisions`` is the strategy itself, as
    the engine would apply it again: each named decision (for example
    ``roth_conversion:Ann``) has one value per plan year, year 0 being the plan's first
    year, in nominal dollars. The counterfactual tools carry a strategy into a scenario
    through ``decisions`` (`counterfactual.strategy_from_optimize`).

    ``objective`` is what the strategy was solved for, which can differ from the plan's
    own objective: a plan that cannot fund its stated need is solved for the most it
    can spend (``need``).
    """

    strategy_id: str
    plan_id: str
    yearly: tuple[YearCashflow, ...]
    objective: str
    objective_value: float
    binding_constraints: tuple[str, ...] = ()
    decisions: dict[str, tuple[float, ...]] = Field(default_factory=dict)
    # Calendar year of decisions[...][0], when the engine dates its plans.
    first_year: int | None = None
    # The spending need the figures are judged at, when the plan states one.
    need: SpendingNeed | None = None


class TaxYear(Frozen):
    """One year of a plan on its mean path: what it spends, draws, converts and pays.

    The mean path is the single market path on which every year earns the average
    returns and inflation the plan was solved at. A simulator that computes it replays
    each plan there by the same rule as on its simulated paths, so both plans' years are
    measured on the same path with the same tax formulas. Each plan keeps its own rule,
    though (for Owl, the replay: B0h for the base plan, V0h for the optimized one). The
    two rules share the HSA's access from 65: before the year its holder turns 65 the
    HSA pays at most the year's medical costs, and from that year it pays for anything,
    the part above the year's medical costs taxed as ordinary income. They differ in
    when the HSA is drawn: the base plan's fixed order draws it last, only once the
    other accounts are empty, while the optimized plan's rule also draws each year from
    65 at least an even share of the balance beyond what later years' medical costs will
    use, so its HSA ends the plan empty. So a base-plan year before 65 can be unfunded
    with money left in the HSA (``hsa_balance``), and a base plan can end with money in
    it.

    Dollar amounts are in today's dollars, rounded to the cent: a year's flows are
    divided by that year's price level on the mean path (``price_index``; multiply by
    it for the year's own dollars), end-of-year balances by the next year's.

    - When: ``year`` (calendar), ``plan_year`` (0 for the first), ``ages`` (one per
      person, the calendar year less their birth year; None once they have died in the
      plan) and ``price_index`` (the year's price level on the mean path, 1 in the
      plan's first year, whose dollars are today's dollars).
    - Spending: ``need`` (what the year must fund), ``spending`` (what it funded) and
      ``funded`` (whether spending met the need, within the simulator's own precision;
      not the looser tolerance a simulated path is judged by, so a year can show as
      unfunded on a path that counts as funded). ``funded_within_tolerance`` says
      whether the year's spending reached the need less that tolerance. It is the
      row's own test, not the path's: a path is judged on a replay of its own at the
      lowered need. It is true wherever ``funded`` is, and None from a simulator that
      does not judge it.
    - Income and draws: gross ``social_security``, ``other_income`` (other income the
      plan states, such as royalties; the Owl replay hands off plans with pensions or
      annuities), the year's required minimum distribution (``rmd``),
      ``pretax_withdrawal`` (the RMD included), ``roth_conversion``,
      ``taxable_withdrawal``, ``roth_withdrawal``, ``hsa_withdrawal`` and, of it,
      ``hsa_taxable`` (the part above the year's medical costs, taxed as ordinary income;
      0 before the year the HSA's holder turns 65), and ``taxable_deposit`` (surplus put
      into the taxable account).
    - Investment income: ``interest`` (ordinary: bonds, notes and cash) and
      ``dividends_and_gains`` (dividends and capital gains, taxed at their own rates).
    - Federal income: ``taxable_social_security``, ``ordinary_income`` (before the
      deduction, taxable Social Security and ``hsa_taxable`` included),
      ``deduction_available`` (the standard deduction with any senior deduction left
      after its phase-out), ``deduction`` (the part ordinary income used),
      ``taxable_income`` (ordinary income less the deduction, never below 0) and
      ``magi`` (ordinary income plus dividends and gains).
    - Taxes: ``federal_tax`` (on taxable income at the ordinary rates),
      ``capital_gains_tax``, ``niit`` (the 3.8% net investment income tax), ``penalty``
      (10% on pre-tax draws before 59 1/2), ``state_tax`` and ``total_tax`` (those five).
      Medicare premiums are apart: ``medicare_premiums`` (the Part B premium and any
      Part B and Part D IRMAA surcharges; no Part D plan premium), ``irmaa_surcharge``
      (the premiums above the no-surcharge premium) and ``irmaa_tier`` (0 for none), set
      by MAGI two years earlier.
    - Brackets, in taxable-income dollars: ``bracket_rates`` and ``bracket_tops`` are
      that year's federal ordinary schedule (the top of each bracket; None for the open
      top bracket); ``marginal_rate`` is the schedule's rate on the next dollar of
      taxable income and ``bracket_room`` how much more taxable income fits in its
      bracket (None in the top bracket). Taxable income at a bracket's top, to the
      cent, is in the next bracket: the next dollar pays its rate.
    - The next dollar of income, in income dollars. A dollar more of pre-tax income is
      not always a dollar more of taxable income: while ordinary income is below the
      deduction it adds none, while Social Security is being phased into taxable income
      each dollar also makes up to $0.85 of benefits taxable (up to $1.85 of ordinary
      income), and while the senior deduction phases out each dollar also takes 6 cents
      of it a person. So ``effective_marginal_rate`` is the federal income tax
      (ordinary rates, capital gains pushed out of a lower rate, and NIIT) on one more
      dollar of Roth conversion, every other flow as the year had it, per dollar;
      ``state_marginal_rate`` is the state tax on that dollar, per dollar; and
      ``conversion_room`` is the Roth conversion beyond the year's that brings taxable
      income to the top of ``marginal_rate``'s bracket (None in the top bracket; while
      taxable income is 0 it includes the deduction left; it can be more than the
      pre-tax account holds). Medicare premiums are not in them (a year's MAGI sets the
      premiums two years later). A pre-tax draw is taxed as a conversion is, but before
      59 1/2 it also pays the 10% penalty, and a state may treat the two differently.
    - Balances at the end of the year: ``taxable_balance``, ``tax_deferred_balance``,
      ``roth_balance`` and ``hsa_balance``.
    - For years with someone still working, which no simulator fills yet (None):
      ``wages`` and ``contributions`` (to the plan's accounts, all kinds), and
      ``pretax_penalty_applies`` (whether a pre-tax withdrawal that year would pay the
      early-withdrawal penalty).
    """

    year: int
    plan_year: int
    ages: tuple[int | None, ...]
    price_index: float
    need: float
    spending: float
    funded: bool
    social_security: float
    other_income: float
    rmd: float
    pretax_withdrawal: float
    roth_conversion: float
    taxable_withdrawal: float
    roth_withdrawal: float
    hsa_withdrawal: float
    hsa_taxable: float
    taxable_deposit: float
    interest: float
    dividends_and_gains: float
    taxable_social_security: float
    ordinary_income: float
    deduction_available: float
    deduction: float
    taxable_income: float
    magi: float
    federal_tax: float
    capital_gains_tax: float
    niit: float
    penalty: float
    state_tax: float
    total_tax: float
    medicare_premiums: float
    irmaa_surcharge: float
    irmaa_tier: int
    marginal_rate: float
    bracket_rates: tuple[float, ...]
    bracket_tops: tuple[float | None, ...]
    bracket_room: float | None
    effective_marginal_rate: float
    state_marginal_rate: float
    conversion_room: float | None
    taxable_balance: float
    tax_deferred_balance: float
    roth_balance: float
    hsa_balance: float
    funded_within_tolerance: bool | None = None
    wages: float | None = None
    contributions: float | None = None
    pretax_penalty_applies: bool | None = None


class SimulatedPaths(Frozen):
    """What each simulated path did, in the market set's path order.

    ``first_short_plan_year`` is the plan year (0 for the first) in which the path first
    fell short of the need, or None when the path counts as funded, including a path
    funded only within the simulator's tolerance. ``shortfall`` is the share of the need
    the path would have to cut to be funded (0 on a funded path). On the first
    ``stress_paths`` paths, ``stress_funded`` says whether the path is funded under each
    stress the simulator applies (for Owl: ``healthcare``, ``early`` and ``inflation``).

    They reproduce the simulator's own metrics by the definitions it states: for Owl,
    the probability of success is the share of paths with no short year, the shortfall
    severity is the median ``shortfall`` over failing paths, and each stress risk is the
    unstressed funded share on the stress paths less the stressed one.
    """

    first_short_plan_year: tuple[int | None, ...]
    shortfall: tuple[float, ...]
    stress_paths: int = 0
    stress_funded: dict[str, tuple[bool, ...]] = Field(default_factory=dict)


class MeanPathEstate(Frozen):
    """The estate a plan ends with on its mean path, in today's dollars to the cent:
    ``before_heirs_tax`` (the balances after the last year, the same as the last
    `TaxYear`'s four) and ``after_heirs_tax`` (what heirs keep once the simulator has
    taxed the balances heirs pay income tax on). The two differ by the heirs' tax to the
    cent: never is ``after_heirs_tax`` the larger, and they are equal when heirs owe
    nothing."""

    before_heirs_tax: float
    after_heirs_tax: float


class SimulateResult(Frozen):
    """How a strategy holds up on one market set.

    ``metrics`` holds at least every metric in `placeholders.METRICS`, keyed by name.
    ``strategy_id`` is None when the base plan was simulated as it stands.
    ``empty_account_draws`` is the share of paths on which a planned draw met an empty
    account, by kind of draw and "any", from a simulator that plans draws and tracks
    it (the Owl replay); it is logged, not reported. Empty otherwise.
    ``yearly`` is the plan's years on its mean path (the average-return path the plan
    was solved at; see `TaxYear`), from a simulator that computes them (the Owl replay),
    one row a year from the plan's first; empty otherwise. They do not depend on the
    market set.
    ``paths`` is what each simulated path did (`SimulatedPaths`) and ``estate`` the
    estate on the mean path (`MeanPathEstate`), from a simulator that reports them (the
    Owl replay); None otherwise.
    All three are logged, and the comparison's cashflow phases are built from them
    (`analyst_agent.phases`); since build step 6 packet 2 words those phases for the
    model and the code-written reply.
    """

    plan_id: str
    strategy_id: str | None
    metrics: dict[str, float]
    # How often a planned withdrawal or conversion could not be funded as planned.
    unfunded_rate: float = 0.0
    empty_account_draws: dict[str, float] = Field(default_factory=dict)
    yearly: tuple[TaxYear, ...] = ()
    paths: SimulatedPaths | None = None
    estate: MeanPathEstate | None = None


class RunRecord(Frozen):
    """One engine run or one weakness evaluation, as the harness recorded it."""

    run_id: str
    kind: Literal["optimize", "simulate", "weakness"]
    subject: Subject
    plan_id: str
    input_hash: str
    # The engine build, or the weakness library version.
    version: str
    market_set: str | None = None
    seed: int | None = None
    optimize: OptimizeResult | None = None
    simulate: SimulateResult | None = None
    weaknesses: tuple[WeaknessMeasure, ...] = Field(default_factory=tuple)


class Figure(Frozen):
    """One number in a claim, tied to the run that produced it."""

    name: str
    value: float
    unit: str
    display: str
    run_id: str
