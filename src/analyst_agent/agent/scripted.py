"""A deterministic policy that words the claims as code wrote them.

It stands in for the model in tests and in the demo, so a run works with no key.
"""

from ..contracts import ExplanationPacket, Render
from ..explain.render import plain_render
from .policy import Wording


class ScriptedPolicy:
    model_id = "scripted-policy"

    def word_claims(self, packet: ExplanationPacket, render: Render) -> Wording:
        return Wording(text=plain_render(packet), model=self.model_id)
