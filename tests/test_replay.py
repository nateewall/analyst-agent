"""The replay (engines/owl/replay): the study's rule, ported, against the study's numbers.

Skipped unless owlplanner is installed. Plans are the MVP1 benchmark records and variants
of the demo client, solved by Owl at the pinned planning date; the replay itself is a few
array operations a year. About 75 seconds in all, most of it Owl solving the plans.
"""

import copy
import csv
import dataclasses
import sys
import types
from datetime import date
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("owlplanner")

# The benchmark package sits beside src/; pytest puts it on the path only when it
# collects benchmark/ itself.
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from benchmark.mvp1 import records  # noqa: E402
from benchmark.mvp1.convert import record_to_plan  # noqa: E402

from analyst_agent.config import Settings  # noqa: E402
from analyst_agent.counterfactual import BASE  # noqa: E402
from analyst_agent.engines import CannotRepresent, OutOfScope  # noqa: E402
from analyst_agent.engines.owl import REPLAY_CARRY, clock, market, replay  # noqa: E402
from analyst_agent.engines.owl.case import OwlCase  # noqa: E402
from analyst_agent.engines.owl.core import OwlCore  # noqa: E402
from analyst_agent.engines.owl.replay import gate, params, rule  # noqa: E402
from analyst_agent.fixtures import job_loss_at_58_owl  # noqa: E402
from analyst_agent.placeholders import MARKET_SETS  # noqa: E402

DAY = date(2026, 12, 6)
STUDY = ROOT / "benchmark" / "owl_replay"
FIGURES = (
    "probability_of_success",
    "shortfall_severity",
    "sustainable_spending",
    "median_net_to_heirs",
    "healthcare_risk",
    "early_retirement_risk",
    "inflation_risk",
)


@pytest.fixture(scope="module", autouse=True)
def _planning_date():
    """The goldens were made at this planning date, whatever the environment sets."""
    assert Settings().planning_day == DAY
    with clock.pinned(DAY):
        yield


# records and paths -----------------------------------------------------------------

_RECORDS: dict[str, types.SimpleNamespace] = {}


def _record(rid: str) -> types.SimpleNamespace:
    """A benchmark record's optimized plan, as the Owl engine solves it, and its parts."""
    if rid not in _RECORDS:
        spec, _ = records.split_id(rid)
        document = record_to_plan(records.record(rid), rid, spec=spec).plan
        core = OwlCore(OwlCase.from_document(document), "replay-test")
        optimum = core.need().optimum
        horizon = core.horizon()
        built = core.build(market.owl_library().resolve(BASE))
        _RECORDS[rid] = types.SimpleNamespace(
            target=core.target(),
            tolerance=core.success_tolerance(),
            horizon=horizon,
            built=built,
            solved=optimum.plan,
            case=replay.case_inputs(built, horizon=horizon),
            plan=replay.plan_inputs(optimum.plan),
        )
    return _RECORDS[rid]


def _rates(name: str, horizon: int) -> np.ndarray:
    base = market.owl_library().resolve(BASE)
    return market.paths(base, market.bank_for(MARKET_SETS[name], horizon), horizon)


def _main(r, rates, variant=rule.V0, detail=False):
    """The main replay of a record's optimized plan (V0, V0h) or base plan (B0)."""
    plan = None if variant.step1 == "none" else r.plan
    R = replay.rule_inputs(r.case, plan, r.target)
    return rule.replay_v(R, rates, variant, rule.PRIMARY, detail=detail), R


# goldens against the study -----------------------------------------------------------

# The study's own run of these two cells (married/rules, rules revision 2026-12-06b, the
# optimized plan, base scenario, loop-v0) printed these figures. Failing paths, spending
# and heirs are also in the step-2 design; the port matched them bit for bit.
GOLDEN = {
    "BU-1_r0": (380, 0.62, 0.11206674575805663, 74191.73341756058, 240479.8095064268,
                0.012, 0.208, 0.188),
    "IV-1_r0": (235, 0.765, 0.11383533477783214, 84297.92992589567, 811982.1476590084,
                0.04, 0.2, 0.2),
}  # fmt: skip


@pytest.mark.parametrize("rid", sorted(GOLDEN))
def test_the_seven_figures_are_the_studys(rid):
    # The study's rule, V0, named: the engine replays a strategy by V0h since MVP1 step 2b.
    r = _record(rid)
    rates = _rates("loop-v0", r.horizon)
    out = replay.simulate(r.case, r.plan, target=r.target, rates=rates, variant=rule.V0)
    failing, *figures = GOLDEN[rid]
    want = dict(zip(FIGURES, figures, strict=True))
    got = out.figures
    assert int((~out.success).sum()) == failing
    assert got["probability_of_success"] == pytest.approx(want["probability_of_success"], abs=1e-3)
    assert got["shortfall_severity"] == pytest.approx(want["shortfall_severity"], abs=1e-9)
    for money in ("sustainable_spending", "median_net_to_heirs"):
        assert got[money] == pytest.approx(want[money], abs=0.01)
    for risk in ("healthcare_risk", "early_retirement_risk", "inflation_risk"):
        assert got[risk] == pytest.approx(want[risk], abs=1e-3)
    assert not out.rescued.any()


# The base plan's seven figures through the engine before MVP1 step 2b
# (benchmark/mvp1/replay_table.json of MVP1 step 2): B0 has not changed.
B0_BEFORE = {
    "BU-1_r0": (0.614, 0.1200556755065918, 73845.65758067991, 219285.67212148142,
                0.0040000000000000036, 0.20399999999999996, 0.176),
    "IV-1_r0": (0.732, 0.11854934692382806, 83015.99101383783, 639649.6619322028,
                0.016000000000000014, 0.20399999999999996, 0.20799999999999996),
}  # fmt: skip


@pytest.mark.parametrize("rid", sorted(B0_BEFORE))
def test_the_engine_replays_a_strategy_by_v0h_and_the_plan_as_it_stands_by_b0(rid):
    # The single run's simulator is the replay with the solve's precision as its
    # tolerance: V0h for the optimized plan (since MVP1 step 2b; it was the study's V0,
    # whose figures this test asserted before), B0 for the plan as it stands, unchanged.
    from analyst_agent.engines.owl import owl_engines

    r = _record(rid)
    engines = owl_engines(Settings())
    spec, _ = records.split_id(rid)
    document = record_to_plan(records.record(rid), rid, spec=spec).plan
    solution = engines.optimizer.optimize(document, "s1")
    optimized = engines.simulator.simulate(document, solution, MARKET_SETS["loop-v0"])
    base = engines.simulator.simulate(document, None, MARKET_SETS["loop-v0"])
    assert base.metrics == dict(zip(FIGURES, B0_BEFORE[rid], strict=True))
    assert not any(base.empty_account_draws.values())
    rates = _rates("loop-v0", r.horizon)
    assert replay.variant_for(r.plan) is rule.V0H and replay.variant_for(None) is rule.B0
    for result, plan, variant in ((optimized, r.plan, rule.V0H), (base, None, rule.B0)):
        out = replay.simulate(
            r.case, plan, target=r.target, rates=rates, tolerance=r.tolerance, variant=variant
        )
        assert result.metrics == out.figures
        assert result.empty_account_draws == out.empty_account_draws
    # Both records hold an HSA, so V0h's figures are not V0's.
    v0 = replay.simulate(
        r.case, r.plan, target=r.target, rates=rates, tolerance=r.tolerance, variant=rule.V0
    )
    assert optimized.metrics["median_net_to_heirs"] != v0.figures["median_net_to_heirs"]


def _study_failures_on_100_paths() -> list[tuple[str, int]]:
    """Failing paths of 100 (owl-mc-v0) under V0 for the first record of each spec the
    study covered, optimized plan, base scenario, from its committed tables."""
    want = {}
    singles = STUDY / "broad" / "analysis" / "tables" / "A_case_rates.csv"
    with singles.open() as f:
        for row in csv.DictReader(f):
            if row["plan"] == "optimized" and row["scenario"] == "base":
                if row["case"].endswith("_r0"):
                    want[row["case"]] = round(100 * float(row["v0_fail_100"]))
    couples = STUDY / "married" / "analysis" / "tables_full" / "B_m1_cells_v0.csv"
    first: dict[str, tuple[str, int]] = {}
    with couples.open() as f:
        for row in csv.DictReader(f):
            if row["plan"] == "optimized" and row["scenario"] == "base":
                spec = row["case"].split("_")[0]
                if spec not in first or row["case"] < first[spec][0]:
                    first[spec] = (row["case"], int(row["rule_fail"]))
    # SR-2_r0 is a maxSpending plan the married study did not run, so SR-2 starts at r1.
    want.update(dict(first.values()))
    return sorted(want.items())


@pytest.mark.parametrize(("rid", "failing"), _study_failures_on_100_paths())
def test_failures_on_100_paths_are_the_study_tables(rid, failing):
    r = _record(rid)
    out, _ = _main(r, _rates("owl-mc-v0", r.horizon))
    assert int((~out["success"]).sum()) == failing


def test_the_first_100_paths_of_loop_v0_are_owl_mc_v0():
    for rid in ("BU-1_r0", "IV-1_r0"):
        r = _record(rid)
        full, small = _rates("loop-v0", r.horizon), _rates("owl-mc-v0", r.horizon)
        assert np.array_equal(full[:100], small)
        for variant in (rule.V0, rule.B0):
            a, _ = _main(r, full, variant)
            b, _ = _main(r, small, variant)
            for key in ("success", "first_fail", "bequest_real", "min_ratio", "empty_draws"):
                assert np.array_equal(a[key][:100], b[key]), (rid, variant.name, key)


# invariants --------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["V0", "B0", "V0h"])
@pytest.mark.parametrize("rid", ["BU-1_r0", "IV-1_r0", "SR-4_r0"])
def test_a_path_fails_only_with_its_accounts_drawn_down(rid, name):
    variant = rule.VARIANTS[name]
    r = _record(rid)
    out, R = _main(r, _rates("owl-mc-v0", r.horizon), variant, detail=True)
    N = R.P.N
    success, first_fail = out["success"], out["first_fail"]
    assert (~success).any() and success.any()
    # success agrees with the first failing year, and that year with the yearly test
    need_real = r.target * R.P.xi[:N] / R.P.xi[0]
    failing_year = out["spend_real"] < need_real * (1 - rule.PRIMARY.tol)
    first = np.where(failing_year.any(axis=1), failing_year.argmax(axis=1), -1)
    assert np.array_equal(success, first_fail < 0)
    assert np.array_equal(first, first_fail)
    # In a failing year the top-up has drawn every account it may: taxable, pre-tax
    # (with the year's conversion) and Roth to zero, the HSA up to the year's medical costs
    # (V0h: all of it, from the year the holder turns 65).
    b, w, x = out["bal_n"][:, :, :N], out["w_n"], out["x_n"]
    left = b - w
    left[:, 1] -= x
    for j in (0, 1, 2):
        assert left[:, j][failing_year].max(initial=0.0) <= 0.01
    capped = np.nan_to_num(out["hsa_room_n"], nan=np.inf)
    if name == "V0h":
        capped[:, R.P.n65 :] = np.inf
    room = capped - w[:, 3]
    assert np.minimum(left[:, 3], room)[failing_year].max(initial=0.0) <= 0.01
    # After the first failing year only HSA money the medical cap kept back is left.
    after = (first_fail[:, None] >= 0) & (np.arange(N + 1)[None, :] > first_fail[:, None])
    for j in (0, 1, 2):
        assert out["bal_n"][:, j][after].max(initial=0.0) <= 0.01
    # no NaN, no negative money
    for key in ("w_n", "x_n", "d_n", "bal_n", "spend_real", "tax_n", "bequest_real"):
        assert not np.isnan(out[key]).any(), key
        assert out[key].min() >= 0.0, key


# the base plan, B0 ---------------------------------------------------------------------


@pytest.mark.parametrize("rid", ["BU-1_r0", "IV-1_r0"], ids=["single", "couple"])
def test_the_base_plan_draws_in_the_fixed_order_on_the_mean_path(rid):
    r = _record(rid)
    out, R = _main(r, r.case.tau[None], rule.B0, detail=True)
    N = R.P.N
    b, w, x = out["bal_n"][0, :, :N], out["w_n"][0], out["x_n"][0]
    rmd = np.minimum(R.P.rho * b[1], b[1])
    left = b - w
    assert out["success"][0]
    assert not x.any()
    assert (w[1] >= rmd - 0.01).all()
    room = out["hsa_room_n"][0]
    assert (w[3] <= np.nan_to_num(room, nan=0.0) + 0.01).all()
    # pre-tax beyond the RMD only once taxable is empty; Roth once taxable and pre-tax
    # are; the HSA once those three are
    beyond = w[1] > rmd + 0.01
    assert beyond.any() and (left[0][beyond] <= 0.01).all()
    for j in (2, 3):
        drawn = w[j] > 0.01
        assert (left[:j][:, drawn] <= 0.01).all()
    if rid == "BU-1_r0":
        assert (w[2] > 0.01).any()  # the single record reaches Roth


def test_the_base_plan_plans_no_draw_from_an_empty_account():
    r = _record("BU-1_r0")
    out = replay.simulate(r.case, None, target=r.target, rates=_rates("owl-mc-v0", r.horizon))
    assert set(out.empty_account_draws) == {*rule.DRAW_KINDS, "any"}
    assert not any(out.empty_account_draws.values())


def test_the_empty_account_shares_are_the_studys_counters():
    # What the study's share_on_empty_* counters give on the same 1,000 paths (the port
    # matched them path by path), in the order of DRAW_KINDS.
    r = _record("BU-1_r0")
    out, _ = _main(r, _rates("loop-v0", r.horizon))
    shares = out["empty_draws"].mean(axis=0)
    assert shares.tolist() == [0.0, 0.626, 0.363, 0.612, 0.0]
    assert out["empty_draws"].any(axis=1).mean() == 0.626


@pytest.mark.parametrize("name", ["V0", "V0h"])
@pytest.mark.parametrize("rid", ["BU-1_r0", "IV-1_r0", "SR-4_r0", "SR-2_r4"])
def test_the_optimized_plan_funds_at_least_as_many_paths_as_the_base_plan(rid, name):
    r = _record(rid)
    rates = _rates("loop-v0", r.horizon)
    optimized = _main(r, rates, rule.VARIANTS[name])[0]["success"].mean()
    b0 = _main(r, rates, rule.B0)[0]["success"].mean()
    assert optimized >= b0
    if rid == "BU-1_r0":
        assert b0 == 0.614  # the study code with the fixed order, same paths


# the HSA from 65: V0h ------------------------------------------------------------------------

# Records whose HSA holder turns 65 within the plan (plan years 4 and 3).
HSA_RECORDS = {"single": "IV-4_r0", "couple": "IV-5_r0"}


def _v0h(who: str):
    """A record's optimized plan replayed by V0h on loop-v0, with the yearly flows."""
    r = _record(HSA_RECORDS[who])
    rates = _rates("loop-v0", r.horizon)
    out, R = _main(r, rates, rule.V0H, detail=True)
    return r, rates, out, R


@pytest.mark.parametrize("who", sorted(HSA_RECORDS))
def test_v0h_spends_the_hsa_down_by_the_plans_end(who):
    r, rates, out, R = _v0h(who)
    N, n65 = R.P.N, R.P.n65
    assert 0 < n65 < N and R.P.b0[3] > 1000.0
    w3, b3 = out["w_n"][:, 3], out["bal_n"][:, 3]
    # From the year the holder turns 65, each year draws at least the start-of-year
    # balance over the years left, and that floor is above the plan's share somewhere.
    floor = b3[:, n65:N] / (N - np.arange(n65, N))[None, :]
    assert (w3[:, n65:] >= floor).all()
    assert (floor > R.fw[3, n65:][None, :] * b3[:, n65:N] + 1.0).any()
    # So the HSA ends the plan empty on every path, and leaves the heirs nothing.
    assert b3[:, N].max() <= 1.0
    v0, _ = _main(r, rates, rule.V0, detail=True)
    assert v0["bal_n"][:, 3, N].max() > 1000.0  # the study's rule leaves money there


@pytest.mark.parametrize("rid", ["IV-4_r5", "IV-5_r0"], ids=["single", "couple"])
def test_from_65_the_plans_own_hsa_share_stays_within_the_medical_costs(rid):
    # Owl planned its HSA draws within each year's medical costs. On a path where the HSA
    # outgrew Owl's mean path, the plan's share of it would take more. From 65 V0h still
    # caps that share. Only the spend-down floor, and the top-up in a short year, draw
    # above the year's medical costs.
    r = _record(rid)
    out, R = _main(r, _rates("loop-v0", r.horizon), rule.V0H, detail=True)
    N, n65 = R.P.N, R.P.n65
    b3 = out["bal_n"][:, 3, n65:N]
    share = R.fw[3, n65:][None, :] * b3
    room = out["hsa_room_n"][:, n65:]
    floor = b3 / (N - np.arange(n65, N))[None, :]
    # A year that ends with a deposit in taxable had no shortfall, so no top-up: its HSA
    # draw is the capped share or the floor, whichever is more.
    surplus = out["d_n"][:, n65:] > 1.0
    want = np.maximum(np.minimum(share, room), floor)
    drawn = out["w_n"][:, 3, n65:]
    np.testing.assert_allclose(drawn[surplus], want[surplus], rtol=1e-12, atol=1e-6)
    # The cap binds: in such years the uncapped share is above both on some paths.
    assert (share > np.maximum(room, floor) + 1.0)[surplus].any()


@pytest.mark.parametrize(
    "rid", ["IV-4_r0", "IV-5_r0", "BR-7_r3"], ids=["single", "couple", "hsa-dust"]
)
def test_from_65_an_empty_hsa_is_not_counted_against_v0h(rid):
    # V0h spends the HSA down on purpose from the year the holder turns 65, so a planned
    # HSA draw that finds it empty then says nothing about the plan. The other accounts,
    # and the HSA before 65, are counted as in V0. BR-7_r3's plan leaves about $12 in the
    # HSA after year 9 and draws it in the last year; the floor wears that down to $1.
    r = _record(rid)
    rates = _rates("loop-v0", r.horizon)
    P = replay.rule_inputs(r.case, r.plan, r.target).P
    N, n65 = P.N, P.n65
    for variant, hsa_years in ((rule.V0H, n65), (rule.V0, N)):
        out, _ = _main(r, rates, variant, detail=True)
        empty = out["bal_n"][:, :, :N] <= rule.EMPTY
        planned = np.broadcast_to(P.w_plan[None] > rule.EMPTY, empty.shape).copy()
        planned[:, 3, hsa_years:] = False
        want = np.zeros_like(out["empty_draws"])
        want[:, :4] = (empty & planned).any(axis=2)
        want[:, 4] = (empty[:, 1] & (P.x_plan > rule.EMPTY)[None, :]).any(axis=1)
        assert np.array_equal(out["empty_draws"], want), variant.name
    if rid == "BR-7_r3":
        # Counted from 65, the dust would flag about 9% more of the paths.
        out, _ = _main(r, rates, rule.V0H, detail=True)
        empty = out["bal_n"][:, 3, n65:N] <= rule.EMPTY
        late = (empty & (P.w_plan[3, n65:] > rule.EMPTY)[None, :]).any(axis=1)
        assert (late & ~out["empty_draws"][:, 3]).mean() > 0.05


@pytest.mark.parametrize("who", sorted(HSA_RECORDS))
def test_v0h_keeps_the_medical_cap_before_65(who):
    r, rates, out, R = _v0h(who)
    n65 = R.P.n65
    # Before the holder turns 65 V0h is V0, path by path.
    v0, _ = _main(r, rates, rule.V0, detail=True)
    for key in ("w_n", "x_n", "d_n", "tax_n", "spend_real", "hsa_room_n"):
        assert np.array_equal(out[key][..., :n65], v0[key][..., :n65], equal_nan=True), key
    assert np.array_equal(out["bal_n"][..., : n65 + 1], v0["bal_n"][..., : n65 + 1])
    # Every HSA draw is within the year's medical costs, and none of it is taxed.
    room = np.nan_to_num(out["hsa_room_n"][:, :n65], nan=0.0)
    assert (out["w_n"][:, 3, :n65] <= room + 1e-6).all()
    assert not out["hsa_taxed_n"][:, :n65].any()
    # (From 65 the floor and the top-up may go above them; the New York client below.)


def _bracket(income: float, widths, rates) -> float:
    tax, bottom = 0.0, 0.0
    for width, rate in zip(widths, rates, strict=True):
        tax += rate * min(max(income - bottom, 0.0), width)
        bottom += width
    return tax


def _hand_taxes(P, rates, out, p: int, n: int, hsa: float, hsa_exempt: bool = False):
    """Year n's taxes and Medicare premiums on path p, worked by hand from the year's
    flows, with ``hsa`` dollars of the HSA draw as ordinary income, and the year's
    ordinary income and MAGI. ``hsa_exempt`` lets it share the state's retirement-income
    exclusion, which V0h does not."""
    g = out["gamma"][p, n]
    w0, w1 = out["w_n"][p, 0, n], out["w_n"][p, 1, n]
    x, d = out["x_n"][p, n], out["d_n"][p, n]
    tau = rates[p, n]
    yield_ = sum(P.alpha[0, 1 + k, n] * max(0.0, tau[1 + k]) for k in range(3))
    gain_rate = max(0.0, rates[p, n - 1, 0] - P.mu)
    held = out["bal_n"][p, 0, n] - w0 + d
    interest = yield_ * held
    gains = (P.mu * held + gain_rate * w0) * P.alpha[0, 0, n]
    ss = P.zeta[n] * g
    ordinary = w1 + x + interest + P.other_inc[n] + hsa
    # Social Security taxability (IRS Pub. 915)
    provisional = ordinary + gains + ss / 2
    lo, hi = P.ss_lo[n], P.ss_hi[n]
    if provisional < lo:
        taxable_ss = 0.0
    elif provisional < hi:
        taxable_ss = min(ss, provisional - lo) / 2
    else:
        taxable_ss = min(0.85 * ss, min(ss, hi - lo) / 2 + 0.85 * (provisional - hi))
    income = ordinary + taxable_ss
    magi = income + gains
    bonus = P.bonus_count[n] * max(
        0.0, P.senior_bonus - P.senior_phaseout * max(0.0, magi - P.bonus_thr[n])
    )
    deduction = P.sigma_unit[n] * g + bonus
    taxable = max(0.0, income - deduction)
    federal = _bracket(taxable, P.delta_unit[:, n] * g, P.theta[:, n])
    # capital gains on top of ordinary income
    used = taxable + min(income, deduction)
    at_0 = min(gains, max(0.0, P.cg_unit[n, 0] * g + deduction - used))
    at_15 = min(gains, max(P.cg_unit[n, 1] * g + deduction - used, at_0)) - at_0
    capital = 0.15 * at_15 + 0.20 * (gains - at_0 - at_15)
    niit = P.niit_rate * max(0.0, min(magi - P.niit_thr[n], interest + gains))
    # the state (New York: Social Security untaxed, conversions share the exclusion)
    state_income = income + gains - (0.0 if P.st_tax_ss[n] else taxable_ss)
    assert not P.st_fed_sd[n] and P.st_conv[n] == "exemption"
    st_deduction = P.st_sigma_a[n] + P.st_sigma_b[n] * (g - 1)
    cap = P.st_re_a[0, n] + P.st_re_b[0, n] * (g - 1)
    excluded = min(cap, w1 + x + (hsa if hsa_exempt else 0.0))
    st_taxable = max(0.0, state_income - st_deduction - excluded)
    widths = P.st_delta_a[:, n] + P.st_delta_b[:, n] * (g - 1)
    state = _bracket(st_taxable, widths, P.st_theta[:, n])
    state = max(0.0, state - (P.st_credit_a[n] + P.st_credit_b[n] * (g - 1)))
    return federal + capital + niit + state + out["med_n"][p, n], income, magi


def _new_york() -> types.SimpleNamespace:
    """Alex, 58, in New York with a $60,000 HSA. New York taxes income and excludes up to
    $20,000 a year of pre-tax draws and conversions after 59 1/2. The HSA is large next
    to the year's medical costs, so from 65 the spend-down floor often draws above them."""
    return _client(
        "New York with an HSA",
        job_loss_at_58_owl(
            basic_info={"state": "NY"},
            savings_assets={"hsa_savings_balances": [60.0]},
            optimization_parameters={"other_medical_expenses": 3.0},
        ),
    )


def test_the_hsa_above_medical_costs_is_taxed_as_ordinary_income():
    r = _new_york()
    R = replay.rule_inputs(r.case, r.plan, r.target)
    rates = _rates("loop-v0", r.horizon)
    out = rule.replay_v(R, rates, rule.V0H, rule.PRIMARY, detail=True)
    P = R.P
    assert P.has_state and not P.st_tax_ss[0] and P.n65 == 7
    # A year after 65 where the HSA draw is well above the year's medical costs and the
    # pre-tax draw and conversion leave room in New York's exclusion.
    over = np.maximum(0.0, out["w_n"][:, 3] - np.nan_to_num(out["hsa_room_n"], nan=0.0))
    np.testing.assert_allclose(out["hsa_taxed_n"], over, rtol=0, atol=1e-9)
    cap = P.st_re_a[0][None, :] + P.st_re_b[0][None, :] * (out["gamma"][:, : P.N] - 1)
    room = cap - out["w_n"][:, 1] - out["x_n"]
    years = np.arange(P.N)[None, :]
    chosen = np.where((years >= max(1, P.n65)) & (room > 1000.0), over, 0.0)
    p, n = np.unravel_index(np.argmax(chosen), chosen.shape)
    hsa = float(over[p, n])
    assert hsa > 1000.0 and n >= P.n595  # no early-withdrawal penalty that year
    hand, income, _ = _hand_taxes(P, rates, out, p, n, hsa)
    assert out["tax_n"][p, n] == pytest.approx(hand, abs=0.01)
    # The taxable part costs tax, and it takes none of New York's exclusion.
    assert hand - _hand_taxes(P, rates, out, p, n, 0.0)[0] > 0.1 * hsa
    assert hand - _hand_taxes(P, rates, out, p, n, hsa, hsa_exempt=True)[0] > 0.03 * min(
        hsa, room[p, n]
    )
    # It is in the year's ordinary income (O_n, MAGI less capital gains) ...
    assert out["O_n"][p, n] == pytest.approx(income, abs=0.01)
    # ... so in MAGI, which sets the Medicare premiums two years on (IRMAA). Find a year
    # whose taxable part moves the premiums two years later, and check them by hand.
    taxed = out["hsa_taxed_n"]
    for q, m in np.argwhere(taxed[:, : P.N - 2] > 1000.0):
        gamma = out["gamma"][q : q + 1]
        g = gamma[:, m + 2]
        magi = _hand_taxes(P, rates, out, q, m, taxed[q, m])[2]
        less = _hand_taxes(P, rates, out, q, m, 0.0)[2]
        premiums = params.medicare(P, m + 2, g, gamma, np.array([magi]))[0]
        if premiums != params.medicare(P, m + 2, g, gamma, np.array([less]))[0]:
            break
    else:
        pytest.fail("no year where the HSA's taxable part moves the premiums")
    assert out["med_n"][q, m + 2] == pytest.approx(premiums, abs=0.01)


def test_california_and_new_jersey_leave_the_hsas_taxable_part_out_of_state_income():
    # California and New Jersey do not recognize HSAs. They tax what goes in and what it
    # earns as it earns it, so a withdrawal is not state income there. Alex lives in New
    # York and moves to California at 72 (plan year 14): $10,000 of HSA money taxed as
    # ordinary income adds New York tax before the move and no California tax after it.
    moved = 14
    r = _client(
        "New York then California with an HSA",
        job_loss_at_58_owl(
            basic_info={"state": "NY", "moves": [{"year": DAY.year + moved, "state": "CA"}]},
            savings_assets={"hsa_savings_balances": [60.0]},
            optimization_parameters={"other_medical_expenses": 3.0},
        ),
    )
    R = replay.rule_inputs(r.case, r.plan, r.target)
    P, N = R.P, R.P.N
    assert P.st_hsa_income.tolist() == [True] * moved + [False] * (N - moved)
    rates = _rates("loop-v0", r.horizon)
    out = rule.replay_v(R, rates, rule.V0H, rule.PRIMARY, detail=True)
    tau = rates[:, :N]
    fak = np.einsum("kn,pnk->pn", P.alpha[0, 1:], np.maximum(0.0, tau[:, :, 1:]))
    for n, state_taxed in ((moved - 1, True), (moved, False), (N - 1, False)):
        gain_rate = np.maximum(0.0, tau[:, n - 1, 0] - P.mu)
        w, x, d = out["w_n"][:, :, n], out["x_n"][:, n], out["d_n"][:, n]
        args = (P, n, out["gamma"][:, n], out["gamma"], fak[:, n], gain_rate)
        args += (out["bal_n"][:, 0, n], w[:, 0], w[:, 1], x, d, np.zeros(len(rates)))
        _, _, without = params.year_taxes(*args)
        _, _, taxed = params.year_taxes(*args, hsa=np.full(len(rates), 10_000.0))
        extra = taxed[4] - without[4]  # the state's part
        assert (extra > 0.0).all() if state_taxed else (np.abs(extra) < 1e-6).all(), n
        assert (taxed[0] - without[0]).max() > 1000.0  # the IRS taxes it in both states


def test_the_holder_turns_65_in_the_year_of_the_birthday():
    # Owl's convention for 59 1/2 (plan.py n595): the year the age is reached counts whole.
    # A birthday in December or January makes no difference at 65, unlike at 59 1/2.
    for born, n65 in (("1961-12-20", 0), ("1962-01-15", 1), ("1962-12-31", 1), ("1970-03-15", 9)):
        plan = _build(job_loss_at_58_owl(basic_info={"date_of_birth": [born]}))
        case = replay.case_inputs(plan)
        assert case.n65_i.tolist() == [n65], born
    early, late = (
        replay.case_inputs(_build(job_loss_at_58_owl(basic_info={"date_of_birth": [born]})))
        for born in ("1968-01-15", "1968-12-15")
    )
    assert early.n65_i.tolist() == late.n65_i.tolist() == [7]
    assert late.n595_i[0] == early.n595_i[0] + 1


def test_a_holder_who_never_reaches_65_keeps_the_cap_and_no_floor():
    # Alex, 58, with a $60,000 HSA and $3,000 a year of other medical costs, in a plan that
    # ends at 63: V0h is V0 on every path, the HSA capped at the year's medical costs.
    r = _client(
        "short life with an HSA",
        job_loss_at_58_owl(
            basic_info={"life_expectancy": [63]},
            savings_assets={"hsa_savings_balances": [60.0]},
            optimization_parameters={"other_medical_expenses": 3.0},
        ),
    )
    R = replay.rule_inputs(r.case, r.plan, r.target)
    assert R.P.n65 >= R.P.N
    rates = _rates("loop-v0", r.horizon)
    v0h = rule.replay_v(R, rates, rule.V0H, rule.PRIMARY, detail=True)
    v0 = rule.replay_v(R, rates, rule.V0, rule.PRIMARY, detail=True)
    for key, value in v0.items():
        if isinstance(value, np.ndarray):
            assert np.array_equal(v0h[key], value, equal_nan=True), key
    w3, room = v0h["w_n"][:, 3], v0h["hsa_room_n"]
    assert (w3 <= room + 1e-6).all() and (w3 == room).any()  # the cap binds
    assert (v0h["bal_n"][:, 3, R.P.N] > 1000.0).all()  # no floor: money is left
    assert not v0h["hsa_taxed_n"].any()


def test_the_income_cap_leaves_the_hsas_taxable_part_out():
    # V0h's income cap reads ordinary income as if the HSA draw were tax-free, as in Owl's
    # plan, so it never cuts a conversion or a pre-tax draw to make room for HSA money.
    # Counting it (the switch on) cuts the pre-tax outflow in the first year it matters.
    assert rule.V0H.hsa_in_income_cap is False
    r = _new_york()
    R = replay.rule_inputs(r.case, r.plan, r.target)
    rates = _rates("loop-v0", r.horizon)
    out = rule.replay_v(R, rates, rule.V0H, rule.PRIMARY, detail=True)
    on = dataclasses.replace(rule.V0H, hsa_in_income_cap=True)
    counted = rule.replay_v(R, rates, on, rule.PRIMARY, detail=True)
    flows = (out["w_n"] != counted["w_n"]).any(axis=1) | (out["x_n"] != counted["x_n"])
    paths = np.flatnonzero(flows.any(axis=1))
    assert len(paths) > 10
    first = flows[paths].argmax(axis=1)
    assert (first >= R.P.n65).all()
    # Up to that year the two are the same path; in it the HSA is taxed and V0h keeps at
    # least as much pre-tax outflow (conversion and draw) as the switch on does, more by
    # over $1 on most paths. (On the rest, a short year's top-up draws back what the cap
    # cut, to within a cent.)
    for key in ("bal_n", "w_n", "x_n"):
        a, b = out[key][paths], counted[key][paths]
        early = np.arange(a.shape[-1])[None, :] < first[:, None]
        if a.ndim == 3:
            early = early[:, None, :]
        assert np.array_equal(np.where(early, a, 0.0), np.where(early, b, 0.0)), key
    start = out["bal_n"][paths, :, first]
    assert np.array_equal(start, counted["bal_n"][paths, :, first])
    assert (out["hsa_taxed_n"][paths, first] > 0.0).all()
    pretax = out["x_n"] + out["w_n"][:, 1]
    cut = pretax[paths, first] - (counted["x_n"] + counted["w_n"][:, 1])[paths, first]
    assert (cut > -0.01).all() and (cut > 1.0).mean() > 0.9


# the solve's precision -------------------------------------------------------------------


def test_a_shortfall_within_the_solves_precision_is_funded():
    # SR-2_r4's optimized plan spends 0.07% less than the need, inside the solve's gap.
    r = _record("SR-2_r4")
    tolerance = r.tolerance
    mean = r.plan.tau_exp[None]
    strict = replay.simulate(r.case, r.plan, target=r.target, rates=mean)
    assert not strict.success[0]
    loose = replay.simulate(r.case, r.plan, target=r.target, rates=mean, tolerance=tolerance)
    assert loose.success[0] and loose.rescued[0]
    assert loose.shortfall[0] == 0.0
    # A rescued path's heirs are the rescue replay's estate, at the target less the tolerance,
    # by the rule the engine replays a strategy with (V0h).
    R = replay.rule_inputs(r.case, r.plan, r.target)
    again = rule.replay_v(R, mean, rule.V0H, rule.PRIMARY, need_real=r.target * (1 - tolerance))
    assert again["success"][0]
    assert loose.heirs[0] > 0.0 and loose.heirs[0] == again["bequest_real"][0]
    # On loop-v0, two more paths of 1,000 (the study's replay at target x (1 - gap)).
    out = replay.simulate(
        r.case, r.plan, target=r.target, rates=_rates("loop-v0", r.horizon), tolerance=tolerance
    )
    assert out.figures["probability_of_success"] == pytest.approx(0.409, abs=1e-9)
    assert int(out.rescued.sum()) == 2
    assert np.array_equal(out.first_fail >= 0, ~out.success | out.rescued)


@pytest.mark.parametrize("rid", ["BU-1_r0", "IV-1_r0"])
def test_the_tolerance_changes_no_path_of_a_funded_records_main_replay(rid):
    # No path of these plans misses its need by less than the solve's precision, so the
    # main replay's figures stand. A stressed path can: the tolerance rescues it there
    # too, so a stress risk can only fall (BU-1_r0's inflation risk on these 100 paths).
    r = _record(rid)
    rates = _rates("owl-mc-v0", r.horizon)
    strict = replay.simulate(r.case, r.plan, target=r.target, rates=rates)
    loose = replay.simulate(r.case, r.plan, target=r.target, rates=rates, tolerance=r.tolerance)
    assert not loose.rescued.any()
    for key in FIGURES[:4]:
        assert loose.figures[key] == strict.figures[key], key
    for key in ("success", "spending", "shortfall", "heirs"):
        assert np.array_equal(getattr(loose, key), getattr(strict, key)), key
    risks = {"healthcare": "healthcare_risk", "early": "early_retirement_risk"}
    for kind, funded in strict.stress_success.items():
        assert (loose.stress_success[kind] >= funded).all()
        risk = risks.get(kind, f"{kind}_risk")
        assert loose.figures[risk] <= strict.figures[risk]


def test_sustainable_spending_never_reads_the_top_of_its_search():
    # Every path funds this plan, and at half the target the study's search (up to twice
    # the target) tops out; the figure must still be the plan's own.
    r = _record("IV-4_r0")
    rates = _rates("owl-mc-v0", r.horizon)
    at_target = replay.simulate(r.case, r.plan, target=r.target, rates=rates)
    at_half = replay.simulate(r.case, r.plan, target=r.target / 2, rates=rates)
    assert at_half.figures["probability_of_success"] == 1.0
    p10 = at_target.figures["sustainable_spending"]
    assert p10 > r.target
    assert at_half.figures["sustainable_spending"] == pytest.approx(p10, rel=1e-6)


def test_sustainable_spending_keeps_searching_far_above_the_target():
    # At 2% of BU-4_r0's need, every path funds more than 32 times the target. The search
    # keeps doubling until the 10th percentile reads paths below its top, so the figure
    # is the one a single wide search over every path finds.
    r = _record("BU-4_r0")
    rates = _rates("owl-mc-v0", r.horizon)
    target = 0.02 * r.target
    R = replay.rule_inputs(r.case, r.plan, target)
    main = rule.replay_v(R, rates, rule.V0, rule.PRIMARY)
    spending = rule.spending_v(R, rates, rule.V0, rule.PRIMARY, main["success"])
    wide = dataclasses.replace(rule.PRIMARY, bisect=40)
    lo, _ = rule._bisect(
        R, rates, rule.V0, wide, np.zeros(len(rates)), np.full(len(rates), 200 * target)
    )
    p10 = float(np.quantile(spending, 0.10))
    assert p10 > 32 * target
    assert p10 == pytest.approx(float(np.quantile(lo, 0.10)), rel=1e-5)


def test_the_replay_from_owl_plans_is_the_replay_from_their_parts():
    r = _record("IV-1_r0")
    rates = _rates("owl-mc-v0", r.horizon)
    for solved, plan in ((r.solved, r.plan), (None, None)):
        whole = replay.replay(r.built, solved, target=r.target, rates=rates, horizon=r.horizon)
        parts = replay.simulate(r.case, plan, target=r.target, rates=rates)
        assert whole.figures == parts.figures
        assert whole.empty_account_draws == parts.empty_account_draws


def test_a_plan_needs_its_own_rule():
    r = _record("BU-1_r0")
    rates = _rates("owl-mc-v0", r.horizon)
    with pytest.raises(ValueError, match="pass the plan"):
        replay.simulate(r.case, None, target=r.target, rates=rates, variant=rule.V0)
    with pytest.raises(ValueError, match="plan=None"):
        replay.simulate(r.case, r.plan, target=r.target, rates=rates, variant=rule.B0)
    with pytest.raises(ValueError, match="rates must be"):
        replay.simulate(r.case, r.plan, target=r.target, rates=rates[:, :5])


def test_the_replay_reads_the_year_from_the_plan_not_the_clock():
    # Owl's tax tables count from the day Owl reads as today; read under another planning
    # date they would be shifted against the plan's years, so the case is refused.
    plan = OwlCase.from_document(job_loss_at_58_owl()).build(
        market.owl_library().resolve(BASE).assumptions
    )
    case = replay.case_inputs(plan)
    assert case.year0 == DAY.year
    with clock.pinned(date(DAY.year + 1, 6, 1)), pytest.raises(ValueError, match="planning date"):
        replay.case_inputs(plan)
    again = replay.case_inputs(plan)
    for field in dataclasses.fields(case):
        a, b = getattr(case, field.name), getattr(again, field.name)
        assert np.array_equal(np.asarray(a), np.asarray(b)), field.name


# what Owl settles only when it solves ------------------------------------------------------

_CLIENTS: dict[str, types.SimpleNamespace] = {}


def _client(name: str, document) -> types.SimpleNamespace:
    """A client's recommended plan, as the Owl engine solves it, and its parts under the
    base scenario. Cached by name."""
    if name not in _CLIENTS:
        core = OwlCore(OwlCase.from_document(document), "replay-test")
        optimum = core.optimum()
        horizon = core.horizon()
        built = core.build(market.owl_library().resolve(BASE))
        _CLIENTS[name] = types.SimpleNamespace(
            target=core.target(),
            horizon=horizon,
            built=built,
            solved=optimum.plan,
            case=replay.case_inputs(built, horizon=horizon),
            plan=replay.plan_inputs(optimum.plan),
        )
    return _CLIENTS[name]


def _mean_path(r) -> tuple[float, np.ndarray]:
    """V0 on the plan's own mean path: its estate over Owl's bequest, less 1, and its
    start-of-year household balances (N + 1,)."""
    R = replay.rule_inputs(r.case, r.plan, r.target)
    out = rule.replay_v(R, r.plan.tau_exp[None], rule.V0, rule.PRIMARY, detail=True)
    assert out["success"][0]
    gap = float(out["bequest_real"][0]) / float(r.solved.bequest) - 1
    return gap, out["bal_n"][0].sum(axis=0)


@pytest.mark.parametrize("start", ["07-01", "12-01"])
def test_balances_dated_after_1_january_start_from_owls_1_january_balances(start):
    # Owl takes the part of the year already gone back out of the balances entered
    # (plan.py _add_initial_balances); the replay starts from the same balances.
    r = _client(f"demo {start}", job_loss_at_58_owl(basic_info={"start_date": start}))
    assert float(r.built.yearFracLeft) < 1
    jan1 = r.solved.b_ijn[:, :, 0].sum(axis=0)
    np.testing.assert_allclose(r.case.b0, jan1, rtol=1e-6, atol=0.01)
    np.testing.assert_allclose(r.case.beta_i, r.solved.b_ijn[:, :, 0], rtol=1e-6, atol=0.01)
    assert r.case.b0.sum() < np.asarray(r.built.beta_ij, float).sum()
    # On the plan's mean path V0 then follows Owl's balances as it does with a 1 January
    # start: year by year for ten years, and to Owl's bequest within 0.2% (0.12% at 07-01,
    # 0.05% at 12-01 and on 1 January). From the balances entered it left 13% and 26% more.
    for client in (_client("demo", job_loss_at_58_owl()), r):
        gap, balances = _mean_path(client)
        owl = client.solved.b_ijn.sum(axis=(0, 1))
        np.testing.assert_allclose(balances[:10], owl[:10], rtol=1e-4)
        assert abs(gap) <= 2e-3


@pytest.mark.parametrize("start", ["01-01", "12-01"])
def test_every_path_holds_the_balances_entered_on_the_start_date(start):
    # Owl's own Monte Carlo solves each path again, so it takes the months already gone
    # back out at that path's own first-year return. The replay does the same: on every
    # path the 1 January balances, grown to the start date at the path's return, are the
    # balances entered, and only the rest of the year is at risk. On the mean path they
    # are the plan's own; with a 1 January start they are the case's on every path.
    r = _client(
        "demo" if start == "01-01" else f"demo {start}",
        job_loss_at_58_owl(basic_info={"start_date": start}),
    )
    P = replay.rule_inputs(r.case, r.plan, r.target).P
    tau0 = np.random.default_rng(7).normal(0.05, 0.15, (200, 4))
    b, roth0 = rule.start_balances(P, tau0)
    entered = np.asarray(r.built.beta_ij, float)[0]
    grown = 1 + r.case.spent * np.einsum("jk,pk->pj", P.alpha0_i[0], tau0)
    np.testing.assert_allclose(b * grown, np.tile(entered, (200, 1)), rtol=1e-12)
    np.testing.assert_allclose(roth0, b[:, 2], rtol=0)
    mean_b, mean_roth = rule.start_balances(P, r.plan.tau_exp[None, 0])
    np.testing.assert_allclose(mean_b[0], r.case.b0, rtol=1e-12)
    assert mean_roth[0] == pytest.approx(P.roth0, rel=1e-12)
    if start == "01-01":
        assert r.case.spent == 0
        assert np.array_equal(b, np.tile(r.case.b0, (200, 1)))
    else:
        # The paths differ: a path that did well before the start date started lower.
        assert np.ptp(b.sum(axis=1)) > 1000.0


def _lead_in_wages():
    """A client of 64 who claimed Social Security at 62 and earned wages in the five
    years before the plan: the SSA earnings test withholds part of the benefit, and
    credits it back from full retirement age."""
    year = DAY.year
    document = job_loss_at_58_owl(
        basic_info={"date_of_birth": [f"{year - 64}-01-15"]},
        fixed_income={"social_security_pia_amounts": [2600], "social_security_ages": [62.0]},
    )
    wages = {"Alex": {"years": list(range(year - 5, year)), "anticipated wages": [90_000] * 5}}
    return document.model_copy(update={"body": {**document.body, "timeseries": wages}})


@pytest.mark.parametrize("scenario", [BASE, "social_security_cut", "higher_inflation"])
def test_social_security_is_what_owls_solve_uses(scenario):
    # Owl applies the earnings test to lead-in wages only when it solves. The replay reads
    # the streams that solve uses, under a benefit cut and under higher inflation, and
    # leaves the build as it was. Higher inflation leaves the streams as they are: the
    # gate allows wages only before the plan, so the test's exempt amounts in the plan's
    # years never meet earnings.
    core = OwlCore(OwlCase.from_document(_lead_in_wages()), "replay-test")
    resolved = market.owl_library().resolve(scenario)
    built = core.build(resolved)
    as_built = np.asarray(built.zeta_in, float).copy()
    case = replay.case_inputs(built)
    solved = core.solve(core.build(resolved)).plan
    assert np.array_equal(case.zeta, solved.zeta_in[0, : case.N])
    assert np.abs(case.zeta - as_built[0, : case.N]).max() > 1000.0
    assert np.array_equal(built.zeta_in, as_built)
    if scenario == "higher_inflation":
        base = replay.case_inputs(core.build(market.owl_library().resolve(BASE)))
        assert np.array_equal(case.zeta, base.zeta)
    # Without lead-in wages the streams are the build's own.
    demo = _client("demo", job_loss_at_58_owl())
    assert np.array_equal(demo.case.zeta, demo.solved.zeta_in[0, : demo.case.N])
    assert np.array_equal(demo.case.zeta, demo.built.zeta_in[0, : demo.case.N])


# Roth before 59 1/2 ------------------------------------------------------------------------


def _young(age: int, taxable: float, pretax: float, roth: float, need: float):
    """A single client under 59 1/2 (balances and the need in thousands)."""
    return job_loss_at_58_owl(
        basic_info={"date_of_birth": [f"{DAY.year - age}-01-15"]},
        savings_assets={
            "taxable_savings_balances": [taxable],
            "tax_deferred_savings_balances": [pretax],
            "tax_free_savings_balances": [roth],
        },
        solver_options={"netSpending": need, "maxRothConversion": 100.0},
    )


# Clients under 59 1/2. Without the limit, V0 drew Roth earnings or unmatured conversions
# before 59 1/2 on 28% (age 52) and 47% (age 54) of loop-v0's paths. Age 52 cannot fund
# its need, so its plan is the most it can spend. The demo client is 59 1/2 in year 1.
YOUNG = {
    "age-52": lambda: _young(52, 150.0, 500.0, 120.0, 55.0),
    "age-54": lambda: _young(54, 60.0, 900.0, 200.0, 45.0),
    "demo": job_loss_at_58_owl,
}


@pytest.mark.parametrize("variant", [rule.V0, rule.B0], ids=["V0", "B0"])
@pytest.mark.parametrize("client", sorted(YOUNG))
def test_roth_draws_before_59_and_a_half_stay_within_owls_limit(client, variant):
    # Owl (plan.py _add_roth_early_withdrawal_limits): in each year n before 59 1/2, Roth
    # draws up to n are at most the Roth balance on 1 January plus conversions of year
    # n - 5 or earlier. On every path, for both rules.
    r = _client(client, YOUNG[client]())
    plan = r.plan if variant is rule.V0 else None
    R = replay.rule_inputs(r.case, plan, r.target)
    out = rule.replay_v(R, _rates("loop-v0", r.horizon), variant, rule.PRIMARY, detail=True)
    n595 = int(r.solved.n595[0])
    assert R.P.n595 == n595 >= 1
    drawn = np.cumsum(out["w_n"][:, 2, :n595], axis=1)
    x = out["x_n"]
    matured = np.stack([R.P.xnet * x[:, : max(0, n - 4)].sum(axis=1) for n in range(n595)], 1)
    room = r.solved.b_ijn[0, 2, 0] + matured - drawn
    assert room.min() >= -0.01
    if variant is rule.V0 and client != "demo":
        # the limit binds: some paths stop at it with Roth money left in the account
        left = out["bal_n"][:, 2, 1 : n595 + 1]
        assert ((room <= 0.01) & (left > 1000.0)).any()


def test_a_young_holders_plan_still_leaves_owls_bequest_on_its_mean_path():
    # The limit is one of the rows Owl solved under, so on the plan's own mean path the
    # replay's estate is still Owl's bequest (0.06% apart, as without the limit).
    r = _client("age-54", YOUNG["age-54"]())
    assert int(r.solved.n595[0]) == 5
    assert abs(_mean_path(r)[0]) <= 1e-3


# the coverage gate ----------------------------------------------------------------------


def _note(feature: str) -> str:
    return (
        f"The fast simulator does not yet cover {feature}, so this plan needs an advisor's review."
    )


def _build(document, scenario=BASE):
    return OwlCase.from_document(document).build(market.owl_library().resolve(scenario).assumptions)


def _options(**values):
    return job_loss_at_58_owl(
        solver_options={"netSpending": 52.0, "maxRothConversion": 100.0, **values}
    )


def _max_spending(**options):
    """The demo client solved for the most it can spend, with these solver options."""
    return job_loss_at_58_owl(
        optimization_parameters={"objective": "maxSpending"},
        solver_options={"maxRothConversion": 100.0, **options},
    )


def _series(years, **columns):
    document = job_loss_at_58_owl()
    year = DAY.year
    body = {"years": [year + y for y in years], **columns}
    return document.model_copy(update={"body": {**document.body, "timeseries": {"Alex": body}}})


def _two(**sections):
    """A couple with all the savings on the first spouse, as the MVP1 records place it."""
    year = DAY.year
    case = {
        "basic_info": {
            "names": ["Alex", "Sam"],
            "sexes": ["F", "M"],
            "date_of_birth": [f"{year - 66}-03-15", f"{year - 66}-08-01"],
            "life_expectancy": [92, 92],
            "state": "MN",
        },
        "savings_assets": {
            "taxable_savings_balances": [150.0, 0.0],
            "tax_deferred_savings_balances": [900.0, 0.0],
            "tax_free_savings_balances": [130.0, 0.0],
            "spousal_surplus_deposit_fraction": 0.0,
        },
        "fixed_income": {
            "social_security_pia_amounts": [2600, 2200],
            "social_security_ages": [67.0, 67.0],
        },
        "asset_allocation": {
            "interpolation_method": "linear",
            "type": "individual",
            "generic": [[[60, 40, 0, 0], [40, 60, 0, 0]], [[60, 40, 0, 0], [40, 60, 0, 0]]],
        },
        "solver_options": {"netSpending": 90.0, "maxRothConversion": 100.0},
    }
    for section, values in sections.items():
        case[section] = {**case[section], **values}
    return job_loss_at_58_owl(**case)


def _split_unset(document):
    """A couple's case that leaves the surplus split (spousal_surplus_deposit_fraction)
    unset."""
    body = copy.deepcopy(document.body)
    del body["case"]["savings_assets"]["spousal_surplus_deposit_fraction"]
    return document.model_copy(update={"body": body})


def _on_spouse(holder: int) -> dict:
    """The demo couple's savings, all on one spouse."""
    balances = {
        "taxable_savings_balances": 150.0,
        "tax_deferred_savings_balances": 900.0,
        "tax_free_savings_balances": 130.0,
    }
    return {key: [value, 0.0][:: 1 if holder == 0 else -1] for key, value in balances.items()}


@pytest.mark.parametrize("holder", [0, 1], ids=["first-spouse", "second-spouse"])
def test_a_couple_left_at_owls_surplus_split_deposits_it_with_the_spouse_who_holds_the_money(
    holder,
):
    # Since MVP1 step 2b the adapter sets the split to the spouse who holds the savings,
    # so Owl's own default (half to each) no longer hands the plan off.
    case = OwlCase.from_document(_split_unset(_two(savings_assets=_on_spouse(holder))))
    assert case.case["savings_assets"]["spousal_surplus_deposit_fraction"] == holder
    built = case.build(market.owl_library().resolve(BASE).assumptions)
    assert float(built.eta) == holder
    assert replay.case_inputs(built).b0.sum() > 1e6
    # Both plans simulate, the strategy with the money on the same spouse.
    core = OwlCore(case, "replay-test")
    scenario = market.replay_library().resolve(BASE)
    bank = market.bank_for(MARKET_SETS["owl-mc-v0"], core.horizon())
    recommended = core.strategy(core.optimum(), "Recommended", "recommended", BASE)
    assert core.plan_inputs(recommended).holder.tolist() == [holder] * core.horizon()
    for strategy in (core.as_it_stands(), recommended):
        outcome = core.simulate(strategy, scenario, bank, REPLAY_CARRY)
        assert 0.0 < outcome.figures["probability_of_success"] <= 1.0


@pytest.mark.parametrize("balance", [150.0, {"Alex": 150.0}], ids=["number", "table"])
def test_a_couple_whose_balances_owl_cannot_read_is_refused_as_unusable(balance):
    # The split default reads the balances only when they are a list, one per spouse.
    # Anything else is left to Owl, which refuses it: the harness and the CLI hand the
    # plan off on CannotRepresent, where any other error would end the run.
    document = _split_unset(_two(savings_assets={"taxable_savings_balances": balance}))
    with pytest.raises(CannotRepresent, match="Owl could not build it"):
        _build(document)


@pytest.mark.parametrize(
    ("document", "feature"),
    [
        (
            job_loss_at_58_owl(
                fixed_income={"pension_monthly_amounts": [1000], "pension_ages": [65.0]}
            ),
            "pension income",
        ),
        (
            job_loss_at_58_owl(
                fixed_income={
                    "spia_individuals": [0],
                    "spia_buy_years": [DAY.year + 2],
                    "spia_premiums": [100.0],
                    "spia_monthly_incomes": [500.0],
                }
            ),
            "annuity income",
        ),
        (_series([0, 1], **{"net inv": [5000, 5000]}), "net investment income entered by year"),
        (_series([13], QCD=[5000]), "qualified charitable distributions"),
        (
            _series([0, 1], **{"big-ticket items": [-20000, 0]}),
            "big-ticket items (one-off spending or receipts)",
        ),
        (_series([0, 1], **{"other inc": [-5000, -5000]}), "negative other income"),
        (
            job_loss_at_58_owl(savings_assets={"taxable_cost_basis": [100.0]}),
            "a cost basis for the taxable account",
        ),
        (
            job_loss_at_58_owl(aca_settings={"slcsp_annual": 12.0, "aca_start_year": DAY.year}),
            "ACA health insurance premiums",
        ),
        (_options(medicarePartDBasePremium=35), "a Medicare Part D base premium"),
        (
            _options(previousMAGIs=[90, 95]),
            "Medicare surcharges set by income from before the plan (previousMAGIs)",
        ),
        (_options(withMedicare="none"), "the Owl setting withMedicare='none'"),
        # Owl reads False as "none" (old case files)
        (_options(withMedicare=False), "the Owl setting withMedicare='none'"),
        (_options(withSSTaxability=0.85), "the Owl setting withSSTaxability=0.85"),
        (_options(minTaxableBalance=[20]), "a minimum balance kept in the taxable account"),
        (
            _options(noLateSurplus=True),
            "a rule against surplus in the plan's last years (noLateSurplus)",
        ),
        (_options(oppCostX=5), "an opportunity cost on Roth conversions (oppCostX)"),
        (
            _max_spending(bequest=800.0),
            "a bequest the plan must leave while spending the most it can",
        ),
        (
            _two(savings_assets={"taxable_savings_balances": [150.0, 80.0]}),
            "a couple with savings held by both spouses",
        ),
        (
            _two(basic_info={"life_expectancy": [92, 88]}),
            "a couple where one spouse dies before the plan ends",
        ),
        (
            _two(savings_assets={"spousal_surplus_deposit_fraction": "optimize"}),
            "a couple's surplus split between the spouses by the optimizer",
        ),
        (
            _two(savings_assets={"spousal_surplus_deposit_fraction": 0.5}),
            "a couple's surplus deposited partly or wholly with the spouse who holds no savings",
        ),
        # An explicit split is kept: here all of each surplus to the spouse with nothing.
        (
            _two(savings_assets={**_on_spouse(1), "spousal_surplus_deposit_fraction": 0.0}),
            "a couple's surplus deposited partly or wholly with the spouse who holds no savings",
        ),
        # The adapter sets no split for savings on both spouses; the gate refuses them.
        (
            _split_unset(_two(savings_assets={"taxable_savings_balances": [150.0, 80.0]})),
            "a couple with savings held by both spouses",
        ),
        (
            _two(savings_assets={"beneficiary_fractions": [1, 0.5, 1, 1]}),
            "a spouse inheriting less than all of an account (beneficiary fractions)",
        ),
    ],
    ids=[
        "pension",
        "annuity",
        "net-investment-income",
        "qcd",
        "big-ticket",
        "negative-other-income",
        "cost-basis",
        "aca",
        "part-d-base-premium",
        "previous-magis",
        "medicare-none",
        "medicare-false",
        "numeric-ss-taxability",
        "min-taxable-balance",
        "no-late-surplus",
        "opp-cost",
        "max-spending-bequest-floor",
        "couple-both-hold",
        "couple-death",
        "couple-eta-optimized",
        "couple-eta-half",
        "couple-eta-explicit-on-the-other-spouse",
        "couple-both-hold-split-unset",
        "couple-beneficiary-fraction",
    ],
)
def test_a_case_the_replay_does_not_cover_is_handed_off(document, feature):
    plan = _build(document)
    with pytest.raises(OutOfScope) as refused:
        replay.case_inputs(plan)
    assert str(refused.value) == _note(feature)
    assert refused.value.reason_code == "out_of_scope"


@pytest.mark.parametrize(
    "document",
    [
        job_loss_at_58_owl(),
        _two(),
        _series([0, 1], **{"other inc": [5000, 5000]}),
        _options(withACA="none", minTaxableBalance=[0], includeMedicarePartD=False),
        _max_spending(),
        _max_spending(bequest=0),
        # Owl ignores a bequest floor when it maximizes the bequest.
        _options(bequest=800.0),
    ],
    ids=[
        "demo",
        "couple-on-one-spouse",
        "positive-other-income",
        "owl-defaults",
        "max-spending",
        "max-spending-floor-0",
        "max-bequest-with-a-floor",
    ],
)
def test_a_case_the_replay_covers_is_read(document):
    case = replay.case_inputs(_build(document))
    assert case.N > 0 and case.b0.sum() > 0


@pytest.mark.parametrize(
    ("attribute", "index", "feature"),
    [
        ("omega_in", (0, 0), "wages in the plan's years"),
        ("kappa_ijn", (0, 1, 0), "contributions to an account in the plan's years"),
        ("piBar_in", (0, 10), "pension income"),
        ("spiaBar_in", (0, 10), "annuity income"),
        ("spia_premiums_in", (0, 2), "buying an annuity"),
        ("debt_payments_n", (3,), "debt payments"),
        ("fixed_assets_capital_gains_n", (5,), "the sale of a fixed asset"),
        ("payroll_n", (0,), "payroll taxes"),
        (
            "prevMAGI",
            (1,),
            "Medicare surcharges set by income from before the plan (previousMAGIs)",
        ),
    ],
)
def test_what_the_adapter_cannot_send_is_still_refused(attribute, index, feature):
    # Wages and contributions are refused by the adapter, and the rest arrive only in a
    # solved plan or not from the adapter at all; the replay refuses them on its own.
    plan = _build(job_loss_at_58_owl())
    getattr(plan, attribute)[index] = 1000.0
    with pytest.raises(OutOfScope) as refused:
        replay.case_inputs(plan)
    assert str(refused.value) == _note(feature)


def test_contributions_before_the_plan_are_history():
    plan = _build(job_loss_at_58_owl())
    plan.kappa_ijn[0, 2, -1] = 6000.0  # a Roth contribution the year before the plan
    replay.case_inputs(plan)


def test_a_household_of_three_is_refused():
    plan = _build(job_loss_at_58_owl())
    plan.N_i = 3
    with pytest.raises(OutOfScope, match="more than two people"):
        replay.case_inputs(plan)


def test_a_bequest_floor_on_a_max_spending_plan_is_refused_before_any_solve(monkeypatch):
    # The target is solved with the floor, but the replay judges spending only: the plan
    # is handed off by the case gate, before Owl solves anything.
    core = OwlCore(OwlCase.from_document(_max_spending(bequest=800.0)), "replay-test")

    def solve(*args, **kwargs):
        raise AssertionError("Owl solved before the coverage checks")

    monkeypatch.setattr(OwlCore, "solve", solve)
    scenario = market.replay_library().resolve(BASE)
    bank = market.bank_for(MARKET_SETS["owl-mc-v0"], core.horizon())
    with pytest.raises(OutOfScope) as refused:
        core.simulate(core.as_it_stands(), scenario, bank, REPLAY_CARRY)
    assert str(refused.value) == _note(
        "a bequest the plan must leave while spending the most it can"
    )


def test_a_state_pension_exemption_is_refused(monkeypatch):
    # No state in this Owl version exempts pensions, so one is made up.
    from owlplanner import tax_state

    real = tax_state.st_schedule

    def with_exemption(*args, **kwargs):
        schedule = dict(real(*args, **kwargs))
        schedule["pe_cap_in"] = np.full_like(np.asarray(schedule["re_cap_in"], float), 10_000.0)
        return schedule

    monkeypatch.setattr(tax_state, "st_schedule", with_exemption)
    plan = _build(job_loss_at_58_owl())
    with pytest.raises(OutOfScope) as refused:
        replay.case_inputs(plan)
    assert str(refused.value) == _note("a state tax exemption for pension income")


def test_a_scenario_that_changes_the_horizon_is_refused():
    base = _build(job_loss_at_58_owl())
    longer = _build(job_loss_at_58_owl(), "longer_life")
    assert int(longer.N_n) > int(base.N_n)
    replay.case_inputs(base, horizon=int(base.N_n))
    with pytest.raises(OutOfScope) as refused:
        replay.case_inputs(longer, horizon=int(base.N_n))
    assert str(refused.value) == _note("a scenario that changes how long the plan runs")


def test_the_two_spouse_couple_is_handed_off():
    from test_owl import _couple

    plan = _build(_couple())
    with pytest.raises(OutOfScope, match="does not yet cover"):
        replay.case_inputs(plan)
    with pytest.raises(OutOfScope):
        replay.replay(plan, None, target=90_000.0, rates=np.zeros((1, int(plan.N_n), 4)))


def _solved(b_ijn, w=None, x=None, d=None):
    """A stand-in for a solved couple's plan: start-of-year totals by spouse."""
    b = np.asarray(b_ijn, float)  # (2, N + 1)
    people, years = b.shape[0], b.shape[1] - 1
    return types.SimpleNamespace(
        N_i=people,
        N_n=years,
        b_ijn=np.repeat(b[:, None, :] / 4, 4, axis=1),
        w_ijn=np.zeros((people, 4, years)) if w is None else w,
        x_in=np.zeros((people, years)) if x is None else x,
        d_in=np.zeros((people, years)) if d is None else d,
    )


def test_a_solved_plan_with_the_money_on_one_spouse_is_carried():
    holder = gate.check_solved(_solved([[100.0, 90.0, 80.0, 0.0], [0.0, 0.0, 0.0, 0.0]]))
    assert holder.tolist() == [0, 0, 0]
    assert gate.check_solved(_solved([[0.0, 0.0, 0.0], [60.0, 50.0, 0.0]])).tolist() == [1, 1]
    # a year where nobody holds more than $10 keeps the last holder
    holder = gate.check_solved(_solved([[100.0, 5.0, 0.0, 0.0], [0.0, 0.0, 0.0, 0.0]]))
    assert holder.tolist() == [0, 0, 0]


@pytest.mark.parametrize(
    ("solved", "feature"),
    [
        (
            _solved([[100.0, 90.0, 0.0], [0.0, 50.0, 0.0]]),
            "a plan that keeps savings with both spouses",
        ),
        (
            _solved([[100.0, 0.0, 0.0], [0.0, 90.0, 0.0]]),
            "a plan that moves savings from one spouse to the other",
        ),
        (
            _solved([[100.0, 90.0, 0.0], [0.0, 0.0, 0.0]], x=np.array([[0.0, 0.0], [0.0, 20.0]])),
            "a plan that draws, converts or saves on both spouses",
        ),
    ],
    ids=["both-hold", "holder-switch", "other-spouse-converts"],
)
def test_a_solved_plan_the_replay_cannot_carry_is_handed_off(solved, feature):
    with pytest.raises(OutOfScope) as refused:
        gate.check_solved(solved)
    assert str(refused.value) == _note(feature)
