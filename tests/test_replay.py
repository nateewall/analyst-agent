"""The replay (engines/owl/replay): the study's rule, ported, against the study's numbers.

Skipped unless owlplanner is installed. Plans are the MVP1 benchmark records and variants
of the demo client, solved by Owl at the pinned planning date; the replay itself is a few
array operations a year. About 75 seconds in all, most of it Owl solving the plans.
"""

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
from analyst_agent.engines import OutOfScope  # noqa: E402
from analyst_agent.engines.owl import REPLAY_CARRY, clock, market, replay  # noqa: E402
from analyst_agent.engines.owl.case import OwlCase  # noqa: E402
from analyst_agent.engines.owl.core import OwlCore  # noqa: E402
from analyst_agent.engines.owl.replay import gate, rule  # noqa: E402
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
    """The main replay of a record's optimized plan (V0) or base plan (B0)."""
    plan = r.plan if variant is rule.V0 else None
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
    r = _record(rid)
    out = replay.simulate(r.case, r.plan, target=r.target, rates=_rates("loop-v0", r.horizon))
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


def test_the_engine_replays_through_its_seams():
    # The single run's simulator is the replay with the solve's precision as its
    # tolerance. No path of BU-1_r0's main replay is within it, so the level figures of
    # the optimized plan are the study's; the shares are the study's counters (below).
    from analyst_agent.engines.owl import owl_engines

    rid = "BU-1_r0"
    r = _record(rid)
    engines = owl_engines(Settings())
    spec, _ = records.split_id(rid)
    document = record_to_plan(records.record(rid), rid, spec=spec).plan
    solution = engines.optimizer.optimize(document, "s1")
    optimized = engines.simulator.simulate(document, solution, MARKET_SETS["loop-v0"])
    want = dict(zip(FIGURES, GOLDEN[rid][1:], strict=True))
    within = {"probability_of_success": 1e-3, "shortfall_severity": 1e-9}
    for key in FIGURES[:4]:
        assert optimized.metrics[key] == pytest.approx(want[key], abs=within.get(key, 0.01)), key
    assert optimized.empty_account_draws["any"] == 0.626
    base = engines.simulator.simulate(document, None, MARKET_SETS["loop-v0"])
    rates = _rates("loop-v0", r.horizon)
    tolerance = r.tolerance
    for result, plan in ((optimized, r.plan), (base, None)):
        out = replay.simulate(r.case, plan, target=r.target, rates=rates, tolerance=tolerance)
        assert result.metrics == out.figures
        assert result.empty_account_draws == out.empty_account_draws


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


@pytest.mark.parametrize("variant", [rule.V0, rule.B0], ids=["V0", "B0"])
@pytest.mark.parametrize("rid", ["BU-1_r0", "IV-1_r0", "SR-4_r0"])
def test_a_path_fails_only_with_its_accounts_drawn_down(rid, variant):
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
    # (with the year's conversion) and Roth to zero, the HSA up to the year's medical costs.
    b, w, x = out["bal_n"][:, :, :N], out["w_n"], out["x_n"]
    left = b - w
    left[:, 1] -= x
    for j in (0, 1, 2):
        assert left[:, j][failing_year].max(initial=0.0) <= 0.01
    room = np.nan_to_num(out["hsa_room_n"], nan=np.inf) - w[:, 3]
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


@pytest.mark.parametrize("rid", ["BU-1_r0", "IV-1_r0", "SR-4_r0", "SR-2_r4"])
def test_the_optimized_plan_funds_at_least_as_many_paths_as_the_base_plan(rid):
    r = _record(rid)
    rates = _rates("loop-v0", r.horizon)
    v0 = _main(r, rates, rule.V0)[0]["success"].mean()
    b0 = _main(r, rates, rule.B0)[0]["success"].mean()
    assert v0 >= b0
    if rid == "BU-1_r0":
        assert b0 == 0.614  # the study code with the fixed order, same paths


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
    # A rescued path's heirs are the rescue replay's estate, at the target less the tolerance.
    R = replay.rule_inputs(r.case, r.plan, r.target)
    again = rule.replay_v(R, mean, rule.V0, rule.PRIMARY, need_real=r.target * (1 - tolerance))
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
