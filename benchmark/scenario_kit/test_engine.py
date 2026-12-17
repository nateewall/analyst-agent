"""Checks for the engine interface and the mccheck_lite adapter. Run with:
python3 -m pytest benchmark/scenario_kit -q
"""

import pytest

from benchmark.mccheck_lite import signatures
from benchmark.mccheck_lite.project import Options, project, success_probability
from benchmark.mccheck_lite.test_shortfall import BASE, SHORT
from benchmark.scenario_kit.engine import (
    DEFAULT_ENGINE,
    ENV_VAR,
    FIX_KINDS,
    CannotRepresent,
    Evaluation,
    Fix,
    load_engine,
)
from benchmark.scenario_kit.engines.mccheck_lite import MccheckLiteEngine, make_engine


class FakeEngine:
    """A tiny engine for load_engine tests: every record runs short by 1,000 in 2030."""

    name = "fake"
    version = "0"
    fields_read = frozenset({"birth_year"})

    def evaluate(self, record, fix=None):
        return Evaluation(
            rows=[], shortfall=1000.0, depletion_year=2030, end_balances={}, engine="fake 0"
        )

    def success_probability(self, record):
        return 0.5


def make_fake_engine():
    return FakeEngine()


def make_not_an_engine():
    return object()


def make_failing_engine():
    raise RuntimeError("no licence for the full engine")


NOT_A_FACTORY = 3


@pytest.fixture(scope="module")
def engine():
    return make_engine()


def first_retired_year(ev):
    return min(r["year"] for r in ev.rows if not r["working"])


def first_ss_year(ev):
    return min(r["year"] for r in ev.rows if r["ss"] > 0)


def test_fix_kinds_match_the_design():
    assert FIX_KINDS == {
        "extra_taxable_saving",
        "retire_later",
        "spend_override",
        "claim_age",
        "extra_pretax_deferral",
        "switch_to_roth",
        "annuity_income",
    }


def test_base_evaluation_matches_the_projection(engine):
    res = project(SHORT)
    ev = engine.evaluate(SHORT)
    assert ev.rows == res.rows
    assert ev.shortfall == res.shortfall > 0
    assert ev.depletion_year == signatures.depletion_year(res, SHORT["planning_year"])
    assert ev.depletion_year is not None and ev.depletion_year < SHORT["planning_year"]
    assert set(ev.end_balances) == {"pre", "roth", "taxable", "hsa", "inherited"}
    assert ev.engine == "mccheck_lite 1"
    assert engine.success_probability(SHORT) == success_probability(res)
    lasts = engine.evaluate(BASE)
    assert lasts.depletion_year is None
    assert lasts.end_balances == project(BASE).end_balances
    assert sum(lasts.end_balances.values()) > 0


def test_fields_read_are_the_projection_fields(engine):
    assert engine.fields_read == frozenset(signatures.PROJECTION_FIELDS)


# Each fix kind, the Options it must map to, and the direction it must move SHORT's projection.
FIXES = [
    (Fix("extra_taxable_saving", 10000), Options(extra_taxable_saving=10000)),
    (Fix("retire_later", 2), Options(retire_later=2)),
    (Fix("spend_override", 60000), Options(spend_override=60000)),
    (Fix("claim_age", 70), Options(claim_age=70.0)),
    (Fix("extra_pretax_deferral", 5000), Options(extra_pretax_deferral=5000)),
    (Fix("switch_to_roth"), Options(switch_to_roth=True)),
    (Fix("annuity_income", 20000, 2059), Options(annuity_income=20000, annuity_year=2059)),
]


def test_every_fix_kind_is_covered():
    assert {f.kind for f, _ in FIXES} == FIX_KINDS


@pytest.mark.parametrize("fix, opt", FIXES, ids=[f.kind for f, _ in FIXES])
def test_each_fix_maps_to_its_option(engine, fix, opt):
    assert engine.options(SHORT, fix) == opt
    ev = engine.evaluate(SHORT, fix)
    res = project(SHORT, opt)
    assert ev.rows == res.rows and ev.shortfall == res.shortfall
    assert ev.end_balances == res.end_balances


@pytest.mark.parametrize("fix, opt", FIXES, ids=[f.kind for f, _ in FIXES])
def test_each_fix_eases_the_shortfall(engine, fix, opt):
    assert engine.evaluate(SHORT, fix).shortfall < engine.evaluate(SHORT).shortfall


def test_fixes_move_the_rows_the_expected_way(engine):
    base = engine.evaluate(SHORT)
    assert first_retired_year(base) == 2059
    assert first_retired_year(engine.evaluate(SHORT, Fix("retire_later", 2))) == 2061
    late = engine.evaluate(SHORT, Fix("claim_age", 70))
    assert first_ss_year(base) == 2058 and first_ss_year(late) == 2061
    assert late.rows[-1]["ss"] > base.rows[-1]["ss"]
    saver = engine.evaluate(SHORT, Fix("extra_taxable_saving", 10000))
    assert saver.rows[0]["c_tax"] == base.rows[0]["c_tax"] + 10000
    pretax = engine.evaluate(SHORT, Fix("extra_pretax_deferral", 5000))
    assert pretax.rows[0]["c_pre"] == base.rows[0]["c_pre"] + 5000
    roth = engine.evaluate(SHORT, Fix("switch_to_roth", 123))  # amount ignored
    assert roth.rows[0]["c_pre"] == 0 and roth.rows[0]["c_roth"] == base.rows[0]["c_pre"]
    annuity = engine.evaluate(SHORT, Fix("annuity_income", 20000, 2059))
    paid = {r["year"]: r["annuity"] for r in annuity.rows}
    assert paid[2058] == 0 and paid[2059] > 0 and paid[2070] == paid[2059]
    spend = engine.evaluate(SHORT, Fix("spend_override", 60000))
    assert spend.depletion_year is None and spend.end_balances["taxable"] > 0


def test_unknown_or_unrepresentable_fixes_raise(engine):
    with pytest.raises(CannotRepresent, match="roth_conversion"):
        engine.evaluate(SHORT, Fix("roth_conversion", 50000))
    with pytest.raises(CannotRepresent, match="whole years"):
        engine.evaluate(SHORT, Fix("retire_later", 1.5))
    with pytest.raises(CannotRepresent, match="purchase year"):
        engine.evaluate(SHORT, Fix("annuity_income", 20000))
    with pytest.raises(CannotRepresent, match="purchase year"):
        engine.evaluate(SHORT, Fix("annuity_income", 20000, SHORT["planning_year"] + 1))


def test_records_the_projection_cannot_read_raise(engine):
    with pytest.raises(CannotRepresent, match="salary"):
        engine.evaluate({**SHORT, "salary": None})
    with pytest.raises(CannotRepresent, match="spouse_birth_year"):
        engine.evaluate({**SHORT, "filing_status": "married"})
    with pytest.raises(CannotRepresent, match="expenses"):
        engine.evaluate({k: v for k, v in SHORT.items() if k != "expenses"}, Fix("claim_age", 70))


def test_evaluations_are_deterministic():
    a, b = make_engine(), make_engine()
    fix = Fix("extra_taxable_saving", 4000)
    assert a.evaluate(SHORT) == b.evaluate(SHORT)
    assert a.evaluate(SHORT, fix) == a.evaluate(SHORT, fix) == b.evaluate(SHORT, fix)
    assert a.success_probability(SHORT) == b.success_probability(SHORT)


def test_base_evaluations_are_cached_per_record():
    e = MccheckLiteEngine(cache_size=2)
    first = e.evaluate(SHORT)
    assert e.evaluate(dict(SHORT)) is first  # same items, same entry
    assert e.evaluate({**SHORT, "salary": 100000.0}) is not first  # 1 and 1.0 kept apart
    e.evaluate(BASE)  # third record evicts SHORT's entry
    again = e.evaluate(SHORT)
    assert again is not first and again == first
    assert e.evaluate(SHORT, Fix("retire_later", 0)) is not again  # fixes are not cached


def test_load_engine_defaults_to_mccheck_lite(monkeypatch):
    monkeypatch.delenv(ENV_VAR, raising=False)
    assert isinstance(load_engine(), MccheckLiteEngine)
    assert isinstance(load_engine(DEFAULT_ENGINE), MccheckLiteEngine)


def test_load_engine_reads_the_environment(monkeypatch):
    monkeypatch.setenv(ENV_VAR, "benchmark.scenario_kit.test_engine:make_fake_engine")
    e = load_engine()
    assert e.name == "fake" and e.evaluate(SHORT).depletion_year == 2030
    # an explicit spec wins over the environment
    assert isinstance(load_engine(DEFAULT_ENGINE), MccheckLiteEngine)


@pytest.mark.parametrize(
    "spec, message",
    [
        ("benchmark.scenario_kit.test_engine", "expected an import string"),
        ("benchmark.scenario_kit.test_engine:", "expected an import string"),
        (":make_fake_engine", "expected an import string"),
        ("a:b:c", "expected an import string"),
        ("benchmark.no_such_module:make_engine", "cannot import module"),
        ("benchmark.scenario_kit.test_engine:no_such_factory", "has no attribute"),
        ("benchmark.scenario_kit.test_engine:NOT_A_FACTORY", "is not callable"),
        ("benchmark.scenario_kit.test_engine:make_not_an_engine", "lacks name"),
    ],
)
def test_load_engine_explains_bad_strings(monkeypatch, spec, message):
    monkeypatch.setenv(ENV_VAR, spec)
    with pytest.raises(ValueError, match=message) as err:
        load_engine()
    assert ENV_VAR in str(err.value) and spec in str(err.value)


def test_load_engine_rejects_an_empty_spec(monkeypatch):
    monkeypatch.setenv(ENV_VAR, "benchmark.scenario_kit.test_engine:make_fake_engine")
    for spec in ("", "   "):
        with pytest.raises(ValueError, match="expected an import string"):
            load_engine(spec)
    # an empty environment variable counts as unset
    monkeypatch.setenv(ENV_VAR, "  ")
    assert isinstance(load_engine(), MccheckLiteEngine)


@pytest.mark.parametrize(
    "source, message",
    [
        ("def make(:\n", "SyntaxError"),
        ("raise RuntimeError('broken at import')\n", "RuntimeError: broken at import"),
        ("import no_such_dependency_xyz\n", "ModuleNotFoundError"),
    ],
)
def test_load_engine_wraps_import_time_errors(tmp_path, monkeypatch, source, message):
    name = f"engine_mod_{abs(hash(source))}"
    (tmp_path / f"{name}.py").write_text(source)
    monkeypatch.syspath_prepend(str(tmp_path))
    with pytest.raises(ValueError, match="cannot import module") as err:
        load_engine(f"{name}:make")
    assert message in str(err.value) and name in str(err.value)


def test_load_engine_wraps_factory_errors():
    with pytest.raises(ValueError, match=r"make_failing_engine\(\) raised RuntimeError: no lic"):
        load_engine("benchmark.scenario_kit.test_engine:make_failing_engine")


def test_annuity_fix_on_a_record_without_planning_year_cannot_be_represented(engine):
    fix = Fix("annuity_income", 20000, 2050)
    for rec in (
        {**SHORT, "planning_year": None},
        {k: v for k, v in SHORT.items() if k != "planning_year"},
    ):
        with pytest.raises(CannotRepresent, match="planning_year"):
            engine.evaluate(rec, fix)
    with pytest.raises(CannotRepresent, match="planning_year"):
        engine.options({k: v for k, v in SHORT.items() if k != "planning_year"}, fix)
    with pytest.raises(CannotRepresent, match="whole purchase year"):
        engine.evaluate(SHORT, Fix("annuity_income", 20000, 2050.5))
    assert engine.evaluate(SHORT, fix).engine == "mccheck_lite 1"
