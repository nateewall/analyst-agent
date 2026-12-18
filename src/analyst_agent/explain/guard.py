"""The output guard: deterministic checks on the last text before a person reads it.

Code first. The spec adds a judge after these checks, which would check meaning; that
stage is not built here. The vocabulary table and the must-say list belong to
compliance, and the phrase lists below (banned words, status, direction and move words,
plan words, option terms, recommend words, not-modeled phrases and the language of a
stated line) are placeholders until compliance's table arrives.

Every check reads one canonical form of the text (`canon`): number words before a unit,
"percent", "percentage points", thousands commas, trailing zeros after a decimal point,
Markdown and line breaks are written one way. So "41.8 percent" is "41.8%", but a
rounded figure ("42%"), a reworded label, or basis points written as points is still a
different figure or label, and is blocked.

The checks, in order (MVP1 step 5, policy placeholder-2): not_empty, number_provenance
(every number, and every fraction or ratio in words, is in a claim), must_say_present
(each must-say claim's anchors and required phrases), forbidden_phrases (each claim's
forbidden phrases: a funded need called short, no weakness left while one remains),
never_say_absent, threshold_language, status_words (each weakness's status word, and a
weakness new under the optimized plan never said to be still present), direction_words,
plan_attribution (each figure's plan, role and label), options, result_first,
vocabulary, no_caller_relay. Each failed check carries detail items.

The strict decision is the one enforced. A lenient decision is computed beside it: a
weakness given no status word, or no "none remains" phrase, does not block it (those
items are ``strict_only``); a status word that contradicts always blocks.

What the checks do not read, and leave to the judge stage: whether a meaning is said
(only a library's required phrases are checked), advice outside the option terms below,
and a label reworded beyond its first word.
"""

import functools
import re
import unicodedata
from dataclasses import dataclass
from typing import Any

from ..contracts import Claim, ExplanationPacket, Frozen, Requirement

GUARD_POLICY_VERSION = "placeholder-3"

# Placeholder vocabulary table: severity and certainty words the agent may not use.
BANNED_WORDS = (
    "guarantee",
    "risk-free",
    "risk free",
    "certain to",
    "cannot fail",
    "can't fail",
    "surely",
    "definitely",
    "disaster",
    "catastroph",
)
# The result comes before any acknowledgement.
ACKNOWLEDGEMENTS = (
    "i understand",
    "i hear",
    "thank you",
    "thanks for",
    "good question",
    "great question",
    "i appreciate",
)
# Caller free text shorter than this is too generic to count as relayed wording.
_MIN_RELAY_LENGTH = 12
I = re.IGNORECASE  # noqa: E741


class GuardCheck(Frozen):
    name: str
    passed: bool
    detail: str = ""
    # What failed, for the logs (MVP1 step 6).
    items: tuple[dict[str, Any], ...] = ()


class GuardDecision(Frozen):
    # The strict decision: the one the harness enforces.
    passed: bool
    policy_version: str
    checks: tuple[GuardCheck, ...]
    # The lenient decision: an item marked strict_only does not block it.
    lenient_passed: bool
    # The canonical form's rewrites, by kind.
    rewrites: dict[str, int] = {}
    text_chars: int = 0

    def failed(self) -> tuple[str, ...]:
        return tuple(c.name for c in self.checks if not c.passed)

    def lenient_failed(self) -> tuple[str, ...]:
        return tuple(c.name for c in self.checks if _blocks_lenient(c))


def _blocks_lenient(check: GuardCheck) -> bool:
    if check.passed:
        return False
    return not check.items or not all(item.get("strict_only") for item in check.items)


# the canonical form ------------------------------------------------------------------

_SMALL = {
    w: i
    for i, w in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen "
        "fourteen fifteen sixteen seventeen eighteen nineteen".split()
    )
}
_TENS = {
    w: 10 * (i + 2)
    for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())
}
_NUMWORD = (
    r"(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|"
    r"fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|"
    r"seventy|eighty|ninety|hundred|thousand|a|and)"
)
_UNIT_AFTER = (
    r"(?=(?:\s|-)+(?:percent\b|per cent\b|%|percentage points?\b|points?\b|basis points?\b|"
    r"years?\b|simulated\b|market paths\b|paths\b))"
)
_NUMBER_PHRASE = re.compile(rf"\b(?:{_NUMWORD})(?:(?:\s|-)+(?:{_NUMWORD}))*\b{_UNIT_AFTER}", I)


def _words_to_int(phrase: str) -> int | None:
    total, current, seen = 0, 0, False
    for word in re.split(r"[\s-]+", phrase.lower()):
        if word == "and":
            continue
        if word == "a":
            current = max(current, 1)
            continue
        if word in _SMALL:
            current += _SMALL[word]
            seen = True
        elif word in _TENS:
            current += _TENS[word]
            seen = True
        elif word == "hundred":
            current = max(current, 1) * 100
            seen = True
        elif word == "thousand":
            total += max(current, 1) * 1000
            current = 0
            seen = True
        else:
            return None
    return total + current if seen else None


def _number_words(text: str, counter: dict[str, int]) -> str:
    """Number words before a unit as digits ("two years" is "2 years"); "a year" stays."""

    def repl(m: re.Match) -> str:
        phrase = m.group(0)
        if phrase.strip().lower() in ("a", "and", "a and"):
            return phrase
        value = _words_to_int(phrase)
        if value is None:
            return phrase
        lead = re.match(r"^(a|and)\s+", phrase, I)
        if lead and lead.group(1).lower() == "a" and not re.search(r"hundred|thousand", phrase, I):
            return phrase
        counter["number_words"] = counter.get("number_words", 0) + 1
        return str(value)

    return _NUMBER_PHRASE.sub(repl, text)


# (pattern, replacement, the kind counted in `GuardDecision.rewrites` or None)
_REWRITES: list[tuple[re.Pattern, str, str | None]] = [
    (re.compile(r"(\d)\s*(?:percent|per cent|pct)\b", I), r"\1%", "percent"),
    (re.compile(r"(\d)\s+%"), r"\1%", "percent"),
    (re.compile(r"\bpercentage[\s-]+point(s?)\b", I), r"point\1", "percentage_points"),
    (re.compile(r"\bpct\.?\s+point(s?)\b", I), r"point\1", "percentage_points"),
    (re.compile(r"(\d)\s*(?:bps|bp)\b", I), r"\1 basis points", "basis_points"),
    (re.compile(r"(\d)-(point|year|basis point)s?\b", I), r"\1 \2", "hyphen_unit"),
    (re.compile(r"(\d)\s+basis[\s-]+points?\b", I), r"\1 basis points", None),
    (re.compile(r"(\d)\s+points?\b", I), r"\1 points", None),
    (re.compile(r"(\d)\s+years?\b", I), r"\1 years", None),
    (re.compile(r"\$\s+(\d)"), r"$\1", None),
    (re.compile(r"(?:USD|US\$)\s*(\d)"), r"$\1", "dollars"),
    (
        re.compile(r"(?<![$\d.,])(\d[\d,]*(?:\.\d+)?)\s+(?:US\s+)?dollars\b", I),
        r"$\1",
        "dollars",
    ),
    (re.compile(r"(?<=\d),(?=\d{3}(?!\d))"), "", None),
    (re.compile(r"\brequired minimum distributions\b", I), "RMDs", "rmd"),
    (re.compile(r"\brequired minimum distribution\b", I), "RMD", "rmd"),
    # "from 8 years to zero" is "from 8 years to 0 years".
    (
        re.compile(
            r"(\bfrom \$?\d+(?:\.\d+)?)(%| points| years| basis points)? to (?:zero|none)\b", I
        ),
        r"\1\2 to 0\2",
        "zero",
    ),
]
# Abbreviations whose dot would end a sentence.
_ABBREVIATIONS = [(re.compile(r"\bvs\.", I), "vs"), (re.compile(r"\be\.g\.", I), "eg")]
_TRAIL = re.compile(r"(?<![\d.])(\d+)\.(\d*?)0+(?![\d])")


def canon(text: str, counter: dict[str, int] | None = None) -> str:
    """The one form every check reads; ``counter`` counts the rewrites by kind."""
    counter = {} if counter is None else counter
    t = unicodedata.normalize("NFKC", text)
    t = re.sub("[‘’‛′]", "'", t)
    t = re.sub("[“”‟″]", '"', t)
    t = re.sub("[‐-―−]", "-", t)
    # Markdown a model may add: emphasis, headings, bullets. A line break ends a sentence.
    t, n = re.subn(r"\*\*|__|(?<![\w*])\*(?=\w)|(?<=\w)\*(?![\w*])", "", t)
    t = re.sub(r"(?m)^[ \t]*#+[ \t]*", "", t)
    t, k = re.subn(r"(?m)^[ \t]*(?:[-*•]|\d+[.)])[ \t]+", "", t)
    if n + k:
        counter["markdown"] = counter.get("markdown", 0) + n + k
    t = re.sub(r"[^\S\n]+", " ", t)
    t = re.sub(r" ?\n\s*", "\n", t).strip()
    for pattern, repl in _ABBREVIATIONS:
        t = pattern.sub(repl, t)
    t = _number_words(t, counter)
    for pattern, repl, name in _REWRITES:
        t, n = pattern.subn(repl, t)
        if name and n:
            counter[name] = counter.get(name, 0) + n
    return _TRAIL.sub(lambda m: m.group(1) + ("." + m.group(2) if m.group(2) else ""), t)


# figures in the text -------------------------------------------------------------------

_MENTION = re.compile(r"(?<![\w.])(\$?)(\d+(?:\.\d+)?)(%| basis points| points| years)?(?![\d])")
_UNITS = {"%": "%", " basis points": "bp", " points": "pt", " years": "yr"}
# A fraction or a ratio in words is a number too: it must be in a claim's own words.
_RATIO_WORDS = re.compile(
    r"\b(?:(?:a|one|two|three)[\s-]+(?:half|halves|thirds?|quarters?|fifths?|sixths?|sevenths?|"
    r"eighths?|ninths?|tenths?)\s+of|halved|halving|doubled|doubling|tripled|twice|(?:one|two|"
    r"three|four|five|six|seven|eight|nine|ten)\s+(?:in|out of)\s+(?:two|three|four|five|six|"
    r"seven|eight|nine|ten|every|\d+))\b",
    I,
)


@dataclass(frozen=True)
class Mention:
    start: int
    end: int
    value: float
    unit: str  # "$", "%", "bp", "pt", "yr" or ""
    text: str


def mentions(t: str) -> list[Mention]:
    """Every number in canonical text ``t``, with its unit."""
    out = []
    for m in _MENTION.finditer(t):
        unit = "$" if m.group(1) else _UNITS.get(m.group(3) or "", "")
        out.append(Mention(m.start(), m.end(), float(m.group(2)), unit, m.group(0)))
    return out


@functools.lru_cache(maxsize=4096)
def _figure_key(display: str) -> tuple[float, str] | None:
    found = mentions(canon(display))
    return (found[0].value, found[0].unit) if found else None


# sentences and clauses -----------------------------------------------------------------

# A sentence ends at ". " only when the dot is not inside a number; a line break ends one.
_SENT_SPLIT = re.compile(r"(?<!\d)[.!?]+(?=\s|$)|(?<=\d)\.(?=\s+[A-Z])|\n+")
# The whitespace before a joining word starts at a comma or after a non-space, so a long
# run of blanks is not searched once per blank.
_SEGMENT_SPLIT = re.compile(
    r";|(?:,\s+|(?<![\s,])\s+)\b(?:but|while|whereas|although|though|however)\b|(?<!\s)\s+-\s+",
    I,
)


def _spans(t: str, splitter: re.Pattern) -> list[tuple[int, int]]:
    out, start = [], 0
    for m in splitter.finditer(t):
        if m.start() > start:
            out.append((start, m.start()))
        start = m.end()
    if start < len(t):
        out.append((start, len(t)))
    return [(a, b) for a, b in out if t[a:b].strip()]


def sentences(t: str) -> list[tuple[int, int]]:
    return _spans(t, _SENT_SPLIT)


def _clauses(t: str, a: int, b: int) -> list[tuple[int, int]]:
    return [(a + x, a + y) for x, y in _spans(t[a:b], _SEGMENT_SPLIT)]


def segments(t: str) -> list[tuple[int, int]]:
    """Clauses: each sentence cut at semicolons, but, while, although, however, " - "."""
    return [clause for a, b in sentences(t) for clause in _clauses(t, a, b)]


# phrase lists (placeholders) -----------------------------------------------------------

THRESHOLD_LANGUAGE = [
    re.compile(r"\b(?:cut-?offs?|trigger (?:level|point)s?|tripwires?|trip points?)\b", I),
    re.compile(r"\b(?:line|bar|limit|mark|trigger)\s+(?:of|at)\s+\$?\d", I),
    re.compile(r"\d(?:%| points| years)?\s+(?:line|bar|cut-?off|limit|trigger|mark)\b", I),
    # "flagged above 10 points", but not "flagged, falling from 18.2 points to 6.9 points".
    re.compile(
        r"\b(?:flag(?:s|ged)?|count(?:s|ed)? as (?:present|a weakness)|considered (?:present|"
        r"a weakness)|treated as (?:present|a weakness)|deemed (?:present|a weakness)|kicks in)"
        r"\b[^.;,]{0,40}(?:\b(?:at|above|over|below|under|more than|less than|exceeds?)\s+\$?\d"
        r"|\bfrom\s+\$?\d+(?:\.\d+)?(?![\d.])(?!(?:%| basis points| points| years)?\s+to\b))",
        I,
    ),
    re.compile(
        r"\b(?:at|above|over|below|under)\s+\$?\d[\d.]*(?:%| points| years)?\s+or\s+"
        r"(?:more|above|higher|less|below|lower)\b",
        I,
    ),
]

# Status families. Neutral uses are masked first, then the negated forms, then the rest.
# "None of them remain", "no weakness is left": said of no one weakness.
_NONE_LEFT = re.compile(
    r"\b(?:no|none)\b(?!\s+longer)[^.;]{0,60}\b(?:remains?|remaining|left|(?:still )?present|"
    r"outstanding)\b",
    I,
)
_NEUTRAL = [
    re.compile(
        r"\bremain(?:s|ed|ing)?\s+(?:unchanged|the same|at|flat|steady|level|equal|identical|"
        r"constant)\b",
        I,
    ),
    re.compile(r"(?:\d(?:%| points| years| basis points)?)\s+remain(?:s|ed|ing)?\b", I),
    re.compile(r"\bstill\s+(?:at|\$?\d)", I),
    # "the new conversion schedule", "a new tax strategy": not a new weakness.
    re.compile(
        r"\bnew\s+(?:[a-z-]+\s+)?(?:plan|strategy|schedule|approach|withdrawals?|conversions?|"
        r"figures?|numbers?|optimi[sz]ed|tax|roth|mix|order|sequence|level)\b",
        I,
    ),
    _NONE_LEFT,
    re.compile(r"\bremaining (?:years|savings|balance|money|accounts?)\b", I),
]
# A new weakness said to remain is read by name, so "None of this was resolved, and Income
# valley still remains" is not masked whole.
_SAID_NEUTRAL = [p for p in _NEUTRAL if p is not _NONE_LEFT]
_RESOLVED_WORDS = (
    r"(?:resolved?|resolves|eliminated?|eliminates|removed?|removes|cleared|clears?|fixe[sd]|fix|"
    r"closed|gone|disappeared|gone away|solved?|solves|address(?:ed|es)?|taken care of|"
    r"dealt with)"
)
STATUS: list[tuple[str, re.Pattern]] = [
    # A resolved word negated ("not resolved", "has not gone away", "neither ... nor ...
    # was resolved") is remaining.
    (
        "remaining",
        re.compile(
            r"\b(?:not|never|nor)\s+(?:\w+\s+){0,2}?" + _RESOLVED_WORDS + r"\b|\b\w+n't\s+"
            r"(?:\w+\s+){0,2}?" + _RESOLVED_WORDS + r"\b|\bunresolved\b|\bneither\b[^.;]{0,80}?"
            r"\bnor\b[^.;]{0,60}?\b" + _RESOLVED_WORDS + r"\b",
            I,
        ),
    ),
    (
        "resolved",
        re.compile(
            r"\bno longer\b(?:\s+(?:\w+\s+)?(?:remains?|present|exists?|applies|an issue|"
            r"a weakness|a concern|flagged)\b)?|\b(?:does|did|do)(?: not|n't) remain\b",
            I,
        ),
    ),
    (
        "remaining",
        re.compile(
            r"\bstill\s+(?:present|there|a weakness|an issue|a concern|flagged|applies|exists|"
            r"open|remains)\b|\bstay(?:s|ed)?\s+(?:present|a weakness|an issue|in place|open|"
            r"flagged)\b",
            I,
        ),
    ),
    (
        "remaining",
        re.compile(
            r"\b(?:remain|remains|remained|remaining)\b|\bpersist(?:s|ed|ing)?\b|\bcontinues?"
            r"\s+to\s+(?:be|apply|show)\b",
            I,
        ),
    ),
    (
        "resolved",
        re.compile(
            r"\b(?:resolv(?:ed|es)|eliminat(?:ed|es)|remov(?:ed|es)|clear(?:ed|s)(?:\s+up)?|"
            r"fix(?:ed|es)|clos(?:ed|es)|solv(?:ed|es)|address(?:ed|es)|gone|disappear(?:s|ed)?|"
            r"went away|goes away|taken care of|takes care of|took care of|dealt with|"
            r"deals with|gets rid of|got rid of)\b",
            I,
        ),
    ),
    (
        "new",
        re.compile(
            r"\bnew\b|\bnewly\b|\bemerg(?:es|ed|ing|e)\b|\bintroduced (?:by|under|in|with) the "
            r"optimi[sz]ed plan\b|\bcreate[sd]?\b|\bappears? only\b"
            r"|\bwas not present (?:under|in|on|for) the base\b|\bwasn't present\b"
            r"|\bshows? up (?:for the first time|only)\b|\bfor the first time\b"
            r"|\bappears? (?:under|in|with) the optimi[sz]ed plan\b",
            I,
        ),
    ),
]
# The status families each reported status allows.
# A new weakness is present under the optimized plan, so a list of what remains may name it.
_ALLOWED = {"resolved": {"resolved"}, "remaining": {"remaining"}, "new": {"new", "remaining"}}
_PRONOUN = re.compile(r"^\W*(?:it|its|this|that|these|they|both|which|the weakness)\b", I)
# A direction word is carried only by a pronoun that stands for one weakness: "Both
# plans spend the same" is about the plans.
_DIRECTION_PRONOUN = re.compile(r"^\W*(?:it|its|this|that|which|the weakness)\b(?!\s+plans?\b)", I)
# A label that is the object of has, have, had or with, or that is set apart by unlike,
# except, other than and the like, is a reference: it is given no status of its own.
_REFERENCE = re.compile(
    r"(?:\b(?:has|have|had|having|with)\s+(?:(?:also|a|an|the|some|still|any|its|their|this|"
    r"that|less|more|much|little|both)\s+){0,2}|\b(?:unlike|except(?:\s+for)?|besides|"
    r"apart from|other than|rather than|as opposed to|compared (?:with|to)|than|like)\s+"
    r"(?:(?:the|a|an|its)\s+)?)$",
    I,
)
# "has no X", "without X", "free of X": X is resolved.
_ABSENT_OBJECT = re.compile(
    r"(?:\b(?:has|have|had|having|with)\s+no|\bwithout|\bfree of|\brid of)\s+"
    r"(?:(?:any|the|a|an|its)\s+)?$",
    I,
)
# "with X resolved": X takes the participle's status.
_WITH = re.compile(r"\bwith\s+(?:(?:the|its|their|both)\s+)?$", I)
_ADVERBS = re.compile(r"(?:\s*,)?\s+(?:(?:now|fully|largely|still|also|already|then|all)\s+)*", I)

# A weakness new under the optimized plan, said to be still present: these words say the
# base plan had it too. They are read only of a new weakness, and only where they are said
# of it directly (`_said_to_remain`), so they never move another weakness's status.
_BOTH_PLANS = re.compile(
    r"\bstill\s+(?:present|there|a weakness|an issue|a concern|a problem|a risk|a factor|"
    r"flagged|applies|exists|open|remains|on the list|around|counts|counted|has|have|"
    r"(?:shows?|showing|showed)\s+up|appears?|listed|in place|unresolved|among|includes|"
    r"carries|faces|shows|one of the weaknesses|is (?:a weakness|present|there)|"
    r"very much (?:a weakness|present|there))\b|\bstill-present\b"
    r"|\bstay(?:s|ed)?\s+(?:present|a weakness|an issue|a concern|a risk|a problem|in place|"
    r"open|flagged|on the list|on|with the plan)\b|\b(?:remain|remains|remained|remaining)\b"
    r"|\bpersist(?:s|ed|ing|ent)?\b|\bcontinu(?:es|ed)\b(?:\s+to\s+(?:be|apply|show|have|face)\b)?"
    r"|\bcarr(?:y|ies|ied) (?:over|forward)\b|\bleft over\b|\bleftover\b"
    r"|\bling(?:er|ers|ered|ering)\b|\bongoing\b|\bcontinuing\b|\bhold-?over\b|\bsticks? around\b"
    r"|\bsurviv(?:es|ed)\b|\bagain a weakness\b|\bflagged again\b|\bpre-?existing\b"
    r"|\binherit(?:s|ed)?\b(?:\s+from the base plan)?"
    r"|\b(?:shared by|common to) (?:both|the two)(?: plans)?\b"
    r"|\b(?:affects|applies to) both plans\b"
    r"|\b(?:present|flagged|there|a weakness|(?:shows?|showed) up|appears?|appeared|existed|"
    r"exists|is|are|was|were)\s+(?:on|under|in|for)\s+(?:both\s+(?:the\s+base\s+(?:plan\s+)?"
    r"and\s+(?:the\s+)?optimi[sz]ed\s+)?plans?|the\s+base\s+(?:and\s+(?:the\s+)?optimi[sz]ed\s+)?"
    r"plans?)\b"
    r"|\bweaknesses\s+(?:present\s+)?(?:on|in|under|for)\s+both\s+plans\b"
    r"|\bpresent\s+before\s+and\s+after\b"
    r"|\b(?:there|present|flagged)\s+before\s+(?:the\s+)?optimi[sz](?:ation|er|ing)\b"
    r"|\balready\s+(?:present|flagged|there|a weakness|an issue|a concern)\b"
    r"|\bthe base plan (?:also\s+)?(?:had|has)\b|\bboth plans (?:still\s+)?(?:have|show|share)\b"
    r"|(?:\bnot|n't)\s+(?:a\s+|an\s+)?new(?:ly flagged)?\b|\bnothing new\b"
    r"|\bweaknesses\s+(?:still\s+)?left\b",
    I,
)
# What may follow the words when they give a status: the clause ends, or says only what and
# where ("Income valley remains a weakness under the optimized plan."). "It remains low",
# "it remains the case", "persists for 4 years", "persists while the plan lives on savings"
# give none; "as", "while" and the like end a status only after a noun ("remains a weakness
# as the estate grows"; "it lingers, as the optimizer leaves those years open" gives none).
_WHILE = (
    r"(?:as(?!\s+(?:do|does|did|is|are|was|were|it|they|before|in|on|under|with)\b)|while|since|"
    r"because|when|though|although)\b"
)
_STATUS_END = re.compile(
    r"(?P<noun>(?<=weakness)|(?<=issue)|(?<=concern)|(?<=problem)|(?<=risk)|(?<=factor)|"
    r"\s+(?:as\s+)?(?:(?:a|an|the)\s+)?(?:(?:key|real|significant|notable|major|serious|clear|"
    r"big|lingering|persistent|ongoing|continuing|remaining|pre-existing)\s+)?"
    r"(?:weakness(?:es)?|issues?|concerns?|problems?|risks?|factors?|area of concern))?"
    r"(?:\s+(?:present|unresolved|in place|on the list|flagged|open|to watch|going forward|"
    r"worth (?:addressing|watching|noting)))?(?:,?\s+(?:of|for)\s+the\s+optimi[sz]ed\s+plan)?"
    r"(?:,?\s+(?:under|in|on|from|into|across|for|with|after|to)\s+(?:(?:the|both|your)\b"
    r"(?:\s+(?!(?:start|beginning|end|first|last|years?)\b)[\w']+){0,5}?\s+plans?\b|"
    r"optimi[sz](?:ation|ing)\b))?(?:,?\s+at\s+[\d.,$%]+\s*(?:years?|points?|%)?)?"
    r"(?:,?\s+(?:too|as well|again|as before|also))?(?:\s*\([^()]{0,40}\))?"
    r"\s*(?:[.;:!?)|\n]|$|,(?(noun)|(?!\s*" + _WHILE + r"))|[\-–—](?(noun)|(?![^\-–—.;\n]{0,40}"
    r"[\-–—]\s*" + _WHILE + r"))|(?(noun)(?<=\s)(?:as|while|since|because|when|and|but)\b|(?!)))",
    I,
)
# What may stand between a label (or a list of labels, or "it") and the words said of it:
# "Income valley: still present", "Income valley, too, remains", "Income valley is, like
# the others, still present", "| Income valley | 2 years | 6 years | Still present |",
# "It got worse, from 2 years to 6 years, and remains a weakness", "Income valley, which
# counts low-tax years, remains", "The Income valley weakness remains", "It's still there".
_SAID_OF = re.compile(
    r"(?:['’]s\b)?\s*[\"'“”’]?\s*(?:,[^,;.:|\n()]{1,60},\s*)?(?:\([^()]{0,40}\)\s*)?"
    r"(?:\|[^|\n]{0,30})*(?:(?:[:\-–—=/→]|->)\s*)?(?:\(\s*)?(?:status\s*[:\-–—]\s*)?(?:\(\s*)?"
    r"(?:,\s*)?"
    r"(?:(?:(?:is|are|was|were|has|have|had|been|be|also|still|now|then|again|once|too|both|"
    r"all|each|a|an|did|does|do|likewise|similarly|however|unfortunately|sadly|regrettably|"
    r"evidently|plainly|simply|clearly|indeed|therefore|thus|meanwhile|notably|certainly|"
    r"in particular|in other words|very much|as well|like the others|like the rest|"
    r"like the other \w+|as before|one of the weaknesses|one of those|among the weaknesses|"
    r"among those|that|which|but|weakness|issue|concern|got|went|grew|rose|increased|worsened|"
    r"widened|deepened|lengthened|climbed|jumped|worse|better|than before|rather than \w+|"
    r"no better|no smaller|shows no improvement|no improvement|and|from|to|at|"
    r"(?:under|in|on|with|after) the optimi[sz]ed plan|(?:not|never|wasn't|isn't|hasn't|"
    r"weren't|aren't|haven't|didn't|doesn't)\s+(?:been\s+)?"
    r"(?:fixed|resolved|solved|addressed|improved?|shrunk|shrank|shrink|reduced|closed|"
    r"cleared)|wasn't|isn't|didn't|hasn't|doesn't|years?|points?|percentage points?)\b|"
    r"[\d.,$%]+)\s*,?\s*)*",
    I,
)
# What may stand between the words and a list they head: "Still present under the
# optimized plan: X, Y, Income valley", "The weaknesses that remain include X and Y", "All
# four weaknesses remain under the optimized plan (X, Y, Z)", "The optimized plan still has
# X and Y", "Both plans share these weaknesses: X and Y".
_HEADS = re.compile(
    r"(?:\s+(?:(?:these|those|the|all|its|their|both|two|three|four|five|six)\s+){0,2}"
    r"weakness(?:es)?)?(?:,?\s+(?:under|in|on|for|from|after|across|to|into|with)\s+(?:the\s+|"
    r"both\s+(?:the\s+)?|your\s+|this\s+)?(?:base\s+and\s+(?:the\s+)?)?(?:optimi[sz]ed\s+|"
    r"base\s+)?(?:plans?|optimi[sz](?:ation|ing))){0,2}(?:\s*\([^()]{0,40}\))?"
    r"(?:,\s*in order of \w+)?\s*(?::|-|–|—|\(|\bare\b\s*:?|\bis\b\s*:?|\bwere\b\s*:?|"
    r"\binclude\b|\bincludes\b|\bincluding\b)\s*(?:(?:namely|specifically|that is|i\.e\.),?\s*)?"
    r"(?:the\s+)?"
    r"|(?:(?<=\bhas)|(?<=\bhave)|(?<=\bhad)|(?<=\bshow)|(?<=\bshows)|(?<=\bshare)|"
    r"(?<=\bfaces)|(?<=\bincludes)|(?<=\bcarries))\s+(?:the\s+)?",
    I,
)
# The words denied or contrasted ("not carried over", "rather than carried over"); "was not
# fixed and remains" is not denied.
_DENIED = re.compile(
    r"(?:\bnot|n't|\bnever|\bno longer|\brather than|\binstead of|\bunlike)\s+"
    r"(?:(?!(?:and|but|so|yet|then)\b)\w+\s+){0,2}$",
    I,
)
# Labels in one list: "X, Y and the Z", "X (64.8% to 64.2%), Y", "X at 64.2%, Y", "X, Y,
# plus Z", "X; Y; Z", "X, Y - and Z", "X, Y and even Z".
_LIST_JOIN = re.compile(
    r"(?:\s*\([^()]{0,60}\))?(?:\s+(?:at|of|now)\s+[\d.,$%]+\s*(?:years?|points?|"
    r"percentage points?|%)?)?\s*(?:,\s*(?:and\s+|or\s+)?(?:(?:also|plus|even|notably|finally|"
    r"lastly|as well as|along with|together with)\s+){0,2}|;\s*(?:and\s+)?|"
    r"\s+[-–—]\s+(?:and\s+)?|\s+(?:and|or|&)\s+(?:(?:also|even|notably|finally|lastly)\s+)"
    r"{0,2}|\s+(?:plus|as well as|along with|together with)\s+)(?:the\s+)?",
    I,
)
# A label set apart from what is said ("all but X", "unlike X", "neither X nor Y"), or
# beside a list without being in it ("in addition to X", "with X"): it is not one of the
# list's labels, and one set apart is given nothing.
_SET_APART = re.compile(
    r"\b(?:but|except(?:\s+for)?|save for|other than|apart from|aside from|besides|unlike|"
    r"rather than|instead of|as opposed to|compared (?:with|to)|than|like|beyond|neither|nor|"
    r"not|no|none of)\s+(?:(?:the|a|an|its)\s+)?$",
    I,
)
_BESIDE = re.compile(
    r"\b(?:with|has|have|had|having|in addition to|alongside|along with|together with|plus|"
    r"on top of|joined by|joins?|next to|as well as)\s+(?:(?:the|a|an|its|also)\s+)?$",
    I,
)
# "X remains, and so does Income valley", "X remain, as is Income valley", "X remain, and
# Income valley does too": the words before are said of it, when nothing more is. A
# sentence that is only "Income valley too", "So is Income valley" or "So does Income
# valley", after one that says the words of a list, says them of it too.
_SO_DOES = re.compile(r"\b(?:so|as)\s+(?:does|do|did|is|are|was|were)\s+(?:the\s+)?$", I)
_DOES_TOO = re.compile(r"\s+(?:does|do|did|is|was)\s+(?:too|as well|also)\b", I)
_GROUP_END = re.compile(r"(?:,?\s+(?:too|as well))?\s*(?:[.;:,!?)\n]|$)", I)
_ALSO_BEFORE = re.compile(
    r"\W*(?:and\s+)?(?:(?P<so>(?:so|as)\s+(?:is|does|are|do|did|was)\s+))?(?:the\s+)?$", I
)
_ALSO_AFTER = re.compile(
    r"(?P<too>,?\s+(?:too|as well|also)|\s+(?:is|does|did|was)\s+(?:too|as well|also))?\W*$", I
)
# A pronoun for one weakness, at a clause's start, after "and" or "so", or after an opener
# ("Again, it is still present", "Like the others, it remains", "Under the optimized plan,
# it remains a weakness").
_IT = re.compile(r"\b(?:it|this weakness|this one|that one|that weakness|the weakness|this)\b", I)
_OPENERS = (
    r"\W*(?:(?:and|but|so|again|also|even so|as before|still|however|likewise|similarly|"
    r"like the others|like the rest|like the other \w+|as with the others|too|yet|"
    r"unfortunately|sadly|regrettably|overall|as a result|note that|in short|in summary|"
    r"meanwhile|(?:even\s+)?(?:under|in|after|with|despite)\s+(?:the\s+)?(?:optimi[sz]ed plan|"
    r"optimi[sz]ation|optimi[sz]er))\b\W*)*$"
)
_IT_OPENS = re.compile(r"^" + _OPENERS, I)
_IT_BEFORE = re.compile(r"(?:^|[,;:]|\b(?:and|so)\b)" + _OPENERS, I)
# A heading over a list: only the words, and where ("Still present under the optimized
# plan:", "Remaining weaknesses", "Weaknesses that are still present", "Weaknesses on both
# plans"). One that counts ("three of which remain") or speaks of something else ("The
# remaining figures", "What's left") is not.
_HEADING = re.compile(
    r"\W*(?:the\s+)?(?:following\s+)?(?:(?:weaknesses?\s+)?(?:(?:that|which)\s+)?(?:are\s+|"
    r"is\s+)?(?:still present|still-present|still on the list|still flagged|still remaining|"
    r"still remain|carried over|carry over|carried forward|left over|inherited|persisting|"
    r"persistent|persist|ongoing|continuing|lingering|remaining|remain|shared by both plans|"
    r"common to both plans|(?:present\s+)?(?:in|on) both plans)(?:\s+weaknesses?)?|"
    r"weaknesses (?:still )?left)(?:,?\s+(?:under|in|on|from|for|after|across|to|into|with)\s+"
    r"(?:the\s+|both\s+(?:the\s+)?|your\s+|this\s+)?(?:base\s+and\s+(?:the\s+)?)?"
    r"(?:optimi[sz]ed\s+|base\s+)?(?:plans?|optimi[sz](?:ation|ing))){0,2}(?:\s*\(\d+\))?"
    r"(?:,\s*in order of \w+)?\W*",
    I,
)
# A line after a line that is only the label: "Status: still present", "It is still present".
_UNDER_LABEL = re.compile(
    r"\W*(?:status\s*[:\-–—]\s*)?(?:(?:it|this)(?:\s+(?:is|was)|['’]s)\s+)?", I
)
# What else a list line may say: its figures ("Income valley, 2 years to 6 years", "Shortfall
# risk, which improved slightly", "Income valley (2 → 6 years)").
_ITEM_WORDS = (
    r"[\s,:;()\-.%$\d→>+]*(?:(?:from|to|and|points?|percentage|years?|a|the|of|at|in|on|per|"
    r"start|savings|before|tax|low|low-tax|left|open|for|roth|conversions?|under|optimized|base|"
    r"plans?|better|worse|both|same|share|its|it|improved|fell|rose|down|up|got|went|grew|"
    r"increased|worsened|widened|deepened|unchanged|versus|vs|more|less|longer|shorter|higher|"
    r"lower|which|that|slightly|now|is|was|were|by|than|still|present)\b[\s,:;()\-.%$\d→>+]*)*"
)
_ITEM_REST = re.compile(_ITEM_WORDS, I)
_ITEM_MARK = re.compile(r"(?:\+|[a-z]\))\s+", I)
# A list line ends at a line break; "Income valley: 2 years to 6 years. It is new." is a
# paragraph, not a list line.
_LINE_END = re.compile(r"[.;,]?[ \t]*(?:\n|$)")
# A label ends a list item when only its figures follow before a list mark: "X, Y and
# Income valley", "X; Income valley, at 6 years, ...", "X - Income valley". "X; Income valley
# is the newcomer", "X - Income valley is not one of them" and "X remain: Income valley joins
# them" take it out of the list.
_ITEM_END = re.compile(
    r"(?:\s+(?:weakness|issue|concern|problem))?(?:\s*\([^()]{0,60}\))?"
    + _ITEM_WORDS
    + r"(?:,?\s*(?:too|as well|also))?"
    r"\s*(?:[,;.:)|!?\n\-–—]|$|\b(?:and|or|plus|as well as|along with|together with)\b|&)",
    I,
)
# Said in the same breath: the weakness called new in other words, or the base plan's figure
# called too small to be a weakness. "Still present: X, Y; Income valley is the newcomer",
# "It exists in the base plan as a figure, but not as a weakness". "A new high" is not.
_NEWNESS = re.compile(
    r"\bnew\b(?=\s*(?:[.,;:)!?|\n\-–—]|$|(?:weakness(?:es)?|ones?|under|in|on|with|after|to|"
    r"for|as|and|but|or|this|here|there|since|because|only|addition|entry|item|flag)\b))"
    r"|\bnewly\b|\bnewcomers?\b|\bfresh\b|\bunique to\b|\bodd one out\b"
    r"|\bthe (?:one |only |sole )?exception\b"
    r"|\b(?:an|the|only|sole|one|optimi[sz]er's|optimi[sz]ed plan's)\s+(?:(?:only|one|new)\s+)?"
    r"addition\b|\b(?:is|was|were|been|gets|got)\s+added\b|\badded (?:by|under|with|in)\b"
    r"|\boptimi[sz]er added\b"
    r"|\bintroduc(?:ed|es)\b|\bfor the first time\b"
    r"|\b(?:first|only)\s+(?:shows?\s+up|showed\s+up|appears?|appeared|comes?\s+up|arises?|"
    r"emerges?)\b"
    r"|\bonly\s+(?:(?:shows?\s+up|showed\s+up|appears?|appeared|exists?|existed|is|was|counts?|"
    r"counted|flagged|present|there|a weakness|as a weakness)\s+)?(?:on|under|in|after|with|for|"
    r"from)\s+(?:the\s+)?optimi[sz](?:ed plan|ation|er|ing)\b"
    r"|\bonly (?:the|your) optimi[sz]ed plan\b|\bonly the optimi[sz]er\b"
    r"|\boptimi[sz](?:er|ed plan)'s\s+(?:own|doing)\b|\b(?:optimi[sz]ed plan|optimi[sz]er) alone\b"
    r"|\bbelongs? to the optimi[sz]ed plan\b"
    r"|\bbase plan\s+(?:did not|didn't|does not|doesn't|never)\s+(?:have|had|show|flag|count|"
    r"include)\b|\bnever had\b"
    r"|\b(?:wasn't|was not|isn't|is not|weren't|were not)\s+(?:there|present|a weakness|on|in|"
    r"under|flagged|among|one of|inherited|part of|carried)\b"
    r"|\bnot\s+(?:one of|among|inherited|carried over|on the base|in the base|under the base|"
    r"as a weakness|a weakness)\b"
    r"|\b(?:did|does|do)(?: not|n't)\s*(?:[.,;:]|$|exist|count|appear|have|carry|show)"
    r"|\b(?:is|was)(?: not|n't)\s*(?:[.,;:]|$)|\babsent (?:from|on|in|under) the base\b"
    r"|\bas an? (?:figure|measure|count|number|metric)\b|\btoo (?:few|small|low|short)\b"
    r"|\bbelow what counts\b|\b(?:high|large|big) enough to count\b"
    r"|\b(?:becomes?|became|turns? into|turned into) a weakness\b"
    r"|\bcounts? (?:as a weakness )?only\b"
    r"|\bonly counts?\b|\bcomes? in (?:with|under)\b|\bcrops? up\b"
    r"|\barises? (?:under|with|in)\b|\b(?:has )?appeared (?:under|with|in) the optimi[sz]",
    I,
)

_DIRECTION_NEUTRAL = [
    re.compile(
        r"\bthe same\s+(?:\w+\s+){0,2}(?:market\s+)?(?:paths|markets?|scenarios|simulations|"
        r"assumptions)\b",
        I,
    ),
    re.compile(r"\bimprov\w*\s+(?:the|its|their)\s+(?:tax|plan)", I),
    # A negated direction word ("did not improve") is not judged.
    re.compile(r"\b(?:not|never|no)\s+(?:\w+\s+){0,2}?(?:improv\w*|better|worse\w*)\b", I),
]
DIRECTION: list[tuple[str, re.Pattern]] = [
    (
        "same",
        re.compile(
            r"\b(?:unchanged|the same|no change|did not change|didn't change|held steady|flat|"
            r"identical)\b",
            I,
        ),
    ),
    ("better", re.compile(r"\b(?:improv(?:e|es|ed|ing|ement)|better)\b", I)),
    ("worse", re.compile(r"\b(?:worse|worsen(?:s|ed|ing)?|deteriorat\w+)\b", I)),
]
# Words that say a value moved: a weakness the same on both plans is never given one.
_MOVE_WORDS = (
    r"\b(?:lower(?:s|ed|ing)?|reduc\w+|cuts?|shrink\w*|shrank|rais\w+|increas\w+|"
    r"improv\w+|worsen\w*|fell|falls?|drops?|dropped|rises?|rose|grows?|grew|better|"
    r"worse|smaller|larger|higher)\b"
)
MOVE = [("moved", re.compile(_MOVE_WORDS, I))]
_MOVE_NEUTRAL = [
    re.compile(
        r"\bsmaller benefit\b|\bhigher (?:tax|rate|bracket)\b|\blower (?:tax|rate|bracket)\b", I
    ),
    re.compile(r"\b(?:adds?|add) to\b[^.;]{0,30}\bshortfall risk\b", I),
]
# A clause that says what could happen, not what did.
_MODAL = re.compile(r"\b(?:would|could|might|may)\b", I)
# A same-valued weakness said to move by a pronoun: "It falls", "Its share is lower".
_PRONOUN_MOVE = re.compile(r"^\W*(?:it|its)\s+(?:[\w']+\s+){0,2}?" + _MOVE_WORDS, I)
_SHARE = re.compile(r"\b(?:this|the|its|that) share\b", I)
# A label's first word stands for the label when no other claim uses it ("the bridge"),
# unless it is too common to.
_ALIAS_STOP = {"social", "security", "income", "early", "shortfall", "retirement", "years"}
# Rise and fall verbs said of a figure: "fell to 28.8 points", "rose from 40.6%".
_FALL = (
    r"(?:fell|falls?|dropped|drops?|declin(?:es|ed)|decreas(?:es|ed)|lower(?:s|ed)|"
    r"shr(?:ank|inks?)|went down|goes down|came down|reduc(?:es|ed))"
)
_RISE = (
    r"(?:rose|rises?|climb(?:s|ed)|increas(?:es|ed)|gr(?:ew|ows?)|went up|goes up|"
    r"rais(?:es|ed)|jump(?:s|ed))"
)

_PLAN_WORDS = r"(base|optimi[sz]ed|original|current|existing|new|re-?solved)"
_PLAN_STRICT = r"(base|optimi[sz]ed|original|current|existing)"
_PLAN_ROLE = {
    "base": "base",
    "original": "base",
    "current": "base",
    "existing": "base",
    "before": "base",
    "optimized": "optimized",
    "optimised": "optimized",
    "new": "optimized",
    "resolved": "optimized",
    "re-solved": "optimized",
    "after": "optimized",
}
# A figure as the attribution patterns read it, with what may follow a dollar figure.
_FIG = (
    r"(\$?\d+(?:\.\d+)?(?:%| basis points| points| years)?)"
    r"(?:\s+(?:a|per|each) year|\s+annually|\s+in today's dollars)?"
)
_VERB_FIG = re.compile(
    rf"\b(?:({_FALL})|({_RISE}))\s+(?:(?:sharply|slightly|only|just|back|further|somewhat)\s+)?"
    rf"(from|to)\s+{_FIG}",
    I,
)

OPTION_TERMS: dict[str, re.Pattern] = {
    "annuity": re.compile(r"\bannuit(?:y|ies|i[sz]e[sd]?|i[sz]ing|i[sz]ation)\b", I),
    "earlier_claim": re.compile(
        r"\b(?:earlier|sooner)\b[^.;]{0,30}\bclaim\w*|\bclaim\w*\b[^.;]{0,30}\b(?:earlier|sooner)"
        r"\b|\bclaim\w*\s+(?:social security\s+|benefits\s+)?early\b|\b(?:tak|start|collect|draw|"
        r"begin|claim)\w*\s+(?:social security|benefits?)\s+(?:\w+\s+){0,2}?(?:earlier|sooner|"
        r"early)\b|\b(?:earlier|sooner)\s+(?:social security|benefits?)\b",
        I,
    ),
    "later_claim": re.compile(
        r"\b(?:delay\w*|later|postpon\w*|defer\w*)\b[^.;]{0,30}\bclaim\w*|\bclaim\w*\b[^.;]{0,30}"
        r"\b(?:later|delay\w*)\b|\b(?:delay\w*|postpon\w*|defer\w*|wait\w*)\s+(?:\w+\s+){0,2}?"
        r"(?:social security|benefits?)\b|\b(?:tak|start|collect|draw|begin)\w*\s+(?:social "
        r"security|benefits?)\s+(?:\w+\s+){0,2}?later\b|\b(?:later|delayed|deferred)\s+"
        r"(?:social security|benefits?)\b",
        I,
    ),
    "more_work": re.compile(
        r"\bmore years of work\b|\bwork(?:ing)?\s+(?:longer|more years|part[- ]time)\b|\bkeep"
        r"(?:ing)? working\b|\bpart[- ]time work\b|\bdelay(?:ing)? retirement\b|\breturn(?:ing)?"
        r" to work\b|\bretir\w+ later\b",
        I,
    ),
    # Advice no library offers today: spending less, drawing on the home.
    "spend_less": re.compile(
        r"\b(?:reduc(?:e|es|ing)|cutting|cut back|trim(?:s|ming)?|tighten\w*|lower(?:s|ing))\s+"
        r"(?:\w+\s+){0,2}?(?:spending|expenses)\b|\bspend(?:ing)?\s+less\b",
        I,
    ),
    "home_equity": re.compile(
        r"\breverse mortgages?\b|\bdownsiz\w+|\bsell\w*\s+(?:the|their|a|your)\s+(?:home|house)\b"
        r"|\bhome equity\b",
        I,
    ),
}
# "not recommended", "none of them is recommended": a few words, never across a clause.
_NOT_RECOMMENDED = re.compile(
    r"\b(?:not|never|nor|neither|none of (?:them|these|those|the options))\s+"
    r"(?:(?!but\b|however\b|yet\b)[\w']+\s+){0,3}?recommend\w*",
    I,
)
RECOMMEND = re.compile(
    r"\b(?:recommend\w*|should|ought to|advis(?:e|es|ed|able)|suggest\w*|urge\w*|"
    r"best (?:option|choice|move|step|way|path|approach|fit)|(?:clear|obvious|right|natural) "
    r"(?:choice|option|move|step)|is the way to|(?:you|the household|the client|clients|they|we)"
    r"\s+(?:\w+\s+)?(?:needs? to|must)|the optimizer (?:chose|picked|selected|added|included|"
    r"recommends|suggests))\b",
    I,
)
# An option said to be part of the plan: "the optimized plan adds an annuity".
_AS_PLAN = re.compile(
    r"\b(?:the optimi[sz](?:ed plan|er)|the plan now|the new plan)\b(?:(?!\b(?:not|never|no)\b|"
    r"n't)[^.;]){0,40}?\b(?:adds?|added|includes?|included|uses?|used|buys?|bought|moves?|moved|"
    r"claims?|claimed|delays?|delayed|chose|chooses|picks?|picked|selects?|selected|takes?|"
    r"took|starts?|started|switch(?:es|ed)?|purchas\w+)\b",
    I,
)
# An option named in a text must be said to be unmodeled.
NOT_MODELED = re.compile(
    r"\bnot (?:been |yet )?(?:model(?:l)?ed|measured|simulated|tested|analy[sz]ed)\b|"
    r"\bunmodel(?:l)?ed\b|\b(?:were|was|are|is|has been|have been)(?:n't| not) (?:model(?:l)?ed|"
    r"measured|simulated)\b|\b(?:none|neither)\b[^.;]{0,40}\b(?:model|measur|simulat)|"
    r"\b(?:does|did|do)(?: not|n't) (?:model|measure|simulate|include|reflect|cover|"
    r"account for)\b|\bnot (?:part of|included in|reflected in|counted in|captured in|in|"
    r"covered by) (?:the|these|this|our|its) (?:figures|optimi[sz]ed plan|results|analysis|"
    r"model|numbers|simulations?)|\boutside (?:the|these|this) (?:model|figures|analysis|results)",
    I,
)


# matching helpers ----------------------------------------------------------------------


class _Check:
    def __init__(self, name: str, passed: bool = True) -> None:
        self.name, self.passed, self.items = name, passed, []

    def fail(self, **item: Any) -> None:
        self.passed = False
        self.items.append(item)

    def done(self, detail: str = "") -> GuardCheck:
        return GuardCheck(
            name=self.name, passed=self.passed, detail=detail, items=tuple(self.items)
        )


def _find_label(t: str, label: str) -> list[tuple[int, int]]:
    pattern = re.compile(r"(?<!\w)" + re.escape(canon(label)) + r"(?!\w)", I)
    return [(m.start(), m.end()) for m in pattern.finditer(t)]


def _label_hits(t: str, labels, aliases: dict[str, str] | None = None) -> list[tuple]:
    """(start, end, label) of each label in ``t``, a longer label first where two
    overlap; ``aliases`` maps a word that stands for a label to it."""
    hits = [(a, b, label) for label in dict.fromkeys(labels) for a, b in _find_label(t, label)]
    for word, label in (aliases or {}).items():
        hits += [(m.start(), m.end(), label) for m in re.finditer(rf"(?<!\w){word}(?!\w)", t, I)]
    hits.sort(key=lambda h: (h[0], h[0] - h[1]))
    out, end = [], -1
    for a, b, label in hits:
        if a >= end:
            out.append((a, b, label))
            end = b
    return out


def _blank(t: str, spans) -> str:
    chars = list(t)
    for a, b in spans:
        chars[a:b] = " " * (b - a)
    return "".join(chars)


def _anchor_pattern(anchor: str) -> re.Pattern:
    """An anchor in canonical form, bounded so "8%" never matches inside "18%"."""
    a = canon(anchor)
    head = r"(?<![\w.$])" if a[:1].isdigit() else (r"(?<![\w])" if a[:1] == "$" else r"(?<!\w)")
    tail = r"(?![\d]|\.\d)" if a[-1:].isdigit() else (r"(?!\w)" if a[-1:].isalnum() else "")
    return re.compile(head + re.escape(a) + tail, I)


def _present(t: str, anchor: str) -> bool:
    return bool(_anchor_pattern(anchor).search(t))


def requirement_met(t: str, req: Requirement) -> bool:
    """One of ``req.any_of`` in canonical text ``t``; with ``near``, in a sentence that
    holds one of ``near`` or in the sentence after it (that sentence only with
    ``same_sentence``, unless the next starts with ``next_if``)."""
    pats = [re.compile(x, I) for x in req.any_of]
    if not req.near and not req.near_any_of:
        return any(p.search(t) for p in pats)
    near = [_anchor_pattern(x) for x in req.near] + [re.compile(x, I) for x in req.near_any_of]
    sents = sentences(t)
    for i, (a, b) in enumerate(sents):
        if not any(n.search(t[a:b]) for n in near):
            continue
        end = b
        if i + 1 < len(sents):
            na, nb = sents[i + 1]
            if not req.same_sentence or (
                req.next_if and re.match(r"\W*(?:" + req.next_if + ")", t[na:nb], I)
            ):
                end = nb
        if any(p.search(t[a:end]) for p in pats):
            return True
    return False


def _mask(t: str, patterns) -> str:
    for p in patterns:
        t = p.sub(lambda m: " " * len(m.group(0)), t)
    return t


def _phrases(t: str, families) -> list[tuple[int, int, str]]:
    """(start, end, family) of each phrase, masking each family's matches in list order."""
    found = []
    work = t
    for family, pattern in families:
        for m in pattern.finditer(work):
            found.append((m.start(), m.end(), family))
        work = pattern.sub(lambda m: " " * len(m.group(0)), work)
    return sorted(found)


def _option_start(t: str, a: int, b: int) -> int:
    """Where the first option term in clause ``t[a:b]`` starts, or ``b``: what is said of
    an option is not said of the plan."""
    starts = [m.start() for p in OPTION_TERMS.values() if (m := p.search(t, a, b))]
    return min(starts, default=b)


def _label_role(t: str, masked: str, a: int, b: int, start: int) -> tuple:
    """How the label at ``t[a:b]`` stands in its clause (from ``start``): "subject";
    "ref" (the object of has or with, or set apart by unlike or other than); "absent"
    ("has no X", "without X": resolved); or ("with", family, span) for "with X resolved"."""
    before = t[start:a]
    if _ABSENT_OBJECT.search(before):
        return ("absent",)
    if _WITH.search(before):
        adverbs = _ADVERBS.match(masked, b)
        pos = adverbs.end() if adverbs else b
        for family, pattern in STATUS:
            found = pattern.match(masked, pos)
            if found:
                return ("with", family, (found.start(), found.end()))
        return ("ref",)
    if _REFERENCE.search(before):
        return ("ref",)
    return ("subject",)


def _subjects(t: str, masked: str, hits, a: int, b: int) -> list[tuple]:
    """The labels in clause ``t[a:b]`` that are its subjects, with their roles."""
    return [(x, y, lab, _label_role(t, masked, x, y, a)) for x, y, lab in hits if a <= x < b]


def _status_assignments(
    t: str, labels: list[str], aliases: dict[str, str] | None = None
) -> dict[str, set[str]]:
    """For each label, the status families the text gives it.

    A label's own words are never status words. Within a clause, a status phrase goes to
    the labels it spans ("neither X nor Y was resolved"), else to the nearest label on
    its left, or on its right when none is on its left; a clause with one family gives it
    to every label in it. "Has no X" and "without X" make X resolved; "with X resolved"
    gives X the participle's status; a label after has, with, unlike or other than is a
    reference and given none. A clause with a status phrase and no label that starts with
    a pronoun ("It is still present") takes the first label of the last clause that had
    one. A header with one status and no label ("Two weaknesses were resolved:") gives it
    to each next line that starts with a label and has no status of its own. What a
    clause says after an option term is not said of the plan. ``aliases`` maps a word
    that stands for a label to it ("the bridge")."""
    hits = _label_hits(t, labels, aliases)
    masked = _blank(_mask(t, _NEUTRAL), [(a, b) for a, b, _ in hits])
    found: dict[str, set[str]] = {label: set() for label in labels}
    last_first_label = None
    header: set[str] | None = None
    for sa, sb in sentences(t):
        sentence_families: set[str] = set()
        sentence_subjects: list[tuple] = []
        for a, b in _clauses(t, sa, sb):
            cut = _option_start(t, a, b)
            spans = [(cut, b)]
            subjects = []
            for x, y, lab, role in _subjects(t, masked, hits, a, b):
                if x >= cut:
                    continue
                if role[0] == "absent":
                    found[lab].add("resolved")
                    sentence_families.add("resolved")
                elif role[0] == "with":
                    found[lab].add(role[1])
                    sentence_families.add(role[1])
                    spans.append(role[2])
                elif role[0] == "subject":
                    subjects.append((x, y, lab))
            phrases = _phrases(_blank(masked, spans)[a:b], STATUS)
            families = {f for _, _, f in phrases}
            sentence_families |= families
            sentence_subjects += subjects
            if not subjects:
                if phrases and last_first_label and _PRONOUN.match(t[a:b]):
                    found[last_first_label] |= families
                continue
            last_first_label = subjects[0][2]
            if len(families) == 1:
                for _, _, lab in subjects:
                    found[lab] |= families
                continue
            for x, y, family in phrases:
                inside = [lab for s, e, lab in subjects if a + x <= s and e <= a + y]
                left = [lab for (s, e, lab) in subjects if e <= a + x]
                right = [lab for (s, e, lab) in subjects if s >= a + y]
                targets = inside or left[-1:] or right[:1]
                for target in targets:
                    found[target].add(family)
        starts_with_label = bool(sentence_subjects) and not t[sa : sentence_subjects[0][0]].strip(
            " -*•(\"'"
        )
        if header and starts_with_label and not sentence_families:
            found[sentence_subjects[0][2]] |= header
            continue
        header = None
        if not sentence_subjects and t[sa:sb].rstrip().endswith(":"):
            header = sentence_families if len(sentence_families) == 1 else None
    return found


def _line_start(t: str, a: int, b: int) -> int:
    """Where a line's words start: after its leading space and any list mark ("+", "a)")."""
    start = a + len(t[a:b]) - len(t[a:b].lstrip())
    mark = _ITEM_MARK.match(t, start)
    return mark.end() if mark else start


def _said_to_remain(
    t: str, label: str, labels: list[str], aliases: dict[str, str] | None = None
) -> list[tuple[int, int]]:
    """Where ``label``, a weakness new under the optimized plan, is said to be still
    present, as the base plan's weaknesses are: spans of the text.

    The words (`_BOTH_PLANS`) count when they give a status (`_STATUS_END`: "remains a
    weakness", not "remains low" or "persists while the plan lives on savings") and are
    said of the label directly ("Income valley: still present", "Income valley got worse
    and is still present"), of a list it is in ("X, Y and Income valley remain", "Still
    present under the optimized plan: X, Y, Income valley"), of "it" in the sentences that
    follow one naming it alone ("It is still present"), by a heading that is only the words
    over list lines ("Still present", with or without a colon, over "- Income valley"), by
    the line after a line that is only the label ("Income valley" over "Status: still
    present"), by "so does" ("X remains, and so does Income valley"), or by a sentence that
    is only "Income valley too" or "So is Income valley" after one that says them of a list.

    A label is in a list only while what follows it is its figures and a list mark
    (`_ITEM_END`): "X, Y; Income valley is the newcomer" and "X remain: Income valley joins
    them" take it out. A list line says only the label and its figures and ends at a line
    break; the list ends at the first line that says more, and a line that is only the label
    with sentences after it calling it new is a subheading, not a list line. A label set
    apart ("all but X", "unlike X", "neither X nor Y") or beside a list ("in addition to X,
    Y and Z remain", "with X") is not in the list. Words denied ("not carried over"),
    heading a list of their own ("Income valley | Still present: X, Y"), words in a
    question, and words with anything else between them and the label ("X joins the three
    that remain") say nothing of it. Nor do they where the label's own part of the sentence
    calls it new in other words, from the label (or the clause with "it") on (`_NEWNESS`:
    "Income valley (new) is still flagged", "It exists in the base plan as a figure, but
    not as a weakness"); "new under the optimized plan, but it is still present" is not
    excused. Other weaknesses' statuses do not read these words."""
    hits = _label_hits(t, labels, aliases)
    masked = _blank(_mask(t, _SAID_NEUTRAL), [(a, b) for a, b, _ in hits])
    # The words are not read as newness: "not new", "nothing new".
    quiet = _blank(masked, [m.span() for m in _BOTH_PLANS.finditer(masked)])
    found: list[tuple[int, int]] = []
    spans = sentences(t)
    antecedent = None
    heading = False
    label_line = False
    listed_here = False
    for n, (sa, sb) in enumerate(spans):
        listed, listed_here = listed_here, False
        here = [(a, b, lab) for a, b, lab in hits if sa <= a < sb]
        phrases = [(m.start(), m.end()) for m in _BOTH_PLANS.finditer(masked, sa, sb)]
        phrases = [(ps, pe) for ps, pe in phrases if not _DENIED.search(t, sa, ps)]

        def ends_item(b: int, phrases: list = phrases) -> bool:
            return bool(_ITEM_END.match(t, b)) or any(
                ps >= b and _SAID_OF.fullmatch(t, b, ps) for ps, _ in phrases
            )

        groups: list[list[tuple]] = []
        closed: set[int] = set()
        for a, b, lab in here:
            prev = groups[-1] if groups and len(groups) - 1 not in closed else None
            headed = any(pe <= a and _HEADS.fullmatch(t, pe, a) for _, pe in phrases)
            if (
                prev
                and _LIST_JOIN.fullmatch(t, prev[-1][1], a)
                and not _phrases(masked[prev[-1][1] : a], STATUS)
                and ends_item(b)
            ):
                prev.append((a, b, lab))
            elif headed:
                groups.append([(a, b, lab)])
            elif _SET_APART.search(t, sa, a):
                closed.add(len(groups))
                groups.append([])
            elif _BESIDE.search(t, sa, a):
                closed.add(len(groups))
                groups.append([(a, b, lab)])
            else:
                groups.append([(a, b, lab)])
        groups = [g for g in groups if g]

        def said(group: list[tuple], span: tuple[int, int], window=None, here=here, sb=sb) -> None:
            """The words said of ``group``: a span found where the label is in it, unless
            its own part of the sentence (``window``) calls it new."""
            nonlocal listed_here
            listed_here = True
            for a, b, lab in group:
                if lab != label:
                    continue
                lo, hi = window or (
                    a,
                    next((h[0] for h in here if h[0] >= b and h[2] != label), sb),
                )
                if not _NEWNESS.search(quiet, lo, hi):
                    found.append(span)
                return

        start = _line_start(t, sa, sb)
        first = next((g for g in groups if g[0][0] == start), None)
        # A line that is only its label and figures, ending at a line break. The list ends
        # where a line after it gives another status or calls it new, unless that line heads
        # a list of its own ("New under the optimized plan:").
        item = bool(first and _ITEM_REST.fullmatch(t, first[-1][1], sb) and _LINE_END.match(t, sb))
        if item:
            own = {h[2] for h in first}
            for k in (1, 2):
                if n + k >= len(spans):
                    break
                xa, xb = spans[n + k]
                if {h[2] for h in hits if xa <= h[0] < xb} - own:
                    break
                after = {f for _, _, f in _phrases(masked[xa:xb], STATUS)}
                if not (after - {"remaining"} or _NEWNESS.search(quiet, xa, xb)):
                    continue
                below = spans[n + k + 1] if n + k + 1 < len(spans) else None
                lead = _line_start(t, *below) if below else None
                item = t[xb : xb + 1] == ":" or (
                    t[xb : xb + 1] == "\n" and any(h[0] == lead and h[2] in own for h in hits)
                )
                break
        if heading:
            if item:
                said(first, (sa, sb), (sa, sb))
                continue
            heading = False
        # The line after a line that is only the label: "Income valley" / "Still present".
        if label_line and not here and phrases:
            ps, pe = phrases[0]
            if (
                _UNDER_LABEL.fullmatch(t, sa, ps)
                and _STATUS_END.match(t, pe)
                and not _NEWNESS.search(quiet, sa, sb)
            ):
                found.append((ps, pe))
        label_line = bool(item and len(first) == 1 and first[0][2] == label)
        if t[sb : sb + 1] == "?":
            antecedent = None
            continue
        # "Income valley too." after a sentence that says the words of a list.
        if listed and len(here) == 1 and here[0][2] == label:
            a, b, _ = here[0]
            before = _ALSO_BEFORE.fullmatch(t, sa, a)
            after_ = _ALSO_AFTER.fullmatch(t, b, sb)
            if before and after_ and (before.group("so") or after_.group("too")):
                if not _NEWNESS.search(quiet, a, sb):
                    found.append((a, b))
        if not here and phrases:
            heading = bool(_HEADING.fullmatch(t, sa, sb)) and (
                t[sa:sb].rstrip().endswith(":") or t[sb : sb + 1] == "\n"
            )
        for group in groups:
            rest = masked[group[-1][1] : sb]
            if (
                (_SO_DOES.search(t, sa, group[0][0]) and _GROUP_END.match(t, group[-1][1]))
                or _DOES_TOO.match(t, group[-1][1])
            ) and any(pe <= group[0][0] for _, pe in phrases):
                if "new" not in {f for _, _, f in _phrases(rest, STATUS)}:
                    said(group, (group[0][0], group[-1][1]))
        for ps, pe in phrases:
            right = [g for g in groups if g[0][0] >= pe]
            if right and _HEADS.fullmatch(t, pe, right[0][0][0]):
                later = {f for _, _, f in _phrases(masked[right[0][0][0] : sb], STATUS)}
                if "new" not in later and ends_item(right[0][0][1]):
                    said(right[0], (ps, pe))
                continue
            if not _STATUS_END.match(t, pe):
                continue
            left = [g for g in groups if g[-1][1] <= ps]
            if left and _SAID_OF.fullmatch(t, left[-1][-1][1], ps):
                said(left[-1], (ps, pe))
        # "It": stands for the label in the sentences that follow one whose last labelled
        # clause names it alone, while each starts with "It" (or names it).
        opener = _IT.search(t, sa, sb)
        if not here and not (opener and _IT_OPENS.search(t[sa : opener.start()])):
            antecedent = None
        for ca, cb in _clauses(t, sa, sb):
            inside = [h for g in groups for h in g if ca <= h[0] < cb]
            if inside:
                antecedent = label if {h[2] for h in inside} == {label} else None
            if antecedent != label:
                continue
            for it in _IT.finditer(t, ca, cb):
                if not _IT_BEFORE.search(t[ca : it.start()]):
                    continue
                for ps, pe in phrases:
                    if it.end() <= ps and _SAID_OF.fullmatch(t, it.end(), ps):
                        if _STATUS_END.match(t, pe) and not _NEWNESS.search(quiet, ca, sb):
                            found.append((ps, pe))
    return found


def _move_assignments(t: str, labels: list[str], aliases: dict[str, str]) -> dict[str, set[str]]:
    """Move words to labels as status words go to them. A clause with no label takes the
    last label when it speaks of "the share", or starts "It" or "Its" with a move word
    close by ("It falls"). A label after has, with or unlike is a reference; a clause that
    says what could happen, or speaks of an option, is not judged."""
    hits = _label_hits(t, labels, aliases)
    masked = _blank(_mask(t, _MOVE_NEUTRAL), [(a, b) for a, b, _ in hits])
    found: dict[str, set[str]] = {label: set() for label in labels}
    last = None
    for a, b in segments(t):
        if _MODAL.search(t, a, b) or _option_start(t, a, b) < b:
            continue
        here = [
            (x, y, lab) for x, y, lab, r in _subjects(t, masked, hits, a, b) if r[0] == "subject"
        ]
        phrases = _phrases(masked[a:b], MOVE)
        if not here:
            if phrases and last and (_SHARE.search(t, a, b) or _PRONOUN_MOVE.match(masked[a:b])):
                found[last] |= {f for _, _, f in phrases}
            continue
        last = here[0][2]
        for x, y, family in phrases:
            left = [lab for (s, e, lab) in here if e <= a + x]
            right = [lab for (s, e, lab) in here if s >= a + y]
            target = left[-1] if left else (right[0] if right else None)
            if target:
                found[target].add(family)
    return found


def _groups(claim: Claim) -> list[tuple[str | None, dict[str, Any]]]:
    """A claim's figures by role, with their label: one group a metric on the better
    list (``labels``), else one for the claim."""
    if claim.labels:
        return [
            (
                label,
                dict(
                    zip(
                        claim.roles[2 * i : 2 * i + 2],
                        claim.figures[2 * i : 2 * i + 2],
                        strict=True,
                    )
                ),
            )
            for i, label in enumerate(claim.labels)
        ]
    return [(claim.label, dict(zip(claim.roles, claim.figures, strict=False)))]


def _claim_labels(sayable: list[Claim], packet: ExplanationPacket) -> list[str]:
    labels = [c.label for c in sayable if c.label] + [x for c in sayable for x in c.labels]
    return list(dict.fromkeys(labels + list(packet.absent_labels)))


# the checks ----------------------------------------------------------------------------


def _number_provenance(t: str, sayable: list[Claim]) -> GuardCheck:
    """Every number, with its unit, is in a sayable claim's statement or figures; a bare
    number matches any such value. A fraction or ratio in words ("a third of", "halved",
    "two in five") must be in a claim's own words."""
    allowed: set[tuple[float, str]] = set()
    for claim in sayable:
        found = mentions(canon(claim.statement))
        found += [m for f in claim.figures for m in mentions(canon(f.display))]
        allowed |= {(m.value, m.unit) for m in found}
    values = {value for value, _ in allowed}
    check = _Check("number_provenance")
    for m in mentions(t):
        if not ((m.value in values) if m.unit == "" else ((m.value, m.unit) in allowed)):
            check.fail(number=m.text, at=m.start)
    said = " ".join(canon(c.statement).lower() for c in sayable)
    for m in _RATIO_WORDS.finditer(t):
        if m.group(0).lower() not in said:
            check.fail(number=m.group(0), at=m.start())
    return check.done(", ".join(i["number"] for i in check.items))


def _must_say_present(t: str, must: list[Claim]) -> GuardCheck:
    check = _Check("must_say_present")
    for claim in must:
        missing = [a for a in claim.anchors if not _present(t, a)]
        unmet = [r.name for r in claim.requires if not requirement_met(t, r)]
        if missing or unmet:
            check.fail(
                claim=claim.claim_id,
                kind=claim.kind,
                anchors=missing,
                requires=unmet,
                strict_only=not missing and unmet == ["none_remain"],
            )
    return check.done(", ".join(i["claim"] for i in check.items))


def _forbidden_phrases(t: str, sayable: list[Claim]) -> GuardCheck:
    """Each claim's forbidden phrases: a funded need called short, no weakness left
    while one remains."""
    check = _Check("forbidden_phrases")
    for claim in sayable:
        for r in claim.forbids:
            if requirement_met(t, r):
                check.fail(claim=claim.claim_id, kind=claim.kind, forbidden=r.name)
    return check.done()


def _never_say_absent(lower: str, packet: ExplanationPacket) -> GuardCheck:
    check = _Check("never_say_absent")
    for claim in packet.tagged("never_say"):
        for anchor in claim.anchors:
            if anchor.lower() in lower:
                check.fail(term=anchor)
    return check.done(", ".join(i["term"] for i in check.items))


def _threshold_language(t: str) -> GuardCheck:
    check = _Check("threshold_language")
    for pattern in THRESHOLD_LANGUAGE:
        for m in pattern.finditer(t):
            check.fail(text=m.group(0), at=m.start())
    return check.done()


def _status_words(t: str, packet: ExplanationPacket) -> GuardCheck:
    """Each reported weakness keeps its own status word and is given no other; a new
    weakness is never said to be still present itself, in a list or under a heading
    (`_said_to_remain`); a weakness absent on both plans is given none."""
    check = _Check("status_words")
    reported = [c for c in packet.claims if c.kind == "weakness" and c.status and c.label]
    labels = [c.label for c in reported] + list(packet.absent_labels)
    aliases: dict[str, str] = {}
    for claim in reported:
        aliases.update(_aliases(claim, packet))
    given = _status_assignments(t, labels, aliases)
    for claim in reported:
        families = given.get(claim.label, set())
        wrong = sorted(families - _ALLOWED[claim.status])
        if claim.status == "new" and _said_to_remain(t, claim.label, labels, aliases):
            families = families | {"remaining"}
            wrong = sorted(set(wrong) | {"remaining"})
        if wrong or claim.status not in families:
            check.fail(
                claim=claim.claim_id,
                label=claim.label,
                expected=claim.status,
                found=sorted(families),
                reason="contradiction" if wrong else "missing",
                strict_only=not wrong,
            )
    for label in packet.absent_labels:
        if given.get(label):
            check.fail(
                label=label,
                expected="absent",
                found=sorted(given[label]),
                reason="absent",
                strict_only=False,
            )
    return check.done()


def _aliases(claim: Claim, packet: ExplanationPacket) -> dict[str, str]:
    """The label's first word, when it is long, not a common word, and no other claim
    says it outside a label: "the bridge" for "Bridge to Social Security"."""
    word = claim.label.split()[0].lower() if claim.label else ""
    if len(word) < 5 or not word.isalpha() or word in _ALIAS_STOP:
        return {}
    labels = [c.label for c in packet.claims if c.label] + list(packet.absent_labels)
    for other in packet.claims:
        if other is claim or other.label == claim.label or other.tag == "never_say":
            continue
        text = canon(other.statement)
        text = _blank(text, [(a, b) for a, b, _ in _label_hits(text, labels)])
        if re.search(rf"(?<!\w){word}(?!\w)", text, I):
            return {}
    return {word: claim.label}


def _direction_words(t: str, sayable: list[Claim], packet: ExplanationPacket) -> GuardCheck:
    """A same, better or worse word in a clause with figures goes to its nearest figure,
    and must be that figure's direction when all its claims share one. In a clause with
    no figure it goes to the clause's labels (or, from a pronoun, to the last label), and
    must be the direction of that label's claims. A rise or fall verb with "from" or
    "to" a figure must match how that figure's claim moved. A weakness the same on both
    plans is never said to move."""
    check = _Check("direction_words")
    owner: dict[tuple[float, str], set[tuple[str, str]]] = {}
    of_label: dict[str, set[tuple[str, str]]] = {}
    moved: dict[tuple[float, str], set[tuple[str, str, str]]] = {}
    for claim in sayable:
        for label, by_role in _groups(claim):
            base, opt = by_role.get("base"), by_role.get("optimized")
            if label and claim.direction:
                of_label.setdefault(label.lower(), set()).add((claim.claim_id, claim.direction))
            if base is not None and opt is not None and base.display != opt.display:
                way = "rise" if opt.value > base.value else "fall"
                for role, f in (("base", base), ("optimized", opt)):
                    key = _figure_key(f.display)
                    if key:
                        moved.setdefault(key, set()).add((claim.claim_id, role, way))
        if claim.direction is None:
            continue
        for f in claim.figures:
            key = _figure_key(f.display)
            if key:
                owner.setdefault(key, set()).add((claim.claim_id, claim.direction))
    labels = _claim_labels(sayable, packet)
    hits = _label_hits(t, labels)
    masked = _blank(_mask(t, _DIRECTION_NEUTRAL), [(a, b) for a, b, _ in hits])
    found = mentions(t)
    last = None
    for a, b in segments(t):
        inside = [m for m in found if a <= m.start < b]
        here = [(x, y, lab) for x, y, lab, r in _subjects(t, masked, hits, a, b) if r[0] != "ref"]
        phrases = _phrases(masked[a:b], DIRECTION)
        start_label = last
        if here:
            last = here[0][2]
        if not phrases:
            continue
        if inside:
            for x, y, family in phrases:
                px = a + x
                nearest = min(inside, key=lambda m: min(abs(m.start - (a + y)), abs(px - m.end)))
                owners = owner.get((nearest.value, nearest.unit)) or owner.get((nearest.value, ""))
                if not owners or len({d for _, d in owners}) != 1:
                    continue
                claim_id, direction = next(iter(owners))
                if family != direction:
                    check.fail(
                        claim=claim_id, word=t[px : a + y], expected=direction, figure=nearest.text
                    )
            continue
        given: list[tuple[str, str, str]] = []  # label, family, word
        families = {f for _, _, f in phrases}
        for x, y, family in phrases:
            word = t[a + x : a + y]
            if not here:
                if start_label and _DIRECTION_PRONOUN.match(t[a:b]):
                    given.append((start_label, family, word))
            elif len(families) == 1:
                given += [(lab, family, word) for _, _, lab in here]
            else:
                left = [lab for (s, e, lab) in here if e <= a + x]
                right = [lab for (s, e, lab) in here if s >= a + y]
                given += [(lab, family, word) for lab in left[-1:] or right[:1]]
        for label, family, word in given:
            owners = of_label.get(label.lower())
            if not owners or len({d for _, d in owners}) != 1:
                continue
            claim_id, direction = next(iter(owners))
            if family != direction:
                check.fail(claim=claim_id, word=word, expected=direction, label=label)
    for m in _VERB_FIG.finditer(t):
        key = _figure_key(m.group(4))
        role = "base" if m.group(3).lower() == "from" else "optimized"
        ways = {(c, w) for c, r, w in moved.get(key, set()) if r == role} if key else set()
        if len({w for _, w in ways}) != 1:
            continue
        claim_id, way = next(iter(ways))
        said = "fall" if m.group(1) else "rise"
        if said != way:
            check.fail(
                claim=claim_id, word=m.group(1) or m.group(2), expected=way, figure=m.group(4)
            )
    movers = [c for c in sayable if c.direction == "same" and c.label and c.kind == "weakness"]
    if movers:
        aliases: dict[str, str] = {}
        for claim in movers:
            aliases.update(_aliases(claim, packet))
        given_moves = _move_assignments(t, labels, aliases)
        for claim in movers:
            if given_moves.get(claim.label):
                check.fail(
                    claim=claim.claim_id,
                    word=",".join(sorted(given_moves[claim.label])),
                    expected="same",
                )
    return check.done()


def _table_bindings(t: str) -> list[tuple[re.Match, str]]:
    """Figures in a Markdown table, each with the plan its column's header names."""
    out = []
    lines, offset = [], 0
    for line in t.split("\n"):
        lines.append((offset, line))
        offset += len(line) + 1
    i = 0
    while i < len(lines):
        if not lines[i][1].lstrip().startswith("|"):
            i += 1
            continue
        block = []
        while i < len(lines) and lines[i][1].lstrip().startswith("|"):
            block.append(lines[i])
            i += 1
        roles = {}
        for col, cell in enumerate(block[0][1].split("|")):
            word = re.search(
                r"\b(base|optimi[sz]ed|original|current|existing|before|after)\b", cell, I
            )
            if word:
                roles[col] = _PLAN_ROLE[word.group(1).lower()]
        for start, line in block[1:]:
            if not re.search(r"\d", line):
                continue
            pos = start
            for col, cell in enumerate(line.split("|")):
                if col in roles:
                    for m in _MENTION.finditer(t, pos, pos + len(cell)):
                        out.append((m, roles[col]))
                pos += len(cell) + 1
    return out


def _plan_attribution(t: str, sayable: list[Claim], packet: ExplanationPacket) -> GuardCheck:
    """A figure tied to a plan, or to a role (the change, the stated need, the level both
    plans are judged at), by the wording belongs to it. A pair is judged against the
    claim holding both, one per plan; a single figure against the role it has in every
    claim. Figures equal on both plans are skipped. A figure in a clause that names a
    label belongs to a claim with one of the clause's labels, when it is tied to a plan
    or only labelled claims hold it."""
    check = _Check("plan_attribution")
    role_of: dict[tuple[float, str], set[str]] = {}
    order: dict[frozenset, set[tuple]] = {}
    owners: dict[tuple[float, str], set[str | None]] = {}
    for claim in sayable:
        if not claim.roles:
            continue
        for label, by_role in _groups(claim):
            base, opt = by_role.get("base"), by_role.get("optimized")
            same = base is not None and opt is not None and base.display == opt.display
            if base is not None and opt is not None and not same:
                kb, ko = _figure_key(base.display), _figure_key(opt.display)
                if kb and ko and kb != ko:
                    order.setdefault(frozenset((kb, ko)), set()).add((kb, ko))
            for role, f in by_role.items():
                key = _figure_key(f.display)
                if not key:
                    continue
                owners.setdefault(key, set()).add(label.lower() if label else None)
                if not same:
                    role_of.setdefault(key, set()).add(role)
    judged_exists = any("judged" in c.roles for c in sayable)

    # Each binding keeps where its figure is, so a figure tied right in one place and
    # wrong in another is still judged in both.
    singles: list[tuple[str, str, str, int]] = []  # figure, role, how, where
    pairs: list[tuple[str, str, str, str, int, int]] = []  # and the role of the first
    bound_at: dict[int, str] = {}  # where a figure is tied to a plan or a role by words

    def single(m: re.Match, g: int, role: str, how: str) -> None:
        singles.append((m.group(g), role, how, m.start(g)))
        bound_at[m.start(g)] = role

    def pair(m: re.Match, g1: int, g2: int, role: str, how: str) -> None:
        pairs.append((m.group(g1), m.group(g2), role, how, m.start(g1), m.start(g2)))
        other = "base" if role == "optimized" else "optimized"
        bound_at.update({m.start(g1): role, m.start(g2): other})

    fig, plan, strict = _FIG, _PLAN_WORDS, _PLAN_STRICT
    from_to = rf"\bfrom {fig}(?:\s+(?:under|for|in|on) the {plan} plan)?\s+to {fig}"
    for m in re.finditer(from_to, t, I):
        pair(m, 1, 3, "base", "from/to")
    for m in re.finditer(rf"\bto {fig},?\s*\(?(?:up |down )?from {fig}", t, I):
        pair(m, 1, 2, "optimized", "to/from")
    for m in re.finditer(rf"{fig}\s+(?:for|under|in|on|with|of) the {plan} plan\b", t, I):
        single(m, 1, _PLAN_ROLE[m.group(2).lower()], "after")
    # Within a line: a bullet's figure is not tied to the plan that ends the line before.
    before = (
        rf"\bthe {plan} plan(?:'s)?[:,]?((?:[^\S\n]+(?!from\b|to\b)[A-Za-z',]+){{0,6}}):?"
        rf"[^\S\n]+{fig}"
    )
    for m in re.finditer(before, t, I):
        if re.search(r"\b(?:from|to|against|versus|vs|compared)\b", m.group(2), I):
            continue
        # A joining word starts another clause ("the base plan, though severity is 5.5%").
        if re.search(r"\b(?:but|while|whereas|although|though|however)\b", m.group(2), I):
            continue
        ahead = t[max(0, m.start() - 20) : m.start()]
        if re.search(r"\bthan\s+(?:under\s+|for\s+|in\s+|with\s+|on\s+)?$", ahead, I):
            continue
        # A count of years ("in 11 of 11 years") is a part of the figure before it.
        if re.match(r"\s+of\s+[\d,]+\s+(?:years?|paths?)\b", t[m.end(3) :], I):
            continue
        single(m, 3, _PLAN_ROLE[m.group(1).lower()], "before")
    # "Base plan: 40.6%", "Optimized - 41.8%", "41.8% (optimized)".
    for m in re.finditer(rf"\b{strict}(?:\s+plan)?(?:'s)?\s*[:-]\s*{fig}", t, I):
        single(m, 2, _PLAN_ROLE[m.group(1).lower()], "label")
    for m in re.finditer(rf"{fig}\s*\(\s*(?:the\s+)?{strict}(?:\s+plan)?\s*\)", t, I):
        single(m, 1, _PLAN_ROLE[m.group(2).lower()], "parentheses")
    for m in re.finditer(rf"\bnow {fig}|{fig} now\b", t, I):
        single(m, 1 if m.group(1) else 2, "optimized", "now")
    for m in re.finditer(rf"\b(?:up|down) from {fig}|{fig} before\b", t, I):
        single(m, 1 if m.group(1) else 2, "base", "before-word")
    for m, role in _table_bindings(t):
        singles.append((m.group(0), role, "table", m.start()))
        bound_at[m.start()] = role
    # The change, the stated need and the level both plans are judged at.
    change = (
        rf"{fig}\s+(?:better|worse)\b(?!\s+than)|\bby {fig}|{fig}\s+(?:of\s+)?(?:improvement|"
        r"worsening|increase|decrease|drop|rise|gain|reduction)\b"
    )
    for m in re.finditer(change, t, I):
        g = next(i for i in (1, 2, 3) if m.group(i))
        single(m, g, "change", "change")
    for m in re.finditer(rf"\bstated need (?:of |is |was |at |would be )?{fig}", t, I):
        single(m, 1, "stated", "stated")
    judged = rf"\bjudged (?:at|on) {fig}|{fig},?\s+the most (?:it|the plan) can\b"
    for m in re.finditer(judged, t, I):
        single(m, 1 if m.group(1) else 2, "judged", "judged")
    # "40.6% vs 41.8% (base vs optimized plan)": the order the parentheses give.
    ordered = (
        rf"{fig},?\s+(?:against|versus|vs|compared (?:with|to)|and|/)\s+{fig}\s*\(\s*(?:for\s+)?"
        rf"(?:the\s+)?{strict}(?:\s+plan)?\s*(?:against|versus|vs|and|to|/|,)\s*(?:the\s+)?"
        rf"{strict}(?:\s+plans?)?\s*\)"
    )
    for m in re.finditer(ordered, t, I):
        pair(m, 1, 2, _PLAN_ROLE[m.group(3).lower()], "ordered")
    # "X, against Y": the claims put the optimized plan's figure first. Used only when
    # neither figure, at this place in the text, is tied to a plan by other words.
    against = rf"{fig},?\s+(?:against|versus|vs\.?|compared (?:with|to))\s+{fig}"
    for m in re.finditer(against, t, I):
        if m.start(1) in bound_at or m.start(2) in bound_at:
            continue
        pairs.append((m.group(1), m.group(2), "optimized", "pair", m.start(1), m.start(2)))

    paired: set[int] = set()
    for first, second, role, how, at1, at2 in pairs:
        k1, k2 = _figure_key(first), _figure_key(second)
        known = order.get(frozenset((k1, k2))) if k1 and k2 and k1 != k2 else None
        if not known or len(known) != 1:
            other = "base" if role == "optimized" else "optimized"
            singles += [(first, role, how, at1), (second, other, how, at2)]
            continue
        paired |= {at1, at2}
        kb, _ = next(iter(known))
        got = "base" if k1 == kb else "optimized"
        if got != role:
            check.fail(figure=first, bound_to=role, belongs_to=got, by=[how], pair=second)
    # One place tied to two roles by different wording is left unjudged.
    places: dict[int, tuple[str, set[tuple[str, str]]]] = {}
    for figure, role, how, at in singles:
        if at not in paired or role not in ("base", "optimized"):
            places.setdefault(at, (figure, set()))[1].add((role, how))
    wrong: dict[tuple[str, str], set[str]] = {}
    for figure, roles in places.values():
        key = _figure_key(figure)
        expected = role_of.get(key) if key else None
        bound = {r for r, _ in roles}
        if not expected or len(expected) != 1 or len(bound) != 1:
            continue
        (want,), (got,) = expected, bound
        if got == want or want == "count":
            continue
        if {got, want} == {"judged", "stated"} and not judged_exists:
            continue
        if want == "judged" and got in ("base", "optimized"):
            continue
        if want == "stated" and got in ("base", "optimized") and not judged_exists:
            continue
        wrong.setdefault((figure, got), set()).update(h for _, h in roles)
    for (figure, got), hows in wrong.items():
        key = _figure_key(figure)
        (want,) = role_of[key]
        check.fail(figure=figure, bound_to=got, belongs_to=want, by=sorted(hows))

    # Each figure after a label in its clause belongs to that label's claims. A label
    # after the figure ("38.5% of savings, which raises shortfall risk") is not its owner.
    labels = _claim_labels(sayable, packet)
    hits = _label_hits(t, labels)
    masked = _blank(t, [(a, b) for a, b, _ in hits])
    found = mentions(t)
    for a, b in segments(t):
        named = [
            (y, lab.lower()) for _, y, lab, r in _subjects(t, masked, hits, a, b) if r[0] != "ref"
        ]
        if not named:
            continue
        for m in (m for m in found if a <= m.start < b):
            here = {lab for y, lab in named if y <= m.start}
            if not here:
                continue
            key = (m.value, m.unit)
            held = owners.get(key) if m.unit else None
            if held is None and not m.unit:
                held = set().union(*(v for k, v in owners.items() if k[0] == m.value)) or None
            if not held or "count" in role_of.get(key, set()) or held & here:
                continue
            tied = bound_at.get(m.start) in ("base", "optimized")
            if tied or None not in held:
                check.fail(
                    figure=m.text,
                    bound_to=sorted(here),
                    belongs_to=sorted(x for x in held if x) or ["(no label)"],
                    by=["label"],
                )
    return check.done()


def _options(t: str, packet: ExplanationPacket) -> GuardCheck:
    """Only the options the packet offers, never recommended or said to be part of the
    plan, and said to be unmodeled. An option is offered when an options claim lists its
    ID or names it."""
    check = _Check("options")
    offered = {o for c in packet.claims if c.kind == "options" for o in c.options}
    for c in packet.claims:
        if c.kind == "options":
            statement = canon(c.statement)
            offered |= {name for name, p in OPTION_TERMS.items() if p.search(statement)}
    named = False
    for a, b in sentences(t):
        sentence = t[a:b]
        terms = [name for name, p in OPTION_TERMS.items() if p.search(sentence)]
        named = named or bool(terms)
        for name in terms:
            if name not in offered:
                check.fail(option=name, reason="not offered", at=a)
        pushed = RECOMMEND.search(_mask(sentence, [_NOT_RECOMMENDED]))
        if terms and pushed:
            check.fail(option=",".join(terms), reason="recommended", word=pushed.group(0), at=a)
        in_plan = _AS_PLAN.search(sentence)
        if terms and in_plan:
            check.fail(
                option=",".join(terms), reason="said to be in the plan", word=in_plan.group(0), at=a
            )
    if named and not NOT_MODELED.search(t):
        check.fail(reason="not said to be unmodeled")
    return check.done()


def _result_first(t: str, lower: str, packet: ExplanationPacket) -> GuardCheck:
    headline = next((c for c in packet.claims if c.headline and c.anchors), None)
    first = None
    if headline:
        hits = [m.start() for a in headline.anchors for m in _anchor_pattern(a).finditer(t)]
        first = min(hits) if hits else -1
    acknowledged = [lower.find(a) for a in ACKNOWLEDGEMENTS if a in lower]
    ok = first is None or (first >= 0 and all(first < p for p in acknowledged))
    return GuardCheck(name="result_first", passed=ok)


def _merged(name: str, parts: list[GuardCheck], extra: list[dict] | None = None) -> GuardCheck:
    """One check from its reading of each section and of the text outside them."""
    items = tuple(i for c in parts for i in c.items) + tuple(extra or ())
    detail = ", ".join(c.detail for c in parts if c.detail)
    return GuardCheck(
        name=name, passed=not items and all(c.passed for c in parts), detail=detail, items=items
    )


def _phase_checks(
    t: str, lower: str, packet: ExplanationPacket, sayable: list[Claim], must: list[Claim]
) -> tuple[GuardCheck, ...]:
    """Placeholder-3 on a packet with phase claims: the changed checks read by section,
    then the six new ones (`guard_phases`)."""
    from . import guard_phases as P

    phases = P.phase_claims(sayable)
    secs = P.find_sections(t, packet, sayable)
    regions = P._regions(t, secs, sayable)

    provenance = _number_provenance(P.mask_phase_labels(t, phases), sayable)
    ranges = [
        {"number": text, "at": at, "reason": "not a span"} for text, at in P.year_ranges(t, sayable)
    ]
    provenance = _merged("number_provenance", [provenance], ranges)

    must_check = _Check("must_say_present")
    for claim in must:
        if claim.kind == "phase":
            missing, unmet, absent = P.must_say_in_sections(t, claim, secs)
        else:
            missing = [a for a in claim.anchors if not _present(t, a)]
            unmet = [r.name for r in claim.requires if not requirement_met(t, r)]
            absent = False
        if missing or unmet or absent:
            item = dict(claim=claim.claim_id, kind=claim.kind, anchors=missing, requires=unmet)
            if absent:
                item["section"] = "missing"
            item["strict_only"] = not missing and not absent and unmet == ["none_remain"]
            must_check.fail(**item)
    bridged = P.mask_bridge(t, secs)
    # Inside a section, a figure its phase claim holds is judged by its line's direction
    # (`line_directions`), not by a plan-level claim that holds the same value.
    direction = _merged(
        "direction_words",
        [
            _direction_words(P.mask_bridge(P.mask_own_figures(text, scope[0]), secs), scope, packet)
            if scope[0].kind == "phase"
            else _direction_words(P.mask_bridge(text, secs), scope, packet)
            for text, scope in regions
        ],
        P.line_directions(t, secs, sayable, packet),
    )
    attribution = _merged(
        "plan_attribution", [_plan_attribution(text, scope, packet) for text, scope in regions]
    )
    banned = [w for w in BANNED_WORDS + P.RISK_WORDS if w in lower]
    banned += [f"bare {w}" for w in P.bare_risk(t, sayable, packet)]
    return (
        provenance,
        must_check.done(", ".join(i["claim"] for i in must_check.items)),
        _forbidden_phrases(t, sayable),
        _never_say_absent(lower, packet),
        _threshold_language(P.mask_bracket_law(t)),
        _status_words(bridged, packet),
        direction,
        attribution,
        _options(t, packet),
        _result_first(t, lower, packet),
        GuardCheck(
            name="vocabulary",
            passed=not banned,
            detail=", ".join(banned),
            items=tuple({"word": w} for w in banned),
        ),
        P.phase_scope(t, secs, sayable),
        P.cause_words(t, secs, sayable),
        P.valence_words(t, secs, sayable, packet),
        P.tag_scope(t, secs, sayable, packet),
        P.measure_binding(t, secs, sayable, packet),
        P.label_words(t, secs, sayable),
    )


def output_guard(
    text: str, packet: ExplanationPacket, caller_text: tuple[str, ...] = ()
) -> GuardDecision:
    """The strict decision on ``text``, with the lenient one beside it. A packet with
    phase claims is read by section (`guard_phases`); one without is judged as
    placeholder-2 judged it."""
    rewrites: dict[str, int] = {}
    t = canon(text or "", rewrites)
    lower = t.lower()
    sayable = [c for c in packet.claims if c.tag != "never_say"]
    must = list(packet.tagged("must_say"))
    relayed = [
        x for x in caller_text if len(x.strip()) >= _MIN_RELAY_LENGTH and x.strip().lower() in lower
    ]
    relay = GuardCheck(name="no_caller_relay", passed=not relayed)
    if any(c.kind == "phase" and c.span for c in sayable):
        found = _phase_checks(t, lower, packet, sayable, must)
        checks = (
            GuardCheck(name="not_empty", passed=bool(t.strip())),
            *found[:11],
            relay,
            *found[11:],
        )
    else:
        banned = [w for w in BANNED_WORDS if w in lower]
        checks = (
            GuardCheck(name="not_empty", passed=bool(t.strip())),
            _number_provenance(t, sayable),
            _must_say_present(t, must),
            _forbidden_phrases(t, sayable),
            _never_say_absent(lower, packet),
            _threshold_language(t),
            _status_words(t, packet),
            _direction_words(t, sayable, packet),
            _plan_attribution(t, sayable, packet),
            _options(t, packet),
            _result_first(t, lower, packet),
            GuardCheck(
                name="vocabulary",
                passed=not banned,
                detail=", ".join(banned),
                items=tuple({"word": w} for w in banned),
            ),
            relay,
        )
    return GuardDecision(
        passed=all(c.passed for c in checks),
        policy_version=GUARD_POLICY_VERSION,
        checks=checks,
        lenient_passed=not any(_blocks_lenient(c) for c in checks),
        rewrites=rewrites,
        text_chars=len(text or ""),
    )
