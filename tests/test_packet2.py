"""Packet 2 (build step 5): the phase claims, the roll-up, what reads worse or larger,
the weakness closings, the phase table and the code-written reply. Built and measured
beside packet 1 at build step 5; the harness serves packet 2 since build step 6.

Most tests copy a synthetic phase set (from `tests/test_phases.py`) onto the stub demo
comparison. The last ones run benchmark records through the harness with the Owl engines
(skipped unless owlplanner is installed) and check the spec's worked example.
"""

import re
import sys
from pathlib import Path

import pytest

from analyst_agent.contracts import (
    Link,
    MeasureSide,
    PathEvidence,
    PathRow,
    PhasePlace,
    SpendingNeed,
    WeaknessPlacement,
    WeaknessTag,
)
from analyst_agent.contracts.claims import Line
from analyst_agent.explain.guard import THRESHOLD_LANGUAGE, output_guard
from analyst_agent.explain.packet2 import OWL_REPLAY, PACKET2_VERSION, build_packet2
from analyst_agent.explain.render import code_written_prose, code_written_reply
from analyst_agent.explain.table import phase_table
from analyst_agent.placeholders import PROTECTED_TERMS
from test_explain import demo_comparison, measure, optimization, packet_for, with_weaknesses
from test_phases import NEED, _build, _converting, _rmd_set, plan, steps

# The review table's scan is imported from the benchmark package at the repo root.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

NO_CAUSE = "The run does not show which change in the plan leads to this."
ORDER = (
    "The base plan, by its fixed order, makes no conversions and draws from taxable, "
    "pre-tax and Roth accounts in that order, and its HSA last."
)
ORDER_RMD = (
    "The base plan, by its fixed order, makes no conversions and draws its RMD first, "
    "then from taxable, pre-tax and Roth accounts in that order, and its HSA last."
)


def phased(base_rows, optimized_rows, comparison=None, **update):
    """The demo comparison (or ``comparison``) with the phases of these rows."""
    built = _build(base_rows, optimized_rows)
    comparison = comparison if comparison is not None else demo_comparison()
    fields = {
        "phases": built.phases,
        "changes": built.changes,
        "rollup": built.rollup,
        "links": built.links,
        "path_evidence": built.path_evidence,
    }
    return comparison.model_copy(update={**fields, **update})


def packet2(comparison, optimization_record=None, rule_words=OWL_REPLAY):
    given = {} if optimization_record is None else {"optimization": optimization_record}
    packet = build_packet2(
        comparison,
        request_id="req-t",
        packet_id="p",
        market_set="loop-v0",
        rule_words=rule_words,
        **given,
    )
    _COMPARED[id(packet)] = comparison
    return packet


def of_kind(packet, kind):
    return [c for c in packet.claims if c.kind == kind]


def phase_claim(packet, phase_id):
    return next(c for c in packet.claims if c.kind == "phase" and c.phase_id == phase_id)


_COMPARED: dict[int, object] = {}


def packet_change(packet, phase_id):
    """The phase's change in the comparison ``packet2`` last built ``packet`` from."""
    comparison = _COMPARED[id(packet)]
    return next(
        c
        for p, c in zip(comparison.phases, comparison.changes, strict=True)
        if p.phase_id == phase_id
    )


def with_metric(comparison, metric, base, optimized):
    def changed(m):
        if m.metric != metric:
            return m
        sign = 1.0 if m.better == "higher" else -1.0
        return m.model_copy(
            update={"base": base, "optimized": optimized, "improvement": sign * (optimized - base)}
        )

    return comparison.model_copy(update={"metrics": tuple(changed(m) for m in comparison.metrics)})


# no phases ------------------------------------------------------------------------------


def test_without_phases_packet_two_is_packet_one_and_there_is_no_table():
    comparison = demo_comparison()
    assert not comparison.phases
    assert packet2(comparison) == packet_for(comparison)
    assert phase_table(comparison) is None
    packet = packet2(comparison)
    assert code_written_reply(packet, None) == code_written_prose(packet)
    assert PACKET2_VERSION == "4"


# the phase claim ------------------------------------------------------------------------


def test_a_changed_phase_says_its_lead_the_base_order_its_impact_and_the_income_parts():
    packet = packet2(phased(*_converting()))
    first = phase_claim(packet, "pre_ss")
    assert (first.tag, first.span, first.label) == ("must_say", "2026 to 2030", None)
    assert first.statement == (
        "2026 to 2030: pre-Social Security years (5 years). "
        "Roth conversions are higher: $40,000 a year, against $0 under the base plan. "
        f"{ORDER} "
        "The bracket in most years is higher: 10% in 5 of 5 years, against no taxable "
        "income under the base plan, in 5 of 5 years, because ordinary income is higher. "
        "Tax is higher: $1,200 a year, against $0 under the base plan, because ordinary "
        "income is higher. "
        "Over these years ordinary income is $195,000 higher: $200,000 more Roth "
        "conversions and $5,000 less interest. "
        "The deduction used is $136,000 higher, and taxable income is $59,000 higher in all."
    )


def test_a_phase_claim_holds_its_lines_links_anchors_and_impact():
    packet = packet2(phased(*_converting()))
    first = phase_claim(packet, "pre_ss")
    assert [line.line_id for line in first.lines] == [
        "roth_conversion",
        "taxable_income",
        "bracket",
        "total_tax",
        "effective_rate",
        "tax_paid_to_date",
        "savings_held",
        "held_pretax",
    ]
    lead = first.lines[0]
    assert isinstance(lead, Line)
    assert (lead.noun, lead.moved, lead.group, lead.must_say) == (
        "Roth conversions",
        "higher",
        "decision",
        True,
    )
    assert (lead.optimized.name, lead.optimized.display, lead.optimized.run_id) == (
        "pre_ss.roth_conversion",
        "$40,000 a year",
        "r3",
    )
    assert (lead.base.name, lead.base.display, lead.base.run_id) == (
        "pre_ss.roth_conversion_base",
        "$0 a year",
        "r1",
    )
    assert lead.optimized.unit == "dollars_per_year" and lead.optimized.value == 40_000.0
    bracket = next(line for line in first.lines if line.line_id == "bracket")
    assert (bracket.noun, bracket.moved, bracket.group) == (
        "The bracket in most years",
        "higher",
        "impact",
    )
    assert (bracket.optimized.display, bracket.base.display) == (
        "10% in 5 of 5 years",
        "no taxable income in 5 of 5 years",
    )
    # Only the lead is must-say here; the impact is a required name and direction.
    assert [line.line_id for line in first.lines if line.must_say] == ["roth_conversion"]
    assert first.anchors == ("2026 to 2030", "$40,000", "$0")
    # The impact named with its direction; higher tax with its basis kept beside it; the
    # base plan's order, in the first phase told.
    assert [r.name for r in first.requires] == ["impact:pre_ss", "basis:tax:pre_ss", "base_order"]
    # The passed links, each with the sentence code wrote from it.
    said = {(k.link_id, k.about): k.sentence for k in first.links}
    assert said[("income_parts", None)].startswith("Over these years ordinary income is")
    assert said[("bracket_from_income", "bracket")].startswith("The bracket in most years")
    assert said[("bracket_from_income", "total_tax")].startswith("Tax is higher")
    assert all(k.passed and k.phase_id == "pre_ss" for k in first.links)
    # Every figure of the claim is a line's, or a part of a link sentence code wrote.
    names = {f.name for f in first.figures}
    assert {"pre_ss.roth_conversion", "pre_ss.roth_conversion_base"} <= names
    assert all(f.run_id in ("r1", "r3") for f in first.figures)


def test_a_comparison_with_phases_needs_the_rule_words():
    # Every phase states the base plan's order (the owner's decision of 2026-12-15).
    with pytest.raises(ValueError, match="rule words"):
        packet2(phased(*_converting()), rule_words=None)
    # Without phases, packet 1 needs none.
    packet2(demo_comparison(), rule_words=None)


def test_a_phase_where_nothing_moved_is_may_say():
    packet = packet2(phased(*_converting()))
    later = phase_claim(packet, "full_benefit")
    assert later.tag == "may_say" and later.span == "2031 to 2040"
    assert later.statement == (
        "2031 to 2040: full-benefit years (10 years). Conversions and withdrawals are about "
        "the same as under the base plan. " + ORDER
    )
    # Nothing it must hold but its span; its lines are the printed ones, none must-say.
    assert later.anchors == ("2031 to 2040",)
    change = packet_change(packet, "full_benefit")
    assert [x.line_id for x in later.lines] == [c.line_id for c in change.lines if c.printed]
    assert not any(x.must_say for x in later.lines)
    # The order with its RMD first where the base plan has an RMD in the phase.
    assert ORDER_RMD in phase_claim(packet, "early_rmd").statement


def test_the_order_puts_the_rmd_first_only_where_the_base_plan_has_one():
    base = plan(5, ages=(76,), rmd=0.0, pretax_withdrawal=0.0)
    optimized = plan(5, ages=(76,), rmd=10_000.0, pretax_withdrawal=30_000.0)
    claim = phase_claim(packet2(phased(base, optimized)), "last_ten")
    assert ORDER in claim.statement and ORDER_RMD not in claim.statement


def test_phases_come_after_the_recommendation_in_time_order():
    packet = packet2(phased(*_converting()))
    kinds = [c.kind for c in packet.claims]
    start = kinds.index("phase")
    assert kinds[start - 1] == "recommendation"
    assert [c.phase_id for c in of_kind(packet, "phase")] == [
        "pre_ss",
        "full_benefit",
        "early_rmd",
        "last_ten",
    ]
    assert kinds[start + 4] == "rollup"


def _swap_rows(runs_out: bool):
    n = 10
    balance = [200_000.0, 150_000.0, 100_000.0, 50_000.0] + [0.0] * 6 if runs_out else 9e5
    base = plan(
        n,
        ages=(80,),
        pretax_withdrawal=[50_000.0] * 5 + [0.0] * 5,
        tax_deferred_balance=balance,
    )
    optimized = plan(
        n,
        ages=(80,),
        pretax_withdrawal=30_000.0,
        tax_deferred_balance=500_000.0 if runs_out else 9e5,
    )
    return base, optimized


def test_a_swap_with_the_account_running_out_is_said_in_two_spans():
    claim = phase_claim(packet2(phased(*_swap_rows(True))), "last_ten")
    assert claim.tag == "must_say"
    assert (
        "Pre-tax withdrawals are higher: $30,000 a year, against $25,000 under the base plan. "
        "Through 2030 pre-tax withdrawals are lower: $30,000 a year, against $50,000 under "
        "the base plan; from 2031 pre-tax withdrawals are higher: $30,000 a year, against $0 "
        "under the base plan."
    ) in claim.statement
    assert (
        "From 2031 the base plan draws nothing from pre-tax accounts, because its pre-tax "
        "account is empty."
    ) in claim.statement
    spans = [line for line in claim.lines if line.line_id.startswith("pretax_withdrawal@")]
    assert [(s.line_id, s.optimized.display, s.base.display, s.moved) for s in spans] == [
        ("pretax_withdrawal@2026", "$30,000 a year", "$50,000 a year", "lower"),
        ("pretax_withdrawal@2031", "$30,000 a year", "$0 a year", "higher"),
    ]
    # Each span's noun names its span as the phase table does (build step 6).
    assert [s.noun for s in spans] == [
        "Pre-tax withdrawals through 2030",
        "Pre-tax withdrawals from 2031",
    ]
    empty = next(k for k in claim.links if k.link_id == "account_empty")
    assert empty.about == "base" and empty.sentence.startswith("From 2031 the base plan")
    # The lead line's figures are held; the spans are said, not required.
    assert {"$30,000", "$25,000"} <= set(claim.anchors)
    assert not any(s.must_say for s in spans)


def _one_year_span(tagged: bool):
    """The two-span swap with its second span cut to one year, in a phase tagged or not."""
    comparison = phased(*_swap_rows(True))
    changes = []
    for change in comparison.changes:
        if change.swaps:
            swap = change.swaps[0]
            first, second = swap.spans
            spans = (
                first.model_copy(update={"last_year": 2034, "years": 9}),
                second.model_copy(update={"first_year": 2035, "years": 1}),
            )
            change = change.model_copy(
                update={"swaps": (swap.model_copy(update={"spans": spans}),)}
            )
        changes.append(change)
    tags = ()
    if tagged:
        tags = (
            WeaknessTag(
                weakness_id="income_valley",
                label="Income valley",
                status="remaining",
                relation="addresses",
                phase_id="last_ten",
                line_id="pretax_withdrawal",
            ),
        )
    return comparison.model_copy(update={"changes": tuple(changes), "tags": tags})


def test_no_single_year_figure_is_printed_in_a_tagged_phase():
    # Untagged: the one-year span is told with its figures.
    comparison = _one_year_span(tagged=False)
    claim = phase_claim(packet2(comparison), "last_ten")
    assert "pretax_withdrawal@2035" in [x.line_id for x in claim.lines]
    assert "Pre-tax withdrawals from 2035" in phase_table(comparison)
    # Tagged: the swap is told by its counts, with no span line and no span row.
    comparison = _one_year_span(tagged=True)
    claim = phase_claim(packet2(comparison), "last_ten")
    assert all("@" not in x.line_id for x in claim.lines)
    assert "Through 2034" not in claim.statement and "from 2035" not in claim.statement
    assert "higher than under the base plan in 5 of these years and lower in 5" in (claim.statement)
    table = phase_table(comparison)
    assert "through 2034" not in table and "from 2035" not in table


def test_the_review_tables_leak_scan_finds_a_single_year_figure_in_a_tagged_phase(monkeypatch):
    from benchmark.mvp1.packet2_table import single_year_figures

    from analyst_agent.explain import lines

    tag = WeaknessTag(
        weakness_id="income_valley",
        label="Income valley",
        status="remaining",
        relation="addresses",
        phase_id="last_ten",
        line_id="pretax_withdrawal",
    )
    span = _one_year_span(tagged=True)
    short = phased(*_short_rows(1)).model_copy(update={"tags": (tag,)})
    for comparison in (span, short):
        assert single_year_figures(comparison, packet2(comparison), phase_table(comparison)) == (
            0,
            1,
        )
    # Shown anyway, each place is found: the span line and the two span rows; the
    # amount's figure and its cell.
    monkeypatch.setattr(lines, "spans_shown", lambda swap, tagged: bool(swap and swap.spans))
    monkeypatch.setattr(lines, "short_amount_shown", lambda count, tagged: count > 0)
    for comparison, shown in ((span, 4), (short, 2)):
        found = single_year_figures(comparison, packet2(comparison), phase_table(comparison))
        assert found == (shown, 1)
    # Untagged, there is nothing to check.
    untagged = _one_year_span(tagged=False)
    assert single_year_figures(untagged, packet2(untagged), phase_table(untagged)) == (0, 0)


def _short_rows(short_optimized: int):
    """Four years; the base plan short in the last two, the optimized plan in the last
    ``short_optimized``."""

    def rows(k):
        cut = [0.0] * (4 - k) + [5_000.0, 6_000.0][2 - k :] if k else [0.0] * 4
        return plan(
            4,
            ages=(80,),
            spending=[NEED - c for c in cut],
            funded=[c == 0.0 for c in cut],
            funded_within_tolerance=[c == 0.0 for c in cut],
        )

    return rows(2), rows(short_optimized)


def test_years_short_are_said_with_the_amount_short():
    comparison = phased(*_short_rows(0))
    claim = phase_claim(packet2(comparison), "last_ten")
    assert claim.tag == "must_say"
    assert (
        "The base plan is not funded in full in 2 of these years ($11,000 in all), the "
        "optimized plan in none of these years."
    ) in claim.statement
    assert "| Years short | 0 | 2 ($11,000) |" in phase_table(comparison)


def test_one_year_short_in_a_tagged_phase_is_said_without_its_amount():
    tag = WeaknessTag(
        weakness_id="income_valley",
        label="Income valley",
        status="remaining",
        relation="addresses",
        phase_id="last_ten",
        line_id="pretax_withdrawal",
    )
    comparison = phased(*_short_rows(1)).model_copy(update={"tags": (tag,)})
    claim = phase_claim(packet2(comparison), "last_ten")
    assert (
        "the base plan is not funded in full in 2 of these years ($11,000 in all), the "
        "optimized plan in 1 of these years."
    ) in claim.statement.lower()
    assert "$6,000" not in claim.statement
    assert "| Years short | 1 | 2 ($11,000) |" in phase_table(comparison)


def test_a_swap_without_the_account_running_out_is_said_by_its_counts():
    claim = phase_claim(packet2(phased(*_swap_rows(False))), "last_ten")
    assert (
        "Pre-tax withdrawals are higher than under the base plan in 5 of these years and "
        "lower in 5."
    ) in claim.statement
    assert "Through" not in claim.statement


def test_an_rmd_only_phase_leads_with_its_rmd_line_and_the_order_with_rmds():
    base = plan(5, ages=(76,), rmd=30_000.0, pretax_withdrawal=30_000.0)
    optimized = plan(5, ages=(76,), rmd=10_000.0, pretax_withdrawal=30_000.0)
    claim = phase_claim(packet2(phased(base, optimized)), "last_ten")
    assert claim.tag == "must_say"
    assert claim.statement.startswith(
        "2026 to 2030: last ten years (5 years). RMDs are lower: $10,000 a year, against "
        f"$30,000 under the base plan. {ORDER_RMD}"
    )
    assert claim.anchors == ("2026 to 2030", "$10,000", "$30,000")


def test_a_part_year_is_said_in_the_opening():
    rows = plan(
        30,
        social_security=steps(30, (3, 8_000.0), (4, 30_000.0)),
        rmd=steps(30, (15, 20_000.0)),
    )
    comparison = phased(rows, rows)
    claim = phase_claim(packet2(comparison), "full_benefit")
    assert claim.statement.startswith(
        "2029 to 2040: full-benefit years (12 years; 2029 is a part year of benefits)."
    )
    # The part year is told with the phase: one claim, its span and printed lines.
    assert claim.tag == "may_say" and claim.anchors == ("2029 to 2040",)
    change = next(
        c
        for p, c in zip(comparison.phases, comparison.changes, strict=True)
        if p.phase_id == "full_benefit"
    )
    assert [x.line_id for x in claim.lines] == [c.line_id for c in change.lines if c.printed]


def test_lower_rmds_are_said_with_the_lower_balance_entering_them():
    built = _rmd_set()
    comparison = demo_comparison().model_copy(
        update={
            "phases": built.phases,
            "changes": built.changes,
            "rollup": built.rollup,
            "links": built.links,
        }
    )
    claim = phase_claim(packet2(comparison), "early_rmd")
    assert claim.tag == "must_say"
    assert re.search(
        r"RMDs are lower: \$[\d,]+ a year, against \$[\d,]+ under the base plan, because the "
        r"pre-tax balance entering these years is lower: \$800,000, against \$1,000,000 "
        r"under the base plan\.",
        claim.statement,
    )
    assert (
        "The pre-tax balance entering these years is lower because more was converted or "
        "withdrawn from pre-tax accounts before them"
    ) in claim.statement
    assert any(k.link_id == "pretax_balance" and k.sentence for k in claim.links)
    # Passed without "because": what each plan drew before is given side by side.
    links = tuple(
        k.model_copy(update={"because": False}) if k.link_id == "pretax_balance" else k
        for k in comparison.links
    )
    claim = phase_claim(packet2(comparison.model_copy(update={"links": links})), "early_rmd")
    assert "lower because more was converted" not in claim.statement
    # No cause word at all: the balance is given beside the RMD line.
    assert "because the pre-tax balance" not in claim.statement
    assert re.search(
        r"RMDs are lower: \$[\d,]+ a year, against \$[\d,]+ under the base plan; the "
        r"pre-tax balance entering these years is lower: \$800,000, against \$1,000,000 "
        r"under the base plan\.",
        claim.statement,
    )
    assert re.search(
        r"Before these years, the optimized plan converted or withdrew \$[\d,]+ from pre-tax "
        r"accounts, against \$[\d,]+ under the base plan\.",
        claim.statement,
    )


def test_higher_tax_whose_test_passed_without_because_gives_the_terms_side_by_side():
    comparison = phased(*_converting())
    links = tuple(
        k.model_copy(update={"because": False}) if k.link_id == "bracket_from_income" else k
        for k in comparison.links
    )
    packet = packet2(comparison.model_copy(update={"links": links}))
    claim = phase_claim(packet, "pre_ss")
    assert "because ordinary income" not in claim.statement
    assert NO_CAUSE not in claim.statement
    tax_at = claim.statement.index("Tax is higher")
    after = claim.statement[tax_at:].split(". ", 1)[1]
    assert after.startswith("Over these years, ordinary income is")
    assert "; taxable income is" in after and "; federal income tax is" in after
    assert output_guard(code_written_prose(packet), packet).passed


def test_higher_tax_with_no_test_passed_keeps_the_no_cause_sentence_beside_it():
    comparison = phased(*_converting())
    links = tuple(k for k in comparison.links if k.link_id != "bracket_from_income")
    packet = packet2(comparison.model_copy(update={"links": links}))
    claim = phase_claim(packet, "pre_ss")
    tax_at = claim.statement.index("Tax is higher")
    assert claim.statement[tax_at:].split(". ", 1)[1].startswith(NO_CAUSE)
    prose = code_written_prose(packet)
    assert output_guard(prose, packet).passed
    # Dropping it blocks the reply.
    verdict = output_guard(prose.replace(" " + NO_CAUSE, "", 1), packet)
    assert not next(c for c in verdict.checks if c.name == "must_say_present").passed


def test_tax_lower_with_a_higher_rate_gives_no_conversion_reason():
    from analyst_agent.explain import lines as L
    from analyst_agent.explain.packet2 import _impact, _Phase

    comparison = phased(*_converting())
    phase, change = comparison.phases[0], comparison.changes[0]

    def flipped(c):
        if c.line_id == "total_tax":
            return c.model_copy(update={"moved": "lower"})
        if c.line_id == "effective_rate":
            return c.model_copy(update={"moved": "higher"})
        return c

    change = change.model_copy(
        update={
            "lines": tuple(flipped(c) for c in change.lines),
            "bracket": change.bracket.model_copy(update={"moved": "same"}),
        }
    )
    built = _Phase(phase, change)
    items = {
        c.line_id: L.line(built.prefix, c, built.runs)
        for c in change.lines
        if c.line_id in ("total_tax", "effective_rate")
    }
    _impact(built, items, {})
    said = " ".join(built.parts)
    assert ", while the effective tax rate is higher" in said
    assert "as conversions count as income" not in said


def _reversed_with_links(keep):
    """The converting rows with the plans swapped: the optimized plan's bracket, tax
    and rate are lower in its first phase. ``keep`` maps each link to the link kept, or
    None."""
    base, optimized = _converting()
    comparison = phased(optimized, base)
    links = tuple(x for x in (keep(k) for k in comparison.links) if x is not None)
    return comparison.model_copy(update={"links": links})


def test_a_lower_bracket_whose_test_failed_gives_the_terms_or_the_no_cause_sentence():
    def failed(k):
        if k.link_id == "income_parts":
            return None
        if k.link_id == "bracket_from_income":
            return k.model_copy(update={"passed": False, "because": False})
        return k

    packet = packet2(_reversed_with_links(failed))
    claim = phase_claim(packet, "pre_ss")
    after = claim.statement.split("The bracket in most years is lower: ", 1)[1].split(". ", 1)[1]
    assert after.startswith("Over these years, ordinary income is $")
    assert "because" not in claim.statement
    # A test that failed is not recorded as said.
    assert all(k.passed for k in claim.links)
    assert output_guard(code_written_prose(packet), packet).passed

    # With no test at all, the no-cause sentence.
    def untested(k):
        return None if k.link_id in ("income_parts", "bracket_from_income") else k

    claim = phase_claim(packet2(_reversed_with_links(untested)), "pre_ss")
    after = claim.statement.split("The bracket in most years is lower: ", 1)[1].split(". ", 1)[1]
    assert after.startswith(NO_CAUSE)


def test_a_one_year_phase_is_worded_as_one_year():
    from analyst_agent.explain import lines as L
    from analyst_agent.explain.packet2 import _over

    comparison = phased(*_converting())
    phase, change = comparison.phases[0], comparison.changes[0]
    assert _over(phase) == "Over these years"
    assert _over(phase.model_copy(update={"last_year": phase.first_year, "years": 1})) == (
        f"In {phase.first_year}"
    )
    bracket = change.bracket.model_copy(
        update={
            subject: getattr(change.bracket, subject).model_copy(update={"years": 1, "of_years": 1})
            for subject in ("base", "optimized")
        }
    )
    item = L.bracket_line("pre_ss", bracket, {"base": "b", "optimized": "o"})
    assert L.sentence(item) == (
        "The bracket is higher: 10%, against no taxable income under the base plan."
    )


def test_a_tagged_phase_gives_no_year_for_an_account_running_out_that_leaves_one_year():
    from benchmark.mvp1.packet2_table import single_year_figures

    comparison = phased(*_swap_rows(True))
    links = tuple(
        k.model_copy(update={"terms": {**k.terms, "year": 2035.0}})
        if k.link_id == "account_empty"
        else k
        for k in comparison.links
    )
    untagged = comparison.model_copy(update={"links": links})
    tag = WeaknessTag(
        weakness_id="income_valley",
        label="Income valley",
        status="remaining",
        relation="addresses",
        phase_id="last_ten",
        line_id="pretax_withdrawal",
    )
    tagged = untagged.model_copy(update={"tags": (tag,)})
    assert (
        "From 2035 the base plan draws nothing"
        in phase_claim(packet2(untagged), "last_ten").statement
    )
    claim = phase_claim(packet2(tagged), "last_ten")
    assert "From 2035" not in claim.statement
    assert (
        "In these years the base plan's pre-tax account runs empty, so it draws nothing more "
        "from pre-tax accounts."
    ) in claim.statement
    # The review table's scan finds the year where it is said, and nothing where not.
    table = phase_table(tagged)
    assert single_year_figures(tagged, packet2(tagged), table) == (0, 1)
    assert single_year_figures(tagged, packet2(untagged), table) == (1, 1)


def test_the_level_both_plans_are_judged_at_is_the_phase_claims_own_figure():
    need = SpendingNeed(stated=90_000.0, judged_at=80_000.0, short=True)
    packet = packet2(phased(*_short_rows(0)), optimization("maxSpending", need))
    claim = phase_claim(packet, "last_ten")
    assert "At $80,000 a year, the base plan is short in 2 of these years" in claim.statement
    judged = [
        (f.display, r)
        for f, r in zip(claim.figures, claim.roles, strict=True)
        if "judged" in f.name
    ]
    assert judged == [("$80,000 a year", "judged")]
    assert "$80,000" in claim.anchors


def test_the_impact_may_be_named_before_or_after_how_it_moved():
    from analyst_agent.explain.guard import canon, requirement_met
    from analyst_agent.explain.packet2 import _Phase, _required

    comparison = phased(*_converting())
    built = _Phase(comparison.phases[0], comparison.changes[0])
    (rate,) = _required(built, ("effective_rate", "higher"), None)
    for text in (
        "The effective tax rate is higher: 8%, against 6.2% under the base plan.",
        "and the effective tax rate, 8.0% against 6.2% under the base plan, is higher",
        "and a higher effective tax rate: 8.0%, against 6.2% under the base plan",
    ):
        assert requirement_met(canon(text), rate), text
    assert not requirement_met(canon("The effective tax rate is lower: 6%."), rate)
    (bracket,) = _required(built, ("bracket", "higher"), None)
    assert requirement_met(canon("These years move into a higher bracket: 12% in 7 of 7"), bracket)
    (tax,) = _required(built, ("total_tax", "lower"), None)
    assert requirement_met(canon("The optimized plan pays less tax in these years."), tax)


def test_the_base_plans_order_with_its_rmd_first_is_required_once():
    built = _rmd_set()
    comparison = demo_comparison().model_copy(
        update={
            "phases": built.phases,
            "changes": built.changes,
            "rollup": built.rollup,
            "links": built.links,
        }
    )
    packet = packet2(comparison)
    names = [r.name for c in of_kind(packet, "phase") for r in c.requires]
    assert names.count("base_order") == 1 and names.count("base_order_rmd") == 1
    prose = code_written_prose(packet)
    assert output_guard(prose, packet).passed
    dropped = prose.replace("draws its RMD first, then from", "draws from")
    assert dropped != prose
    verdict = output_guard(dropped, packet)
    must = next(c for c in verdict.checks if c.name == "must_say_present")
    assert not must.passed
    assert any("base_order_rmd" in item["requires"] for item in must.items)


def test_packet_one_serializes_without_packet_twos_fields():
    from analyst_agent.contracts.claims import PACKET2_FIELDS

    dumped = packet_for(demo_comparison()).model_dump(mode="json")
    assert all(not set(PACKET2_FIELDS) & set(claim) for claim in dumped["claims"])
    phase = phase_claim(packet2(phased(*_converting())), "pre_ss").model_dump(mode="json")
    assert {"phase_id", "span", "lines", "links"} <= set(phase)


# tags and weakness closings ---------------------------------------------------------------


def _tagged(status_after: bool, *tags):
    base_m = measure("income_valley", 3, True)
    optimized_m = measure("income_valley", 0 if not status_after else 2, status_after)
    comparison = with_weaknesses(phased(*_converting()), (base_m, optimized_m))
    return comparison.model_copy(update={"tags": tags})


def test_a_tagged_phase_names_its_weaknesses_and_makes_the_earning_line_must_say():
    tag = WeaknessTag(
        weakness_id="income_valley",
        label="Income valley",
        status="resolved",
        relation="addresses",
        phase_id="pre_ss",
        line_id="roth_conversion",
    )
    packet = packet2(_tagged(False, tag))
    claim = phase_claim(packet, "pre_ss")
    assert "Weakness resolved with the higher conversions here: Income valley." in (claim.statement)
    assert claim.tags == (tag,)
    # No figure in a tag sentence.
    sentence = claim.statement.split("Weakness resolved")[1]
    assert not re.search(r"\d", sentence)
    weakness = next(c for c in packet.claims if c.kind == "weakness")
    assert weakness.statement.endswith("Its change is in 2026 to 2030.")
    # The tag sentence is must-say: the label with its status, and with the line.
    names = [r.name for r in claim.requires]
    assert "tag:pre_ss:income_valley:status" in names
    assert "tag:pre_ss:income_valley:line" in names
    prose = code_written_prose(packet)
    assert output_guard(prose, packet).passed
    dropped = prose.replace(
        " Weakness resolved with the higher conversions here: Income valley.", ""
    )
    verdict = output_guard(dropped, packet)
    assert not next(c for c in verdict.checks if c.name == "must_say_present").passed


def test_a_tag_on_a_line_other_than_the_lead_makes_that_line_must_say():
    from analyst_agent.explain.claims import anchor_of
    from test_phases import _first, _income_rows

    # Higher conversions lead; lower pre-tax withdrawals earn the tag.
    base = _income_rows(tax_rate=0.1, interest=5_000.0, pretax_withdrawal=_first(20_000.0))
    optimized = _income_rows(
        tax_rate=0.1, interest=_first(4_000.0, 5_000.0), roth_conversion=_first(40_000.0)
    )
    tag = WeaknessTag(
        weakness_id="income_valley",
        label="Income valley",
        status="resolved",
        relation="addresses",
        phase_id="pre_ss",
        line_id="pretax_withdrawal",
    )
    comparison = with_weaknesses(
        phased(base, optimized),
        (measure("income_valley", 3, True), measure("income_valley", 0, False)),
    ).model_copy(update={"tags": (tag,)})
    packet = packet2(comparison)
    claim = phase_claim(packet, "pre_ss")
    assert packet_change(packet, "pre_ss").lead == "roth_conversion"
    line = next(x for x in claim.lines if x.line_id == "pretax_withdrawal")
    assert line.must_say and line.moved == "lower"
    assert {anchor_of(line.optimized), anchor_of(line.base)} <= set(claim.anchors)
    assert "Weakness resolved with the lower pre-tax withdrawals here: Income valley." in (
        claim.statement
    )
    prose = code_written_prose(packet)
    assert output_guard(prose, packet).passed
    said = "Pre-tax withdrawals are lower: $0 a year, against $20,000 under the base plan. "
    assert said in prose
    verdict = output_guard(prose.replace(said, ""), packet)
    must = next(c for c in verdict.checks if c.name == "must_say_present")
    assert not must.passed and any("$20,000" in item["anchors"] for item in must.items)


def test_a_resolved_weakness_whose_measure_grew_in_a_phase_is_not_said_there():
    tag = WeaknessTag(
        weakness_id="income_valley",
        label="Income valley",
        status="resolved",
        relation="adds_to",
        phase_id="pre_ss",
        line_id="roth_conversion",
    )
    claim = phase_claim(packet2(_tagged(False, tag)), "pre_ss")
    assert "Income valley" not in claim.statement
    assert not any(r.name.startswith("tag:") for r in claim.requires)


def test_a_tag_on_a_weakness_still_present_says_it_is_reduced():
    tag = WeaknessTag(
        weakness_id="income_valley",
        label="Income valley",
        status="remaining",
        relation="addresses",
        phase_id="pre_ss",
        line_id="roth_conversion",
    )
    claim = phase_claim(packet2(_tagged(True, tag)), "pre_ss")
    assert (
        "Weakness reduced with the higher conversions here, still present: Income valley."
    ) in claim.statement


def test_a_weakness_with_no_tag_says_no_change_above_is_tied_to_it():
    packet = packet2(_tagged(False))
    weakness = next(c for c in packet.claims if c.kind == "weakness")
    assert weakness.statement.endswith("No change above is tied to it.")


def test_a_weakness_refused_only_in_a_one_year_phase_says_so():
    # Social Security from the second year: the first phase is one year long.
    base = plan(30, social_security=steps(30, (1, 30_000.0)), rmd=steps(30, (15, 1.0)))
    optimized = plan(
        30,
        social_security=steps(30, (1, 30_000.0)),
        rmd=steps(30, (15, 1.0)),
        roth_conversion=[40_000.0] + [0.0] * 29,
    )
    comparison = with_weaknesses(
        phased(base, optimized),
        (measure("income_valley", 3, True), measure("income_valley", 0, False)),
    )
    assert comparison.phases[0].years == 1
    placement = WeaknessPlacement(
        weakness_id="income_valley",
        acts_in=(PhasePlace(phase_id=comparison.phases[0].phase_id, role="counted"),),
    )
    packet = packet2(comparison.model_copy(update={"placements": (placement,)}))
    weakness = next(c for c in packet.claims if c.kind == "weakness")
    assert weakness.statement.endswith("Its change is in a single-year phase, not shown apart.")
    # Refused elsewhere too (nothing moved there): still the single-year closing.
    placement = placement.model_copy(
        update={
            "acts_in": (
                *placement.acts_in,
                PhasePlace(phase_id=comparison.phases[1].phase_id, role="counted"),
            )
        }
    )
    packet = packet2(comparison.model_copy(update={"placements": (placement,)}))
    weakness = next(c for c in packet.claims if c.kind == "weakness")
    assert weakness.statement.endswith("Its change is in a single-year phase, not shown apart.")


def test_the_sides_of_a_measure_are_said_in_code_words_without_library_words():
    comparison = _tagged(False)
    placement = WeaknessPlacement(
        weakness_id="income_valley",
        sides=(
            MeasureSide(side="first_years", moved="higher"),
            MeasureSide(side="rmd_years", moved="lower"),
        ),
    )
    packet = packet2(comparison.model_copy(update={"placements": (placement,)}))
    weakness = next(c for c in packet.claims if c.kind == "weakness")
    assert (
        "Against the base plan, the optimized plan's measure in the plan's first years is "
        "higher, and in the first RMD years it is lower."
    ) in weakness.statement
    # With the library's words, theirs are used.
    words = "Against the base plan, the first years are higher and the RMD years lower."
    placement = placement.model_copy(update={"sides_text": words})
    packet = packet2(comparison.model_copy(update={"placements": (placement,)}))
    weakness = next(c for c in packet.claims if c.kind == "weakness")
    assert words in weakness.statement


# the roll-up -----------------------------------------------------------------------------


def test_the_rollup_says_lifetime_tax_its_parts_and_its_split():
    packet = packet2(phased(*_converting()))
    (rollup,) = of_kind(packet, "rollup")
    assert rollup.tag == "must_say"
    assert rollup.statement.startswith(
        "Lifetime tax is higher: $5,900, against $0 under the base plan, and the lifetime "
        "effective tax rate is"
    )
    assert "Lifetime tax is the phases' tax added up." in rollup.statement
    assert (
        "Before 2041, the first RMD year, tax is higher: $5,900, against $0 under the base "
        "plan; from 2041 on, tax is $0 on both plans."
    ) in rollup.statement
    assert rollup.anchors[:2] == ("$5,900", "$0")
    # Heirs' tax in dollars only: no rate of it.
    assert "heirs' tax rate" not in rollup.statement


def test_each_line_is_its_own_pair_for_the_guard():
    from analyst_agent.explain.guard import _groups

    packet = packet2(phased(*_converting()))
    for claim in [*of_kind(packet, "phase"), *of_kind(packet, "rollup")]:
        groups = _groups(claim)
        pairs = [x for x in claim.lines if x.optimized.unit != "bracket"]
        assert len(claim.labels) >= len(pairs)
        held = [(g["optimized"].display, g["base"].display) for _, g in groups]
        for item in pairs:
            assert (item.optimized.display, item.base.display) in held
        # A bracket line's display is no single figure: it is in no group.
        brackets = {x.optimized.display for x in claim.lines if x.optimized.unit == "bracket"}
        assert not brackets & {o for o, _ in held}
        # The group names never appear in the text.
        assert all(label not in claim.statement for label in claim.labels)


@pytest.mark.parametrize(
    ("gross_base", "gross_optimized", "said"),
    [
        (0.0, 0.0, "; before heirs' tax both plans end with $0."),
        (
            90_000.0,
            100_000.0,
            "; before heirs' tax the optimized plan ends with $100,000 and the base plan "
            "with $90,000.",
        ),
    ],
)
def test_the_estate_before_heirs_tax_is_said_once_when_equal(gross_base, gross_optimized, said):
    from analyst_agent.phases import rules

    comparison = phased(*_converting())
    years = comparison.rollup.lifetime_tax.years

    def total(line_id, base, optimized):
        return rules.line(
            line_id,
            "total",
            "dollars",
            base,
            optimized,
            years,
            per_year=False,
            floor=rules.DOLLAR_FLOOR,
        )

    rollup = comparison.rollup.model_copy(
        update={
            "estate_before_heirs_tax": total(
                "estate_before_heirs_tax", gross_base, gross_optimized
            ),
            "estate_after_heirs_tax": total("estate_after_heirs_tax", 0.0, 0.0),
        }
    )
    packet = packet2(comparison.model_copy(update={"rollup": rollup}))
    (claim,) = of_kind(packet, "rollup")
    assert (
        "On the average-return path the estate after heirs' tax is $0 on both plans" + said
    ) in claim.statement
    # Heirs' tax on that estate, in dollars, as its own pair.
    if gross_base:
        assert (
            "Heirs' tax on that estate is higher: $100,000, against $90,000 under the base plan."
        ) in claim.statement
        assert {"rollup.heirs_tax", "rollup.heirs_tax_base"} <= {f.name for f in claim.figures}
    else:
        assert "Heirs' tax on that estate is $0 on both plans." in claim.statement
    verdict = output_guard(code_written_prose(packet), packet)
    assert verdict.passed, [c for c in verdict.checks if not c.passed]


# what reads worse or larger -----------------------------------------------------------------


def _basis_follows(statement: str) -> str:
    """What follows a reading's first sentence: its basis."""
    return statement.split(". ", 1)[1]


def test_a_worse_reading_with_no_tested_cause_has_the_no_cause_sentence_next():
    packet = packet2(phased(*_converting()))
    (heirs,) = [c for c in of_kind(packet, "metric_worse") if c.label == "median net to heirs"]
    assert heirs.tag == "must_say" and _basis_follows(heirs.statement).startswith(NO_CAUSE)
    # The basis is kept beside the reading in a reworded reply.
    (basis,) = heirs.requires
    assert basis.name == "basis:median_net_to_heirs" and basis.near == (heirs.label,)
    # Sustainable spending lower past its floor reads lower, with the no-cause sentence.
    comparison = with_metric(phased(*_converting()), "sustainable_spending", 85_800.0, 85_000.0)
    (spending,) = [
        c for c in of_kind(packet2(comparison), "metric_worse") if c.label == "sustainable spending"
    ]
    assert "is lower under the optimized plan" in spending.statement
    assert _basis_follows(spending.statement).startswith(NO_CAUSE)
    # Within its floor it is about the same, may-say, and never on the better list.
    comparison = with_metric(phased(*_converting()), "sustainable_spending", 85_800.0, 85_500.0)
    packet = packet2(comparison)
    (same,) = of_kind(packet, "metric_same")
    assert same.tag == "may_say" and same.direction == "same"
    assert same.statement == (
        "Sustainable spending is about the same: $85,500 a year, against $85,800 a year under "
        "the base plan."
    )
    assert all("sustainable spending" not in c.labels for c in of_kind(packet, "metric_better"))


def _success_lower(traces="read", optimized_holds=4):
    """Success lower, with the paths each plan alone funds and the facts on the paths
    only the base plan funds."""
    comparison = with_metric(phased(*_converting()), "probability_of_success", 0.90, 0.85)
    link = Link(
        link_id="success_paths",
        grade="exact",
        phase_id=None,
        terms={
            "only_optimized": 4.0,
            "only_base": 54.0,
            "funded_base": 900.0,
            "funded_optimized": 850.0,
            "paths": 1000.0,
        },
        passed=True,
        because=True,
    )
    rows = tuple(
        PathRow(
            path=k,
            plan_year=29,
            year=2055,
            tax_before_base=100_000.0,
            tax_before_optimized=140_000.0 + k,
            held_base=30_000.0,
            held_optimized=0.0,
        )
        for k in range(2)
    )
    only_base = PathEvidence(group="only_base", paths=2, holds=2, rows=rows)
    only_optimized = PathEvidence(
        group="only_optimized",
        paths=4,
        holds=optimized_holds,
        extra_least=20_000.0,
        extra_median=25_000.0,
        extra_most=30_000.0,
        held_least=10_000.0,
        held_median=12_000.0,
        held_most=15_000.0,
    )
    return comparison.model_copy(
        update={
            "links": (*comparison.links, link),
            "path_evidence": (only_base, only_optimized),
            "path_traces": traces,
        }
    )


def test_lower_success_gives_its_paths_and_when_they_fall_short():
    packet = packet2(_success_lower())
    (success,) = [c for c in of_kind(packet, "metric_worse") if c.label == "probability of success"]
    assert _basis_follows(success.statement).startswith(
        "The optimized plan funds 4 paths the base plan does not, and the base plan funds 54 "
        "paths the optimized plan does not. On 2 of the 2 paths only the base plan funds, in "
        "the years before the optimized plan first fell short, it had paid $40,000 to $40,001 "
        "more tax, while the base plan still held $30,000 at the start of that year. They "
        "first fall short all in 2055"
    )
    assert NO_CAUSE not in success.statement
    assert success.requires[0].name == "basis:probability_of_success"
    # The paths only the optimized plan funds: may-say, with dollars, no pattern word.
    (story,) = of_kind(packet, "paths")
    assert story.tag == "may_say"
    assert story.statement == (
        "On all 4 paths only the optimized plan funds, in the years before the base plan first "
        "fell short, it had paid $20,000 to $30,000 more tax, while the optimized plan still "
        "held $10,000 to $15,000 at the start of that year."
    )
    assert output_guard(code_written_prose(packet), packet).passed


def test_the_amounts_on_the_paths_only_the_optimized_plan_funds_need_it_to_hold_on_all():
    # The amounts are over every path read; where the statement holds on only some of
    # them, the count is said without them.
    (story,) = of_kind(packet2(_success_lower(optimized_holds=3)), "paths")
    assert story.statement == (
        "On 3 of the 4 paths only the optimized plan funds, the base plan had paid more tax "
        "in the years before it first fell short."
    )


def test_without_the_path_detail_lower_success_gives_counts_and_the_no_cause_sentence():
    packet = packet2(_success_lower(traces="off"))
    (success,) = [c for c in of_kind(packet, "metric_worse") if c.label == "probability of success"]
    assert "The optimized plan funds 4 paths the base plan does not" in success.statement
    assert "more tax" not in success.statement
    assert NO_CAUSE in success.statement
    assert of_kind(packet, "paths") == []


def test_the_estate_is_labelled_apart_from_the_median_net_to_heirs():
    comparison = phased(*_converting())
    from analyst_agent.phases import rules

    years = comparison.rollup.lifetime_tax.years
    estate = rules.line(
        "estate_after_heirs_tax",
        "total",
        "dollars",
        0.0,
        0.0,
        years,
        per_year=False,
        floor=rules.DOLLAR_FLOOR,
    )
    rollup = comparison.rollup.model_copy(update={"estate_after_heirs_tax": estate})
    (claim,) = of_kind(packet2(comparison.model_copy(update={"rollup": rollup})), "rollup")
    assert "This is one path's estate, not the median net to heirs over all paths." in (
        claim.statement
    )


def test_larger_severity_with_no_test_is_said_with_the_no_cause_sentence():
    comparison = with_metric(phased(*_converting()), "shortfall_severity", 0.104, 0.156)
    (severity,) = [
        c for c in of_kind(packet2(comparison), "metric_worse") if c.label == "shortfall severity"
    ]
    assert severity.statement.startswith(
        "Shortfall severity is larger under the optimized plan: 15.6%, against 10.4% under "
        "the base plan."
    )
    assert _basis_follows(severity.statement).startswith(NO_CAUSE)
    # Larger, never worse: no direction is stored, and "worse" beside its label is
    # forbidden.
    assert severity.direction is None
    assert [r.name for r in severity.forbids] == [
        "not_worse:shortfall severity",
        "not_better:shortfall severity",
    ]
    packet = packet2(comparison)
    verdict = output_guard("Shortfall severity is worse under the optimized plan.", packet)
    assert not next(c for c in verdict.checks if c.name == "forbidden_phrases").passed


def _forbidden(text, packet) -> bool:
    verdict = output_guard(text, packet)
    return not next(c for c in verdict.checks if c.name == "forbidden_phrases").passed


@pytest.mark.parametrize(
    ("text", "blocked"),
    [
        ("Shortfall severity is better under the optimized plan.", True),
        ("Shortfall severity improved under the optimized plan.", True),
        ("Shortfall severity is larger under the optimized plan. It is worse there.", True),
        ("Shortfall severity is larger under the optimized plan, though not worse.", False),
        ("Shortfall severity is larger, which is no better.", False),
        ("Shortfall severity is larger. The base plan is worse on tax.", False),
    ],
)
def test_larger_severity_is_never_called_worse_or_better(text, blocked):
    comparison = with_metric(phased(*_converting()), "shortfall_severity", 0.104, 0.156)
    assert _forbidden(text, packet2(comparison)) is blocked


def _severity_link(like_base, like_optimized):
    return Link(
        link_id="severity_mix",
        grade="exact",
        phase_id=None,
        terms={
            "only_optimized": 3.0,
            "only_base": 0.0,
            "under_base_median": 3.0,
            "base_median": 0.104,
            "optimized_median": 0.156,
            "both_fail": 41.0,
            "like_base": like_base,
            "like_optimized": like_optimized,
        },
        passed=True,
        because=True,
    )


@pytest.mark.parametrize(
    ("like_base", "like_optimized", "said"),
    [
        (0.156, 0.157, "it is 15.7% under the optimized plan, against 15.6% under the base plan"),
        (0.15, 0.15, "it is 15% on both plans"),
    ],
)
def test_larger_severity_says_its_like_for_like_figures_as_their_own_pair(
    like_base, like_optimized, said
):
    comparison = with_metric(phased(*_converting()), "shortfall_severity", 0.104, 0.156)
    comparison = comparison.model_copy(
        update={"links": (*comparison.links, _severity_link(like_base, like_optimized))}
    )
    packet = packet2(comparison)
    (severity,) = [c for c in of_kind(packet, "metric_worse") if c.label == "shortfall severity"]
    assert f"n the 41 paths both plans fail, {said}." in severity.statement
    # Each pair is its own group, so a like-for-like figure equal to the optimized plan's
    # main figure is not read as that figure.
    assert severity.labels[:2] == ("shortfall severity", "shortfall severity")
    assert severity.labels == ("shortfall severity",) * (len(severity.figures) // 2)
    assert [f.display for f in severity.figures[:2]] == ["15.6%", "10.4%"]
    # Where the mix is the exact cause, the paths only the optimized plan funds are said
    # and carried as their own pair.
    if "the optimized plan funds 3 paths the base plan fails" in severity.statement:
        pairs = list(zip(severity.figures, severity.roles, strict=True))
        assert [(f.display, r) for f, r in pairs[4:6]] == [("3", "optimized"), ("0", "base")]
    verdict = output_guard(code_written_prose(packet), packet)
    assert verdict.passed, [c for c in verdict.checks if not c.passed]


def _stress(comparison, stressed_optimized):
    link = Link(
        link_id="stress_arithmetic",
        grade="exact",
        phase_id=None,
        about="inflation_risk",
        terms={
            "stress_paths": 250.0,
            "unstressed_base": 196.0,
            "unstressed_optimized": 199.0,
            "stressed_base": 145.0,
            "stressed_optimized": stressed_optimized,
            "risk_base": (196.0 - 145.0) / 250.0,
            "risk_optimized": (199.0 - stressed_optimized) / 250.0,
        },
        passed=True,
        because=True,
    )
    comparison = with_metric(
        comparison, "inflation_risk", (196.0 - 145.0) / 250.0, (199.0 - stressed_optimized) / 250
    )
    return comparison.model_copy(update={"links": (*comparison.links, link)})


def test_a_larger_stress_reading_is_said_with_its_funded_counts():
    packet = packet2(_stress(phased(*_converting()), 146.0))
    (stress,) = of_kind(packet, "stress")
    assert stress.tag == "must_say" and stress.label == "inflation risk"
    assert stress.statement.startswith(
        "Inflation risk is larger under the optimized plan: 21.2 points, against 20.4 points "
        "under the base plan."
    )
    assert (
        "Of the 250 stress paths, the optimized plan funds 199 without the stress and 146 "
        "under it; the base plan funds 196 and 145."
    ) in stress.statement
    assert "fewer paths" not in stress.statement
    assert {"250", "199", "146", "196", "145"} <= set(stress.anchors)
    # Packet 1's disclosure finds the stress claim by its reading's figure names.
    assert {f.name for f in stress.figures[:2]} == {"inflation_risk", "inflation_risk_base"}
    said = " ".join(c.statement for c in of_kind(packet, "disclosure"))
    assert "inflation risk" in said
    assert all(c.kind != "metric_worse" or c.label != "inflation risk" for c in packet.claims)
    # Larger with more paths funded under the stress is not worse, and not better.
    assert stress.direction is None
    for text, blocked in (
        ("Inflation risk is worse under the optimized plan.", True),
        ("Inflation risk is better under the optimized plan.", True),
        ("Inflation risk is larger. It is an improvement.", True),
        (
            "Inflation risk is larger, yet it is not worse, since the optimized plan funds "
            "more paths under the stress.",
            False,
        ),
    ):
        assert _forbidden(text, packet) is blocked, text


def test_a_reply_that_swaps_the_plans_in_a_stress_readings_counts_is_caught():
    packet = packet2(_stress(phased(*_converting()), 146.0))
    (stress,) = of_kind(packet, "stress")
    # Each funded count is its own pair; the count of stress paths comes last.
    assert stress.labels == ("inflation risk",) * 3
    assert stress.roles == ("optimized", "base") * 3 + ("count",)
    prose = code_written_prose(packet)
    assert output_guard(prose, packet).passed
    said = (
        "the optimized plan funds 199 without the stress and 146 under it; the base plan "
        "funds 196 and 145"
    )
    swapped = (
        "the optimized plan funds 196 without the stress and 145 under it; the base plan "
        "funds 199 and 146"
    )
    assert said in prose
    verdict = output_guard(prose.replace(said, swapped), packet)
    assert not next(c for c in verdict.checks if c.name == "plan_attribution").passed


def test_a_stress_reading_with_fewer_paths_funded_under_the_stress_is_worse():
    packet = packet2(_stress(phased(*_converting()), 140.0))
    (stress,) = of_kind(packet, "stress")
    assert stress.direction == "worse" and stress.forbids == ()
    assert (
        "Inflation risk is worse under the optimized plan, which funds fewer paths under the "
        "stress."
    ) in stress.statement


def test_a_smaller_stress_reading_without_more_paths_funded_is_not_called_better():
    # Smaller, with the same count funded under the stress.
    comparison = _stress(phased(*_converting()), 145.0)
    comparison = with_metric(comparison, "inflation_risk", 0.204, 0.20)
    packet = packet2(comparison)
    better = of_kind(packet, "metric_better")
    assert all("inflation risk" not in label for c in better for label in c.labels)
    assert of_kind(packet, "stress") == []
    # It is said, may-say, as smaller with the count both plans fund under the stress.
    (same,) = [c for c in of_kind(packet, "metric_same") if c.label == "inflation risk"]
    assert same.statement == (
        "Inflation risk is smaller: 20 points, against 20.4 points under the base plan; under "
        "the stress both plans fund 145 of the 250 stress paths."
    )
    verdict = output_guard("Inflation risk is better under the optimized plan.", packet)
    assert not next(c for c in verdict.checks if c.name == "forbidden_phrases").passed
    assert _forbidden("Inflation risk is smaller. This is an improvement.", packet)
    assert not _forbidden(
        "Inflation risk is smaller, but no better: both plans fund 145 of the 250 stress "
        "paths under the stress.",
        packet,
    )


def test_one_path_is_said_as_one_path():
    comparison = _success_lower()
    links = tuple(
        k.model_copy(update={"terms": {**k.terms, "only_optimized": 1.0, "only_base": 1.0}})
        if k.link_id == "success_paths"
        else k
        for k in comparison.links
    )
    only_base, only_optimized = comparison.path_evidence
    evidence = (
        only_base.model_copy(update={"paths": 1, "holds": 1, "rows": only_base.rows[:1]}),
        only_optimized.model_copy(update={"paths": 1, "holds": 0}),
    )
    packet = packet2(comparison.model_copy(update={"links": links, "path_evidence": evidence}))
    (success,) = [c for c in of_kind(packet, "metric_worse") if c.label == "probability of success"]
    assert (
        "The optimized plan funds 1 path the base plan does not, and the base plan funds 1 "
        "path the optimized plan does not. On that path only the base plan funds"
    ) in success.statement
    assert success.statement.count("It first falls short in 2055") == 1
    assert "all in" not in success.statement and "1 paths" not in success.statement
    (story,) = of_kind(packet, "paths")
    assert story.statement == (
        "On the one path only the optimized plan funds, the base plan had not paid more tax "
        "before the year it first fell short."
    )


def test_a_reply_that_swaps_the_plans_in_the_paths_each_alone_funds_is_caught():
    packet = packet2(_success_lower())
    (success,) = [c for c in of_kind(packet, "metric_worse") if c.label == "probability of success"]
    assert success.labels == ("probability of success",) * 2
    assert [f.display for f in success.figures[2:]] == ["4", "54"]
    prose = code_written_prose(packet)
    assert output_guard(prose, packet).passed
    said = "The optimized plan funds 4 paths the base plan does not, and the base plan funds 54"
    swapped = "The optimized plan funds 54 paths the base plan does not, and the base plan funds 4"
    assert said in prose
    verdict = output_guard(prose.replace(said, swapped), packet)
    assert not next(c for c in verdict.checks if c.name == "plan_attribution").passed


# disclosures, order and the reply -------------------------------------------------------


def test_the_disclosure_says_which_path_the_phase_figures_are_on():
    packet = packet2(phased(*_converting()))
    said = " ".join(c.statement for c in of_kind(packet, "disclosure"))
    assert (
        "The phase figures are on the average-return path, where every year earns the "
        "average returns the plan was solved at, in today's dollars."
    ) in said
    assert "Income here means income that tax is charged on." in said
    # The HSA rules only where a phase prints an HSA line.
    assert OWL_REPLAY.hsa not in said
    rows_b = plan(5, ages=(70,))
    rows_o = plan(5, ages=(70,), hsa_withdrawal=9_000.0)
    packet = packet2(phased(rows_b, rows_o))
    said = " ".join(c.statement for c in of_kind(packet, "disclosure"))
    assert OWL_REPLAY.hsa in said
    # The HSA line is worded as a rule, not as a decision.
    claim = next(c for c in of_kind(packet, "phase") if "HSA withdrawals" in c.statement)
    assert re.search(
        r"HSA withdrawals are higher: \$9,000 a year, against \$0 under the base plan, as the "
        r"plans' HSA rules differ: the optimized plan's rule spends it down from age 65, and the "
        r"base plan draws it last\.",
        claim.statement,
    )


def test_the_reply_order():
    comparison = with_weaknesses(
        _stress(phased(*_converting()), 140.0),
        (measure("income_valley", 3, True), measure("income_valley", 2, True)),
    )
    need = SpendingNeed(stated=80_000.0, judged_at=80_000.0, short=False)
    packet = packet2(comparison, optimization("maxBequest", need))
    kinds = [c.kind for c in packet.claims]
    order = [
        "headline",
        "need",
        "recommendation",
        "phase",
        "rollup",
        "metric_worse",
        "stress",
        "metric_better",
        "unfunded",
        "weakness",
        "options",
        "remaining_weaknesses",
        "disclosure",
        "protected",
    ]
    seen = [k for k in dict.fromkeys(kinds) if k in order]
    assert seen == [k for k in order if k in kinds]


def test_the_code_written_reply_is_the_must_say_prose_then_the_table():
    comparison = phased(*_converting())
    packet = packet2(comparison)
    prose = code_written_prose(packet)
    assert prose == "\n\n".join(c.statement for c in packet.claims if c.tag == "must_say")
    table = phase_table(comparison)
    assert code_written_reply(packet, table) == prose + "\n\n" + table


def test_the_phase_table_prints_every_printed_line_of_every_phase():
    table = phase_table(phased(*_converting()))
    lines = table.splitlines()
    assert lines[:3] == [
        "| | Optimized | Base |",
        "| --- | ---: | ---: |",
        "| **2026 to 2030, pre-Social Security years (5 years)** | | |",
    ]
    assert lines[3:10] == [
        "| Roth conversions | $40,000 | $0 |",
        "| Taxable income | $11,800 | $0 |",
        "| Bracket in most years | 10% (5 of 5) | No taxable income (5 of 5) |",
        "| Tax | $1,200 | $0 |",
        "| Effective tax rate | 2.7% | 0.0% |",
        "| Tax paid to date | $5,900 | $0 |",
        "| Savings held | $1,000,000 | $1,000,000 |",
    ]
    assert "| **2031 to 2040, full-benefit years (10 years)** | | |" in lines
    assert "| Pre-tax balance entering | $1,000,000 | $1,000,000 |" in lines


@pytest.mark.parametrize("rows", [_converting, lambda: _swap_rows(True), lambda: _short_rows(1)])
def test_each_phase_sections_rows_are_its_printed_lines(rows):
    from analyst_agent.explain import lines as L

    comparison = phased(*rows())
    table = phase_table(comparison).split("\n\n")[0]  # the legends follow a blank line
    sections = table.split("| **")[1:]
    assert len(sections) == len(comparison.phases)
    for phase, change, section in zip(comparison.phases, comparison.changes, sections, strict=True):
        names = [row.split("|")[1].strip() for row in section.splitlines()[1:]]
        want = []
        swaps = {s.line_id: s for s in change.swaps}
        for line in change.lines:
            if not line.printed:
                continue
            name = L.TABLE_NOUNS[line.line_id].format(year=phase.last_year)
            want.append(name)
            if line.line_id == "taxable_income" and change.bracket.printed:
                want.append(L.bracket_noun(change.bracket).removeprefix("The ").capitalize())
            if L.spans_shown(swaps.get(line.line_id), False):
                first, *rest = swaps[line.line_id].spans
                want.append(f"{name} through {first.last_year}")
                want += [f"{name} from {span.first_year}" for span in rest]
        assert names == want, phase.phase_id
        # An unprinted line has no row.
        for line in change.lines:
            if not line.printed:
                noun = L.TABLE_NOUNS[line.line_id].format(year=phase.last_year)
                assert noun not in names


def test_the_table_prints_swap_spans_and_rmds_as_of_which():
    table = phase_table(phased(*_swap_rows(True)))
    assert "| Pre-tax withdrawals | $30,000 | $25,000 |" in table
    assert "| Pre-tax withdrawals through 2030 | $30,000 | $50,000 |" in table
    assert "| Pre-tax withdrawals from 2031 | $30,000 | $0 |" in table
    base = plan(5, ages=(76,), rmd=30_000.0, pretax_withdrawal=30_000.0)
    optimized = plan(5, ages=(76,), rmd=10_000.0, pretax_withdrawal=30_000.0)
    assert "| Of which RMD | $10,000 | $30,000 |" in phase_table(phased(base, optimized))


@pytest.mark.parametrize(
    "rows",
    [
        _converting(),
        _swap_rows(True),
        _swap_rows(False),
        (
            plan(5, ages=(76,), rmd=30_000.0, pretax_withdrawal=30_000.0),
            plan(5, ages=(76,), rmd=10_000.0, pretax_withdrawal=30_000.0),
        ),
    ],
)
def test_the_code_written_prose_passes_the_guard(rows):
    packet = packet2(phased(*rows))
    prose = code_written_prose(packet)
    verdict = output_guard(prose, packet)
    assert verdict.passed, [c for c in verdict.checks if not c.passed]
    plain = " ".join(c.statement for c in packet.claims if c.tag != "never_say")
    verdict = output_guard(plain, packet)
    assert verdict.passed, [c for c in verdict.checks if not c.passed]


def test_the_tagged_prose_passes_the_guard():
    tag = WeaknessTag(
        weakness_id="income_valley",
        label="Income valley",
        status="resolved",
        relation="addresses",
        phase_id="pre_ss",
        line_id="roth_conversion",
    )
    packet = packet2(_tagged(False, tag))
    verdict = output_guard(code_written_prose(packet), packet)
    assert verdict.passed, [c for c in verdict.checks if not c.passed]


# the most impactful change and savings by account (build step 5b) --------------------

from analyst_agent.explain.claims import build_packet as build_packet_1  # noqa: E402
from analyst_agent.explain.packet2 import ALREADY_IN_ORDER, METHOD, TAX_STATUS  # noqa: E402
from analyst_agent.explain.table import ACCOUNT_LEGEND, LABEL_LEGEND, LABEL_ROW  # noqa: E402
from analyst_agent.phases import effects, rules  # noqa: E402
from test_phases import ZERO_DRAWS, FakeUndo, _first, _thirty  # noqa: E402

# The plan's draws less the replay's over the five years: less pre-tax, more Roth.
MIX = {(0, "withdrawals"): {**ZERO_DRAWS, "pretax": 100_000.0, "roth": -100_000.0}}
GOAL = "the estate after heirs' tax on the average-return path"
SPEND = "what the plan can spend a year on the average-return path"
MIX_PHRASE = (
    "drawing less from pre-tax accounts and more from Roth accounts than its fallback order would"
)


def _mixed_rows(**balances):
    """The optimized plan converts $40,000 a year and draws $20,000 a year less from
    pre-tax accounts and $20,000 more from Roth in its first five years; the lead is the
    conversions."""
    base = _thirty(pretax_withdrawal=_first(40_000.0), **balances)
    optimized = _thirty(
        roth_conversion=_first(40_000.0),
        pretax_withdrawal=_first(20_000.0),
        roth_withdrawal=_first(20_000.0),
        **balances,
    )
    return base, optimized


def undone(handle, rows=None):
    """The phased comparison with the undo links ``handle`` gives."""
    comparison = phased(*(rows or _mixed_rows()))
    links, status = effects.undo_links(
        comparison.phases, comparison.changes, handle, estate_after=handle.estate
    )
    return comparison.model_copy(update={"links": comparison.links + links, "undo": status})


def _handle(conversions, withdrawals, **kwargs):
    return FakeUndo(
        effect={(0, "conversions"): conversions, (0, "withdrawals"): withdrawals},
        draws=MIX,
        **kwargs,
    )


def _effects_of(claim):
    return [
        (f.name, f.display)
        for f, r in zip(claim.figures, claim.roles, strict=True)
        if r == "effect"
    ]


def _guarded(packet):
    verdict = output_guard(code_written_prose(packet), packet)
    assert verdict.passed, [c for c in verdict.checks if not c.passed]
    return verdict


def test_packet_two_is_version_4():
    assert PACKET2_VERSION == "4"


def test_the_conversions_label_is_said_after_the_decisions_with_its_effect():
    packet = packet2(undone(_handle(9_000.0, 2_000.0)))
    claim = phase_claim(packet, "pre_ss")
    label = (
        f"Of the changes in these years, the Roth conversions add the most to {GOAL}: with "
        "no conversions in these years, and every other year left to the optimized plan's "
        "rules, that estate would be $9,000 lower."
    )
    assert claim.statement.endswith(
        "Roth withdrawals are higher: $20,000 a year, against $0 under the base plan. " + label
    )
    assert _effects_of(claim) == [("pre_ss.effect_conversions", "$9,000")]
    # The effect is neither plan's own figure: it is an anchor, never a line's side.
    assert "$9,000" in claim.anchors
    assert all(line.optimized.display != "$9,000" for line in claim.lines)
    (requirement,) = [r for r in claim.requires if r.name == "label:pre_ss"]
    assert requirement.near == ("$9,000",)
    _guarded(packet)


def test_a_withdrawal_label_on_a_spending_plan_names_what_the_mix_takes_out():
    handle = _handle(100.0, 700.0, goal="spending", own=60_000.0)
    packet = packet2(undone(handle))
    claim = phase_claim(packet, "pre_ss")
    assert (
        f"Of the changes in these years, {MIX_PHRASE} adds the most to {SPEND}: with these "
        "years' withdrawals taken in the optimized plan's fallback order instead (the RMD "
        "first, then taxable, then pre-tax, then the HSA for medical costs, then Roth, then "
        "the rest of the HSA), and every other year left to its rules, it would be able to "
        "spend $700 a year less."
    ) in claim.statement
    # The lead, the conversions, moves spending by $500 a year or less: said, may-say.
    assert claim.statement.endswith(
        "Taking these years' Roth conversions out instead would change it by no more than "
        "$500 a year."
    )
    assert _effects_of(claim) == [("pre_ss.effect_withdrawals", "$700 a year")]
    _guarded(packet)


def test_a_label_that_is_not_the_lead_says_its_own_line_first():
    """Here the lead is the conversions and the label the withdrawal mix: the mix's
    lines are must-say and sit just before the label sentence."""
    packet = packet2(undone(_handle(200.0, 7_000.0)))
    claim = phase_claim(packet, "pre_ss")
    must = [line.line_id for line in claim.lines if line.must_say]
    assert must[:3] == ["roth_conversion", "pretax_withdrawal", "roth_withdrawal"]
    assert re.search(
        r"Pre-tax withdrawals are lower: \$20,000 a year, against \$40,000 under the base "
        r"plan\. Roth withdrawals are higher: \$20,000 a year, against \$0 under the base plan\. "
        r"Of the changes in these years, drawing less",
        claim.statement,
    )
    assert (
        "Taking these years' Roth conversions out instead would change it by no more than "
        "$500." in claim.statement
    )
    # Never "by $500": the guard reads "by" and a figure as a change's size, and a plan's
    # own line can be $500 too (five plans read so before the wording changed).
    assert not re.search(r"\bby \$500\b", claim.statement)


def test_a_near_tie_names_both_changes_and_both_figures():
    packet = packet2(undone(_handle(9_000.0, 9_300.0)))
    claim = phase_claim(packet, "pre_ss")
    assert claim.statement.endswith(
        "Each taken out of these years, with every other year left to the optimized plan's "
        f"rules, the Roth conversions and the withdrawal mix would lower {GOAL} by about the "
        "same: $9,000 and $9,300."
    )
    assert _effects_of(claim) == [
        ("pre_ss.effect_conversions", "$9,000"),
        ("pre_ss.effect_withdrawals", "$9,300"),
    ]
    _guarded(packet)


def test_no_label_is_said_in_the_phase_may_say_and_once_in_the_disclosures():
    packet = packet2(undone(_handle(400.0, -2_000.0)))
    claim = phase_claim(packet, "pre_ss")
    sentence = f"No single change taken out of these years would lower {GOAL} by more than $500."
    assert claim.statement.endswith(sentence)
    assert not _effects_of(claim) and not [r for r in claim.requires if r.name.startswith("label")]
    disclosures = of_kind(packet, "disclosure")
    (once,) = [c for c in disclosures if c.statement.startswith("Where a phase names no change")]
    assert once.tag == "must_say" and once.anchors == ("$500",)
    assert once.statement == (
        "Where a phase names no change that adds the most, no single change taken out of its "
        f"years would lower {GOAL} by more than $500."
    )
    assert [r.name for r in once.requires] == ["label_none"]
    # No label, so the method is not said.
    assert METHOD not in " ".join(c.statement for c in disclosures)
    _guarded(packet)


def test_a_mix_that_takes_nothing_out_says_the_withdrawals_follow_the_fallback_order():
    base = _thirty(pretax_withdrawal=_first(40_000.0))
    optimized = _thirty(pretax_withdrawal=_first(20_000.0), roth_withdrawal=_first(20_000.0))
    handle = FakeUndo(effect={(0, "withdrawals"): 0.2})
    comparison = undone(handle, (base, optimized))
    packet = packet2(comparison)
    claim = phase_claim(packet, "pre_ss")
    assert claim.statement.endswith(ALREADY_IN_ORDER)
    assert "No single change" not in claim.statement
    assert (
        f"| {LABEL_ROW} | None: withdrawals already in the fallback order | |"
        in phase_table(comparison).splitlines()
    )


def test_every_tested_phase_labelled_means_no_none_disclosure_and_the_method_is_said():
    packet = packet2(undone(_handle(9_000.0, 2_000.0)))
    said = [c.statement for c in of_kind(packet, "disclosure")]
    assert not [s for s in said if s.startswith("Where a phase names no change")]
    (method,) = [c for c in of_kind(packet, "disclosure") if c.statement == METHOD]
    # May-say, as the spec has it: the model may say it, the code-written prose does not.
    assert method.tag == "may_say"
    assert METHOD not in code_written_prose(packet)


def test_the_disclosures_come_in_the_spec_order_with_the_may_say_ones_last():
    """The paths and the average-return path first, then the once-per-plan no-label
    sentence, then the may-say method and tax status."""
    balances = dict(
        tax_deferred_balance=[600_000.0 - 1_000.0 * i for i in range(30)],
        roth_balance=[100_000.0 + 2_000.0 * i for i in range(30)],
        taxable_balance=4.0,
        hsa_balance=0.0,
    )
    # The conversions label the first five years; the next five, where only the mix
    # moved, name no change.
    base = _thirty(pretax_withdrawal=[40_000.0] * 5 + [20_000.0] * 5 + [0.0] * 20, **balances)
    optimized = _thirty(
        roth_conversion=_first(40_000.0),
        pretax_withdrawal=_first(20_000.0),
        roth_withdrawal=_first(20_000.0, years=10),
        **balances,
    )
    handle = FakeUndo(
        effect={
            (0, "conversions"): 9_000.0,
            (0, "withdrawals"): 2_000.0,
            (5, "withdrawals"): -2_000.0,
        },
        draws={**MIX, (5, "withdrawals"): MIX[(0, "withdrawals")]},
    )
    comparison = undone(handle, (base, optimized))
    kinds = [
        effects.outcome(effects.link_of(comparison.links, p.phase_id), p).kind
        for p in comparison.phases[:2]
    ]
    assert kinds == ["label", "none"]
    packet = packet2(comparison)
    disclosures = of_kind(packet, "disclosure")
    order = [c.statement for c in disclosures]
    average = next(i for i, s in enumerate(order) if "average-return path" in s and "$500" not in s)
    none = next(i for i, s in enumerate(order) if s.startswith("Where a phase names no change"))
    assert average < none < order.index(METHOD) < order.index(TAX_STATUS) == len(order) - 1
    assert [c.tag for c in disclosures[-2:]] == ["may_say", "may_say"]
    prose = code_written_prose(packet)
    assert METHOD not in prose and TAX_STATUS not in prose
    assert prose.index("average-return path") < prose.index("Where a phase names no change")
    _guarded(packet)


def test_a_change_whose_removal_leaves_the_need_unfunded_is_not_said_or_shown():
    handle = FakeUndo(effect={(0, "withdrawals"): 9_000.0}, short={(0, "conversions")}, draws=MIX)
    comparison = undone(handle)
    packet = packet2(comparison)
    claim = phase_claim(packet, "pre_ss")
    assert "the most" not in claim.statement and "No single change" not in claim.statement
    assert LABEL_ROW not in phase_table(comparison)
    assert not [c for c in of_kind(packet, "disclosure") if "names no change" in c.statement]


def test_the_table_opens_a_tested_phase_with_its_label_and_explains_it_below():
    comparison = undone(_handle(9_000.0, 2_000.0))
    lines = phase_table(comparison).splitlines()
    assert lines[2:4] == [
        "| **2026 to 2030, pre-Social Security years (5 years)** | | |",
        f"| {LABEL_ROW} | Roth conversions: adds $9,000 | |",
    ]
    # An untested phase has no row.
    assert sum(LABEL_ROW in line for line in lines) == 1
    assert lines[-1] == LABEL_LEGEND and lines[-2] == ""
    spending = undone(_handle(100.0, 700.0, goal="spending", own=60_000.0))
    assert f"| {LABEL_ROW} | Withdrawal mix: adds $700 a year | |" in phase_table(spending)
    tie = undone(_handle(9_000.0, 9_300.0))
    assert (
        f"| {LABEL_ROW} | About the same: Roth conversions $9,000, withdrawal mix $9,300 | |"
        in phase_table(tie)
    )
    none = undone(_handle(400.0, -2_000.0, goal="spending", own=60_000.0))
    assert f"| {LABEL_ROW} | None adds more than $500 a year | |" in phase_table(none)


def test_without_undo_links_nothing_is_labelled():
    comparison = phased(*_mixed_rows())
    assert comparison.undo is None
    packet = packet2(comparison)
    assert "the most" not in phase_claim(packet, "pre_ss").statement
    assert LABEL_ROW not in phase_table(comparison)
    assert METHOD not in " ".join(c.statement for c in of_kind(packet, "disclosure"))


def test_packet_one_is_unchanged_by_the_undo_links():
    plain = phased(*_mixed_rows())
    labelled = undone(_handle(9_000.0, 2_000.0))
    one = build_packet_1(plain, request_id="r", packet_id="p", market_set="loop-v0")
    other = build_packet_1(labelled, request_id="r", packet_id="p", market_set="loop-v0")
    assert one == other


def test_a_reply_that_drops_the_label_or_its_path_is_caught():
    packet = packet2(undone(_handle(9_000.0, 2_000.0)))
    prose = code_written_prose(packet)
    said = (
        "the Roth conversions add the most to the estate after heirs' tax on the "
        "average-return path"
    )
    assert said in prose
    sentence = (
        f"the Roth conversions add the most to {GOAL}: with no conversions in these years, and "
        "every other year left to the optimized plan's rules, that estate would be $9,000 lower."
    )
    assert sentence in prose
    for reworded in (
        prose.replace("on the average-return path: with no conversions", ": with no conversions"),
        prose.replace("the Roth conversions add the most", "the withdrawal mix adds the most"),
        # The rank said of the other change, this one named after it across a comma.
        prose.replace(
            sentence,
            f"the withdrawal mix adds the most to {GOAL}, more than the Roth conversions, "
            "which would leave that estate $9,000 lower if taken out.",
        ),
        # The rank denied.
        prose.replace(
            sentence,
            f"the Roth conversions do not add the most to {GOAL}; taken out, that estate would "
            "be $9,000 lower.",
        ),
        # The path far from the rank and the figure.
        prose.replace(
            sentence, "the Roth conversions add the most. That estate would be $9,000 lower."
        ),
    ):
        verdict = output_guard(reworded, packet)
        assert not verdict.passed
        assert any("label:pre_ss" in str(c) for c in verdict.checks if not c.passed)


def test_a_label_split_into_two_sentences_still_passes():
    """The rank in one sentence and the figure in the next, either way round."""
    packet = packet2(undone(_handle(9_000.0, 2_000.0)))
    prose = code_written_prose(packet)
    rank = f"the Roth conversions add the most to {GOAL}"
    rest = (
        "with no conversions in these years, and every other year left to the optimized "
        "plan's rules, that estate would be $9,000 lower."
    )
    assert f"{rank}: {rest}" in prose
    for reworded in (
        prose.replace(f"{rank}: {rest}", f"{rank}. With {rest[len('with ') :]}"),
        prose.replace(
            f"Of the changes in these years, {rank}: {rest}",
            f"With {rest[len('with ') :]} Of the changes in these years, {rank}.",
        ),
        prose.replace(
            rank, "the most impactful change is the Roth conversions, on the average-return path"
        ),
    ):
        verdict = output_guard(reworded, packet)
        assert verdict.passed, [c for c in verdict.checks if not c.passed]


def test_a_near_tie_said_with_a_rank_is_caught():
    packet = packet2(undone(_handle(9_000.0, 9_300.0)))
    prose = code_written_prose(packet)
    tie = (
        "Each taken out of these years, with every other year left to the optimized plan's "
        f"rules, the Roth conversions and the withdrawal mix would lower {GOAL} by about the "
        "same: $9,000 and $9,300."
    )
    assert tie in prose
    for reworded in (
        prose.replace(
            tie,
            f"The Roth conversions add the most to {GOAL}: $9,000, with the withdrawal mix a "
            "similar $9,300.",
        ),
        prose.replace(tie, "The Roth conversions add the most here. " + tie),
    ):
        verdict = output_guard(reworded, packet)
        assert not verdict.passed
        assert any("tie_most:pre_ss" in str(c) for c in verdict.checks if not c.passed)
    # "Neither adds the most" is no rank.
    assert output_guard(
        prose.replace(tie, tie + " Neither adds the most on its own."), packet
    ).passed


def test_the_no_label_disclosure_said_the_other_way_round_is_caught():
    packet = packet2(undone(_handle(400.0, -2_000.0)))
    prose = code_written_prose(packet)
    said = (
        "Where a phase names no change that adds the most, no single change taken out of its "
        f"years would lower {GOAL} by more than $500."
    )
    assert said in prose
    inverted = prose.replace(
        said,
        "In these years, every change taken out would lower the estate by more than $500, and "
        "no change is shown.",
    )
    verdict = output_guard(inverted, packet)
    assert not verdict.passed
    assert any("label_none_every" in str(c) for c in verdict.checks if not c.passed)


def test_the_account_lines_print_under_savings_held_and_are_never_must_say():
    balances = dict(
        tax_deferred_balance=[600_000.0 - 1_000.0 * i for i in range(30)],
        roth_balance=[100_000.0 + 2_000.0 * i for i in range(30)],
        taxable_balance=4.0,
        hsa_balance=0.0,
    )
    comparison = phased(*_mixed_rows(**balances))
    packet = packet2(comparison)
    for claim in of_kind(packet, "phase"):
        held = [line for line in claim.lines if line.line_id in rules.ACCOUNT_LINES]
        assert held and not [line for line in held if line.must_say]
    lines = phase_table(comparison).splitlines()
    at = lines.index("| Savings held | $704,004 | $704,004 |")
    assert lines[at + 1 : at + 4] == [
        "| Of which pre-tax | $596,000 | $596,000 |",
        "| Of which taxable (market value) | $4 | $4 |",
        "| Of which Roth | $108,000 | $108,000 |",
    ]
    # Both plans hold no HSA money: no row.
    assert "| Of which HSA |" not in "\n".join(lines)
    assert lines[-1] == ACCOUNT_LEGEND
    (status,) = [c for c in of_kind(packet, "disclosure") if c.statement == TAX_STATUS]
    assert status.tag == "may_say" and TAX_STATUS not in code_written_prose(packet)
    _guarded(packet)


def test_the_code_words_hold_no_number_and_no_cause_word_and_replays_say_would():
    assert not re.search(r"\d", TAX_STATUS) and not re.search(r"\d", METHOD)
    for words in (TAX_STATUS, METHOD):
        assert not re.search(r"\b(?:so|because|since|therefore|thus|hence|due to)\b", words, re.I)
    for handle in (
        _handle(9_000.0, 2_000.0),
        _handle(100.0, 700.0, goal="spending", own=60_000.0),
        _handle(9_000.0, 9_300.0),
        _handle(400.0, -2_000.0),
    ):
        claim = phase_claim(packet2(undone(handle)), "pre_ss")
        (link,) = [k for k in claim.links if k.link_id == effects.LINK_ID]
        assert "would" in link.sentence
        # "A year" only on a spending plan's effect.
        assert (" a year less" in link.sentence) is (handle.goal == "spending")
    # The one replay sentence without "would": a mix that takes nothing out, the phase's
    # only test, says no figure, as the spec words it.
    base = _thirty(pretax_withdrawal=_first(40_000.0))
    optimized = _thirty(pretax_withdrawal=_first(20_000.0), roth_withdrawal=_first(20_000.0))
    claim = phase_claim(
        packet2(undone(FakeUndo(effect={(0, "withdrawals"): 0.2}), (base, optimized))), "pre_ss"
    )
    (link,) = [k for k in claim.links if k.link_id == effects.LINK_ID]
    assert link.sentence == ALREADY_IN_ORDER and not re.search(r"\d", link.sentence)


def test_the_effect_figures_are_after_heirs_tax_and_nothing_undone_is_before_it():
    comparison = undone(_handle(9_000.0, 9_300.0))
    packet = packet2(comparison)
    (link,) = [k for k in comparison.links if k.link_id == effects.LINK_ID]
    for claim in packet.claims:
        for figure, role in zip(claim.figures, claim.roles, strict=True):
            if role == "effect":
                change = figure.name.rsplit("effect_", 1)[1]
                assert figure.value == link.terms[change]
            assert (
                "undone" not in figure.name
                and "before" not in figure.name.split(".")[-1]
                or (claim.kind == "rollup")
            )


# real records ------------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent
RECORDS = ("IV-1_r0", "BU-1_r0", "BR-7_r3", "SR-1_r4", "SR-5_r10")


@pytest.fixture(scope="module")
def owl_packets():
    """Each record through the harness as the benchmark runs it, with packet 2 rebuilt
    here beside the packet the harness served."""
    pytest.importorskip("owlplanner")
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from benchmark.mvp1 import records
    from benchmark.mvp1.convert import record_to_plan

    from analyst_agent import Analyst
    from analyst_agent.bootstrap import build_deps
    from analyst_agent.config import Settings
    from analyst_agent.contracts import OptimizeResult, RunRecord
    from analyst_agent.engines.owl import owl_engines
    from analyst_agent.logs import MemoryLog

    engines = owl_engines(Settings())
    settings = Settings(
        engines="owl", weaknesses="interim", policy="scripted", market_set="loop-v0"
    )
    out = {}
    for rid in RECORDS:
        spec, _ = records.split_id(rid)
        document = record_to_plan(records.record(rid), rid, spec=spec).plan
        log = MemoryLog()
        response = Analyst(build_deps(settings, engines=engines, log=log)).run(document)
        assert response.status == "answered", rid
        body = next(e.body for e in log.of("engine_run") if e.body["run_kind"] == "optimize")
        need = SpendingNeed.model_validate(body["need"]) if body["need"] else None
        record = RunRecord(
            run_id=body["run_id"],
            kind="optimize",
            subject=body["subject"],
            plan_id=response.plan_id,
            input_hash=body["input_hash"],
            version=body["engine_version"],
            optimize=OptimizeResult(
                strategy_id="s",
                plan_id=response.plan_id,
                yearly=(),
                objective=body["objective"],
                objective_value=body["objective_value"] or 0.0,
                need=need,
            ),
        )
        comparison = response.comparison
        packet = build_packet2(
            comparison,
            request_id=response.request_id,
            packet_id="p2",
            market_set="loop-v0",
            optimization=record,
            rule_words=OWL_REPLAY,
        )
        out[rid] = (comparison, packet, response)
    return out


@pytest.mark.parametrize("rid", RECORDS)
def test_on_real_records_each_seeded_error_is_caught(owl_packets, rid):
    from benchmark.mvp1 import guard_seeds

    _, packet, _ = owl_packets[rid]
    # Only the seeds that fit this packet are applied; each one applied must be caught.
    results = guard_seeds.run(packet)
    assert results and set(results) <= set(guard_seeds.SEEDS)
    missed = [name for name, r in results.items() if not r["caught"]]
    assert not missed, missed


@pytest.mark.parametrize("rid", RECORDS)
def test_on_real_records_each_truthful_rewording_passes(owl_packets, rid):
    from benchmark.mvp1 import guard_seeds

    _, packet, _ = owl_packets[rid]
    reworded = guard_seeds.reworded(packet)
    assert reworded and set(reworded) <= set(guard_seeds.REWORDINGS)
    assert not {name: failed for name, failed in reworded.items() if failed}


@pytest.mark.parametrize("rid", RECORDS)
def test_on_real_records_the_code_written_reply_passes_and_leaks_nothing(owl_packets, rid):
    comparison, packet, response = owl_packets[rid]
    # The harness serves packet 2: the claims rebuilt here, and the table after the text.
    assert response.claims.claims == packet.claims
    assert response.table == phase_table(comparison)
    assert response.text.endswith("\n\n" + response.table)
    prose = code_written_prose(packet)
    verdict = output_guard(prose, packet)
    assert verdict.passed, [c for c in verdict.checks if not c.passed]
    table = phase_table(comparison)
    text = " ".join(c.statement for c in packet.claims if c.tag != "never_say") + table
    for term in PROTECTED_TERMS:
        assert term.lower() not in text.lower(), term
    for pattern in THRESHOLD_LANGUAGE:
        assert not pattern.search(text), pattern.pattern
    # Each phase is one claim, in time order, and a must-say phase gives its span.
    phases = of_kind(packet, "phase")
    assert [c.phase_id for c in phases] == [p.phase_id for p in comparison.phases]
    for claim in phases:
        if claim.tag == "must_say":
            assert claim.span in claim.anchors


def test_the_worked_example_table(owl_packets):
    comparison, packet, _ = owl_packets["IV-1_r0"]
    table = phase_table(comparison)
    for row in (
        "| **2026 to 2032, pre-Social Security years (7 years)** | | |",
        "| Roth conversions | $84,100 | $0 |",
        "| Bracket in most years | 12% (7 of 7) | No taxable income (6 of 7) |",
        "| Paths funded through 2032 | 1,000 | 1,000 |",
        "| **2033 to 2038, full-benefit years (6 years; 2033 is a part year of benefits)** | | |",
        "| **2039 to 2049, early RMD years (11 years)** | | |",
        "| Of which RMD | $33,700 | $86,900 |",
        "| Surplus reinvested | $0 | $30,100 |",
        "| Pre-tax balance entering | $884,730 | $1,945,182 |",
        "| **2050 to 2059, last ten years (10 years)** | | |",
        "| Paths funded through 2059 | 790 | 777 |",
    ):
        assert row in table.splitlines(), row
    first = phase_claim(packet, "pre_ss")
    assert first.statement.startswith(
        "2026 to 2032: pre-Social Security years (7 years). Roth conversions are higher: "
        "$84,100 a year, against $0 under the base plan."
    )
    assert "Weakness" in first.statement and "Income valley" in first.statement
    early = phase_claim(packet, "early_rmd")
    assert "$884,730, against $1,945,182 under the base plan" in early.statement
    (rollup,) = of_kind(packet, "rollup")
    assert rollup.statement.startswith(
        "Lifetime tax is lower: $280,981, against $353,805 under the base plan"
    )
    assert "for good after 2051" in rollup.statement


def test_the_worked_example_labels_are_said_and_shown(owl_packets):
    comparison, packet, _ = owl_packets["IV-1_r0"]
    goal = "the estate after heirs' tax on the average-return path"
    assert (
        f"Of the changes in these years, the Roth conversions add the most to {goal}: with no "
        "conversions in these years, and every other year left to the optimized plan's rules, "
        "that estate would be $232,163 lower."
    ) in phase_claim(packet, "pre_ss").statement
    early = phase_claim(packet, "early_rmd").statement
    assert re.search(
        r"Roth conversions are higher: \$2,700 a year, against \$0 under the base plan\. Of the "
        r"changes in these years, the Roth conversions add the most .* that estate would be "
        r"\$9,549 lower\. These years' withdrawals already follow the optimized plan's "
        r"fallback order\.",
        early,
    )
    assert phase_claim(packet, "last_ten").statement.count(ALREADY_IN_ORDER) == 1
    (once,) = [c for c in of_kind(packet, "disclosure") if "names no change" in c.statement]
    assert once.statement == (
        "Where a phase names no change that adds the most, no single change taken out of its "
        f"years would lower {goal} by more than $500."
    )
    lines = phase_table(comparison).splitlines()
    for row in (
        f"| {LABEL_ROW} | Roth conversions: adds $232,163 | |",
        f"| {LABEL_ROW} | Roth conversions: adds $9,549 | |",
        f"| {LABEL_ROW} | None: withdrawals already in the fallback order | |",
    ):
        assert row in lines, row
    comparison, packet, _ = owl_packets["BU-1_r0"]
    assert not [c for c in of_kind(packet, "disclosure") if "names no change" in c.statement]
    assert (
        "Of the changes in these years, drawing more from pre-tax accounts and less from Roth "
        "accounts than its fallback order would adds the most"
    ) in phase_claim(packet, "last_ten").statement
    assert f"| {LABEL_ROW} | Withdrawal mix: adds $37,089 | |" in phase_table(comparison)


def test_the_worked_example_spending_label(owl_packets):
    """SR-5_r10 (cashflow-phases.md), a plan judged at the most it can spend: before
    Social Security the withdrawal mix adds $516 a year; the other four tested phases
    name no change, and the disclosure takes its spending form."""
    comparison, packet, _ = owl_packets["SR-5_r10"]
    assert comparison.undo == "undo-1"
    linked = [k.phase_id for k in comparison.links if k.link_id == effects.LINK_ID]
    assert linked == [
        p.phase_id
        for p, c in zip(comparison.phases, comparison.changes, strict=True)
        if effects.tested(c)
    ]
    assert len(linked) == 5
    spend = "what the plan can spend a year on the average-return path"
    first = phase_claim(packet, "pre_ss").statement
    assert re.search(
        rf"Of the changes in these years, [^.:]*adds the most to {re.escape(spend)}: with these "
        r"years' withdrawals taken in the optimized plan's fallback order instead \(the RMD "
        r"first, [^)]*\), and every other year left to its rules, it would be able to spend "
        r"\$516 a year less\.",
        first,
    )
    lines = phase_table(comparison).splitlines()
    assert f"| {LABEL_ROW} | Withdrawal mix: adds $516 a year | |" in lines
    assert lines.count(f"| {LABEL_ROW} | None adds more than $500 a year | |") == 4
    (once,) = [c for c in of_kind(packet, "disclosure") if "names no change" in c.statement]
    assert once.statement.endswith(f"would lower {spend} by more than $500 a year.")


def test_the_worked_example_savings_by_account(owl_packets):
    """SR-1_r4 (cashflow-phases.md, "Savings by account at each phase end")."""
    comparison, _, _ = owl_packets["SR-1_r4"]
    sections = {
        re.match(r"(?:\d{4} to )?(\d{4})", s).group(1): s.splitlines()
        for s in phase_table(comparison).split("| **")[1:]
    }
    want = {
        "2030": [
            "| Savings held | $572,069 | $561,734 |",
            "| Of which pre-tax | $495,985 | $440,045 |",
            "| Of which Roth | $63,666 | $109,272 |",
            "| Of which HSA | $12,418 | $12,418 |",
        ],
        "2035": [
            "| Savings held | $408,688 | $383,356 |",
            "| Of which pre-tax | $394,748 | $246,782 |",
            "| Of which taxable (market value) | $4 | $0 |",
            "| Of which Roth | $0 | $122,637 |",
            "| Of which HSA | $13,937 | $13,937 |",
        ],
        "2047": [
            "| Savings held | $212,727 | $179,467 |",
            "| Of which pre-tax | $194,344 | $0 |",
            "| Of which Roth | $0 | $161,083 |",
            "| Of which HSA | $18,383 | $18,383 |",
        ],
    }
    for span, rows in want.items():
        lines = sections[span]
        at = lines.index(rows[0])
        assert lines[at : at + len(rows)] == rows, span
        assert not [r for r in lines[at + len(rows) :] if r.startswith("| Of which ")], span
    # Both plans hold nothing at the end: no account row.
    assert not [r for r in sections["2057"] if r.startswith("| Of which ") and "RMD" not in r]
