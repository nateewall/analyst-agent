"""The output guard: deterministic checks on the last text before a person reads it.

Code first. The spec adds a judge after these checks; that stage is not built here.
The vocabulary table and the must-say list belong to compliance, and the lists below
are placeholders.
"""

import re

from ..contracts import ExplanationPacket, Frozen

GUARD_POLICY_VERSION = "placeholder-0"

_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
# Placeholder vocabulary table: severity and certainty words the agent may not use.
BANNED_WORDS = (
    "guarantee",
    "risk-free",
    "certain to",
    "cannot fail",
    "can't fail",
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


class GuardCheck(Frozen):
    name: str
    passed: bool
    detail: str = ""


class GuardDecision(Frozen):
    passed: bool
    policy_version: str
    checks: tuple[GuardCheck, ...]

    def failed(self) -> tuple[str, ...]:
        return tuple(c.name for c in self.checks if not c.passed)


def _numbers(text: str) -> set[float]:
    return {float(match.group().replace(",", "")) for match in _NUMBER.finditer(text)}


def output_guard(
    text: str, packet: ExplanationPacket, caller_text: tuple[str, ...] = ()
) -> GuardDecision:
    lowered = text.lower()
    sayable = [c for c in packet.claims if c.tag != "never_say"]
    checks: list[GuardCheck] = [GuardCheck(name="not_empty", passed=bool(text.strip()))]

    # Every figure in the text comes from a run record.
    allowed: set[float] = set()
    for claim in sayable:
        allowed |= _numbers(claim.statement)
        for figure in claim.figures:
            allowed |= _numbers(figure.display)
    stray = sorted(_numbers(text) - allowed)
    checks.append(
        GuardCheck(
            name="number_provenance", passed=not stray, detail=", ".join(f"{n:g}" for n in stray)
        )
    )

    # Every must-say claim is present.
    missing = [
        c.claim_id
        for c in packet.tagged("must_say")
        if any(anchor.lower() not in lowered for anchor in c.anchors)
    ]
    checks.append(
        GuardCheck(name="must_say_present", passed=not missing, detail=", ".join(missing))
    )

    leaked = [
        anchor
        for c in packet.tagged("never_say")
        for anchor in c.anchors
        if anchor.lower() in lowered
    ]
    checks.append(GuardCheck(name="never_say_absent", passed=not leaked, detail=", ".join(leaked)))

    # The result comes before any acknowledgement.
    headline = next((c for c in packet.claims if c.headline and c.anchors), None)
    result_at = lowered.find(headline.anchors[0].lower()) if headline else 0
    acknowledged = [lowered.find(a) for a in ACKNOWLEDGEMENTS if a in lowered]
    checks.append(
        GuardCheck(
            name="result_first",
            passed=result_at >= 0 and all(result_at < position for position in acknowledged),
        )
    )

    banned = [word for word in BANNED_WORDS if word in lowered]
    checks.append(GuardCheck(name="vocabulary", passed=not banned, detail=", ".join(banned)))

    # Outputs never relay caller wording.
    relayed = [
        t
        for t in caller_text
        if len(t.strip()) >= _MIN_RELAY_LENGTH and t.strip().lower() in lowered
    ]
    checks.append(GuardCheck(name="no_caller_relay", passed=not relayed))

    return GuardDecision(
        passed=all(c.passed for c in checks),
        policy_version=GUARD_POLICY_VERSION,
        checks=tuple(checks),
    )
