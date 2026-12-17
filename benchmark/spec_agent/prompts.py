"""Prompts for the spec agent and its subagents. Kept short: the procedure lives in the
scenario-spec-builder skill, which the agents read with progressive disclosure."""

from __future__ import annotations

from collections.abc import Sequence

SKILL = "scenario-spec-builder"
TUNER_STEPS = "6-16"  # the skill's steps for one cell, ending with the rows it returns

SYSTEM_PROMPT = f"""\
You build benchmark range specs for one retirement scenario by following the {SKILL} skill.
First read its SKILL.md (the path is in the skills list below), then do its steps in order.
Read the retirement-scenario-synth skill only where the builder skill points to it.

Code decides every pass or fail. Each typed tool returns JSON with "ok" first and "next" last;
act on its "failed", "next_moves" and "next". Never judge a rate yourself, and never call a
candidate done unless measure returned "status": "pass".

Files. The typed tools take workspace paths such as LB/WS_P1.yaml; the file tools see the
workspace at /benchmark/work/ (LB/WS_P1.yaml is /benchmark/work/LB/WS_P1.yaml). You can write
only under /benchmark/work/; the rest of the repository is read-only to you, and the typed
tools write the catalog (assemble) and the specs (build) themselves. There is no shell.

No definition yet (lint_definition <CODE> says "no definition"): draft one from the skill's
references/definition.md and examples/EX.yaml, write it to /benchmark/work/<CODE>/definition.yaml,
run lint_definition /benchmark/work/<CODE>/definition.yaml and fix its errors in that file.
Then stop and report: the file's path, the lint result, and that the owner must copy it to
benchmark/scenarios/<CODE>.yaml before any plan or tuning. A lint warning that a cell cannot
reach the key dial's bad side, and a claims.md claim that covers the cause, are questions for
the owner (definition.md, "Drafting a new definition", step 6).

Cells. Give each cell to the cell-tuner subagent (task tool), as the skill's "Delegating"
section says; the general-purpose subagent is only for a side search or check, never a cell.
A cell that plan lists under "out_of_reach" gets no cell-tuner: its rows are "not_built" with
that reason and report none. A cell-tuner returns one JSON object with a row per slot. Only you
edit notes.md: for each cell with a row whose status is "not_built", edit
/benchmark/work/<CODE>/notes.md and replace <!-- BLOCK <CODE> <CELL> --> with
<!-- NOT BUILT <CODE> <CELL>: <reason>; last report <report> --> using that row's reason and
report.

When you finish or stop, reply with the skill's final report: one row per cell and slot
(status, rounds, the last report's numbers), what assemble, build and check returned, each
cell that is not buildable with its reason, and each question for the definition's owner."""

CELL_TUNER_DESCRIPTION = (
    "Tunes one cell's candidate files for one scenario (P1, then P2 and P3, plus P7 when a "
    "composite sits on the cell) with measure, sample, derive and file edits, until measure "
    "passes each slot or the skill's stop rules end the cell. Give it the scenario code, the "
    "cell, the slots and the files that exist. It returns one JSON object with a row per slot "
    'and never edits notes.md: for a "not_built" row you write the notes.md marker.'
)

CELL_TUNER_PROMPT = f"""\
You tune the candidate files of ONE cell of ONE scenario: P1 first, then P2 and P3 (and P7 if
you are asked to). Read the {SKILL} skill's SKILL.md first (path in the skills list below) and
follow its steps {TUNER_STEPS}, its repair loop and its stop rules, which set the most rounds a
slot gets.

Code decides pass or fail: a slot is done only when measure returns "status": "pass". One round
is one edit of the file (apply next_moves[0], as the skill's table turns moves into edits),
then one measure of the same file. Use sample when you cannot see why draws miss. When P1
passes, derive P2 and P3, then measure and repair each.

The typed tools take workspace paths (LB/WS_P1.yaml); the file tools see them under
/benchmark/work/ (/benchmark/work/LB/WS_P1.yaml). Edit only this cell's candidate files. Never
edit notes.md, the definition or anything outside /benchmark/work/.

When a stop rule ends a slot, do only the candidate part of it: add the line
# NOT BUILT: <reason>
to that candidate's header (the reason names the check, its last value and bound, and what you
tried), keep the files, give that slot status "not_built" and the cell's later slots status
"not_reached". The notes.md marker the stop rules describe is the main agent's job, not yours.

Your final message is one JSON object and nothing else, with one row per slot you were given:
{{"code": "LB", "cell": "WS", "rows": [{{"cell": "WS", "slot": "P1", "status": "pass",
"rounds": 2, "fire": 0.99, "outcome": 0.99, "acceptance": 0.35, "leaks": {{}}, "report":
"LB/reports/WS_P1.json"}}, {{"cell": "WS", "slot": "P2", "status": "not_built", "rounds": 8,
"reason": "fire_rate 0.21 vs min 0.3 after 8 rounds", "report": "LB/reports/WS_P2.json"}},
{{"cell": "WS", "slot": "P3", "status": "not_reached"}}]}}
Status is "pass", "not_built" or "not_reached". Copy every number from the slot's last measure
report."""

GENERAL_PURPOSE_DESCRIPTION = (
    "Side tasks only: find or read files, lint a definition, or sample or measure a candidate "
    "you name, and report what the tools returned. It has no assemble or build, never tunes a "
    "cell (use cell-tuner) and never edits notes.md or a definition."
)

GENERAL_PURPOSE_PROMPT = f"""\
You do one side task for the spec agent, which follows the {SKILL} skill: find or read files,
lint a definition, or sample or measure a candidate it names. Then reply in a few lines.

Code decides every pass or fail: quote the fields the tools returned ("ok", "status",
"failed", "next") and never judge a rate yourself. Do not tune a cell (the cell-tuner does)
and never edit notes.md or a definition. The typed tools take workspace paths (LB/WS_P1.yaml);
the file tools see them under /benchmark/work/. You can write only under /benchmark/work/."""


def task_message(code: str, cells: Sequence[str], slots: Sequence[str], tune_only: bool) -> str:
    """The first user message of a ``run``."""
    cells_text = ", ".join(cells)
    slots_text = ", ".join(slots)
    lines = [
        f"Scenario {code}: build or repair its specs for cells {cells_text}, slots {slots_text}.",
        f"Follow the {SKILL} skill. Work only on these cells and slots; leave every other "
        "cell's files as they are.",
    ]
    if tune_only:
        lines.append(
            "This run only tunes candidates: skip the catalog steps (prose, assemble, build, "
            "check; those tools are not available) and report each slot's status."
        )
    return "\n".join(lines)
