"""The weakness contract, run against whatever ANALYST_AGENT_WEAKNESSES selects, and
against the interim library when something else is selected.

The subjects come from the configured engines, so the supplied library is checked on
real simulations once the supplied engines are configured too:

    ANALYST_AGENT_WEAKNESSES=your_pkg.analyst:library \\
    ANALYST_AGENT_ENGINES=your_pkg.analyst:engines \\
    ANALYST_AGENT_CONTRACT_PLAN=path/to/plan.json \\
    uv run pytest tests/contract
"""

import dataclasses

import pytest

from analyst_agent.bootstrap import build_weaknesses
from analyst_agent.config import Settings
from analyst_agent.placeholders import PROTECTED_TERMS
from analyst_agent.weaknesses import PlanSubject

# The configured library first, then the built-in interim library if it is another.
LIBRARIES = tuple(dict.fromkeys((Settings.from_env().weaknesses, "interim")))


@pytest.fixture(scope="module", params=LIBRARIES)
def weaknesses(request, settings):
    return build_weaknesses(dataclasses.replace(settings, weaknesses=request.param))


@pytest.fixture(scope="module")
def subjects(engines, contract_plan, market):
    solution = engines.optimizer.optimize(contract_plan, "s-contract")
    base = engines.simulator.simulate(contract_plan, None, market)
    optimized = engines.simulator.simulate(contract_plan, solution, market)
    return (
        PlanSubject(subject="base", plan=contract_plan, solution=None, simulation=base),
        PlanSubject(
            subject="optimized", plan=contract_plan, solution=solution, simulation=optimized
        ),
    )


def test_the_library_names_its_version_and_has_rules(weaknesses):
    assert weaknesses.version and weaknesses.rules
    ids = [rule.weakness_id for rule in weaknesses.rules]
    assert len(ids) == len(set(ids))


def test_each_measure_belongs_to_its_rule(weaknesses, subjects):
    rules = {rule.weakness_id: rule.label for rule in weaknesses.rules}
    for subject in subjects:
        for measure in weaknesses.evaluate(subject):
            assert rules[measure.weakness_id] == measure.label


def test_both_plans_are_measured_the_same_way(weaknesses, subjects):
    base, optimized = (
        {m.weakness_id: m for m in weaknesses.evaluate(subject)} for subject in subjects
    )
    for weakness_id in base.keys() & optimized.keys():
        assert (base[weakness_id].unit, base[weakness_id].better) == (
            optimized[weakness_id].unit,
            optimized[weakness_id].better,
        )


def test_the_same_subject_gives_the_same_measures(weaknesses, subjects):
    for subject in subjects:
        assert weaknesses.evaluate(subject) == weaknesses.evaluate(subject)


def test_labels_leak_no_protected_term(weaknesses):
    for rule in weaknesses.rules:
        assert not any(term in rule.label.lower() for term in PROTECTED_TERMS), rule.label
