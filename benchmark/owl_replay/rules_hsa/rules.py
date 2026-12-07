"""Replay an Owl plan on many market paths under a decision rule, without re-solving.

Every rule takes its parameters from Owl's one solve of the plan at the scenario's mean
rates (its "mean path") and decides year n on each path from what is known at the start of
year n on that path: start-of-year balances, the price index so far (gamma_n, i.e. realised
inflation through year n-1), and the plan's own year-n parameters. The year's tax bill is
settled within the year, as in Owl's cash-flow row: it includes the interest the taxable
account earns that year, so the amount drawn to fund the need after tax sees that year's
bond yield (the only within-year quantity any rule uses). No rule sees later years.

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
    )


def with_medical_shock(R: RuleParams, excess: float) -> RuleParams:
    factor = (1.0 + excess) ** np.arange(R.P.N)
    return dataclasses.replace(R, P=dataclasses.replace(R.P, med_excess=R.P.med_excess * factor))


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
        need_more = f < -TOL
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
            done = (np.abs(f) <= TOL) | ((f < 0) & (E >= Emax - 1e-6)) | (hi - lo < 1e-3)
            active &= ~done
            if not active.any():
                break
            step = E - f / slope
            inside = (step > lo) & (step < hi)
            En = np.where(active, np.where(inside, step, 0.5 * (lo + hi)), E)
        # a path left short by the iteration cap: take the funded end of its bracket
        short = (f < -TOL) & (hi < Emax - 1e-6)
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
