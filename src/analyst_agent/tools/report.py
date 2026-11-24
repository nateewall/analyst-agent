"""build_report: turns run records into the locked list of typed claims."""

from pydantic import Field

from ..contracts import ExplanationPacket, Frozen
from ..explain.claims import ClaimsError, build_packet
from .base import ToolContext, ToolRejected


class BuildReportIn(Frozen):
    # The first version is the one being reported. The rest are compared with it.
    version_ids: tuple[str, ...] = Field(min_length=1, max_length=4)


def build_report(ctx: ToolContext, args: BuildReportIn) -> ExplanationPacket:
    try:
        packet = build_packet(ctx.workspace, ctx.request_id, args.version_ids)
    except ClaimsError as error:
        raise ToolRejected(error.code, error.detail) from None
    ctx.workspace.save_packet(packet)
    return packet
