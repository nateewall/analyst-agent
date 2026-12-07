"""Tier 2 of the married replay: the V0-V7 rule for two holders (design B.4 and C.5), per-person state.

A new module. replay_base.py and rules.py are imported and never changed, so single-person and Tier 1
cells are untouched. Tier 2 is for couples where both spouses hold money (the vcases couples); Tier 1
(rules.py with the holder h(n)) stays the rule for the M1 records.

State is b (paths, I, 4): per person i, taxable, pre-tax, Roth, HSA. Plan shares are per person:
fx[i, n] = x_in / b_i1n and fw[i, j, n] = w_ijn / b_ijn, with the same share() rule as rules.py (share(1, 1)
is 0, so a $1 token's conversion is not replayed). Every decision reads start-of-year information only and
no step calls Owl or any optimizer: each year is fixed arithmetic plus the one-dimensional cash and
bracket solvers rules.py already uses.

Steps of V0 for two people (the single step each one generalises is in brackets):
  1. shares [rules.rule_variant step 1]: x_i = min(fx_i b_i1, xmax) per person (Owl caps each person,
     plan.py _add_roth_conversion_limits); w_ij = fw_ij b_ij. V5 uses x_in, w_ijn x s per person.
     RMD room per person: x_i <= b_i1 - rho_eff_i b_i1, rho_eff = rho_in[i, n] rmd_on[i, n].
     HSA cap, household: sum_i w_i3 <= the year's HSA medical room (Owl's _add_hsa_medical_cap), each
     w_i3 scaled pro rata.
  2. RMD floor per person: rmd_i <= w_i1 <= b_i1 - x_i.
  3. income cap: ordinary income depends only on sum_i (w_i1 + x_i) (the penalty and the state exemption do
     not enter it), so Year2.pretax_to_target runs on the household pre-tax outflow with RMD = sum_i rmd_i.
     over = sum(w_i1 + x_i) - max(P1, RMD); conversions are cut first, pro rata to x_i, then withdrawals above
     each RMD, pro rata to w_i1 - rmd_i (VM3: the younger spouse first).
  3b. VM4: the household conversion cut, split pro rata to x_i.
  4. top-up: group rooms (taxable, pre-tax, Roth, HSA) summed over persons; the HSA group room is
     min(sum_i room_i3, cap3 - sum_i w_base_i3). The group order is the variant's (V0 taxable, pre-tax, HSA,
     Roth; V2, V6, V7 and VM5 as in rules.py). A group's take is split across persons pro rata to rooms; the
     pre-tax group first to penalty-free persons (n >= n595_i), then to the penalised (VM3: the older spouse
     first within each). V7/VM5: L is household, slot A = min(L, sum_i room_i1).
     A person under 59 1/2 while both are alive (n < min(n595_i, n_d, horizon_i)) gets no Roth top-up room
     (owner default for Owl's Roth early-withdrawal rows; counted as roth_early_blocked).
  5. surplus d: (1 - eta) d to person 0 and eta d to person 1 before n_d, all to the survivor from n_d
     (Owl's surplus_deposit rows).
Carryover per (i, j) at person i's returns. At the end of n_d - 1 the deceased's end-of-year balances move to
the survivor times phi_j (Owl's account_carryover row) and the deceased's balances become 0.

year_taxes2 is rb.year_taxes with interest and capital gains summed over persons (each at its own alpha),
the 10% penalty per person (n < n595_i) and the state retirement exemption per person
(sum_i min(re_cap_in[i, n], w_i1 + x_i)).

Refinements specific to two holders (design D.1): VM2 household xmax (optimized plan only): a spouse's share
conversion above xmax moves to the other spouse, up to min(excess, xmax - x_k, room_k), room_k = b_k1 -
max(w_k1, rmd_k) - x_k, only in a year the other spouse may convert (alive and n < horizon_k - 2), never
above the household's share total. VM2r (Tier 2 audit round 1, a sensitivity of VM2): VM2 moving conversion only
into a spouse whose Roth the plan does not draw in the next four years (no planned Roth withdrawal above $1 in
n+1..n+4, RuleParams2.roth_draw_next4: plan facts known at year 0), so a moved conversion is not drawn by the
receiving spouse's Roth share inside Owl's four-year retainer. VM3 older spouse first (both plans). VM1, VM4, VM5
and VS1 run per person as in rules.py. V6, V7 and any variant that puts Roth ahead of pre-tax are reported, not
adopted.

Tracking added in Tier 2 audit round 1 (counters only; no decision reads them; tier2-1 arrays are unchanged):
rmd_over_cap_lead_p<k> and rmd_over_cap_pre_nd_p<k> (T4 clause a, years before n_d, each rmd_over_cap path-year
once, or the dollar split), xmax_other_room_net and vm2_net_added (T3 and VM2 after the same year's income cap),
vm2r_blocked, roth_retainer_breach_p<k> (the retainer breach by person).
"""

from __future__ import annotations

import contextlib
import dataclasses
from datetime import date

import numpy as np
from owlplanner import tax_federal as tx
from owlplanner import tax_state

import replay_base as rb
import rules

TIER2_REV = "tier2-2"  # change by hand for any change of the Tier 2 rule arithmetic or its cells
# (tier2-2, Tier 2 audit round 1: VM2r and new counters; the arrays of every tier2-1 variant are unchanged)
TOL, MAXIT, EPS = rules.TOL, rules.MAXIT, rules.EPS
order_fill = rules.order_fill
PRIMARY = rules.PRIMARY
CAP_ROOM_ORDER = rules.CAP_ROOM_ORDER
ACCT = rules.ACCT


# ==================================================================================== params


@dataclasses.dataclass
class Params2(rb.Params):
    """rb.Params for two holders. Household fields as in Tier 1 (zeta, xi, tax tables, Medicare months
    summed over persons, other income summed, need, gamma_plan, med_* ...), so rb.medicare, rb.irmaa_tier,
    rb.plan_head, rules.plan_extras, rules.irmaa_guard_threshold and rules.with_medical_shock read it as they
    read a Tier 1 Params. These fields are PER PERSON here (first axis I):
      alpha (I, 4, 4, N) contiguous, n595 (I,), rho (I, N) = rho_in x rmd_on, st_re_a / st_re_b (I, N),
      x_plan (I, N), w_plan (I, 4, N), b0 (I, 4), b_plan (I, 4, N+1), d_plan (I, N), rmd_on (I, N),
      horizons (I,).
    holder is None (Tier 2 has no holder). rb.year_taxes must never be called with it (year_taxes2 is)."""

    eta: float = 0.0  # Owl's surplus share to person 1 before n_d
    phi: np.ndarray | None = None  # (4,) Owl's spousal beneficiary fractions phi_j
    yobs: np.ndarray | None = None  # (I,)
    mobs: np.ndarray | None = None
    tobs: np.ndarray | None = None
    age_order: tuple | None = None  # persons, oldest first (birth year, month, day); VM3
    tier: str = "2"


def _guards2(p):
    """The refusals Tier 2 keeps from Tier 1 (A.6), as AssertionError. Pensions (piBar_in), SPIAs, annuities,
    QCDs, contributions, ACA, a legacy gain coefficient and an optimized eta are refused. Two holders, a holder
    switch, phi below 1 and a survivor under 59 1/2 are what Tier 2 carries."""
    assert int(p.N_i) == 2, "Tier 2: two people"
    for name in ("omega_in", "netinv_in", "piBar_in", "spiaBar_in", "Lambda_in", "qcd_in"):
        assert not np.any(getattr(p, name)), f"replay prototype does not carry {name}"
    assert np.all(np.asarray(p.other_inc_in) >= 0), "replay: other income must be non-negative"
    assert not np.any(p.kappa_ijn), "replay prototype: no contributions"
    assert p.gain_fraction_in is None, "replay prototype: legacy gain coefficient only"
    assert not bool(getattr(p, "etaOptimize", False)), "replay: eta optimized (the LP splits each surplus)"
    assert p.solverOptions.get("medicarePartDBasePremium") in (None, 0)
    assert p.slcsp_annual == 0, "replay prototype: no ACA"


def params2_from_plan(plan, need_real: float) -> Params2:
    """Tier 2 params from a solved Owl plan (or a view of one: checks build them from cached plan arrays).
    The tables are _params_married's (replay_base.py), evaluated the same way; the per-person fields keep the
    person axis. For one person holding everything (an M1 record), person 0's fields equal Tier 1's."""
    p = plan
    _guards2(p)
    N = int(p.N_n)
    I = int(p.N_i)
    nd = int(p.n_d)
    rmd_on = np.array([[(p.beta_ij[i, 1] > 0) and (n < int(p.horizons[i])) for n in range(N)] for i in range(I)])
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
        st_re_a = np.asarray(re_a, float)[:, :N].copy()  # (I, N): each person's own cap
        st_re_b = np.asarray(re_b, float)[:, :N].copy()
        assert st_re_a.shape == (I, N), f"re_cap_in shape {st_re_a.shape}"
        assert not np.any(s1["pe_cap_in"]), "replay prototype: no pension exemption"
        st_theta = s1["theta_tn"]
        st_tax_ss, st_conv = s1["tax_ss_n"], s1["conv_n"]
        st_fed_sd, st_bonus = s1["fed_sd_n"], s1["senior_bonus_n"]
    else:
        z = np.zeros((1, N))
        st_theta = st_delta_a = st_delta_b = z
        st_sigma_a = st_sigma_b = st_credit_a = st_credit_b = np.zeros(N)
        st_re_a = np.zeros((I, N))
        st_re_b = np.zeros((I, N))
        st_tax_ss = np.ones(N, bool)
        st_conv = np.full(N, "exemption", dtype=object)
        st_fed_sd = st_bonus = np.zeros(N, bool)
    thisyear = date.today().year
    months = tx.medicareMonths(p.yobs, p.horizons, N, p.mobs, p.tobs, thisyear)
    include_d = p.solverOptions.get("includeMedicarePartD", True)
    # per person, built as Tier 1 builds its holder's alpha (np.stack on the year axis), then stacked: each
    # person's (4, 4, N) block is C-contiguous with Tier 1's strides
    alpha = np.stack([np.stack([p.alpha_ijkn[i, :, :, n] for n in range(N)], axis=-1) for i in range(I)], axis=0)
    rho = np.array([[p.rho_in[i, n] * float(rmd_on[i, n]) for n in range(N)] for i in range(I)])
    yobs = np.asarray(p.yobs, int).copy()
    mobs = np.asarray(p.mobs, int).copy()
    tobs = np.asarray(p.tobs, int).copy()
    order = tuple(sorted(range(I), key=lambda i: (int(yobs[i]), int(mobs[i]), int(tobs[i]), i)))
    return Params2(
        N=N,
        alpha=alpha,
        mu=float(p.mu),
        xnet=float(p.xnet),
        nu=float(p.nu),
        n595=np.asarray(p.n595, int).copy(),
        rho=rho,
        zeta=np.asarray(p.zeta_in)[:, :N].sum(0),
        xi=np.asarray(p.xi_n)[:N].copy(),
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
        x_plan=np.asarray(p.x_in, float)[:, :N].copy(),
        w_plan=np.asarray(p.w_ijn, float)[:, :, :N].copy(),
        gamma_plan=np.asarray(p.gamma_n, float).copy(),
        need_real=float(need_real),
        b0=np.asarray(p.beta_ij, float).copy(),
        other_inc=np.asarray(p.other_inc_in)[:, :N].sum(0).astype(float),
        other_med_k=float(getattr(p, "other_medical_k", 0.0) or 0.0),
        med_rate=float(getattr(p, "medical_excess", 0.0) or 0.0),
        yob=int(yobs[0]),
        yob2=int(yobs[1]),
        I=I,
        n_d=nd,
        i_d=int(p.i_d),
        i_s=int(p.i_s),
        horizons=np.asarray(p.horizons, int).copy(),
        holder=None,
        rmd_on=rmd_on,
        b_plan=np.asarray(p.b_ijn, float).copy(),
        d_plan=np.asarray(p.d_in, float)[:, :N].copy(),
        eta=float(p.eta),
        phi=np.asarray(p.phi_j, float).copy(),
        yobs=yobs,
        mobs=mobs,
        tobs=tobs,
        age_order=order,
    )


@dataclasses.dataclass
class RuleParams2:
    """rules.RuleParams for Tier 2: plan shares and plan facts per person where they differ."""

    P: Params2
    b_plan: np.ndarray  # (I, 4, N+1) Owl's start-of-year balances per person
    d_plan: np.ndarray  # (I, N) Owl's deposits per person
    O_plan: np.ndarray  # (N,) Owl's household ordinary income G_n + e_n
    xmax: float  # per-person nominal conversion cap; 0 when the plan converts nothing
    fx: np.ndarray  # (I, N)
    fw: np.ndarray  # (I, 4, N)
    tau_exp: np.ndarray | None = None  # (N, 4) the plan's own rates (start-of-year view)
    head: np.ndarray | None = None  # (N,) household bracket headroom (rb.plan_head on Owl's G_n)
    magi_plan: np.ndarray | None = None
    irmaa_plan_tier: np.ndarray | None = None
    n_d: int | None = None
    roth_x_past: np.ndarray | None = None  # (I, 5) conversions before year 0, per person (Owl's myRothX_in)
    # (I, N) (Tier 2 audit round 1, VM2r) the plan draws person i's Roth (w_plan[i, 2, m] > $1) in some year m of
    # n+1..n+4: a conversion moved to i in year n would then be drawn inside Owl's four-year retainer
    roth_draw_next4: np.ndarray | None = None


def share(num, den):
    """rules.rule_params's share rule (share(1, 1) = 0)."""
    return np.where(den > 1.0, num / np.maximum(den, 1.0), np.where(num > 1.0, 1.0, 0.0))


def rule_params2(plan, need_real: float, xmax_option: float):
    """(RuleParams2, plan facts) from a solved plan (or a view of one)."""
    P = params2_from_plan(plan, need_real)
    N = P.N
    b = P.b_plan
    x, w = P.x_plan, P.w_plan
    fx = np.clip(share(x, b[:, 1, :N]), 0.0, 1.0)
    fw = np.clip(share(w, b[:, :, :N]), 0.0, 1.0)
    converts = bool(np.any(x > 1.0))
    extra, facts = rules.plan_extras(P, plan.G_n, plan.MAGI_n, plan.M_n, int(plan.n_d), None)
    past = np.asarray(plan.myRothX_in, float)[:, -5:].copy()
    extra["roth_x_past"] = past
    facts["roth_x_past"] = [[float(v) for v in row] for row in past]
    wr = P.w_plan[:, 2, :]
    nxt = np.zeros((int(P.I), N), bool)
    for n in range(N):
        ahead = wr[:, n + 1:n + 5]
        if ahead.shape[1]:
            nxt[:, n] = np.any(ahead > 1.0, axis=1)
    R = RuleParams2(
        P=P,
        b_plan=b.copy(),
        d_plan=P.d_plan.copy(),
        O_plan=(np.asarray(plan.G_n)[:N] + np.asarray(plan.e_n)[:N]).astype(float),
        xmax=float(xmax_option) if converts else 0.0,
        fx=fx,
        fw=fw,
        tau_exp=np.asarray(plan.tau_kn, float)[:, :N].T.copy(),
        roth_draw_next4=nxt,
        **extra,
    )
    return R, facts


# ==================================================================================== year


def hh(a):
    """Household sum over the person axis (axis 1), a left fold (person 0 + person 1 + ...)."""
    out = a[:, 0]
    if a.shape[1] == 1:
        return out.copy()
    for i in range(1, a.shape[1]):
        out = out + a[:, i]
    return out


def year_taxes2(P: Params2, n, g, gamma_p, fak, cgr, b_tx, w0, w1, x, d, magi_lag2):
    """rb.year_taxes for two holders. fak, b_tx, w0, w1, x, d are (paths, I). Differences from rb.year_taxes:
    interest and Q summed over persons, each at its own alpha (fak_i, the stock share alpha[i, 0, 0, n]);
    the 10% penalty per person (n < n595_i); the state exemption per person, sum_i min(re_cap_i, w_i1 + x_i).
    Everything else is rb.year_taxes's arithmetic on W1 = sum_i w_i1 and X = sum_i x_i."""
    I = b_tx.shape[1]
    interest = Q = penalty = None
    for i in range(I):
        a_stock = P.alpha[i, 0, 0, n]
        held = b_tx[:, i] - w0[:, i] + d[:, i]
        it = fak[:, i] * held
        q = P.mu * held * a_stock + cgr * w0[:, i] * a_stock
        pen = 0.1 * w1[:, i] if n < P.n595[i] else 0.0 * w1[:, i]
        interest = it if interest is None else interest + it
        Q = q if Q is None else Q + q
        penalty = pen if penalty is None else penalty + pen
    W1 = hh(w1)
    X = hh(x)
    ss = P.zeta[n] * g
    non_ss = W1 + X + interest + P.other_inc[n]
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
    fed = rb._bracket_tax(G, P.delta_unit[:, n][None, :] * g[:, None], P.theta[:, n])
    room15 = np.maximum(0.0, P.cg_unit[n, 0] * g + sigma - G - e)
    room20 = np.maximum(0.0, P.cg_unit[n, 1] * g + sigma - G - e)
    q0 = np.minimum(Q, room15)
    q01 = np.minimum(Q, np.maximum(room20, q0))
    ltcg = 0.15 * (q01 - q0) + 0.20 * (Q - q01)
    niit = tx.niitRate * np.maximum(0.0, np.minimum(magi - P.niit_thr[n], np.maximum(0.0, interest) + Q))
    if P.has_state:
        st_agi = G + e + Q
        if not P.st_tax_ss[n]:
            st_agi = st_agi - taxable_ss
        if P.st_conv[n] == "excluded":
            st_agi = st_agi - X
        gm1 = g - 1.0
        if P.st_fed_sd[n]:
            st_sigma = sigma if P.st_bonus[n] else sigma_nb
        else:
            st_sigma = P.st_sigma_a[n] + P.st_sigma_b[n] * gm1
        st_re = None
        for i in range(I):
            cap = P.st_re_a[i, n] + P.st_re_b[i, n] * gm1
            eligible = w1[:, i] + (x[:, i] if P.st_conv[n] == "exemption" else 0.0)
            r = np.minimum(cap, eligible)
            st_re = r if st_re is None else st_re + r
        st_ti = np.maximum(0.0, st_agi - st_sigma - st_re)
        widths = P.st_delta_a[:, n][None, :] + P.st_delta_b[:, n][None, :] * gm1[:, None]
        st = rb._bracket_tax(st_ti, widths, P.st_theta[:, n])
        credit = P.st_credit_a[n] + P.st_credit_b[n] * gm1
        st = np.maximum(0.0, st - credit)
    else:
        st = 0.0 * g
    med = rb.medicare(P, n, g, gamma_p, magi_lag2)
    total = fed + ltcg + niit + penalty + st + med
    return total, magi, (fed, ltcg, niit, penalty, st, med, Q, taxable_ss)


def deposit_shares(P: Params2, n):
    """(I,) Owl's surplus_deposit split in year n: (1 - eta, eta) before n_d, all to the survivor from n_d."""
    I = int(P.I)
    if n < int(P.n_d):
        s = np.zeros(I)
        s[0] = 1.0 - P.eta
        s[1] = P.eta
        return s
    s = np.zeros(I)
    s[int(P.i_s)] = 1.0
    return s


class Year2:
    """rules.Year for state b (paths, I, 4): taxes and cash sum persons, fill masks with active[:, None, None]
    (w) and active[:, None] (x), fak is per person (paths, I)."""

    def __init__(self, R, n, g, gamma, fak, cgr, b, need, magi2):
        self.R, self.P, self.n = R, R.P, n
        self.g, self.gamma, self.fak, self.cgr, self.b = g, gamma, fak, cgr, b
        self.need, self.magi2 = need, magi2
        self.inc = self.P.zeta[n] * g + self.P.other_inc[n]
        self.evals = 0
        self.tol = TOL
        self.last_f0 = None
        self._hsa_room = None
        self.dshare = deposit_shares(self.P, n)

    def dsplit(self, d):
        """The year's surplus d (scalar or (paths,)) split over persons, (paths, I)."""
        d = np.broadcast_to(np.asarray(d, float), self.g.shape)
        return d[:, None] * self.dshare[None, :]

    @contextlib.contextmanager
    def start_of_year_view(self):
        """rules.Year.start_of_year_view per person: fak_i at the plan's expected yields for year n (each
        person's own alpha), and in year 0 the plan's own capital-gain rate."""
        te = self.R.tau_exp
        if te is None:
            raise ValueError("RuleParams2.tau_exp is not set")
        n, P = self.n, self.P
        fak0, cgr0 = self.fak, self.cgr
        Pn = self.g.shape[0]
        vals = [float(P.alpha[i, 0, 1:, n] @ np.maximum(0.0, te[n, 1:])) for i in range(int(P.I))]
        self.fak = np.stack([np.full(Pn, v) for v in vals], axis=1)
        if n == 0:
            self.cgr = np.full(np.shape(cgr0), max(0.0, float(te[-1, 0]) - P.mu))
        try:
            yield
        finally:
            self.fak, self.cgr = fak0, cgr0

    def hsa_room(self):
        """The household HSA medical cap (Owl's _add_hsa_medical_cap: total HSA withdrawals of both persons)."""
        if self._hsa_room is None:
            med = rb.medicare(self.P, self.n, self.g, self.gamma, self.magi2)
            self._hsa_room = med + self.P.other_med_k * self.g * self.P.med_excess[self.n]
        return self._hsa_room

    def _taxes(self, w, x, d):
        return year_taxes2(self.P, self.n, self.g, self.gamma, self.fak, self.cgr, self.b[:, :, 0], w[:, :, 0],
                           w[:, :, 1], x, self.dsplit(d), self.magi2)

    def taxes(self, w, x, d):
        self.evals += 1
        return self._taxes(w, x, d)

    def cash(self, w, x, d):
        T, magi, parts = self.taxes(w, x, d)
        return self.inc + hh(w).sum(axis=1) - T, T, magi, parts

    def fill(self, alloc, Emax, E0=None):
        """rules.Year.fill with person-shaped w (paths, I, 4) and x (paths, I)."""
        Pn = Emax.shape[0]
        E = np.zeros(Pn)
        w, x = alloc(E)
        c = self.cash(w, x, 0.0)[0]
        f = c - self.need
        lo, hi = np.zeros(Pn), Emax.copy()
        need_more = f < -self.tol
        if not need_more.any():
            return E, w, x
        slope = np.full(Pn, 0.8)
        if E0 is not None:
            En = np.where(need_more, np.clip(E0, 0.0, Emax), 0.0)
        else:
            En = np.where(need_more, np.clip(-f / slope, 0.0, Emax), 0.0)
        active = need_more.copy()
        for _ in range(MAXIT):
            wn, xn = alloc(En)
            fn = self.cash(wn, xn, 0.0)[0] - self.need
            dE = En - E
            ok = active & (np.abs(dE) > 1e-9)
            slope = np.where(ok, np.clip((fn - f) / np.where(ok, dE, 1.0), 0.05, 2.0), slope)
            lo = np.where(active & (fn < 0), En, lo)
            hi = np.where(active & (fn >= 0), En, hi)
            E, f = np.where(active, En, E), np.where(active, fn, f)
            w = np.where(active[:, None, None], wn, w)
            x = np.where(active[:, None], xn, x)
            done = (np.abs(f) <= self.tol) | ((f < 0) & (E >= Emax - 1e-6)) | (hi - lo < 1e-3)
            active &= ~done
            if not active.any():
                break
            step = E - f / slope
            inside = (step > lo) & (step < hi)
            En = np.where(active, np.where(inside, step, 0.5 * (lo + hi)), E)
        short = (f < -self.tol) & (hi < Emax - 1e-6)
        if short.any():
            E = np.where(short, hi, E)
            w2, x2 = alloc(E)
            w = np.where(short[:, None, None], w2, w)
            x = np.where(short[:, None], x2, x)
        return E, w, x

    def pretax_to_target(self, w, target, lo_p1, hi_p1):
        """rules.Year.pretax_to_target on the household pre-tax outflow P1: ordinary income depends only on
        sum_i (w_i1 + x_i), so P1 is put on person 0's withdrawal with every other pre-tax flow at 0."""
        Pn, I = w.shape[0], w.shape[1]
        x0 = np.zeros((Pn, I))

        def O_of(p1):
            ww = w.copy()
            ww[:, :, 1] = 0.0
            ww[:, 0, 1] = p1
            T, magi, parts = self.taxes(ww, x0, 0.0)
            return magi - parts[6]

        p = lo_p1.copy()
        f = O_of(p) - target
        self.last_f0 = f
        active = (f < -TOL) & (hi_p1 > lo_p1 + 1e-6)
        if not active.any():
            return p
        lo, hi = p.copy(), hi_p1.copy()
        slope = np.ones_like(p)
        pn = np.where(active, np.clip(p - f, lo_p1, hi_p1), p)
        for _ in range(MAXIT):
            fn = O_of(pn) - target
            dp = pn - p
            ok = active & (np.abs(dp) > 1e-9)
            slope = np.where(ok, np.clip((fn - f) / np.where(ok, dp, 1.0), 0.5, 3.0), slope)
            lo = np.where(active & (fn < 0), pn, lo)
            hi = np.where(active & (fn >= 0), pn, hi)
            p, f = np.where(active, pn, p), np.where(active, fn, f)
            done = (np.abs(f) <= TOL) | ((f < 0) & (p >= hi_p1 - 1e-6)) | (hi - lo < 1e-3)
            active &= ~done
            if not active.any():
                break
            step = p - f / slope
            inside = (step > lo) & (step < hi)
            pn = np.where(active, np.where(inside, step, 0.5 * (lo + hi)), p)
        return np.minimum(p, hi_p1)


# ==================================================================================== splits


def split_prorata(total, rooms):
    """total (paths,) over persons pro rata to rooms (paths, I): share = room_i / sum, then total x share
    (a person who holds all the room gets total x 1.0, exactly the total). Nothing where the rooms sum to 0."""
    R = hh(rooms)
    pos = R > 0
    frac = np.where(pos[:, None], rooms / np.where(pos, R, 1.0)[:, None], 0.0)
    return total[:, None] * frac


def split_seq(total, rooms, seq):
    """total over persons in the order seq, each up to its room."""
    out = np.zeros_like(rooms)
    rem = total.copy()
    for i in seq:
        t = np.minimum(rem, rooms[:, i])
        out[:, i] = t
        rem = rem - t
    return out


def split(total, rooms, seq=None):
    return split_prorata(total, rooms) if seq is None else split_seq(total, rooms, seq)


def split_pretax(total, rooms, free, seq=None):
    """The pre-tax group's take over persons: penalty-free persons (free, (I,) bool) first, then the
    penalised; within each sub-slot pro rata to rooms (or in the order seq, VM3). When one sub-slot has no
    room the other takes the whole total."""
    fr = np.asarray(free, bool)[None, :]
    rA = np.where(fr, rooms, 0.0)
    rB = np.where(fr, 0.0, rooms)
    RA, RB = hh(rA), hh(rB)
    tA = np.where(RB > 0, np.minimum(total, RA), total)
    tB = total - tA
    return split(tA, rA, seq) + split(tB, rB, seq)


# ==================================================================================== variants


@dataclasses.dataclass(frozen=True)
class Variant2(rules.Variant):
    """rules.Variant plus the two switches specific to two holders (V0 defaults)."""

    household_xmax: bool = False  # VM2
    older_first: bool = False  # VM3
    retainer_guard: bool = False  # VM2r: VM2's move only into a spouse with no planned Roth draw in n+1..n+4

    def __post_init__(self):
        super().__post_init__()
        if self.household_xmax and not (self.conversions and self.optimized_only and self.step1 == "shares"):
            raise ValueError("Variant2.household_xmax needs conversions and shares, on the optimized plan only")
        if self.retainer_guard and not self.household_xmax:
            raise ValueError("Variant2.retainer_guard is a condition on VM2's move (household_xmax)")


VARIANTS2 = {k: Variant2(**dataclasses.asdict(v)) for k, v in rules.VARIANTS.items()}
VARIANTS2["VM2"] = Variant2("VM2", "V0 with a household conversion cap: a spouse's share conversion above xmax moves "
                                   "to the other spouse's pre-tax room (each still <= xmax, never above the household's "
                                   "share total)", optimized_only=True, household_xmax=True)
VARIANTS2["VM3"] = Variant2("VM3", "V0 with the older spouse first: the top-up takes pre-tax from the older spouse "
                                   "first (within the penalty-free and penalised sub-slots) and the income cap cuts the "
                                   "younger spouse's conversion and withdrawal first", older_first=True)
VARIANTS2["VM2r"] = Variant2("VM2r", "VM2 moving conversion only to a spouse whose Roth the plan does not draw in the "
                                     "next four years (no planned Roth withdrawal above $1 in n+1..n+4), so the moved "
                                     "conversion stays outside the receiving spouse's Roth draws inside Owl's four-year "
                                     "retainer", optimized_only=True, household_xmax=True, retainer_guard=True)
TIER2_VARIANTS = ("VM2", "VM2r", "VM3")

NEW2 = ("income_cap_cut_p1", "income_cap_cut_p2", "xmax_p1", "xmax_p2", "rmd_floor_p1", "rmd_floor_p2",
        "hsa_cap_joint", "deceased_share_after_death", "roth_early_blocked", "roth_early_blocked_binding",
        "xmax_other_room", "vm2_moved", "topup_pretax_p1", "topup_pretax_p2",
        # (Tier 2 audit round 1)
        "rmd_over_cap_lead_p1", "rmd_over_cap_lead_p2", "rmd_over_cap_pre_nd_p1", "rmd_over_cap_pre_nd_p2",
        "xmax_other_room_net", "vm2_net_added", "vm2r_blocked", "roth_retainer_breach_p1", "roth_retainer_breach_p2")
EVENTS2 = rules.EVENTS + NEW2
EVENT_DOC2 = dict(rules.EVENT_DOC)
EVENT_DOC2.update({
    "_tier2": "Tier 2: every event of rules.EVENT_DOC is household (summed over persons; a per-person condition "
              "counts the path-year when it holds for either person). rmd_over_cap_p<k> counts an rmd_over_cap "
              "path-year for EVERY person with an RMD that year (a year where both have RMDs counts for both, so "
              "its path-years are not additive and include survivor years after n_d); only its dollars are split "
              "pro rata to each person's RMD (they add up to rmd_over_cap's). For T4 clause (a) use "
              "rmd_over_cap_lead_p<k> (each path-year once, years before n_d) or rmd_over_cap_pre_nd_p<k> dollars. "
              "roth_retainer_breach uses each person's own conversions and Roth returns (by person: "
              "roth_retainer_breach_p<k>).",
    "income_cap_cut_p<k>": "the income cap cut person k's conversion or pre-tax withdrawal; $ cut",
    "xmax_p<k>": "person k's conversion share exceeded maxRothConversion; $ clipped",
    "rmd_floor_p<k>": "person k's pre-tax share was raised to the RMD; $ added",
    "hsa_cap_joint": "the household HSA cap (sum of both persons' HSA shares) clipped the shares; $ blocked",
    "deceased_share_after_death": "a flow or balance on the deceased from n_d on (must be 0); $ = flows + balances",
    "roth_early_blocked": "the top-up ran while a person under 59 1/2 (both alive) held Roth top-up room that Tier "
                          "2 blocks (Owl's Roth early-withdrawal rows); $ = blocked room",
    "roth_early_blocked_binding": "the block could have mattered: $ = min(blocked room, unmet gap + top-up taken from "
                                  "groups after Roth)",
    "xmax_other_room": "a person's conversion share is clipped at xmax while the other spouse may convert that year, "
                       "has pre-tax room and is below xmax (trigger T3); $ = what VM2 would move",
    "vm2_moved": "VM2 moved conversion from a capped spouse to the other; $ moved (before the year's income cap)",
    "rmd_over_cap_lead_p<k>": "an rmd_over_cap path-year before n_d (both spouses alive), counted once, for the spouse "
                              "with the larger RMD that year (equal RMDs: person 1); $ = the year's excess f0",
    "rmd_over_cap_pre_nd_p<k>": "rmd_over_cap before n_d while person k has an RMD; $ = f0 split pro rata to the RMDs "
                                "(the dollar split of the years both spouses are alive; path-years not additive)",
    "xmax_other_room_net": "the part of xmax_other_room that survives the same year's household income cap: "
                           "clip(max(P1cap - W1, 0) - X_base, 0, moved) with W1 the pre-tax withdrawals after the RMD "
                           "floor and X_base the household conversion without the move; no cap: all of it",
    "vm2_net_added": "VM2's net added conversion after the year's income cap (its final household conversion minus "
                     "the one without the move, same state); $ added",
    "vm2r_blocked": "VM2r: a move VM2 would make, blocked because the receiving spouse's Roth is drawn by the plan "
                    "in n+1..n+4; $ blocked",
    "roth_retainer_breach_p<k>": "roth_retainer_breach on person k's own Roth (floor from k's own conversions)",
    "topup_pretax_p<k>": "the top-up drew person k's pre-tax money; $ drawn",
})
PP_EVENTS2 = rules.PP_EVENTS + NEW2


def computed_events2(V: Variant2):
    out = set(rules.computed_events(V)) | set(NEW2)
    if not V.income_cap:
        out -= {"income_cap_cut_p1", "income_cap_cut_p2"}
    if not V.hsa_cap:
        out -= {"hsa_cap_joint"}
    if not V.income_cap:
        out -= {"rmd_over_cap_lead_p1", "rmd_over_cap_lead_p2", "rmd_over_cap_pre_nd_p1", "rmd_over_cap_pre_nd_p2"}
    if not V.household_xmax:
        out -= {"vm2_moved", "vm2_net_added"}
    if not V.retainer_guard:
        out -= {"vm2r_blocked"}
    if not V.conversions or V.step1 != "shares":
        out -= {"xmax_other_room", "xmax_other_room_net", "vm2_moved", "vm2_net_added", "vm2r_blocked"}
    return sorted(out)


class Counters2(rules.Counters):
    """rules.Counters over EVENTS2."""

    def __init__(self, Pn, N):
        self.Pn, self.N = Pn, N
        self.ev = {e: {"py": 0, "ever": np.zeros(Pn, bool), "usd": 0.0, "by_year": np.zeros(N, int),
                       "pp_years": np.zeros(Pn, int), "pp_usd": np.zeros(Pn)} for e in EVENTS2}
        self.guard_cut = {}

    def summary(self, V):
        comp = set(computed_events2(V))
        return {
            "path_years_total": self.Pn * self.N,
            "paths_total": self.Pn,
            "events": {name: {"computed": name in comp, "path_years": e["py"], "paths": int(e["ever"].sum()),
                              "usd_real": round(e["usd"], 2), "by_year": e["by_year"].tolist()}
                       for name, e in self.ev.items()},
        }

    def per_path(self):
        return {name: {"years": self.ev[name]["pp_years"], "usd_real": self.ev[name]["pp_usd"]}
                for name in PP_EVENTS2}


# ==================================================================================== the rule


def can_convert(P: Params2, i, n):
    """Owl lets person i convert in year n: alive and not in the last two years alive (plan.py 3459-3464)."""
    return n < int(P.horizons[i]) - 2


def roth_blocked_persons(P: Params2, n):
    """Persons whose Roth top-up Tier 2 blocks in year n: under 59 1/2 while both are alive (Owl's Roth
    early-withdrawal rows run for n < min(n595_i, n_d, horizon_i))."""
    return [i for i in range(int(P.I)) if n < min(int(P.n595[i]), int(P.n_d), int(P.horizons[i]))]


def rule_variant2(Y: Year2, s, V: Variant2, track=False):
    """One year of a variant for two holders on every path. Returns (w (P, I, 4), x (P, I), info)."""
    R, P, n, b = Y.R, Y.P, Y.n, Y.b
    Pn, I = b.shape[0], b.shape[1]
    info = {} if track else None
    b1 = b[:, :, 1]
    older = P.age_order
    younger = tuple(reversed(older))
    # 1. shares (or fixed real dollars for V5), per person
    if V.step1 == "shares":
        x_share = R.fx[:, n][None, :] * b1
        x = np.minimum(x_share, R.xmax)
        w = R.fw[:, :, n][None, :, :] * b
    else:
        x_share = P.x_plan[:, n][None, :] * s[:, None]
        x = np.minimum(np.minimum(x_share, R.xmax), b1)
        w_fix = P.w_plan[:, :, n][None, :, :] * s[:, None, None]
        w = np.minimum(w_fix, b)
        if track:
            info["fixed_clip"] = hh(np.maximum(0.0, w_fix - b).sum(axis=2)) + hh(
                np.maximum(0.0, np.minimum(x_share, R.xmax) - b1))
    # VM2 (T3 tracking for every variant with conversions and shares): a spouse's excess over xmax, the other
    # spouse's room to take it
    rmd0 = np.minimum(P.rho[:, n][None, :] * b1, b1)
    other_room = np.zeros(Pn)
    moved = np.zeros(Pn)
    guard_blocked = np.zeros(Pn)
    x_nomove = None
    if V.step1 == "shares" and V.conversions and I == 2 and np.isfinite(R.xmax):
        excess = np.maximum(0.0, x_share - x)
        if V.household_xmax and track:
            x_nomove = x.copy()
        for i in range(I):
            k = 1 - i
            if not can_convert(P, k, n):
                continue
            room_k = np.maximum(0.0, b1[:, k] - np.maximum(w[:, k, 1], rmd0[:, k]) - x[:, k])
            mv = np.minimum(np.minimum(excess[:, i], np.maximum(0.0, R.xmax - x[:, k])), room_k)
            if V.retainer_guard and R.roth_draw_next4 is not None and bool(R.roth_draw_next4[k, n]):
                guard_blocked = guard_blocked + mv
                mv = np.zeros_like(mv)
            other_room = other_room + mv
            if V.household_xmax:
                x[:, k] = x[:, k] + mv
                excess[:, i] = excess[:, i] - mv
                moved = moved + mv
    if not V.conversions:
        x = np.zeros_like(x)
    rmd_room = np.maximum(0.0, b1 - P.rho[:, n][None, :] * b1)
    if track:
        info["rmd_room_cut"] = np.maximum(0.0, x - rmd_room)
        info["other_room"], info["vm2_moved"] = other_room, moved
        info["guard_blocked"] = guard_blocked
        info["room_net"] = other_room  # no income cap: every move survives (step 3 overwrites it)
    x = np.minimum(x, rmd_room)
    if x_nomove is not None:
        x_nomove = np.minimum(x_nomove, rmd_room)
    if track:
        info["x_share"], info["w_share"] = x_share, w.copy()
    cap3 = None
    if V.hsa_cap and np.any(b[:, :, 3] > 0):
        cap3 = Y.hsa_room()
        w3 = w[:, :, 3]
        new3 = np.minimum(hh(w3), cap3)
        w[:, :, 3] = split_prorata(new3, w3)
    # 2. RMD floor, per person
    rmd = rmd0
    if track:
        info["rmd"], info["x_pre_cap"] = rmd, x
        info["short_pretax"] = np.maximum(0.0, np.maximum(w[:, :, 1], rmd) - (b1 - x))
    w[:, :, 1] = np.minimum(np.maximum(w[:, :, 1], rmd), b1 - x)
    if track:
        info["w1_floor"] = w[:, :, 1].copy()
    # 3. income cap on the household pre-tax outflow
    P1cap = None
    target = None
    RMD = hh(rmd)
    if V.income_cap:
        if V.cap_target == "plan" or not rules._edge_year(R, V, n):
            target = R.O_plan[n] * s
        else:
            target = (R.O_plan[n] + R.head[n]) * s
        with Y.start_of_year_view():
            P1 = Y.pretax_to_target(w, target, RMD, hh(b1))
        W1 = hh(w[:, :, 1])
        X = hh(x)
        if track:
            # what of xmax_other_room (VM2: of the move) survives this cap, the same state (tracking only):
            # the year's final conversion is min(X, H), H = max(0, P1cap - W1); the move adds
            # min(X_base + moved, H) - min(X_base, H) = clip(H - X_base, 0, moved)
            H = np.maximum(0.0, np.maximum(P1, RMD) - W1)
            X_base = hh(x_nomove) if x_nomove is not None else X
            info["room_net"] = np.clip(H - X_base, 0.0, other_room)
        over = np.maximum(0.0, W1 + X - np.maximum(P1, RMD))
        cut = np.minimum(over, X)
        cut_i = split(cut, x, younger if V.older_first else None)
        x = x - cut_i
        ex = np.maximum(0.0, w[:, :, 1] - rmd)
        wcut = np.minimum(over - cut, hh(ex))
        wcut_i = split(wcut, ex, younger if V.older_first else None)
        w[:, :, 1] = w[:, :, 1] - wcut_i
        P1cap = np.maximum(P1, RMD)
        if track:
            info["cut"], info["wcut"], info["f0"] = cut, wcut, Y.last_f0
            info["cut_i"], info["wcut_i"] = cut_i, wcut_i
    # 3b. VM4 (household cut, pro rata to x_i)
    thr = None
    if V.irmaa_guard:
        x, gcut, thr = _irmaa_guard2(Y, s, w, x)
        if track:
            info["irmaa_cut"] = gcut
    # 4. top-up over group rooms
    rmd2 = P.rho[:, n][None, :] * b1
    w_base = w.copy()
    w_base[:, :, 1] = np.minimum(np.maximum(w_base[:, :, 1], rmd2), b1 - x)
    rooms = np.maximum(0.0, b - w_base)
    rooms[:, :, 1] = np.maximum(0.0, rooms[:, :, 1] - x)
    blocked = np.zeros(Pn)
    for i in roth_blocked_persons(P, n):
        blocked = blocked + rooms[:, i, 2]
        rooms[:, i, 2] = 0.0
    G = hh(rooms)
    if cap3 is not None:
        room3_free = G[:, 3].copy()
        G[:, 3] = np.minimum(G[:, 3], np.maximum(0.0, cap3 - hh(w_base[:, :, 3])))
    L = np.maximum(0.0, P1cap - (hh(w_base[:, :, 1]) + hh(x))) if P1cap is not None else None
    free = np.array([n >= int(P.n595[i]) for i in range(I)])
    seq = older if V.older_first else None

    def to_persons(gt):
        take = np.empty_like(rooms)
        take[:, :, 0] = split_prorata(gt[:, 0], rooms[:, :, 0])
        take[:, :, 1] = split_pretax(gt[:, 1], rooms[:, :, 1], free, seq)
        take[:, :, 2] = split_prorata(gt[:, 2], rooms[:, :, 2])
        take[:, :, 3] = split_prorata(gt[:, 3], rooms[:, :, 3])
        return take

    if V.topup in CAP_ROOM_ORDER:
        slot_a = np.minimum(L, G[:, 1])
        slots = np.stack([G[:, 0], slot_a, G[:, 3], G[:, 2], G[:, 1] - slot_a], axis=1)
        sorder = CAP_ROOM_ORDER[V.topup]

        def alloc(E):
            e = order_fill(E, slots, order=sorder)
            gt = np.stack([e[:, 0], e[:, 1] + e[:, 4], e[:, 3], e[:, 2]], axis=1)
            return w_base + to_persons(gt), x
    else:
        order = V.order

        def alloc(E):
            return w_base + to_persons(order_fill(E, G, order)), x

    E, w, x = Y.fill(alloc, G.sum(axis=1))
    if track:
        take = w - w_base
        info["E"], info["take"] = E, take
        info["cap3"] = cap3
        if cap3 is not None:
            info["room3_extra"] = room3_free - G[:, 3]
        info["rooms"], info["G"], info["L"] = rooms, G, L
        info["roth_blocked"] = blocked
        if V.topup in CAP_ROOM_ORDER:
            info["slots"], info["e5"] = slots, order_fill(E, slots, order=sorder)
            info["sorder"] = sorder
        if P1cap is not None:
            with Y.start_of_year_view():
                o_cut = _ordinary_income2(Y, w_base, x)
                o_end = _ordinary_income2(Y, w, x)
                if thr is not None:
                    fin = np.isfinite(thr)
                    m_before = _magi2(Y, w_base, x)
                    m_end = _magi2(Y, w, x)
                    info["irmaa_short"] = np.where(fin, m_before - thr, -np.inf)
                    info["irmaa_undone"] = np.where(fin, m_end - np.maximum(thr, m_before), -np.inf)
            info["income_excess"] = o_end - np.maximum(target, o_cut)
    return w, x, info


def _magi2(Y: Year2, w, x):
    return Y._taxes(w, x, 0.0)[1]


def _ordinary_income2(Y: Year2, w, x):
    _, magi, parts = Y._taxes(w, x, 0.0)
    return magi - parts[6]


def _irmaa_guard2(Y: Year2, s, w, x):
    """rules._irmaa_guard on the household conversion; the cut is split pro rata to x_i (x_i = X_new x share_i)."""
    thr = rules.irmaa_guard_threshold(Y, s)
    X = hh(x)
    has = np.isfinite(thr) & (X > 0)
    if not has.any():
        return x, np.zeros_like(X), thr
    with Y.start_of_year_view():
        _, magi, parts = Y.taxes(w, x, 0.0)
        over = has & (magi > thr - rules.IRMAA_MARGIN)
        if not over.any():
            return x, np.zeros_like(X), thr
        Q = parts[6]
        tgt = np.where(over, thr - Q - rules.IRMAA_MARGIN, np.inf)
        W1 = hh(w[:, :, 1])
        lo = W1.copy()
        hi = np.where(over, W1 + X, lo)
        p1 = Y.pretax_to_target(w, np.where(over, tgt, 0.0), lo, hi)
    X_new = np.where(over, np.clip(p1 - W1, 0.0, X), X)
    x_new = np.where(over[:, None], split_prorata(X_new, x), x)
    return x_new, X - X_new, thr


def _record2(C: Counters2, Y: Year2, V: Variant2, s, g, w, x, d, dd, spend, need, fail, info):
    """rules._record for two holders: household events from household sums, plus the per-person ones."""
    R, P, n, b = Y.R, Y.P, Y.n, Y.b
    I = b.shape[1]
    N = P.N
    nd = int(P.n_d)
    real = 1.0 / g
    if V.income_cap:
        cut, wcut = info["cut"], info["wcut"]
        C.add("income_cap_conv_cut", n, cut > EPS, cut * real)
        C.add("income_cap_w1_cut", n, wcut > EPS, wcut * real)
        C.add("income_cap_binding", n, cut + wcut > EPS, (cut + wcut) * real)
        f0, rmd = info["f0"], info["rmd"]
        RMD = hh(rmd)
        C.add("rmd_over_cap", n, (RMD > EPS) & (f0 > TOL), f0 * real)
        fr = split_prorata(np.ones_like(RMD), rmd)
        for i in range(I):
            C.add(f"rmd_over_cap_p{i + 1}", n, (rmd[:, i] > EPS) & (f0 > TOL), f0 * fr[:, i] * real)
            ci = info["cut_i"][:, i] + info["wcut_i"][:, i]
            C.add(f"income_cap_cut_p{i + 1}", n, ci > EPS, ci * real)
        if n < nd:
            # (T4 clause a) years both spouses are alive; each rmd_over_cap path-year once, for the spouse with
            # the larger RMD (argmax: equal RMDs go to person 1), and the dollar split of those years
            hit = (RMD > EPS) & (f0 > TOL)
            lead = np.argmax(rmd, axis=1)
            for i in range(I):
                C.add(f"rmd_over_cap_lead_p{i + 1}", n, hit & (lead == i), f0 * real)
                C.add(f"rmd_over_cap_pre_nd_p{i + 1}", n, (rmd[:, i] > EPS) & (f0 > TOL), f0 * fr[:, i] * real)
        if R.head is not None and R.head[n] / P.gamma_plan[n] >= rules.HEAD_MIN_REAL:
            C.add("income_cap_cut_headroom", n, cut + wcut > EPS, (cut + wcut) * real)
    if V.irmaa_guard:
        cut_m = info["irmaa_cut"] > EPS
        C.add("irmaa_guard_cut", n, cut_m, info["irmaa_cut"] * real)
        C.guard_cut[n] = cut_m
        exc = info["irmaa_undone"]
        C.add("irmaa_guard_undone", n, exc > TOL, np.where(exc > TOL, exc, 0.0) * real)
        sho = info["irmaa_short"]
        C.add("irmaa_guard_short", n, sho > TOL, np.where(sho > TOL, sho, 0.0) * real)
    if R.irmaa_plan_tier is not None and P.med_frac[n] > 0:
        t_path = rb.irmaa_tier(P, n, g, Y.gamma, Y.magi2)
        t_plan = int(R.irmaa_plan_tier[n])
        above = t_path > t_plan
        if above.any():
            extra = rb.irmaa_premium(P, n, g, t_path) - rb.irmaa_premium(P, n, g, np.full(len(g), t_plan))
            C.add("irmaa_tier_above_plan", n, above, extra * real)
            if V.irmaa_guard and (n - 2) in C.guard_cut:
                C.add("irmaa_guard_missed", n - 2, C.guard_cut[n - 2] & above, extra * real)
    if nd < N and n >= nd:
        i_s, i_d = int(P.i_s), int(P.i_d)
        if not bool(P.rmd_on[i_s, n]):
            C.add("survivor_rmd_unmodeled", n, b[:, i_s, 1] > EPS, b[:, i_s, 1] * real)
        dec = w[:, i_d, :].sum(axis=1) + x[:, i_d] + dd[:, i_d] + b[:, i_d, :].sum(axis=1)
        C.add("deceased_share_after_death", n, dec > EPS, dec * real)
    raise_i = np.maximum(0.0, info["w1_floor"] - info["w_share"][:, :, 1])
    C.add("rmd_floor", n, hh(raise_i) > EPS, hh(raise_i) * real)
    for i in range(I):
        C.add(f"rmd_floor_p{i + 1}", n, raise_i[:, i] > EPS, raise_i[:, i] * real)
    miss = hh(np.maximum(0.0, info["rmd"] - w[:, :, 1]))
    C.add("rmd_unmet", n, miss > EPS, miss * real)
    rc = hh(info["rmd_room_cut"])
    C.add("rmd_room_conv_cut", n, rc > EPS, rc * real)
    if V.conversions and np.isfinite(R.xmax):
        xc = np.maximum(0.0, info["x_share"] - R.xmax)
        C.add("xmax", n, hh(xc) > EPS, hh(xc) * real)
        for i in range(I):
            C.add(f"xmax_p{i + 1}", n, xc[:, i] > EPS, xc[:, i] * real)
        if V.step1 == "shares":
            C.add("xmax_other_room", n, info["other_room"] > EPS, info["other_room"] * real)
            net = info["room_net"]
            C.add("xmax_other_room_net", n, net > EPS, net * real)
            if V.household_xmax:
                C.add("vm2_moved", n, info["vm2_moved"] > EPS, info["vm2_moved"] * real)
                C.add("vm2_net_added", n, net > EPS, net * real)
                if V.retainer_guard:
                    gb = info["guard_blocked"]
                    C.add("vm2r_blocked", n, gb > EPS, gb * real)
    if V.step1 == "shares":
        sp = hh(info["short_pretax"])
        C.add("share_short_pretax", n, sp > EPS, sp * real)
        gbar = P.gamma_plan[n]
        for j, a in enumerate(ACCT):
            m_e = np.zeros(len(g), bool)
            v_e = np.zeros(len(g))
            m_p = np.zeros(len(g), bool)
            v_p = np.zeros(len(g))
            for i in range(I):
                mi = (P.w_plan[i, j, n] > EPS) & (b[:, i, j] <= EPS)
                m_e |= mi
                v_e = v_e + np.where(mi, P.w_plan[i, j, n] / gbar, 0.0)
                mp = (R.b_plan[i, j, n] <= 1.0) & (b[:, i, j] > EPS)
                m_p |= mp
                v_p = v_p + np.where(mp, b[:, i, j] * real, 0.0)
            C.add(f"share_on_empty_{a}", n, m_e, v_e)
            C.add(f"plan_edge_{a}", n, m_p, v_p)
        if V.conversions:
            m_e = np.zeros(len(g), bool)
            v_e = np.zeros(len(g))
            for i in range(I):
                mi = (P.x_plan[i, n] > EPS) & (b[:, i, 1] <= EPS)
                m_e |= mi
                v_e = v_e + np.where(mi, P.x_plan[i, n] / gbar, 0.0)
            C.add("share_on_empty_conversion", n, m_e, v_e)
        drained = np.zeros(len(g))
        for i in range(I):
            for j in range(4):
                if R.b_plan[i, j, n] <= 1.0 and R.fw[i, j, n] >= 1.0:
                    drained = drained + np.where(b[:, i, j] > EPS, info["w_share"][:, i, j], 0.0)
            if R.b_plan[i, 1, n] <= 1.0 and R.fx[i, n] >= 1.0 and V.conversions:
                drained = drained + np.where(b[:, i, 1] > EPS, info["x_pre_cap"][:, i], 0.0)
        C.add("plan_edge_drain", n, drained > EPS, drained * real)
    else:
        C.add("fixed_clip", n, info["fixed_clip"] > EPS, info["fixed_clip"] * real)
    gap = np.maximum(0.0, need - spend)
    E, take = info["E"], info["take"]
    tH = hh(take)  # (paths, 4) household takes
    if V.topup in CAP_ROOM_ORDER:
        e5, so = info["e5"], info["sorder"]
    if info["cap3"] is not None:
        blk = np.maximum(0.0, hh(info["w_share"][:, :, 3]) - info["cap3"])
        C.add("hsa_cap_shares", n, blk > EPS, blk * real)
        C.add("hsa_cap_joint", n, blk > EPS, blk * real)
        if V.topup in CAP_ROOM_ORDER:
            after = e5[:, 3] + e5[:, 4]
        else:
            pos = V.order.index(3)
            after = sum(tH[:, j] for j in V.order[pos + 1:]) if pos < 3 else 0.0
        blocked3 = np.minimum(info["room3_extra"], after + gap)
        C.add("hsa_cap_topup", n, blocked3 > EPS, blocked3 * real)
    C.add("topup_any", n, E > EPS, E * real)
    for j, a in enumerate(ACCT):
        C.add(f"topup_{a}", n, tH[:, j] > EPS, tH[:, j] * real)
    for i in range(I):
        C.add(f"topup_pretax_p{i + 1}", n, take[:, i, 1] > EPS, take[:, i, 1] * real)
    C.add("topup_exhausted", n, fail, gap * real)
    if V.income_cap:
        undone = np.minimum(info["cut"] + info["wcut"], tH[:, 1])
        C.add("cap_cut_then_topup_pretax", n, (info["cut"] + info["wcut"] > EPS) & (tH[:, 1] > EPS), undone * real)
    C.add("deposit", n, d > EPS, d * real)
    if V.income_cap:
        in_room = np.minimum(tH[:, 1], info["L"])
        over_cap = tH[:, 1] - in_room
        C.add("topup_pretax_in_room", n, in_room > EPS, in_room * real)
        C.add("topup_pretax_over_cap", n, over_cap > EPS, over_cap * real)
        exc = info["income_excess"]
        C.add("topup_raised_income_over_cap", n, exc > TOL, exc * real)
    pre_left = info["G"][:, 1] - tH[:, 1]
    C.add("roth_while_pretax_left", n, (tH[:, 2] > EPS) & (pre_left > EPS), tH[:, 2] * real)
    blk_r = info["roth_blocked"]
    C.add("roth_early_blocked", n, (E > EPS) & (blk_r > EPS), blk_r * real)
    if V.topup in CAP_ROOM_ORDER:
        pos = so.index(3)
        after_r = sum(e5[:, k] for k in so[pos + 1:]) if pos < 4 else np.zeros(len(g))
    else:
        pos = V.order.index(2)
        after_r = sum(tH[:, j] for j in V.order[pos + 1:]) if pos < 3 else np.zeros(len(g))
    bind = np.minimum(blk_r, gap + after_r)
    C.add("roth_early_blocked_binding", n, (E > EPS) & (bind > EPS), bind * real)


def roth_floor2(R: RuleParams2, Ret, x_hist, i, n):
    """rules.roth_floor per person: Owl's roth_maturation row for person i, from person i's own conversions
    at person i's Roth returns; conversions before year 0 (R.roth_x_past[i]) at 1.10 a year."""
    Pn = x_hist.shape[0]
    F = np.zeros(Pn)
    cg = np.ones(Pn)
    past = None if R.roth_x_past is None else np.asarray(R.roth_x_past)[i]
    for dn in range(1, 6):
        nn = n - dn
        if nn >= 0:
            cg = cg * (1.0 + Ret[:, i, 2, nn])
            if dn <= 4:
                F = F + x_hist[:, i, nn] * cg
        else:
            cg = cg * 1.10
            if dn <= 4 and past is not None and past[nn] != 0.0:
                F = F + past[nn] * cg
    return F


def returns2(P: Params2, tau):
    """Per person account returns (paths, I, 4, N) and taxable yields fak (paths, I, N), each person's block
    computed as Tier 1 computes its holder's (the same einsum on a fresh copy of the person's alpha)."""
    Ret, fak = [], []
    for i in range(int(P.I)):
        A = P.alpha[i].copy()
        Ret.append(np.einsum("jkn,pnk->pjn", A, tau))
        fak.append(np.einsum("kn,pnk->pn", A[0, 1:, :], np.maximum(0.0, tau[:, :, 1:])))
    return np.stack(Ret, axis=1), np.stack(fak, axis=1)


def replay_v2(R: RuleParams2, rates: np.ndarray, V: Variant2, S=PRIMARY, need_real=None, detail=False,
              C: Counters2 | None = None):
    """rules.replay_v for two holders."""
    P = R.P
    I = int(P.I)
    Pn, N = rates.shape[0], P.N
    tau = rates[:, :N, :]
    gamma = np.ones((Pn, N + 1))
    gamma[:, 1:] = np.cumprod(1.0 + tau[:, :, 3], axis=1)
    scale = gamma[:, :N] / P.gamma_plan[None, :N]
    Ret, fak = returns2(P, tau)
    stock_prev = np.roll(tau[:, :, 0], 1, axis=1)
    cgr = np.maximum(0.0, stock_prev - P.mu)
    b = np.tile(P.b0[None, :, :], (Pn, 1, 1))
    magi_hist = np.zeros((Pn, N))
    ok = np.ones(Pn, bool)
    first_fail = np.full(Pn, -1)
    min_ratio = np.full(Pn, np.inf)
    need0 = P.need_real if need_real is None else need_real
    evals = 0
    nd, i_d, i_s = int(P.n_d), int(P.i_d), int(P.i_s)
    phi = P.phi if P.phi is not None else np.ones(4)
    track = C is not None
    if track:
        fail_start = np.full((Pn, 4), np.nan)
        fail_left = np.full((Pn, 4), np.nan)
        tax_real = np.zeros(Pn)
        med_real = np.zeros(Pn)
        conv_real = np.zeros(Pn)
        x_hist = np.zeros((Pn, I, N))
    if detail:
        x_n = np.zeros((Pn, N))
        w_n = np.zeros((Pn, 4, N))
        d_n = np.zeros((Pn, N))
        spend_real = np.zeros((Pn, N))
        bal_n = np.zeros((Pn, 4, N + 1))
        bal_n[:, :, 0] = hh(b)
        tax_n = np.zeros((Pn, N))
        O_n = np.zeros((Pn, N))
        hsa_room_n = np.full((Pn, N), np.nan)
        med_n = np.zeros((Pn, N))
        x_in_n = np.zeros((Pn, I, N))
        w_in_n = np.zeros((Pn, I, 4, N))
        d_in_n = np.zeros((Pn, I, N))
        bal_in_n = np.zeros((Pn, I, 4, N + 1))
        bal_in_n[:, :, :, 0] = b
        moved_n = np.zeros((Pn, 4))
    for n in range(N):
        g = gamma[:, n]
        need = need0 * g * P.xi[n] / P.xi[0]
        magi2 = magi_hist[:, n - 2] if n >= 2 else np.zeros(Pn)
        Y = Year2(R, n, g, gamma, fak[:, :, n], cgr[:, n], b, need, magi2)
        if S.fill_rel is not None:
            Y.tol = np.minimum(TOL, S.fill_rel * S.tol * need)
        w, x, info = rule_variant2(Y, scale[:, n], V, track)
        cash, T, magi, parts = Y.cash(w, x, 0.0)
        d = np.maximum(0.0, cash - need)
        for _ in range(3):
            if not (d > 0).any():
                break
            cash, T, magi, parts = Y.cash(w, x, d)
            d = np.maximum(0.0, cash - need)
        dd = Y.dsplit(d)
        spend = np.minimum(cash - d, need)
        fail = spend < need * (1 - S.tol)
        min_ratio = np.minimum(min_ratio, np.where(need > 0, spend / np.where(need > 0, need, 1.0), 1.0))
        newly = fail & ok
        first_fail[newly] = n
        ok &= ~fail
        magi_hist[:, n] = magi
        evals += Y.evals
        if track:
            real = 1.0 / g
            _record2(C, Y, V, scale[:, n], g, w, x, d, dd, spend, need, fail, info)
            gap_sum = np.zeros(Pn)
            hit = np.zeros(Pn, bool)
            for i in range(I):
                F = roth_floor2(R, Ret, x_hist, i, n)
                gi = F - (b[:, i, 2] - w[:, i, 2])
                mi = (w[:, i, 2] > EPS) & (gi > EPS)
                hit |= mi
                gap_sum = gap_sum + np.where(mi, gi, 0.0)
                C.add(f"roth_retainer_breach_p{i + 1}", n, mi, np.where(mi, gi, 0.0) * real)
            C.add("roth_retainer_breach", n, hit, gap_sum * real)
            x_hist[:, :, n] = x
            if newly.any():
                bH = hh(b)
                left = bH - hh(w)
                left[:, 1] = left[:, 1] - hh(x)
                fail_start[newly] = (bH * real[:, None])[newly]
                fail_left[newly] = (np.maximum(left, 0.0) * real[:, None])[newly]
            med = parts[5]
            tax_real += (T - med) * real
            med_real += med * real
            conv_real += hh(x) * real
        if detail:
            x_n[:, n], w_n[:, :, n], d_n[:, n] = hh(x), hh(w), d
            x_in_n[:, :, n], w_in_n[:, :, :, n], d_in_n[:, :, n] = x, w, dd
            spend_real[:, n] = spend / g
            tax_n[:, n] = T
            O_n[:, n] = magi - parts[6]
            med_n[:, n] = parts[5]
            if np.any(b[:, :, 3] > 0):
                hsa_room_n[:, n] = Y.hsa_room()
        bn = np.empty_like(b)
        for i in range(I):
            bn[:, i, :] = np.stack(
                [
                    (1 + Ret[:, i, 0, n]) * (b[:, i, 0] - w[:, i, 0] + dd[:, i]),
                    (1 + Ret[:, i, 1, n]) * (b[:, i, 1] - w[:, i, 1] - x[:, i]),
                    (1 + Ret[:, i, 2, n]) * (b[:, i, 2] - w[:, i, 2] + P.xnet * x[:, i]),
                    (1 + Ret[:, i, 3, n]) * (b[:, i, 3] - w[:, i, 3]),
                ],
                axis=1,
            )
        b = np.maximum(bn, 0.0)
        if nd < N and n == nd - 1:
            # Owl's account_carryover at n_d - 1: the deceased's end-of-year balances (at the deceased's
            # returns) move to the survivor times phi_j; the deceased's own balances are 0 from n_d
            mv = phi[None, :] * b[:, i_d, :]
            b[:, i_s, :] = b[:, i_s, :] + mv
            b[:, i_d, :] = 0.0
            if track:
                tot = mv.sum(axis=1)
                C.add("death_transfer", n, tot > EPS, tot / gamma[:, n + 1])
            if detail:
                moved_n = mv
        if detail:
            bal_n[:, :, n + 1] = hh(b)
            bal_in_n[:, :, :, n + 1] = b
    estate = None
    for i in range(I):
        e_i = b[:, i, 0] + b[:, i, 1] * (1 - P.nu) + b[:, i, 2] + b[:, i, 3] * (1 - P.nu)
        estate = e_i if estate is None else estate + e_i
    out = {"success": ok, "first_fail": first_fail, "bequest_real": estate / gamma[:, N],
           "gamma": gamma, "tax_evals": evals, "min_ratio": min_ratio}
    if track:
        out.update(fail_bal_start=fail_start, fail_bal_left=fail_left, lifetime_tax=tax_real,
                   lifetime_medicare=med_real, lifetime_conversions=conv_real,
                   end_bal=hh(b) / gamma[:, N][:, None], end_bal_in=b / gamma[:, N][:, None, None])
    if detail:
        out.update(x_n=x_n, w_n=w_n, d_n=d_n, spend_real=spend_real, bal_n=bal_n, tax_n=tax_n, O_n=O_n,
                   hsa_room_n=hsa_room_n, med_n=med_n, x_in_n=x_in_n, w_in_n=w_in_n, d_in_n=d_in_n,
                   bal_in_n=bal_in_n, moved_at_nd=moved_n)
    return out


def spending_v2(R, rates, V, S, success):
    """rules.spending_v with replay_v2."""
    target = R.P.need_real
    n = len(rates)
    spending = np.full(n, target)
    groups = [(np.flatnonzero(~success), 0.0, target)]
    if (~success).sum() < int(0.1 * (n - 1)) + 2:
        groups.append((np.flatnonzero(success), target, 2 * target))
    for idx, lo0, hi0 in groups:
        if len(idx) == 0:
            continue
        lo, hi = np.full(len(idx), lo0), np.full(len(idx), hi0)
        sub = rates[idx]
        for _ in range(S.bisect):
            mid = 0.5 * (lo + hi)
            ok = replay_v2(R, sub, V, S, need_real=mid)["success"]
            lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
        spending[idx] = lo
    return spending


def figures_v2(R, rates, V: Variant2, S=PRIMARY, per_path=False, counters=False):
    """rules.figures_v with replay_v2, spending_v2 and Counters2 (stress sets and the healthcare shock as
    rules.py: rules.with_medical_shock reads only household fields)."""
    target = R.P.need_real
    N = R.P.N
    C = Counters2(len(rates), N) if counters else None
    main = replay_v2(R, rates, V, S, C=C)
    success = main["success"]
    heirs = np.where(success, main["bequest_real"], 0.0)
    spending = spending_v2(R, rates, V, S, success)
    failing = ~success
    shortfall = np.where(success, 0.0, np.clip((target - spending) / target, 0.0, 1.0))
    k, subset, early, infl = rules.stress_sets(rates)
    base_rate = float(success[:k].mean())
    Cs = {kind: (Counters2(k, N) if counters else None) for kind in ("healthcare", "early", "inflation")}
    hc = replay_v2(rules.with_medical_shock(R, rules.HEALTHCARE_SHOCK), subset, V, S, C=Cs["healthcare"])
    ea = replay_v2(R, early, V, S, C=Cs["early"])
    inf_ = replay_v2(R, infl, V, S, C=Cs["inflation"])
    tie = failing & (spending >= target * (1 - S.tie))
    out = {
        "probability_of_success": float(success.mean()),
        "shortfall_severity": float(np.median(shortfall[failing])) if failing.any() else 0.0,
        "sustainable_spending": float(np.quantile(spending, 0.10)),
        "median_net_to_heirs": float(np.median(heirs)),
        "healthcare_risk": base_rate - float(hc["success"].mean()),
        "early_retirement_risk": base_rate - float(ea["success"].mean()),
        "inflation_risk": base_rate - float(inf_["success"].mean()),
    }
    extra = {"ties": int(tie.sum()), "pass_at_old_test_1e-3": int(np.sum(main["min_ratio"] >= 1 - 1e-3)),
             "stress_paths": int(k)}
    if not per_path and not counters:
        return out
    pp = {"success": success, "tie": tie, "spending": spending, "heirs": heirs,
          "first_fail": main["first_fail"], "min_ratio": main["min_ratio"],
          "stress_healthcare": hc["success"], "stress_early": ea["success"], "stress_inflation": inf_["success"]}
    for key in ("fail_bal_start", "fail_bal_left", "lifetime_tax", "lifetime_medicare", "lifetime_conversions",
                "end_bal", "end_bal_in"):
        if key in main:
            pp[key] = main[key]
    cnt = None
    if counters:
        cnt = {"main": C.summary(V), "stress_healthcare": Cs["healthcare"].summary(V),
               "stress_early": Cs["early"].summary(V), "stress_inflation": Cs["inflation"].summary(V)}
        pp["events"] = C.per_path()
        for kind in ("healthcare", "early", "inflation"):
            r = {"healthcare": hc, "early": ea, "inflation": inf_}[kind]
            pp[f"stress_{kind}_first_fail"] = r["first_fail"]
    return out, extra, pp, cnt
