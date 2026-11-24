"""A deterministic policy: takes the first option on each menu, words claims verbatim.

It stands in for the model in tests and in the demo, so the whole loop runs with no
API key. It follows the same skill files and goes through the same tool gate.
"""

import json
from collections.abc import Iterator
from typing import Any

from ..contracts import ExplanationPacket, Render
from ..explain.render import plain_render
from ..skills import SkillContract
from ..tools import ToolSpec
from .policy import ToolCall

_MENU_TOOLS = ("rank_levers", "get_rules", "get_sensitivities", "get_scope")


def _key(edit: dict[str, Any]) -> str:
    return json.dumps(edit, sort_keys=True)


class _ScriptedSession:
    def __init__(self, skill: SkillContract, brief: dict[str, Any]) -> None:
        self.skill = skill
        self.brief = brief
        self.menu: dict[str, Any] | None = None
        self.menu_tool = next((t for t in _MENU_TOOLS if t in skill.tools), None)
        self.tried = {_key(edit) for edit in brief.get("tried", [])}
        self.count = 0

    def _call(self, name: str, args: dict[str, Any]) -> list[ToolCall]:
        self.count += 1
        return [ToolCall(id=f"scripted-{self.count}", name=name, args=args)]

    def next_calls(self) -> list[ToolCall]:
        if "edit_model" not in self.skill.tools:
            return []
        if self.menu_tool and self.menu is None:
            return self._call(self.menu_tool, self._menu_args())
        for edit in self._options():
            if _key(edit) not in self.tried:
                self.tried.add(_key(edit))
                return self._call(
                    "edit_model",
                    {
                        "base_version_id": self.brief["version_id"],
                        "edit": edit,
                        "source": self.skill.edit_source,
                        "reason_code": self.skill.edit_reason,
                    },
                )
        return []

    def observe(self, call: ToolCall, result: dict[str, Any]) -> None:
        if call.name == self.menu_tool:
            self.menu = result

    def _menu_args(self) -> dict[str, Any]:
        if self.menu_tool == "get_sensitivities":
            return {"strategy_id": self.brief["strategy_id"]}
        if self.menu_tool == "get_scope":
            return {"workspace_id": self.brief["workspace_id"]}
        return {"version_id": self.brief["version_id"]}

    def _options(self) -> Iterator[dict[str, Any]]:
        menu = self.menu or {}
        if menu.get("rejected"):
            return
        if self.menu_tool == "rank_levers":
            options = menu["options"]
            # The smallest change that reaches the target, then the rest by rank.
            for option in sorted(options, key=lambda o: (not o["reaches_target"], o["rank"])):
                yield {"kind": "set_lever", "lever": option["lever"], "value": option["value"]}
        elif self.menu_tool == "get_rules":
            for rule in menu["rules"]:
                yield {"kind": "apply_rule", "rule_id": rule["rule_id"]}
        elif self.menu_tool == "get_sensitivities":
            for decision in menu["decisions"]:
                yield {"kind": "pin_constraint", "preset_id": decision["preset_id"]}
        elif self.menu_tool == "get_scope":
            wanted = self.brief.get("scenario_id")
            for preset in menu["preset_menu"]:
                if preset["kind"] == "scenario" and wanted in (None, preset["preset_id"]):
                    yield {"kind": "apply_scenario", "scenario_id": preset["preset_id"]}


class ScriptedPolicy:
    model_id = "scripted-policy"

    def start(
        self, skill: SkillContract, tools: list[ToolSpec], brief: dict[str, Any]
    ) -> _ScriptedSession:
        return _ScriptedSession(skill, brief)

    def word_claims(self, packet: ExplanationPacket, render: Render) -> str:
        return plain_render(packet)
