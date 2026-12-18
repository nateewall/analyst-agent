"""Guard placeholder-3's reading of packet 2 by phase (cashflow phases, build step 6).

A reply to packet 2 is read by section. A phase section opens at a sentence or line
that starts with the span code wrote ("2026 to 2032", "From 2026 to 2032", "Pre-Social
Security years (2026 to 2032)") and runs to the next phase's opening, or to the first
line whose first sentence names something only the plan-level claims hold (the roll-up's
nouns, a reading's label, a weakness not tagged in the phase). Text outside every section
is plan-level. A figure inside a section is judged against that phase's claim and the
plan-level claims, never another phase's.

The checks here (`phase_scope`, `cause_words`, `valence_words`, `tag_scope`,
`measure_binding`, `label_words`) and the section-keyed parts of the changed checks are
read only for a packet with phase claims: a packet without them is judged as
placeholder-2 judges it. The market words of the strongest-markets claim (build step 5c)
are not read: that claim is not built.

What a check here does not read, and leaves to the judge stage: a cause, a valence or a
rank said in words no list below holds, and a figure bound to a noun no alias below
names.
"""

from __future__ import annotations

import functools
import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from ..contracts import Claim, ExplanationPacket, Line
from ..phases import rules
from .guard import (
    GuardCheck,
    I,
    _anchor_pattern,
    _blank,
    _Check,
    _figure_key,
    _find_label,
    canon,
    mentions,
    requirement_met,
    segments,
    sentences,
)

# The weakness a pre-Social Security section names in passing: masked inside a section,
# where its value is the same on both plans and "higher" beside it is about a line.
BRIDGE = "Bridge to Social Security"
NO_CAUSE = "The run does not show which change in the plan leads to this."

# Opening words a section may start with before its span or its label.
_LEAD = (
    r"(?:(?:from|in|between|during|over|for|across|throughout|covering)\s+)?(?:the\s+)?"
    r"(?:years?\s+)?"
)
# A short transition before a section's opening words: "Next, 2033 to 2038: ...".
_TRANSITION = r"(?:(?:next|then|finally|lastly|later|after that|meanwhile|and)\W+)?"
_YEAR = r"(?:19|20)\d\d"
_RANGE = re.compile(
    rf"(?<![\d.$])(?:between\s+({_YEAR})\s+and\s+({_YEAR})|({_YEAR})\s*(?:to|through|thru|"
    rf"until|-)\s*({_YEAR}))(?![\d])",
    I,
)


def phase_claims(claims: Iterable[Claim]) -> list[Claim]:
    return [c for c in claims if c.kind == "phase" and c.span]


def _label_regex(claim: Claim) -> str:
    """The phase's label, its "years" free to be "year", "phase", "period" or left out:
    "full-benefit years", "the full-benefit phase"."""
    label = canon(rules.LABELS[claim.phase_id]).lower()
    out = re.escape(label).replace(r"\-", r"[-\s]?").replace(r"\ ", r"\s+")
    if out.endswith(r"\s+years"):
        return out.removesuffix(r"\s+years") + r"(?:\s+(?:years?|phase|period))?"
    return out.replace("years", "years?")


def _span_regex(span: str) -> str:
    years = span.split(" to ")
    if len(years) == 2:
        a, b = years
        return rf"(?:between\s+)?{a}\s*(?:to|through|thru|until|-|and)\s*{b}(?!\d)"
    return rf"{years[0]}(?!\d)(?!\s*(?:to|through|thru|until|-|and)\s*\d)"


def _opener(claim: Claim) -> re.Pattern:
    """A sentence that opens the claim's section: its span at the start, after an
    opening word or the phase's label; or its label at the start, with no span ("In
    the pre-Social Security years, ...")."""
    label = _label_regex(claim)
    span = _span_regex(claim.span or "")
    return re.compile(
        rf"[\W_]*{_TRANSITION}(?:phase\s+\d+\W+)?{_LEAD}(?:(?:{label}\W{{0,4}}{_LEAD})?{span}|"
        rf"{label}(?![\w-]))",
        I,
    )


def mask_phase_labels(t: str, claims: Iterable[Claim]) -> str:
    """The phase labels blanked, so "Last ten years" is not read as a figure or a word."""
    for claim in claims:
        pattern = re.compile(rf"(?<!\w){_label_regex(claim)}(?!\w)", I)
        t = pattern.sub(lambda m: " " * len(m.group(0)), t)
    return t


# How far into a sentence a plan-level term ends a section.
HEAD = 100


@dataclass(frozen=True)
class Section:
    claim: Claim
    start: int
    end: int


def weakness_labels(packet: ExplanationPacket) -> list[str]:
    """Every weakness label the packet knows: reported, listed or absent on both plans."""
    labels = [c.label for c in packet.claims if c.kind == "weakness" and c.label]
    labels += [t.label for c in packet.claims for t in c.tags]
    labels += [a for c in packet.claims if c.kind == "remaining_weaknesses" for a in c.anchors]
    labels += list(packet.absent_labels)
    return list(dict.fromkeys(labels))


def _phase_text(claims: list[Claim]) -> str:
    return " ".join(canon(c.statement).lower() for c in claims)


def _closers(packet: ExplanationPacket, sayable: list[Claim]) -> list[tuple[re.Pattern, str]]:
    """What ends a section at a line's start: a term only the plan-level claims hold, or
    a weakness label (the second part names it)."""
    phases = phase_claims(sayable)
    said = _phase_text(phases)
    displays = {canon(f.display).lower() for c in phases for f in c.figures}
    displays |= {
        canon(f.display).lower() for c in phases for x in c.lines for f in (x.optimized, x.base)
    }
    # What a phase line is called: its noun as sent to the model, and its aliases.
    named = {canon(x.noun).lower().removeprefix("the ") for c in phases for x in c.lines}
    named |= {a for c in phases for x in c.lines for a in aliases_of(x.line_id)}
    terms: list[str] = ["probability of success", "simulated market paths"]
    for claim in sayable:
        if claim.kind == "phase":
            continue
        terms += list(claim.anchors)
        terms += [x for x in (claim.label, *claim.labels) if x]
        for line in claim.lines:
            terms += [a for a in aliases_of(line.line_id) if " " in a]
    out = []
    labels = weakness_labels(packet)
    for term in dict.fromkeys(terms):
        low = canon(term).lower()
        if not low or any(low in d for d in displays) or term in labels:
            continue
        if any(low in n for n in named):
            continue
        if _anchor_pattern(term).search(said):
            continue
        out.append((_anchor_pattern(term), ""))
    out += [(_anchor_pattern(label), label) for label in labels]
    return out


def _own_keys(sayable: list[Claim]) -> dict[str, set]:
    """Each phase claim's values that no other claim holds (bare years left out)."""
    owners = _owners_by_claim(sayable)
    out: dict[str, set] = {}
    for k, ids in owners.items():
        if len(ids) == 1 and not (not k[1] and 1900 <= k[0] <= 2100):
            out.setdefault(next(iter(ids)), set()).add(k)
    return out


# Words that point a line back at its phase: a weakness named beside them is said of
# that phase, for `tag_scope` to judge.
_DEIXIS = re.compile(
    r"\b(?:here|(?:these|those|this|that)\s+(?:years?|phase|period|conversions?|"
    r"withdrawals?|changes?|moves?|RMDs?|draws?))\b",
    I,
)


def _ends_section(
    t: str,
    a: int,
    b: int,
    pos: int,
    own: set,
    held: set,
    closers,
    tagged: set,
    line_start: bool,
) -> bool:
    """Whether the sentence at ``a`` ends the section that opened at ``pos``. A sentence
    that holds a value only its phase holds never does. A new line does when the section
    already holds such a value (it is not just a heading) and the line names a plan-level
    term, a weakness its phase is not tagged with (and no "here"), or a rank, or holds a
    value its phase does not; within a line, only a plan-level term at the sentence's
    head ends it. A weakness named within a phase's line is that phase's, for
    `tag_scope` to judge."""
    said = {(m.value, m.unit) for m in mentions(t[a:b])}
    if said & own:
        return False
    head = t[a : min(b, a + HEAD)]
    if not line_start:
        return any(p.search(head) for p, label in closers if not label)
    so_far = {(m.value, m.unit) for m in mentions(t[pos:a])}
    if not so_far & own:
        return False
    figures = {k for k in said if k[1] in ("$", "%")}
    named = any(
        p.search(head) and (not label or (label not in tagged and not _DEIXIS.search(head)))
        for p, label in closers
    )
    return named or bool(_RANK.search(t, a, b)) or bool(figures - held)


def find_sections(t: str, packet: ExplanationPacket, sayable: list[Claim]) -> list[Section]:
    """The phase sections of canonical text ``t``, in order. A section runs from its
    opening sentence to the next phase's, or to the sentence that ends it
    (`_ends_section`)."""
    phases = phase_claims(sayable)
    if not phases:
        return []
    openers = [(c, _opener(c)) for c in phases]
    starts: list[tuple[int, Claim]] = []
    for a, b in sentences(t):
        for claim, pattern in openers:
            if pattern.match(t, a, b):
                starts.append((a, claim))
                break
    if not starts:
        return []
    closers = _closers(packet, sayable)
    own_of = _own_keys(sayable)
    owners = _owners_by_claim(sayable)
    heads = sentences(t)
    out: list[Section] = []
    for i, (pos, claim) in enumerate(starts):
        limit = starts[i + 1][0] if i + 1 < len(starts) else len(t)
        own = own_of.get(claim.claim_id, set())
        held = {k for k, ids in owners.items() if claim.claim_id in ids}
        end = limit
        for a, b in heads:
            if a <= pos or a >= limit:
                continue
            line_start = "\n" in t[max(0, a - 3) : a]
            tags = {x.label for x in claim.tags}
            if _ends_section(t, a, b, pos, own, held, closers, tags, line_start):
                end = a
                break
        if out and out[-1].claim is claim and out[-1].end == pos:
            # The same phase opened again before its section ended: one section.
            out[-1] = Section(claim, out[-1].start, end)
        else:
            out.append(Section(claim, pos, end))
    return out


def section_text(t: str, parts: Iterable[Section]) -> str:
    """``t`` with everything outside the given sections blanked, positions kept."""
    keep = sorted((s.start, s.end) for s in parts)
    gaps, at = [], 0
    for a, b in keep:
        if a > at:
            gaps.append((at, a))
        at = max(at, b)
    if at < len(t):
        gaps.append((at, len(t)))
    return _blank(t, gaps)


def outside_text(t: str, secs: Iterable[Section]) -> str:
    return _blank(t, [(s.start, s.end) for s in secs])


def mask_own_figures(t: str, claim: Claim) -> str:
    """Every number ``claim`` holds, blanked."""
    keys = {k for f in claim.figures if (k := _figure_key(f.display))}
    keys |= {(m.value, m.unit) for m in mentions(canon(claim.statement))}
    return _blank(t, [(m.start, m.end) for m in mentions(t) if (m.value, m.unit) in keys])


def mask_bridge(t: str, secs: list[Section]) -> str:
    """The bridge's label, and its first word, blanked inside every section."""
    spans = []
    for s in secs:
        for pattern in (
            re.compile(r"(?<!\w)" + re.escape(canon(BRIDGE)) + r"(?!\w)", I),
            re.compile(r"\bthe bridge\b", I),
        ):
            spans += [(m.start(), m.end()) for m in pattern.finditer(t, s.start, s.end)]
    return _blank(t, spans)


# measures: a line's figures and the nouns that name it --------------------------------

# The nouns a line goes by in a reply, longest first where they overlap. A short noun
# ("tax", "savings") names every line it heads.
ALIASES: dict[str, tuple[str, ...]] = {
    "roth_conversion": ("roth conversions", "roth conversion", "conversions", "conversion"),
    "pretax_withdrawal": (
        "pre-tax withdrawals",
        "pre-tax withdrawal",
        "pretax withdrawals",
        "pre-tax draws",
    ),
    "taxable_withdrawal": (
        "taxable-account withdrawals",
        "taxable-account withdrawal",
        "taxable account withdrawals",
        "taxable withdrawals",
    ),
    "roth_withdrawal": ("roth withdrawals", "roth withdrawal"),
    "hsa_withdrawal": ("hsa withdrawals", "hsa withdrawal"),
    "rmd": ("rmds", "rmd", "required minimum distributions", "required minimum distribution"),
    "taxable_deposit": ("surplus reinvested", "surplus"),
    "taxable_income": ("taxable income",),
    "bracket": ("bracket", "brackets", "tax bracket"),
    "total_tax": ("tax", "taxes", "income tax", "total tax"),
    "effective_rate": ("effective tax rate", "effective rate", "tax rate"),
    "paths_funded": ("paths funded",),
    "tax_paid_to_date": ("tax paid to date", "tax paid", "tax", "taxes"),
    "savings_held": ("savings held", "total savings", "savings"),
    "held_pretax": ("pre-tax savings", "pre-tax balance", "pre-tax account", "savings"),
    "held_taxable": (
        "taxable savings at market value",
        "taxable savings",
        "taxable balance",
        "taxable account",
        "savings",
    ),
    "held_roth": ("roth savings", "roth balance", "roth account", "savings"),
    "held_hsa": ("hsa savings", "hsa balance", "savings"),
    "pretax_entering": ("pre-tax balance entering", "pre-tax balance", "pre-tax account"),
    "lifetime_tax": ("lifetime tax", "total tax", "tax", "taxes"),
    "lifetime_rate": (
        "lifetime effective tax rate",
        "lifetime effective rate",
        "lifetime rate",
        "effective tax rate",
        "effective rate",
        "tax rate",
    ),
    "tax_before_first_rmd": ("tax before the first rmd year", "tax", "taxes"),
    "tax_from_first_rmd": ("tax from the first rmd year", "tax", "taxes"),
    "estate_after_heirs_tax": ("estate after heirs' tax", "after heirs' tax", "estate"),
    "estate_before_heirs_tax": ("estate before heirs' tax", "before heirs' tax", "estate"),
    "heirs_tax": ("heirs' tax on that estate", "heirs' tax", "heirs tax"),
    "early_retirement_risk": ("early retirement risk",),
    "healthcare_risk": ("healthcare risk",),
    "inflation_risk": ("inflation risk",),
}
# The plan-level readings that have no lines: their figures go by their label.
_READING_ALIASES = {
    "probability of success": (
        "probability of success",
        "chance of success",
        "success rate",
        "probability",
        "success",
    ),
    "shortfall severity": ("shortfall severity", "severity"),
    "sustainable spending": ("sustainable spending",),
    "median net to heirs": ("median net to heirs", "net to heirs"),
}


def aliases_of(line_id: str) -> tuple[str, ...]:
    return ALIASES.get(line_id.split("@")[0].split(".")[0], ())


@dataclass(frozen=True)
class Measure:
    claim_id: str
    line_id: str
    keys: frozenset
    yearly: bool
    aliases: tuple[str, ...]


@dataclass
class Measures:
    """The measures of some claims, the values no measure holds (a change, an effect, a
    count: never bound to a noun) and an index from noun to measure."""

    measures: list[Measure] = field(default_factory=list)
    free: set = field(default_factory=set)

    def owners(self, key) -> list[Measure]:
        return [m for m in self.measures if key in m.keys]

    def by_alias(self) -> dict[str, list[Measure]]:
        out: dict[str, list[Measure]] = {}
        for m in self.measures:
            for a in m.aliases:
                out.setdefault(a, []).append(m)
        return out


def _key(display: str):
    return _figure_key(display)


@functools.lru_cache(maxsize=4096)
def _display_keys(display: str) -> frozenset:
    """A display's first number, and every dollar or percent figure in it ("10% and 12%
    in 5 of 10 years each")."""
    found = mentions(canon(display))
    keys = {(m.value, m.unit) for m in found if m.unit in ("$", "%")}
    if found:
        keys.add((found[0].value, found[0].unit))
    return frozenset(keys)


@functools.lru_cache(maxsize=256)
def _alias_pattern(names: tuple[str, ...]) -> re.Pattern:
    return re.compile(r"(?<![\w-])(?:" + "|".join(re.escape(n) for n in names) + r")(?![\w-])", I)


def measures_of(claims: Iterable[Claim]) -> Measures:
    out = Measures()
    for claim in claims:
        held: set = set()
        for line in claim.lines:
            keys = _display_keys(line.optimized.display) | _display_keys(line.base.display)
            held |= keys
            yearly = line.optimized.display.endswith("a year") or line.base.display.endswith(
                "a year"
            )
            out.measures.append(
                Measure(
                    claim.claim_id, line.line_id, frozenset(keys), yearly, aliases_of(line.line_id)
                )
            )
        label = claim.label or (claim.labels[0] if claim.labels else None)
        if claim.kind == "headline":
            label = "probability of success"
        if claim.kind in ("headline", "metric_worse", "metric_better", "metric_same") and label:
            names = _READING_ALIASES.get(label.lower(), (label.lower(),))
            keys = {k for f in claim.figures if (k := _key(f.display))}
            held |= keys
            yearly = any(f.display.endswith("a year") for f in claim.figures)
            out.measures.append(Measure(claim.claim_id, label, frozenset(keys), yearly, names))
        out.free |= extra_keys(claim)
    return out


def extra_keys(claim: Claim) -> set:
    """The values of a claim's figures that are not its lines' own: a link's pair, a
    change, an effect, a count. Each line uses up one figure of each of its displays."""
    left: dict[str, int] = {}
    for line in claim.lines:
        for f in (line.optimized, line.base):
            left[f.display] = left.get(f.display, 0) + 1
    if claim.kind in ("headline", "metric_worse", "metric_better", "metric_same"):
        return set()
    out = set()
    for f in claim.figures:
        if left.get(f.display, 0) > 0:
            left[f.display] -= 1
        elif k := _key(f.display):
            out.add(k)
    return out


# The universal noun table: each noun with every line or reading it can name.
NOUNS: dict[str, frozenset] = {}
for _line, _names in ALIASES.items():
    for _n in _names:
        NOUNS[_n] = NOUNS.get(_n, frozenset()) | {_line}
for _label, _names in _READING_ALIASES.items():
    for _n in _names:
        NOUNS[_n] = NOUNS.get(_n, frozenset()) | {_label}


def noun_ids(t: str, a: int, b: int) -> set:
    """What the nouns in ``t[a:b]`` can name, by the universal table."""
    pattern = _alias_pattern(tuple(sorted(NOUNS, key=len, reverse=True)))
    return {x for m in pattern.finditer(t, a, b) for x in NOUNS[m.group(0).lower()]}


# "By more than $500" and "no more than $500": the size a change must pass, no line's.
FLOOR_SAID = re.compile(r"\b(?:no )?more than \$500(?: a year)?", I)


def _noun_hits(t: str, a: int, b: int, index: dict[str, list[Measure]]) -> list[tuple]:
    """(start, end, noun, measures) of each noun in ``t[a:b]``, longest first."""
    if not index:
        return []
    pattern = _alias_pattern(tuple(sorted(index, key=len, reverse=True)))
    return [
        (m.start(), m.end(), m.group(0).lower(), index[m.group(0).lower()])
        for m in pattern.finditer(t, a, b)
    ]


# the new checks ------------------------------------------------------------------------


def _owners_by_claim(claims: Iterable[Claim]) -> dict[tuple, set[str]]:
    """Each value a claim holds (a figure's first number, every number its statement
    holds), with the claims that hold it."""
    out: dict[tuple, set[str]] = {}
    for claim in claims:
        keys = {k for f in claim.figures if (k := _key(f.display))}
        keys |= {(m.value, m.unit) for m in mentions(canon(claim.statement))}
        for k in keys:
            out.setdefault(k, set()).add(claim.claim_id)
    return out


def _held_by(owners: dict[tuple, set[str]], value: float, unit: str) -> set[str]:
    if unit:
        return owners.get((value, unit), set())
    return set().union(*(v for k, v in owners.items() if k[0] == value))


def phase_scope(t: str, secs: list[Section], sayable: list[Claim]) -> GuardCheck:
    """A figure that only other phases' claims hold never sits in a phase's section, nor
    outside the sections in a sentence that names only other years. A figure a
    plan-level claim holds too is left to the other checks, and so is a lone year where a
    neighbouring phase starts or ends ("until Social Security begins in 2033")."""
    check = _Check("phase_scope")
    owners = _owners_by_claim(sayable)
    plan_level = {c.claim_id for c in sayable if c.kind != "phase"}
    phases = phase_claims(sayable)
    masked = mask_phase_labels(t, phases)
    ranged = {i for m in _RANGE.finditer(masked) for i in range(*m.span())}
    for si, s in enumerate(secs):
        k = next((i for i, c in enumerate(phases) if c is s.claim), None)
        near = [phases[i] for i in (k - 1, k + 1) if k is not None and 0 <= i < len(phases)]
        # The phases printed before and after it are its neighbours in the reply.
        near += [secs[i].claim for i in (si - 1, si + 1) if 0 <= i < len(secs)]
        edges = {float(y) for c in near for y in (c.span or "").split(" to ") if y.isdigit()}
        for m in mentions(masked[s.start : s.end]):
            if not m.unit and m.value in edges and s.start + m.start not in ranged:
                continue
            held = _held_by(owners, m.value, m.unit)
            if not held or s.claim.claim_id in held or held & plan_level:
                continue
            check.fail(figure=m.text, section=s.claim.claim_id, belongs_to=sorted(held))
    # Outside the sections: a figure only phases hold, in a sentence that names years and
    # none of its phases' ("Before 2039, Roth conversions are $2,700 a year").
    years = {}
    for c in phases:
        first, _, last = c.span.partition(" to ")
        years[c.claim_id] = range(int(first), int(last or first) + 1)
    out = outside_text(masked, secs)
    for a, b in sentences(out):
        said = _years_said(out, a, b)
        if not said:
            continue
        for m in mentions(out[a:b]):
            held = _held_by(owners, m.value, m.unit)
            if m.unit not in ("$", "%") or not held or held & plan_level:
                continue
            if not any(y in years.get(c, ()) for c in held for y in said):
                check.fail(figure=m.text, belongs_to=sorted(held), reason="under other years")
    return check.done(", ".join(i["figure"] for i in check.items))


_CAUSE = re.compile(
    r"\b(?:because(?:\s+of)?|due\s+to|as\s+a\s+result(?:\s+of)?|lead(?:s|ing)?\s+to|led\s+to|"
    r"driven\s+by|drives|driving|since|thereby|thanks\s+to|responsible\s+for|the\s+reason|"
    r"comes?\s+from|came\s+from|so(?!\s+(?:far|much|many|long|does|do|did|is|are|was|were|"
    r"on)\b)(?<!\bor\sso))\b",
    I,
)
_MOST_SAID = r"(?:\b(?:adds?|do(?:es)?) the most\b|\bmost impact(?:ful)?\b)"
_CAUSE_NEUTRAL = [
    re.compile(re.escape(canon(NO_CAUSE)), I),
    re.compile(rf"{_MOST_SAID}[^.;:,]{{0,160}}?\b(?:comes?|came)\s+from\b", I),
    re.compile(r"\bsince\s+(?=\d|then\b|the\s+(?:start|first|plan)\b|retir)", I),
    re.compile(r"\band so on\b", I),
    # A concession or a reference back, not a cause: "Even so, ...", "if so", "do so".
    re.compile(r"\b(?:even|if|do|does|did|doing|done)\s+so\b", I),
]


# Code's own reason given with "as" (", as the plans' HSA rules differ"): a cause of
# the claim's statement, which the reply may give with "because".
_STATED_AS = re.compile(r",\s+as\s+the\s+plans'", I)


def _causal_parts(claim: Claim) -> tuple[set, list[set]] | None:
    """The values of the claim's own sentences that hold a cause word (or code's reason
    with "as"), and the sets of line ids a reworded cause may name: each such sentence's,
    and two of them together where one's cause is the other's effect (a cause of a cause:
    "RMDs are lower because the pre-tax balance is lower", "the balance is lower because
    more was converted"). None when no sentence holds one."""
    t = canon(claim.statement)
    masked = _mask_all(t, _CAUSE_NEUTRAL)
    values: set = set()
    each: list[tuple[set, set]] = []  # (effect, cause) line ids
    for a, b in sentences(t):
        found = _CAUSE.search(masked, a, b) or _STATED_AS.search(t, a, b)
        if not found:
            continue
        values |= {(m.value, m.unit) for m in mentions(t[a:b]) if m.unit in ("$", "%", "pt")}
        each.append((noun_ids(t, a, found.start()), noun_ids(t, found.start(), b)))
    if not each:
        return None
    sets = [e | c for e, c in each]
    sets += [
        e1 | c1 | e2 | c2
        for i, (e1, c1) in enumerate(each)
        for e2, c2 in each[i + 1 :]
        if c1 & e2 or c2 & e1
    ]
    return values, sets


def _mask_all(t: str, patterns) -> str:
    for p in patterns:
        t = p.sub(lambda m: " " * len(m.group(0)), t)
    return t


def _namers(claims: list[Claim]) -> list[tuple[Claim, set, list[re.Pattern]]]:
    """Each claim with its figures (with a unit) and the words that name it."""
    out = []
    for claim in claims:
        keys = {k for f in claim.figures if (k := _key(f.display)) and k[1]}
        words = [x for x in (*claim.anchors, claim.label, *claim.labels) if x and not _key(x)]
        out.append((claim, keys, [_anchor_pattern(w) for w in dict.fromkeys(words)]))
    return out


def _named_claims(t: str, a: int, b: int, namers) -> list[Claim]:
    """The claims a sentence names: by a figure with its unit, an anchor or a label."""
    said = {(m.value, m.unit) for m in mentions(t[a:b]) if m.unit}
    return [c for c, keys, words in namers if keys & said or any(w.search(t, a, b) for w in words)]


def cause_words(t: str, secs: list[Section], sayable: list[Claim]) -> GuardCheck:
    """A cause word sits only in a sentence that keeps to a cause its claim's own
    statement gives: its figures are among those of the claim's sentences that hold a
    cause word, and its line nouns among one such sentence's (or two that share a line).
    Outside the sections, the claim is one the sentence names. Never in a sentence that
    ranks a change or holds the figure of a change taken out (a replay)."""
    check = _Check("cause_words")
    masked = _mask_all(t, _CAUSE_NEUTRAL)
    plan_level = [c for c in sayable if c.kind != "phase"]
    parts_of: dict[str, tuple[set, set] | None] = {}
    effects = {
        c.claim_id: [
            canon(f.display) for f, r in zip(c.figures, c.roles, strict=False) if r == "effect"
        ]
        for c in phase_claims(sayable)
    }
    namers = _namers(plan_level)
    every = _namers(sayable)
    for a, b in sentences(t):
        sec = next((s for s in secs if s.start <= a < s.end), None)
        # Outside the sections, only the claims the sentence names may give its cause.
        scope = (
            [sec.claim] + _named_claims(t, a, b, namers) if sec else _named_claims(t, a, b, every)
        )
        found = _CAUSE.search(masked, a, b)
        if not found:
            continue
        word = found.group(0)
        if sec is not None:
            replay = [
                e for e in effects.get(sec.claim.claim_id, []) if _anchor_pattern(e).search(t, a, b)
            ]
            if replay or re.search(_MOST_SAID, t[a:b], I):
                check.fail(word=word, at=found.start(), claim=sec.claim.claim_id, reason="replay")
                continue
        values = {(m.value, m.unit) for m in mentions(t[a:b]) if m.unit in ("$", "%", "pt")}
        lines = noun_ids(masked, a, b)
        allowed_values: set = set()
        allowed_lines: list[set] = []
        for claim in scope:
            if claim.claim_id not in parts_of:
                parts_of[claim.claim_id] = _causal_parts(claim)
            got = parts_of[claim.claim_id]
            if got is not None:
                allowed_values |= got[0]
                allowed_lines += got[1]
        any_ = bool(allowed_lines)
        fits = any(lines <= x for x in allowed_lines)
        if not any_ or not values <= allowed_values or not fits:
            check.fail(
                word=word,
                at=found.start(),
                claim=",".join(c.claim_id for c in scope[:3]),
                reason="no such cause" if any_ else "no cause in its claim",
            )
    return check.done(", ".join(i["word"] for i in check.items))


_VALENCE = re.compile(
    r"\b(?:better|worse|worsen\w*|improv\w*|sav(?:e|es|ed|ing)(?!s)|hurts?|hurting|helps?|"
    r"helped|helping|harms?|harmed|harming|costly)\b",
    I,
)
_VALENCE_NEUTRAL = [
    re.compile(r"\bsocial security benefits?\b", I),
    re.compile(r"\b(?:living|medical) costs\b", I),
    re.compile(r"\bearly-withdrawal penalty\b", I),
    re.compile(r"\bestate after (?:heirs' )?tax\b", I),
    re.compile(r"\bprobability of success\b", I),
]
_VALENCE_SPLIT = re.compile(r",\s+(?:and|with|while)\b", I)


def valence_words(
    t: str, secs: list[Section], sayable: list[Claim], packet: ExplanationPacket
) -> GuardCheck:
    """ "Better", "worse", "improves", "saves", "hurts" and their family never say how a
    neutral line moved: the nearest noun or figure to the word, in its clause, is not a
    phase's line (inside a section, its own; outside, the roll-up's nouns and figures and
    any phase's figures)."""
    check = _Check("valence_words")
    phases = phase_claims(sayable)
    rollup = [c for c in sayable if c.kind == "rollup"]
    plan_level = [c for c in sayable if c.kind not in ("phase", "rollup")]
    labels = weakness_labels(packet) + [
        x for c in sayable for x in (c.label, *c.labels) if x and "#" not in x
    ]
    masked = mask_phase_labels(t, phases)
    masked = _mask_all(masked, _VALENCE_NEUTRAL)
    for label in dict.fromkeys(labels):
        masked = _blank(masked, _find_label(masked, label))
    plan_values = {k for c in plan_level for f in c.figures if (k := _key(f.display))}
    rollup_values = {
        k
        for c in rollup
        for ln in c.lines
        for k in (_key(ln.optimized.display), _key(ln.base.display))
        if k
    } - plan_values
    others = {"success", "severity", "spending", "heirs", "plan", "risk"}
    for a, b in segments(t):
        cuts = [a] + [m.start() for m in _VALENCE_SPLIT.finditer(t, a, b)] + [b]
        for x, y in zip(cuts, cuts[1:], strict=False):
            words = list(_VALENCE.finditer(masked, x, y))
            if not words:
                continue
            sec = next((s for s in secs if s.start <= x < s.end), None)
            scope = [sec.claim] if sec else rollup
            index = measures_of(scope).by_alias()
            said = {(m.value, m.unit) for m in mentions(masked[x:y])}
            # Outside, a one-word noun ("tax") is the roll-up's only beside its figure.
            if not sec and not said & rollup_values:
                index = {k: v for k, v in index.items() if " " in k}
            neutral = _noun_hits(masked, x, y, index)
            values = {
                k
                for c in ([sec.claim] if sec else phases)
                for ln in c.lines
                for k in (_key(ln.optimized.display), _key(ln.base.display))
                if k
            } - plan_values
            if not sec:
                values |= rollup_values
            figs = [
                (m.start, m.end, m.text)
                for m in mentions(masked[x:y])
                if (m.value, m.unit) in values and m.unit
            ]
            figs = [(x + s, x + e, w) for s, e, w in figs]
            other = [
                (m.start(), m.end(), m.group(0))
                for m in re.finditer(r"\b(?:" + "|".join(others) + r")\b", masked[x:y], I)
            ]
            other = [(x + s, x + e, w) for s, e, w in other]
            for w in words:
                near = (
                    [(h[0], h[1], h[2], True) for h in neutral]
                    + [(s, e, txt, True) for s, e, txt in figs]
                    + [(s, e, txt, False) for s, e, txt in other]
                )
                if not near:
                    continue
                best = min(
                    near,
                    key=lambda h: (
                        min(abs(h[0] - w.end()), abs(w.start() - h[1])),
                        h[0] > w.start(),
                    ),
                )
                if best[3]:
                    check.fail(word=w.group(0), at=w.start(), line=best[2])
    return check.done(", ".join(i["word"] for i in check.items))


# A list of weaknesses: after "weakness(es)", or after a status word right before the
# colon ("Still present under the optimized plan: ...", not "resolved two things: ...").
_LISTED = re.compile(
    r"(?:\bweakness(?:es)?\b[^.:;\n]{0,80}|\b(?:still present|resolved|new)(?:\s+(?:under|on|"
    r"in|for)\s+(?:the\s+)?(?:optimi[sz]ed|base|both)\s+plans?)?\s*):\s*([^.;\n]+)",
    I,
)
_THE_X_WEAKNESS = re.compile(r"\bthe\s+((?:[A-Z][\w'-]*\s+){1,4})weakness\b")
_CALLED = re.compile(
    r"\bweakness(?:es)?\s+(?:called|named|known as|labell?ed)\s+"
    r"([A-Za-z][\w'-]*(?:\s+[\w'-]+){0,4})",
    I,
)
_NOT_A_NAME = re.compile(
    r"\b(?:is|are|was|were|has|have|had|both|all|none|it|they|this|these|those|each|every|"
    r"one|two|three|its|their|no)\b",
    I,
)


def _candidates(text: str) -> list[str]:
    out = []
    for item in re.split(r",\s*(?:and\s+)?|\s+and\s+|\s+or\s+", text):
        item = re.sub(r"\s*\(.*?\)\s*", " ", item).strip(" \t\"'")
        item = re.sub(r"^(?:the|a|an)\s+", "", item, flags=I)
        if not item or re.search(r"\d", item) or len(item.split()) > 5 or _NOT_A_NAME.search(item):
            continue
        out.append(item)
    return out


def tag_scope(
    t: str, secs: list[Section], sayable: list[Claim], packet: ExplanationPacket
) -> GuardCheck:
    """A weakness named in a phase section is tagged there (the bridge is masked inside
    a section); a weakness named where a name is listed is one the packet knows."""
    check = _Check("tag_scope")
    labels = weakness_labels(packet)
    known = {x.lower() for x in labels}
    masked = mask_bridge(t, secs)
    for s in secs:
        tagged = {x.label for x in s.claim.tags}
        for label in labels:
            if label in tagged:
                continue
            for a, _ in _find_label(masked[s.start : s.end], label):
                check.fail(weakness=label, section=s.claim.claim_id, at=s.start + a)
    for pattern, group in ((_LISTED, 1), (_THE_X_WEAKNESS, 1), (_CALLED, 1)):
        for m in pattern.finditer(t):
            for name in _candidates(m.group(group)):
                if name.lower() not in known:
                    check.fail(weakness=name, reason="not in the library", at=m.start(group))
    return check.done(", ".join(i["weakness"] for i in check.items))


_YEARLY = re.compile(
    r"\b(?:a|per|each|every)\s+year\b|\bannual(?:ly)?\b|/\s*(?:year|yr)\b|\byearly\b|"
    r"\ba yr\b|\baverag(?:e|es|ed|ing)\b(?!-return)",
    I,
)
_YEARLY_AFTER = re.compile(
    r"\s*(?:(?:higher|lower|more|less|larger|smaller)\s+)?(?:(?:a|per|each)\s+year\b|annually\b|"
    r"/\s*(?:year|yr)\b|a\s+yr\b|yearly\b)",
    I,
)
# "Each year" before a figure in its clause: the figure is said a year.
_YEARLY_BEFORE = re.compile(r"\b(?:each|every|per)\s+year\b|\bannually\b|\byearly\b", I)
# A yearly figure said as a total: "$84,100 in total".
_TOTAL_AFTER = re.compile(
    r"\s*(?:(?:higher|lower|more|less)\s+)?(?:in\s+total|in\s+all|altogether|combined|"
    r"over\s+(?:these|those|the)\s+(?:\w+\s+)?years)\b",
    I,
)
# What an effect is said of, before it: the estate (or spending), never another measure.
_EFFECT_OTHER = re.compile(
    r"(?<!after )(?<!before )\b(?:heirs'? tax|lifetime tax|tax(?:es)?|bracket|savings|"
    r"income|rate|balances?|accounts?)\b",
    I,
)
# ... or after it ("$232,163 more in tax"), or the estate before heirs' tax.
_EFFECT_TAX_AFTER = re.compile(
    r"[^\S\n]+(?:a year[^\S\n]+)?(?:(?:more|less|higher|lower)[^\S\n]+)?(?:in[^\S\n]+)?"
    r"(?:(?:heirs'?[^\S\n]+)?tax(?:es)?|(?:(?:the[^\S\n]+)?(?:roth|pre-tax|taxable|hsa)"
    r"[^\S\n]+)?(?:savings|balances?|accounts?))\b",
    I,
)
_ESTATE_BEFORE_TAX = re.compile(r"\bestate before heirs'? tax\b", I)
_MARGINAL = re.compile(
    r"\bmarginal\b|\b(?:next|last|additional|extra|top)\s+dollar\b|\btop (?:marginal )?rate\b", I
)
_MARGINAL_BRACKET = re.compile(
    r"\bbracket\b[^.;]{0,40}\b(?:marginal|(?:next|last|additional|extra) dollar)\b|"
    r"\b(?:marginal|(?:next|last|additional|extra) dollar)\b[^.;]{0,40}\bbracket\b",
    I,
)
# The bracket's display where a plan has no taxable income: not the taxable income line.
_NO_INCOME = re.compile(r"\bno taxable income\b", I)
# A line's pair in its one shape: the optimized plan's figure, then the base plan's; a
# bracket's with its count of years ("12% in 7 of 7 years, against 22% ...").
_LINE_PAIR = re.compile(
    r"(\$\d+(?:\.\d+)?|\d+(?:\.\d+)?%)(?:\s+a year)?(?:,?\s+in \d+ of \d+ years)?"
    r"(?:,?\s+(?:under|for|on|with) the optimi[sz]ed plan)?(?:,?\s+in \d+ of \d+ years)?"
    r",?\s+(?:against|versus|vs\.?|compared "
    r"(?:with|to))\s+(\$\d+(?:\.\d+)?|\d+(?:\.\d+)?%)(?!\s+(?:a year\s+)?(?:under|for|in|on|"
    r"with|by|from) the optimi[sz]ed\b)",
    I,
)
# A bracket's pair where a plan has no taxable income on one side.
_BRACKET_SIDE = r"(no taxable income|\d+(?:\.\d+)?%)"
_BRACKET_PAIR = re.compile(
    _BRACKET_SIDE + r"(?:,?\s+(?:in \d+ of \d+ years|(?:under|for|on|with) the optimi[sz]ed "
    r"plan))*,?\s+(?:against|versus|vs\.?|compared (?:with|to))\s+" + _BRACKET_SIDE,
    I,
)


def _bracket_side(display: str):
    return "none" if _NO_INCOME.search(display) else _key(display)


_OTHER_GOAL = re.compile(r"\bmedian net to heirs\b|\bsustainable spending\b|\bprobability\b", I)
_WOULD = re.compile(r"\bwould\b|'d\b", I)


def _regions(t: str, secs: list[Section], sayable: list[Claim]) -> list[tuple[str, list[Claim]]]:
    """The text of each section with its claims, and the text outside them with all."""
    plan_level = [c for c in sayable if c.kind != "phase"]
    out = [(outside_text(t, secs), sayable)]
    out += [(section_text(t, [s]), [s.claim] + plan_level) for s in secs]
    return out


# A year said with a span: "through 2042", "from 2043", "after 2042" (2043 on).
_SPAN_YEAR = re.compile(rf"(?<![\d$.,])(?:\b(after|before)\s+)?({_YEAR})(?!\d|\.\d|%)", I)


def _span_years(claim: Claim) -> dict[str, tuple[int, int]]:
    """Each span line's first and last year, by line id: a span runs to the year before
    the next one starts, the last to the phase's end."""
    end = int((claim.span or "0").split(" to ")[-1])
    by_line: dict[str, list[tuple[int, str]]] = {}
    for x in claim.lines:
        base, at, year = x.line_id.partition("@")
        if at:
            by_line.setdefault(base, []).append((int(year), x.line_id))
    out = {}
    for spans in by_line.values():
        spans.sort()
        for k, (first, line_id) in enumerate(spans):
            out[line_id] = (first, spans[k + 1][0] - 1 if k + 1 < len(spans) else end)
    return out


def _years_said(t: str, a: int, b: int) -> list[int]:
    """The years between ``a`` and ``b``, "after 2042" as 2043 and "before 2043" as 2042."""
    out = []
    for m in _SPAN_YEAR.finditer(t, a, b):
        y, word = int(m.group(2)), (m.group(1) or "").lower()
        out.append(y + 1 if word == "after" else y - 1 if word == "before" else y)
    return out


def _span_side(
    t: str, at: tuple[int, int], own: tuple[int, int], others: list[tuple[int, int]]
) -> str | None:
    """Whether the text at ``at`` names a year of the own span ("own"), else only of
    another span ("other"), else neither (None)."""
    years = _years_said(t, *at)
    if any(own[0] <= y <= own[1] for y in years):
        return "own"
    if any(a <= y <= b for y in years for a, b in others):
        return "other"
    return None


def _span_binding(t: str, secs: list[Section], sayable: list[Claim], check: _Check) -> None:
    """A span line's figure keeps its span's years: its clause, else its sentence, names
    a year of its own span, and not only years of the line's other span. Judged where
    one span line of the section holds the figure and no plan-level claim does; the
    phase's own span ("2032 to 2044") is not a span's year."""
    masked = mask_phase_labels(t, phase_claims(sayable))
    plan_keys = {
        k for c in sayable if c.kind != "phase" for f in c.figures if (k := _key(f.display))
    }
    sents, clauses = sentences(masked), segments(masked)
    for sec in secs:
        claim = sec.claim
        spans = _span_years(claim)
        if not spans:
            continue
        text = section_text(masked, [sec])
        if claim.span:
            text = _blank(text, [m.span() for m in re.finditer(_span_regex(claim.span), text, I)])
        holders: dict[tuple, set[str]] = {}
        for x in claim.lines:
            for f in (x.optimized, x.base):
                if k := _key(f.display):
                    holders.setdefault(k, set()).add(x.line_id)
        nouns = {x.line_id: x.noun for x in claim.lines}
        for m in mentions(text):
            key = (m.value, m.unit)
            held = holders.get(key, set())
            if m.unit != "$" or len(held) != 1 or key in plan_keys or key in extra_keys(claim):
                continue
            (line_id,) = held
            if line_id not in spans:
                continue
            first, last = spans[line_id]
            base = line_id.partition("@")[0]
            others = [v for k, v in spans.items() if k != line_id and k.startswith(base + "@")]
            clause = next(((a, b) for a, b in clauses if a <= m.start < b), None)
            sent = next(((a, b) for a, b in sents if a <= m.start < b), None)
            found = (clause and _span_side(text, clause, (first, last), others)) or (
                sent and _span_side(text, sent, (first, last), others)
            )
            if found == "own":
                continue
            check.fail(
                figure=m.text,
                noun=nouns[line_id],
                reason="a span's figure under the other span's years"
                if found == "other"
                else "a span's figure without its span's years",
                at=m.start,
            )


def measure_binding(
    t: str, secs: list[Section], sayable: list[Claim], packet: ExplanationPacket
) -> GuardCheck:
    """A dollar or percent figure belongs to the line its nearest noun on the left names
    (a bracket, an effective rate, the probability of success, a severity, an account),
    when some line holds it; a yearly figure keeps "a year" in its clause and a total
    gains none; a bracket is never called a marginal rate or the tax on the next dollar;
    a change taken out (an effect) keeps "would", keeps "a year" only when it is a
    spending effect, and never sits beside another goal; a span line's figure keeps its
    span's years (`_span_binding`)."""
    check = _Check("measure_binding")
    labels = weakness_labels(packet)
    for text, scope in _regions(t, secs, sayable):
        masked = mask_phase_labels(text, phase_claims(sayable))
        masked = _mask_all(masked, [FLOOR_SAID, _NO_INCOME])
        for label in labels:
            masked = _blank(masked, _find_label(masked, label))
        ms = measures_of(scope)
        index = ms.by_alias()
        # A total in dollars that no yearly figure shares never gains "a year".
        per_year = {
            k
            for c in scope
            for f in c.figures
            if f.unit == "dollars_per_year" and (k := _key(f.display))
        }
        totals = {
            k for c in scope for f in c.figures if f.unit == "dollars" and (k := _key(f.display))
        } - per_year
        pair_of = {
            (c.claim_id, x.line_id): (_key(x.optimized.display), _key(x.base.display))
            for c in scope
            for x in c.lines
        }
        brackets = {k for m in ms.measures if m.line_id == "bracket" for k in m.keys}
        bracket_ways = {
            (_bracket_side(x.optimized.display), _bracket_side(x.base.display))
            for c in scope
            for x in c.lines
            if x.line_id == "bracket"
        }
        for pm in _BRACKET_PAIR.finditer(text):
            s1, s2 = _bracket_side(pm.group(1)), _bracket_side(pm.group(2))
            if "none" not in (s1, s2) or s1 == s2:
                continue  # two rates: `_LINE_PAIR` reads them
            head = next((x for x, y in segments(text) if x <= pm.start() < y), pm.start())
            if re.search(r"\bbase\b", text[head : pm.start()], I):
                continue
            if (s2, s1) in bracket_ways and (s1, s2) not in bracket_ways:
                check.fail(
                    figure=pm.group(0),
                    noun="bracket",
                    reason="the plans swapped in a line",
                    at=pm.start(),
                )
        for a, b in segments(masked):
            hits = _noun_hits(masked, a, b, index)
            found = [m for m in mentions(masked[a:b]) if m.unit in ("$", "%")]
            clause = masked[a:b]
            if _MARGINAL.search(clause) and (
                _MARGINAL_BRACKET.search(clause)
                or any((m.value, m.unit) in brackets for m in found)
            ):
                check.fail(figure="", reason="bracket called a marginal rate", at=a)
            # A line's two figures in the wrong order: the base plan's said first. Judged
            # only where the noun's lines hold the pair one way round.
            for pm in _LINE_PAIR.finditer(masked, a, b):
                if re.search(r"\bbase\b", masked[a : pm.start()], I):
                    continue
                k1, k2 = _key(pm.group(1)), _key(pm.group(2))
                left = [h for h in hits if h[1] <= pm.start()]
                if not (k1 and k2) or k1 == k2 or not left:
                    continue
                ways = {pair_of.get((x.claim_id, x.line_id)) for x in left[-1][3]}
                if (k2, k1) in ways and (k1, k2) not in ways:
                    check.fail(
                        figure=pm.group(0),
                        noun=left[-1][2],
                        reason="the plans swapped in a line",
                        at=a + pm.start(),
                    )
            for m in found:
                at = a + m.start
                key = (m.value, m.unit)
                total_said_a_year = key in totals and (
                    _YEARLY_AFTER.match(masked, a + m.end) or _YEARLY_BEFORE.search(masked, a, at)
                )
                if total_said_a_year:
                    check.fail(figure=m.text, reason="a total said a year", at=at)
                owners = ms.owners(key)
                if not owners or key in ms.free:
                    continue
                left = [h for h in hits if h[1] <= at]
                if not left:
                    continue
                noun = left[-1]
                bound = [x for x in noun[3] if x in owners]
                if not bound:
                    check.fail(
                        figure=m.text,
                        noun=noun[2],
                        belongs_to=sorted({f"{x.claim_id}:{x.line_id}" for x in owners}),
                        at=at,
                    )
                    continue
                if m.unit != "$":
                    continue
                if all(x.yearly for x in bound) and (
                    not _YEARLY.search(clause) or _TOTAL_AFTER.match(masked, a + m.end)
                ):
                    check.fail(
                        figure=m.text, noun=noun[2], reason="a yearly figure without a year", at=at
                    )
                elif (
                    not total_said_a_year
                    and not any(x.yearly for x in bound)
                    and _YEARLY_AFTER.match(masked, a + m.end)
                ):
                    check.fail(figure=m.text, noun=noun[2], reason="a total said a year", at=at)
    sents, clauses = sentences(t), segments(t)
    for s in secs:
        claim = s.claim
        others = {
            k
            for f, r in zip(claim.figures, claim.roles, strict=False)
            if r != "effect"
            for k in _display_keys(f.display)
        }
        for f, role in zip(claim.figures, claim.roles, strict=False):
            # An effect whose value another of the claim's figures shows is not judged.
            if role != "effect" or _key(f.display) in others:
                continue
            pattern = _anchor_pattern(canon(f.display).replace(" a year", ""))
            spending = f.display.endswith("a year")
            for m in pattern.finditer(t, s.start, s.end):
                sent = next(((a, b) for a, b in sents if a <= m.start() < b), None)
                clause = next(((a, b) for a, b in clauses if a <= m.start() < b), sent)
                if sent and not _WOULD.search(t, *sent):
                    check.fail(figure=m.group(0), reason="an effect without would", at=m.start())
                if clause and _OTHER_GOAL.search(t, *clause):
                    check.fail(
                        figure=m.group(0), reason="an effect beside another goal", at=m.start()
                    )
                # Its subject, just before it: "that estate would be", not "heirs' tax".
                before = t[max(clause[0] if clause else 0, m.start() - 40) : m.start()]
                said_of_tax = _EFFECT_TAX_AFTER.match(t, m.end())
                if (
                    said_of_tax
                    or _ESTATE_BEFORE_TAX.search(before)
                    or (
                        _EFFECT_OTHER.search(before)
                        and not re.search(r"\b(?:estate|spending)\b", before, I)
                    )
                ):
                    check.fail(
                        figure=m.group(0), reason="an effect said of another measure", at=m.start()
                    )
                after = bool(_YEARLY_AFTER.match(t, m.end()))
                if spending != after:
                    check.fail(
                        figure=m.group(0),
                        reason="a spending effect without a year"
                        if spending
                        else "an estate effect said a year",
                        at=m.start(),
                    )
    _span_binding(t, secs, sayable, check)
    return check.done(", ".join(i.get("figure") or i.get("reason", "") for i in check.items))


_RANK = re.compile(
    r"\bmost\s+impact(?:ful)?\b|\b(?:adds?|add|does|do)\s+the\s+most\b|"
    r"\bcontribut(?:e|es|ed|ing)\s+(?:the\s+)?most\b|"
    r"\b(?:adds?|add|does|do|contribut(?:e|es|ed|ing))\s+more\b[^.;]{0,60}?\bthan\s+any\s+other\b|"
    r"\b(?:largest|biggest|greatest|main|leading|top|chief|primary)\s+contributor\b|"
    r"\bmost\s+(?:significant|influential|consequential|valuable)\b|\bcosts?\s+heirs\s+"
    r"(?:the\s+most|more\s+than\s+any\s+other)\b|\bcostliest\b|\bmatters?\s+(?:the\s+)?most\b|"
    r"\bmost\s+important\b|\b(?:most|largest|biggest|greatest|main|key|primary|chief|top)\s+"
    r"(?:single\s+)?(?:change|effect|impact|driver|decision|difference)s?\b",
    I,
)
_RANK_NEUTRAL = [
    re.compile(r"\bin most years\b", I),
    re.compile(r"\bwith the most years\b", I),
    re.compile(r"\bthe most (?:it|the plan) can (?:spend|fund|afford)\b", I),
    # No change named: "neither adds the most", "no single change adds the most".
    re.compile(
        r"\b(?:neither|none|nothing|no (?:single |one )?change)(?:\s+(?:of\s+)?(?:them|the two|"
        r"these|those|the changes|its changes|one))?\s+(?:adds?|does)\s+the\s+most\b",
        I,
    ),
]
_SHARE = re.compile(
    r"\bmost of\b|\bthe bulk of\b|\baccounts? for\b|\baccounted for\b|\bresponsible for\b|"
    r"\b(?:a|the|its|their)\s+share of\b|\b\d+(?:\.\d+)?% of\b|\b(?:nearly|almost|virtually)\s+"
    r"all\s+of\b|\bthe whole of\b",
    I,
)
_SHARE_OF_GAIN = re.compile(
    r"(?:\s+[\w'-]+){0,4}?\s+(?:gains?|effects?|differences?|gaps?|increases?|improvements?|"
    r"higher estate)\b",
    I,
)
# A ratio of one change to another: "four times what the conversions add", "twice as much".
_RATIO = re.compile(
    r"\b(?:\d+(?:\.\d+)?|two|three|four|five|six|seven|eight|nine|ten|several|many)\s+times\b|"
    r"\btwice\s+(?:as|what|the)\b|\bhalf\s+(?:as\s+much|what)\b",
    I,
)
# Words that widen a rank to the whole plan: "Of all the plan's changes, ... adds the most".
_PLAN_WIDE = re.compile(
    r"\b(?:the\s+)?plan's\s+changes\b|\ball\s+(?:of\s+)?(?:the\s+|its\s+)?changes\b|"
    r"\b(?:the\s+)?(?:whole|entire)\s+plan\b|\bacross\s+the\s+plan\b|\boverall\b|"
    r"\bin\s+any\s+(?:phase|years)\b",
    I,
)
_NONE_NAMED = re.compile(r"\bno (?:single |one )?change\b|\bnone of (?:the|its) changes\b", I)
# The rank's own scope: "Of the changes in these years", "in this phase".
_PHASE_SCOPE = re.compile(
    r"\b(?:in|during|over|across|for|of|within|among)\s+(?:these|those|this|that)\s+"
    r"(?:years?|phases?|periods?|spans?)\b",
    I,
)


def _phase_scoped(t: str, a: int, b: int, at: int, claim: Claim) -> bool:
    """The rank's clause (the sentence cut at a colon or semicolon around the rank word
    at ``at``) keeps it to the phase: in its scope words, its span or its label."""
    cuts = [m.end() for m in re.finditer(r"[:;]", t[a:at])]
    a = a + cuts[-1] if cuts else a
    after = re.search(r"[:;]", t[at:b])
    said = t[a : at + after.start()] if after else t[a:b]
    return bool(
        _PHASE_SCOPE.search(said)
        or (claim.span and re.search(_span_regex(claim.span), said, I))
        or re.search(_label_regex(claim), said, I)
    )


def label_words(t: str, secs: list[Section], sayable: list[Claim]) -> GuardCheck:
    """A rank word ("adds the most", "most impactful", "the biggest change") sits only in
    the section of a phase that has a label, in a sentence that names that label's change
    as its words require and keeps it to the phase (its scope words, span or label) and
    does not widen it to the whole plan; a share word ("most
    of", "accounts for") never sits in a sentence with a rank word or a change's effect,
    and never before a gain, an effect, a difference or a gap; no ratio ("four times",
    "twice as much") is given."""
    check = _Check("label_words")
    masked = _mask_all(t, _RANK_NEUTRAL)
    for a, b in sentences(t):
        if _NONE_NAMED.search(t, a, b) and _anchor_pattern("$500").search(t, a, b):
            masked = _blank(masked, [(a, b)])
    effects = [
        canon(f.display)
        for c in phase_claims(sayable)
        for f, r in zip(c.figures, c.roles, strict=False)
        if r == "effect"
    ]
    for a, b in sentences(t):
        ranks = list(_RANK.finditer(masked, a, b))
        for r in ranks:
            sec = next((s for s in secs if s.start <= r.start() < s.end), None)
            named = None
            if sec is not None:
                named = next(
                    (
                        q.near_any_of[0]
                        for q in sec.claim.requires
                        if q.name.startswith("label:") and q.near_any_of
                    ),
                    None,
                )
            if named is None:
                check.fail(
                    word=r.group(0),
                    at=r.start(),
                    reason="outside a labelled phase" if sec else "outside a phase section",
                )
            elif not re.search(named, t[a:b], I):
                check.fail(
                    word=r.group(0), at=r.start(), reason="not its change", claim=sec.claim.claim_id
                )
            elif _PLAN_WIDE.search(masked, a, b) or not _phase_scoped(
                t, a, b, r.start(), sec.claim
            ):
                check.fail(
                    word=r.group(0),
                    at=r.start(),
                    reason="ranked plan-wide",
                    claim=sec.claim.claim_id,
                )
        for s in _SHARE.finditer(masked, a, b):
            replay = any(_anchor_pattern(e.replace(" a year", "")).search(t, a, b) for e in effects)
            if ranks or replay or _SHARE_OF_GAIN.match(masked, s.end()):
                check.fail(word=s.group(0), at=s.start(), reason="a share of a change")
        for r in _RATIO.finditer(masked, a, b):
            check.fail(word=r.group(0), at=r.start(), reason="a ratio of changes")
    return check.done(", ".join(i["word"] for i in check.items))


# the changed checks' phase parts -------------------------------------------------------

# A phase claim's requirements read in its own section; the rest in the whole text.
KEYED = ("impact:", "label:", "basis:tax:", "tag:")


def must_say_in_sections(
    t: str, claim: Claim, secs: list[Section]
) -> tuple[list[str], list[str], bool]:
    """A must-say phase claim's missing anchors and unmet requirements, read in its own
    sections; and whether it has none."""
    parts = [s for s in secs if s.claim is claim]
    inside = section_text(t, parts) if parts else ""
    # The span may be said as a section opens on it: "2033-2038", "2033 through 2038".
    missing = [
        a
        for a in claim.anchors
        if not (re.compile(_span_regex(a), I) if a == claim.span else _anchor_pattern(a)).search(
            inside
        )
    ]
    unmet = [
        r.name
        for r in claim.requires
        if not requirement_met(inside if r.name.startswith(KEYED) else t, r)
    ]
    return missing, unmet, not parts


def year_ranges(t: str, sayable: list[Claim]) -> list[tuple[str, int]]:
    """Each year range in ``t`` that is not a span a claim gives, as a pair."""
    allowed = {tuple(c.span.split(" to ")) for c in sayable if c.span and " to " in c.span}
    for claim in sayable:
        for m in _RANGE.finditer(canon(claim.statement)):
            allowed.add(tuple(x for x in m.groups() if x))
    out = []
    for m in _RANGE.finditer(t):
        pair = tuple(x for x in m.groups() if x)
        if pair not in allowed:
            out.append((m.group(0), m.start()))
    return out


_BRACKET_LAW = re.compile(
    r"\b\d+(?:\.\d+)?% (?:tax )?bracket\b|\btop of (?:the|a|its|their) (?:\d+(?:\.\d+)?% )?"
    r"(?:tax )?bracket\b|\bbracket(?:'s)? top\b",
    I,
)


def mask_bracket_law(t: str) -> str:
    """A federal bracket and its top are public tax law: blanked before the check of a
    rule's stated line."""
    return _mask_all(t, [_BRACKET_LAW])


RISK_WORDS = (
    "risky",
    "riskier",
    "riskiest",
    "highest risk",
    "highest-risk",
    "high-risk",
    "higher risk",
    "most risk",
)
_STRESS_LIST = re.compile(
    r"\b(?:healthcare|early retirement|inflation)(?:\s*,\s*(?:and\s+|or\s+)?(?:healthcare|early "
    r"retirement|inflation)|\s+(?:and|or)\s+(?:healthcare|early retirement|inflation))*\s+risks?\b",
    I,
)


def bare_risk(t: str, sayable: list[Claim], packet: ExplanationPacket) -> list[str]:
    """ "Risk" outside the labels that hold it: Shortfall risk, the three stress risks
    (also listed together) and the weakness labels."""
    masked = _mask_all(t, [_STRESS_LIST])
    labels = weakness_labels(packet) + ["Shortfall risk"]
    labels += [x for c in sayable for x in (c.label, *c.labels) if x and "risk" in x.lower()]
    for label in dict.fromkeys(labels):
        masked = _blank(masked, _find_label(masked, label))
    return [m.group(0) for m in re.finditer(r"\brisks?\b", masked, I)]


def _said_ways(line: Line) -> tuple[str, frozenset[str]]:
    """How a line moved, and the words that may say so: its own, and for a line that
    moved less than a change but shows two different figures, also what they show."""
    allowed = {line.moved}
    if line.moved == "same":
        o, b = _key(line.optimized.display), _key(line.base.display)
        if o and b and o[1] == b[1] and o[0] != b[0]:
            allowed.add("higher" if o[0] > b[0] else "lower")
    return line.moved, frozenset(allowed)


def line_directions(
    t: str, secs: list[Section], sayable: list[Claim], packet: ExplanationPacket
) -> list[dict]:
    """Higher, lower or the same said of a line's figure: the word's nearest dollar or
    percent figure in its clause, when one line holds it (or lines that moved apart hold
    it and the noun before the word names one), must be how that line moved. A line that
    moved less than a change (``same``) whose two figures show differently may also be
    called what its figures show: $71,500 is higher than $71,300."""
    words = re.compile(
        r"\b(?:(higher|more|larger|greater|increase[sd]?|rises?|rose|rising|risen|"
        r"climb(?:s|ed|ing)?|grow(?:s|n|ing)?|grew|jump(?:s|ed)?|go(?:es)? up|"
        r"(?:is|are) up(?!\s+to\b))|(lower|less|smaller|fewer|decrease[sd]?|falls?|fell|"
        r"falling|fallen|drop(?:s|ped)?|declin(?:e|es|ed|ing)|shrinks?|shrank|"
        r"go(?:es)? down|(?:is|are) down)(?!\s+short\b)|(the same|unchanged|about the same|"
        r"no change))\b",
        I,
    )
    out = []
    for i, (text, scope) in enumerate(_regions(t, secs, sayable)):
        masked = mask_phase_labels(text, phase_claims(sayable))
        masked = _mask_all(masked, [FLOOR_SAID])
        neutral = _mask_all(masked, _CAUSE_NEUTRAL)  # "Even so" is no cause
        moved: dict[tuple, dict[tuple[str, str], tuple[str, frozenset[str]]]] = {}
        other: set = set()
        index = measures_of(scope).by_alias()
        for claim in scope:
            held = set()
            for line in claim.lines:
                ways = _said_ways(line)
                for f in (line.optimized, line.base):
                    k = _key(f.display)
                    if k:
                        held.add(k)
                        moved.setdefault(k, {})[(claim.claim_id, line.line_id)] = ways
            other |= (
                extra_keys(claim)
                if claim.lines
                else {k for f in claim.figures if (k := _key(f.display)) and k not in held}
            )
            # Outside the sections (the first region), any number a claim without lines
            # says (a path's tax, a balance) is another value, whatever line shares it.
            if i == 0 and not claim.lines:
                other |= {(m.value, m.unit) for m in mentions(canon(claim.statement))}
        for a, b in segments(masked):
            found = [m for m in mentions(masked[a:b]) if m.unit in ("$", "%")]
            if not found:
                continue
            cause = _CAUSE.search(neutral, a, b)
            hits = _noun_hits(masked, a, b, index)
            for w in words.finditer(masked, a, cause.start() if cause else b):
                said = "higher" if w.group(1) else "lower" if w.group(2) else "same"
                nearest = min(
                    found,
                    key=lambda m: min(abs(a + m.start - w.end()), abs(w.start() - (a + m.end))),
                )
                key = (nearest.value, nearest.unit)
                by_line = moved.get(key)
                if not by_line or key in other:
                    continue
                ways = set(by_line.values())
                left = [h for h in hits if h[1] <= w.start()]
                if len(ways) > 1 and left:
                    named = {(x.claim_id, x.line_id) for x in left[-1][3]}
                    ways = {v for k, v in by_line.items() if k in named}
                if len(ways) != 1:
                    continue
                ((way, allowed),) = ways
                if said not in allowed:
                    out.append(
                        {
                            "word": w.group(0),
                            "expected": way,
                            "figure": nearest.text,
                            "at": w.start(),
                        }
                    )
    return out
