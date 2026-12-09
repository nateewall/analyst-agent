"""What the replay reads from Owl: the case's inputs, the plan's decisions, and the taxes.

Ported from the replay study, ``benchmark/owl_replay/married/rules/replay_base.py``
(rules revision 2026-12-06b), which runs one person and couples with all the money on
one spouse on the same code. The arithmetic is copied in the same order, so results
are bit for bit the study's on the same inputs.

The study built one `Params` from one solved plan. Here it comes from two parts:

- `CaseInputs`, from the case built under the scenario being simulated, before any
  solve: tax tables, Social Security, the medical price factor, RMD factors, asset
  allocation, the spending profile, Medicare months, state tax schedules, starting
  balances. A scenario changes these, so they always come from that scenario's build.
  Two of them Owl only settles when it solves, so they are read as the solve reads
  them: the starting balances on 1 January (`jan1_balances`) and the Social Security
  streams after the earnings test (`social_security`).
- `PlanInputs`, from the strategy's own solved plan: its Roth conversions, withdrawals,
  start-of-year balances, expected rates and price path, who holds the money in each
  year, and the income cap's target, the ordinary income of its flows under the exact
  formulas (`plan_inputs`, `on_owl_flows`). The fixed-order base plan has none of these
  (`base_plan_inputs`).

Owl's own tables come from its functions evaluated at a price level of 1 (and 2 for a
state's schedule, to split the constant part from the indexed part). The arithmetic
Owl only does inside its linear program (bracket filling, capital gains stacked on
the unused deduction, Medicare premiums with IRMAA two years back) is re-implemented
in `year_taxes`, following Owl's rows. All money is in dollars, nominal on the path
unless named real. The planning year is the plan's own first year, never the clock.
"""

import copy
import dataclasses
from dataclasses import dataclass

import numpy as np

# A person holding at most this many dollars (nominal) is not a holder.
HOLDER_TOL = 10.0
# States that do not recognize HSAs: they tax what goes in and what it earns as it earns
# it, so a withdrawal is not state income there. Owl models neither (MVP1 step 2b).
HSA_NONCONFORMING_STATES = ("CA", "NJ")
# What `year_taxes` returns, in its order, and what its ``detail`` records.
TAX_PARTS = (
    "federal",  # ordinary brackets
    "capital_gains",
    "niit",
    "penalty",  # 10% on pre-tax draws before 59 1/2
    "state",
    "medicare",  # the Part B premium with any Part B and D IRMAA surcharge
    "gains",  # dividends and capital gains (Owl's Q_n)
    "taxable_ss",
)
TAX_RECORDED = (
    "interest",  # ordinary investment income
    "ordinary",  # ordinary income before the deduction, taxable Social Security included
    "sigma",  # the federal deduction available: standard and senior
    "deduction",  # the part of it used
    "taxable",  # taxable income
    "magi",
    "irmaa_tier",  # 0 for none
    "medicare_base",  # the premiums at tier 0
)
TAX_DETAIL = TAX_PARTS + TAX_RECORDED
# The income cap's target for a plan Owl solved (`plan_inputs`). "exact", the engine's
# since 2026-12-09: the ordinary income of the plan's own flows under the exact formulas.
# "owl": what Owl's last linear program charged, kept only for the replay study's goldens.
INCOME_TARGETS = ("exact", "owl")


@dataclass(frozen=True, eq=False)
class CaseInputs:
    """The case under one scenario, read from a built Owl plan before any solve.

    Arrays by person (``_i``) are kept whole, because which person's row applies in a
    year depends on who holds the money, and that comes from the plan.
    """

    N: int  # plan years
    people: int
    year0: int  # the plan's first calendar year
    alpha_i: np.ndarray  # (people, 4 accounts, 4 classes, N) asset allocation
    mu: float  # dividend rate
    nu: float  # heirs' tax rate on tax-deferred money
    n595_i: np.ndarray  # (people,) first plan year past age 59 1/2
    # (people,) the plan year each person turns 65, by Owl's convention for 59 1/2 (the
    # year the age is reached counts whole); 0 for someone 65 or older at the start.
    n65_i: np.ndarray
    rho_i: np.ndarray  # (people, N) RMD factor; for a couple, 0 where Owl writes no RMD
    zeta: np.ndarray  # (N,) household Social Security, today's dollars
    xi: np.ndarray  # (N,) spending profile
    sigma_unit: np.ndarray  # (N,) federal standard deduction at a price level of 1
    bonus_count: np.ndarray  # (N,) people the senior deduction counts
    bonus_thr: np.ndarray  # (N,) its phase-out threshold
    theta: np.ndarray  # (7, N) federal rates
    delta_unit: np.ndarray  # (7, N) federal bracket widths at a price level of 1
    cg_unit: np.ndarray  # (N, 2) capital-gains 15% and 20% thresholds at a price level of 1
    niit_thr: np.ndarray  # (N,)
    ss_lo: np.ndarray  # (N,) Social Security taxability thresholds
    ss_hi: np.ndarray
    # State tax, each item as a + b * (price level - 1)
    st_theta: np.ndarray
    st_delta_a: np.ndarray
    st_delta_b: np.ndarray
    st_sigma_a: np.ndarray
    st_sigma_b: np.ndarray
    st_credit_a: np.ndarray
    st_credit_b: np.ndarray
    st_re_a_i: np.ndarray  # (people, N) retirement-income exemption cap by person
    st_re_b_i: np.ndarray
    st_tax_ss: np.ndarray
    st_conv: np.ndarray
    st_fed_sd: np.ndarray
    st_bonus: np.ndarray
    has_state: bool
    # (N,) whether the year's state taxes an HSA draw the IRS taxes (`year_taxes`):
    # False in a year with no state or in a state that does not recognize HSAs.
    st_hsa_income: np.ndarray
    # Medicare
    med_frac: np.ndarray  # (N,) years of coverage in the household (months / 12)
    med_excess: np.ndarray  # (N,) medical price factor over inflation, (1 + excess)^n
    med_status: np.ndarray  # (N,) IRMAA table: single or joint
    fees_b: np.ndarray
    fees_d: np.ndarray
    nfrozen: int  # plan year after which IRMAA's top tier is indexed
    irmaa_brackets: np.ndarray  # Owl's IRMAA thresholds, by table
    senior_bonus: float  # Owl's senior deduction and its phase-out rate
    senior_phaseout: float
    niit_rate: float
    b0: np.ndarray  # (4,) household starting balances on 1 January
    beta_i: np.ndarray  # (people, 4) starting balances by person on 1 January
    beta_start: np.ndarray  # (people, 4) the balances entered, as of the start date
    spent: float  # share of the first year gone by the start date (0 on 1 January)
    other_inc: np.ndarray  # (N,) household other income, nominal on every path
    other_med_k: float  # non-Medicare medical costs the HSA may pay, today's dollars
    med_rate: float  # the case's medical inflation excess, decimal
    gamma: np.ndarray  # (N+1,) the price path at the scenario's mean inflation
    tau: np.ndarray  # (N, 4) the scenario's mean rates
    xmax: float  # maxRothConversion in dollars a year; inf when unset
    # For the yearly rows only (`replay.yearly`): each person's birth year, as Owl counts
    # ages (calendar year less birth year), and the plan years each person lives.
    yobs_i: np.ndarray  # (people,)
    horizons_i: np.ndarray  # (people,)


@dataclass(frozen=True, eq=False)
class PlanInputs:
    """The decisions of one plan, nominal on the plan's own price path."""

    N: int
    holder: np.ndarray  # (N,) the person who holds the money in each plan year
    x_plan: np.ndarray  # (N,) Roth conversions
    w_plan: np.ndarray  # (4, N) withdrawals by account
    b_plan: np.ndarray  # (4, N+1) start-of-year balances
    d_plan: np.ndarray  # (N,) deposits to taxable
    xnet: float  # share of a conversion that reaches the Roth account
    # (N,) the income cap's target: ordinary income before the deduction, taxable Social
    # Security included (`plan_inputs`; 0 for the base plan, which has no cap)
    O_plan: np.ndarray
    tau_exp: np.ndarray  # (N, 4) the rates the plan was solved at
    gamma_plan: np.ndarray  # (N+1,) the plan's price path


@dataclass(frozen=True, eq=False)
class Params:
    """One plan in one case: the inputs the year loop and the taxes read."""

    N: int
    alpha: np.ndarray  # (4 accounts, 4 classes, N), the holder's allocation
    mu: float
    xnet: float
    nu: float
    n595: int
    # The plan year the holder turns 65 (`CaseInputs.n65_i`), at or after N when they do
    # not reach 65 within the plan. Read only by a rule with the HSA switches on.
    n65: int
    rho: np.ndarray  # (N,)
    zeta: np.ndarray  # (N,)
    xi: np.ndarray  # (N,)
    sigma_unit: np.ndarray
    bonus_count: np.ndarray
    bonus_thr: np.ndarray
    theta: np.ndarray
    delta_unit: np.ndarray
    cg_unit: np.ndarray
    niit_thr: np.ndarray
    ss_lo: np.ndarray
    ss_hi: np.ndarray
    st_theta: np.ndarray
    st_delta_a: np.ndarray
    st_delta_b: np.ndarray
    st_sigma_a: np.ndarray
    st_sigma_b: np.ndarray
    st_credit_a: np.ndarray
    st_credit_b: np.ndarray
    st_re_a: np.ndarray  # (1, N), the holder's row
    st_re_b: np.ndarray
    st_tax_ss: np.ndarray
    st_conv: np.ndarray
    st_fed_sd: np.ndarray
    st_bonus: np.ndarray
    has_state: bool
    st_hsa_income: np.ndarray  # (N,)
    med_frac: np.ndarray
    med_excess: np.ndarray
    med_status: np.ndarray
    fees_b: np.ndarray
    fees_d: np.ndarray
    nfrozen: int
    irmaa_brackets: np.ndarray
    senior_bonus: float
    senior_phaseout: float
    niit_rate: float
    x_plan: np.ndarray  # (N,)
    w_plan: np.ndarray  # (4, N)
    gamma_plan: np.ndarray  # (N+1,)
    need_real: float  # first-year spending, today's dollars
    b0: np.ndarray  # (4,)
    # The holder's own Roth balance on 1 January: where Owl's limit on Roth draws before
    # 59 1/2 starts (`rule.roth_room`).
    roth0: float
    # For a start date after 1 January (`rule.start_balances`): the balances entered by
    # person, each person's first-year allocation, the holder, and the share of the year
    # gone by the start date.
    beta_start: np.ndarray  # (people, 4)
    alpha0_i: np.ndarray  # (people, 4 accounts, 4 classes)
    holder0: int
    spent: float
    other_inc: np.ndarray  # (N,)
    other_med_k: float
    med_rate: float


def tax_tables(plan, N: int):
    """Federal standard deduction (no senior bonus), rates and bracket widths at a price
    level of 1. They depend on when the plan's tax law expires (Owl's yOBBBA)."""
    from owlplanner import tax_federal as tx

    ones = np.ones(N + 1)
    return tx.taxParams(plan.yobs_tax, plan.i_d, plan.n_d, N, ones, np.full(N, np.inf), plan.yOBBBA)


def state_schedules(plan, N: int):
    """Owl's state schedule at price levels 1 and 2, or None when no year has a state."""
    from owlplanner import tax_state

    states = plan._states_n()
    if not any(states):
        return None
    ones = np.ones(N + 1)
    args = (states, plan.N_i, plan.n_d, N)
    s1 = tax_state.st_schedule(*args, ones, plan.yobs, mobs=plan.mobs, i_d=plan.i_d)
    s2 = tax_state.st_schedule(*args, 2 * ones, plan.yobs, mobs=plan.mobs, i_d=plan.i_d)
    return s1, s2


def hsa_income(plan, N: int) -> np.ndarray:
    """Whether each plan year's state taxes an HSA draw the IRS taxes (N,): not in a year
    with no state, nor in a state that does not recognize HSAs."""
    states = plan._states_n()[:N]
    return np.array([bool(st) and st not in HSA_NONCONFORMING_STATES for st in states])


def xmax_option(plan) -> float:
    """The case's maxRothConversion in dollars a year, as Owl reads it; inf when unset."""
    from owlplanner import utils

    options = plan.solverOptions
    if "maxRothConversion" not in options:
        return float("inf")
    value = utils.get_monetary_option(options, "maxRothConversion", -1)
    return float("inf") if value < 0 else float(value)


def jan1_balances(plan) -> np.ndarray:
    """Starting balances by person and account (people, 4) on 1 January of the plan's
    first year, as Owl's solve sets them (plan.py ``_add_initial_balances``). The
    balances entered are as of the case's start date; Owl takes the part of the year
    already gone back out at the first year's rates (the build's ``tau_kn``, which the
    solve does not change). With a 1 January start they are the balances entered. These
    are the plan's own (mean-path) balances; on each simulated path the replay takes the
    balances entered back at that path's own first-year return (`rule.start_balances`)."""
    spent = 1 - float(plan.yearFracLeft)
    grown = np.sum(plan.tau_kn[None, None, :, 0] * plan.alpha_ijkn[:, :, :, 0], axis=-1)
    return np.asarray(plan.beta_ij, float) / (1 + spent * grown)


def social_security(plan) -> np.ndarray:
    """Social Security by person and year (people, N_n), today's dollars, as Owl's solve
    uses it. Owl rebuilds the streams when it solves (``_adjustParameters``), with the
    SSA earnings test on the wages of the years before the plan, which the adapter sets
    after the streams were first built. The same rebuild, with the same claiming ages
    and price path, runs here on a shallow copy, so the build is left as it was."""
    view = copy.copy(plan)
    zeta_in, _ = view._ss_streams(view.ssecAges, view.gamma_n)
    return np.asarray(zeta_in, float)


def ages_reached(plan, age: int, year0: int) -> np.ndarray:
    """The plan year in which each person reaches a whole ``age`` (people,), 0 for someone
    already older at the start. Owl's convention for 59 1/2 (plan.py ``n595``): the year
    the age is reached counts whole, since a draw that year can wait for the birthday."""
    return np.maximum(0, age - year0 + np.asarray(plan.yobs, int))


def case_inputs(plan) -> CaseInputs:
    """The case part, from an Owl plan built for one scenario (solved or not).

    Run `gate.check_case` first: this reads only what the replay covers.
    """
    from owlplanner import tax_federal as tx

    p = plan
    N = int(p.N_n)
    people = int(p.N_i)
    year0 = int(p.year_n[0])
    # Owl's federal and state tables count their years from the day Owl reads as today
    # (the adapter's pinned planning date), not from the plan. Read under another day,
    # they would be shifted against the plan's years.
    owl_year = tx.date.today().year
    if owl_year != year0:
        raise ValueError(
            f"the plan starts in {year0} but Owl reads {owl_year} as this year: read the "
            "case under the planning date it was built at"
        )
    sigma_unit, theta, delta = tax_tables(p, N)
    count, thr = tx.seniorBonusSchedule(p.yobs_tax, p.i_d, p.n_d, N)
    status = tx.filingStatusIndex_n(p.N_i, p.n_d, N)
    schedules = state_schedules(p, N)
    has_state = schedules is not None
    if has_state:
        s1, s2 = schedules

        def ab(key):
            a, b = np.asarray(s1[key], float), np.asarray(s2[key], float)
            fin = np.isfinite(a) & np.isfinite(b)
            with np.errstate(invalid="ignore"):  # inf - inf where a cap is unlimited
                slope = np.where(fin, np.nan_to_num(b - a), 0.0)
            return a, slope

        st_delta_a, st_delta_b = ab("DeltaBar_tn")
        st_sigma_a, st_sigma_b = ab("sigmaBar_n")
        st_credit_a, st_credit_b = ab("credit_n")
        st_re_a_i, st_re_b_i = ab("re_cap_in")
        st_theta = s1["theta_tn"]
        st_tax_ss, st_conv = s1["tax_ss_n"], s1["conv_n"]
        st_fed_sd, st_bonus = s1["fed_sd_n"], s1["senior_bonus_n"]
    else:
        z = np.zeros((1, N))
        st_theta = st_delta_a = st_delta_b = z
        st_sigma_a = st_sigma_b = st_credit_a = st_credit_b = np.zeros(N)
        st_re_a_i = st_re_b_i = np.zeros((1, N))
        st_tax_ss = np.ones(N, bool)
        st_conv = np.full(N, "exemption", dtype=object)
        st_fed_sd = st_bonus = np.zeros(N, bool)
    months = tx.medicareMonths(p.yobs, p.horizons, N, p.mobs, p.tobs, year0)
    include_d = p.solverOptions.get("includeMedicarePartD", True)
    ones = np.ones(N + 1)
    beta = jan1_balances(p)
    zeta_in = social_security(p)
    if people == 1:
        rho_i = p.rho_in[:, :N].copy()
        zeta = zeta_in[0, :N].copy()
        med_frac = months[0] / 12.0
        b0 = beta[0].copy()
        other_inc = p.other_inc_in[0, :N].astype(float).copy()
    else:
        # Owl writes a person's RMD rows only for someone with pre-tax money as entered,
        # and only while they live.
        rmd_on = np.array(
            [
                [(p.beta_ij[i, 1] > 0) and (n < int(p.horizons[i])) for n in range(N)]
                for i in range(people)
            ]
        )
        rho_i = p.rho_in[:, :N] * rmd_on.astype(float)
        zeta = zeta_in[:, :N].sum(0)
        med_frac = months.sum(0) / 12.0
        b0 = beta.sum(0)
        other_inc = p.other_inc_in[:, :N].sum(0).astype(float)
    return CaseInputs(
        N=N,
        people=people,
        year0=year0,
        alpha_i=p.alpha_ijkn[:, :, :, :N].copy(),
        mu=float(p.mu),
        nu=float(p.nu),
        n595_i=np.asarray(p.n595, int).copy(),
        n65_i=ages_reached(p, 65, year0),
        rho_i=rho_i,
        zeta=zeta,
        xi=p.xi_n[:N].copy(),
        sigma_unit=sigma_unit,
        bonus_count=count.astype(float),
        bonus_thr=thr,
        theta=theta,
        delta_unit=delta,
        cg_unit=tx.capGainRates[status].astype(float),
        niit_thr=tx.niitThreshold[status].astype(float),
        ss_lo=tx.ssTaxabilityLo[status],
        ss_hi=tx.ssTaxabilityHi[status],
        st_theta=st_theta,
        st_delta_a=st_delta_a,
        st_delta_b=st_delta_b,
        st_sigma_a=st_sigma_a,
        st_sigma_b=st_sigma_b,
        st_credit_a=st_credit_a,
        st_credit_b=st_credit_b,
        st_re_a_i=st_re_a_i,
        st_re_b_i=st_re_b_i,
        st_tax_ss=np.asarray(st_tax_ss, bool),
        st_conv=np.asarray(st_conv),
        st_fed_sd=np.asarray(st_fed_sd, bool),
        st_bonus=np.asarray(st_bonus, bool),
        has_state=has_state,
        st_hsa_income=hsa_income(p, N),
        med_frac=med_frac,
        med_excess=p._medical_n(ones)[:N],
        med_status=np.array([tx.irmaaStatus(p.horizons, n) for n in range(N)]),
        fees_b=tx.partB_irmaa_fees,
        fees_d=tx.partD_irmaa_fees if include_d else np.zeros_like(tx.partD_irmaa_fees),
        nfrozen=tx.IRMAA_TOP_TIER_INDEXED_FROM - 1 - year0,
        irmaa_brackets=tx.irmaaBrackets,
        senior_bonus=tx.SENIOR_BONUS,
        senior_phaseout=tx.SENIOR_BONUS_PHASEOUT_RATE,
        niit_rate=tx.niitRate,
        b0=b0,
        beta_i=beta.copy(),
        beta_start=np.asarray(p.beta_ij, float).copy(),
        spent=1 - float(p.yearFracLeft),
        other_inc=other_inc,
        other_med_k=float(getattr(p, "other_medical_k", 0.0) or 0.0),
        med_rate=float(getattr(p, "medical_excess", 0.0) or 0.0),
        gamma=np.asarray(p.gamma_n, float).copy(),
        tau=np.asarray(p.tau_kn, float)[:, :N].T.copy(),
        xmax=xmax_option(p),
        yobs_i=np.asarray(p.yobs, int).copy(),
        horizons_i=np.asarray(p.horizons, int).copy(),
    )


def holders(plan) -> tuple[np.ndarray, np.ndarray]:
    """Who holds the money in each plan year of a solved plan: the person whose
    start-of-year total is above `HOLDER_TOL`. Returns the holder (N,) and whether each
    person holds money in each year (people, N). In a year where nobody does, the holder
    carries on. `gate.check_solved` refuses a year with two holders."""
    N = int(plan.N_n)
    held = plan.b_ijn[:, :, :N].sum(axis=1) > HOLDER_TOL
    holder = np.zeros(N, dtype=int)
    prev = 0
    for n in range(N):
        if held[:, n].any():
            prev = int(np.argmax(held[:, n]))
        holder[n] = prev
    return holder, held


def plan_inputs(plan, holder: np.ndarray, income_target: str = "exact") -> PlanInputs:
    """The plan part, from the strategy's solved Owl plan. One person: their own rows. A
    couple: household sums (only the holder has money; `gate.check_solved`).

    The income cap's target, ``O_plan``, is the plan's ordinary income in each year, by
    ``income_target`` (`INCOME_TARGETS`):

    - "exact" (the engine's, since 2026-12-09): what Owl's own planned flows give under
      the exact formulas (`on_owl_flows`): its pre-tax draws and conversions, the
      interest its taxable account earns at the plan's rates, other income, and taxable
      Social Security by IRS Pub. 915 on those same flows. Nothing is carried from Owl's
      self-consistent loop. It is worked in the case the plan was solved in, read from
      the solved plan itself, so a plan keeps its own target in any scenario simulated.
    - "owl": what Owl's last linear program charged (G_n + e_n). Its taxable Social
      Security is the share Owl fixed from the iteration before (Psi_n), so where Owl's
      loop stopped before that share settled the cap cut conversions Owl planned (MVP1
      step 3: up to $18,004 in a year, IV-2_r0, whose loop reached its iteration cap).
      Kept only so the tests that compare with the replay study run under its settings.
    """
    if income_target not in INCOME_TARGETS:
        raise ValueError(f"income_target must be one of {INCOME_TARGETS}, not {income_target!r}")
    p = plan
    N = int(p.N_n)
    if int(p.N_i) == 1:
        x = p.x_in[0, :N].copy()
        w = p.w_ijn[0, :, :N].copy()
        b = p.b_ijn[0].astype(float).copy()
        d = p.d_in[0, :N].astype(float).copy()
    else:
        x = p.x_in[:, :N].sum(0)
        w = p.w_ijn[:, :, :N].sum(0)
        b = p.b_ijn.sum(0).astype(float)
        d = p.d_in[:, :N].sum(0).astype(float)
    inputs = PlanInputs(
        N=N,
        holder=np.asarray(holder, int).copy(),
        x_plan=x,
        w_plan=w,
        b_plan=b,
        d_plan=d,
        xnet=float(p.xnet),
        O_plan=(p.G_n[:N] + p.e_n[:N]).astype(float),
        tau_exp=p.tau_kn[:, :N].T.astype(float).copy(),
        gamma_plan=p.gamma_n.copy(),
    )
    if income_target == "owl":
        return inputs
    P = params(case_inputs(p), inputs, 0.0)
    return dataclasses.replace(inputs, O_plan=on_owl_flows(P, p)["ordinary"])


def owl_flows(plan) -> dict[str, np.ndarray]:
    """Owl's solved flows, nominal, (N,) each, summed over the household (the replay
    covers a couple whose money is on one spouse): the taxable account's start-of-year
    balance ``b_tx``, withdrawals from taxable ``w0`` and pre-tax ``w1``, Roth conversions
    ``x`` and deposits to taxable ``d``."""
    N = int(plan.N_n)
    return {
        "b_tx": np.asarray(plan.b_ijn[:, 0, :N], float).sum(axis=0),
        "w0": np.asarray(plan.w_ijn[:, 0, :N], float).sum(axis=0),
        "w1": np.asarray(plan.w_ijn[:, 1, :N], float).sum(axis=0),
        "x": np.asarray(plan.x_in[:, :N], float).sum(axis=0),
        "d": np.asarray(plan.d_in[:, :N], float).sum(axis=0),
    }


def owl_charged(plan) -> dict[str, np.ndarray]:
    """What Owl's last linear program charged in each year, nominal, (N,) each, where its
    loop fixes a value from the iteration before: taxable Social Security (Psi_n times the
    household's benefit), the federal deduction (sigmaBar_n) and MAGI (MAGI_n, which sets
    Medicare two years on)."""
    N = int(plan.N_n)
    ss = np.asarray(plan.zetaBar_in, float).sum(axis=0)[:N]
    return {
        "taxable_ss": np.asarray(plan.Psi_n, float)[:N] * ss,
        "sigma": np.asarray(plan.sigmaBar_n, float)[:N].copy(),
        "magi": np.asarray(plan.MAGI_n, float)[:N].copy(),
    }


def on_owl_flows(P: Params, plan, *, pinned: bool = False) -> dict[str, np.ndarray]:
    """`year_taxes` year by year on Owl's solved flows (`owl_flows`), at the plan's own
    rates and price path: each part and what it was worked from (`TAX_DETAIL`), nominal,
    (N,) each. ``P`` is the replay's `Params` for the plan in the case it was solved in.
    The taxable account's yield and the capital-gain rate are read at the plan's rates,
    as the replay's start-of-year view reads them (year 0's capital-gain rate is the
    plan's last year's). Owl's HSA draws stay within each year's medical costs, so none
    of them is income.

    Not pinned (the default): the exact formulas on these flows, as the replay taxes its
    own. Taxable Social Security is Pub. 915 on the flows' own income, the deduction and
    the senior bonus's phase-out are on their own MAGI, and Medicare is on that MAGI two
    years back. ``ordinary`` is then the exact ordinary income of Owl's plan, the income
    cap's target (`plan_inputs`). ``pinned``: with Owl's charged taxable Social Security,
    deduction and MAGI two years back instead (`owl_charged`), for the check against
    Owl's own figures (``benchmark/mvp1/tax_check.py``). Either way the first two years'
    Medicare reads Owl's MAGI from before the plan (prevMAGI)."""
    N = int(plan.N_n)
    flows = owl_flows(plan)
    charged = owl_charged(plan) if pinned else None
    tau = np.asarray(plan.tau_kn[:, :N], float).T
    gamma = np.asarray(plan.gamma_n, float)[None, :]
    stock_prev = np.roll(tau[:, 0], 1)
    out = {key: np.zeros(N) for key in TAX_DETAIL}
    for n in range(N):
        fak = np.array([float(P.alpha[0, 1:, n] @ np.maximum(0.0, tau[n, 1:]))])
        cgr = np.array([max(0.0, float(stock_prev[n]) - P.mu)])
        if n < 2:
            lag = float(plan.prevMAGI[n])
        else:
            lag = float(charged["magi"][n - 2]) if pinned else float(out["magi"][n - 2])
        pins = {}
        if pinned:
            pins = {
                "pin_taxable_ss": np.array([charged["taxable_ss"][n]]),
                "pin_sigma": np.array([charged["sigma"][n]]),
            }
        year = [np.array([flows[key][n]]) for key in ("b_tx", "w0", "w1", "x", "d")]
        detail: dict = {}
        _, _, parts = year_taxes(
            P, n, gamma[:, n], gamma, fak, cgr, *year, np.array([lag]), detail=detail, **pins
        )
        for key, value in zip(TAX_PARTS, parts, strict=True):
            out[key][n] = float(np.asarray(value).reshape(-1)[0])
        for key in TAX_RECORDED:
            out[key][n] = float(np.asarray(detail[key]).reshape(-1)[0])
    return out


def case_holder(case: CaseInputs) -> int:
    """Who holds the money at the start: the person with more than `HOLDER_TOL` (the
    first person when nobody has). `gate.check_case` refuses a couple where both do."""
    held = case.beta_i.sum(axis=1) > HOLDER_TOL
    return int(np.argmax(held)) if held.any() else 0


def base_plan_inputs(case: CaseInputs) -> PlanInputs:
    """The base plan's part: no planned conversion or withdrawal, the money held by the
    person who holds it at the start, and the case's own rates and price path (which
    the fixed order never reads)."""
    N = case.N
    return PlanInputs(
        N=N,
        holder=np.full(N, case_holder(case), dtype=int),
        x_plan=np.zeros(N),
        w_plan=np.zeros((4, N)),
        b_plan=np.zeros((4, N + 1)),
        d_plan=np.zeros(N),
        xnet=1.0,
        O_plan=np.zeros(N),
        tau_exp=case.tau.copy(),
        gamma_plan=case.gamma.copy(),
    )


def params(case: CaseInputs, plan: PlanInputs, need_real: float) -> Params:
    """One plan in one case, with the holder's rows of the case's per-person arrays."""
    if plan.N != case.N:
        raise ValueError(f"the plan has {plan.N} years and the case {case.N}")
    N, holder = case.N, plan.holder
    if case.people == 1:
        alpha = case.alpha_i[0].copy()
        n595 = int(case.n595_i[0])
        n65 = int(case.n65_i[0])
        roth0 = float(case.beta_i[0, 2])
        rho = case.rho_i[0].copy()
        st_re_a, st_re_b = case.st_re_a_i, case.st_re_b_i
    else:
        nn = np.arange(N)
        alpha = np.stack([case.alpha_i[holder[n], :, :, n] for n in range(N)], axis=-1)
        n595 = int(case.n595_i[holder[0]])
        n65 = int(case.n65_i[holder[0]])
        roth0 = float(case.beta_i[holder[0], 2])
        rho = case.rho_i[holder, nn]
        if case.has_state:
            st_re_a = case.st_re_a_i[holder, nn][None, :]
            st_re_b = case.st_re_b_i[holder, nn][None, :]
        else:
            st_re_a, st_re_b = case.st_re_a_i, case.st_re_b_i
    return Params(
        N=N,
        alpha=alpha,
        mu=case.mu,
        xnet=plan.xnet,
        nu=case.nu,
        n595=n595,
        n65=n65,
        rho=rho,
        zeta=case.zeta,
        xi=case.xi,
        sigma_unit=case.sigma_unit,
        bonus_count=case.bonus_count,
        bonus_thr=case.bonus_thr,
        theta=case.theta,
        delta_unit=case.delta_unit,
        cg_unit=case.cg_unit,
        niit_thr=case.niit_thr,
        ss_lo=case.ss_lo,
        ss_hi=case.ss_hi,
        st_theta=case.st_theta,
        st_delta_a=case.st_delta_a,
        st_delta_b=case.st_delta_b,
        st_sigma_a=case.st_sigma_a,
        st_sigma_b=case.st_sigma_b,
        st_credit_a=case.st_credit_a,
        st_credit_b=case.st_credit_b,
        st_re_a=st_re_a,
        st_re_b=st_re_b,
        st_tax_ss=case.st_tax_ss,
        st_conv=case.st_conv,
        st_fed_sd=case.st_fed_sd,
        st_bonus=case.st_bonus,
        has_state=case.has_state,
        st_hsa_income=case.st_hsa_income,
        med_frac=case.med_frac,
        med_excess=case.med_excess,
        med_status=case.med_status,
        fees_b=case.fees_b,
        fees_d=case.fees_d,
        nfrozen=case.nfrozen,
        irmaa_brackets=case.irmaa_brackets,
        senior_bonus=case.senior_bonus,
        senior_phaseout=case.senior_phaseout,
        niit_rate=case.niit_rate,
        x_plan=plan.x_plan,
        w_plan=plan.w_plan,
        gamma_plan=plan.gamma_plan,
        need_real=float(need_real),
        b0=case.b0,
        roth0=roth0,
        beta_start=case.beta_start,
        alpha0_i=case.alpha_i[:, :, :, 0].copy(),
        holder0=0 if case.people == 1 else int(holder[0]),
        spent=case.spent,
        other_inc=case.other_inc,
        other_med_k=case.other_med_k,
        med_rate=case.med_rate,
    )


def medicare(P: Params, n, g, gamma_p, magi_lag2, detail: dict | None = None):
    """Year n's Medicare Part B and D premiums with IRMAA on MAGI two years back (Owl's
    mediCosts), on every path. With ``detail`` (a dict), also records the IRMAA tier
    (``irmaa_tier``, 0 for none) and the premiums at tier 0 (``medicare_base``)."""
    if P.med_frac[n] > 0:
        status = P.med_status[n]
        brackets = P.irmaa_brackets[status]
        lower = brackets[1:-1][None, :] * g[:, None]
        if P.nfrozen >= 0:
            top = brackets[-1] * (g / gamma_p[:, P.nfrozen] if n > P.nfrozen else np.ones_like(g))
        else:
            top = brackets[-1] * g
        tier = np.sum(magi_lag2[:, None] > lower, axis=1)
        tier = tier + ((tier == len(brackets) - 2) & (magi_lag2 >= top))
        cum = np.concatenate([[0.0], np.cumsum(P.fees_b[1:] + P.fees_d[1:])])
        med = P.med_frac[n] * g * P.med_excess[n] * (P.fees_b[0] + cum[tier])
        if detail is not None:
            detail["irmaa_tier"] = tier
            detail["medicare_base"] = P.med_frac[n] * g * P.med_excess[n] * P.fees_b[0]
    else:
        med = 0.0 * g
        if detail is not None:
            detail["irmaa_tier"] = np.zeros(np.shape(g), dtype=int)
            detail["medicare_base"] = 0.0 * g
    return med


def _bracket_tax(income, widths, rates):
    """Tax on income filled bottom-up into brackets: income (P,), widths (P,K), rates (K,)."""
    lower = np.cumsum(widths, axis=1) - widths
    filled = np.clip(income[:, None] - lower, 0.0, widths)
    return filled @ rates


def year_taxes(
    P: Params,
    n,
    g,
    gamma_p,
    fak,
    cgr,
    b_tx,
    w0,
    w1,
    x,
    d,
    magi_lag2,
    hsa=None,
    *,
    pin_taxable_ss=None,
    pin_sigma=None,
    detail: dict | None = None,
):
    """All of year n's taxes and Medicare premiums on every path. Returns (total, magi,
    parts), parts being (federal, capital gains, NIIT, penalty, state, Medicare, Q,
    taxable Social Security).

    ``hsa`` (paths,) is the part of the year's HSA draw above its qualified medical costs,
    drawn after 65 (`rule.V0H`); None when there is none, as in Owl and the study. It is
    ordinary income, like a pre-tax draw: in federal taxable income, MAGI (so IRMAA two
    years on, the senior deduction and the NIIT threshold) and the provisional income
    that sets how much Social Security is taxed. It is state income too, except in a
    state that does not recognize HSAs (`HSA_NONCONFORMING_STATES`, by year:
    ``P.st_hsa_income``). It is not net investment income, carries no penalty after 65,
    and takes no part of a state's retirement-income exemption, which Owl gives to
    pre-tax draws, conversions and pensions only.

    The replay passes none of the keywords below; they only read or pin, and change no
    figure when left out.

    - ``pin_taxable_ss`` and ``pin_sigma`` (paths,) replace the year's taxable Social
      Security and its federal deduction (standard deduction and senior bonus) by given
      values: what Owl's last linear program charged (its Psi_n x Social Security and
      sigmaBar_n), for the check against Owl (`on_owl_flows` with ``pinned``).
    - ``detail``, a dict, receives what the taxes were worked from, nominal, by path:
      ``interest`` (ordinary investment income), ``ordinary`` (ordinary income before the
      deduction, taxable Social Security included), ``sigma`` (the deduction available),
      ``deduction`` (the part used), ``taxable`` (taxable income) and ``magi``, with the
      Medicare tier and base premium (`medicare`)."""
    a_stock = P.alpha[0, 0, n]
    held = b_tx - w0 + d
    interest = fak * held
    Q = P.mu * held * a_stock + cgr * w0 * a_stock
    ss = P.zeta[n] * g
    non_ss = w1 + x + interest + P.other_inc[n]
    if hsa is not None:
        non_ss = non_ss + hsa
    if pin_taxable_ss is None:
        # Social Security taxability: Pub. 915, as Owl's compute_social_security_taxability
        pi = non_ss + Q + 0.5 * ss
        lo, hi = P.ss_lo[n], P.ss_hi[n]
        a50 = 0.5 * np.minimum(ss, np.minimum(hi - lo, np.maximum(0.0, pi - lo)))
        a85 = 0.85 * np.maximum(0.0, pi - hi)
        taxable_ss = np.where(
            pi < lo, 0.0, np.where(pi < hi, a50, np.minimum(a50 + a85, 0.85 * ss))
        )
    else:
        taxable_ss = pin_taxable_ss
    O = non_ss + taxable_ss  # noqa: E741 (Owl's name)
    magi = O + Q
    bonus = P.bonus_count[n] * np.maximum(
        0.0, P.senior_bonus - P.senior_phaseout * np.maximum(0.0, magi - P.bonus_thr[n])
    )
    sigma_nb = P.sigma_unit[n] * g
    sigma = sigma_nb + bonus if pin_sigma is None else pin_sigma
    e = np.minimum(O, sigma)
    G = np.maximum(0.0, O - sigma)
    fed = _bracket_tax(G, P.delta_unit[:, n][None, :] * g[:, None], P.theta[:, n])
    # Capital gains: Owl's rows q0 + G + e <= T15 + sigma, q0 + q1 + G + e <= T20 + sigma
    room15 = np.maximum(0.0, P.cg_unit[n, 0] * g + sigma - G - e)
    room20 = np.maximum(0.0, P.cg_unit[n, 1] * g + sigma - G - e)
    q0 = np.minimum(Q, room15)
    q01 = np.minimum(Q, np.maximum(room20, q0))
    ltcg = 0.15 * (q01 - q0) + 0.20 * (Q - q01)
    niit = P.niit_rate * np.maximum(
        0.0, np.minimum(magi - P.niit_thr[n], np.maximum(0.0, interest) + Q)
    )
    penalty = 0.1 * w1 if n < P.n595 else 0.0 * w1
    # State: Owl's state_taxable_income row
    if P.has_state:
        st_agi = G + e + Q
        if not P.st_tax_ss[n]:
            st_agi = st_agi - taxable_ss
        if P.st_conv[n] == "excluded":
            st_agi = st_agi - x
        if hsa is not None and not P.st_hsa_income[n]:
            st_agi = st_agi - hsa
        gm1 = g - 1.0
        if P.st_fed_sd[n]:
            st_sigma = sigma if P.st_bonus[n] else sigma_nb
        else:
            st_sigma = P.st_sigma_a[n] + P.st_sigma_b[n] * gm1
        cap = P.st_re_a[0, n] + P.st_re_b[0, n] * gm1
        eligible = w1 + (x if P.st_conv[n] == "exemption" else 0.0)
        st_re = np.minimum(cap, eligible)
        st_ti = np.maximum(0.0, st_agi - st_sigma - st_re)
        widths = P.st_delta_a[:, n][None, :] + P.st_delta_b[:, n][None, :] * gm1[:, None]
        st = _bracket_tax(st_ti, widths, P.st_theta[:, n])
        credit = P.st_credit_a[n] + P.st_credit_b[n] * gm1
        st = np.maximum(0.0, st - credit)
    else:
        st = 0.0 * g
    med = medicare(P, n, g, gamma_p, magi_lag2, detail)
    total = fed + ltcg + niit + penalty + st + med
    if detail is not None:
        detail.update(interest=interest, ordinary=O, sigma=sigma, deduction=e, taxable=G)
        detail["magi"] = magi
    return total, magi, (fed, ltcg, niit, penalty, st, med, Q, taxable_ss)
