"""The comparison: code decides what was resolved, what remains and what is new."""

import pytest

from analyst_agent.contracts import RunRecord, WeaknessMeasure
from analyst_agent.weaknesses import (
    WeaknessLibrary,
    WeaknessLibraryError,
    compare_weaknesses,
    stub_weaknesses,
)


def measure(weakness_id, value, present, *, better="lower", unit="percent"):
    return WeaknessMeasure(
        weakness_id=weakness_id,
        label=weakness_id.replace("_", " ").capitalize(),
        rule_version="t",
        present=present,
        value=value,
        unit=unit,
        better=better,
    )


def record(run_id, subject, *measures):
    return RunRecord(
        run_id=run_id,
        kind="weakness",
        subject=subject,
        plan_id="p",
        input_hash="h",
        version="t",
        weaknesses=measures,
    )


def changes(base, optimized):
    result = compare_weaknesses(record("r1", "base", *base), record("r2", "optimized", *optimized))
    return {c.weakness_id: c for c in result}


def test_resolved_remaining_new_and_absent():
    found = changes(
        [
            measure("a", 0.30, True),
            measure("b", 0.30, True),
            measure("c", 0.0, False),
            measure("d", 0.01, False),
        ],
        [
            measure("a", 0.10, False),
            measure("b", 0.20, True),
            measure("c", 0.05, True),
            measure("d", 0.01, False),
        ],
    )
    assert {k: c.status for k, c in found.items()} == {
        "a": "resolved",
        "b": "remaining",
        "c": "new",
        "d": "absent",
    }
    assert found["a"].improvement == pytest.approx(0.20)
    assert found["b"].relative_improvement == pytest.approx(1 / 3)
    assert found["c"].improvement == pytest.approx(-0.05)
    assert found["c"].relative_improvement is None


def test_higher_is_better_counts_a_rise_as_an_improvement():
    found = changes(
        [measure("capacity", 0.40, True, better="higher")],
        [measure("capacity", 0.55, True, better="higher")],
    )
    assert found["capacity"].improvement == pytest.approx(0.15)


def test_a_weakness_found_on_one_plan_only_is_still_compared():
    found = changes([], [measure("e", 0.2, True)])
    assert found["e"].status == "new" and found["e"].base is None
    assert found["e"].improvement is None


def test_a_rule_that_measures_the_two_plans_differently_is_a_bug():
    with pytest.raises(ValueError, match="measured differently"):
        changes([measure("a", 0.3, True)], [measure("a", 3, True, unit="years")])


def test_the_library_rejects_duplicate_ids_and_mislabelled_measures():
    rules = stub_weaknesses().rules
    with pytest.raises(WeaknessLibraryError, match="duplicate"):
        WeaknessLibrary(version="t", rules=(rules[0], rules[0]))

    class Mislabelled:
        weakness_id, label = "x", "X"

        def evaluate(self, subject):
            return measure("y", 0.1, True)

    from analyst_agent.engines import StubEngine
    from analyst_agent.fixtures import job_loss_at_58
    from analyst_agent.placeholders import MARKET_SETS
    from analyst_agent.weaknesses import PlanSubject

    plan = job_loss_at_58()
    sim = StubEngine().simulate(plan, None, MARKET_SETS["loop-v0"])
    subject = PlanSubject(subject="base", plan=plan, solution=None, simulation=sim)
    with pytest.raises(WeaknessLibraryError, match="returned a measure for 'y'"):
        WeaknessLibrary(version="t", rules=(Mislabelled(),)).evaluate(subject)


def _a_subject():
    from analyst_agent.engines import StubEngine
    from analyst_agent.fixtures import job_loss_at_58
    from analyst_agent.placeholders import MARKET_SETS
    from analyst_agent.weaknesses import PlanSubject

    plan = job_loss_at_58()
    sim = StubEngine().simulate(plan, None, MARKET_SETS["loop-v0"])
    return PlanSubject(subject="base", plan=plan, solution=None, simulation=sim)


def _worded(**text):
    """A rule whose measure carries a text built from ``text``."""
    from analyst_agent.contracts import WeaknessText

    class Worded:
        weakness_id, label = "worded", "Worded"

        def evaluate(self, subject):
            m = measure("worded", 0.1, True)
            return m.model_copy(update={"text": WeaknessText(**text)})

    return WeaknessLibrary(version="t", rules=(Worded(),))


@pytest.mark.parametrize(
    "text",
    [
        {"meaning": "It has grown since 2020."},
        {"meaning": "It depends on the seed."},
        {"meaning": "It is {value} now and {value} later."},
        {"meaning": "It is a share.", "same": "It moved by 3 points."},
        {"meaning": "It is a share.", "requires": (("savings", "the calibration"),)},
        # A number or fraction in words, a stray placeholder.
        {"meaning": "It counts once the share passes one third of the savings."},
        {"meaning": "Present when it reaches seven percent or more."},
        {"meaning": "It counts once the share passes half the savings."},
        {"meaning": "It is a share of {savings}."},
        {"meaning": "It is a share.", "turned": "It is {value} now."},
        # A required group that is empty, a blank phrase, or words the text never says.
        {"meaning": "It is a share.", "requires": ((),)},
        {"meaning": "It is a share.", "requires": (("  ",),)},
        {"meaning": "It is a share.", "requires": (("savings",),)},
    ],
)
def test_the_library_refuses_a_text_with_a_figure_or_a_protected_term(text):
    with pytest.raises(WeaknessLibraryError, match="worded"):
        _worded(**text).evaluate(_a_subject())


@pytest.mark.parametrize(
    "text",
    [
        {"meaning": "It is one minus the probability of success."},
        {"meaning": "It is a share of savings.", "requires": (("savings",),)},
        {
            "meaning": "It is a share.",
            "same": "Both keep the same savings.",
            "requires": (("savings",),),
        },
        {"meaning": "It is a share.", "turned": "It is {status} now."},
    ],
)
def test_the_library_takes_a_text_whose_words_it_says(text):
    (found,) = _worded(**text).evaluate(_a_subject())
    assert found.text.meaning == text["meaning"]


def test_the_library_refuses_options_and_reasons_with_a_figure_or_a_repeated_id():
    from analyst_agent.contracts import DroppedOption, WeaknessOption

    one = WeaknessOption(option_id="a", text="an annuity")
    for bad in (
        {"options": (one, one)},
        {"options": (WeaknessOption(option_id="b", text="work to 70"),)},
        {"dropped_options": (DroppedOption(option_id="c", reason="claimed at 62"),)},
    ):
        with pytest.raises(WeaknessLibraryError, match="worded"):
            _worded(meaning="It is a share.", **bad).evaluate(_a_subject())
    (found,) = _worded(meaning="It is {value} of savings.", options=(one,)).evaluate(_a_subject())
    assert found.text.options == (one,)
