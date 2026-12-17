"""Checks for the generic scenario test (rules.evaluate) on hand-built records, and a quick
subset of the exact-equivalence check against the original hand-coded tests. Run with:
python3 -m pytest benchmark/scenario_kit/test_rules.py -q
"""

import pytest

from benchmark.mccheck_lite import signatures
from benchmark.mccheck_lite.project import Options, project
from benchmark.mccheck_lite.test_shortfall import BASE, LB_REC, LS_REC, SHORT, UB_REC, UE_REC
from benchmark.scenario_kit import definition as D
from benchmark.scenario_kit import equivalence, rules
from benchmark.scenario_kit.engines.mccheck_lite import MccheckLiteEngine, make_engine
from benchmark.scenario_kit.metrics import net_to_heir

HOUSEHOLDS = {"LS": LS_REC, "ES": SHORT, "LB": LB_REC, "UB": UB_REC, "UE": UE_REC}


@pytest.fixture(scope="module")
def defs():
    return D.load_all()


@pytest.fixture(scope="module")
def engine():
    return make_engine()


def variant(defs, code, **changes):
    """A copy of one definition with some keys changed (validated again)."""
    data = defs[code].model_dump()
    data.update(changes)
    return D.Definition.model_validate(data)


def reference(code, rec):
    """The original hand-coded test (kept in equivalence.py) on a record."""
    return equivalence.REFERENCE[code](signatures.Ctx(rec, {}))


# ---------------------------------------------------------------- the five on their households


@pytest.mark.parametrize("code", list(HOUSEHOLDS))
def test_each_definition_fires_on_its_household(code, defs, engine):
    fired, detail = rules.evaluate(defs[code], HOUSEHOLDS[code], {}, engine)
    assert fired is True, detail
    assert "fix leaves" in detail and defs[code].key_dial.expr in detail


@pytest.mark.parametrize("code", list(HOUSEHOLDS))
def test_definitions_agree_with_the_hand_coded_tests_on_every_household(code, defs, engine):
    for rec in [BASE, *HOUSEHOLDS.values()]:
        assert rules.evaluate(defs[code], rec, {}, engine)[0] == reference(code, rec)[0]


@pytest.mark.parametrize("code", list(HOUSEHOLDS))
def test_no_shortfall_no_hit(code, defs, engine):
    rec = HOUSEHOLDS[code]
    rich = {**rec, "balance_pre": rec["balance_pre"] * 6, "balance_taxable": 2_000_000}
    fired, detail = rules.evaluate(defs[code], rich, {}, engine)
    assert fired is False and reference(code, rich)[0] is False
    # LB's cause itself fails once the balance is this large
    want = "is false (balance_ratio() = 4.83)" if code == "LB" else "no median shortfall"
    assert detail.endswith(want), detail


@pytest.mark.parametrize("code", list(HOUSEHOLDS))
def test_retired_households_are_gated_out(code, defs, engine):
    rec = {**HOUSEHOLDS[code], "retirement_year": 2024}
    assert rules.evaluate(defs[code], rec, {}, engine) == (False, "retired")


def test_a_false_cause_names_the_expression_and_the_dial(defs, engine):
    healthy = {**SHORT, "contribution_pre": 20000}  # 20% deferral + 4% match
    fired, detail = rules.evaluate(defs["LS"], healthy, {}, engine)
    assert fired is False
    assert detail == "savings_rate() < 0.15 is false (savings_rate() = 0.24)"


def test_ub_condition_needs_depletion_by_claim_plus_five(defs, engine):
    defn = defs["UB"]
    assert rules.evaluate(defn, UB_REC, {}, engine)[0] is True
    late = variant(defs, "UB", conditions=["depletion_year <= claim_year() - 50"])
    fired, detail = rules.evaluate(late, UB_REC, {}, engine)
    assert fired is False and "but depletion_year <= claim_year() - 50 is false" in detail


def test_ue_needs_penalized_years(defs, engine):
    # the same household with enough taxable money to bridge to 59.5 pays no penalty
    rec = {**UE_REC, "balance_taxable": 600000}
    c = signatures.Ctx(rec, {})
    assert not [r for r in c.rows(True) if r["age"] < 59.5 and r["penalty"] > 0]
    fired, detail = rules.evaluate(defs["UE"], rec, {}, engine)
    assert fired is False and reference("UE", rec)[0] is False


# ---------------------------------------------------------------- needs_data


def test_a_hidden_field_the_test_reads_is_needs_data(defs, engine):
    values = {**LB_REC, "contribution_pre": None}
    hidden = {"_contribution_pre": LB_REC["contribution_pre"]}
    for defn in defs.values():
        fired, detail = rules.evaluate(defn, values, hidden, engine)
        assert (fired, detail) == ("needs_data", "missing contribution_pre")


def test_a_hidden_field_nothing_reads_is_filled_in(defs, engine):
    values = {**LB_REC, "basis_balance": None}
    hidden = {"_basis_balance": 0}
    assert "basis_balance" not in rules.fields_read(defs["LB"], engine)
    assert rules.evaluate(defs["LB"], values, hidden, engine)[0] is True


def test_a_none_value_that_is_not_hidden_is_not_missing(defs, engine):
    # spouse_birth_year is None for a single household; it is not a P8 field
    assert LB_REC["spouse_birth_year"] is None
    assert rules.evaluate(defs["LB"], LB_REC, {}, engine)[0] is True


def test_fields_read_are_the_expression_fields_and_the_engines(defs, engine):
    saving = {"contribution_pre", "contribution_roth", "contribution_hsa", "contributions_taxable"}
    # savings_rate() reads the contributions and employer shares through the screen
    assert rules.expression_fields(defs["LS"]) == {
        "retirement_year",
        "salary",
        "match_percent",
        "profit_share_percent",
        *saving,
    }
    assert rules.expression_fields(defs["UB"]) == {"retirement_year", "birth_year", "ss_age"}
    assert rules.expression_fields(defs["UE"]) == {"retirement_year", "birth_year"}
    assert rules.expression_fields(defs["ES"]) == {
        "retirement_year",
        "expenses",
        "health_expenses",
        "salary",
        "ss_income",
    }
    balances = {"balance_pre", "balance_roth", "balance_taxable", "balance_hsa"}
    assert rules.expression_fields(defs["LB"]) == {
        "retirement_year",
        "salary",
        "birth_year",
        *balances,
    }
    for defn in defs.values():
        fields = rules.fields_read(defn, engine)
        assert fields == engine.fields_read | rules.expression_fields(defn)
        assert set(signatures.FIELDS_READ[defn.id]) == fields  # what run_all checks


# ---------------------------------------------------------------- path facts, base, fixes


def test_path_facts(defs, engine):
    c = signatures.Ctx(UE_REC, {})
    penalized = [r for r in c.rows(True) if r["age"] < 59.5 and r["penalty"] > 0]
    first_age = c.screen.first_retired_year() - UE_REC["birth_year"]
    defn = variant(
        defs,
        "UE",
        conditions=[
            f"penalized_years == {len(penalized)}",
            f"first_retired_age == {first_age}",
            f"depletion_year == {signatures.depletion_year(c.res, UE_REC['planning_year'])}",
            f"abs(shortfall - {c.res.shortfall}) < 1e-6",
            f"abs(net_to_heir - {net_to_heir(c.evaluation)}) < 1e-6",
        ],
    )
    assert rules.evaluate(defn, UE_REC, {}, engine)[0] is True


def test_a_given_base_is_used_instead_of_projecting(defs, engine):
    c = signatures.Ctx(LS_REC, {})
    assert rules.evaluate(defs["LS"], LS_REC, {}, engine, base=c.evaluation)[0] is True
    # another record's base that lasts to the planning year: the outcome reads the given base
    lasting = engine.evaluate(BASE)
    fired, detail = rules.evaluate(defs["LS"], LS_REC, {}, engine, base=lasting)
    assert fired is False and detail.endswith("no median shortfall")


def test_fix_amounts_are_evaluated_and_the_best_fix_counts(defs, engine):
    c = signatures.Ctx(LB_REC, {})
    save = project(LB_REC, Options(extra_taxable_saving=0.05 * LB_REC["salary"])).shortfall
    later = project(LB_REC, Options(retire_later=2)).shortfall
    fired, detail = rules.evaluate(defs["LB"], LB_REC, {}, engine)
    assert f"fix leaves {min(save, later):,.0f} of {c.res.shortfall:,.0f}" in detail
    # fix_share decides: the same best fix against a stricter share
    strict = variant(defs, "LB", fix_share=min(save, later) / c.res.shortfall * 0.99)
    assert fired is True and rules.evaluate(strict, LB_REC, {}, engine)[0] is False


def test_a_fix_the_engine_cannot_apply_is_skipped(defs, engine):
    half = variant(defs, "LB", fixes=[{"kind": "retire_later", "amount": 1.5}])
    fired, detail = rules.evaluate(half, LB_REC, {}, engine)
    assert fired is False and "cannot apply any fix" in detail and "whole years" in detail
    mixed = variant(
        defs,
        "LB",
        fixes=[{"kind": "retire_later", "amount": 1.5}, {"kind": "retire_later", "amount": 2}],
    )
    fired, detail = rules.evaluate(mixed, LB_REC, {}, engine)
    assert fired is True and "skipped retire_later" in detail


def test_no_fixes_fires_on_the_outcome(defs, engine):
    bare = variant(defs, "LS", fixes=[])
    assert rules.evaluate(bare, SHORT, {}, engine)[0] is True


class FixSuccessEngine(MccheckLiteEngine):
    """The default engine plus success probability for a fixed plan (an optional extension)."""

    def success_probability(self, record, fix=None):
        if fix is None:
            return super().success_probability(record)
        from benchmark.mccheck_lite import project as P

        return P.success_probability(P.project(record, self.options(record, fix)))


def test_success_below_outcome(defs, engine):
    success = engine.success_probability(SHORT)
    spend = {"kind": "spend_override", "amount": 50000}
    defn = variant(defs, "ES", outcome="success_below", outcome_line=success + 0.01, fixes=[spend])
    # the default engine has no success probability for a fixed plan, so no fix can count
    fired, detail = rules.evaluate(defn, SHORT, {}, engine)
    assert fired is False and "skipped spend_override" in detail
    fired, detail = rules.evaluate(defn, SHORT, {}, FixSuccessEngine())
    assert fired is True and detail.startswith("spending_ratio() = 1.04, success")
    above = variant(defs, "ES", outcome="success_below", outcome_line=success, fixes=[spend])
    assert rules.evaluate(above, SHORT, {}, engine)[0] is False


def test_net_to_heir_below_outcome(defs, engine):
    base = net_to_heir(engine.evaluate(BASE))
    line = (base + 1000) / BASE["salary"]  # just above the household's estate
    save = {"kind": "extra_taxable_saving", "amount": 5000}
    defn = variant(
        defs,
        "LS",
        outcome="net_to_heir_below",
        outcome_line=line,
        fixes=[save],
        cause=["savings_rate() < 0.15"],
    )
    fired, detail = rules.evaluate(defn, BASE, {}, engine)
    assert fired is True and "a fix clears it: True" in detail
    low = variant(defs, "LS", outcome="net_to_heir_below", outcome_line=line / 10, fixes=[save])
    assert rules.evaluate(low, BASE, {}, engine)[0] is False


def test_gates(defs, engine):
    retired = {**SHORT, "retirement_year": 2024}
    for gate, rec, blocked in (
        ("working", retired, "retired"),
        ("retired", SHORT, "still working"),
    ):
        assert rules.evaluate(variant(defs, "ES", gate=gate), rec, {}, engine) == (False, blocked)
    for gate, rec in (("retired", retired), ("any", retired), ("any", SHORT)):
        defn = variant(defs, "ES", gate=gate, cause=[], fixes=[])
        assert rules.evaluate(defn, rec, {}, engine)[1] not in ("retired", "still working")


def test_expression_value_reads_fields_screen_functions_and_builtins():
    assert rules.expression_value("salary * 0.05", LB_REC) == pytest.approx(5000)
    assert rules.expression_value("min(savings_rate(), 1)", BASE) == pytest.approx(0.10)
    with pytest.raises(NameError):
        rules.expression_value("shortfall", BASE)


# ---------------------------------------------------------------- screen-read fields


class FewFieldsEngine(MccheckLiteEngine):
    """The default engine claiming to read only the year fields, so needs_data rests on the
    fields the definition's own expressions read."""

    def __init__(self):
        super().__init__()
        self.fields_read = frozenset({"birth_year", "planning_year", "retirement_year"})


def test_fields_read_through_screen_functions_count_for_needs_data(defs):
    engine = FewFieldsEngine()
    # savings_rate() reads contribution_pre; no expression names it
    assert "contribution_pre" not in D.expression_names("savings_rate() < 0.15")
    assert "contribution_pre" in rules.screen_fields("savings_rate() < 0.15")
    values = {**LS_REC, "contribution_pre": None}
    hidden = {"_contribution_pre": LS_REC["contribution_pre"]}
    assert rules.evaluate(defs["LS"], values, hidden, engine) == (
        "needs_data",
        "missing contribution_pre",
    )
    # UE's test reads no contribution, so the hidden value is filled in and the test runs
    ue = {**UE_REC, "contribution_pre": None}
    ue_hidden = {"_contribution_pre": UE_REC["contribution_pre"]}
    assert rules.evaluate(defs["UE"], ue, ue_hidden, engine)[0] is True


def test_screen_fields_see_past_short_circuits_and_path_facts():
    fields = rules.screen_fields("savings_rate() > 9 and spending_ratio() > 0.8")
    assert {"contribution_pre", "match_percent", "expenses", "health_expenses"} <= fields
    assert {"spouse_salary_share", "spouse_birth_year"} <= rules.screen_fields(
        "household_deferral_limit(2026) > 0"
    )  # the married probe household takes the two-earner branch
    assert {"retirement_year", "birth_year"} <= rules.screen_fields("first_retired_age < 60")
    assert rules.screen_fields("salary > 0") == frozenset()  # named fields are counted elsewhere


# ---------------------------------------------------------------- fix years


def test_a_fractional_annuity_year_is_skipped_not_truncated(defs, engine):
    half = variant(
        defs,
        "LB",
        fixes=[{"kind": "annuity_income", "amount": 20000, "year": "birth_year + 62.5"}],
    )
    fired, detail = rules.evaluate(half, LB_REC, {}, engine)
    assert fired is False
    assert "cannot apply any fix" in detail and "is not a whole year" in detail
    whole = variant(
        defs,
        "LB",
        fixes=[{"kind": "annuity_income", "amount": 20000, "year": "birth_year + 62.0"}],
    )
    assert "not a whole year" not in rules.evaluate(whole, LB_REC, {}, engine)[1]


# ---------------------------------------------------------------- explain


EXPLAIN_KEYS = [
    "fired",
    "would_fire",
    "gate",
    "causes",
    "outcome",
    "conditions",
    "fix_ratio",
    "depletion_year",
    "shortfall",
    "detail",
]


@pytest.mark.parametrize("code", list(HOUSEHOLDS))
def test_explain_agrees_with_evaluate(code, defs, engine):
    defn = defs[code]
    records = [BASE, *HOUSEHOLDS.values(), {**HOUSEHOLDS[code], "retirement_year": 2024}]
    for rec in records:
        out = rules.explain(defn, rec, {}, engine)
        assert list(out) == EXPLAIN_KEYS
        assert (out["fired"], out["detail"]) == rules.evaluate(defn, rec, {}, engine)
        assert out["would_fire"] == out["fired"]
        assert len(out["causes"]) == len(defn.cause)
        assert len(out["conditions"]) == len(defn.conditions)
        ev = engine.evaluate(rec)
        assert (out["depletion_year"], out["shortfall"]) == (ev.depletion_year, ev.shortfall)
        assert out["outcome"] is (ev.depletion_year is not None)


def test_explain_on_a_hit(defs, engine):
    out = rules.explain(defs["LB"], LB_REC, {}, engine)
    assert out["fired"] is True and out["gate"] is True and out["causes"] == [True]
    assert out["outcome"] is True and 0 <= out["fix_ratio"] <= defs["LB"].fix_share
    save = project(LB_REC, Options(extra_taxable_saving=0.05 * LB_REC["salary"])).shortfall
    later = project(LB_REC, Options(retire_later=2)).shortfall
    assert out["fix_ratio"] == pytest.approx(min(save, later) / out["shortfall"])


def test_explain_keeps_going_after_the_deciding_step(defs, engine):
    # a retired household: the gate decides, but the cause and outcome are still reported
    out = rules.explain(defs["LS"], {**SHORT, "retirement_year": 2024}, {}, engine)
    assert (out["fired"], out["detail"]) == (False, "retired")
    assert out["gate"] is False and out["causes"] == [True] and out["fix_ratio"] is None
    # UB on a plan that lasts: the condition reads a depletion year that is None
    out = rules.explain(defs["UB"], BASE, {}, engine)
    assert out["outcome"] is False and out["conditions"] == [None]
    # LB with a healthy balance: the cause fails, the outcome is still projected
    rich = {**LB_REC, "balance_pre": LB_REC["balance_pre"] * 6, "balance_taxable": 2_000_000}
    out = rules.explain(defs["LB"], rich, {}, engine)
    assert out["causes"] == [False] and out["outcome"] is False and out["fix_ratio"] is None


def test_explain_reports_the_hidden_household(defs, engine):
    values = {**LB_REC, "contribution_pre": None}
    hidden = {"_contribution_pre": LB_REC["contribution_pre"]}
    out = rules.explain(defs["LB"], values, hidden, engine)
    assert (out["fired"], out["detail"]) == ("needs_data", "missing contribution_pre")
    assert out["would_fire"] is True and out["causes"] == [True]
    assert out["would_fire"] == rules.evaluate(defs["LB"], LB_REC, {}, engine)[0]


# ---------------------------------------------------------------- equivalence subset


@pytest.mark.parametrize("code", list(equivalence.REFERENCE))
def test_equivalence_on_the_first_p1_spec(code, defs, engine):
    pid = next(i for i in equivalence.spec_ids() if i.startswith(f"{code}-1-"))
    out = equivalence.compare_spec(pid, 10, defs, engine)
    assert out["draws"] == 10
    assert out["mismatches"] == []
    assert out["fired"][code] > 0  # the comparison saw the test fire


def test_equivalence_on_a_p8_spec(defs, engine):
    out = equivalence.compare_spec("LS-8-WS", 10, defs, engine)
    assert out["needs_data"]["LS"] == 10 and out["mismatches"] == []
