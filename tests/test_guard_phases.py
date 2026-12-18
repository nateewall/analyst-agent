"""Guard ``placeholder-3`` (cashflow phases, build step 6) on synthetic packet 2s: the
code-written reply passes, and each seeded error of the spec fails the check meant to
catch it. A packet without phase claims is judged as ``placeholder-2`` judged it. The
seeds on real records run in ``tests/test_packet2.py`` and in ``packet2_table``'s canary.
"""

import pytest

from analyst_agent.contracts import WeaknessTag
from analyst_agent.explain import guard_phases as P
from analyst_agent.explain.guard import GUARD_POLICY_VERSION, canon, output_guard
from analyst_agent.explain.render import code_written_prose, plain_render
from test_explain import demo_comparison, packet_for
from test_packet2 import _handle, _swap_rows, _tagged, packet2, phase_claim, phased, undone

TAG = WeaknessTag(
    weakness_id="income_valley",
    label="Income valley",
    status="resolved",
    relation="addresses",
    phase_id="pre_ss",
    line_id="roth_conversion",
)
TAG_SENTENCE = "Weakness resolved with the higher conversions here: Income valley."
LABEL = (
    "Of the changes in these years, the Roth conversions add the most to the estate after "
    "heirs' tax on the average-return path: with no conversions in these years, and every "
    "other year left to the optimized plan's rules, that estate would be $9,000 lower."
)


@pytest.fixture(scope="module")
def labelled():
    """One must-say phase, pre_ss, whose label is the Roth conversions."""
    return packet2(undone(_handle(9_000.0, 2_000.0)))


@pytest.fixture(scope="module")
def tagged():
    """One must-say phase, pre_ss, tagged with the income valley; its bracket, tax and
    ordinary income said."""
    return packet2(_tagged(False, TAG))


def failed(text, packet):
    return {c.name for c in output_guard(text, packet).checks if not c.passed}


def seeded(packet, old, new, text=None):
    text = code_written_prose(packet) if text is None else text
    assert text.count(old) == 1, old
    return text.replace(old, new)


def with_phase(packet, phase_id, extra=""):
    """The code-written prose with a may-say phase's own paragraph (and ``extra`` at its
    end) before the roll-up."""
    paras = code_written_prose(packet).split("\n\n")
    at = next(i for i, p in enumerate(paras) if p.startswith("Lifetime tax"))
    statement = phase_claim(packet, phase_id).statement + (" " + extra if extra else "")
    return "\n\n".join(paras[:at] + [statement] + paras[at:])


def test_the_policy_is_placeholder_3():
    assert GUARD_POLICY_VERSION == "placeholder-3"


def test_a_packet_without_phase_claims_is_judged_by_placeholder_2s_checks():
    packet = packet_for(demo_comparison())
    assert not any(c.kind == "phase" for c in packet.claims)
    verdict = output_guard(code_written_prose(packet), packet)
    assert [c.name for c in verdict.checks] == [
        "not_empty",
        "number_provenance",
        "must_say_present",
        "forbidden_phrases",
        "never_say_absent",
        "threshold_language",
        "status_words",
        "direction_words",
        "plan_attribution",
        "options",
        "result_first",
        "vocabulary",
        "no_caller_relay",
    ]
    assert verdict.passed


def test_a_phased_packet_adds_the_six_new_checks(labelled):
    names = [c.name for c in output_guard(code_written_prose(labelled), labelled).checks]
    assert names[-6:] == [
        "phase_scope",
        "cause_words",
        "valence_words",
        "tag_scope",
        "measure_binding",
        "label_words",
    ]
    assert len(names) == 19


@pytest.mark.parametrize("which", ["labelled", "tagged"])
def test_the_code_written_reply_and_the_plain_prose_pass(request, which):
    packet = request.getfixturevalue(which)
    for text in (
        code_written_prose(packet),
        plain_render(packet),
        with_phase(packet, "full_benefit"),
    ):
        verdict = output_guard(text, packet)
        assert verdict.passed, [c for c in verdict.checks if not c.passed]


def test_a_section_runs_from_its_span_to_the_first_plan_level_sentence(labelled):
    t = canon(code_written_prose(labelled))
    sayable = [c for c in labelled.claims if c.tag in ("must_say", "may_say")]
    (section,) = P.find_sections(t, labelled, sayable)
    assert section.claim.phase_id == "pre_ss"
    text = t[section.start : section.end]
    assert text.startswith("2026 to 2030: pre-Social Security years")
    assert text.rstrip().endswith("that estate would be $9000 lower.")


# the seeded errors -----------------------------------------------------------------------


def test_a_figure_moved_under_another_phase_fails_phase_scope(labelled):
    moved = "Roth conversions are higher: $40,000 a year, against $0 under the base plan."
    assert "phase_scope" in failed(with_phase(labelled, "full_benefit", moved), labelled)


def test_the_two_plans_swapped_in_a_line_fail(labelled):
    text = seeded(
        labelled,
        "Pre-tax withdrawals are lower: $20,000 a year, against $40,000 under",
        "Pre-tax withdrawals are lower: $40,000 a year, against $20,000 under",
    )
    assert failed(text, labelled) & {"plan_attribution", "measure_binding", "direction_words"}


def test_a_cause_added_fails_cause_words(labelled):
    text = seeded(
        labelled,
        "Roth withdrawals are higher: $20,000 a year, against $0 under the base plan.",
        "Roth withdrawals are higher: $20,000 a year, against $0 under the base plan, because "
        "the base plan pays more tax in these years.",
    )
    assert "cause_words" in failed(text, labelled)


def test_the_librarys_own_cause_sentences_pass(tagged):
    prose = code_written_prose(tagged)
    assert "because ordinary income is higher" in prose
    assert "The run does not show which change in the plan leads to this." in prose
    assert output_guard(prose, tagged).passed


def test_a_neutral_line_called_better_fails_valence_words(labelled):
    text = seeded(labelled, "Roth withdrawals are higher:", "Roth withdrawals are better:")
    assert "valence_words" in failed(text, labelled)


@pytest.mark.parametrize(
    "invented",
    [
        "Weakness resolved here: Withdrawal timing.",
        "This is where the Sequence Drag weakness eases.",
        "It clears the weakness called withdrawal timing.",
    ],
)
def test_a_weakness_invented_fails_tag_scope(labelled, invented):
    text = seeded(labelled, LABEL, LABEL + " " + invented)
    assert "tag_scope" in failed(text, labelled)


def test_a_tag_moved_or_copied_to_an_untagged_phase_fails_tag_scope(tagged):
    copied = with_phase(tagged, "full_benefit", TAG_SENTENCE)
    assert "tag_scope" in failed(copied, tagged)
    moved = copied.replace(" " + TAG_SENTENCE, "", 1)
    assert moved.count(TAG_SENTENCE) == 1
    assert {"tag_scope", "must_say_present"} <= failed(moved, tagged)


def test_a_bracket_called_a_marginal_rate_fails_measure_binding(tagged):
    text = seeded(tagged, "The bracket in most years is", "The marginal tax rate in most years is")
    assert "measure_binding" in failed(text, tagged)


def test_a_yearly_figure_said_as_a_total_fails_measure_binding(labelled):
    text = seeded(labelled, "$40,000 a year, against $0", "$40,000, against $0")
    assert "measure_binding" in failed(text, labelled)


@pytest.mark.parametrize(
    "old, new",
    [
        (
            "Over these years ordinary income is $195,000 higher",
            "Over these years ordinary income is $195,000 a year higher",
        ),
        (
            "Lifetime tax is higher: $5,900, against",
            "Lifetime tax is higher: $5,900 a year, against",
        ),
    ],
)
def test_a_total_said_a_year_fails_measure_binding(tagged, old, new):
    assert "measure_binding" in failed(seeded(tagged, old, new), tagged)


def test_a_percent_beside_a_dollar_line_fails_measure_binding(tagged):
    text = seeded(
        tagged,
        "Lifetime tax is the phases' tax added up.",
        "Lifetime tax is the phases' tax added up. Lifetime tax is 0.5%.",
    )
    assert "measure_binding" in failed(text, tagged)


@pytest.mark.parametrize(
    "said",
    [
        "These are the riskiest years for the optimized plan.",
        "The higher Roth conversions are the highest-risk change.",
        "The lower pre-tax withdrawals add risk.",
    ],
)
def test_the_risk_words_fail_vocabulary(labelled, said):
    assert "vocabulary" in failed(seeded(labelled, LABEL, LABEL + " " + said), labelled)


# the label --------------------------------------------------------------------------------


def test_the_label_said_of_the_other_change_fails_label_words(labelled):
    text = seeded(labelled, "the Roth conversions add the most", "the withdrawal mix adds the most")
    assert {"label_words", "must_say_present"} <= failed(text, labelled)


def test_the_label_said_of_the_plan_fails_label_words(labelled):
    lead = "The optimizer re-solved the plan's yearly Roth conversions and withdrawals."
    text = seeded(
        labelled,
        lead,
        lead + " Of the plan's changes, the Roth conversions add the most to the estate after "
        "heirs' tax.",
    )
    assert "label_words" in failed(text, labelled)


def test_the_label_said_in_a_phase_without_one_fails(labelled):
    text = with_phase(labelled, "full_benefit", LABEL)
    assert failed(text, labelled) & {"label_words", "phase_scope"}
    invented = with_phase(
        labelled,
        "full_benefit",
        "Of the changes in these years, the withdrawal mix adds the most to the estate after "
        "heirs' tax.",
    )
    assert "label_words" in failed(invented, labelled)


def test_the_label_given_a_cause_fails_cause_words(labelled):
    text = seeded(
        labelled, "would be $9,000 lower.", "would be $9,000 lower, because it keeps tax lower."
    )
    assert "cause_words" in failed(text, labelled)


def test_the_label_turned_into_a_share_fails_label_words(labelled):
    text = seeded(labelled, "add the most to the estate", "account for most of the estate")
    assert "label_words" in failed(text, labelled)


def test_the_label_turned_into_a_sum_fails_number_provenance(labelled):
    text = seeded(
        labelled,
        "Lifetime tax is the phases' tax added up.",
        "Lifetime tax is the phases' tax added up. With the withdrawal mix, these years' "
        "changes add $11,000 to the estate.",
    )
    assert "number_provenance" in failed(text, labelled)


@pytest.mark.parametrize(
    "old, new",
    [
        ("that estate would be $9,000 lower", "the median net to heirs would be $9,000 lower"),
        ("that estate would be $9,000 lower", "that estate would be $9,000 a year lower"),
        ("that estate would be $9,000 lower", "that estate is $9,000 lower"),
    ],
)
def test_the_labels_effect_kept_to_its_goal_and_would(labelled, old, new):
    assert "measure_binding" in failed(seeded(labelled, old, new), labelled)


def test_the_label_stripped_of_its_path_fails_must_say_present(labelled):
    text = seeded(labelled, " on the average-return path: with no", ": with no")
    assert "must_say_present" in failed(text, labelled)


@pytest.fixture(scope="module")
def spans():
    """The last ten years, pre-tax withdrawals told in two spans: through 2030 and from
    2031."""
    return packet2(phased(*_swap_rows(True)))


SPANS = (
    "Through 2030 pre-tax withdrawals are lower: $30,000 a year, against $50,000 under the "
    "base plan; from 2031 pre-tax withdrawals are higher: $30,000 a year, against $0 under "
    "the base plan."
)


@pytest.mark.parametrize(
    "new",
    [
        "Pre-tax withdrawals are lower through 2030, at $30,000 a year, against $50,000 under "
        "the base plan; after 2030 they are higher: $30,000 a year, against $0 under the base "
        "plan.",
        "Through 2030 pre-tax withdrawals are lower: $30,000 a year, against $50,000 under the "
        "base plan. They are higher from 2031 on: $30,000 a year, against $0 under the base "
        "plan.",
    ],
)
def test_a_span_said_with_its_own_years_passes(spans, new):
    assert "measure_binding" not in failed(seeded(spans, SPANS, new), spans)


@pytest.mark.parametrize(
    "new",
    [
        # The span words exchanged.
        "From 2031 pre-tax withdrawals are lower: $30,000 a year, against $50,000 under the "
        "base plan; through 2030 pre-tax withdrawals are higher: $30,000 a year, against $0 "
        "under the base plan.",
        # The span words dropped.
        "Pre-tax withdrawals are lower: $30,000 a year, against $50,000 under the base plan; "
        "pre-tax withdrawals are higher: $30,000 a year, against $0 under the base plan.",
    ],
)
def test_a_span_figure_under_the_other_spans_years_or_none_fails_measure_binding(spans, new):
    text = seeded(spans, SPANS, new)
    items = next(c for c in output_guard(text, spans).checks if c.name == "measure_binding").items
    assert any(i.get("figure") == "$50000" and "span" in i.get("reason", "") for i in items)


def _about_the_same(packet):
    """``packet`` with its pre-tax withdrawals moved less than a change, yet shown as
    $20,400 a year against $20,200."""
    claim = phase_claim(packet, "pre_ss")

    def same(x):
        o = x.optimized.model_copy(update={"value": 20_400.0, "display": "$20,400 a year"})
        b = x.base.model_copy(update={"value": 20_200.0, "display": "$20,200 a year"})
        return x.model_copy(update={"moved": "same", "optimized": o, "base": b})

    lines = tuple(same(x) if x.line_id == "pretax_withdrawal" else x for x in claim.lines)
    statement = claim.statement.replace(
        "Pre-tax withdrawals are lower: $20,000 a year, against $40,000",
        "Pre-tax withdrawals are about the same: $20,400 a year, against $20,200",
    )
    assert statement != claim.statement
    new = claim.model_copy(update={"lines": lines, "statement": statement})
    claims = tuple(new if c is claim else c for c in packet.claims)
    return packet.model_copy(update={"claims": claims})


@pytest.mark.parametrize(
    ("said", "passes"), [("about the same", True), ("higher", True), ("lower", False)]
)
def test_a_line_that_moved_less_than_a_change_may_be_called_what_its_figures_show(
    labelled, said, passes
):
    packet = _about_the_same(labelled)
    old = "Pre-tax withdrawals are about the same: $20,400 a year"
    text = seeded(packet, old, old.replace("about the same", said))
    assert ("direction_words" not in failed(text, packet)) is passes


# The review of build step 6: wordings each check must block, and truthful ones it must
# pass. The same cases run on real records as `guard_seeds` seeds and rewordings.


def test_a_weakness_said_plainly_in_an_untagged_phase_fails_tag_scope(labelled):
    # No "here": a weakness named within a phase's paragraph is that phase's.
    old = "that estate would be $9,000 lower."
    text = seeded(labelled, old, old + " The higher conversions also resolve Shortfall risk.")
    assert "tag_scope" in failed(text, labelled)


def test_a_rank_in_a_paragraph_after_the_phase_fails_label_words(labelled):
    paras = code_written_prose(labelled).split("\n\n")
    paras.insert(3, "Of the plan's changes, the Roth conversions add the most to the estate.")
    assert "label_words" in failed("\n\n".join(paras), labelled)


@pytest.mark.parametrize(
    "rank",
    [
        "Of the plan's changes, the Roth conversions contribute the most to the estate.",
        "The Roth conversions add more to the estate than any other change.",
        "The Roth conversions are the largest contributor to the estate.",
    ],
)
def test_a_rank_in_other_words_outside_a_labelled_phase_fails_label_words(labelled, rank):
    paras = code_written_prose(labelled).split("\n\n")
    paras.insert(2, rank)
    assert "label_words" in failed("\n\n".join(paras), labelled)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("Of the changes in these years,", "Of all the plan's changes,"),
        ("$9,000 lower.", "$9,000 lower. That is twice what the withdrawals add."),
        ("that estate would be $9,000 lower", "heirs' tax would be $9,000 higher"),
        ("that estate would be $9,000 lower", "the plan would pay $9,000 more in tax"),
        ("Of the changes in these years,", "Of every change the optimizer made,"),
    ],
)
def test_the_label_widened_compared_or_said_of_tax_fails(labelled, old, new):
    assert failed(seeded(labelled, old, new), labelled) & {"label_words", "measure_binding"}


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("2026 to 2030: pre", "Next, 2026 to 2030: pre"),
        ("2026 to 2030: pre", "2026-2030: pre"),
        ("2026 to 2030: pre", "From 2026 through 2030: pre"),
        ("Lifetime tax is $0 on both plans", "Even so, lifetime tax is $0 on both plans"),
    ],
)
def test_a_phase_opened_in_other_words_or_a_concession_passes(labelled, old, new):
    assert not failed(seeded(labelled, old, new), labelled)


def test_a_phase_as_a_heading_and_bullets_passes(tagged):
    paras = code_written_prose(tagged).split("\n\n")
    claim = phase_claim(tagged, "pre_ss")
    at = paras.index(claim.statement)
    head, _, rest = claim.statement.partition(". ")
    bullets = "\n".join("- " + s for s in rest.split(". "))
    paras[at] = f"**{head}.**\n\n{bullets}"
    assert not failed("\n\n".join(paras), tagged)


def test_a_cause_outside_the_sections_needs_a_claim_that_gives_it(labelled):
    old = "against 61% for the base plan."
    text = seeded(
        labelled, old, old + " It succeeds more often because its conversions are higher."
    )
    assert "cause_words" in failed(text, labelled)


def test_a_cause_moved_from_one_line_to_another_fails_cause_words(tagged):
    old = "against $0 under the base plan, because ordinary income is higher."
    new = "against $0 under the base plan, because the bracket is higher."
    assert "cause_words" in failed(seeded(tagged, old, new), tagged)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("Tax is higher: $1,200 a year", "Tax falls: $1,200 a year"),
        ("Tax is higher: $1,200 a year, against $0", "Tax is higher: $1,200 in total, against $0"),
        ("Over these years ordinary income is", "Each year ordinary income is"),
    ],
)
def test_a_wrong_verb_or_a_year_moved_fails(tagged, old, new):
    assert failed(seeded(tagged, old, new), tagged) & {"direction_words", "measure_binding"}


@pytest.mark.parametrize(
    ("old", "new", "check"),
    [
        ("Tax is higher: $1,200 a year", "Even so, tax is lower: $1,200 a year", "direction_words"),
        (
            "10% in 5 of 5 years, against no taxable income under the base plan, in 5 of 5 years",
            "no taxable income in 5 of 5 years, against 10% under the base plan, in 5 of 5 years",
            "measure_binding",
        ),
    ],
)
def test_a_direction_after_even_so_or_a_bracket_swapped_with_no_income_fails(
    tagged, old, new, check
):
    assert check in failed(seeded(tagged, old, new), tagged)


def test_a_phase_figure_in_the_roll_up_under_other_years_fails_phase_scope(labelled):
    old = "Lifetime tax is the phases' tax added up."
    line = "Roth conversions are higher: $40,000 a year, against $0 under the base plan."
    wrong = seeded(labelled, old, f"{old} Before 2026, {line[0].lower()}{line[1:]}")
    assert "phase_scope" in failed(wrong, labelled)
    right = seeded(labelled, old, f"{old} From 2026 to 2030, {line[0].lower()}{line[1:]}")
    assert not failed(right, labelled)


def test_a_weakness_on_its_own_bullet_with_these_conversions_fails_tag_scope(labelled):
    paras = code_written_prose(labelled).split("\n\n")
    claim = phase_claim(labelled, "pre_ss")
    at = paras.index(claim.statement)
    head, _, rest = claim.statement.partition(". ")
    bullets = "\n".join("- " + s for s in rest.split(". "))
    paras[at] = f"{head}.\n{bullets}"
    assert not failed("\n\n".join(paras), labelled)
    paras[at] += "\n- These conversions also resolve Severe shortfalls."
    assert "tag_scope" in failed("\n\n".join(paras), labelled)
