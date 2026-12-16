"""The yearly rows (MVP1 step 3): each plan's years on its mean path, as the Owl engine
reports them (`SimulateResult.yearly`), checked for their own arithmetic and against Owl.

Skipped unless owlplanner is installed. Plans are MVP1 benchmark records and the demo
client, solved by Owl at the pinned planning date under the engine's own settings; the
replay on one path costs nothing. About a minute, most of it Owl solving the plans.
"""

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

from benchmark.mvp1 import records, study, tax_check  # noqa: E402
from benchmark.mvp1.convert import record_to_plan  # noqa: E402

from analyst_agent.config import Settings  # noqa: E402
from analyst_agent.contracts import TaxYear  # noqa: E402
from analyst_agent.counterfactual import BASE, strategy_from_optimize  # noqa: E402
from analyst_agent.engines.owl import clock, market, owl_engines, replay  # noqa: E402
from analyst_agent.engines.owl.replay import params, rule  # noqa: E402
from analyst_agent.fixtures import job_loss_at_58_owl  # noqa: E402
from analyst_agent.placeholders import MarketSet  # noqa: E402

DAY = date(2026, 12, 6)
# A single filer with IRMAA years in Owl's plan and in both of the engine's, a couple, a
# couple in New York (state tax), and a couple who ask to spend more than they can fund
# (the engine judges them at what Owl can fund).
RECORDS = {"single": "IV-4_r0", "couple": "IV-1_r0", "state": "IV-5_r0", "spending": "SR-1_r0"}
# For the checks against Owl: IV-2_r0's loop stopped at its iteration cap, its taxable
# Social Security $10,937 off in a year; IV-1_r3's plan pays NIIT; IV-4_r0's pays IRMAA;
# BU-4_r0's loop stopped with the deduction it charged $9.88 off what its plan implies,
# so its check needs Owl's deduction held fixed.
OWL_CHECK = ("IV-2_r0", "IV-1_r3", "IV-5_r0", "IV-4_r0", "BU-4_r0")
# Federal ordinary rates: the 2025 law's and, in the scenario where its lower rates end
# (from obbba_expiration_year: 2032), the rates before 2018. A single filer's bracket
# tops in today's dollars under each (the last bracket is open).
OBBBA = (0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37)
PRE_TCJA = (0.10, 0.15, 0.25, 0.28, 0.33, 0.35, 0.396)
SWITCH = 2032
TAX_RISE = "tax_cuts_expire"
SINGLE_TOPS = {
    OBBBA: (12_400.0, 50_400.0, 105_700.0, 201_775.0, 256_225.0, 640_600.0, None),
    PRE_TCJA: (12_600.0, 51_270.0, 124_160.0, 258_920.0, 562_960.0, 565_260.0, None),
}


@pytest.fixture(scope="module", autouse=True)
def _planning_date():
    assert Settings().planning_day == DAY
    with clock.pinned(DAY):
        yield


# By the settings in force (`study.settings_key`), so a test that ever ran under the
# replay study's would not read plans solved under the engine's.
_ENGINES: dict[tuple, object] = {}
_RECORDS: dict[tuple, types.SimpleNamespace] = {}


def _engines():
    key = study.settings_key()
    if key not in _ENGINES:
        _ENGINES[key] = owl_engines(Settings())
    return _ENGINES[key]


def _record(rid: str) -> types.SimpleNamespace:
    """A record's two plans through the real engines: the yearly rows the engine reports
    and, to check them against, the replay's own detail on the same mean path."""
    key = (rid, *study.settings_key())
    if key not in _RECORDS:
        engines = _engines()
        spec, _ = records.split_id(rid)
        document = record_to_plan(records.record(rid), rid, spec=spec).plan
        solution = engines.optimizer.optimize(document, "s1")
        core = engines.counterfactual.for_plan(document)[1].core
        strategies = {"base": core.as_it_stands(), "optimized": strategy_from_optimize(solution)}
        case = core.case_inputs(engines.counterfactual.library().resolve(BASE))
        target = core.target()
        r = types.SimpleNamespace(
            core=core,
            case=case,
            target=target,
            solved=core.solved_for(strategies["optimized"]).plan,
            plans={},
            rows={},
            out={},
            R={},
        )
        for subject, strategy in strategies.items():
            plan = core.plan_inputs(strategy)
            R = replay.rule_inputs(case, plan, target)
            r.plans[subject] = plan
            r.R[subject] = R
            r.rows[subject] = core.yearly(strategy)
            r.out[subject] = rule.replay_v(
                R, R.tau_exp[None], replay.variant_for(plan), rule.PRIMARY, detail=True
            )
        _RECORDS[key] = r
    return _RECORDS[key]


def _bracket_tax(income: float, rates, tops) -> float:
    tax, bottom = 0.0, 0.0
    for rate, top in zip(rates, tops, strict=True):
        upper = income if top is None else min(income, top)
        tax += rate * max(0.0, upper - bottom)
        if top is not None:
            bottom = top
    return tax


def _birth_years(r) -> list[int]:
    """From the plan document (each person born on 15 January), not from the replay."""
    return [int(str(day)[:4]) for day in r.core.case.case["basic_info"]["date_of_birth"]]


def _rmd_age(born: int) -> int:
    """The SECURE 2.0 Act's: 73 for those born 1951 to 1959, 75 from 1960."""
    return 72 if born < 1951 else 73 if born < 1960 else 75


def _year_args(r, subject: str, n: int) -> tuple:
    """Year n's arguments to `params.year_taxes` on the mean path (one path), worked out
    here from the plan's rates and the replay's flows as `rule.replay_v` works them out,
    not read from what it recorded; the HSA's taxable part goes in as ``hsa``."""
    R, out = r.R[subject], r.out[subject]
    P = R.P
    tau = R.tau_exp[: P.N]
    fak = float(P.alpha[0, 1:, n] @ np.maximum(0.0, tau[n, 1:]))
    cgr = max(0.0, float(tau[n - 1, 0]) - P.mu)  # year 0 reads the last year's, as the replay
    magi2 = float(out["taxes_n"]["magi"][0, n - 2]) if n >= 2 else 0.0
    w = out["w_n"][0, :, n]
    flows = (fak, cgr, out["bal_n"][0, 0, n], w[0], w[1], out["x_n"][0, n], out["d_n"][0, n])
    one = [np.array([float(value)]) for value in (*flows, magi2)]
    return (P, n, out["gamma"][:1, n], out["gamma"][:1], *one)


def _taxed(args, hsa: float, more: float = 0.0) -> dict:
    """`params.year_taxes` on ``args`` with ``more`` (nominal) Roth conversion: its income
    taxes (federal: ordinary, capital gains and NIIT; state), parts and detail."""
    args = list(args)
    args[9] = args[9] + more
    detail: dict = {}
    _, _, parts = params.year_taxes(*args, hsa=np.array([hsa]), detail=detail)
    first = [float(np.asarray(part).reshape(-1)[0]) for part in parts]
    return {
        "federal": first[0] + first[1] + first[2],
        "state": first[4],
        "parts": first,
        "taxable": float(detail["taxable"][0]),
    }


SUBJECTS = [(rid, s) for rid in RECORDS.values() for s in ("base", "optimized")]


@pytest.mark.parametrize(("rid", "subject"), SUBJECTS)
def test_each_year_adds_up(rid, subject):
    r = _record(rid)
    rows, out, P = r.rows[subject], r.out[subject], r.R[subject].P
    gamma = out["gamma"][0]
    assert [y.plan_year for y in rows] == list(range(P.N))
    assert [y.year for y in rows] == [DAY.year + n for n in range(P.N)]
    for n, y in enumerate(rows):
        assert y.price_index == pytest.approx(gamma[n], rel=1e-12)
        # The taxes and premiums are the bill the replay charged that year.
        assert y.total_tax + y.medicare_premiums == pytest.approx(
            out["tax_n"][0, n] / gamma[n], abs=0.02
        )
        parts = y.federal_tax + y.capital_gains_tax + y.niit + y.penalty + y.state_tax
        assert y.total_tax == pytest.approx(parts, abs=0.03)
        # Income: what is ordinary, the deduction, what is left to tax.
        ordinary = (
            y.pretax_withdrawal + y.roth_conversion + y.interest + y.other_income
            + y.hsa_taxable + y.taxable_social_security
        )  # fmt: skip
        assert y.ordinary_income == pytest.approx(ordinary, abs=0.05)
        assert y.magi == pytest.approx(y.ordinary_income + y.dividends_and_gains, abs=0.02)
        assert y.deduction == pytest.approx(min(y.ordinary_income, y.deduction_available), abs=0.01)
        assert y.taxable_income == pytest.approx(y.ordinary_income - y.deduction, abs=0.02)
        assert y.social_security == pytest.approx(P.zeta[n], abs=0.01)
        assert 0 <= y.taxable_social_security <= 0.85 * y.social_security + 0.01
        # The brackets: the tax, the rate on the next dollar and the room left.
        rates, tops = y.bracket_rates, y.bracket_tops
        assert len(rates) == len(tops) == 7 and tops[-1] is None
        assert y.federal_tax == pytest.approx(_bracket_tax(y.taxable_income, rates, tops), abs=0.05)
        k = next(i for i, top in enumerate(tops) if top is None or y.taxable_income < top)
        assert y.marginal_rate == rates[k]
        if tops[k] is None:
            assert y.bracket_room is None
        else:
            assert y.bracket_room == pytest.approx(tops[k] - y.taxable_income, abs=0.02)
            assert y.bracket_room > 0
        # Spending, and whether the year was funded by the replay's own test.
        assert y.spending <= y.need + 0.01
        if y.funded:
            assert y.spending >= y.need * (1 - rule.PRIMARY.tol) - 0.01
        else:
            assert y.spending < y.need
        # Medicare: the surcharge is IRMAA's, by tier.
        assert y.medicare_premiums >= y.irmaa_surcharge >= 0
        assert (y.irmaa_tier > 0) == (y.irmaa_surcharge > 0)
        # Draws: the RMD is part of the pre-tax draw.
        assert y.pretax_withdrawal >= y.rmd - 0.01
        assert min(y.taxable_withdrawal, y.roth_withdrawal, y.hsa_withdrawal) >= 0
        assert 0 <= y.hsa_taxable <= y.hsa_withdrawal + 0.01
    if rid == RECORDS["single"]:
        # The single filer was picked for IRMAA years in both of the engine's plans (3 in
        # the optimized plan's, 18 in the base plan's), so the check above is not empty:
        # each surcharge is the premiums above tier 0's, as the replay charged them.
        irmaa = [(n, y) for n, y in enumerate(rows) if y.irmaa_tier > 0]
        assert len(irmaa) >= 3
        for n, y in irmaa:
            base = out["taxes_n"]["medicare_base"][0, n] / gamma[n]
            assert y.irmaa_surcharge == pytest.approx(y.medicare_premiums - base, abs=0.02)
            assert y.irmaa_surcharge > 1.0


@pytest.mark.parametrize(("rid", "subject"), SUBJECTS)
def test_taxable_social_security_is_pub_915_on_the_years_own_income(rid, subject):
    # Owl's own Pub. 915 function on each row's income: MAGI with all of Social
    # Security, in the year's own dollars (the thresholds are not indexed).
    from owlplanner import tax_federal

    r = _record(rid)
    rows = r.rows[subject]
    g = np.array([y.price_index for y in rows])
    ss = np.array([y.social_security for y in rows]) * g
    taxed = np.array([y.taxable_social_security for y in rows]) * g
    magi = np.array([y.magi for y in rows]) * g - taxed + ss
    p = r.solved
    psi = tax_federal.compute_social_security_taxability(p.N_i, magi, ss, n_d=p.n_d)
    np.testing.assert_allclose(psi * ss / g, taxed / g, rtol=0, atol=0.05)
    assert (taxed > 0).any()


@pytest.mark.parametrize(("rid", "subject"), SUBJECTS)
def test_balances_roll_forward(rid, subject):
    r = _record(rid)
    rows, out, R = r.rows[subject], r.out[subject], r.R[subject]
    P = R.P
    ret = np.einsum("jkn,nk->jn", P.alpha, R.tau_exp[: P.N])
    gamma = out["gamma"][0]
    start = out["bal_n"][0, :, 0]
    for n, y in enumerate(rows):
        g = gamma[n]
        w = np.array(
            [y.taxable_withdrawal, y.pretax_withdrawal, y.roth_withdrawal, y.hsa_withdrawal]
        )
        x, d = y.roth_conversion * g, y.taxable_deposit * g
        moved = np.array([d, -x, P.xnet * x, 0.0])
        end = np.maximum(0.0, (1 + ret[:, n]) * (start - w * g + moved))
        got = np.array([y.taxable_balance, y.tax_deferred_balance, y.roth_balance, y.hsa_balance])
        np.testing.assert_allclose(got, end / gamma[n + 1], rtol=0, atol=0.05)
        start = got * gamma[n + 1]


@pytest.mark.parametrize(("rid", "subject"), SUBJECTS)
def test_the_replay_records_what_taxes_each_year_again(rid, subject):
    # The detail carries the rest of what each year's taxes were worked from (the
    # taxable account's yield, the capital-gain rate, MAGI two years back), so a year can
    # be taxed again with one flow changed: the next-dollar fields do.
    r = _record(rid)
    out = r.out[subject]
    for n in range(r.R[subject].P.N):
        args = _year_args(r, subject, n)
        assert out["fak_n"][0, n] == pytest.approx(args[4][0], rel=1e-12, abs=1e-15)
        assert out["cgr_n"][0, n] == pytest.approx(args[5][0], rel=1e-12, abs=1e-15)
        assert out["magi2_n"][0, n] == args[11][0]
        # To a tenth of a cent: the replay settles the year's deposit once more after the
        # tax evaluation it records, and the deposit's interest moves the tax by less.
        again = _taxed(args, out["hsa_taxed_n"][0, n])["parts"]
        for key, value in zip(rule.TAX_PARTS, again, strict=True):
            assert value == pytest.approx(out["taxes_n"][key][0, n], abs=1e-3), key


@pytest.mark.parametrize(("rid", "subject"), SUBJECTS)
def test_the_next_dollar_and_the_conversion_that_fills_the_bracket(rid, subject):
    # marginal_rate and bracket_room are in taxable-income dollars. What one more dollar
    # of conversion costs, and how much conversion fills the bracket, are worked here
    # by the tax formulas on the year's own flows.
    r = _record(rid)
    out = r.out[subject]
    for n, y in enumerate(r.rows[subject]):
        g = y.price_index
        args, hsa = _year_args(r, subject, n), out["hsa_taxed_n"][0, n]
        now, more = _taxed(args, hsa), _taxed(args, hsa, g)
        assert y.effective_marginal_rate == pytest.approx(
            (more["federal"] - now["federal"]) / g, abs=1e-6
        )
        assert y.state_marginal_rate == pytest.approx((more["state"] - now["state"]) / g, abs=1e-6)
        if y.taxable_income > 0:  # the deduction is used up: a dollar is at least a dollar
            assert y.effective_marginal_rate >= y.marginal_rate - 1e-3, y.year
        if y.bracket_room is None:
            assert y.conversion_room is None
            continue
        top = y.taxable_income + y.bracket_room
        assert _taxed(args, hsa, y.conversion_room * g)["taxable"] / g >= top - 0.011, y.year
        if y.conversion_room >= 0.02:
            below = _taxed(args, hsa, (y.conversion_room - 0.02) * g)["taxable"] / g
            assert below < top, y.year
        # Each dollar of conversion adds at least a dollar of ordinary income.
        left = y.deduction_available - y.deduction
        assert y.conversion_room <= left + y.bracket_room + 0.02, y.year


def test_social_security_phase_in_shows_in_the_next_dollar():
    # BU-1_r3 (a widow, single filer) in 2044: the optimized plan is in the 12% bracket
    # with $146.29 of taxable income still to fill it. But each dollar converted also
    # makes $0.85 of Social Security taxable: the next dollar costs 22.2%, and $79.08 of
    # conversion fills the bracket.
    r = _record("BU-1_r3")
    assert int(r.solved.N_i) == 1
    y = next(y for y in r.rows["optimized"] if y.year == 2044)
    assert y.marginal_rate == 0.12
    assert y.effective_marginal_rate == pytest.approx(0.12 * 1.85, abs=1e-6)
    assert y.bracket_room == pytest.approx(146.29, abs=0.05)
    assert y.conversion_room == pytest.approx(79.08, abs=0.05)
    assert y.conversion_room * 1.85 == pytest.approx(y.bracket_room, abs=0.05)
    # The base plan in 2044 has no taxable income, $13,582 of its $18,150 deduction
    # unused: the next dollar costs nothing, and $14,044 of conversion (with the Social
    # Security it makes taxable) uses the deduction left and fills the 10% bracket's $12,400.
    y = next(y for y in r.rows["base"] if y.year == 2044)
    assert y.taxable_income == 0 and y.bracket_room == 12_400.0
    assert y.deduction_available == 18_150.0
    assert y.deduction_available - y.deduction == pytest.approx(13_582.13, abs=1.0)
    assert y.effective_marginal_rate == 0.0
    assert y.conversion_room == pytest.approx(14_044.39, abs=1.0)


def test_hsa_taxable_penalty_and_other_income_are_recorded_where_they_arise():
    # No optimized plan's mean path taxes an HSA draw (only some base plans', from 65 once
    # the other accounts are empty), and none pays the early-withdrawal penalty or has
    # other income, so the rows are checked on IV-5_r0's optimized plan changed to have
    # all three: no medical costs (from 65, V0h's spend-down floor is then all
    # taxable), $4,000 a year of other income (fixed in nominal dollars) and the holder
    # under 59 1/2 in the first nine plan years (the plan first draws pre-tax money in the
    # seventh, 2032).
    r = _record(RECORDS["state"])
    R = r.R["optimized"]
    P = R.P
    early = 9
    changed = dataclasses.replace(
        R,
        P=dataclasses.replace(
            P,
            other_med_k=0.0,
            med_frac=np.zeros_like(P.med_frac),
            other_inc=np.full(P.N, 4_000.0),
            n595=early,
        ),
    )
    rows = [TaxYear(**row) for row in replay.yearly_rows(r.case, changed, rule.V0H)]
    out = rule.replay_v(changed, changed.tau_exp[None], rule.V0H, rule.PRIMARY, detail=True)
    assert 0 < P.n65 < P.N
    for n, y in enumerate(rows):
        g = y.price_index
        # Each is the replay's own figure for the year, over the year's price level.
        assert y.hsa_taxable * g == pytest.approx(out["hsa_taxed_n"][0, n], abs=0.02)
        assert y.penalty * g == pytest.approx(out["taxes_n"]["penalty"][0, n], abs=0.02)
        assert y.other_income * g == pytest.approx(4_000.0, abs=0.02)
        # With no medical costs, all of the HSA draw is taxed from 65, none before.
        assert y.hsa_taxable == pytest.approx(y.hsa_withdrawal if n >= P.n65 else 0.0, abs=0.01)
        # The penalty is 10% of the pre-tax draw before 59 1/2, and a part of the bill.
        assert y.penalty == pytest.approx(0.1 * y.pretax_withdrawal if n < early else 0.0, abs=0.01)
        parts = y.federal_tax + y.capital_gains_tax + y.niit + y.penalty + y.state_tax
        assert y.total_tax == pytest.approx(parts, abs=0.03)
        ordinary = (
            y.pretax_withdrawal + y.roth_conversion + y.interest + y.other_income
            + y.hsa_taxable + y.taxable_social_security
        )  # fmt: skip
        assert y.ordinary_income == pytest.approx(ordinary, abs=0.05)
    assert any(y.hsa_taxable > 1_000 for y in rows)
    assert any(y.penalty > 100 for y in rows)
    assert rows[1].other_income < 4_000.0  # today's dollars
    assert rows[-1].hsa_balance == 0.0


@pytest.mark.parametrize("rid", sorted(RECORDS.values()))
def test_the_base_plan_converts_nothing_and_v0h_spends_the_hsa_down(rid):
    r = _record(rid)
    base, optimized = r.rows["base"], r.rows["optimized"]
    assert not any(y.roth_conversion for y in base)
    # B0h draws the HSA beyond the year's medical costs only from 65, and only once the
    # other accounts are empty.
    for n, y in enumerate(base):
        if y.hsa_taxable > 0:
            assert n >= r.R["base"].P.n65, y.year
            assert (y.taxable_balance, y.tax_deferred_balance, y.roth_balance) == (0, 0, 0)
    assert any(y.roth_conversion > 0 for y in optimized)
    if r.case.b0[3] > 0 and r.R["optimized"].P.n65 < len(optimized):
        assert optimized[-1].hsa_balance == 0.0


def _check_brackets(r, rows, switch: int | None) -> None:
    """Each row's brackets: the 2025 law's, or from ``switch`` the rates before 2018."""
    for y in rows:
        rates = PRE_TCJA if switch is not None and y.year >= switch else OBBBA
        assert y.bracket_rates == rates, y.year
        # The tops are today's dollars: for a single filer they change only with the
        # law. A couple's are wider until the first death.
        if int(r.solved.N_i) == 1:
            assert y.bracket_tops == SINGLE_TOPS[rates], y.year
        elif all(a is not None for a in y.ages):
            assert y.bracket_tops[0] > 2 * SINGLE_TOPS[rates][0] - 1, y.year


@pytest.mark.parametrize("rid", sorted(RECORDS.values()))
def test_the_2025_law_holds_through_the_plans_last_year(rid):
    r = _record(rid)
    base = market.owl_library().resolve(BASE).assumptions["obbba_expiration_year"]
    assert base == market.OBBBA_NEVER_EXPIRES
    for subject in ("base", "optimized"):
        assert r.rows[subject][-1].year < base
        _check_brackets(r, r.rows[subject], None)


@pytest.mark.parametrize("rid", sorted(RECORDS.values()))
def test_where_the_tax_cuts_expire_the_brackets_switch_in_2032(rid):
    # The same plans replayed in the scenario where the 2025 law's lower rates end.
    r = _record(rid)
    scenario = market.replay_library().resolve(TAX_RISE)
    assert scenario.assumptions["obbba_expiration_year"] == SWITCH
    case = r.core.case_inputs(scenario)
    for subject in ("base", "optimized"):
        R = replay.rule_inputs(case, r.plans[subject], r.target)
        variant = replay.variant_for(r.plans[subject])
        tolerance = r.core.success_tolerance()
        rows = [TaxYear(**row) for row in replay.yearly_rows(case, R, variant, tolerance=tolerance)]
        assert rows[0].year < SWITCH <= rows[-1].year
        _check_brackets(r, rows, SWITCH)
        # Before 2032 the years are the base's.
        before = [y for y in rows if y.year < SWITCH]
        assert before == list(r.rows[subject][: len(before)])


@pytest.mark.parametrize(("rid", "subject"), SUBJECTS)
def test_rmds_start_at_the_holders_rmd_age(rid, subject):
    r = _record(rid)
    rows = r.rows[subject]
    born = _birth_years(r)
    rho = r.R[subject].P.rho  # the RMD factor of the year's holder
    plan = r.plans[subject] or params.base_plan_inputs(r.case)
    pretax = r.out[subject]["bal_n"][0, 1]  # start of each year
    started = False
    for n, y in enumerate(rows):
        h = int(plan.holder[n])
        age = y.ages[h]
        if age is None or pretax[n] <= 1.0:
            continue
        due = age >= _rmd_age(born[h])
        if due and rho[n] == 0:
            continue  # Owl writes no RMD for a holder who entered no pre-tax money
        assert (y.rmd > 0) == due, (y.year, age)
        started |= due
    assert started  # every record reaches its RMD years with pre-tax money


@pytest.mark.parametrize("rid", sorted(RECORDS.values()))
def test_ages_are_owls_and_end_with_each_life(rid):
    r = _record(rid)
    born = _birth_years(r)
    lives = [int(h) for h in r.solved.horizons]
    for subject in ("base", "optimized"):
        for n, y in enumerate(r.rows[subject]):
            assert y.ages == tuple(
                y.year - b if n < h else None for b, h in zip(born, lives, strict=True)
            )
        assert r.rows[subject][-1].ages[int(np.argmax(lives))] is not None


# against Owl ----------------------------------------------------------------------------


@pytest.mark.parametrize("rid", OWL_CHECK)
def test_the_formulas_are_owls_on_owls_own_flows(rid):
    # The replay's tax formulas on Owl's solved flows, with the values Owl's last linear
    # program charged pinned (taxable Social Security, the deduction, MAGI two years
    # back): Owl's taxes to the cent, NIIT as Owl's own formula gives it on the final
    # plan, and capital gains as Owl's own exact stacking implies them.
    from owlplanner import tax_federal

    r = _record(rid)
    p = r.solved
    N = int(p.N_n)
    g = np.asarray(p.gamma_n[:N], float)
    P = r.R["optimized"].P
    pinned = tax_check.on_owl_flows(P, p, pinned=True)
    owl = tax_check.owl_reported(p)
    for key in ("federal", "penalty", "state", "medicare"):
        np.testing.assert_allclose(pinned[key] / g, owl[key] / g, rtol=0, atol=0.01, err_msg=key)
    # Owl charges NIIT from its loop's previous plan and reports how far that is from its
    # own formula on the final plan (its fixed-point residual: $1.89 in a year of
    # IV-1_r3's). The replay's NIIT is that formula's.
    own = tax_federal.computeNIIT(p.N_i, p.MAGI_n, p.I_n, p.Q_n, p.n_d, N)
    np.testing.assert_allclose(pinned["niit"] / g, own / g, rtol=0, atol=0.01)
    residual = p.fixedPointResidual["NIIT"]["max_abs"]
    assert np.max(np.abs(owl["niit"] - own) / g) == pytest.approx(residual, abs=1e-9)
    implied = np.asarray(p._ltcg_tax_implied(), float)[:N]
    np.testing.assert_allclose(pinned["capital_gains"] / g, implied / g, rtol=0, atol=0.01)
    if rid == "IV-1_r3":
        assert (owl["niit"] / g > 1).any() and residual > 1
    if rid == "IV-4_r0":
        # Owl's Medicare is above the premiums at tier 0: its plan pays IRMAA.
        base = params.on_owl_flows(P, p, pinned=True)["medicare_base"]
        assert ((owl["medicare"] - base) / g > 1).any()
    if rid == "BU-4_r0":
        # Owl's deduction did not settle, so the check rests on holding it fixed: at
        # 22%, $9.88 of deduction is $2.17 of tax.
        assert p.fixedPointResidual["deduction"]["max_abs"] > 5
        implied = params.on_owl_flows(P, p)["sigma"]
        assert np.max(np.abs(params.owl_charged(p)["sigma"] - implied) / g) > 5
    # With nothing pinned, taxable Social Security is Pub. 915 on Owl's flows: Owl's own
    # function on its final plan's income.
    exact = tax_check.on_owl_flows(P, p, pinned=False)
    ss = np.asarray(p.zetaBar_in, float).sum(axis=0)[:N]
    psi = tax_federal.compute_social_security_taxability(p.N_i, p.MAGI_aca_n[:N], ss, n_d=p.n_d)
    np.testing.assert_allclose(exact["taxable_ss"] / g, psi * ss / g, rtol=0, atol=0.01)
    if rid == "IV-2_r0":
        # Owl's loop stopped before the taxable Social Security it charged settled.
        assert str(p.convergenceType) == "max iteration"
        assert np.max(np.abs(owl["taxable_ss"] - psi * ss) / g) > 10_000


def test_the_tax_check_report_reads_plainly():
    assert tax_check._money(-1_675.4) == "-$1,675"
    assert tax_check._money(14_812.0) == "$14,812"
    assert tax_check._money(-4.5) == "-$4.50"
    # Owl's spending can differ from the target either way; a cent of rounding is not named.
    rows = [
        {"record_id": "SR-2_r0", "owl_spending": 95_607.59, "target": 95_141.79},
        {"record_id": "SR-2_r4", "owl_spending": 81_940.52, "target": 82_001.20},
        {"record_id": "IV-4_r0", "owl_spending": 55_181.44, "target": 55_181.43},
    ]
    assert tax_check.spending_line(rows) == (
        "- Owl's own first-year spending differs from the target by more than $1 on 2 "
        "records: SR-2_r0 $466 above, SR-2_r4 $61 below."
    )


def test_pinning_the_replays_own_values_changes_nothing():
    # year_taxes with its own taxable Social Security and deduction pinned is year_taxes:
    # the pins the check against Owl uses replace a value, not the arithmetic.
    r = _record(RECORDS["state"])
    p, P = r.solved, r.R["optimized"].P
    N = int(p.N_n)
    f = tax_check.owl_flows(p)
    tau = np.asarray(p.tau_kn[:, :N], float).T
    gamma = np.asarray(p.gamma_n, float)[None, :]
    for n in (0, N // 2, N - 1):
        fak = np.array([float(P.alpha[0, 1:, n] @ np.maximum(0.0, tau[n, 1:]))])
        cgr = np.array([max(0.0, float(tau[n - 1, 0]) - P.mu)])
        flows = [np.array([f[k][n]]) for k in ("b_tx", "w0", "w1", "x", "d")]
        args = (P, n, gamma[:, n], gamma, fak, cgr, *flows, np.array([float(p.MAGI_n[0])]))
        detail: dict = {}
        total, magi, parts = params.year_taxes(*args, detail=detail)
        again = params.year_taxes(*args, pin_taxable_ss=parts[7], pin_sigma=detail["sigma"])
        assert again[0][0] == total[0] and again[1][0] == magi[0]
        assert [float(a[0]) for a in again[2]] == [float(a[0]) for a in parts]
        assert set(detail) == set(rule.TAX_RECORDED)


# the engine seam --------------------------------------------------------------------------


def test_the_simulator_gives_both_plans_years_whatever_the_market_set():
    plan = job_loss_at_58_owl()
    one, other = MarketSet("yearly-a", 6, 1001, "run"), MarketSet("yearly-b", 6, 2002, "run")
    engines, fresh = owl_engines(Settings()), owl_engines(Settings())
    solution = engines.optimizer.optimize(plan, "s1")
    fresh_solution = fresh.optimizer.optimize(plan, "s1")
    core = engines.counterfactual.for_plan(plan)[1].core
    for subject, solved, solved_again in (
        ("base", None, None),
        ("optimized", solution, fresh_solution),
    ):
        first = engines.simulator.simulate(plan, solved, one)
        elsewhere = engines.simulator.simulate(plan, solved, other)
        assert first.metrics != elsewhere.metrics  # other paths ...
        assert first.yearly and elsewhere.yearly == first.yearly  # ... the same years
        assert [y.plan_year for y in first.yearly] == list(range(core.horizon()))
        assert first.yearly[0].year == DAY.year
        # Deterministic, and no market set enters: another engine, solving again with
        # nothing kept from an earlier simulation, gives the same rows on the other set.
        assert fresh.simulator.simulate(plan, solved_again, other).yearly == first.yearly, subject
        assert first.model_dump(mode="json")["yearly"][0]["bracket_tops"][-1] is None
    base = engines.simulator.simulate(plan, None, one).yearly
    optimized = engines.simulator.simulate(plan, solution, one).yearly
    assert not any(y.roth_conversion for y in base)
    assert any(y.roth_conversion > 0 for y in optimized)
    # Kept by strategy in the core: a repeated simulation reuses them.
    strategy = strategy_from_optimize(solution)
    assert core.yearly(strategy) is core.yearly(strategy)
    assert core.yearly(strategy) == optimized
