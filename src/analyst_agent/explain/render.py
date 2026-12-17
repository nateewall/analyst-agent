"""Wording written by code: the reply used when the model's wording is blocked."""

from ..contracts import ExplanationPacket


def standard_honest_reply(packet: ExplanationPacket) -> str:
    """Every must-say claim, in the words code wrote. Passes the guard by construction."""
    return " ".join(claim.statement for claim in packet.tagged("must_say"))


def plain_render(packet: ExplanationPacket) -> str:
    """Must-say and may-say claims in order, with no rewording."""
    return " ".join(claim.statement for claim in packet.claims if claim.tag != "never_say")


def code_written_prose(packet: ExplanationPacket) -> str:
    """Packet 2's code-written prose: every must-say claim in order, in code's words,
    one paragraph each."""
    return "\n\n".join(claim.statement for claim in packet.tagged("must_say"))


def code_written_reply(packet: ExplanationPacket, table: str | None) -> str:
    """The reply sent when the model's wording of packet 2 is blocked, declines or
    fails: the code-written prose, then the phase table code prints (none without
    phases)."""
    prose = code_written_prose(packet)
    return prose if table is None else prose + "\n\n" + table
