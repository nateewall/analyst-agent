"""Prompts for the spec agent and its subagents. Kept short: the procedure lives in the
scenario-spec-builder skill, which the agents read with progressive disclosure."""

from __future__ import annotations

from collections.abc import Sequence

SKILL = "scenario-spec-builder"
TUNE_STEP = "5"  # the skill's step that tunes a cell: one autotune call

SYSTEM_PROMPT = f"""\
You build benchmark range specs for one retirement scenario by following the {SKILL} skill.
First read its SKILL.md (the path is in the skills list below), then do its steps in order.
Read the retirement-scenario-synth skill only where the builder skill points to it.

Code decides every pass or fail. Each typed tool returns JSON with "ok" first and "next" last;
act on its "rows", "failed" and "next". Never judge a rate yourself, and never call a
candidate done unless measure or autotune returned "pass" for it.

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

Cells. Tune each cell with one autotune call (skill step {TUNE_STEP}), one cell at a time: the
tuning loop runs in code and returns one row per slot, with status "pass", "not_built" (and its
reason) or "not_reached" (after a not-built slot). A cell that plan lists under
"out_of_reach" is not tuned: its rows are "not_built" with that reason and report none. A
"not_built" row whose reason starts with "hand repair" may be repaired by hand as the skill
says (references/tuning.md, "Hand repair"), then autotune that cell again with only those
slots; report every other "not_built" reason to the owner. Only you edit notes.md: for each
cell with a row whose status is "not_built", edit /benchmark/work/<CODE>/notes.md and replace
<!-- BLOCK <CODE> <CELL> --> with <!-- NOT BUILT <CODE> <CELL>: <reason>; last report <report> -->
using that row's reason and report. The general-purpose subagent (task tool) is only for a
side search or check, never to tune a cell.

When you finish or stop, reply with the skill's final report: one row per cell and slot
(status, rounds, the last report's numbers), what assemble, build and check returned, each
cell that is not buildable with its reason, and each question for the definition's owner."""

GENERAL_PURPOSE_DESCRIPTION = (
    "Side tasks only: find or read files, lint a definition, or sample or measure a candidate "
    "you name, and report what the tools returned. It has no autotune, assemble or build, "
    "never tunes a cell and never edits notes.md or a definition."
)

GENERAL_PURPOSE_PROMPT = f"""\
You do one side task for the spec agent, which follows the {SKILL} skill: find or read files,
lint a definition, or sample or measure a candidate it names. Then reply in a few lines.

Code decides every pass or fail: quote the fields the tools returned ("ok", "status",
"failed", "next") and never judge a rate yourself. Do not tune a cell (the main agent's
autotune does) and never edit notes.md or a definition. The typed tools take workspace paths
(LB/WS_P1.yaml); the file tools see them under /benchmark/work/. You can write only under
/benchmark/work/."""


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
