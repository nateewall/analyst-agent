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


def test_a_measures_text_holds_no_figure_or_protected_term(weaknesses, subjects):
    # A library may give a measure words (contract 0.3.0); they never carry a figure or a
    # protected term, so no line can reach a claim through them.
    for subject in subjects:
        for measure in weaknesses.evaluate(subject):
            text = measure.text
            if text is None:
                continue
            parts = [text.meaning, text.same or "", text.turned or ""]
            parts += [phrase for group in text.requires for phrase in group]
            parts += [o.text for o in text.options] + [d.reason for d in text.dropped_options]
            for part in parts:
                assert not any(ch.isdigit() for ch in part), part
                assert not any(term in part.lower() for term in PROTECTED_TERMS), part
            assert text.meaning.count("{value}") <= 1
            ids = [o.option_id for o in text.options]
            assert len(ids) == len(set(ids))


def test_a_measures_words_pass_the_guard_in_their_claim(weaknesses, subjects):
    # Words the guard would block are left out of the packet (`library_words_fit`); a
    # configured library's words should never need to be, whatever the status.
    from analyst_agent.contracts import MetricChange, RunRecord
    from analyst_agent.explain.claims import library_words_fit
    from analyst_agent.placeholders import METRICS, PRIMARY_METRIC
    from analyst_agent.weaknesses import compare_weaknesses

    def found(subject):
        return RunRecord(
            run_id=f"w-{subject.subject}",
            kind="weakness",
            subject=subject.subject,
            plan_id="contract",
            input_hash="h",
            version="t",
            weaknesses=weaknesses.evaluate(subject),
        )

    base, optimized = subjects
    spec = METRICS[PRIMARY_METRIC]
    before = base.simulation.metrics[PRIMARY_METRIC]
    after = optimized.simulation.metrics[PRIMARY_METRIC]
    sign = 1 if spec.better == "higher" else -1
    headline = MetricChange(
        metric=PRIMARY_METRIC,
        label=spec.label,
        unit=spec.unit,
        better=spec.better,
        base=before,
        optimized=after,
        improvement=round(sign * (after - before), 6),
        base_run_id="s-base",
        optimized_run_id="s-optimized",
    )
    for change in compare_weaknesses(found(base), found(optimized)):
        # A weakness absent on both plans has no claim; its words are tried as if the
        # plans had it.
        statuses = {change.status} - {"absent"}
        if change.base is not None and change.optimized is not None:
            statuses |= {"resolved", "remaining"}
        for status in statuses:
            said = change.model_copy(update={"status": status})
            assert library_words_fit(said, headline), (change.weakness_id, status)
