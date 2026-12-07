"""broad/rules copy of rules_hsa/rules.py. The rules R0-R7 below are unchanged; additions for the
broad run are marked (broad) and the variant family V0-V7 ("shares with guardrails") is at the end
of the file. (topup, 2026-12-07) V6 and V7 change only the shortfall top-up (step 4): V6 draws
taxable, HSA, Roth, pre-tax; V7 draws taxable, pre-tax up to the income cap's remaining room, HSA,
Roth, then any remaining pre-tax (Variant.topup = "cap_room"). Four tracking-only counters were added
(topup_pretax_in_room, topup_pretax_over_cap, roth_while_pretax_left, topup_raised_income_over_cap).
V0-V5 run the same arithmetic as before (broad/topup/checks/a_v0_regression.py).
Changes to shared code, none of which moves a figure of the old rules when the case
has no HSA and no medical inflation excess (checks/regress_r7.py):
- Year.fill takes its cash tolerance from Year.tol (default TOL, as before);
- Year.pretax_to_target keeps the income gap at the RMD (last_f0) for the counters;
- Year.hsa_room: the HSA medical cap (Medicare premiums + other medical expenses);
- with_medical_shock follows Owl's healthcare stress exactly: medical factor (1 + e + shock)^n,
  e being the case's medical inflation excess (before: (1 + e)^n (1 + shock)^n; equal when e = 0).

Replay an Owl plan on many market paths under a decision rule, without re-solving.

Every rule takes its parameters from Owl's one solve of the plan at the scenario's mean
rates (its "mean path") and decides year n on each path from what is known at the start of
year n on that path: start-of-year balances, the price index so far (gamma_n, i.e. realised
inflation through year n-1), and the plan's own year-n parameters. The year's tax bill is
settled within the year, as in Owl's cash-flow row: it includes the interest the taxable
account earns that year, so the amount drawn to fund the need after tax sees that year's
bond yield (the top-up settles the year's actual bill).
(broad, 2026-12-06 fix) The V-family's income cap is a start-of-year decision: it reads
ordinary income at the plan's expected taxable yield (RuleParams.tau_exp), not the year's
realised one, and in year 0 at the plan's own capital-gain rate. Settlement convention kept
from Owl (shared with the per-path yardstick): the year-0 capital-gain rate on taxable
withdrawals is max(0, stock return of the path's LAST year - mu), Owl's np.roll / tau_kn[0, -1]
convention (plan.py _effective_cap_gain_coef). It moves the year-0 tax bill only; the income cap
does not read it, only the top-up (which pays the year's actual bill) sees it.

Notation (year n, one path): b = (b0 taxable, b1 tax-deferred, b2 Roth, b3 HSA) at the start
of the year; s = gamma_n / gammaBar_n, the path's price level over the plan's (so "real
dollars" means Owl's nominal amount times s); rmd = rho_n * b1; xBar, wBar_j, bBar_j, OBar
are Owl's mean-path conversion, withdrawals, start-of-year balances and ordinary income
(G_n + e_n: everything taxed as ordinary income, before the deduction). xmax is the plan's
maxRothConversion (0 for a plan without conversions, e.g. the base plan as it stands).

Rules (see README in report.md for the full statement):
  R0   fixed real dollars (x = xBar s, w_j = wBar_j s, capped at the balance, RMD enforced)
       plus the fallback: a shortfall drawn from taxable, tax-deferred, Roth (the prototype's
       code, replay_base.replay, unchanged)
  R0n  R0 re-implemented on this module's solver (a check that the solver is equivalent)
  R1   balance shares: x = (xBar/bBar1) b1, w_j = (wBar_j/bBar_j) b_j; RMD enforced;
       shortfall by the fallback order (taxable, tax-deferred, HSA, Roth); surplus to taxable
  R2   need-driven: x as R0; total withdrawals sized so cash after tax equals the need,
       split by Owl's year-n mix wBar_j / sum(wBar); an account that cannot pay its share
       passes the rest down the fallback order; RMD enforced; surplus to taxable
  R3   bracket target: ordinary income targeted at OBar s. Pre-tax outflow P1 (withdrawal
       + conversion) is set so ordinary income reaches the target (at least the RMD).
       The need is funded from pre-tax up to P1 first (not before 59 1/2), then taxable,
       Roth, HSA, then pre-tax beyond P1; conversion x = min(xmax, max(0, P1 - w1)).
  R4   R3 with x also capped at (xBar/bBar1) b1
  R5   (added) R2's need-driven withdrawals in Owl's mix, with R4's conversion: the room
       left to the bracket target after those withdrawals, capped at (xBar/bBar1) b1 and xmax
  R6   (added) R2's need-driven withdrawals in Owl's mix, with R1's conversion share
       x = min(xmax, (xBar/bBar1) b1)
  R7   (added) R1, with the pre-tax outflow capped at the bracket target OBar s (conversion
       cut first, then the pre-tax withdrawal, never below the RMD)
"""

import contextlib
import dataclasses

import numpy as np

import replay_base as rb

ORDER = (0, 1, 3, 2)  # fallback: taxable, tax-deferred, HSA, Roth (Roth last)
TOL = 0.5  # dollars of cash against the need
MAXIT = 16
ROUNDS = 3  # alternations between the bracket target and the need for R3, R4, R5
RULES = ("R0", "R0n", "R1", "R2", "R3", "R4", "R5", "R6", "R7")


@dataclasses.dataclass
class RuleParams:
    P: rb.Params
    b_plan: np.ndarray  # (4, N+1) Owl's start-of-year balances on its mean path (nominal)
    d_plan: np.ndarray  # (N,) Owl's deposits to taxable
    O_plan: np.ndarray  # (N,) Owl's ordinary income G_n + e_n (nominal)
    xmax: float  # nominal conversion cap per year; 0 when the plan converts nothing
    fx: np.ndarray  # (N,) conversion over start-of-year pre-tax balance
    fw: np.ndarray  # (4, N) withdrawal over start-of-year balance
    mix: np.ndarray  # (4, N) withdrawal over the year's total withdrawals
    # (broad fix) the plan's own yearly rates (N, 4): S&P, Baa, T-notes, inflation. The income cap's
    # start-of-year view of the taxable yield. None in setup caches built before the fix: cases.scenario_inputs
    # fills it from the BASE scenario's means, the rates the plans are solved at.
    tau_exp: np.ndarray | None = None


def rule_params(plan, need_real: float, xmax_option: float) -> RuleParams:
    P = rb.params_from_plan(plan, need_real)
    N = P.N
    b = plan.b_ijn[0].astype(float).copy()
    x, w = P.x_plan, P.w_plan

    def share(num, den):
        return np.where(den > 1.0, num / np.maximum(den, 1.0), np.where(num > 1.0, 1.0, 0.0))

    fx = np.clip(share(x, b[1, :N]), 0.0, 1.0)
    fw = np.clip(share(w, b[:, :N]), 0.0, 1.0)
    tot = w.sum(axis=0)
    mix = np.where(tot[None, :] > 1.0, w / np.maximum(tot, 1.0)[None, :], 0.0)
    converts = bool(np.any(x > 1.0))
    return RuleParams(
        P=P,
        b_plan=b,
        d_plan=plan.d_in[0, :N].astype(float).copy(),
        O_plan=(plan.G_n[:N] + plan.e_n[:N]).astype(float),
        xmax=float(xmax_option) if converts else 0.0,
        fx=fx,
        fw=fw,
        mix=mix,
        tau_exp=plan.tau_kn[:, :N].T.astype(float).copy(),
    )


def with_medical_shock(R: RuleParams, excess: float) -> RuleParams:
    """(broad) Owl's healthcare stress: the case is rebuilt with medical_inflation_excess + shock,
    so Medicare premiums and other medical expenses (hence the HSA cap) grow by (1 + e + shock)^n."""
    rate = R.P.med_rate + excess
    factor = (1 + rate) ** np.arange(R.P.N)
    return dataclasses.replace(R, P=dataclasses.replace(R.P, med_excess=factor, med_rate=rate))


# ------------------------------------------------------------------------------------ helpers


def order_fill(E, rooms, order=ORDER):
    """Spread E (P,) over accounts in order, each up to its room (P, 4)."""
    take = np.zeros_like(rooms)
    rem = E.copy()
    for j in order:
        t = np.minimum(rem, rooms[:, j])
        take[:, j] = t
        rem = rem - t
    return take


class Year:
    """One year on every path: the tax function and the two solvers the rules use."""

    def __init__(self, R, n, g, gamma, fak, cgr, b, need, magi2):
        self.R, self.P, self.n = R, R.P, n
        self.g, self.gamma, self.fak, self.cgr, self.b = g, gamma, fak, cgr, b
        self.need, self.magi2 = need, magi2
        self.inc = self.P.zeta[n] * g + self.P.other_inc[n]
        self.evals = 0
        self.tol = TOL  # (broad) cash tolerance of fill: scalar (as before) or per path
        self.last_f0 = None  # (broad) income at the lower end of the last pretax_to_target, minus the target
        self._hsa_room = None

    @contextlib.contextmanager
    def start_of_year_view(self):
        """(broad fix) What a start-of-year decision may read: the taxable account's yield at the plan's
        expected rates for year n (the realised yield is known only at the end of the year) and, in year 0,
        the plan's own capital-gain rate (Owl's settlement convention reads the path's last year there).
        From year 1 on, the capital-gain rate is last year's stock return, already known."""
        te = self.R.tau_exp
        if te is None:
            raise ValueError("RuleParams.tau_exp is not set (cases.scenario_inputs sets it)")
        n, P = self.n, self.P
        fak0, cgr0 = self.fak, self.cgr
        self.fak = np.full(np.shape(fak0), float(P.alpha[0, 1:, n] @ np.maximum(0.0, te[n, 1:])))
        if n == 0:
            self.cgr = np.full(np.shape(cgr0), max(0.0, float(te[-1, 0]) - P.mu))
        try:
            yield
        finally:
            self.fak, self.cgr = fak0, cgr0

    def hsa_room(self):
        """(broad) Owl's HSA medical cap for the year (plan.py _add_hsa_medical_cap): total HSA
        withdrawals <= M_n + other_medical_n, M_n the year's Medicare Part B/D premiums with IRMAA
        (0 before Medicare) and other_medical_n = other_medical_k x gamma_n x (1 + excess)^n."""
        if self._hsa_room is None:
            med = rb.medicare(self.P, self.n, self.g, self.gamma, self.magi2)
            self._hsa_room = med + self.P.other_med_k * self.g * self.P.med_excess[self.n]
        return self._hsa_room

    def taxes(self, w, x, d):
        self.evals += 1
        return rb.year_taxes(self.P, self.n, self.g, self.gamma, None, self.fak, self.cgr,
                             self.b[:, 0], w[:, 0], w[:, 1], x, d, self.magi2)

    def cash(self, w, x, d):
        T, magi, parts = self.taxes(w, x, d)
        return self.inc + w.sum(axis=1) - T, T, magi, parts

    def fill(self, alloc, Emax, E0=None):
        """E in [0, Emax] per path so the year's cash (no deposit) meets the need; alloc(E) -> (w, x).
        Secant steps inside a bracket, bisection when a step leaves it. Cash is increasing in E."""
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
            w = np.where(active[:, None], wn, w)
            x = np.where(active, xn, x)
            done = (np.abs(f) <= self.tol) | ((f < 0) & (E >= Emax - 1e-6)) | (hi - lo < 1e-3)
            active &= ~done
            if not active.any():
                break
            step = E - f / slope
            inside = (step > lo) & (step < hi)
            En = np.where(active, np.where(inside, step, 0.5 * (lo + hi)), E)
        # a path left short by the iteration cap: take the funded end of its bracket
        short = (f < -self.tol) & (hi < Emax - 1e-6)
        if short.any():
            E = np.where(short, hi, E)
            w2, x2 = alloc(E)
            w = np.where(short[:, None], w2, w)
            x = np.where(short, x2, x)
        return E, w, x

    def pretax_to_target(self, w, target, lo_p1, hi_p1):
        """Pre-tax outflow P1 = w1 + x in [lo_p1, hi_p1] at which ordinary income reaches
        the target, with the other withdrawals as in w."""
        def O_of(p1):
            ww = w.copy()
            ww[:, 1] = p1
            T, magi, parts = self.taxes(ww, np.zeros_like(p1), 0.0)
            return magi - parts[6]  # O = non-SS ordinary income + taxable SS (magi - Q)

        p = lo_p1.copy()
        f = O_of(p) - target
        self.last_f0 = f  # (broad) read by the counters only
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


# ------------------------------------------------------------------------------------ rules


def _fallback_rule(Y: Year, x, w_base):
    """Scheduled amounts, RMD enforced, shortfall by the fallback order."""
    b = Y.b
    rmd = Y.P.rho[Y.n] * b[:, 1]
    w_base = w_base.copy()
    w_base[:, 1] = np.minimum(np.maximum(w_base[:, 1], rmd), b[:, 1] - x)
    rooms = np.maximum(0.0, b - w_base)
    rooms[:, 1] = np.maximum(0.0, rooms[:, 1] - x)

    def alloc(E):
        return w_base + order_fill(E, rooms), x

    _, w, x = Y.fill(alloc, rooms.sum(axis=1))
    return w, x


def rule_R0n(Y: Year, s):
    R, n, b = Y.R, Y.n, Y.b
    x = np.minimum(R.P.x_plan[n] * s, b[:, 1])
    w = np.minimum(R.P.w_plan[:, n][None, :] * s[:, None], b)
    return _fallback_rule(Y, x, w)


def rule_R1(Y: Year, s):
    R, n, b = Y.R, Y.n, Y.b
    x = np.minimum(R.fx[n] * b[:, 1], R.xmax)
    w = R.fw[:, n][None, :] * b
    w[:, 1] = np.minimum(w[:, 1], b[:, 1] - x)
    return _fallback_rule(Y, x, w)


def _mix_alloc(Y: Year, x):
    b, n = Y.b, Y.n
    rmd = np.minimum(Y.P.rho[n] * b[:, 1], b[:, 1] - x)
    rooms = b.copy()
    rooms[:, 1] = np.maximum(0.0, b[:, 1] - x)
    m = Y.R.mix[:, n]

    def alloc(E):
        if m.sum() > 0:
            mixed = np.minimum(m[None, :] * E[:, None], rooms)
            w = mixed + order_fill(E - mixed.sum(axis=1), rooms - mixed)
        else:
            w = order_fill(E, rooms)
        w[:, 1] = np.maximum(w[:, 1], rmd)
        return w, x

    return alloc, rooms.sum(axis=1)


def rule_R2(Y: Year, s):
    x = np.minimum(Y.R.P.x_plan[Y.n] * s, Y.b[:, 1])
    alloc, Emax = _mix_alloc(Y, x)
    _, w, x = Y.fill(alloc, Emax)
    return w, x


def rule_R6(Y: Year, s):
    R, n, b = Y.R, Y.n, Y.b
    x = np.minimum(R.fx[n] * b[:, 1], R.xmax)
    alloc, Emax = _mix_alloc(Y, x)
    _, w, x = Y.fill(alloc, Emax)
    return w, x


def _bracket(Y: Year, s, capped: bool):
    """R3 (capped=False) and R4 (capped=True)."""
    R, P, n, b = Y.R, Y.P, Y.n, Y.b
    rmd = P.rho[n] * b[:, 1]
    target = R.O_plan[n] * s
    xcap = np.full(b.shape[0], R.xmax)
    if capped:
        xcap = np.minimum(xcap, R.fx[n] * b[:, 1])
    early = n < P.n595  # no pre-tax withdrawal for spending before 59 1/2 (penalty) unless needed last
    w_other = np.zeros_like(b)
    w_other[:, 1] = rmd
    E = None
    for _ in range(ROUNDS):
        P1 = Y.pretax_to_target(w_other, target, rmd, b[:, 1])
        L1 = np.zeros_like(P1) if early else np.maximum(0.0, P1 - rmd)
        rooms5 = np.stack([L1, b[:, 0], b[:, 2], b[:, 3], np.maximum(0.0, b[:, 1] - rmd - L1)], axis=1)

        def alloc(E, P1=P1, rooms5=rooms5):
            e = order_fill(E, rooms5, order=(0, 1, 2, 3, 4))
            w = np.empty((E.shape[0], 4))
            w[:, 1] = rmd + e[:, 0] + e[:, 4]
            w[:, 0], w[:, 2], w[:, 3] = e[:, 1], e[:, 2], e[:, 3]
            x = np.minimum(xcap, np.maximum(0.0, P1 - w[:, 1]))
            return w, x

        E, w, x = Y.fill(alloc, rooms5.sum(axis=1), E0=E)
        w_other = w.copy()
        w_other[:, 1] = rmd
    return w, x


def rule_R3(Y, s):
    return _bracket(Y, s, capped=False)


def rule_R4(Y, s):
    return _bracket(Y, s, capped=True)


def rule_R5(Y: Year, s):
    R, n, b = Y.R, Y.n, Y.b
    xcap = np.minimum(R.xmax, R.fx[n] * b[:, 1])
    target = R.O_plan[n] * s
    x = np.minimum(np.minimum(R.P.x_plan[n] * s, xcap), b[:, 1])  # first guess: Owl's, real
    E = None
    for r in range(ROUNDS):
        alloc, Emax = _mix_alloc(Y, x)
        E, w, x = Y.fill(alloc, Emax, E0=E)
        if r == ROUNDS - 1 or R.xmax == 0.0:
            break
        P1 = Y.pretax_to_target(w, target, w[:, 1], b[:, 1])
        x = np.clip(P1 - w[:, 1], 0.0, xcap)
    return w, x


def rule_R7(Y: Year, s):
    """(added) R1's balance shares, with the pre-tax outflow (withdrawal + conversion) capped at
    the bracket target: on paths where the shares would push ordinary income above Owl's
    year-n level in real terms, the conversion is cut first, then the pre-tax withdrawal (never
    below the RMD). Shortfall by the fallback order, surplus to taxable, as R1."""
    R, n, b = Y.R, Y.n, Y.b
    x = np.minimum(R.fx[n] * b[:, 1], R.xmax)
    w = R.fw[:, n][None, :] * b
    rmd = np.minimum(Y.P.rho[n] * b[:, 1], b[:, 1])
    w[:, 1] = np.minimum(np.maximum(w[:, 1], rmd), b[:, 1] - x)
    P1 = Y.pretax_to_target(w, R.O_plan[n] * s, rmd, b[:, 1])
    over = np.maximum(0.0, w[:, 1] + x - np.maximum(P1, rmd))
    cut = np.minimum(over, x)
    x = x - cut
    w[:, 1] = w[:, 1] - np.minimum(over - cut, np.maximum(0.0, w[:, 1] - rmd))
    return _fallback_rule(Y, x, w)


RULE_FN = {"R7": rule_R7, "R0n": rule_R0n, "R1": rule_R1, "R2": rule_R2, "R3": rule_R3, "R4": rule_R4,
           "R5": rule_R5, "R6": rule_R6}


# ------------------------------------------------------------------------------------ replay


def replay(R: RuleParams, rates: np.ndarray, rule: str, need_real=None, detail=False):
    """Apply a rule on every path. rates: (paths, years, 4) decimals (S&P, Baa, T-notes,
    inflation). need_real: scalar or (paths,) first-year need in today's dollars."""
    P = R.P
    if rule == "R0":
        out = rb.replay(P, rates, mode="fallback", need_real=need_real, detail=detail)
        if detail:
            fl = out["flows_n"]
            out["x_n"] = fl["x"]
            out["w_n"] = np.stack([fl["w0"], fl["w1"], fl["w2"], np.zeros_like(fl["w0"])], axis=1)
            out["d_n"] = fl["d"]
        return out
    fn = RULE_FN[rule]
    Pn, N = rates.shape[0], P.N
    tau = rates[:, :N, :]
    gamma = np.ones((Pn, N + 1))
    gamma[:, 1:] = np.cumprod(1.0 + tau[:, :, 3], axis=1)
    scale = gamma[:, :N] / P.gamma_plan[None, :N]
    Ret = np.einsum("jkn,pnk->pjn", P.alpha, tau)
    fak = np.einsum("kn,pnk->pn", P.alpha[0, 1:, :], np.maximum(0.0, tau[:, :, 1:]))
    stock_prev = np.roll(tau[:, :, 0], 1, axis=1)
    cgr = np.maximum(0.0, stock_prev - P.mu)
    b = np.tile(P.b0, (Pn, 1))
    magi_hist = np.zeros((Pn, N))
    ok = np.ones(Pn, bool)
    first_fail = np.full(Pn, -1)
    need0 = P.need_real if need_real is None else need_real
    evals = 0
    if detail:
        x_n = np.zeros((Pn, N))
        w_n = np.zeros((Pn, 4, N))
        d_n = np.zeros((Pn, N))
        spend_real = np.zeros((Pn, N))
        bal_n = np.zeros((Pn, 4, N + 1))
        bal_n[:, :, 0] = b
        tax_n = np.zeros((Pn, N))
        O_n = np.zeros((Pn, N))
    for n in range(N):
        g = gamma[:, n]
        need = need0 * g * P.xi[n] / P.xi[0]
        magi2 = magi_hist[:, n - 2] if n >= 2 else np.zeros(Pn)
        Y = Year(R, n, g, gamma, fak[:, n], cgr[:, n], b, need, magi2)
        w, x = fn(Y, scale[:, n])
        # surplus to taxable: d solves d = cash(d) - need (the deposit earns the year's interest)
        cash, T, magi, parts = Y.cash(w, x, 0.0)
        d = np.maximum(0.0, cash - need)
        for _ in range(3):
            if not (d > 0).any():
                break
            cash, T, magi, parts = Y.cash(w, x, d)
            d = np.maximum(0.0, cash - need)
        spend = np.minimum(cash - d, need)
        fail = spend < need * (1 - 1e-3)
        first_fail[fail & ok] = n
        ok &= ~fail
        magi_hist[:, n] = magi
        evals += Y.evals
        if detail:
            x_n[:, n], w_n[:, :, n], d_n[:, n] = x, w, d
            spend_real[:, n] = spend / g
            tax_n[:, n] = T
            O_n[:, n] = magi - parts[6]
        b = np.stack(
            [
                (1 + Ret[:, 0, n]) * (b[:, 0] - w[:, 0] + d),
                (1 + Ret[:, 1, n]) * (b[:, 1] - w[:, 1] - x),
                (1 + Ret[:, 2, n]) * (b[:, 2] - w[:, 2] + P.xnet * x),
                (1 + Ret[:, 3, n]) * (b[:, 3] - w[:, 3]),
            ],
            axis=1,
        )
        b = np.maximum(b, 0.0)
        if detail:
            bal_n[:, :, n + 1] = b
    estate = b[:, 0] + b[:, 1] * (1 - P.nu) + b[:, 2] + b[:, 3] * (1 - P.nu)
    out = {"success": ok, "first_fail": first_fail, "bequest_real": estate / gamma[:, N],
           "gamma": gamma, "tax_evals": evals}
    if detail:
        out.update(x_n=x_n, w_n=w_n, d_n=d_n, spend_real=spend_real, bal_n=bal_n, tax_n=tax_n, O_n=O_n)
    return out


# ------------------------------------------------------------------------------------ figures

EARLY_SHOCK, EARLY_YEARS, INFLATION_SHOCK, HEALTHCARE_SHOCK = -0.05, 10, 0.02, 0.02


def spending_cheap(R, rates, rule, success, iters=10):
    """Sustainable spending per path, the cheap way: bisection on failing paths only, between
    0 and the need (funded paths are set to the need). When fewer failing paths than the 10th
    percentile reads, funded paths are bisected too, between the need and twice the need."""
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
        for _ in range(iters):
            mid = 0.5 * (lo + hi)
            ok = replay(R, sub, rule, need_real=mid)["success"]
            lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
        spending[idx] = lo
    return spending


def stress_sets(rates):
    k = min(len(rates), max(10, len(rates) // 4))
    subset = rates[:k]
    early = subset.copy()
    early[:, :EARLY_YEARS, 0] += EARLY_SHOCK
    infl = subset.copy()
    infl[:, :, 3] += INFLATION_SHOCK
    return k, subset, early, infl


def figures(R, rates, rule, per_path=False):
    """The seven figures core.simulate reports, from replays under one rule."""
    target = R.P.need_real
    main = replay(R, rates, rule)
    success = main["success"]
    heirs = np.where(success, main["bequest_real"], 0.0)
    spending = spending_cheap(R, rates, rule, success)
    failing = ~success
    shortfall = np.where(success, 0.0, np.clip((target - spending) / target, 0.0, 1.0))
    k, subset, early, infl = stress_sets(rates)
    base_rate = float(success[:k].mean())
    hc_ok = replay(with_medical_shock(R, HEALTHCARE_SHOCK), subset, rule)["success"]
    early_ok = replay(R, early, rule)["success"]
    infl_ok = replay(R, infl, rule)["success"]
    out = {
        "probability_of_success": float(success.mean()),
        "shortfall_severity": float(np.median(shortfall[failing])) if failing.any() else 0.0,
        "sustainable_spending": float(np.quantile(spending, 0.10)),
        "median_net_to_heirs": float(np.median(heirs)),
        "healthcare_risk": base_rate - float(hc_ok.mean()),
        "early_retirement_risk": base_rate - float(early_ok.mean()),
        "inflation_risk": base_rate - float(infl_ok.mean()),
    }
    if per_path:
        return out, {"success": success, "spending": spending, "heirs": heirs,
                     "stress_healthcare": hc_ok, "stress_early": early_ok, "stress_inflation": infl_ok,
                     "first_fail": main["first_fail"]}
    return out


# ==================================================================================== (broad)
# The variant family V0-V5: "shares with guardrails" and its ablations, on one code path.
#
# V0, per year n, per path, from start-of-year information only:
#   1. shares: x = min(fx_n b1, xmax, b1 - RMD); w_j = fw_jn b_j; the HSA share capped at the year's HSA
#      medical room (Medicare premiums + other medical expenses, Owl's _add_hsa_medical_cap);
#   2. RMD floor: RMD <= w1 <= b1 - x;
#   3. income cap: the pre-tax outflow cut so ordinary income <= OBar_n s_n, the conversion first,
#      then the pre-tax withdrawal, never below the RMD (rule_R7's arithmetic); ordinary income read
#      at the plan's expected taxable yield (Year.start_of_year_view, the 2026-12-06 fix);
#   4. shortfall top-up from taxable, pre-tax, HSA (up to the room the shares left), Roth;
#   5. surplus to taxable.
# Ablations change one switch each: V1 no income cap (plain shares), V2 Roth before HSA in the
# top-up, V3 no HSA cap, V4 no conversions (optimized plan only), V5 fixed real dollars (the
# earlier R0 prototype's amounts, R0n's arithmetic) with V0's HSA cap, top-up order and surplus.
# (topup, 2026-12-07) Two top-up variants, steps 1-3 and 5 exactly as V0:
#   V6  top-up order taxable, HSA, Roth, pre-tax (pre-tax last; rerun/topup_order_check.py's side check).
#   V7  cap-aware top-up (Variant.topup = "cap_room"). Step 3 gives P1, the pre-tax outflow (w1 + x) at
#       which ordinary income reaches the cap, read under the start-of-year view; P1cap = max(P1, RMD).
#       L = max(0, P1cap - (w1 + x)) after the cap cut is the pre-tax room left under the cap. The
#       pre-tax top-up room r1 splits into slot A = min(L, r1) (within the cap) and slot B = r1 - A (above
#       it). The shortfall fills five slots in order: taxable, slot A, HSA (capped as V0), Roth, slot B;
#       the pre-tax take is A + B. Roth stays last in normal years; pre-tax above the cap is drawn only
#       once HSA and Roth are used up. Fixed per-year arithmetic, no re-solve. When L >= r1 it is V0.
#       L is computed from step 3's view before the top-up; a taxable top-up can still raise ordinary
#       income (capital gains raise taxable Social Security), which topup_raised_income_over_cap measures.


@dataclasses.dataclass(frozen=True)
class Settings:
    tol: float = 2e-5  # success: spending >= need x (1 - tol) in every year (Owl: 1e-6)
    tie: float = 1e-3  # a failing path whose sustainable spending is within this share of the need
    bisect: int = 20  # sustainable-spending bisection steps
    fill_rel: float | None = 0.25  # fill aims within min($0.50, fill_rel x tol x need); None: $0.50

    def describe(self):
        return dataclasses.asdict(self)


PRIMARY = Settings()
LEGACY = Settings(tol=1e-3, bisect=10, fill_rel=None)  # rules_hsa's R7 test and bisection


@dataclasses.dataclass(frozen=True)
class Variant:
    name: str
    label: str
    step1: str = "shares"  # "shares" or "fixed_real"
    income_cap: bool = True
    hsa_cap: bool = True
    order: tuple = (0, 1, 3, 2)  # top-up: taxable, pre-tax, HSA, Roth (used when topup == "order")
    conversions: bool = True
    optimized_only: bool = False
    # (topup) "order": the top-up fills whole accounts in `order` (V0-V6). "cap_room": V7's five slots,
    # taxable, pre-tax within the income cap's room, HSA, Roth, pre-tax above it (`order` is not read).
    topup: str = "order"

    def __post_init__(self):
        if self.topup not in TOPUP_MODES:
            raise ValueError(f"Variant.topup must be one of {TOPUP_MODES}, not {self.topup!r}")
        if self.topup == "cap_room" and not self.income_cap:
            raise ValueError("Variant.topup='cap_room' needs the income cap (its room comes from step 3)")


TOPUP_MODES = ("order", "cap_room")
CAP_ROOM_SLOTS = ("taxable", "pretax_in_cap", "hsa", "roth", "pretax_over_cap")  # V7's fill order

VARIANTS = {
    "V0": Variant("V0", "shares + RMD floor + income cap + HSA cap, top-up taxable/pre-tax/HSA/Roth"),
    "V1": Variant("V1", "V0 without the income cap (plain shares)", income_cap=False),
    "V2": Variant("V2", "V0 with the old top-up order (Roth before HSA)", order=(0, 1, 2, 3)),
    "V3": Variant("V3", "V0 without the HSA cap", hsa_cap=False),
    "V4": Variant("V4", "V0 with no conversions (x = 0)", conversions=False, optimized_only=True),
    "V5": Variant("V5", "fixed real dollars (R0 amounts), no income cap, RMD before conversion + HSA cap, V0's top-up",
                  step1="fixed_real", income_cap=False),
    # (topup, 2026-12-07)
    "V6": Variant("V6", "V0 with pre-tax last in the top-up (taxable, HSA, Roth, pre-tax)", order=(0, 3, 2, 1)),
    "V7": Variant("V7", "V0 with a cap-aware top-up (taxable, pre-tax within the income cap, HSA, Roth, "
                        "then pre-tax above the cap)", topup="cap_room"),
}

ACCT = ("taxable", "pretax", "roth", "hsa")
EPS = 1.0  # dollars (nominal): smaller moves are not counted as an event
EVENTS = (
    "income_cap_binding", "income_cap_conv_cut", "income_cap_w1_cut", "rmd_over_cap",
    "rmd_floor", "rmd_unmet", "rmd_room_conv_cut", "xmax", "share_short_pretax", "fixed_clip",
    "share_on_empty_taxable", "share_on_empty_pretax", "share_on_empty_roth", "share_on_empty_hsa",
    "share_on_empty_conversion",
    "plan_edge_taxable", "plan_edge_pretax", "plan_edge_roth", "plan_edge_hsa", "plan_edge_drain",
    "hsa_cap_shares", "hsa_cap_topup",
    "topup_any", "topup_taxable", "topup_pretax", "topup_hsa", "topup_roth", "topup_exhausted",
    "cap_cut_then_topup_pretax", "deposit",
    # (topup, 2026-12-07)
    "topup_pretax_in_room", "topup_pretax_over_cap", "roth_while_pretax_left", "topup_raised_income_over_cap",
)  # fmt: skip
EVENT_DOC = {
    "income_cap_binding": "income cap cut the pre-tax outflow; $ = conversion + withdrawal cut",
    "income_cap_conv_cut": "income cap cut the conversion; $ cut",
    "income_cap_w1_cut": "income cap cut the pre-tax withdrawal (not below the RMD); $ cut",
    "rmd_over_cap": "the RMD alone puts ordinary income above the cap (the cap cannot fix it); $ = income above the cap",
    "rmd_floor": "the share's pre-tax withdrawal was raised to the RMD; $ added",
    "rmd_unmet": "pre-tax withdrawal ends below the RMD (conversion took the room); $ missing",
    "rmd_room_conv_cut": "the conversion was cut so the pre-tax account can pay the year's RMD first; $ cut",
    "xmax": "the conversion share exceeded maxRothConversion; $ clipped",
    "share_short_pretax": "pre-tax share + conversion exceeded the pre-tax balance; $ clipped from the withdrawal",
    "fixed_clip": "V5: a fixed real amount exceeded the account balance; $ clipped",
    "share_on_empty_<acct>": "the plan draws from <acct> but the path's account is empty; $ = the plan's real amount not drawn",
    "share_on_empty_conversion": "the plan converts but the path's pre-tax account is empty; $ = plan's real conversion",
    "plan_edge_<acct>": "the plan's balance is 0 but the path holds money (share undefined: 1 if the plan draws, else 0); $ = path balance",
    "plan_edge_drain": "an undefined share set to 1 drained a path account the plan shows empty; $ drawn",
    "hsa_cap_shares": "HSA cap clipped the HSA share; $ blocked",
    "hsa_cap_topup": "HSA cap blocked top-up dollars HSA money could have paid (they went to the slots after the HSA in "
                     "the top-up, or were unfunded: Roth for V0, Roth and pre-tax for V6, Roth and pre-tax above the "
                     "cap for V7); $ blocked",
    "topup_any": "shortfall top-up invoked; $ drawn (all accounts)",
    "topup_<acct>": "top-up drew from <acct>; $ drawn",
    "topup_exhausted": "need not met after the top-up (a failing year at the success tolerance); $ = gap",
    "cap_cut_then_topup_pretax": "the income cap cut pre-tax outflow and the top-up then drew pre-tax money in the same year (the cap partly undone); $ = min(cut, pre-tax top-up)",
    "deposit": "surplus deposited to taxable; $ deposited",
    # (topup, 2026-12-07) L = max(0, max(P1, RMD) - (w1 + x)) after the cap cut, P1 from step 3's start-of-year view
    "topup_pretax_in_room": "the top-up drew pre-tax money within the income cap's remaining room L; $ = min(pre-tax take, L)",
    "topup_pretax_over_cap": "the top-up drew pre-tax money above the income cap's remaining room L; $ = pre-tax take - min(take, L)",
    "roth_while_pretax_left": "the top-up drew Roth while the pre-tax account still had top-up room after the fill "
                              "(the cost to 'Roth last'; structurally 0 when pre-tax precedes Roth, as in V0); $ = Roth drawn",
    "topup_raised_income_over_cap": "ordinary income after the top-up exceeds max(cap target, ordinary income after the "
                                    "cap cut) by more than $0.50, both read under the start-of-year view, no deposit "
                                    "(pre-tax above the cap, or a taxable top-up raising taxable Social Security); $ = excess",
}
PP_EVENTS = ("income_cap_binding", "income_cap_conv_cut", "cap_cut_then_topup_pretax", "rmd_floor", "rmd_over_cap", "xmax",
             "topup_any", "topup_pretax", "topup_hsa", "topup_roth", "hsa_cap_shares", "hsa_cap_topup",
             "deposit", "plan_edge_pretax", "plan_edge_hsa", "share_on_empty_pretax",
             "topup_pretax_in_room", "topup_pretax_over_cap", "roth_while_pretax_left", "topup_raised_income_over_cap")


def computed_events(V: Variant):
    """Events a variant can produce (the others are structurally zero for it)."""
    out = set(EVENTS)
    if not V.income_cap:
        out -= {"income_cap_binding", "income_cap_conv_cut", "income_cap_w1_cut", "rmd_over_cap",
                "cap_cut_then_topup_pretax",
                "topup_pretax_in_room", "topup_pretax_over_cap", "topup_raised_income_over_cap"}
    if not V.hsa_cap:
        out -= {"hsa_cap_shares", "hsa_cap_topup"}
    if V.step1 == "shares":
        out -= {"fixed_clip"}
    else:
        out -= {e for e in EVENTS if e.startswith(("share_on_empty", "plan_edge"))} | {"share_short_pretax"}
    return sorted(out)


class Counters:
    """Per path-year guardrail events: path-years, paths ever affected, real-dollar totals, by year,
    and per-path totals. Recording only reads the replay's arrays."""

    def __init__(self, Pn, N):
        self.Pn, self.N = Pn, N
        self.ev = {e: {"py": 0, "ever": np.zeros(Pn, bool), "usd": 0.0, "by_year": np.zeros(N, int),
                       "pp_years": np.zeros(Pn, int), "pp_usd": np.zeros(Pn)} for e in EVENTS}

    def add(self, name, n, mask, usd_real=None):
        e = self.ev[name]
        m = np.asarray(mask, bool)
        k = int(m.sum())
        if not k:
            return
        e["py"] += k
        e["by_year"][n] += k
        e["ever"] |= m
        e["pp_years"] += m
        if usd_real is not None:
            v = np.where(m, usd_real, 0.0)
            e["usd"] += float(v.sum())
            e["pp_usd"] += v

    def summary(self, V: Variant):
        comp = set(computed_events(V))
        return {
            "path_years_total": self.Pn * self.N,
            "paths_total": self.Pn,
            "events": {name: {"computed": name in comp, "path_years": e["py"], "paths": int(e["ever"].sum()),
                              "usd_real": round(e["usd"], 2), "by_year": e["by_year"].tolist()}
                       for name, e in self.ev.items()},
        }

    def per_path(self):
        return {name: {"years": self.ev[name]["pp_years"], "usd_real": self.ev[name]["pp_usd"]} for name in PP_EVENTS}


def rule_variant(Y: Year, s, V: Variant, track=False):
    """One year of a variant on every path. Returns (w, x, info); info only when tracking.
    With V0 and no HSA money this is rule_R7 followed by _fallback_rule, operation for operation."""
    R, P, n, b = Y.R, Y.P, Y.n, Y.b
    info = {} if track else None
    # 1. step one: shares (or fixed real dollars for V5)
    if V.step1 == "shares":
        x_share = R.fx[n] * b[:, 1]
        x = np.minimum(x_share, R.xmax)
        w = R.fw[:, n][None, :] * b
    else:
        x_share = P.x_plan[n] * s
        x = np.minimum(np.minimum(x_share, R.xmax), b[:, 1])
        w_fix = P.w_plan[:, n][None, :] * s[:, None]
        w = np.minimum(w_fix, b)
        if track:
            info["fixed_clip"] = np.maximum(0.0, w_fix - b).sum(axis=1) + np.maximum(
                0.0, np.minimum(x_share, R.xmax) - b[:, 1])
    if not V.conversions:
        x = np.zeros_like(x)
    # (broad fix) the RMD comes before any conversion: a conversion never takes the pre-tax room the
    # year's RMD needs. No-op for the shares (the plan's own fx_n + rho_n <= 1); binds for V5's fixed amounts.
    rmd_room = np.maximum(0.0, b[:, 1] - P.rho[n] * b[:, 1])
    if track:
        info["rmd_room_cut"] = np.maximum(0.0, x - rmd_room)
    x = np.minimum(x, rmd_room)
    if track:
        info["x_share"], info["w_share"] = x_share, w.copy()
    cap3 = None
    if V.hsa_cap and np.any(b[:, 3] > 0):
        cap3 = Y.hsa_room()
        w[:, 3] = np.minimum(w[:, 3], cap3)
    # 2. RMD floor
    rmd = np.minimum(P.rho[n] * b[:, 1], b[:, 1])
    if track:
        info["rmd"], info["x_pre_cap"] = rmd, x
        info["short_pretax"] = np.maximum(0.0, np.maximum(w[:, 1], rmd) - (b[:, 1] - x))
    w[:, 1] = np.minimum(np.maximum(w[:, 1], rmd), b[:, 1] - x)
    if track:
        info["w1_floor"] = w[:, 1].copy()
    # 3. income cap (rule_R7), decided at the start of the year: ordinary income read at the plan's
    # expected taxable yield (and, in year 0, the plan's own capital-gain rate), not the year's realised ones
    P1cap = None
    if V.income_cap:
        with Y.start_of_year_view():
            P1 = Y.pretax_to_target(w, R.O_plan[n] * s, rmd, b[:, 1])
        over = np.maximum(0.0, w[:, 1] + x - np.maximum(P1, rmd))
        cut = np.minimum(over, x)
        x = x - cut
        wcut = np.minimum(over - cut, np.maximum(0.0, w[:, 1] - rmd))
        w[:, 1] = w[:, 1] - wcut
        P1cap = np.maximum(P1, rmd)  # (topup) the cap on the pre-tax outflow w1 + x, start-of-year view
        if track:
            info["cut"], info["wcut"], info["f0"] = cut, wcut, Y.last_f0
    # 4. shortfall top-up (_fallback_rule), the HSA limited to the room the shares left
    rmd2 = P.rho[n] * b[:, 1]
    w_base = w.copy()
    w_base[:, 1] = np.minimum(np.maximum(w_base[:, 1], rmd2), b[:, 1] - x)
    rooms = np.maximum(0.0, b - w_base)
    rooms[:, 1] = np.maximum(0.0, rooms[:, 1] - x)
    if cap3 is not None:
        room3_free = rooms[:, 3].copy()
        rooms[:, 3] = np.minimum(rooms[:, 3], np.maximum(0.0, cap3 - w_base[:, 3]))
    # (topup) L: the pre-tax room left under the income cap after the cut (start-of-year information only)
    L = np.maximum(0.0, P1cap - (w_base[:, 1] + x)) if P1cap is not None else None
    if V.topup == "cap_room":
        # V7: five slots, taxable, pre-tax within L (A), HSA (capped as V0), Roth, pre-tax above L (B)
        slot_a = np.minimum(L, rooms[:, 1])
        slots = np.stack([rooms[:, 0], slot_a, rooms[:, 3], rooms[:, 2], rooms[:, 1] - slot_a], axis=1)

        def alloc(E):
            e = order_fill(E, slots, order=(0, 1, 2, 3, 4))
            return w_base + np.stack([e[:, 0], e[:, 1] + e[:, 4], e[:, 3], e[:, 2]], axis=1), x
    else:
        order = V.order

        def alloc(E):
            return w_base + order_fill(E, rooms, order), x

    E, w, x = Y.fill(alloc, rooms.sum(axis=1))
    if track:
        info["E"], info["take"] = E, w - w_base
        info["cap3"] = cap3
        if cap3 is not None:
            info["room3_extra"] = room3_free - rooms[:, 3]
        # (topup) tracking only: nothing below feeds back into w, x or any replay number
        info["rooms"], info["L"] = rooms, L
        if V.topup == "cap_room":
            info["slots"], info["e5"] = slots, order_fill(E, slots, order=(0, 1, 2, 3, 4))
        if P1cap is not None:
            with Y.start_of_year_view():
                o_cut = _ordinary_income(Y, w_base, x)  # after the cap cut, before the top-up
                o_end = _ordinary_income(Y, w, x)  # after the top-up
            info["income_excess"] = o_end - np.maximum(R.O_plan[n] * s, o_cut)
    return w, x, info


def _ordinary_income(Y: Year, w, x):
    """(topup, tracking only) Ordinary income O = magi - Q (as Year.pretax_to_target reads it) of the year's
    decisions w, x with no deposit, at Y's current yields. Not counted in Y.evals (tax_evals is unchanged)."""
    _, magi, parts = rb.year_taxes(Y.P, Y.n, Y.g, Y.gamma, None, Y.fak, Y.cgr, Y.b[:, 0], w[:, 0], w[:, 1], x, 0.0,
                                   Y.magi2)
    return magi - parts[6]


def _record(C: Counters, Y: Year, V: Variant, s, g, w, x, d, spend, need, fail, info):
    R, P, n, b = Y.R, Y.P, Y.n, Y.b
    real = 1.0 / g
    if V.income_cap:
        cut, wcut = info["cut"], info["wcut"]
        C.add("income_cap_conv_cut", n, cut > EPS, cut * real)
        C.add("income_cap_w1_cut", n, wcut > EPS, wcut * real)
        C.add("income_cap_binding", n, cut + wcut > EPS, (cut + wcut) * real)
        f0, rmd = info["f0"], info["rmd"]
        C.add("rmd_over_cap", n, (rmd > EPS) & (f0 > TOL), f0 * real)
    raise1 = np.maximum(0.0, info["w1_floor"] - info["w_share"][:, 1])
    C.add("rmd_floor", n, raise1 > EPS, raise1 * real)
    miss = np.maximum(0.0, info["rmd"] - w[:, 1])
    C.add("rmd_unmet", n, miss > EPS, miss * real)
    C.add("rmd_room_conv_cut", n, info["rmd_room_cut"] > EPS, info["rmd_room_cut"] * real)
    if V.conversions and np.isfinite(R.xmax):
        xc = np.maximum(0.0, info["x_share"] - R.xmax)
        C.add("xmax", n, xc > EPS, xc * real)
    if V.step1 == "shares":
        C.add("share_short_pretax", n, info["short_pretax"] > EPS, info["short_pretax"] * real)
        bplan = R.b_plan[:, n]
        gbar = P.gamma_plan[n]
        for j, a in enumerate(ACCT):
            C.add(f"share_on_empty_{a}", n, (P.w_plan[j, n] > EPS) & (b[:, j] <= EPS),
                  np.full(len(g), P.w_plan[j, n] / gbar))
            C.add(f"plan_edge_{a}", n, (bplan[j] <= 1.0) & (b[:, j] > EPS), b[:, j] * real)
        if V.conversions:
            C.add("share_on_empty_conversion", n, (P.x_plan[n] > EPS) & (b[:, 1] <= EPS),
                  np.full(len(g), P.x_plan[n] / gbar))
        drained = np.zeros(len(g))
        for j in range(4):
            if bplan[j] <= 1.0 and R.fw[j, n] >= 1.0:
                drained = drained + np.where(b[:, j] > EPS, info["w_share"][:, j], 0.0)
        if bplan[1] <= 1.0 and R.fx[n] >= 1.0 and V.conversions:
            drained = drained + np.where(b[:, 1] > EPS, info["x_pre_cap"], 0.0)
        C.add("plan_edge_drain", n, drained > EPS, drained * real)
    else:
        C.add("fixed_clip", n, info["fixed_clip"] > EPS, info["fixed_clip"] * real)
    gap = np.maximum(0.0, need - spend)
    if info["cap3"] is not None:
        blk = np.maximum(0.0, info["w_share"][:, 3] - info["cap3"])
        C.add("hsa_cap_shares", n, blk > EPS, blk * real)
        if V.topup == "cap_room":  # (topup) V7: after the HSA slot come Roth and pre-tax above the cap (slot B)
            after = info["e5"][:, 3] + info["e5"][:, 4]
        else:
            pos = V.order.index(3)
            after = sum(info["take"][:, j] for j in V.order[pos + 1:]) if pos < 3 else 0.0
        blocked = np.minimum(info["room3_extra"], after + gap)
        C.add("hsa_cap_topup", n, blocked > EPS, blocked * real)
    E, take = info["E"], info["take"]
    C.add("topup_any", n, E > EPS, E * real)
    for j, a in enumerate(ACCT):
        C.add(f"topup_{a}", n, take[:, j] > EPS, take[:, j] * real)
    C.add("topup_exhausted", n, fail, gap * real)
    if V.income_cap:
        undone = np.minimum(info["cut"] + info["wcut"], take[:, 1])
        C.add("cap_cut_then_topup_pretax", n, (info["cut"] + info["wcut"] > EPS) & (take[:, 1] > EPS), undone * real)
    C.add("deposit", n, d > EPS, d * real)
    # (topup, 2026-12-07) the top-up against the income cap's room and the Roth-last preference
    if V.income_cap:
        in_room = np.minimum(take[:, 1], info["L"])
        over_cap = take[:, 1] - in_room
        C.add("topup_pretax_in_room", n, in_room > EPS, in_room * real)
        C.add("topup_pretax_over_cap", n, over_cap > EPS, over_cap * real)
        exc = info["income_excess"]
        C.add("topup_raised_income_over_cap", n, exc > TOL, exc * real)
    pre_left = info["rooms"][:, 1] - take[:, 1]
    C.add("roth_while_pretax_left", n, (take[:, 2] > EPS) & (pre_left > EPS), take[:, 2] * real)


def replay_v(R: RuleParams, rates: np.ndarray, V: Variant, S: Settings, need_real=None, detail=False,
             C: Counters | None = None):
    """A variant on every path (the year loop of replay(), with the variant's rule, the success
    tolerance S.tol, and optional counters). Counters and the per-path extras only read arrays."""
    P = R.P
    Pn, N = rates.shape[0], P.N
    tau = rates[:, :N, :]
    gamma = np.ones((Pn, N + 1))
    gamma[:, 1:] = np.cumprod(1.0 + tau[:, :, 3], axis=1)
    scale = gamma[:, :N] / P.gamma_plan[None, :N]
    Ret = np.einsum("jkn,pnk->pjn", P.alpha, tau)
    fak = np.einsum("kn,pnk->pn", P.alpha[0, 1:, :], np.maximum(0.0, tau[:, :, 1:]))
    stock_prev = np.roll(tau[:, :, 0], 1, axis=1)
    cgr = np.maximum(0.0, stock_prev - P.mu)
    b = np.tile(P.b0, (Pn, 1))
    magi_hist = np.zeros((Pn, N))
    ok = np.ones(Pn, bool)
    first_fail = np.full(Pn, -1)
    min_ratio = np.full(Pn, np.inf)
    need0 = P.need_real if need_real is None else need_real
    evals = 0
    track = C is not None
    if track:
        fail_start = np.full((Pn, 4), np.nan)
        fail_left = np.full((Pn, 4), np.nan)
        tax_real = np.zeros(Pn)
        med_real = np.zeros(Pn)
        conv_real = np.zeros(Pn)
    if detail:
        x_n = np.zeros((Pn, N))
        w_n = np.zeros((Pn, 4, N))
        d_n = np.zeros((Pn, N))
        spend_real = np.zeros((Pn, N))
        bal_n = np.zeros((Pn, 4, N + 1))
        bal_n[:, :, 0] = b
        tax_n = np.zeros((Pn, N))
        O_n = np.zeros((Pn, N))
        hsa_room_n = np.full((Pn, N), np.nan)
        med_n = np.zeros((Pn, N))
    for n in range(N):
        g = gamma[:, n]
        need = need0 * g * P.xi[n] / P.xi[0]
        magi2 = magi_hist[:, n - 2] if n >= 2 else np.zeros(Pn)
        Y = Year(R, n, g, gamma, fak[:, n], cgr[:, n], b, need, magi2)
        if S.fill_rel is not None:
            Y.tol = np.minimum(TOL, S.fill_rel * S.tol * need)
        w, x, info = rule_variant(Y, scale[:, n], V, track)
        cash, T, magi, parts = Y.cash(w, x, 0.0)
        d = np.maximum(0.0, cash - need)
        for _ in range(3):
            if not (d > 0).any():
                break
            cash, T, magi, parts = Y.cash(w, x, d)
            d = np.maximum(0.0, cash - need)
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
            _record(C, Y, V, scale[:, n], g, w, x, d, spend, need, fail, info)
            if newly.any():
                left = b - w
                left[:, 1] = left[:, 1] - x
                fail_start[newly] = (b * real[:, None])[newly]
                fail_left[newly] = (np.maximum(left, 0.0) * real[:, None])[newly]
            med = parts[5]
            tax_real += (T - med) * real
            med_real += med * real
            conv_real += x * real
        if detail:
            x_n[:, n], w_n[:, :, n], d_n[:, n] = x, w, d
            spend_real[:, n] = spend / g
            tax_n[:, n] = T
            O_n[:, n] = magi - parts[6]
            med_n[:, n] = parts[5]
            if np.any(b[:, 3] > 0):
                hsa_room_n[:, n] = Y.hsa_room()
        b = np.stack(
            [
                (1 + Ret[:, 0, n]) * (b[:, 0] - w[:, 0] + d),
                (1 + Ret[:, 1, n]) * (b[:, 1] - w[:, 1] - x),
                (1 + Ret[:, 2, n]) * (b[:, 2] - w[:, 2] + P.xnet * x),
                (1 + Ret[:, 3, n]) * (b[:, 3] - w[:, 3]),
            ],
            axis=1,
        )
        b = np.maximum(b, 0.0)
        if detail:
            bal_n[:, :, n + 1] = b
    estate = b[:, 0] + b[:, 1] * (1 - P.nu) + b[:, 2] + b[:, 3] * (1 - P.nu)
    out = {"success": ok, "first_fail": first_fail, "bequest_real": estate / gamma[:, N],
           "gamma": gamma, "tax_evals": evals, "min_ratio": min_ratio}
    if track:
        out.update(fail_bal_start=fail_start, fail_bal_left=fail_left, lifetime_tax=tax_real,
                   lifetime_medicare=med_real, lifetime_conversions=conv_real,
                   end_bal=b / gamma[:, N][:, None])
    if detail:
        out.update(x_n=x_n, w_n=w_n, d_n=d_n, spend_real=spend_real, bal_n=bal_n, tax_n=tax_n, O_n=O_n,
                   hsa_room_n=hsa_room_n, med_n=med_n)
    return out


def spending_v(R, rates, V: Variant, S: Settings, success):
    """spending_cheap with the variant, its success test and S.bisect steps."""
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
            ok = replay_v(R, sub, V, S, need_real=mid)["success"]
            lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
        spending[idx] = lo
    return spending


def figures_v(R, rates, V: Variant, S: Settings = PRIMARY, per_path=False, counters=False):
    """The seven figures under a variant (as figures()), plus ties; with counters, the guardrail
    counters of the main replay and of the three stress replays."""
    target = R.P.need_real
    N = R.P.N
    C = Counters(len(rates), N) if counters else None
    main = replay_v(R, rates, V, S, C=C)
    success = main["success"]
    heirs = np.where(success, main["bequest_real"], 0.0)
    spending = spending_v(R, rates, V, S, success)
    failing = ~success
    shortfall = np.where(success, 0.0, np.clip((target - spending) / target, 0.0, 1.0))
    k, subset, early, infl = stress_sets(rates)
    base_rate = float(success[:k].mean())
    Cs = {kind: (Counters(k, N) if counters else None) for kind in ("healthcare", "early", "inflation")}
    hc = replay_v(with_medical_shock(R, HEALTHCARE_SHOCK), subset, V, S, C=Cs["healthcare"])
    ea = replay_v(R, early, V, S, C=Cs["early"])
    inf_ = replay_v(R, infl, V, S, C=Cs["inflation"])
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
                "end_bal"):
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
