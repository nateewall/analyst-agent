"""Packet 2: the claims of the cashflow-phase explanation (build step 5).

Built and measured beside packet 1 at step 5; the harness serves it since step 6 (to
engines that name their replay rules, `RULE_WORDS`). It keeps every claim kind of
packet 1 and adds, from the comparison's phases:

- one ``phase`` claim per phase, in time order: its span, its lead decision against the
  base plan, the base plan's withdrawal order for those years, its impact (the bracket,
  else the tax with the effective rate, else the tax), the causes code tested (links),
  the rule, cover and tagged lines that moved, and the weaknesses tagged in it;
- the ``rollup`` claim: lifetime tax with its split at the first RMD year, the year the
  running total of tax falls below the base plan's for good, the estate on the
  average-return path;
- what reads worse or larger (`phases.readings`): lower success with the paths only the
  base plan funds and the path facts on them, larger severity with the like-for-like
  figures, lower sustainable spending, lower net to heirs, each with its cause or the
  no-cause sentence; and a ``stress`` claim for a stress reading that is larger or funds
  fewer paths under the stress;
- each weakness claim's closing: where its change is;
- in each changed phase the optimized plan's replay tested, its most impactful change
  (`phases.effects`): the change that adds the most to the plan's goal on the
  average-return path, sized with that change taken out of the phase's years and every
  other year left to the plan's rules, said with "would" and no cause word; once per
  plan, where a tested phase names none, a disclosure that says so; and the method and
  the savings' tax status among the disclosures.

Every line is said in one shape ("{Noun} is higher: {optimized}, against {base} under
the base plan.", `lines`). A cause is written only from a link that passed, "because"
only where it says because; a worse or larger reading with no tested cause ends with the
no-cause sentence. Without phases the packet is packet 1's.

The code-written reply is the must-say claims in this order (`render.code_written_prose`)
followed by the phase table (`table.phase_table`).
"""

import re
from dataclasses import dataclass

from ..contracts import (
    Comparison,
    ExplanationPacket,
    Figure,
    FigureRole,
    Line,
    Link,
    MetricChange,
    Phase,
    PhaseChange,
    Requirement,
    RunRecord,
    WeaknessTag,
)
from ..phases import effects, readings, rules, tags
from . import lines as L
from .claims import (
    METRIC_MEANINGS,
    METRIC_WORSE_TAG,
    _better,
    _disclosure,
    _figure,
    _headline,
    _metric_figures,
    _need_claims,
    _Packet,
    _packet,
    _protected,
    _recommendation,
    _remaining,
    _unfunded,
    _weaknesses,
    anchor_of,
    build_packet,
    library_words_fit,
)
from .guard import _anchor_pattern, output_guard
from .render import code_written_prose, plain_render

# The version of packet 2's claims. Raise it whenever the same comparison would give a
# different packet 2.
# 3 (step 5b): the most impactful label, its disclosure and method, and the account lines.
# 4 (step 6): a span line's noun names its span ("Pre-tax withdrawals through 2042").
PACKET2_VERSION = "4"
# The packet on the manifest of a run whose engines name their replay rules: packet 2,
# served since cashflow phases build step 6, with its claims' version (packet 1's claims
# when a comparison has no phases).
SERVED_PACKET2 = f"2.{PACKET2_VERSION}"

NO_CAUSE = "The run does not show which change in the plan leads to this."
AVERAGE_PATH = (
    "The phase figures are on the average-return path, where every year earns the "
    "average returns the plan was solved at, in today's dollars."
)
INCOME = "Income here means income that tax is charged on."
SAME_DECISIONS = "Conversions and withdrawals are about the same as under the base plan."


@dataclass(frozen=True)
class RuleWords:
    """The replay's rules, in words: the base plan's withdrawal order without and with
    an RMD in the years, and the HSA rules of both plans. The comparison does not say
    which rule replayed the base plan, so the caller passes them."""

    base_order: str
    base_order_rmd: str
    hsa: str
    hsa_clause: str
    # The optimized plan's fallback order: how it meets a year with its planned taxable,
    # pre-tax and Roth withdrawals taken out (the most impactful label's replay).
    fallback_order: str


# The Owl replay: the base plan is B0h, the optimized plan's HSA rule spends it down.
OWL_REPLAY = RuleWords(
    base_order=(
        "The base plan, by its fixed order, makes no conversions and draws from taxable, "
        "pre-tax and Roth accounts in that order, and its HSA last."
    ),
    base_order_rmd=(
        "The base plan, by its fixed order, makes no conversions and draws its RMD first, "
        "then from taxable, pre-tax and Roth accounts in that order, and its HSA last."
    ),
    hsa=(
        "Both plans may draw the HSA for any use from age 65, the part above the year's "
        "medical costs taxed as income; the base plan draws it last, and the optimized "
        "plan's rule spends it down from age 65."
    ),
    hsa_clause=(
        "as the plans' HSA rules differ: the optimized plan's rule spends it down from age 65, "
        "and the base plan draws it last"
    ),
    fallback_order=(
        "the RMD first, then taxable, then pre-tax, then the HSA for medical costs, then "
        "Roth, then the rest of the HSA"
    ),
)
# What says the base plan's order, in any wording that names the plan and its order.
ORDER_SAID = (r"\bbase plan\b[^.]{0,160}\border\b", r"\border\b[^.]{0,160}\bbase plan\b")
# What says the base plan draws its RMD first (beside "base plan"); "the first RMD year"
# is not it.
RMD_FIRST_SAID = (
    r"\b(?:RMDs?|required minimum distributions?)\b[^.;]{0,40}\bfirst\b",
    r"\bfirst\b[^.;]{0,30}\b(?:RMDs?|required minimum distributions?)\b(?!\s+years?\b)",
)
STATUS_SAID = {
    "resolved": r"\bresolved\b",
    "reduced": r"\bstill present\b|\bremains?\b",
    "grows": r"\bstill present\b|\bremains?\b",
    "new": r"\bnew\b",
}

MARKERS = {
    "first_benefit": "first year of Social Security benefits",
    "full_benefit": "first year of full Social Security benefits",
    "first_rmd": "first RMD year",
    "last_wages": "last year of wages",
    "last_penalty": "last year of the early-withdrawal penalty",
    "first_survivor": "first survivor year",
}
PARTS = {
    "roth_conversion": "Roth conversions",
    "pretax_withdrawal": "pre-tax withdrawals",
    "taxable_social_security": "taxable Social Security",
    "interest": "interest",
    "hsa_taxable": "taxed HSA withdrawals",
    "other_income": "other income",
}
# The impact a phase must name, by what it is: the words that name it.
IMPACT_NAMES = {
    "bracket": r"bracket",
    "effective_rate": r"effective (?:tax )?rate",
    "total_tax": r"tax(?:es)?",
}
# How the impact moved, in the words that say it, before or after its name; the gap
# between them may hold a figure with a decimal point.
MOVED_SAID = {"higher": r"(?:higher|more)", "lower": r"(?:lower|less)"}
GAP = r"(?:[^.;]|\.\d)"


def span_of(phase: Phase) -> str:
    """How text names a phase: "2026 to 2032", or "2030" for one year."""
    if phase.first_year == phase.last_year:
        return str(phase.first_year)
    return f"{phase.first_year} to {phase.last_year}"


def opening(phase: Phase) -> str:
    """The span, the phase's label and its length: "2026 to 2032, pre-Social Security
    years (7 years; 2026 is a part year of benefits)", the table's header."""
    part = "" if phase.part_year is None else f"; {phase.part_year} is a part year of benefits"
    label = phase.label[0].lower() + phase.label[1:]
    return f"{label} ({L.years_shown(phase.years)}{part})"


def _over(phase: Phase) -> str:
    """How a sentence opens on the phase's sums: "Over these years", or "In 2030" for one
    year."""
    if phase.first_year == phase.last_year:
        return f"In {phase.first_year}"
    return "Over these years"


def _paths(n: float) -> str:
    """ "1 path", "7 paths"."""
    return f"{_count(n)} {'path' if int(n) == 1 else 'paths'}"


def _listed(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _dollars(x: float) -> str:
    return rules.show_dollars(x)


class _Phase:
    """One phase claim as it is built: its statement parts, figures, links said."""

    def __init__(self, phase: Phase, change: PhaseChange) -> None:
        self.phase, self.change = phase, change
        self.prefix = phase.phase_id
        self.runs = {"base": phase.base.run_id, "optimized": phase.optimized.run_id}
        self.parts: list[str] = []
        self.pairs: list[tuple[Figure, Figure]] = []
        self.extra: list[tuple[Figure, FigureRole]] = []
        self.said: list[Link] = []
        self.anchors: list[str] = []
        # Whether the impact has its basis (a "because", the terms or the no-cause
        # sentence), and the tests that could give it one.
        self.based = False
        self.bare: tuple[tuple[str, str | None], ...] = ()

    def _make(self, name: str, value: float, display: str, subject: str) -> Figure:
        return Figure(
            name=f"{self.prefix}.{name}",
            value=value,
            unit="dollars",
            display=display,
            run_id=self.runs["optimized" if subject == "change" else subject],
        )

    def figure(self, name: str, value: float, subject: FigureRole) -> Figure:
        """A dollar figure said on its own: a change (``subject`` "change") or one
        plan's."""
        figure = self._make(name, value, _dollars(abs(value)), subject)
        self.extra.append((figure, subject))
        return figure

    def pair(self, name: str, optimized: float, base: float) -> tuple[Figure, Figure]:
        """Both plans' dollar figures said side by side."""
        o = self._make(name, optimized, _dollars(optimized), "optimized")
        b = self._make(f"{name}_base", base, _dollars(base), "base")
        self.pairs.append((o, b))
        return o, b

    def link_said(self, link: Link, sentence: str) -> None:
        self.said.append(link.model_copy(update={"sentence": sentence}))


def _because(link: Link | None, moved: str) -> str:
    if link is None or not link.because:
        return ""
    return f", because ordinary income is {moved}"


def _swap_sentence(swap, spans: list[Line], noun: str) -> str:
    if spans:
        parts = []
        for k, (span, item) in enumerate(zip(swap.spans, spans, strict=True)):
            lead = f"Through {span.last_year}" if k == 0 else f"from {span.first_year}"
            parts.append(f"{lead} {L.clause(item, L.lowered(noun))}")
        return "; ".join(parts) + "."
    return (
        f"{noun} are higher than under the base plan in {swap.years_higher} of these years "
        f"and lower in {swap.years_lower}."
    )


def _terms(built: _Phase, *links: Link, record: bool = True) -> None:
    """Links that passed without "because": their terms side by side, with no cause
    word. The bracket's and the tax's tests read the same sums, so one sentence says
    them for both. Where nothing else gives the impact its basis, a test that failed
    gives its terms too, not recorded as said (``record`` False)."""
    t = links[0].terms
    said = []
    for words, name in (
        ("ordinary income", "ordinary_income"),
        ("taxable income", "taxable_income"),
        ("federal income tax", "federal_tax"),
    ):
        o, b = built.pair(f"{name}_sum", t[f"{name}_optimized"], t[f"{name}_base"])
        said.append(f"{words} is {o.display}, against {b.display} under the base plan")
    sentence = _over(built.phase) + ", " + "; ".join(said) + "."
    built.parts.append(sentence)
    built.based = True
    if record:
        for link in links:
            built.link_said(link, sentence)


def _basis_of_tax(built: _Phase, *links: Link | None) -> None:
    """After the impact: the terms side by side for each test that passed without
    "because"; for higher tax with no test passed, the no-cause sentence. ``links[-1]``
    is the tax's test."""
    unsaid = [k for k in links if k is not None and not k.because]
    if unsaid:
        _terms(built, *unsaid)
    elif links[-1] is None:
        built.parts.append(NO_CAUSE)


def _impact(
    built: _Phase,
    items: dict[str, Line],
    links: dict[tuple[str, str | None], Link],
) -> list[Requirement]:
    """The impact sentence(s), and what keeps them in a reworded reply: the impact named
    with how it moved, and higher tax with its basis."""
    change = built.change
    tax, rate = items.get("total_tax"), items.get("effective_rate")
    conversions = change.line("roth_conversion").moved == "higher"
    required: tuple[str, str] | None = None
    if change.bracket.moved != "same" and "bracket" in items:
        link = links.get(("bracket_from_income", "bracket"))
        said = L.clause(items["bracket"]) + _because(link, change.bracket.moved) + "."
        built.parts.append(said)
        if link is not None and link.because:
            built.link_said(link, said)
            built.based = True
        built.bare = (("bracket_from_income", "bracket"),)
        required = ("bracket", change.bracket.moved)
        if tax is not None and tax.moved == "higher":
            tax_link = links.get(("bracket_from_income", "total_tax"))
            said = L.clause(tax) + _because(tax_link, "higher") + "."
            built.parts.append(said)
            if tax_link is not None and tax_link.because:
                built.link_said(tax_link, said)
            _basis_of_tax(built, link, tax_link)
            built.based = True
        else:
            if link is not None and not link.because:
                _terms(built, link)
            tax = None
        return _required(built, required, tax)
    if tax is None:
        return []
    moved = [x for x in (tax, rate) if x is not None and x.moved != "same"]
    if not moved:
        built.parts.append(L.sentence(tax))
        return []
    tax_link = links.get(("bracket_from_income", "total_tax")) if tax.moved != "same" else None
    rate_link = (
        links.get(("bracket_from_income", "effective_rate"))
        if rate is not None and rate.moved != "same"
        else None
    )
    rate_noun = "the effective tax rate"
    if rate is None:
        said = L.clause(tax) + _because(tax_link, tax.moved) + "."
        used = [tax_link]
    elif {tax.moved, rate.moved} == {"higher", "lower"}:
        # Tax up while the rate falls: conversions count as income, so the base grows
        # faster than the tax. Not the other way round.
        why = tax.moved == "higher" and rate.moved == "lower" and conversions
        said = (
            L.clause(tax)
            + _because(tax_link, tax.moved)
            + ", while "
            + L.clause(rate, rate_noun)
            + (", as conversions count as income" if why else "")
            + "."
        )
        used = [tax_link]
    else:
        direction = moved[0].moved
        links_used = [k for k in (tax_link, rate_link) if k is not None]
        because = bool(links_used) and all(k.because for k in links_used)
        said = (
            L.clause(tax)
            + ", and "
            + L.clause(rate, rate_noun)
            + (f", because ordinary income is {direction}" if because else "")
            + "."
        )
        used = links_used if because else []
    built.parts.append(said)
    for link in used:
        if link is not None and link.because:
            built.link_said(link, said)
            built.based = True
    if tax.moved == "higher":
        _basis_of_tax(built, tax_link)
        built.based = True
    built.bare = tuple(
        ("bracket_from_income", about)
        for about, x in (("total_tax", tax), ("effective_rate", rate))
        if x is not None and x.moved != "same"
    )
    if rate is not None and rate.moved != "same":
        required = ("effective_rate", rate.moved)
    elif tax.moved != "same":
        required = ("total_tax", tax.moved)
    return _required(built, required, tax)


def _required(
    built: _Phase, required: tuple[str, str] | None, tax: Line | None
) -> list[Requirement]:
    out = []
    if required is not None:
        name, moved = required
        words = IMPACT_NAMES[name]
        way = MOVED_SAID[moved]
        out.append(
            Requirement(
                name=f"impact:{built.prefix}",
                any_of=(
                    rf"\b{words}\b{GAP}{{0,80}}\b{way}\b",
                    rf"\b{way}\b{GAP}{{0,40}}\b{words}\b",
                ),
            )
        )
    if tax is not None and tax.moved == "higher":
        out.append(
            _basis(f"tax:{built.prefix}", anchor_of(tax.optimized), r"\bfederal income tax\b")
        )
    return out


def _income_parts(built: _Phase, link: Link | None) -> bool:
    """What taxable income moved by; whether a sentence was written."""
    if link is None or not link.passed:
        return False
    t = link.terms

    def more(field: str) -> float:
        return t[f"{field}_optimized"] - t[f"{field}_base"]

    sentences = []
    ordinary = more("ordinary_income")
    if round(ordinary) != 0:
        items = []
        for part, words in PARTS.items():
            gap = more(part)
            if round(gap) == 0:
                continue
            built.figure(f"{part}_change", gap, "change")
            items.append(f"{_dollars(abs(gap))} {'more' if gap > 0 else 'less'} {words}")
        built.figure("ordinary_income_change", ordinary, "change")
        way = "higher" if ordinary > 0 else "lower"
        said = f"{_over(built.phase)} ordinary income is {_dollars(abs(ordinary))} {way}"
        sentences.append(said + (": " + _listed(items) if items else "") + ".")
    deduction, taxable = more("deduction"), more("taxable_income")
    if round(deduction) != 0:
        built.figure("deduction_change", deduction, "change")
        built.figure("taxable_income_change", taxable, "change")
        sentences.append(
            f"The deduction used is {_dollars(abs(deduction))} "
            f"{'higher' if deduction > 0 else 'lower'}, and taxable income is "
            f"{_dollars(abs(taxable))} {'higher' if taxable > 0 else 'lower'} in all."
        )
    if sentences:
        built.parts.extend(sentences)
        built.link_said(link, " ".join(sentences))
    return bool(sentences)


def _rmd(built: _Phase, item: Line, links: dict[tuple[str, str | None], Link]) -> None:
    """The RMD line, with the lower balance entering the phase where it was tested."""
    link = links.get(("pretax_balance", None))
    if link is None or not link.passed:
        built.parts.append(L.sentence(item))
        return
    entering = built.change.line("pretax_entering")
    o, b = built.pair("pretax_entering", entering.optimized, entering.base)
    # The cause word only where the link says because; else the balance side by side.
    said = (
        L.clause(item)
        + (", because the" if link.because else "; the")
        + " pre-tax balance entering these years is lower: "
        + f"{o.display}, against {b.display} under the base plan."
    )
    before_o, before_b = link.terms["before_optimized"], link.terms["before_base"]
    o, b = built.pair("drawn_before", before_o, before_b)
    if link.because:
        said += (
            " The pre-tax balance entering these years is lower because more was converted "
            "or withdrawn from pre-tax accounts before them: "
            f"{o.display}, against {b.display} under the base plan."
        )
    else:
        # Drawn before carries under half of the gap: the terms side by side, no cause.
        said += (
            " Before these years, the optimized plan converted or withdrew "
            f"{o.display} from pre-tax accounts, against {b.display} under the base plan."
        )
    built.parts.append(said)
    built.link_said(link, said)


def _tag_form(tag: WeaknessTag) -> str | None:
    """The sentence form a tag takes; None for a resolved weakness whose measure grew
    here (``adds_to``), which none of the forms can say truly: that tag is left unsaid."""
    if tag.status == "resolved":
        return "resolved" if tag.relation == "addresses" else None
    if tag.status == "new":
        return "new"
    return "reduced" if tag.relation == "addresses" else "grows"


def _tag_requirements(built: _Phase, phase_tags: list[WeaknessTag]) -> list[Requirement]:
    """The tag sentence is must-say: each said tag's label with its status, and with the
    line that earned it, in one sentence."""
    out = []
    for tag in phase_tags:
        form = _tag_form(tag)
        if form is None:
            continue
        noun = re.escape(L.TAGGED[tag.line_id])
        for what, pattern in (("status", STATUS_SAID[form]), ("line", rf"\b{noun}\b")):
            out.append(
                Requirement(
                    name=f"tag:{built.prefix}:{tag.weakness_id}:{what}",
                    any_of=(pattern,),
                    near=(tag.label,),
                    same_sentence=True,
                )
            )
    return out


def _tag_sentences(built: _Phase, phase_tags: list[WeaknessTag]) -> list[str]:
    groups: dict[tuple[str, str], list[str]] = {}
    for tag in phase_tags:
        form = _tag_form(tag)
        if form is not None:
            groups.setdefault((form, tag.line_id), []).append(tag.label)
    out = []
    for (form, line_id), labels in groups.items():
        many = len(labels) > 1
        what = f"the {built.change.line(line_id).moved} {L.TAGGED[line_id]}"
        head = "Weaknesses" if many else "Weakness"
        listed = ", ".join(labels)
        if form == "resolved":
            out.append(f"{head} resolved with {what} here: {listed}.")
        elif form == "reduced":
            out.append(f"{head} reduced with {what} here, still present: {listed}.")
        elif form == "grows":
            verb = "grow" if many else "grows"
            out.append(f"{head} that {verb} with {what} here, still present: {listed}.")
        else:
            verb = "are" if many else "is"
            out.append(f"{head} that {verb} new with {what} here: {listed}.")
    return out


# The most impactful label (`phases.effects`). The goal a phase's changes are sized on.
GOALS = {
    False: "the estate after heirs' tax on the average-return path",
    True: "what the plan can spend a year on the average-return path",
}
ALREADY_IN_ORDER = "These years' withdrawals already follow the optimized plan's fallback order."
METHOD = (
    "To size a change, the optimized plan is replayed with that change taken out of those "
    "years and every other year left to its rules, which set each year's conversions and "
    "withdrawals as shares of what each account holds. Taking a change out can also change "
    "later years. The effects of separate changes do not add up."
)
TAX_STATUS = (
    "Pre-tax savings are taxed as income when withdrawn; Roth savings are not taxed when "
    "withdrawn under the rules the plan follows; HSA savings are not taxed when spent on "
    "medical costs; the taxable account is shown at market value, and tax falls on its "
    "income and gains."
)
# What keeps a label in a reworded reply: within two sentences in a row, one holding its
# figure or its rank, the figure, the change named as what ranks first, and the path.
# "Fallback order" names the withdrawal mix too: the phrase "drawing more from taxable
# accounts, less from ... than its fallback order would" ends with it.
CHANGE_SAID = {
    "conversions": r"\bconver(?:sions?|ts?|ting|ted)\b",
    "withdrawals": r"\b(?:withdraw\w*|draw\w*|fallback order)\b",
}
MOST_SAID = r"(?:\b(?:adds?|do(?:es)?) the most\b|\bmost impact(?:ful)?\b)"
NEGATION = r"(?:\b(?:not|never|no|neither|nor)\b|n't\b)"
AVERAGE_SAID = r"\baverage-return path\b"
SAME_SAID = r"(?:\babout the same\b|\bsimilar\w*)"
NONE_SAID = (r"\bno (?:single |one )?change\b", r"\bnone of (?:the|its) changes\b")
# The disclosure said the other way round: every change, or each, by more than $500.
EVERY_SAID = (r"\b(?:every|each|all(?: of)?(?: the| its)?) changes?\b[^.;:]{0,120}?more than\b",)


def _all_of(*patterns: str) -> str:
    """Every pattern, in any order, in the text searched: tried from its start only, which
    sees the whole text, so a text without them fails at once."""
    return r"\A" + "".join(rf"(?=[\s\S]*{p})" for p in patterns)


def _named_most(change: str) -> str:
    """The change named as what ranks first: its noun, then its rank ("the Roth
    conversions add the most"); or the rank, a verb that names what holds it, then the
    noun ("the change that adds the most here is the Roth conversions"). Between them no
    full stop, colon, semicolon or comma, no negation and no noun of the other change: so
    a reply that ranks the other change first, mentions this one only after it, or
    denies the rank does not pass."""
    other = next(p for p in CHANGE_SAID.values() if p != change)
    gap = rf"(?:(?!{other}|{NEGATION})[^.;:,]){{0,160}}?"
    holds = r"\b(?:is|are|was|were|comes? from|came from)\b"
    return rf"(?:{change}{gap}{MOST_SAID}|{MOST_SAID}{gap}{holds}{gap}{change})"


def _figure_said(figure: Figure) -> str:
    """A figure's display as the guard matches it in canonical text."""
    return _anchor_pattern(anchor_of(figure)).pattern


def _effect(built: _Phase, change: str, value: float, spending: bool) -> Figure:
    """A change's effect: how much lower the goal would be with it taken out. Neither
    plan's own figure; kept unlabelled, after the plans' pairs."""
    figure = Figure(
        name=f"{built.prefix}.effect_{change}",
        value=value,
        unit="dollars_per_year" if spending else "dollars",
        display=_dollars(value) + (" a year" if spending else ""),
        run_id=built.runs["optimized"],
    )
    built.extra.append((figure, "effect"))
    built.anchors.append(anchor_of(figure))
    return figure


def labelled_lines(change: PhaseChange, result: effects.Outcome | None) -> tuple[str, ...]:
    """The decision lines of a label that is not the phase's lead: said, must-say, just
    before the label sentence."""
    if result is None or result.kind != "label" or result.label[0] == effects.lead_change(change):
        return ()
    if result.label[0] == "conversions":
        return ("roth_conversion",)
    return tuple(
        k
        for k in rules.DECISION
        if k in effects.WITHDRAWAL_LINES and change.line(k).moved != "same"
    )


def _label(
    built: _Phase, link: Link, result: effects.Outcome, rule_words: RuleWords
) -> tuple[list[Requirement], list[Requirement]]:
    """The label part of a phase claim, after its decisions and the base plan's order:
    the label sentence (must-say), the near tie (must-say), or the no-label sentence
    (may-say); and, where the label is not the lead, what taking the lead's own change
    out would do (may-say). Returns what the claim requires and what it forbids: a near
    tie forbids a rank beside its figures."""
    if result.kind == "short":
        return [], []
    spending = result.spending
    goal = GOALS[spending]
    a_year = " a year" if spending else ""
    phrase = effects.withdrawal_phrase(link, built.phase)
    if result.kind == "none":
        said = []
        if result.tested != ("withdrawals",) or not result.nothing_out:
            said.append(
                f"No single change taken out of these years would lower {goal} by more than "
                f"$500{a_year}."
            )
        if result.nothing_out:
            said.append(ALREADY_IN_ORDER)
        built.parts.extend(said)
        built.link_said(link, " ".join(said))
        return [], []
    if result.kind == "tie":
        e1 = _effect(built, "conversions", result.effects["conversions"], spending)
        e2 = _effect(built, "withdrawals", result.effects["withdrawals"], spending)
        sentence = (
            "Each taken out of these years, with every other year left to the optimized "
            f"plan's rules, the Roth conversions and {effects.WITHDRAWAL_MIX} would lower "
            f"{goal} by about the same: {e1.display} and {e2.display}."
        )
        built.parts.append(sentence)
        built.link_said(link, sentence)
        pattern = _all_of(
            CHANGE_SAID["conversions"], CHANGE_SAID["withdrawals"], SAME_SAID, AVERAGE_SAID
        )
        figures = rf"(?:{_figure_said(e1)}|{_figure_said(e2)})"
        ranked = UNNEGATED + MOST_SAID
        return [
            Requirement(name=f"label:{built.prefix}", any_of=(pattern,), near=(anchor_of(e1),))
        ], [
            Requirement(
                name=f"tie_most:{built.prefix}",
                any_of=(_all_of(ranked, figures),),
                near=(anchor_of(e1), anchor_of(e2)),
                near_any_of=(ranked,),
            )
        ]
    c = result.label[0]
    e = _effect(built, c, result.effects[c], spending)
    if c == "conversions":
        head = (
            f"Of the changes in these years, the Roth conversions add the most to {goal}: "
            "with no conversions in these years, and every other year left to the optimized "
            "plan's rules, "
        )
    else:
        head = (
            f"Of the changes in these years, {phrase} adds the most to {goal}: with these "
            "years' withdrawals taken in the optimized plan's fallback order instead "
            f"({rule_words.fallback_order}), and every other year left to its rules, "
        )
    tail = (
        f"it would be able to spend {e.display} less."
        if spending
        else f"that estate would be {e.display} lower."
    )
    said = [head + tail]
    lead = effects.lead_change(built.change)
    if lead is not None and lead != c and lead in result.tested:
        if lead == "withdrawals" and result.nothing_out:
            said.append(ALREADY_IN_ORDER)
        elif effects.small(result, lead):
            noun = "withdrawal mix" if lead == "withdrawals" else "Roth conversions"
            # "No more than": "by $500" alone would read as the change's size, and a
            # plan's own line can be $500 too.
            said.append(
                f"Taking these years' {noun} out instead would change it by no more than "
                f"$500{a_year}."
            )
    built.parts.extend(said)
    built.link_said(link, " ".join(said))
    named = _named_most(CHANGE_SAID[c])
    return [
        Requirement(
            name=f"label:{built.prefix}",
            any_of=(_all_of(named, AVERAGE_SAID, _figure_said(e)),),
            near=(anchor_of(e),),
            near_any_of=(named,),
        )
    ], []


def _phase_claim(
    packet: _Packet,
    comparison: Comparison,
    phase: Phase,
    change: PhaseChange,
    rule_words: RuleWords,
    optimization: RunRecord | None,
    told: set[str],
) -> None:
    """One phase's claim. ``told`` holds which of the base plan's orders an earlier
    must-say phase already requires: its order ("order"), with its RMD first
    ("order_rmd"); this phase adds what it requires."""
    built = _Phase(phase, change)
    phase_tags = [t for t in comparison.tags if t.phase_id == phase.phase_id]
    tagged = {t.line_id for t in phase_tags}
    is_tagged = bool(phase_tags)
    every = {(k.link_id, k.about): k for k in comparison.links if k.phase_id == phase.phase_id}
    links = {key: k for key, k in every.items() if k.passed}
    rmd = change.line("rmd")
    lead = change.lead or ("rmd" if rmd.moved != "same" else None)
    # Years short and paths funded are must-say where they moved, so a phase where only
    # they moved is told too.
    covers = any(
        c.line_id in ("short_years", "paths_funded") and c.printed and c.moved != "same"
        for c in change.lines
    )
    must = change.changed or change.impact_moved or rmd.moved != "same" or covers
    need = optimization.optimize.need if optimization and optimization.optimize else None
    swaps = {s.line_id: s for s in change.swaps}
    # The most impactful label, where the optimized plan's replay tested this phase.
    undo_link = effects.link_of(comparison.links, phase.phase_id)
    result = None if undo_link is None else effects.outcome(undo_link, phase)
    labelled = labelled_lines(change, result)

    # The lines, in the table's order: the bracket after taxable income, a swap's spans
    # after its line.
    items: dict[str, Line] = {}
    ordered: list[Line] = []
    spans: dict[str, list[Line]] = {}
    for c in change.lines:
        if not c.printed:
            continue
        noun = None
        if c.line_id == "paths_funded":
            noun = L.NOUNS["paths_funded"].format(year=phase.last_year)
        must_line = c.line_id == lead or c.line_id in tagged or c.line_id in labelled
        if c.line_id in ("short_years", "paths_funded") and c.moved != "same":
            must_line = True
        item = L.line(built.prefix, c, built.runs, noun=noun, must_say=must_line)
        if c.line_id == "short_years":
            item = L.short_line(item)
        items[c.line_id] = item
        ordered.append(item)
        if c.line_id == "taxable_income" and change.bracket.printed:
            items["bracket"] = L.bracket_line(built.prefix, change.bracket, built.runs)
            ordered.append(items["bracket"])
        if L.spans_shown(swaps.get(c.line_id), is_tagged):
            spans[c.line_id] = L.span_lines(built.prefix, swaps[c.line_id], built.runs)
            ordered.extend(spans[c.line_id])
    if "bracket" not in items and change.bracket.printed:
        items["bracket"] = L.bracket_line(built.prefix, change.bracket, built.runs)
        ordered.append(items["bracket"])

    span = span_of(phase)
    built.parts.append(f"{span}: {opening(phase)}.")
    for marker in phase.differs:
        o = "none" if marker.optimized is None else str(marker.optimized)
        b = "none" if marker.base is None else str(marker.base)
        built.parts.append(
            f"The {MARKERS[marker.marker]} differs: {o} under the optimized plan, against "
            f"{b} under the base plan."
        )

    def decision(line_id: str) -> None:
        if line_id == "rmd":
            _rmd(built, items["rmd"], links)
            return
        built.parts.append(L.sentence(items[line_id]))
        if line_id in swaps:
            built.parts.append(
                _swap_sentence(swaps[line_id], spans.get(line_id, []), L.NOUNS[line_id])
            )

    if lead is not None:
        decision(lead)
    else:
        built.parts.append(SAME_DECISIONS)
    # The base plan's order, with its RMD first where the base plan has an RMD here.
    base_rmd = (rmd.base or 0.0) > 0.0
    built.parts.append(rule_words.base_order_rmd if base_rmd else rule_words.base_order)
    for line_id in rules.DECISION:
        if line_id == lead or line_id not in items or line_id in labelled:
            continue
        if items[line_id].moved != "same" or line_id in swaps:
            decision(line_id)
    if lead != "rmd" and "rmd" in items and rmd.moved != "same":
        decision("rmd")
    for about in ("base", "optimized"):
        link = links.get(("account_empty", about))
        if link is not None:
            year = int(link.terms["year"])
            # In a tagged phase a one-year span on either side of the year would give a
            # single year's figure, so the year is left out there.
            if is_tagged and 1 in (phase.last_year - year + 1, year - phase.first_year):
                said = (
                    f"In these years the {about} plan's pre-tax account runs empty, so it "
                    "draws nothing more from pre-tax accounts."
                )
            else:
                said = (
                    f"From {year} the {about} plan draws nothing from pre-tax accounts, "
                    "because its pre-tax account is empty."
                )
            built.parts.append(said)
            built.link_said(link, said)
    label_requires: list[Requirement] = []
    label_forbids: list[Requirement] = []
    if result is not None:
        # A label that is not the lead: its own line first, then the label.
        for line_id in labelled:
            if line_id in items:
                decision(line_id)
        label_requires, label_forbids = _label(built, undo_link, result, rule_words)
    requirement = _impact(built, items, links)
    parts_said = _income_parts(built, links.get(("income_parts", None)))
    if built.bare and not built.based and not parts_said:
        # A moved impact nothing else explains: the terms of its test, passed or not,
        # side by side, else the no-cause sentence.
        tested = [every[k] for k in built.bare if k in every]
        if tested:
            _terms(built, tested[0], record=tested[0].passed)
        else:
            built.parts.append(NO_CAUSE)
    for line_id in ("taxable_deposit", "hsa_withdrawal", "surcharge_years"):
        if line_id in items and items[line_id].moved != "same":
            noun = L.SURPLUS if line_id == "taxable_deposit" else None
            said = L.clause(items[line_id], noun)
            if line_id == "hsa_withdrawal":
                said += ", " + rule_words.hsa_clause
            built.parts.append(said + ".")
    if "short_years" in items and items["short_years"].moved != "same":
        item = items["short_years"]
        said = {"base": item.base.display, "optimized": item.optimized.display}
        for subject, count, amount in (
            ("optimized", item.optimized.value, phase.optimized.short_amount),
            ("base", item.base.value, phase.base.short_amount),
        ):
            if L.short_amount_shown(count, is_tagged):
                name = "short_amount" + ("_base" if subject == "base" else "")
                said[subject] += f" ({built.figure(name, amount, subject).display} in all)"
        b, o = said["base"], said["optimized"]
        if need is not None and need.short:
            judged = _figure(
                "need_judged_at", "dollars_per_year", need.judged_at, optimization.run_id
            )
            built.extra.append((judged, "judged"))
            built.anchors.append(anchor_of(judged))
            built.parts.append(
                f"At {judged.display}, the base plan is short in {b}, the optimized plan in {o}."
            )
        else:
            built.parts.append(
                f"The base plan is not funded in full in {b}, the optimized plan in {o}."
            )
    if "paths_funded" in items and items["paths_funded"].moved != "same":
        built.parts.append(L.sentence(items["paths_funded"]))
    built.parts.extend(_tag_sentences(built, phase_tags))

    # The guard reads each labelled pair as its own comparison. A bracket line's display
    # ("12% in 5 of 7 years") is no single figure, so its pair comes after the labelled
    # ones, with the change figures.
    figures: list[Figure] = []
    roles: list[FigureRole] = []
    paired = [x for x in ordered if x.optimized.unit != "bracket"]
    for o, b in [*((x.optimized, x.base) for x in paired), *built.pairs]:
        figures += [o, b]
        roles += ["optimized", "base"]
    for x in ordered:
        if x not in paired:
            figures += [x.optimized, x.base]
            roles += ["optimized", "base"]
    for figure, role in built.extra:
        figures.append(figure)
        roles.append(role)
    requires = [*requirement, *label_requires, *_tag_requirements(built, phase_tags)]
    if must and "order" not in told:
        requires.append(Requirement(name="base_order", any_of=ORDER_SAID))
        told.add("order")
    if must and base_rmd and "order_rmd" not in told:
        requires.append(
            Requirement(
                name="base_order_rmd", any_of=RMD_FIRST_SAID, near_any_of=(r"\bbase plan\b",)
            )
        )
        told.add("order_rmd")
    anchors = [span, *built.anchors]
    for item in ordered:
        if item.must_say:
            anchors += [
                anchor_of(f)
                for f in (item.optimized, item.base)
                if not (item.line_id == "short_years" and f.value == 0)
            ]
    packet.add(
        "phase",
        "must_say" if must else "may_say",
        " ".join(built.parts),
        figures,
        roles,
        anchors=anchors,
        labels=_pair_labels(phase.phase_id, len(paired) + len(built.pairs)),
        phase_id=phase.phase_id,
        span=span,
        lines=tuple(ordered),
        links=tuple(built.said),
        tags=tuple(phase_tags),
        requires=tuple(requires),
        forbids=tuple(label_forbids),
    )


def _pair_labels(prefix: str, count: int) -> tuple[str, ...]:
    """One name per pair of figures, so the guard reads each line's two figures as their
    own comparison rather than only a claim's last pair; the names never appear in the
    text."""
    return tuple(f"{prefix}#{k}" for k in range(count))


def _rollup(packet: _Packet, comparison: Comparison) -> None:
    roll = comparison.rollup
    if roll is None or not comparison.phases:
        return
    first = comparison.phases[0]
    runs = {"base": first.base.run_id, "optimized": first.optimized.run_id}
    plan_links = {(k.link_id, k.about): k for k in comparison.links if k.phase_id is None}
    items: list[Line] = []
    said: list[Link] = []
    parts: list[str] = []
    anchors: list[str] = []
    counts: list[Figure] = []

    def add(change, noun: str, must: bool = False) -> Line:
        item = L.line("rollup", change, runs, noun=noun, must_say=must)
        items.append(item)
        if must:
            anchors.extend((anchor_of(item.optimized), anchor_of(item.base)))
        return item

    tax = add(roll.lifetime_tax, "Lifetime tax", True)
    rate = add(roll.lifetime_rate, "The lifetime effective tax rate")
    parts.append(L.clause(tax) + ", and " + L.clause(rate, "the lifetime effective tax rate") + ".")
    link = plan_links.get(("lifetime_parts", None))
    if link is not None and link.passed:
        sentence = "Lifetime tax is the phases' tax added up."
        parts.append(sentence)
        said.append(link.model_copy(update={"sentence": sentence}))
    before, after = roll.tax_before_first_rmd, roll.tax_from_first_rmd
    if (
        roll.first_rmd_year is not None
        and before is not None
        and after is not None
        and before.years > 0
        and (before.moved != "same" or after.moved != "same")
    ):
        year = roll.first_rmd_year
        b_item = add(before, "Tax before the first RMD year", True)
        a_item = add(after, "Tax from the first RMD year", True)
        parts.append(
            f"Before {year}, the first RMD year, {L.clause(b_item, 'tax')}; from {year} on, "
            f"{L.clause(a_item, 'tax')}."
        )
    if roll.running_tax_below_after is not None:
        year = roll.running_tax_below_after
        parts.append(
            f"The optimized plan's running total of tax is below the base plan's for good "
            f"after {year}."
        )
        anchors.append(str(year))
    estate, gross = roll.estate_after_heirs_tax, roll.estate_before_heirs_tax
    if estate is not None:
        item = add(estate, "The estate after heirs' tax", True)
        sentence = "On the average-return path " + L.clause(item, "the estate after heirs' tax")
        if gross is not None:
            g_item = add(gross, "The estate before heirs' tax")
            if g_item.optimized.display == g_item.base.display:
                sentence += f"; before heirs' tax both plans end with {g_item.base.display}"
            else:
                sentence += (
                    f"; before heirs' tax the optimized plan ends with "
                    f"{g_item.optimized.display} and the base plan with {g_item.base.display}"
                )
        parts.append(sentence + ".")
        if gross is not None:
            # Heirs' tax in dollars, never as a rate: the rate is the owner's open decision.
            heirs = rules.line(
                "heirs_tax",
                "total",
                "dollars",
                (gross.base or 0.0) - (estate.base or 0.0),
                (gross.optimized or 0.0) - (estate.optimized or 0.0),
                estate.years,
                per_year=False,
                floor=rules.DOLLAR_FLOOR,
            )
            parts.append(L.sentence(add(heirs, "Heirs' tax on that estate")))
        parts.append("This is one path's estate, not the median net to heirs over all paths.")
        link = plan_links.get(("estate_parts", None))
        if link is not None and link.passed:
            sentence = (
                "The estate is what each account holds at the end, less heirs' tax on pre-tax "
                "and HSA money."
            )
            parts.append(sentence)
            said.append(link.model_copy(update={"sentence": sentence}))
    life = readings.lifetime(comparison)
    if life is not None and life.moved == "higher":
        if life.estate_covers:
            parts.append(
                "The estate after heirs' tax is higher by more than the extra lifetime tax."
            )
        else:
            link = plan_links.get(("success_paths", None))
            if link is not None and link.passed:
                t = link.terms
                for subject in ("optimized", "base"):
                    value = t[f"funded_{subject}"]
                    counts.append(
                        _figure(
                            f"rollup.funded{'' if subject == 'optimized' else '_base'}",
                            "count",
                            value,
                            runs[subject],
                            _count(value),
                        )
                    )
                sentence = (
                    "At the need both plans are judged at, the optimized plan funds "
                    f"{int(t['funded_optimized']):,} of the {int(t['paths']):,} paths, "
                    f"against {int(t['funded_base']):,} under the base plan."
                )
                parts.append(sentence)
                said.append(link.model_copy(update={"sentence": sentence}))
    figures: list[Figure] = []
    roles: list[FigureRole] = []
    for item in items:
        figures += [item.optimized, item.base]
        roles += ["optimized", "base"]
    # The paths each plan funds, said beside the estate: their own pair.
    figures += counts
    roles += ["optimized", "base"] * (len(counts) // 2)
    packet.add(
        "rollup",
        "must_say",
        " ".join(parts),
        figures,
        roles,
        anchors=anchors,
        labels=_pair_labels("rollup", len(figures) // 2),
        lines=tuple(items),
        links=tuple(said),
    )


def _count(n: float) -> str:
    return f"{int(n):,}"


# What gives a worse or larger reading, or higher tax in a phase, its basis: a cause,
# the tested facts on named paths, the terms side by side, or the no-cause sentence.
NO_CAUSE_SAID = r"\bthe run does not show which change in the plan leads to this\b"
BASIS_SAID = (
    r"\bbecause\b",
    NO_CAUSE_SAID,
    r"\bpaths?\b[^.]{0,80}\b(?:does not|doesn't|fails?|funds?|fall short|fell short)\b",
)


def _basis(name: str, near: str, *more: str) -> Requirement:
    """The basis must be kept beside the reading: in the sentence that names it or the
    next. Code writes the basis right after that sentence."""
    return Requirement(name=f"basis:{name}", any_of=(*BASIS_SAID, *more), near=(near,))


# The worse and better families, as the guard's direction words have them.
WORSE_WORDS = r"\b(?:worse|worsen(?:s|ed|ing)?|deteriorat\w+)\b"
BETTER_WORDS = r"\b(?:improv(?:e|es|ed|ing|ement)|better)\b"
# A direction word that is not negated: "not worse", "no better", "isn't an improvement"
# and "neither better nor worse" say no direction.
UNNEGATED = (
    r"(?<!\bnot )(?<!\bno )(?<!n't )(?<!\bnever )(?<!\bnor )(?<!\bneither )"
    r"(?<!\bnot an )(?<!\bnot any )"
)
# A sentence that starts by pointing back to the reading, as the guard's direction
# check reads one.
POINTS_BACK = r"(?:it|its|this|that|which)\b(?!\s+plans?\b)"


def _forbid(name: str, words: str, label: str) -> Requirement:
    """A direction word, not negated, in a sentence that names ``label`` or in the next
    one when it points back."""
    return Requirement(
        name=f"{name}:{label}",
        any_of=(UNNEGATED + words,),
        near=(label,),
        same_sentence=True,
        next_if=POINTS_BACK,
    )


def _not_worse(label: str) -> Requirement:
    """A reading that is larger but not worse (severity; a stress reading that funds no
    fewer paths under the stress): "worse" said of it is forbidden. Its claim stores no
    direction, so the direction check has nothing to hold it to."""
    return _forbid("not_worse", WORSE_WORDS, label)


def _not_better(label: str) -> Requirement:
    """A reading that is not better (larger severity, a larger stress reading, a
    smaller one that funds no more paths under the stress): "better" or "improved" said
    of it is forbidden."""
    return _forbid("not_better", BETTER_WORDS, label)


def _success_worse(
    packet: _Packet, comparison: Comparison, change: MetricChange, reading: readings.Reading
) -> None:
    """Success lower: the figures, then its basis (the paths each plan alone funds, and
    the facts on those only the base plan funds; without the per-path detail, the counts
    and the no-cause sentence), then what the metric is."""
    now, before = _metric_figures(change)
    parts = [
        f"The {change.label} is lower under the optimized plan: {now.display}, against "
        f"{before.display} under the base plan."
    ]
    # The counts each plan alone funds are their own labelled pair, so a reply that
    # swaps the plans in them is caught.
    figures: list[Figure] = [now, before]
    roles: list[FigureRole] = ["optimized", "base"]
    said: list[Link] = []
    for link in reading.links:
        t = link.terms
        for subject, run_id in (
            ("optimized", change.optimized_run_id),
            ("base", change.base_run_id),
        ):
            value = t[f"only_{subject}"]
            figures.append(
                _figure(f"{change.metric}.only_{subject}", "count", value, run_id, _count(value))
            )
            roles.append(subject)
        sentence = (
            f"The optimized plan funds {_paths(t['only_optimized'])} the base plan does not, "
            f"and the base plan funds {_paths(t['only_base'])} the optimized plan does not."
        )
        parts.append(sentence)
        said.append(link.model_copy(update={"sentence": sentence}))
    read = comparison.path_traces == "read"
    if read:
        for evidence in reading.evidence:
            parts.append(_only_base_facts(evidence, comparison))
    if reading.cause == "none" or not read:
        parts.append(NO_CAUSE)
    parts.append(f"It is {METRIC_MEANINGS[change.metric]}.")
    packet.add(
        "metric_worse",
        "must_say",
        " ".join(parts),
        figures,
        roles,
        anchors=(change.label, anchor_of(now), anchor_of(before)),
        label=change.label,
        labels=(change.label,) * (len(figures) // 2) if len(figures) > 2 else (),
        direction="worse",
        links=tuple(said),
        requires=(_basis(change.metric, change.label),),
    )


def _short_years(rows, comparison: Comparison) -> str:
    """When the paths first fall short: "They first fall short all in 2061, the plan's
    last year", "They first fall short in 2058 to 2061", "It first falls short in 2060"."""
    years = sorted({r.year for r in rows})
    last = comparison.phases[-1].last_year if comparison.phases else None
    head = "It first falls short" if len(rows) == 1 else "They first fall short"
    if len(years) == 1:
        tail = ", the plan's last year" if years[0] == last else ""
        each = "" if len(rows) == 1 else "all "
        return f"{head} {each}in {years[0]}{tail}"
    return f"{head} in {years[0]} to {years[-1]}"


def _only_base_facts(evidence, comparison: Comparison) -> str:
    """The path test on the paths only the base plan funds: the count, always, and when
    they first fall short; on the paths where it holds, the range of the extra tax and
    what the base plan still held. No pattern word."""
    n = evidence.paths
    paths = "path" if n == 1 else "paths"
    when = f" {_short_years(evidence.rows, comparison)}." if evidence.rows else ""
    if evidence.holds is None:
        return (
            f"Only the base plan funds {_count(n)} {paths}; no detail of the tax on them was kept."
        )
    held = [
        r
        for r in evidence.rows
        if r.tax_before_optimized is not None
        and r.tax_before_base is not None
        and round(r.tax_before_optimized - r.tax_before_base, 9) > rules.DOLLAR_FLOOR
    ]
    if not held and n == 1:
        return (
            "On that path the optimized plan had not paid more tax before the year it first "
            "fell short." + when
        )
    if not held:
        return (
            f"On none of the {_count(n)} {paths} only the base plan funds had the optimized "
            "plan paid more tax before the year it first fell short." + when
        )
    extra = sorted(r.tax_before_optimized - r.tax_before_base for r in held)
    kept = sorted(r.held_base for r in held if r.held_base is not None)

    def span_of_amounts(values: list[float]) -> str:
        low, high = _dollars(values[0]), _dollars(values[-1])
        return low if low == high else f"{low} to {high}"

    on = "that path" if n == 1 else f"{len(held)} of the {_count(n)} paths"
    text = (
        f"On {on} only the base plan funds, in the years before the optimized plan first "
        f"fell short, it had paid {span_of_amounts(extra)} more tax"
    )
    if kept:
        text += (
            f", while the base plan still held {span_of_amounts(kept)} at the start of that year"
        )
    return text + "." + when


def _span_of_amounts(low: float, high: float) -> str:
    a, b = _dollars(low), _dollars(high)
    return a if a == b else f"{a} to {b}"


def _severity_larger(packet: _Packet, change: MetricChange, reading: readings.Reading) -> None:
    """Severity larger: the figures, then its basis (the exact mix, the tested facts on
    the paths both plans fail, or the no-cause sentence) with the like-for-like figures,
    then what the metric is. Larger, never worse."""
    now, before = _metric_figures(change)
    first = (
        f"{change.label.capitalize()} is larger under the optimized plan: {now.display}, "
        f"against {before.display} under the base plan."
    )
    # Each like-for-like pair is its own comparison under the same label, so a figure
    # equal to one on the main pair is not read as the main pair's.
    figures: list[Figure] = [now, before]
    roles: list[FigureRole] = ["optimized", "base"]
    said: list[Link] = []
    alike_said: list[str] = []
    for link in reading.links:
        t = link.terms
        like_o = _figure(
            f"{change.metric}_like", "percent", t["like_optimized"], change.optimized_run_id
        )
        like_b = _figure(
            f"{change.metric}_like_base", "percent", t["like_base"], change.base_run_id
        )
        figures += [like_o, like_b]
        roles += ["optimized", "base"]
        if reading.cause == "exact":
            # The paths each plan alone funds, said for the optimized plan: their own pair.
            for subject, run_id in (
                ("optimized", change.optimized_run_id),
                ("base", change.base_run_id),
            ):
                value = t[f"only_{subject}"]
                figures.append(
                    _figure(
                        f"{change.metric}.only_{subject}", "count", value, run_id, _count(value)
                    )
                )
                roles.append(subject)
        both = int(t["both_fail"])
        failing = (
            "the one path both plans fail"
            if both == 1
            else f"the {_count(both)} paths both plans fail"
        )
        if like_o.display == like_b.display:
            alike = f"on {failing}, it is {like_o.display} on both plans"
        else:
            alike = (
                f"on {failing}, it is {like_o.display} under the "
                f"optimized plan, against {like_b.display} under the base plan"
            )
        if reading.cause == "exact":
            sentence = (
                f"It is a median over the paths that fall short: the optimized plan funds "
                f"{_paths(t['only_optimized'])} the base plan fails, each with a shortfall "
                "shallower than the base plan's typical one, so the paths left are deeper; "
                f"{alike}."
            )
        else:
            sentence = alike[0].upper() + alike[1:] + "."
        alike_said.append(sentence)
        said.append(link.model_copy(update={"sentence": sentence}))
    facts = [_both_fail_facts(e) for e in reading.evidence if e.holds is not None]
    if reading.cause == "exact":
        basis = alike_said
    elif reading.cause == "pattern":
        basis = facts + alike_said
    else:
        basis = [NO_CAUSE, *alike_said, *facts]
    parts = [first, *basis, f"It is {METRIC_MEANINGS[change.metric]}."]
    packet.add(
        "metric_worse",
        "must_say",
        " ".join(parts),
        figures,
        roles,
        anchors=(change.label, anchor_of(now), anchor_of(before)),
        label=change.label,
        labels=(change.label,) * (len(figures) // 2) if said else (),
        links=tuple(said),
        requires=(_basis(change.metric, change.label),),
        forbids=(_not_worse(change.label), _not_better(change.label)),
    )


def _both_fail_facts(e) -> str:
    """The path test on the paths both plans fail: on how many the optimized plan had
    paid more tax before the earlier of the two years each first fell short."""
    before = "before the earlier of the two years each first fell short."
    if int(e.paths) == 1:
        paid = "had paid" if e.holds else "had not paid"
        return f"On the one path both plans fail, the optimized plan {paid} more tax {before}"
    if not e.holds:
        return (
            f"On none of the {_count(e.paths)} paths both plans fail had the optimized plan "
            f"paid more tax than the base plan {before}"
        )
    return (
        f"On {_count(e.holds)} of the {_count(e.paths)} paths both plans fail, the optimized "
        f"plan had paid more tax than the base plan {before}"
    )


def _plain_worse(packet: _Packet, change: MetricChange, reading: readings.Reading) -> None:
    """Sustainable spending lower past its floor, net to heirs worse: the figures, the
    no-cause sentence, and what the metric is."""
    now, before = _metric_figures(change)
    word = "lower" if change.metric == "sustainable_spending" else "worse"
    parts = [
        f"{change.label.capitalize()} is {word} under the optimized plan: {now.display}, "
        f"against {before.display} under the base plan."
    ]
    if reading.cause == "none":
        parts.append(NO_CAUSE)
    meaning = METRIC_MEANINGS.get(change.metric)
    if meaning:
        parts.append(f"It is {meaning}.")
    packet.add(
        "metric_worse",
        METRIC_WORSE_TAG,
        " ".join(parts),
        [now, before],
        ["optimized", "base"],
        anchors=(change.label, anchor_of(now), anchor_of(before)),
        label=change.label,
        direction="worse",
        requires=(_basis(change.metric, change.label),),
    )


def _stress(packet: _Packet, change: MetricChange, reading: readings.Reading) -> None:
    now, before = _metric_figures(change)
    runs = {"base": change.base_run_id, "optimized": change.optimized_run_id}
    label = change.label[0].upper() + change.label[1:]
    if reading.shows == "same":
        parts = [f"{label} shows {now.display} on both plans."]
    else:
        parts = [
            f"{label} is {reading.reads} under the optimized plan: {now.display}, against "
            f"{before.display} under the base plan."
        ]
    items = [
        Line(
            line_id=change.metric,
            noun=label,
            optimized=now,
            base=before,
            moved={"better": "lower", "worse": "higher", "same": "same"}[reading.shows],
            group="impact",
            must_say=True,
        )
    ]
    anchors = [change.label, anchor_of(now), anchor_of(before)]
    figures: list[Figure] = [now, before]
    roles: list[FigureRole] = ["optimized", "base"]
    said: list[Link] = []
    fewer = False
    for link in reading.links:
        t = link.terms
        for kind, noun in (
            ("unstressed", "Paths funded without the stress"),
            ("stressed", "Paths funded under the stress"),
        ):
            o, b = t[f"{kind}_optimized"], t[f"{kind}_base"]
            item = L.total_line(
                f"{change.metric}.{kind}",
                noun,
                o,
                b,
                rules.moved(b, o, 0.0),
                "cover",
                "count",
                (_count(o), _count(b)),
                runs,
                must_say=True,
            )
            items.append(item)
        k = _count(t["stress_paths"])
        stress = _figure(
            f"{change.metric}.stress_paths",
            "count",
            t["stress_paths"],
            change.optimized_run_id,
            display=k,
        )
        # Each funded count is its own labelled pair, so a reply that swaps the plans in
        # them is caught; the count of stress paths, the same on both plans, comes last.
        for item in items[1:]:
            figures += [item.optimized, item.base]
            roles += ["optimized", "base"]
        figures.append(stress)
        roles.append("count")
        sentence = (
            f"Of the {k} stress paths, the optimized plan funds "
            f"{_count(t['unstressed_optimized'])} without the stress and "
            f"{_count(t['stressed_optimized'])} under it; the base plan funds "
            f"{_count(t['unstressed_base'])} and {_count(t['stressed_base'])}."
        )
        parts.append(sentence)
        said.append(link.model_copy(update={"sentence": sentence}))
        anchors += [
            k,
            _count(t["unstressed_optimized"]),
            _count(t["stressed_optimized"]),
            _count(t["unstressed_base"]),
            _count(t["stressed_base"]),
        ]
        fewer = t["stressed_optimized"] < t["stressed_base"]
    if fewer:
        parts.append(
            f"{label} is worse under the optimized plan, which funds fewer paths under the stress."
        )
    if reading.cause == "none":
        parts.append(NO_CAUSE)
    parts.append(f"It is {METRIC_MEANINGS[change.metric]}.")
    packet.add(
        "stress",
        "must_say",
        " ".join(parts),
        figures,
        roles,
        anchors=anchors,
        label=change.label,
        labels=(change.label,) * (len(figures) // 2) if len(figures) > 2 else (),
        direction="worse" if fewer else None,
        lines=tuple(items),
        links=tuple(said),
        requires=(_basis(change.metric, change.label, r"\bstress paths\b"),),
        forbids=() if fewer else (_not_worse(change.label), _not_better(change.label)),
    )


def _same(packet: _Packet, change: MetricChange, reading: readings.Reading) -> None:
    """A reading said as neither better nor worse, where the two figures show apart:
    within its floor ("about the same"), or a stress reading smaller that funds no more
    paths under the stress (not an improvement)."""
    now, before = _metric_figures(change)
    label = change.label[0].upper() + change.label[1:]
    if reading.shows == "better" and reading.links:
        t = reading.links[0].terms
        statement = (
            f"{label} is smaller: {now.display}, against {before.display} under the base "
            f"plan; under the stress both plans fund {_count(t['stressed_optimized'])} of "
            f"the {_count(t['stress_paths'])} stress paths."
        )
        direction = None
        forbids = (_not_better(change.label),)
    else:
        statement = (
            f"{label} is about the same: {now.display}, against {before.display} under the "
            "base plan."
        )
        direction, forbids = "same", ()
    packet.add(
        "metric_same",
        "may_say",
        statement,
        [now, before],
        ["optimized", "base"],
        anchors=(change.label, anchor_of(now), anchor_of(before)),
        label=change.label,
        direction=direction,
        forbids=forbids,
    )


def _only_optimized(packet: _Packet, comparison: Comparison) -> None:
    """The paths only the optimized plan funds, with dollars: the improvement's own
    story, may-say. Under the pattern rule's count, no median and no pattern word."""
    if comparison.path_traces != "read":
        return
    found = [e for e in comparison.path_evidence if e.group == "only_optimized"]
    if not found or found[0].paths == 0 or found[0].holds is None:
        return
    e = found[0]
    n = _count(e.paths)
    if e.holds == 0 and e.paths == 1:
        statement = (
            "On the one path only the optimized plan funds, the base plan had not paid more "
            "tax before the year it first fell short."
        )
    elif e.holds == 0:
        statement = (
            f"On none of the {n} paths only the optimized plan funds had the base plan paid "
            "more tax before the year it first fell short."
        )
    elif e.holds < e.paths:
        # The amounts are over every path read, not only those where it holds, so they
        # are left out unless it holds on all of them.
        statement = (
            f"On {_count(e.holds)} of the {n} paths only the optimized plan funds, the base "
            "plan had paid more tax in the years before it first fell short."
        )
    else:
        extra = _span_of_amounts(e.extra_least, e.extra_most)
        if e.pattern and e.extra_median is not None:
            extra = f"a median {_dollars(e.extra_median)} more ({extra})"
        else:
            extra += " more"
        on = "the one path" if e.paths == 1 else f"all {n} paths"
        statement = (
            f"On {on} only the optimized plan funds, in the years before the base plan "
            f"first fell short, it had paid {extra} tax"
        )
        if e.held_least is not None and e.held_most is not None:
            statement += (
                ", while the optimized plan still held "
                f"{_span_of_amounts(e.held_least, e.held_most)} at the start of that year"
            )
        statement += "."
    packet.add("paths", "may_say", statement)


def _readings(packet: _Packet, comparison: Comparison) -> None:
    """What reads worse or larger, in the metrics' order; the paths only the optimized
    plan funds; the better list; then what reads neither."""
    by_metric = {m.metric: m for m in comparison.metrics}
    better, neither = [], []
    for reading in readings.readings(comparison):
        change = by_metric[reading.metric]
        if reading.must_say:
            if reading.metric in rules.STRESSES:
                _stress(packet, change, reading)
            elif reading.metric == "probability_of_success":
                _success_worse(packet, comparison, change, reading)
            elif reading.metric == "shortfall_severity":
                _severity_larger(packet, change, reading)
            else:
                _plain_worse(packet, change, reading)
            continue
        if reading.metric == comparison.primary_metric:
            continue
        now, before = _metric_figures(change)
        if reading.improvement:
            better.append((change, now, before))
        elif now.display != before.display:
            neither.append((change, reading))
    _only_optimized(packet, comparison)
    _better(packet, better)
    for change, reading in neither:
        _same(packet, change, reading)


SIDE_MOVED = {"higher": "higher", "lower": "lower", "same": "about the same"}


def _sides_in_code_words(sides) -> str | None:
    """Which side of a two-sided measure moved, in code's words, with no figure: what
    the weakness claim says where the library's words cannot be used."""
    by_side = {x.side: SIDE_MOVED[x.moved] for x in sides}
    if "first_years" not in by_side:
        return None
    text = (
        "Against the base plan, the optimized plan's measure in the plan's first years is "
        + by_side["first_years"]
    )
    if "rmd_years" in by_side:
        text += f", and in the first RMD years it is {by_side['rmd_years']}"
    return text + "."


def _closings(
    comparison: Comparison, primary: MetricChange, with_words: bool = True
) -> dict[str, tuple[str, ...]]:
    """Each weakness claim's last sentences: which side of its measure moved (the
    library's words where they fit and ``with_words``, else code's), then where its
    change is."""
    spans = {p.phase_id: span_of(p) for p in comparison.phases}
    judged = tags.judge(
        comparison.weaknesses,
        comparison.placements,
        comparison.phases,
        comparison.changes,
        comparison.links,
    )
    placed = {p.weakness_id: p for p in comparison.placements}
    out: dict[str, tuple[str, ...]] = {}
    for change in comparison.with_status("resolved", "remaining", "new"):
        wid = change.weakness_id
        closing: list[str] = []
        placement = placed.get(wid)
        if placement is not None and placement.sides:
            if with_words and placement.sides_text and library_words_fit(change, primary):
                closing.append(placement.sides_text)
            elif (said := _sides_in_code_words(placement.sides)) is not None:
                closing.append(said)
        where = [spans[t.phase_id] for t in comparison.tags if t.weakness_id == wid]
        if where:
            closing.append(f"Its change is in {_listed(list(dict.fromkeys(where)))}.")
        # Untagged, with every tag condition met in a one-year phase: said so, whatever
        # the other phases refused.
        elif any(r.weakness_id == wid and r.reason == "one_year" for r in judged.refused):
            closing.append("Its change is in a single-year phase, not shown apart.")
        else:
            closing.append("No change above is tied to it.")
        out[wid] = tuple(closing)
    return out


def _build2(
    comparison: Comparison,
    request_id: str,
    packet_id: str,
    market_set: str,
    optimization: RunRecord | None,
    rule_words: RuleWords,
    with_words: bool = True,
) -> ExplanationPacket:
    packet = _Packet()
    primary = _headline(packet, comparison)
    _need_claims(packet, optimization)
    _recommendation(packet, optimization)
    told: set[str] = set()
    for phase, change in zip(comparison.phases, comparison.changes, strict=True):
        _phase_claim(packet, comparison, phase, change, rule_words, optimization, told)
    hsa = any(
        line.line_id == "hsa_withdrawal"
        for c in packet.claims
        if c.kind == "phase"
        for line in c.lines
    )
    _rollup(packet, comparison)
    _readings(packet, comparison)
    _unfunded(packet, comparison)
    _weaknesses(packet, comparison, primary, with_words, _closings(comparison, primary, with_words))
    _remaining(packet, comparison)
    _disclosure(packet, primary, market_set)
    outcomes = [
        effects.outcome(link, phase)
        for phase in comparison.phases
        if (link := effects.link_of(comparison.links, phase.phase_id)) is not None
    ]
    added = [AVERAGE_PATH, INCOME]
    if hsa:
        added.append(rule_words.hsa)
    packet.add("disclosure", "must_say", " ".join(added))
    if any(o.kind == "none" for o in outcomes):
        # Once per plan: a tested phase that names no change.
        spending = outcomes[0].spending
        packet.add(
            "disclosure",
            "must_say",
            "Where a phase names no change that adds the most, no single change taken out "
            f"of its years would lower {GOALS[spending]} by more than "
            f"$500{' a year' if spending else ''}.",
            anchors=["$500"],
            requires=(Requirement(name="label_none", any_of=NONE_SAID, near=("$500",)),),
            forbids=(Requirement(name="label_none_every", any_of=EVERY_SAID, near=("$500",)),),
        )
    # May-say, after the must-say disclosures: how a change is sized, and the savings'
    # tax status.
    if any(o.kind in ("label", "tie") for o in outcomes):
        packet.add("disclosure", "may_say", METHOD)
    if any(
        line.printed and line.line_id in rules.ACCOUNT_LINES
        for change in comparison.changes
        for line in change.lines
    ):
        packet.add("disclosure", "may_say", TAX_STATUS)
    _protected(packet)
    return _packet(packet, comparison, request_id, packet_id)


def build_packet2(
    comparison: Comparison,
    *,
    request_id: str,
    packet_id: str,
    market_set: str,
    optimization: RunRecord | None = None,
    rule_words: RuleWords | None = None,
) -> ExplanationPacket:
    """Packet 2 for one comparison; packet 1's claims when the comparison has no phases.
    ``rule_words`` are the replay's rules in words (`OWL_REPLAY` for the Owl engines);
    a comparison with phases needs them, since every phase states the base plan's order.

    A library's words on a weakness are used where they pass the guard in their own
    claims, as in packet 1; and if the code-written prose or the plain prose would still
    be blocked, the packet leaves every library word out, as packet 1 does. Nothing else
    is dropped for the guard."""
    if not comparison.phases:
        return build_packet(
            comparison,
            request_id=request_id,
            packet_id=packet_id,
            market_set=market_set,
            optimization=optimization,
        )
    if rule_words is None:
        raise ValueError("a comparison with phases needs the replay's rule words")
    packet = _build2(comparison, request_id, packet_id, market_set, optimization, rule_words)
    if _passes2(packet):
        return packet
    plain = _build2(comparison, request_id, packet_id, market_set, optimization, rule_words, False)
    return plain if _passes2(plain) else packet


def _passes2(packet: ExplanationPacket) -> bool:
    """Whether packet 2's code-written prose and plain prose pass the guard."""
    return all(
        output_guard(text, packet).passed
        for text in (code_written_prose(packet), plain_render(packet))
    )


# The replay rules' words, by the name an engine package gives them (`Engines.replay_rules`).
RULE_WORDS: dict[str, RuleWords] = {"owl_replay": OWL_REPLAY}


__all__ = [
    "NO_CAUSE",
    "OWL_REPLAY",
    "PACKET2_VERSION",
    "RULE_WORDS",
    "RuleWords",
    "SERVED_PACKET2",
    "build_packet2",
    "opening",
    "span_of",
]
