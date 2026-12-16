"""The year loop, the rules, and the seven figures.

Ported from the replay study, ``benchmark/owl_replay/married/rules/rules.py`` (rules
revision 2026-12-06b): `rule_params`, `with_medical_shock`, `order_fill`, `Year`,
`Settings`, the V0 branch of `rule_variant`, `replay_v`, `spending_v`, `stress_sets`
and `figures_v`, with the arithmetic in the same order. The study's other rules (R0 to
R7, V1 to V7, VM and VS) and its counters are not carried over.

A rule decides year n on each path from what is known at the start of year n on that
path: start-of-year balances, the price level so far, and the plan's own year-n
amounts. The year's tax bill is settled within the year, as in Owl's cash-flow row.
No rule calls Owl or any optimizer, so there is no hindsight.

Four rules, two of them the study's and two the engine's:

- **V0, "shares with guardrails"** (the study's rule for the optimized plan). Each year:
  convert the plan's share of the pre-tax balance (at most maxRothConversion, never the
  RMD's room); draw the plan's share of each account (the HSA at most the year's medical
  costs); draw at least the RMD; cut the pre-tax outflow so ordinary income stays at the
  plan's level (conversion first, never below the RMD); then top up any shortfall from
  taxable, pre-tax, HSA and Roth, in that order (Roth last); a surplus goes to taxable.
- **V0h, V0 with the HSA spent down from 65** (the optimized plan in the engine, since
  MVP1 step 2b). V0 until the year the HSA holder turns 65 (`Params.n65`). From that
  year the HSA pays for anything. The plan's own HSA share still stays within the
  year's medical costs, as Owl planned it. The top-up draws taxable, pre-tax, the HSA
  up to what is left of the year's medical costs, Roth, and only then the HSA beyond
  them (`Variant.hsa_beyond_medical_after_roth`; since 2026-12-10, before which all of
  the HSA came before Roth). Each year also draws at least the HSA's start-of-year
  balance beyond its reserve, over the plan years left: max(0, balance - reserve) /
  (N - n), the reserve being what the later plan years' medical costs will use
  (`hsa_reserve`; since 2026-12-09). So the floor never takes the HSA below what later
  years' medical costs will draw from it tax-free, it spends only the rest, the last
  year (reserve 0) draws all of it, and the HSA ends the plan empty. (MVP1 step 2b's
  floor, the whole balance over the years left, is `Variant.hsa_spend_down` "even",
  kept for comparison.) The part of a year's draw up to its medical costs stays
  tax-free; the rest is ordinary income (`params.year_taxes`). A draw above the year's
  need goes to taxable, as any surplus does. The income cap reads ordinary income
  without the HSA's taxable part (`Variant.hsa_in_income_cap`). From that year an empty
  HSA is not counted as a planned draw from an empty account, since the rule spends it
  down on purpose. A holder who does not reach 65 within the plan keeps the cap in
  every year and has no floor, so V0h is V0 for them.
- **B0, the fixed order** (the study's rule for the base plan). No conversion and no
  planned draw: the RMD, then taxable, pre-tax beyond the RMD, Roth and HSA, in that
  order, each year found by the same top-up. The HSA pays at most the year's medical
  costs in every year, as in V0 and Owl.
- **B0h, B0 with the HSA for any use from 65** (the base plan in the engine, since
  2026-12-09). B0 until the year the holder turns 65. From that year the fixed order's
  last step may draw all of the HSA, not only the year's medical costs; the part above
  them is ordinary income, as in V0h. The HSA is still drawn last, only once taxable,
  pre-tax and Roth are empty, and there is no floor, so money the base plan does not
  need stays in the HSA. A holder who does not reach 65 within the plan has B0.

Before the holder is 59 1/2, every rule keeps Roth draws within Owl's limit
(`roth_room`): the Roth balance on 1 January plus conversions that have aged five
years. Roth money above it is not there to draw that year. The study did not have this
limit; for a holder 59 1/2 or older at the start it does not apply, and the figures are
the study's.

A path is funded when spending meets the need, within ``Settings.tol``, in every year.
`figures_v` can also count a path as funded when it meets the need less a tolerance
(the solve's precision): see its docstring.
"""

import contextlib
import dataclasses

import numpy as np

from .params import (
    TAX_DETAIL,
    TAX_PARTS,
    TAX_RECORDED,
    Params,
    PlanInputs,
    medicare,
    year_taxes,
)

TOL = 0.5  # dollars of cash against the need
MAXIT = 16
EMPTY = 1.0  # dollars (nominal): an account at or below this is empty
# The three stresses, on the first paths of the set (the per-path Owl simulator's).
EARLY_SHOCK = -0.05  # S&P 500, each of the first ten years
EARLY_YEARS = 10
INFLATION_SHOCK = 0.02  # every year
HEALTHCARE_SHOCK = 0.02  # medical prices above inflation
# Kinds of planned draw the empty-account tracker counts: the accounts, then conversions.
DRAW_KINDS = ("taxable", "tax_deferred", "tax_free", "hsa", "roth_conversion")
# Sustainable spending: a safety bound on how many times the top of the search may
# double (to 2^40 times the target). No plan comes near it.
MAX_DOUBLINGS = 40
# The year's taxes as `replay_v` records them with ``detail`` (``taxes_n``) are named by
# `params.TAX_DETAIL`: the parts `params.year_taxes` returns, in its order
# (`params.TAX_PARTS`), then what they were worked from (`params.TAX_RECORDED`).


@dataclasses.dataclass(frozen=True)
class Settings:
    """How exactly the replay works a year out and judges it."""

    tol: float = 2e-5  # a year is funded when spending >= need x (1 - tol)
    bisect: int = 20  # sustainable-spending bisection steps
    fill_rel: float = 0.25  # the top-up aims within min($0.50, fill_rel x tol x need)


PRIMARY = Settings()


# The HSA spend-down floors from 65 (`Variant.hsa_spend_down`).
HSA_SPEND_DOWN = ("none", "even", "beyond_medical")


@dataclasses.dataclass(frozen=True)
class Variant:
    """A rule: where step one starts, which guardrails apply, the top-up order
    (account indices: 0 taxable, 1 pre-tax, 2 Roth, 3 HSA), and what the HSA may pay
    for once the holder is 65. With the HSA switches off (the study's V0 and B0) the
    HSA pays at most the year's medical costs in every year."""

    name: str
    label: str
    step1: str = "shares"  # "shares": the plan's shares; "none": no planned draw
    income_cap: bool = True
    order: tuple = (0, 1, 3, 2)  # top-up order: taxable, pre-tax, HSA, Roth
    conversions: bool = True
    # From the plan year the holder turns 65 (`Params.n65`), HSA money may pay for
    # anything: the top-up may draw all of it. A plan's own share stays within the
    # year's medical costs (`Year.hsa_room`), as Owl planned it. The part of a year's
    # draw above its medical costs is ordinary income (`params.year_taxes`).
    hsa_any_use_after_65: bool = False
    # From that year, a floor on each year's HSA draw, so the last year draws all of it
    # and the HSA ends the plan at zero (`HSA_SPEND_DOWN`):
    # - "none": no floor (B0h);
    # - "even": the start-of-year balance over the plan years left, N - n (MVP1 step 2b's
    #   floor, kept for comparison);
    # - "beyond_medical": only the balance beyond what the later plan years' medical
    #   costs will use, over the years left: max(0, balance - `hsa_reserve`) / (N - n)
    #   (V0h, since 2026-12-09). The reserve is valued at IRMAA tier 0, at year n's
    #   price level with medical prices' own growth, and not discounted (`hsa_reserve`).
    # Under either floor an empty HSA is not counted against the plan from that year
    # (`replay_v`, ``empty_draws``): the rule spends it down on purpose.
    hsa_spend_down: str = "none"
    # Whether the income cap reads the HSA's taxable part as ordinary income, and so cuts
    # conversions and pre-tax draws to make room for it. Only read from 65, and it
    # matters only in a year whose spend-down floor is above its medical costs. Off in
    # V0h. On 16 benchmark records both give the same figures (MVP1 step 2b).
    hsa_in_income_cap: bool = False
    # From that year, the top-up draws the HSA at its place in the order only up to what
    # is left of the year's medical costs (tax-free), and the rest of it after Roth (as
    # ordinary income): taxable, pre-tax, the HSA within the medical costs, Roth, the HSA
    # beyond them (V0h, since 2026-12-10). Roth money is tax-free either way, while HSA
    # money beyond the medical costs is taxed, and drawing it before Roth can spend the
    # reserve the "beyond_medical" floor keeps back for later medical costs. Needs the
    # HSA before Roth in `order`.
    hsa_beyond_medical_after_roth: bool = False

    def __post_init__(self):
        if self.step1 not in ("shares", "none"):
            raise ValueError(f"Variant.step1 must be 'shares' or 'none', not {self.step1!r}")
        if sorted(self.order) != [0, 1, 2, 3]:
            raise ValueError(f"Variant.order must order the four accounts, not {self.order!r}")
        if self.hsa_spend_down not in HSA_SPEND_DOWN:
            raise ValueError(
                f"Variant.hsa_spend_down must be one of {HSA_SPEND_DOWN}, "
                f"not {self.hsa_spend_down!r}"
            )
        if self.hsa_spend_down != "none" and not self.hsa_any_use_after_65:
            raise ValueError("Variant.hsa_spend_down needs hsa_any_use_after_65")
        if self.hsa_in_income_cap and not (self.income_cap and self.hsa_any_use_after_65):
            raise ValueError("Variant.hsa_in_income_cap needs income_cap and hsa_any_use_after_65")
        if self.hsa_beyond_medical_after_roth and not (
            self.hsa_any_use_after_65 and self.order.index(3) < self.order.index(2)
        ):
            raise ValueError(
                "Variant.hsa_beyond_medical_after_roth needs hsa_any_use_after_65 and the "
                "HSA before Roth in the order"
            )


V0 = Variant(
    "V0",
    "shares with guardrails: the plan's shares, RMD floor, income cap, HSA cap; "
    "top-up taxable, pre-tax, HSA, Roth",
)
B0 = Variant(
    "B0",
    "fixed order: RMD, taxable, pre-tax beyond the RMD, Roth, HSA (capped); no conversions",
    step1="none",
    income_cap=False,
    order=(0, 1, 2, 3),
    conversions=False,
)
# The engine's rule for every strategy Owl solved, since MVP1 step 2b (2026-12-08): V0,
# but from the year the holder turns 65 the HSA pays for anything and is spent down by
# the plan's end. Since 2026-12-09 the floor spends only the balance beyond what later
# years' medical costs will use (it was the whole balance over the years left, "even").
# Since 2026-12-10 the top-up draws the HSA beyond the year's medical costs only after
# Roth (before, all of the HSA came before Roth). V0 stays the study's rule, for the
# goldens.
V0H = Variant(
    "V0h",
    "shares with guardrails, HSA spent down from 65: V0, but from the year the holder "
    "turns 65 the HSA pays for anything (above the year's medical costs as ordinary "
    "income), each year draws at least its balance beyond what later years' medical "
    "costs will use, over the years left, and the top-up draws taxable, pre-tax, the HSA "
    "within the year's medical costs, Roth, then the HSA beyond them",
    hsa_any_use_after_65=True,
    hsa_spend_down="beyond_medical",
    hsa_beyond_medical_after_roth=True,
)
# The engine's rule for the plan as it stands, since 2026-12-09: B0, but from the year
# the holder turns 65 the HSA, still drawn last, pays for anything. No floor. B0 stays
# the study's rule, for the goldens.
B0H = Variant(
    "B0h",
    "fixed order, HSA for any use from 65: RMD, taxable, pre-tax beyond the RMD, Roth, "
    "HSA (capped at the year's medical costs before 65; from 65 all of it, above the "
    "medical costs as ordinary income); no conversions",
    step1="none",
    income_cap=False,
    order=(0, 1, 2, 3),
    conversions=False,
    hsa_any_use_after_65=True,
)
VARIANTS = {"V0": V0, "B0": B0, "V0h": V0H, "B0h": B0H}


@dataclasses.dataclass(frozen=True, eq=False)
class RuleParams:
    """What the year loop reads: the plan in its case, and the plan's shares."""

    P: Params
    # (N,) the income cap's target: the plan's ordinary income, nominal on its own price
    # path (`params.plan_inputs`)
    O_plan: np.ndarray
    xmax: float  # nominal conversion cap per year; 0 when the plan converts nothing
    fx: np.ndarray  # (N,) conversion over start-of-year pre-tax balance
    fw: np.ndarray  # (4, N) withdrawal over start-of-year balance
    # The plan's own yearly rates (N, 4): S&P, Baa, T-notes, inflation. The income
    # cap's start-of-year view of the taxable yield.
    tau_exp: np.ndarray


def rule_params(P: Params, plan: PlanInputs, xmax_option: float) -> RuleParams:
    """The plan's shares of each start-of-year balance, and its conversion cap."""
    N = P.N
    b = plan.b_plan
    x, w = P.x_plan, P.w_plan

    def share(num, den):
        return np.where(den > 1.0, num / np.maximum(den, 1.0), np.where(num > 1.0, 1.0, 0.0))

    fx = np.clip(share(x, b[1, :N]), 0.0, 1.0)
    fw = np.clip(share(w, b[:, :N]), 0.0, 1.0)
    converts = bool(np.any(x > 1.0))
    return RuleParams(
        P=P,
        O_plan=plan.O_plan,
        xmax=float(xmax_option) if converts else 0.0,
        fx=fx,
        fw=fw,
        tau_exp=plan.tau_exp,
    )


def with_medical_shock(R: RuleParams, excess: float) -> RuleParams:
    """Owl's healthcare stress: the case rebuilt with the medical inflation excess raised,
    so Medicare premiums and the HSA cap grow by (1 + e + shock)^n."""
    rate = R.P.med_rate + excess
    factor = (1 + rate) ** np.arange(R.P.N)
    return dataclasses.replace(R, P=dataclasses.replace(R.P, med_excess=factor, med_rate=rate))


def hsa_reserve(P: Params, n: int, g: np.ndarray) -> np.ndarray:
    """What V0h's spend-down floor leaves in the HSA at the start of year n, on every path
    (``g``, the path's price level in year n): the HSA's expected tax-free use in the plan
    years after n, the sum over k = n + 1 .. N - 1 of year k's medical cap as
    `Year.hsa_room` works it out (Medicare premiums for those on Medicare that year, plus
    other medical costs). Each year's cap is taken

    - at IRMAA tier 0, the premiums with no surcharge: a later year's tier is set by MAGI
      not yet earned, so it is not known at the start of year n;
    - at year n's price level on the path, with medical prices' own growth above
      inflation (``P.med_excess[k]``): inflation after year n is not known yet, and the
      HSA's own returns are taken to keep pace with it;
    - not discounted.

    In the last plan year it is 0, so the floor draws the whole balance. Everything it
    reads is known at the start of year n."""
    later = slice(n + 1, P.N)
    per_year = P.med_excess[later] * (P.med_frac[later] * P.fees_b[0] + P.other_med_k)
    return g * float(per_year.sum())


def order_fill(E, rooms, order):
    """Spread E (P,) over slots in order, each up to its room (P, k): the four accounts,
    or the accounts with the HSA split in two (`rule_variant`)."""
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
        self.tol = TOL  # cash tolerance of fill: a scalar or one per path
        self._hsa_room = None
        # Before 59 1/2, what Roth may still give this year on each path (`roth_room`);
        # None from the year the holder is 59 1/2.
        self.roth_room = None
        # Whether the HSA draw above the year's medical costs is taxed (`hsa_over`): from
        # the year the holder turns 65, under a rule with `hsa_any_use_after_65`.
        self.hsa_taxed = False

    @contextlib.contextmanager
    def start_of_year_view(self):
        """What a start-of-year decision may read: the taxable account's yield at the
        plan's expected rates for year n (the realised yield is known only at the end of
        the year) and, in year 0, the plan's own capital-gain rate (Owl's settlement
        reads the path's last year there). From year 1 on, the capital-gain rate is
        last year's stock return, already known."""
        te = self.R.tau_exp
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
        """Owl's HSA medical cap for the year (plan.py _add_hsa_medical_cap): HSA
        withdrawals <= the year's Medicare premiums with IRMAA (0 before Medicare) plus
        other medical costs, other_medical_k x gamma_n x (1 + excess)^n."""
        if self._hsa_room is None:
            med = medicare(self.P, self.n, self.g, self.gamma, self.magi2)
            self._hsa_room = med + self.P.other_med_k * self.g * self.P.med_excess[self.n]
        return self._hsa_room

    def hsa_reserve(self):
        """`hsa_reserve` for this year, on every path."""
        return hsa_reserve(self.P, self.n, self.g)

    def hsa_over(self, w):
        """The part of the year's HSA draw above its medical costs: ordinary income. The
        qualified part, min(draw, `hsa_room`), stays tax-free. The cap reads MAGI from two
        years back, so it is known at the start of the year."""
        return np.maximum(0.0, w[:, 3] - self.hsa_room())

    def taxes(self, w, x, d, hsa_taxed=None, record=None):
        """The year's taxes; ``hsa_taxed`` overrides `hsa_taxed` (the income cap's view).
        ``record``, a dict, receives what they were worked from (`year_taxes`)."""
        self.evals += 1
        taxed = self.hsa_taxed if hsa_taxed is None else hsa_taxed
        return year_taxes(
            self.P, self.n, self.g, self.gamma, self.fak, self.cgr,
            self.b[:, 0], w[:, 0], w[:, 1], x, d, self.magi2,
            hsa=self.hsa_over(w) if taxed else None, detail=record,
        )  # fmt: skip

    def cash(self, w, x, d, record=None):
        T, magi, parts = self.taxes(w, x, d, record=record)
        return self.inc + w.sum(axis=1) - T, T, magi, parts

    def fill(self, alloc, Emax, E0=None):
        """E in [0, Emax] per path so the year's cash (no deposit) meets the need;
        alloc(E) -> (w, x). Secant steps inside a bracket, bisection when a step leaves
        it. Cash is increasing in E."""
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

    def pretax_to_target(self, w, target, lo_p1, hi_p1, hsa=True):
        """Pre-tax outflow P1 = w1 + x in [lo_p1, hi_p1] at which ordinary income reaches
        the target, with the other withdrawals as in w. With ``hsa`` False, ordinary income
        is read as if the HSA draw were tax-free, as in Owl's plan."""
        taxed = None if hsa else False

        def O_of(p1):
            ww = w.copy()
            ww[:, 1] = p1
            T, magi, parts = self.taxes(ww, np.zeros_like(p1), 0.0, hsa_taxed=taxed)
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


def rule_variant(Y: Year, s, V: Variant):
    """One year of a rule on every path. Returns (w, x)."""
    R, P, n, b = Y.R, Y.P, Y.n, Y.b
    # 1. step one: the plan's shares (V0), or no planned draw (B0)
    if V.step1 == "shares":
        x = np.minimum(R.fx[n] * b[:, 1], R.xmax)
        w = R.fw[:, n][None, :] * b
    else:
        x = np.zeros(b.shape[0])
        w = np.zeros_like(b)
    if not V.conversions:
        x = np.zeros_like(x)
    # Before 59 1/2, a Roth draw stays within Owl's limit; the rest is not there this year.
    roth_left = Y.roth_room
    if roth_left is not None:
        w[:, 2] = np.minimum(w[:, 2], roth_left)
    # The RMD comes before any conversion: a conversion never takes the pre-tax room the
    # year's RMD needs. A no-op for the shares (the plan's own fx_n + rho_n <= 1).
    rmd_room = np.maximum(0.0, b[:, 1] - P.rho[n] * b[:, 1])
    x = np.minimum(x, rmd_room)
    # The plan's HSA share pays at most the year's medical costs, as Owl planned it (B0
    # and B0h plan no draw). From the year the holder turns 65, under
    # `hsa_any_use_after_65`, the top-up may draw the rest for anything, and under
    # `hsa_spend_down` the year draws at least a floor: an even share, over the plan's
    # remaining years, of the whole balance ("even") or of the balance beyond what later
    # years' medical costs will use ("beyond_medical", `hsa_reserve`).
    cap3 = None
    if np.any(b[:, 3] > 0):
        w[:, 3] = np.minimum(w[:, 3], Y.hsa_room())
        if V.hsa_any_use_after_65 and n >= P.n65:
            if V.hsa_spend_down == "even":
                w[:, 3] = np.maximum(w[:, 3], b[:, 3] / (P.N - n))
            elif V.hsa_spend_down == "beyond_medical":
                beyond = np.maximum(0.0, b[:, 3] - Y.hsa_reserve())
                w[:, 3] = np.maximum(w[:, 3], beyond / (P.N - n))
        else:
            cap3 = Y.hsa_room()
    # 2. RMD floor
    rmd = np.minimum(P.rho[n] * b[:, 1], b[:, 1])
    w[:, 1] = np.minimum(np.maximum(w[:, 1], rmd), b[:, 1] - x)
    # 3. income cap, decided at the start of the year: ordinary income read at the plan's
    # expected taxable yield (and, in year 0, the plan's own capital-gain rate)
    if V.income_cap:
        target = R.O_plan[n] * s
        with Y.start_of_year_view():
            P1 = Y.pretax_to_target(w, target, rmd, b[:, 1], hsa=V.hsa_in_income_cap)
        over = np.maximum(0.0, w[:, 1] + x - np.maximum(P1, rmd))
        cut = np.minimum(over, x)
        x = x - cut
        wcut = np.minimum(over - cut, np.maximum(0.0, w[:, 1] - rmd))
        w[:, 1] = w[:, 1] - wcut
    # 4. shortfall top-up in the rule's order, the HSA limited to the room step one left
    # (all of its balance once it pays for anything; under `hsa_beyond_medical_after_roth`
    # the part beyond the year's medical costs comes after Roth, below)
    rmd2 = P.rho[n] * b[:, 1]
    w_base = w.copy()
    w_base[:, 1] = np.minimum(np.maximum(w_base[:, 1], rmd2), b[:, 1] - x)
    rooms = np.maximum(0.0, b - w_base)
    rooms[:, 1] = np.maximum(0.0, rooms[:, 1] - x)
    if cap3 is not None:
        rooms[:, 3] = np.minimum(rooms[:, 3], np.maximum(0.0, cap3 - w_base[:, 3]))
    if roth_left is not None:
        rooms[:, 2] = np.minimum(rooms[:, 2], np.maximum(0.0, roth_left - w_base[:, 2]))
    order = V.order
    # When the HSA pays for anything and comes last in the order (B0h), the year is first
    # filled as the capped rule fills it, the HSA within its medical costs, and filled
    # again with all of it only on the paths that leaves short. The HSA being last, both
    # fills draw the same; this way a year the medical costs suffice for is the capped
    # rule's (B0's) bit for bit, the search for the draw being the same.
    whole = None
    if cap3 is None and order[-1] == 3 and V.hsa_any_use_after_65 and np.any(b[:, 3] > 0):
        whole = rooms[:, 3].copy()
        rooms[:, 3] = np.minimum(rooms[:, 3], np.maximum(0.0, Y.hsa_room() - w_base[:, 3]))

    def alloc(E):
        return w_base + order_fill(E, rooms, order), x

    E, w, x = Y.fill(alloc, rooms.sum(axis=1))
    if whole is not None:
        short = Y.cash(w, x, 0.0)[0] < Y.need - Y.tol
        if short.any():
            rooms[:, 3] = whole
            _, w_all, _ = Y.fill(alloc, rooms.sum(axis=1))
            w = np.where(short[:, None], w_all, w)
    # From 65 under `hsa_beyond_medical_after_roth` (V0h), the HSA's room in the order is
    # split in two slots: what is left of the year's medical costs after step one's draw,
    # at the HSA's place, and the rest, after Roth. The year is first filled as before,
    # all of the HSA at its place, and filled again with the two slots only on the paths
    # where that drew the HSA beyond the medical costs while Roth still had room. So a
    # year whose top-up stays within taxable, pre-tax and the HSA's medical room is the
    # one-slot fill's, bit for bit; where Roth is drawn in full, both orders draw the same
    # to float precision. A first fill can leave about 1e-12 dollars in Roth, which fills
    # the year again for the same draws.
    if cap3 is None and V.hsa_beyond_medical_after_roth and np.any(b[:, 3] > 0):
        medical = np.minimum(rooms[:, 3], np.maximum(0.0, Y.hsa_room() - w_base[:, 3]))
        take = order_fill(E, rooms, order)
        again = (take[:, 3] > medical) & (take[:, 2] < rooms[:, 2])
        if again.any():
            # slots: 0 taxable, 1 pre-tax, 2 Roth, 3 the HSA within the medical costs,
            # 4 the HSA beyond them, right after Roth
            slots = np.column_stack([rooms[:, :3], medical, rooms[:, 3] - medical])
            after = order.index(2) + 1
            slot_order = (*order[:after], 4, *order[after:])

            def alloc_slots(E):
                take = order_fill(E, slots, slot_order)
                take[:, 3] += take[:, 4]
                return w_base + take[:, :4], x

            _, w_after, _ = Y.fill(alloc_slots, rooms.sum(axis=1), E0=E)
            w = np.where(again[:, None], w_after, w)
    return w, x


def start_balances(P: Params, tau0: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Each path's household balances on 1 January (paths, 4) and the holder's Roth
    balance on 1 January (paths,), from the paths' first-year rates ``tau0`` (paths, 4).

    With a 1 January start they are the case's on every path. With a later start date the
    balances entered are taken back to 1 January at each path's own first-year return, as
    Owl does on each path of its own Monte Carlo (it solves again on the path's rates,
    plan.py ``_add_initial_balances``). So every path holds the balances entered on the
    start date, and only the rest of the first year is at risk. On the plan's mean path
    these are `params.jan1_balances`."""
    paths = len(tau0)
    if P.spent == 0:
        return np.tile(P.b0, (paths, 1)), np.full(paths, P.roth0)
    grown = np.einsum("ijk,pk->pij", P.alpha0_i, tau0)
    beta = P.beta_start[None] / (1 + P.spent * grown)
    return beta.sum(axis=1), beta[:, P.holder0, 2]


def roth_room(
    P: Params, n: int, roth0: np.ndarray, drawn: np.ndarray, converted: np.ndarray
) -> np.ndarray:
    """What the holder may still draw from Roth in year n, before the year they are
    59 1/2 (``n < P.n595``), on every path: Owl's limit (plan.py
    ``_add_roth_early_withdrawal_limits``), on the holder's own row.
    Roth draws up to year n stay within the Roth balance on 1 January of the plan's
    first year (``roth0``, by path: `start_balances`), plus conversions
    of year n - 5 or earlier (times ``xnet``), plus contributions in the plan's years
    (none: the gate refuses them). So neither earnings nor a conversion still in its
    five-year period come out before 59 1/2. ``drawn`` is what each path has drawn from
    Roth before year n; ``converted`` is (paths, N), each year's conversion."""
    matured = P.xnet * converted[:, : max(0, n - 4)].sum(axis=1)
    return np.maximum(0.0, roth0 + matured - drawn)


def replay_v(
    R: RuleParams,
    rates: np.ndarray,
    V: Variant,
    S: Settings,
    need_real=None,
    detail=False,
    trace=False,
):
    """A rule on every path. ``rates`` is (paths, years, 4): S&P, Baa, T-notes, inflation.
    ``need_real`` overrides the target (a number, or one per path). Returns success,
    the first failing plan year (-1 if none), the estate in today's dollars, the price
    path, the worst spending over need, and for every path and kind of draw whether the
    plan drew from an empty account (``empty_draws``, `DRAW_KINDS`).

    With ``detail``, also the yearly flows, balances and taxes, nominal, (paths, N) by
    year unless noted: conversions ``x_n``, withdrawals ``w_n`` (paths, 4, N), deposits
    to taxable ``d_n``, spending ``spend_real`` (today's dollars) against the need
    ``need_n``, whether the year was funded ``funded_n``, the RMD ``rmd_n``, Social
    Security ``ss_n``, start-of-year balances ``bal_n`` (paths, 4, N + 1), the year's
    taxes and premiums ``tax_n``, ordinary income ``O_n``, Medicare ``med_n``, the HSA's
    medical cap ``hsa_room_n`` and taxable part ``hsa_taxed_n``, and ``taxes_n``, a dict
    of each tax and what it was worked from (`TAX_DETAIL`). They come from the evaluation
    the year's cash used, and recording them changes no figure. With them, the rest of
    what that evaluation passed `params.year_taxes`, so a caller can evaluate the year
    again with one flow changed: the taxable account's interest yield ``fak_n``, the
    capital-gain rate ``cgr_n`` and MAGI two years back ``magi2_n``.

    With ``trace``, also two arrays (paths, N + 1) in today's dollars (each year over the
    path's own price level): ``tax_to_date``, the tax paid before each plan year (column
    N is the plan's whole tax), and ``savings``, the four balances held at the start of
    each year (column N at the plan's end). A year's tax is the five parts the yearly
    rows' ``total_tax`` sums (federal, capital gains, NIIT, penalty, state), not ``T``,
    which also holds Medicare premiums. Recording them changes no figure."""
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
    b, roth0 = start_balances(P, tau[:, 0, :])
    magi_hist = np.zeros((Pn, N))
    ok = np.ones(Pn, bool)
    first_fail = np.full(Pn, -1)
    min_ratio = np.full(Pn, np.inf)
    need0 = P.need_real if need_real is None else need_real
    evals = 0
    # The plan drew from an empty account: a planned draw (or conversion) above $1 in a
    # year whose start-of-year balance is at most $1 (under a spend-down floor,
    # `Variant.hsa_spend_down`, the HSA only before the holder is 65). Only read, never
    # changes a figure.
    empty_draws = np.zeros((Pn, len(DRAW_KINDS)), bool)
    # For Owl's limit on Roth draws before 59 1/2 (`roth_room`): Roth drawn so far and
    # each year's conversion. Only read before 59 1/2.
    roth_drawn = np.zeros(Pn)
    converted = np.zeros((Pn, N))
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
        hsa_taxed_n = np.zeros((Pn, N))
        med_n = np.zeros((Pn, N))
        need_n = np.zeros((Pn, N))
        funded_n = np.zeros((Pn, N), bool)
        rmd_n = np.zeros((Pn, N))
        ss_n = np.zeros((Pn, N))
        taxes_n = {key: np.zeros((Pn, N)) for key in TAX_DETAIL}
        magi2_n = np.zeros((Pn, N))
    if trace:
        tax_to_date = np.zeros((Pn, N + 1))
        savings = np.zeros((Pn, N + 1))
    for n in range(N):
        g = gamma[:, n]
        need = need0 * g * P.xi[n] / P.xi[0]
        magi2 = magi_hist[:, n - 2] if n >= 2 else np.zeros(Pn)
        Y = Year(R, n, g, gamma, fak[:, n], cgr[:, n], b, need, magi2)
        Y.tol = np.minimum(TOL, S.fill_rel * S.tol * need)
        if n < P.n595:
            Y.roth_room = roth_room(P, n, roth0, roth_drawn, converted)
        Y.hsa_taxed = V.hsa_any_use_after_65 and n >= P.n65
        if V.step1 == "shares":
            empty = b <= EMPTY
            planned = P.w_plan[:, n] > EMPTY
            if V.hsa_spend_down != "none" and n >= P.n65:
                # The rule spends the HSA down on purpose from 65: an empty HSA then says
                # nothing about the plan. Under "beyond_medical" the floor keeps back what
                # later years' medical costs will use, but the top-up may still spend
                # that reserve on anything in a short year (in V0h only once Roth is
                # empty), and the HSA still ends the plan empty by design.
                planned = planned.copy()
                planned[3] = False
            empty_draws[:, :4] |= empty & planned[None, :]
            if V.conversions and P.x_plan[n] > EMPTY:
                empty_draws[:, 4] |= empty[:, 1]
        w, x = rule_variant(Y, scale[:, n], V)
        # surplus to taxable: d solves d = cash(d) - need (the deposit earns the year's interest)
        # With detail, each evaluation records what its taxes were worked from; the last
        # one, which the year's cash uses, stays.
        record = {} if detail else None
        cash, T, magi, parts = Y.cash(w, x, 0.0, record=record)
        d = np.maximum(0.0, cash - need)
        for _ in range(3):
            if not (d > 0).any():
                break
            cash, T, magi, parts = Y.cash(w, x, d, record=record)
            d = np.maximum(0.0, cash - need)
        spend = np.minimum(cash - d, need)
        fail = spend < need * (1 - S.tol)
        min_ratio = np.minimum(
            min_ratio, np.where(need > 0, spend / np.where(need > 0, need, 1.0), 1.0)
        )
        newly = fail & ok
        first_fail[newly] = n
        ok &= ~fail
        magi_hist[:, n] = magi
        evals += Y.evals
        roth_drawn = roth_drawn + w[:, 2]
        converted[:, n] = x
        if trace:
            paid = (parts[0] + parts[1] + parts[2] + parts[3] + parts[4]) / g
            tax_to_date[:, n + 1] = tax_to_date[:, n] + paid
            savings[:, n] = b.sum(axis=1) / g
        if detail:
            x_n[:, n], w_n[:, :, n], d_n[:, n] = x, w, d
            spend_real[:, n] = spend / g
            tax_n[:, n] = T
            O_n[:, n] = magi - parts[6]
            med_n[:, n] = parts[5]
            if np.any(b[:, 3] > 0):
                hsa_room_n[:, n] = Y.hsa_room()
            if Y.hsa_taxed:
                hsa_taxed_n[:, n] = Y.hsa_over(w)
            need_n[:, n], funded_n[:, n] = need, ~fail
            rmd_n[:, n] = np.minimum(P.rho[n] * b[:, 1], b[:, 1])
            ss_n[:, n] = P.zeta[n] * g
            magi2_n[:, n] = magi2
            for key, value in zip(TAX_PARTS, parts, strict=True):
                taxes_n[key][:, n] = value
            for key in TAX_RECORDED:
                taxes_n[key][:, n] = record[key]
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
    if trace:
        savings[:, N] = b.sum(axis=1) / gamma[:, N]
    out = {
        "success": ok,
        "first_fail": first_fail,
        "bequest_real": estate / gamma[:, N],
        "gamma": gamma,
        "tax_evals": evals,
        "min_ratio": min_ratio,
        "empty_draws": empty_draws,
    }
    if detail:
        out.update(
            x_n=x_n, w_n=w_n, d_n=d_n, spend_real=spend_real, bal_n=bal_n, tax_n=tax_n,
            O_n=O_n, hsa_room_n=hsa_room_n, hsa_taxed_n=hsa_taxed_n, med_n=med_n,
            need_n=need_n, funded_n=funded_n, rmd_n=rmd_n, ss_n=ss_n, taxes_n=taxes_n,
            fak_n=fak, cgr_n=cgr, magi2_n=magi2_n,
        )  # fmt: skip
    if trace:
        out.update(tax_to_date=tax_to_date, savings=savings)
    return out


def _bisect(R, rates, V, S, lo, hi):
    """``S.bisect`` halvings per path of [lo, hi]: lo stays funded, hi not."""
    for _ in range(S.bisect):
        mid = 0.5 * (lo + hi)
        ok = replay_v(R, rates, V, S, need_real=mid)["success"]
        lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
    return lo, hi


def _reads_cap(spending, at_cap) -> bool:
    """Does the 10th percentile read a value the top of the bisection set?"""
    raised = np.where(at_cap, 2.0 * spending.max() + 1.0, spending)
    return bool(np.quantile(raised, 0.10) != np.quantile(spending, 0.10))


def spending_v(R, rates, V: Variant, S: Settings, success):
    """Sustainable spending per path: the most the rule funds, in today's dollars a year.

    Failing paths are bisected between 0 and the target. Funded paths are set to the
    target, so per-path spending is truncated there; only when fewer paths fail than the
    10th percentile reads are they bisected too, between the target and twice it. While
    the 10th percentile reads paths that funded every step, the top doubles and only
    those paths are bisected again, so the figure is the plan's own, not the top of the
    search. `MAX_DOUBLINGS` only guards the loop."""
    target = R.P.need_real
    n = len(rates)
    spending = np.full(n, target)
    groups = [(np.flatnonzero(~success), 0.0, target)]
    if (~success).sum() < int(0.1 * (n - 1)) + 2:
        groups.append((np.flatnonzero(success), target, 2 * target))
    at_cap = np.zeros(n, bool)
    for idx, lo0, hi0 in groups:
        if len(idx) == 0:
            continue
        lo, hi = np.full(len(idx), lo0), np.full(len(idx), hi0)
        lo, hi = _bisect(R, rates[idx], V, S, lo, hi)
        spending[idx] = lo
        if hi0 > target:
            at_cap[idx] = hi == hi0
    top = 2 * target
    for _ in range(MAX_DOUBLINGS):
        if not at_cap.any() or not _reads_cap(spending, at_cap):
            break
        idx = np.flatnonzero(at_cap)
        top = 2 * top
        lo, hi = _bisect(R, rates[idx], V, S, spending[idx], np.full(len(idx), top))
        spending[idx] = lo
        at_cap[idx] = hi == top
    return spending


def stress_sets(rates):
    """The stressed paths: the first k of the set (a quarter, at least 10), with the
    early-retirement and inflation shocks applied."""
    k = min(len(rates), max(10, len(rates) // 4))
    subset = rates[:k]
    early = subset.copy()
    early[:, :EARLY_YEARS, 0] += EARLY_SHOCK
    infl = subset.copy()
    infl[:, :, 3] += INFLATION_SHOCK
    return k, subset, early, infl


@dataclasses.dataclass(frozen=True, eq=False)
class Outcome:
    """One plan on one set of paths: the seven figures and what they came from."""

    figures: dict[str, float]
    success: np.ndarray  # (paths,) funded, rescued paths included
    rescued: np.ndarray  # (paths,) funded only within the tolerance
    first_fail: np.ndarray  # (paths,) the main replay's first failing plan year, -1 if none
    spending: np.ndarray  # (paths,) sustainable spending, truncated (see spending_v)
    shortfall: np.ndarray  # (paths,) (target - spending) / target on failing paths
    heirs: np.ndarray  # (paths,) the estate following the plan, today's dollars; 0 failing
    empty_account_draws: dict[str, float]  # share of paths, by kind of draw and "any"
    stress_paths: int  # the first k paths carry the stresses
    stress_success: dict[str, np.ndarray]  # (k,) funded under "healthcare", "early", "inflation"
    # With ``trace``, the main replay's ``tax_to_date`` and ``savings`` (`replay_v`),
    # (paths, N + 1), today's dollars; None otherwise. Never logged.
    trace: dict[str, np.ndarray] | None = None


def _funded(R, rates, V, S, tolerance, trace=False):
    """Which paths are funded: the replay at the target, then, for the paths it fails, a
    second replay at the target less the tolerance. Returns (success, rescued, heirs,
    main); heirs come from the replay that funded the path, and are 0 on a failing one.
    With ``trace`` the main replay keeps each path's tax to date and savings."""
    main = replay_v(R, rates, V, S, trace=trace)
    success = main["success"].copy()
    heirs = np.where(success, main["bequest_real"], 0.0)
    rescued = np.zeros_like(success)
    if tolerance > 0 and not success.all():
        idx = np.flatnonzero(~success)
        again = replay_v(R, rates[idx], V, S, need_real=R.P.need_real * (1 - tolerance))
        rescued[idx] = again["success"]
        heirs[idx] = np.where(again["success"], again["bequest_real"], 0.0)
        success |= rescued
    return success, rescued, heirs, main


def figures_v(
    R: RuleParams,
    rates,
    V: Variant,
    S: Settings = PRIMARY,
    tolerance: float = 0.0,
    trace: bool = False,
):
    """The seven figures of a rule on a set of paths, as the study's figures_v.

    With ``tolerance`` above 0, a path the rule fails at the target is still funded when
    it meets the target less that share in every year ("rescued"): the owner's rule that
    a shortfall within the solve's precision counts as funded. A rescued path is not
    failing, so its spending is the target and its shortfall 0; its heirs come from the
    rescue replay. The three stresses use the same test. At 0 the figures are the
    study's.

    With ``trace``, the outcome keeps the main replay's tax to date and savings on every
    path (`Outcome.trace`); the rescue and stress replays keep none."""
    target = R.P.need_real
    success, rescued, heirs, main = _funded(R, rates, V, S, tolerance, trace=trace)
    spending = spending_v(R, rates, V, S, success)
    failing = ~success
    shortfall = np.where(success, 0.0, np.clip((target - spending) / target, 0.0, 1.0))
    k, subset, early, infl = stress_sets(rates)
    base_rate = float(success[:k].mean())
    hc = _funded(with_medical_shock(R, HEALTHCARE_SHOCK), subset, V, S, tolerance)[0]
    ea = _funded(R, early, V, S, tolerance)[0]
    inf_ = _funded(R, infl, V, S, tolerance)[0]
    figures = {
        "probability_of_success": float(success.mean()),
        "shortfall_severity": float(np.median(shortfall[failing])) if failing.any() else 0.0,
        "sustainable_spending": float(np.quantile(spending, 0.10)),
        "median_net_to_heirs": float(np.median(heirs)),
        "healthcare_risk": base_rate - float(hc.mean()),
        "early_retirement_risk": base_rate - float(ea.mean()),
        "inflation_risk": base_rate - float(inf_.mean()),
    }
    draws = main["empty_draws"]
    shares = {kind: float(draws[:, j].mean()) for j, kind in enumerate(DRAW_KINDS)}
    shares["any"] = float(draws.any(axis=1).mean())
    return Outcome(
        figures=figures,
        success=success,
        rescued=rescued,
        first_fail=main["first_fail"],
        spending=spending,
        shortfall=shortfall,
        heirs=heirs,
        empty_account_draws=shares,
        stress_paths=int(k),
        stress_success={"healthcare": hc, "early": ea, "inflation": inf_},
        trace=({"tax_to_date": main["tax_to_date"], "savings": main["savings"]} if trace else None),
    )
