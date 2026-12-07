"""broad/rules copy of rules_hsa/replay_base.py. Changes for the broad run (nothing else changed):
- Params reads Owl's other_medical_k (non-Medicare qualified medical expenses, today's $) and
  medical_excess (the case's medical inflation excess, decimal), and the birth year (for ages);
- the Medicare premium block of year_taxes is factored out as medicare(), unchanged, so the HSA
  medical cap can use the same premium the tax function charges;
- tax_tables(plan, N) returns the federal tables of a built plan (for tax_cuts_expire_early).

COPY of perf/replay/replay.py, extended in one way: "other inc" (Owl's other_inc_in, nominal,
non-negative) is carried as ordinary income and cash (Owl's taxable-income and cash-flow rows).
Nothing else changed, so R0 reproduces the prior prototype where other income is zero.

A vectorized replay of a fixed yearly strategy on many market paths.

Owl's parameters are taken from Owl's own functions (tax_federal.taxParams,
seniorBonusSchedule, filingStatusIndex_n, medicareMonths, irmaaThresholds/irmaaStatus
via the same tables, rho_in through the solved plan, tax_state.st_schedule) evaluated
once at gamma = 1 (and gamma = 2 for the state schedule, to split constant from indexed
parts). The arithmetic Owl only does inside its LP (bracket filling, LTCG stacking with
the unused deduction, the cash-flow balance, the account carryover) is re-implemented
here, following Owl's rows line by line.

Single person only (the demo case). Couples need the first-death transfer, filing
status switch and spousal survivor benefits.
"""

from dataclasses import dataclass
from datetime import date

import numpy as np
from owlplanner import tax_federal as tx
from owlplanner import tax_state

ACCOUNTS = ("taxable", "tax_deferred", "tax_free", "hsa")
MAX_INNER = 12
GROSS_UP = 1.0 / (1.0 - 0.2)


@dataclass
class Params:
    N: int
    alpha: np.ndarray  # (4 accounts, 4 classes, N)
    mu: float
    xnet: float
    nu: float
    n595: int
    rho: np.ndarray  # (N,)
    zeta: np.ndarray  # (N,) SS in today's dollars (Owl's zeta_in)
    xi: np.ndarray  # (N,) spending profile
    sigma_unit: np.ndarray  # (N,) federal std deduction at gamma=1, no senior bonus
    bonus_count: np.ndarray
    bonus_thr: np.ndarray
    theta: np.ndarray  # (7, N)
    delta_unit: np.ndarray  # (7, N)
    cg_unit: np.ndarray  # (N, 2) LTCG 15%/20% thresholds at gamma=1
    niit_thr: np.ndarray  # (N,)
    ss_lo: np.ndarray
    ss_hi: np.ndarray
    # state, as a + b * (gamma - 1)
    st_theta: np.ndarray
    st_delta_a: np.ndarray
    st_delta_b: np.ndarray
    st_sigma_a: np.ndarray
    st_sigma_b: np.ndarray
    st_credit_a: np.ndarray
    st_credit_b: np.ndarray
    st_re_a: np.ndarray
    st_re_b: np.ndarray
    st_tax_ss: np.ndarray
    st_conv: np.ndarray
    st_fed_sd: np.ndarray
    st_bonus: np.ndarray
    has_state: bool
    # Medicare
    med_frac: np.ndarray  # (N,) share of year covered (months/12)
    med_excess: np.ndarray  # (N,) (1+excess)^n
    med_status: np.ndarray  # (N,) IRMAA table index
    fees_b: np.ndarray
    fees_d: np.ndarray
    nfrozen: int
    # schedule (nominal on the plan's own inflation path)
    x_plan: np.ndarray  # (N,)
    w_plan: np.ndarray  # (4, N)
    gamma_plan: np.ndarray  # (N+1,)
    need_real: float  # first-year spending, today's dollars
    b0: np.ndarray  # (4,) starting balances
    other_inc: np.ndarray = None  # (N,) Owl's other_inc_in, nominal (fixed on every path)
    other_med_k: float = 0.0  # Owl's other_medical_k: non-Medicare qualified medical expenses, today's $
    med_rate: float = 0.0  # Owl's medical_excess (decimal): med_excess = (1 + med_rate) ** n
    yob: int = 0  # birth year (Owl's yobs[0]), for ages in the output
    # (married, Tier 1) set by the two-person branch only; None on every single-person Params
    yob2: int | None = None  # p2's birth year
    I: int | None = None  # Owl's N_i (2)
    n_d: int | None = None  # Owl's n_d (N when nobody dies in the plan)
    i_d: int | None = None
    i_s: int | None = None
    horizons: np.ndarray | None = None  # (2,)
    holder: np.ndarray | None = None  # (N,) the person who holds the money in plan year n
    rmd_on: np.ndarray | None = None  # (2, N) Owl writes person i's RMD row in year n
    b_plan: np.ndarray | None = None  # (4, N+1) household start-of-year balances on the mean path
    d_plan: np.ndarray | None = None  # (N,) household deposits to taxable


HOLDER_TOL = 10.0  # dollars (nominal): a person holding at most this is not a holder (design A.6)


def params_from_plan(plan, need_real: float) -> Params:
    """(married) One person: the single-person body below, unchanged. Two people: the Tier 1 branch
    (married/design.md B.1): every read of person 0 becomes a read of the year's holder h(n) or a
    household sum, with the A.6 guards (refusals as AssertionError, like the single asserts)."""
    if plan.N_i == 1:
        return _params_single(plan, need_real)
    return _params_married(plan, need_real)


def holders(p):
    """(married) h(n) for every plan year: the one person whose start-of-year total exceeds HOLDER_TOL.
    Returns (holder (N,), totals (N_i, N)). Asserts the Tier 1 guards: one holder per year (and no
    flows on the other person), and a holder switch only at n_d, to the survivor i_s."""
    N = int(p.N_n)
    tot = p.b_ijn[:, :, :N].sum(axis=1)
    held = tot > HOLDER_TOL
    two = np.flatnonzero(held.all(axis=0))
    assert not len(two), (f"Tier 1: two holders (both people above ${HOLDER_TOL:.0f}) in plan year(s) "
                          f"{two[:5].tolist()}")
    holder = np.zeros(N, dtype=int)
    prev = 0
    for n in range(N):
        if held[:, n].any():
            prev = int(np.argmax(held[:, n]))
        holder[n] = prev  # nobody above the threshold (an empty plan year): the holder carries on
    nd = int(p.n_d)
    for n in range(1, N):
        if holder[n] != holder[n - 1]:
            assert n == nd and holder[n] == int(p.i_s), (
                f"Tier 1: holder switch {holder[n - 1]}->{holder[n]} at plan year {n}, not at n_d={nd} to "
                f"i_s={int(p.i_s)}")
    other = 1 - holder
    nn = np.arange(N)
    for name, arr in (("w", p.w_ijn[other, :, nn].max(axis=1)), ("x", p.x_in[other, nn]), ("d", p.d_in[other, nn])):
        bad = np.flatnonzero(np.abs(arr) > HOLDER_TOL)
        assert not len(bad), f"Tier 1: the non-holder's {name} is above ${HOLDER_TOL:.0f} in plan year(s) {bad[:5].tolist()}"
    return holder, tot


def _params_married(plan, need_real: float) -> Params:
    """(married, Tier 1) design B.1: holder rows and household sums. Refuses (AssertionError) what
    Tier 1 cannot carry: the single asserts for every person, eta optimized, a beneficiary fraction
    below 1, two holders, a holder switch other than at n_d to i_s, a survivor under 59 1/2 at n_d."""
    p = plan
    assert p.N_i == 2, "replay: one or two people"
    N = int(p.N_n)
    for name in ("omega_in", "netinv_in", "piBar_in", "spiaBar_in", "Lambda_in", "qcd_in"):
        assert not np.any(getattr(p, name)), f"replay prototype does not carry {name}"
    assert np.all(p.other_inc_in >= 0), "replay: other income must be non-negative"
    assert not np.any(p.kappa_ijn), "replay prototype: no contributions"
    assert p.gain_fraction_in is None, "replay prototype: legacy gain coefficient only"
    assert not bool(getattr(p, "etaOptimize", False)), "replay: eta optimized (the LP splits each surplus)"
    assert np.all(np.asarray(p.phi_j, float) >= 1.0), "replay: a beneficiary fraction below 1"
    holder, _ = holders(p)
    nd, i_s = int(p.n_d), int(p.i_s)
    if nd < N:
        assert int(p.n595[i_s]) <= nd, (f"Tier 1: the survivor (person {i_s}) is under 59 1/2 at n_d={nd} "
                                        f"(n595={int(p.n595[i_s])})")
    nn = np.arange(N)
    rmd_on = np.array([[(p.beta_ij[i, 1] > 0) and (n < int(p.horizons[i])) for n in range(N)]
                       for i in range(p.N_i)])
    ones = np.ones(N + 1)
    sigma_unit, theta, delta = tx.taxParams(p.yobs_tax, p.i_d, p.n_d, N, ones, np.full(N, np.inf), p.yOBBBA)
    count, thr = tx.seniorBonusSchedule(p.yobs_tax, p.i_d, p.n_d, N)
    status = tx.filingStatusIndex_n(p.N_i, p.n_d, N)
    states = p._states_n()
    has_state = any(states)
    if has_state:
        s1 = tax_state.st_schedule(states, p.N_i, p.n_d, N, ones, p.yobs, mobs=p.mobs, i_d=p.i_d)
        s2 = tax_state.st_schedule(states, p.N_i, p.n_d, N, 2 * ones, p.yobs, mobs=p.mobs, i_d=p.i_d)

        def ab(key):
            a, b = np.asarray(s1[key], float), np.asarray(s2[key], float)
            fin = np.isfinite(a) & np.isfinite(b)
            slope = np.where(fin, np.nan_to_num(b - a), 0.0)
            return a, slope

        st_delta_a, st_delta_b = ab("DeltaBar_tn")
        st_sigma_a, st_sigma_b = ab("sigmaBar_n")
        st_credit_a, st_credit_b = ab("credit_n")
        re_a, re_b = ab("re_cap_in")
        st_re_a = re_a[holder, nn][None, :]  # the holder's row per year (year_taxes reads row 0)
        st_re_b = re_b[holder, nn][None, :]
        assert not np.any(s1["pe_cap_in"]), "replay prototype: no pension exemption"
        st_theta = s1["theta_tn"]
        st_tax_ss, st_conv = s1["tax_ss_n"], s1["conv_n"]
        st_fed_sd, st_bonus = s1["fed_sd_n"], s1["senior_bonus_n"]
    else:
        z = np.zeros((1, N))
        st_theta = st_delta_a = st_delta_b = z
        st_sigma_a = st_sigma_b = st_credit_a = st_credit_b = np.zeros(N)
        st_re_a = st_re_b = np.zeros((1, N))
        st_tax_ss = np.ones(N, bool)
        st_conv = np.full(N, "exemption", dtype=object)
        st_fed_sd = st_bonus = np.zeros(N, bool)
    thisyear = date.today().year
    months = tx.medicareMonths(p.yobs, p.horizons, N, p.mobs, p.tobs, thisyear)
    include_d = p.solverOptions.get("includeMedicarePartD", True)
    assert p.solverOptions.get("medicarePartDBasePremium") in (None, 0)
    assert p.slcsp_annual == 0, "replay prototype: no ACA"
    alpha = np.stack([p.alpha_ijkn[holder[n], :, :, n] for n in range(N)], axis=-1)
    rho = np.array([p.rho_in[holder[n], n] * float(rmd_on[holder[n], n]) for n in range(N)])
    return Params(
        N=N,
        alpha=alpha,
        mu=float(p.mu),
        xnet=float(p.xnet),
        nu=float(p.nu),
        n595=int(p.n595[holder[0]]),
        rho=rho,
        zeta=p.zeta_in[:, :N].sum(0),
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
        st_re_a=st_re_a,
        st_re_b=st_re_b,
        st_tax_ss=np.asarray(st_tax_ss, bool),
        st_conv=np.asarray(st_conv),
        st_fed_sd=np.asarray(st_fed_sd, bool),
        st_bonus=np.asarray(st_bonus, bool),
        has_state=has_state,
        med_frac=months.sum(0) / 12.0,
        med_excess=p._medical_n(ones)[:N],
        med_status=np.array([tx.irmaaStatus(p.horizons, n) for n in range(N)]),
        fees_b=tx.partB_irmaa_fees,
        fees_d=tx.partD_irmaa_fees if include_d else np.zeros_like(tx.partD_irmaa_fees),
        nfrozen=tx.IRMAA_TOP_TIER_INDEXED_FROM - 1 - thisyear,
        x_plan=p.x_in[:, :N].sum(0),
        w_plan=p.w_ijn[:, :, :N].sum(0),
        gamma_plan=p.gamma_n.copy(),
        need_real=float(need_real),
        b0=p.beta_ij.sum(0).astype(float),
        other_inc=p.other_inc_in[:, :N].sum(0).astype(float),
        other_med_k=float(getattr(p, "other_medical_k", 0.0) or 0.0),
        med_rate=float(getattr(p, "medical_excess", 0.0) or 0.0),
        yob=int(p.yobs[0]),
        yob2=int(p.yobs[1]),
        I=int(p.N_i),
        n_d=nd,
        i_d=int(p.i_d),
        i_s=i_s,
        horizons=np.asarray(p.horizons, int).copy(),
        holder=holder,
        rmd_on=rmd_on,
        b_plan=p.b_ijn.sum(0).astype(float),
        d_plan=p.d_in[:, :N].sum(0).astype(float),
    )


def _params_single(plan, need_real: float) -> Params:
    """The single-person body of params_from_plan, as in broad/rules/replay_base.py."""
    p = plan
    assert p.N_i == 1, "replay prototype: single person only"
    N = int(p.N_n)
    for name in ("omega_in", "netinv_in", "piBar_in", "spiaBar_in", "Lambda_in", "qcd_in"):
        assert not np.any(getattr(p, name)), f"replay prototype does not carry {name}"
    assert np.all(p.other_inc_in >= 0), "replay: other income must be non-negative"
    assert not np.any(p.kappa_ijn), "replay prototype: no contributions"
    assert p.gain_fraction_in is None, "replay prototype: legacy gain coefficient only"
    ones = np.ones(N + 1)
    sigma_unit, theta, delta = tx.taxParams(p.yobs_tax, p.i_d, p.n_d, N, ones, np.full(N, np.inf), p.yOBBBA)
    count, thr = tx.seniorBonusSchedule(p.yobs_tax, p.i_d, p.n_d, N)
    status = tx.filingStatusIndex_n(p.N_i, p.n_d, N)
    states = p._states_n()
    has_state = any(states)
    if has_state:
        s1 = tax_state.st_schedule(states, p.N_i, p.n_d, N, ones, p.yobs, mobs=p.mobs, i_d=p.i_d)
        s2 = tax_state.st_schedule(states, p.N_i, p.n_d, N, 2 * ones, p.yobs, mobs=p.mobs, i_d=p.i_d)

        def ab(key):
            a, b = np.asarray(s1[key], float), np.asarray(s2[key], float)
            fin = np.isfinite(a) & np.isfinite(b)
            slope = np.where(fin, np.nan_to_num(b - a), 0.0)
            return a, slope

        st_delta_a, st_delta_b = ab("DeltaBar_tn")
        st_sigma_a, st_sigma_b = ab("sigmaBar_n")
        st_credit_a, st_credit_b = ab("credit_n")
        st_re_a, st_re_b = ab("re_cap_in")
        assert not np.any(s1["pe_cap_in"]), "replay prototype: no pension exemption"
        st_theta = s1["theta_tn"]
        st_tax_ss, st_conv = s1["tax_ss_n"], s1["conv_n"]
        st_fed_sd, st_bonus = s1["fed_sd_n"], s1["senior_bonus_n"]
    else:
        z = np.zeros((1, N))
        st_theta = st_delta_a = st_delta_b = z
        st_sigma_a = st_sigma_b = st_credit_a = st_credit_b = np.zeros(N)
        st_re_a = st_re_b = np.zeros((1, N))
        st_tax_ss = np.ones(N, bool)
        st_conv = np.full(N, "exemption", dtype=object)
        st_fed_sd = st_bonus = np.zeros(N, bool)
    thisyear = date.today().year
    months = tx.medicareMonths(p.yobs, p.horizons, N, p.mobs, p.tobs, thisyear)
    include_d = p.solverOptions.get("includeMedicarePartD", True)
    assert p.solverOptions.get("medicarePartDBasePremium") in (None, 0)
    assert p.slcsp_annual == 0, "replay prototype: no ACA"
    return Params(
        N=N,
        alpha=p.alpha_ijkn[0, :, :, :N].copy(),
        mu=float(p.mu),
        xnet=float(p.xnet),
        nu=float(p.nu),
        n595=int(p.n595[0]),
        rho=p.rho_in[0].copy(),
        zeta=p.zeta_in[0, :N].copy(),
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
        st_re_a=st_re_a,
        st_re_b=st_re_b,
        st_tax_ss=np.asarray(st_tax_ss, bool),
        st_conv=np.asarray(st_conv),
        st_fed_sd=np.asarray(st_fed_sd, bool),
        st_bonus=np.asarray(st_bonus, bool),
        has_state=has_state,
        med_frac=months[0] / 12.0,
        med_excess=p._medical_n(ones)[:N],
        med_status=np.array([tx.irmaaStatus(p.horizons, n) for n in range(N)]),
        fees_b=tx.partB_irmaa_fees,
        fees_d=tx.partD_irmaa_fees if include_d else np.zeros_like(tx.partD_irmaa_fees),
        nfrozen=tx.IRMAA_TOP_TIER_INDEXED_FROM - 1 - thisyear,
        x_plan=p.x_in[0, :N].copy(),
        w_plan=p.w_ijn[0, :, :N].copy(),
        gamma_plan=p.gamma_n.copy(),
        need_real=float(need_real),
        b0=p.beta_ij[0].astype(float).copy(),
        other_inc=p.other_inc_in[0, :N].astype(float).copy(),
        other_med_k=float(getattr(p, "other_medical_k", 0.0) or 0.0),
        med_rate=float(getattr(p, "medical_excess", 0.0) or 0.0),
        yob=int(p.yobs[0]),
    )


def tax_tables(plan, N: int):
    """Federal standard deduction (no senior bonus), rates and bracket widths at gamma = 1 for a
    built plan, exactly as params_from_plan reads them (they depend on the plan's yOBBBA)."""
    ones = np.ones(N + 1)
    return tx.taxParams(plan.yobs_tax, plan.i_d, plan.n_d, N, ones, np.full(N, np.inf), plan.yOBBBA)


def medicare(P: Params, n, g, gamma_p, magi_lag2):
    """Year n's Medicare Part B + D premiums with IRMAA on MAGI two years back (Owl's mediCosts),
    every path. Factored out of year_taxes unchanged."""
    if P.med_frac[n] > 0:
        status = P.med_status[n]
        brackets = tx.irmaaBrackets[status]
        lower = brackets[1:-1][None, :] * g[:, None]
        if P.nfrozen >= 0:
            top = brackets[-1] * (g / gamma_p[:, P.nfrozen] if n > P.nfrozen else np.ones_like(g))
        else:
            top = brackets[-1] * g
        tier = np.sum(magi_lag2[:, None] > lower, axis=1)
        tier = tier + ((tier == len(brackets) - 2) & (magi_lag2 >= top))
        cum = np.concatenate([[0.0], np.cumsum(P.fees_b[1:] + P.fees_d[1:])])
        med = P.med_frac[n] * g * P.med_excess[n] * (P.fees_b[0] + cum[tier])
    else:
        med = 0.0 * g
    return med


def _bracket_tax(income, widths, rates):
    """Tax on income filled bottom-up into brackets: income (P,), widths (P,K), rates (K,)."""
    lower = np.cumsum(widths, axis=1) - widths
    filled = np.clip(income[:, None] - lower, 0.0, widths)
    return filled @ rates


def year_taxes(P: Params, n, g, gamma_p, tau, fak, cgr, b_tx, w0, w1, x, d, magi_lag2):
    """All of year n's taxes and premiums for every path. Returns (total, magi, parts)."""
    a_stock = P.alpha[0, 0, n]
    held = b_tx - w0 + d
    interest = fak * held
    Q = P.mu * held * a_stock + cgr * w0 * a_stock
    ss = P.zeta[n] * g
    non_ss = w1 + x + interest + P.other_inc[n]
    # Social Security taxability: Pub. 915 formula, same as tx.compute_social_security_taxability
    pi = non_ss + Q + 0.5 * ss
    lo, hi = P.ss_lo[n], P.ss_hi[n]
    a50 = 0.5 * np.minimum(ss, np.minimum(hi - lo, np.maximum(0.0, pi - lo)))
    a85 = 0.85 * np.maximum(0.0, pi - hi)
    taxable_ss = np.where(pi < lo, 0.0, np.where(pi < hi, a50, np.minimum(a50 + a85, 0.85 * ss)))
    O = non_ss + taxable_ss
    magi = O + Q
    bonus = P.bonus_count[n] * np.maximum(0.0, tx.SENIOR_BONUS - tx.SENIOR_BONUS_PHASEOUT_RATE * np.maximum(0.0, magi - P.bonus_thr[n]))
    sigma_nb = P.sigma_unit[n] * g
    sigma = sigma_nb + bonus
    e = np.minimum(O, sigma)
    G = np.maximum(0.0, O - sigma)
    fed = _bracket_tax(G, P.delta_unit[:, n][None, :] * g[:, None], P.theta[:, n])
    # LTCG: Owl's rows q0 + G + e <= T15 + sigma, q0 + q1 + G + e <= T20 + sigma (#205)
    room15 = np.maximum(0.0, P.cg_unit[n, 0] * g + sigma - G - e)
    room20 = np.maximum(0.0, P.cg_unit[n, 1] * g + sigma - G - e)
    q0 = np.minimum(Q, room15)
    q01 = np.minimum(Q, np.maximum(room20, q0))
    ltcg = 0.15 * (q01 - q0) + 0.20 * (Q - q01)
    niit = tx.niitRate * np.maximum(0.0, np.minimum(magi - P.niit_thr[n], np.maximum(0.0, interest) + Q))
    penalty = 0.1 * w1 if n < P.n595 else 0.0 * w1
    # State: Owl's state_taxable_income row
    if P.has_state:
        st_agi = G + e + Q
        if not P.st_tax_ss[n]:
            st_agi = st_agi - taxable_ss
        if P.st_conv[n] == "excluded":
            st_agi = st_agi - x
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
    # Medicare Part B + D with IRMAA on MAGI two years back (mediCosts)
    med = medicare(P, n, g, gamma_p, magi_lag2)
    total = fed + ltcg + niit + penalty + st + med
    return total, magi, (fed, ltcg, niit, penalty, st, med, Q, taxable_ss)


def replay(P: Params, rates: np.ndarray, mode: str = "fallback", order=(0, 1, 2), detail=False, need_real=None):
    """Apply the plan's schedule, in real terms, to every path.

    rates: (paths, years, 4) decimals: S&P, Baa, T-notes, inflation (cash earns inflation).
    mode "literal": every scheduled withdrawal and conversion as written (real terms);
        a path fails if any account cannot pay its scheduled amount, or the year's net
        cash falls short of the spending need by more than 0.1%.
    mode "fallback": scheduled amounts where the account can pay them, RMDs enforced,
        a cash shortfall drawn from the other accounts in `order`, a surplus deposited in
        the taxable account; a path fails when all accounts together cannot fund the need.
    Returns dict of per-path arrays.
    """
    Pn, N = rates.shape[0], P.N
    tau = rates[:, :N, :]  # (P, N, 4)
    gamma = np.ones((Pn, N + 1))
    gamma[:, 1:] = np.cumprod(1.0 + tau[:, :, 3], axis=1)
    scale = gamma[:, :N] / P.gamma_plan[None, :N]
    # account returns: (P, 4 accounts, N)
    R = np.einsum("jkn,pnk->pjn", P.alpha, tau)
    fak = np.einsum("kn,pnk->pn", P.alpha[0, 1:, :], np.maximum(0.0, tau[:, :, 1:]))
    stock_prev = np.roll(tau[:, :, 0], 1, axis=1)
    cgr = np.maximum(0.0, stock_prev - P.mu)
    b = np.tile(P.b0, (Pn, 1))
    magi_hist = np.zeros((Pn, N))
    ok = np.ones(Pn, bool)
    dry = np.zeros(Pn, bool)
    first_fail = np.full(Pn, -1)
    spend_real = np.zeros((Pn, N))
    tax_n = np.zeros((Pn, N)) if detail else None
    names = ("fed", "ltcg", "niit", "penalty", "state", "medicare", "Q", "taxable_ss")
    parts_n = {k: np.zeros((Pn, N)) for k in names} if detail else None
    flows_n = {k: np.zeros((Pn, N)) for k in ("x", "w0", "w1", "w2", "d", "ss")} if detail else None
    bal_n = np.zeros((Pn, 4, N + 1)) if detail else None
    if detail:
        bal_n[:, :, 0] = b
    tiny = 1e-6
    for n in range(N):
        g = gamma[:, n]
        need = (P.need_real if need_real is None else need_real) * g * P.xi[n] / P.xi[0]
        ss = P.zeta[n] * g
        s = scale[:, n]
        x_s, w_s = P.x_plan[n] * s, P.w_plan[:, n][None, :] * s[:, None]
        x = np.minimum(x_s, b[:, 1])
        w = np.minimum(w_s, b)
        short = (x_s > b[:, 1] + 1.0) | np.any(w_s > b + 1.0, axis=1)
        w[:, 1] = np.minimum(np.maximum(w[:, 1], P.rho[n] * b[:, 1]), b[:, 1] - x)
        short |= w_s[:, 1] > b[:, 1] - x + 1.0
        magi2 = magi_hist[:, n - 2] if n >= 2 else np.zeros(Pn)
        d = np.zeros(Pn)
        for _ in range(MAX_INNER):
            T, magi, parts = year_taxes(P, n, g, gamma, tau[:, n], fak[:, n], cgr[:, n], b[:, 0], w[:, 0], w[:, 1], x, d, magi2)
            cash = ss + P.other_inc[n] + w.sum(axis=1) - T
            moved = 0.0
            if mode == "fallback":
                # draw a shortfall from the accounts in order; tax-deferred dollars are
                # grossed up by a low marginal-rate guess and the loop tops up the rest
                deficit = np.maximum(0.0, need - cash)
                for j in order:
                    room = np.maximum(0.0, b[:, j] - w[:, j] - (x if j == 1 else 0.0))
                    gross = GROSS_UP if j == 1 else 1.0
                    take = np.minimum(deficit * gross, room)
                    w[:, j] += take
                    deficit = deficit - take / gross
                    moved = max(moved, float(take.max()))
            d_new = np.maximum(0.0, cash - need)
            moved = max(moved, float(np.max(np.abs(d_new - d))))
            d = d_new
            if moved < 0.5:
                break
        T, magi, parts = year_taxes(P, n, g, gamma, tau[:, n], fak[:, n], cgr[:, n], b[:, 0], w[:, 0], w[:, 1], x, d, magi2)
        cash = ss + P.other_inc[n] + w.sum(axis=1) - T
        spend = np.minimum(cash - d, need)
        funded = spend >= need * (1 - 1e-3)
        if mode == "literal":
            fail = short | ~funded
            dry |= short
        else:
            fail = ~funded
        newly = fail & ok
        first_fail[newly] = n
        ok &= ~fail
        spend_real[:, n] = spend / g
        magi_hist[:, n] = magi
        if detail:
            tax_n[:, n] = T
            for k, v in zip(names, parts, strict=True):
                parts_n[k][:, n] = v
            for k, v in (("x", x), ("w0", w[:, 0]), ("w1", w[:, 1]), ("w2", w[:, 2]), ("d", d), ("ss", ss)):
                flows_n[k][:, n] = v
        # carryover (Owl's account_carryover row, single person)
        b = np.stack(
            [
                (1 + R[:, 0, n]) * (b[:, 0] - w[:, 0] + d),
                (1 + R[:, 1, n]) * (b[:, 1] - w[:, 1] - x),
                (1 + R[:, 2, n]) * (b[:, 2] - w[:, 2] + P.xnet * x),
                (1 + R[:, 3, n]) * (b[:, 3] - w[:, 3]),
            ],
            axis=1,
        )
        b = np.maximum(b, 0.0)
        if detail:
            bal_n[:, :, n + 1] = b
    estate = b[:, 0] + b[:, 1] * (1 - P.nu) + b[:, 2] + b[:, 3] * (1 - P.nu)
    out = {
        "success": ok,
        "first_fail": first_fail,
        "dry": dry,
        "bequest_real": estate / gamma[:, N],
        "spend_real": spend_real,
        "gamma": gamma,
    }
    if detail:
        out["tax_n"] = tax_n
        out["bal_n"] = bal_n
        out["parts_n"] = parts_n
        out["flows_n"] = flows_n
        out["magi_n"] = magi_hist
    return out


# the simulator's figures from replays -------------------------------------------

EARLY_SHOCK, EARLY_YEARS, INFLATION_SHOCK, HEALTHCARE_SHOCK = -0.05, 10, 0.02, 0.02


def sustainable_spending(P: Params, rates: np.ndarray, iters: int = 16, order=(0, 1, 2)):
    """Per path, the highest flat real spending the fixed strategy (with the fallback rule)
    funds every year: bisection on the need, all paths at once."""
    lo = np.zeros(rates.shape[0])
    hi = np.full(rates.shape[0], 2.0 * P.need_real)
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        ok = replay(P, rates, mode="fallback", order=order, need_real=mid)["success"]
        lo = np.where(ok, mid, lo)
        hi = np.where(ok, hi, mid)
    return lo


def figures(P: Params, rates: np.ndarray, with_spending: bool = True, with_stress: bool = True):
    """The seven figures core.simulate reports, from replays instead of Owl solves."""
    import dataclasses

    target = P.need_real
    base = replay(P, rates, mode="fallback")
    success = base["success"]
    heirs = np.where(success, base["bequest_real"], 0.0)
    out = {"probability_of_success": float(success.mean()), "median_net_to_heirs": float(np.median(heirs))}
    if with_spending:
        spending = sustainable_spending(P, rates)
        failing = ~success
        shortfall = np.where(success, 0.0, np.clip((target - spending) / target, 0.0, 1.0))
        out["shortfall_severity"] = float(np.median(shortfall[failing])) if failing.any() else 0.0
        out["sustainable_spending"] = float(np.quantile(spending, 0.10))
    if with_stress:
        k = min(len(rates), max(10, len(rates) // 4))
        subset = rates[:k]
        base_rate = float(success[:k].mean())
        early = subset.copy()
        early[:, :EARLY_YEARS, 0] += EARLY_SHOCK
        infl = subset.copy()
        infl[:, :, 3] += INFLATION_SHOCK
        excess = (1.0 + HEALTHCARE_SHOCK) ** np.arange(P.N)
        P_hc = dataclasses.replace(P, med_excess=P.med_excess * excess)
        out["healthcare_risk"] = base_rate - float(replay(P_hc, subset)["success"].mean())
        out["early_retirement_risk"] = base_rate - float(replay(P, early)["success"].mean())
        out["inflation_risk"] = base_rate - float(replay(P, infl)["success"].mean())
    return out


# ==================================================================================== (married, step 2)
# New helpers for the married variants and counters (design D.1, B.5). medicare() above is unchanged;
# irmaa_tier repeats its tier arithmetic so the counters and VM4 can read the tier without touching it.


def irmaa_tier(P: Params, n, g, gamma_p, magi_lag2):
    """Year n's IRMAA tier (0 .. len(brackets) - 1) on every path, exactly as medicare() sets it."""
    status = P.med_status[n]
    brackets = tx.irmaaBrackets[status]
    lower = brackets[1:-1][None, :] * g[:, None]
    if P.nfrozen >= 0:
        top = brackets[-1] * (g / gamma_p[:, P.nfrozen] if n > P.nfrozen else np.ones_like(g))
    else:
        top = brackets[-1] * g
    tier = np.sum(magi_lag2[:, None] > lower, axis=1)
    return tier + ((tier == len(brackets) - 2) & (magi_lag2 >= top))


def irmaa_premium(P: Params, n, g, tier):
    """Year n's premium at a given IRMAA tier (medicare()'s formula with the tier given)."""
    if P.med_frac[n] <= 0:
        return 0.0 * g
    cum = np.concatenate([[0.0], np.cumsum(P.fees_b[1:] + P.fees_d[1:])])
    return P.med_frac[n] * g * P.med_excess[n] * (P.fees_b[0] + cum[np.asarray(tier, int)])


def plan_head(P: Params, G_n):
    """(design D.1) Plan headroom: for each plan year, the federal bracket edges at the plan's gamma for that
    year's filing status (P.delta_unit x gamma_plan, cumulated, with 0, the top of the deduction, as the lowest
    edge), tol_n = $1 x gamma_plan[n], top_n = the smallest edge >= G_n - tol_n, head_n = max(0, top_n - G_n).
    The top bracket has no edge above (Owl's last width is a large placeholder, not an edge): there head_n = 0.
    Returns head (N,), nominal on the plan's price path, and per year the signed distance of G_n to its nearest
    bracket top (edges above 0; for the at-edge count)."""
    N = P.N
    gp = np.asarray(P.gamma_plan[:N], float)
    G = np.asarray(G_n[:N], float)
    head = np.zeros(N)
    dist = np.full(N, np.inf)
    for n in range(N):
        tops = np.cumsum(P.delta_unit[:, n] * gp[n])[:-1]  # the top of every bracket but the last
        tops = tops[np.isfinite(tops)]
        edges = np.concatenate([[0.0], tops])
        tol = 1.0 * gp[n]
        cand = edges[edges >= G[n] - tol]
        head[n] = max(0.0, float(cand.min()) - G[n]) if len(cand) else 0.0
        if len(tops):
            k = int(np.argmin(np.abs(tops - G[n])))
            dist[n] = G[n] - tops[k]
    return head, dist
