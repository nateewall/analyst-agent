"""The weakness library: the harness-side contract the real weakness rules plug in behind.

The weakness signatures and rules are supplied separately. A factory named in
``ANALYST_AGENT_WEAKNESSES`` wraps them behind `WeaknessRule` and returns a
`WeaknessLibrary`. The harness runs the same library on the base plan and on the
optimized plan, and code compares the two.

What every rule must do (checked by ``tests/contract/test_weakness_contract.py``,
which runs against whatever ``ANALYST_AGENT_WEAKNESSES`` selects):

1. Have a stable ``weakness_id`` and a ``label`` the explanation can use verbatim.
2. ``evaluate`` a `PlanSubject` and return a `WeaknessMeasure` with that ID and label,
   or None when the weakness does not apply to the plan at all.
3. Measure the weakness the same way on the base and the optimized plan, in the same
   unit and direction, so the two values can be compared.
4. Be deterministic, and read only the subject: the plan, the optimizer's strategy
   (None for the base plan) and the simulation of that plan. The simulation's figures
   are on the run's market set. Since contract 0.2.0 (engine contract 0.4.0) it may
   also carry the plan's years on its mean path (`SimulateResult.yearly`, see
   `contracts.TaxYear`): they do not depend on the market set, and they are empty when
   the simulator does not compute them. Since contract 0.4.0 (engine contract 0.5.0)
   it may also carry what each path did (`SimulateResult.paths`) and the estate on the
   mean path (`SimulateResult.estate`); both are None when the simulator does not
   report them.
5. Keep its threshold to itself. ``present`` is its verdict; the threshold is a
   protected assumption and never appears in a measure.
6. Optionally give the measure words with no figure (``text``, a `WeaknessText`, since
   contract 0.3.0): what the value means, why it cannot differ between plans, and
   options an advisor may explore. `WeaknessLibrary.evaluate` refuses a text with a
   digit, a number or fraction in words, or a protected term, so no line value reaches
   a claim through it; the output guard reads the rest of the wording. Words the guard
   would block in their claim are left out of the explanation (`explain.claims`).
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from ..contracts import (
    Frozen,
    OptimizeResult,
    PlanDocument,
    SimulateResult,
    Subject,
    WeaknessMeasure,
    WeaknessText,
)
from ..placeholders import PROTECTED_TERMS

WEAKNESS_CONTRACT_VERSION = "0.4.0"
_DIGIT = re.compile(r"\d")
# A number or a fraction in words. "One" alone is a word ("one more dollar"); before a
# unit or a fraction it is a number.
_NUMBER_WORDS = re.compile(
    r"\b(?:zero|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|"
    r"fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|"
    r"eighty|ninety|hundred|thousand|million|dozen|half|halves|percent|per cent)\b"
    r"|\b(?:a|one)[\s-]+(?:third|quarter|fifth|sixth|seventh|eighth|ninth|tenth)s?\b"
    r"|\bone\s+(?:in|out of|percent|per cent|points?|years?)\b",
    re.IGNORECASE,
)
_PLACEHOLDER = re.compile(r"\{[^{}]*\}|[{}]")


class PlanSubject(Frozen):
    """Everything a rule may read about one plan."""

    subject: Subject
    plan: PlanDocument
    # The optimizer's strategy; None for the base plan as it stands.
    solution: OptimizeResult | None
    simulation: SimulateResult


class WeaknessRule(Protocol):
    weakness_id: str
    label: str

    def evaluate(self, subject: PlanSubject) -> WeaknessMeasure | None: ...


class WeaknessLibraryError(RuntimeError):
    """A rule broke the contract. This is a bug in the library, not a plan finding."""


@dataclass(frozen=True)
class WeaknessLibrary:
    version: str
    rules: Sequence[WeaknessRule]
    contract_version: str = WEAKNESS_CONTRACT_VERSION

    def __post_init__(self) -> None:
        ids = [rule.weakness_id for rule in self.rules]
        if len(ids) != len(set(ids)):
            raise WeaknessLibraryError(f"duplicate weakness IDs in library {self.version}")

    def evaluate(self, subject: PlanSubject) -> tuple[WeaknessMeasure, ...]:
        measures = []
        for rule in self.rules:
            measure = rule.evaluate(subject)
            if measure is None:
                continue
            if (measure.weakness_id, measure.label) != (rule.weakness_id, rule.label):
                raise WeaknessLibraryError(
                    f"rule {rule.weakness_id!r} returned a measure for {measure.weakness_id!r}"
                )
            if measure.text is not None:
                check_text(measure.text, rule.weakness_id)
            measures.append(measure)
        return tuple(measures)


def check_text(text: WeaknessText, weakness_id: str) -> WeaknessText:
    """``text`` as it is, or `WeaknessLibraryError` when any part of it (the meaning,
    ``same``, ``turned``, each required phrase, each option and each reason an option
    was left out) holds a digit, a number or fraction in words, or a protected term; a
    placeholder is anywhere but ``{value}`` (once) in the meaning and ``{status}`` in
    ``turned``; a required group is empty, holds a blank phrase, or has no phrase the
    meaning or ``same`` says (the code-written reply could never keep it); or an option
    ID repeats."""
    parts = [text.meaning, text.same or "", text.turned or ""]
    parts += [phrase for group in text.requires for phrase in group]
    parts += [o.text for o in text.options] + [d.reason for d in text.dropped_options]
    for part in parts:
        if _DIGIT.search(part):
            raise WeaknessLibraryError(f"rule {weakness_id!r} put a digit in its text: {part!r}")
        number = _NUMBER_WORDS.search(part)
        if number:
            raise WeaknessLibraryError(
                f"rule {weakness_id!r} put a number in words in its text: {number.group(0)!r}"
            )
        lower = part.lower()
        for term in PROTECTED_TERMS:
            if term in lower:
                raise WeaknessLibraryError(
                    f"rule {weakness_id!r} put a protected term in its text: {term!r}"
                )
    allowed = [(text.meaning, "{value}"), (text.turned or "", "{status}")]
    for part in parts:
        own = next((p for whole, p in allowed if whole and part is whole), None)
        stray = [x for x in _PLACEHOLDER.findall(part) if x != own]
        if stray:
            raise WeaknessLibraryError(f"rule {weakness_id!r} put {stray[0]!r} in {part!r}")
    if text.meaning.count("{value}") > 1:
        raise WeaknessLibraryError(f"rule {weakness_id!r} gives {{value}} more than once")
    said = (text.meaning + " " + (text.same or "")).lower()
    for group in text.requires:
        if not group or any(not phrase.strip() for phrase in group):
            raise WeaknessLibraryError(f"rule {weakness_id!r} requires an empty phrase")
        if not any(phrase.lower() in said for phrase in group):
            raise WeaknessLibraryError(
                f"rule {weakness_id!r} requires {group[0]!r}, which its own words never say"
            )
    ids = [o.option_id for o in text.options] + [d.option_id for d in text.dropped_options]
    if len(ids) != len(set(ids)):
        raise WeaknessLibraryError(f"rule {weakness_id!r} repeats an option ID")
    return text
