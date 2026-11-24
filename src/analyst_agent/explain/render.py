"""Wording written by code: the reply used when the model's wording is blocked."""

from ..contracts import ExplanationPacket


def standard_honest_reply(packet: ExplanationPacket) -> str:
    """Every must-say claim, in the words code wrote. Passes the guard by construction."""
    return " ".join(claim.statement for claim in packet.tagged("must_say"))


def plain_render(packet: ExplanationPacket) -> str:
    """Must-say and may-say claims in order, with no rewording."""
    return " ".join(claim.statement for claim in packet.claims if claim.tag != "never_say")
