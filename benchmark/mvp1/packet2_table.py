"""Packet 2, its code-written reply and the phase table on every MVP1 record, as the
harness serves them (cashflow phases, build step 5; served from build step 6).

Each record runs as the harness runs it: the Owl engines on market set ``loop-v0``, the
interim weakness library and the scripted policy (no model call), into an in-memory log.
The harness builds packet 2 with the Owl replay's rule words, guards the prose with
``placeholder-3`` and appends the phase table. The table keeps the packet and the table
the harness served, builds packet 1 from what the harness handed packet 2's builder (to
measure what packet 2 adds), and runs the guard on the code-written texts directly. For
each answered record it keeps:

- the claims by kind and tag, and the phases said must-say and may-say;
- the prose load: how many numbers the prose must hold, every number in a must-say
  claim's anchors (a figure's display, a span's two years) and in the texts its
  required phrases must sit beside (higher tax's figure), packet 1's beside packet 2's,
  which is split into the plan-level claims and the phases with the roll-up; and how
  many phrases the must-say claims require;
- the sizes: the claims payload a model would be sent (`_claims_payload`, of packet 1
  and of packet 2), the code-written prose, the phase table, the code-written reply
  (the prose, then the table) and the plain prose (every sayable claim in code's words);
- the guard's strict and lenient decisions on the code-written prose and on the plain
  prose, with the checks that failed. The table is not judged: the harness appends it
  after the guard has passed the prose;
- the canary: each seeded error of `guard_seeds` that fits the plan, with the checks
  that blocked it and whether one of the checks meant to catch it is among them;
- a leak scan of the plain prose, the table and the reply: no protected term, nothing
  the guard's ``threshold_language`` check reads as a rule's line, and no single year's
  figure printed in a tagged phase (a one-year span's figures, the amount short in a
  phase where a plan is short in one year, the year a pre-tax account runs empty where
  it leaves one year on either side); apart from it, the tagged phases where a reader
  could work out one year's taxable income from the bracket line and the average,
  which tag_table's bound check covers;
- packet 1's sizes and fields (claims by kind and tag, the need, the options, what
  reads worse, each weakness's status and direction) against those the committed
  `packet_table.json` holds (packet 1's last record, from before the switch), on the
  records it holds, kept on each row as it runs.

Writes ``packet2_table.json`` and ``packet2_table.md`` next to this file and exits
non-zero when a leak is found, packet 1 differs from the committed table, a check
blocks the code-written prose or the plain prose, or a seed fits a plan and none of its
checks blocks it.

    OMP_NUM_THREADS=1 uv run --group owl python -m benchmark.mvp1.packet2_table --draws 14
    uv run python -m benchmark.mvp1.packet2_table --markdown-only   # rewrite the .md only

No model tokens; about twenty minutes on three workers.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import guard_seeds, records
from .convert import ConvertRefused, record_to_plan
from .packet_table import _decision, _mmm_cell, _versions_line
from .phase_table import _deps, _engines
from .replay_table import MARKET_SET, engine_versions

HERE = Path(__file__).resolve().parent
# The two texts the guard judges.
TEXTS = ("prose", "plain")
SIZES = ("payload_1", "payload_2", "prose", "table", "reply", "plain")
# The claims the phases add; the rest are the plan-level claims.
ADDED = ("phase", "rollup")
LOADS = ("today", "plan", "added", "all")
LEAKS = ("protected", "rule_line", "single_year")
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
# The checks whose failed items are kept: what they name is a claim, a figure's display
# or a word, never a protected term.
ITEMS_KEPT = ("plan_attribution", "direction_words", "must_say_present", "number_provenance")
# The design's counts (docs/agent-spec/cashflow-phases.md, "The packet, version 2"):
# numbers the prose must hold today, and those the phases and the roll-up add, as
# median / 90th percentile / most; and the phase claims that are must-say.
DESIGN = {
    "today": (14, 24, 33),
    "added": (26, 31, 35),
    "phase_must_say": {"outline": 986, "dollar_floor": 998},
}


def numbers_held(packet) -> dict[str, int]:
    """By claim kind, how many numbers the must-say claims make the prose hold: every
    number in each distinct anchor, so a span "2026 to 2032" holds two, and in each text
    a required phrase must sit beside (``near``) that is not one of the anchors."""
    out: Counter = Counter()
    for claim in packet.claims:
        if claim.tag != "must_say":
            continue
        held = dict.fromkeys(claim.anchors)
        for requirement in claim.requires:
            held.update(dict.fromkeys(requirement.near))
        for text in held:
            out[claim.kind] += len(NUMBER.findall(text))
    return dict(sorted(out.items()))


def years_worked_out(comparison) -> int:
    """The tagged phases where a reader could work out one year's taxable income: a
    plan's bracket line says no taxable income in all but one year, beside the phase's
    average. Not printed, so no leak; the owner accepted taxable income in tagged
    phases, and tag_table's bound check covers it."""
    tagged = {t.phase_id for t in comparison.tags}
    found = 0
    for phase, change in zip(comparison.phases, comparison.changes, strict=True):
        if phase.phase_id not in tagged or not change.bracket.printed:
            continue
        income = change.line("taxable_income")
        found += any(
            tuple(reading.rates) == (0.0,)
            and reading.years == reading.of_years - 1
            and income.printed
            for reading in (change.bracket.base, change.bracket.optimized)
        )
    return found


def _sections(table: str) -> list[str]:
    """The phase table cut at each phase's header row, in phase order."""
    out: list[str] = []
    for line in table.splitlines():
        if line.startswith("| **"):
            out.append("")
        if out:
            out[-1] += line + "\n"
    return out


def single_year_figures(comparison, packet, table: str | None) -> tuple[int, int]:
    """In the tagged phases: how many single-year figures are shown, and on how many
    phases there was one to show. A one-year span of a swap told in spans is shown as a
    line of the phase claim or a row of the table; the amount short over a single year
    as a figure of the claim or in the table's years-short row; the year a plan's pre-tax
    account runs empty, where it leaves one year on either side, in the claim's
    statement."""
    from analyst_agent.explain import lines as L

    tagged = {t.phase_id for t in comparison.tags}
    claims = {c.phase_id: c for c in packet.claims if c.kind == "phase"}
    sections = _sections(table or "")
    shown = checked = 0
    for k, (phase, change) in enumerate(zip(comparison.phases, comparison.changes, strict=True)):
        if phase.phase_id not in tagged:
            continue
        claim, section = claims[phase.phase_id], sections[k]
        held = False
        for swap in change.swaps:
            if not any(span.years == 1 for span in swap.spans):
                continue
            held = True
            noun = L.TABLE_NOUNS[swap.line_id]
            shown += sum(line.line_id.startswith(f"{swap.line_id}@") for line in claim.lines)
            first, *rest = swap.spans
            shown += f"| {noun} through {first.last_year} |" in section
            shown += sum(f"| {noun} from {span.first_year} |" in section for span in rest)
        short = next((line for line in change.lines if line.line_id == "short_years"), None)
        if short is not None:
            row = next((r for r in section.splitlines() if r.startswith("| Years short |")), "")
            cells = row.split("|")[2:4]
            for value, suffix, cell in zip(
                (short.optimized, short.base), ("", "_base"), cells or ("", ""), strict=True
            ):
                if value is None or int(value) != 1:
                    continue
                held = True
                name = f"{phase.phase_id}.short_amount{suffix}"
                shown += any(f.name == name for f in claim.figures)
                shown += "($" in cell
        for link in comparison.links:
            if link.link_id != "account_empty" or link.phase_id != phase.phase_id:
                continue
            year = int(link.terms["year"])
            if 1 not in (phase.last_year - year + 1, year - phase.first_year):
                continue
            held = True
            shown += f"From {year} the {link.about} plan" in claim.statement
        checked += held
    return shown, checked


def _failed_items(decision) -> dict[str, list[str]]:
    out = {}
    for check in decision.checks:
        if check.passed:
            continue
        kept = [] if check.name not in ITEMS_KEPT else check.items[:3]
        out[check.name] = [json.dumps(dict(item), sort_keys=True) for item in kept]
    return out


def _one(rid: str) -> dict:
    import analyst_agent.harness.run as harness
    from analyst_agent import Analyst
    from analyst_agent.agent.llm import _claims_payload
    from analyst_agent.explain.claims import build_packet
    from analyst_agent.explain.guard import THRESHOLD_LANGUAGE, output_guard
    from analyst_agent.explain.render import (
        code_written_prose,
        code_written_reply,
        plain_render,
        standard_honest_reply,
    )
    from analyst_agent.explain.table import phase_table
    from analyst_agent.placeholders import PROTECTED_TERMS

    spec, _ = records.split_id(rid)
    row: dict = {"record_id": rid, "spec": spec}
    try:
        plan = record_to_plan(records.record(rid), rid, spec=spec).plan
    except ConvertRefused as error:
        return row | {"status": "convert_refused", "note": str(error)}
    # What the harness hands packet 2's builder, kept as it is handed over.
    handed: dict = {}
    build = harness.build_packet2

    def kept(comparison, **kwargs):
        handed.update(kwargs, comparison=comparison)
        return build(comparison, **kwargs)

    harness.build_packet2 = kept
    try:
        response = Analyst(_deps()).run(plan)
    finally:
        harness.build_packet2 = build
    committed = _committed_packet_1()
    row["packet_1_committed"] = rid in committed
    if response.status != "answered":
        return row | {"status": response.reason_code, "note": response.note}
    packet, comparison = response.claims, handed["comparison"]
    if comparison != response.comparison:
        raise AssertionError(f"{rid}: packet 2 was built from another comparison")
    table = phase_table(comparison)
    if response.table != table or not response.text.endswith(f"\n\n{table}"):
        raise AssertionError(f"{rid}: the reply does not end with the phase table")
    first = build_packet(
        comparison,
        request_id=handed["request_id"],
        packet_id=handed["packet_id"],
        market_set=handed["market_set"],
        optimization=handed["optimization"],
    )
    prose = code_written_prose(packet)
    plain = " ".join(c.statement for c in packet.claims if c.tag != "never_say")
    reply = code_written_reply(packet, table)
    scanned = "\n".join([plain, reply]).lower()
    shown, checked = single_year_figures(comparison, packet, table)
    claims = packet.claims
    phases = [c for c in claims if c.kind == "phase"]
    load2 = numbers_held(packet)
    plan_level = sum(v for k, v in load2.items() if k not in ADDED)
    added = sum(v for k, v in load2.items() if k in ADDED)
    judged = {"prose": output_guard(prose, packet), "plain": output_guard(plain, packet)}
    packet_1 = {
        "payload": len(_claims_payload(first)),
        "reply": len(standard_honest_reply(first)),
        "plain": len(plain_render(first)),
    } | _packet_1_fields(first, comparison)
    return row | {
        "status": "answered",
        "phases": {
            "total": len(phases),
            "must_say": sum(c.tag == "must_say" for c in phases),
            "tagged": len({t.phase_id for t in comparison.tags}),
        },
        "claims": {
            "total": len(claims),
            "must_say": sum(c.tag == "must_say" for c in claims),
            "by_kind_tag": dict(sorted(Counter(f"{c.kind}:{c.tag}" for c in claims).items())),
        },
        "load": {
            "today": sum(numbers_held(first).values()),
            "plan": plan_level,
            "added": added,
            "all": plan_level + added,
            "by_kind": load2,
            "requires": sum(len(c.requires) for c in claims if c.tag == "must_say"),
        },
        "sizes": {
            "payload_1": len(_claims_payload(first)),
            "payload_2": len(_claims_payload(packet)),
            "prose": len(prose),
            "table": len(table or ""),
            "reply": len(reply),
            "plain": len(plain),
        },
        "packet_1": packet_1,
        "packet_1_equal": None if rid not in committed else packet_1 == committed[rid],
        "guard": {name: _decision(d) for name, d in judged.items()},
        "failed_items": {name: _failed_items(d) for name, d in judged.items()},
        "checks": [c.name for c in judged["prose"].checks],
        "canary": guard_seeds.run(packet),
        "leaks": {
            "protected": sum(term.lower() in scanned for term in PROTECTED_TERMS),
            "rule_line": sum(bool(p.search(scanned)) for p in THRESHOLD_LANGUAGE),
            "single_year": shown,
        },
        "single_year_checked": checked,
        "years_worked_out": years_worked_out(comparison),
    }


def _packet_1_fields(packet, comparison) -> dict:
    """The fields of packet 1 the committed packet table holds, as it computes them:
    the claims by kind and tag, the need, the options, what reads worse and each
    weakness's status and direction."""
    claims = packet.claims
    need = next((c for c in claims if c.kind == "need"), None)
    short = need is not None and len(need.figures) == 2
    said = {c.label: c for c in claims if c.kind == "weakness"}
    weaknesses = []
    for change in comparison.weaknesses:
        claim = said.get(change.label) if change.status != "absent" else None
        weaknesses.append(
            {
                "id": change.weakness_id,
                "status": change.status,
                "direction": claim.direction if claim else None,
            }
        )
    by_label = {m.label: m.metric for m in comparison.metrics}
    return {
        "claims": {
            "total": len(claims),
            "must_say": sum(c.tag == "must_say" for c in claims),
            "by_kind": dict(Counter(c.kind for c in claims)),
            "by_tag": dict(Counter(c.tag for c in claims)),
        },
        "need": None if need is None else ("short" if short else "funded"),
        "stated": need.figures[0].display if short else None,
        "judged": need.figures[1].display if short else None,
        "options": [o for c in claims if c.kind == "options" for o in c.options],
        "worse": [by_label[c.label] for c in claims if c.kind == "metric_worse"],
        "weaknesses": weaknesses,
    }


# the totals ---------------------------------------------------------------------------


def _spread(values: list) -> dict | None:
    """Median, 90th percentile (nearest rank) and most."""
    if not values:
        return None
    ranked = sorted(values)
    return {
        "median": statistics.median(ranked),
        "p90": ranked[math.ceil(0.9 * len(ranked)) - 1],
        "most": ranked[-1],
    }


def _mmm(values: list) -> dict | None:
    if not values:
        return None
    return {"min": min(values), "median": statistics.median(values), "max": max(values)}


def _committed_packet_1() -> dict[str, dict]:
    """Packet 1's sizes and fields as the committed packet table measured them, by
    record."""
    saved = json.loads((HERE / "packet_table.json").read_text())
    return {
        r["record_id"]: {k: r["sizes"][k] for k in ("payload", "reply", "plain")}
        | {k: r[k] for k in ("claims", "need", "stated", "judged", "options")}
        | {
            "worse": [w["metric"] for w in r["worse"]],
            "weaknesses": [
                {k: w[k] for k in ("id", "status", "direction")} for w in r["weaknesses"]
            ],
        }
        for r in saved["rows"]
        if r["status"] == "answered"
    }


def totals(rows: list[dict]) -> dict:
    answered = [r for r in rows if r["status"] == "answered"]
    by_kind_tag: Counter = Counter()
    by_kind_load: Counter = Counter()
    for r in answered:
        by_kind_tag.update(r["claims"]["by_kind_tag"])
        by_kind_load.update(r["load"]["by_kind"])
    return {
        "records": len(rows),
        "answered": len(answered),
        "refused": dict(Counter(r["status"] for r in rows if r["status"] != "answered")),
        "phases": {
            key: sum(r["phases"][key] for r in answered) for key in ("total", "must_say", "tagged")
        },
        "claims": {
            "total": sum(r["claims"]["total"] for r in answered),
            "must_say": sum(r["claims"]["must_say"] for r in answered),
            "per_packet": _mmm([r["claims"]["total"] for r in answered]),
            "must_say_per_packet": _mmm([r["claims"]["must_say"] for r in answered]),
            "by_kind_tag": dict(sorted(by_kind_tag.items())),
        },
        "load": {name: _spread([r["load"][name] for r in answered]) for name in LOADS}
        | {
            "by_kind": dict(sorted(by_kind_load.items())),
            "requires": _spread([r["load"]["requires"] for r in answered]),
        },
        "sizes": {name: _mmm([r["sizes"][name] for r in answered]) for name in SIZES},
        "guard": {
            text: {
                "strict": sum(r["guard"][text]["strict"] for r in answered),
                "lenient": sum(r["guard"][text]["lenient"] for r in answered),
                "failed": dict(
                    sorted(Counter(c for r in answered for c in r["guard"][text]["failed"]).items())
                ),
                "lenient_failed": dict(
                    sorted(
                        Counter(
                            c for r in answered for c in r["guard"][text]["lenient_failed"]
                        ).items()
                    )
                ),
                "records": [r["record_id"] for r in answered if not r["guard"][text]["strict"]],
            }
            for text in TEXTS
        },
        "leaks": {name: sum(r["leaks"][name] for r in answered) for name in LEAKS},
        "single_year_checked": sum(r["single_year_checked"] for r in answered),
        "years_worked_out": sum(r["years_worked_out"] for r in answered),
        "packet_1": {
            "compared": sum(r["packet_1_equal"] is not None for r in answered),
            "equal": sum(r["packet_1_equal"] is True for r in answered),
            "committed": sum(r["packet_1_committed"] for r in rows),
        },
        "canary": canary(answered),
    }


def canary(answered: list[dict]) -> dict:
    """Per check, on how many plans the code-written prose and the plain prose pass it;
    per seed, the checks meant to catch it, on how many plans it fits, on how many one
    of them blocks it, and every check that blocked it."""
    checks = list(dict.fromkeys(c for r in answered for c in r["checks"]))
    seeds = {}
    for name, (_, meant) in guard_seeds.SEEDS.items():
        fits = [r["canary"][name] for r in answered if name in r["canary"]]
        seeds[name] = {
            "meant": sorted(meant),
            "applied": len(fits),
            "caught": sum(f["caught"] for f in fits),
            "blocked_by": dict(sorted(Counter(c for f in fits for c in f["failed"]).items())),
            "missed": [
                r["record_id"]
                for r in answered
                if not r["canary"].get(name, {"caught": True})["caught"]
            ],
        }
    return {
        "checks": {
            check: {
                text: sum(check not in r["guard"][text]["failed"] for r in answered)
                for text in TEXTS
            }
            for check in checks
        },
        "seeds": seeds,
    }


def problems(rows: list[dict]) -> list[str]:
    """What makes the run fail: a leak, packet 1 unlike the committed table, a record
    the committed table answered that is no longer answered, a check that blocks the
    code-written prose or the plain prose, or a seed that fits a plan and that none of
    its checks blocks (the adoption rule of build step 6)."""
    out = []
    for r in rows:
        if r["status"] != "answered":
            if r.get("packet_1_committed"):
                out.append(f"{r['record_id']}: answered in the committed packet table, not now")
            continue
        for name in LEAKS:
            if r["leaks"][name]:
                out.append(f"{r['record_id']}: {r['leaks'][name]} {name} leak(s)")
        if r["packet_1_equal"] is False:
            out.append(f"{r['record_id']}: packet 1 differs from the committed packet table")
        for text in TEXTS:
            if r["guard"][text]["failed"]:
                out.append(f"{r['record_id']}: the {text} text fails {r['guard'][text]['failed']}")
        for name, seed in r["canary"].items():
            if not seed["caught"]:
                out.append(
                    f"{r['record_id']}: seed {name} not caught (blocked by {seed['failed']})"
                )
    return out


# the markdown -------------------------------------------------------------------------


def _spread_cell(s: dict | None) -> str:
    if not s:
        return "n/a"
    return f"{s['median']:g} / {s['p90']:,} / {s['most']:,}"


def _legend() -> list[str]:
    return [
        "How to read it:",
        "",
        "- **Phases**: the phase claims, must-say when the phase changed, an impact moved, "
        "the RMD line moved or a line it covers (years short, paths funded) moved; else "
        "may-say. Tagged: phases that name a weakness.",
        "- **Numbers the prose must hold**: every number in a must-say claim's anchors, "
        "and in the texts its required phrases must sit beside, which the guard's "
        "`must_say_present` requires; a span gives its two years. Packet 1 is what was "
        "sent before build step 6. Packet 2 is split into the plan-level claims (the "
        "headline, the need, what reads worse, the stress claims, the weaknesses, the "
        "disclosures) and those the phases and the roll-up add. Median / 90th percentile "
        "(nearest rank) / most, per plan.",
        "- **Required phrases**: the phrases the must-say claims require near their labels "
        "(an impact, a basis, a tag's status, the base plan's order).",
        "- **Sizes**: characters of the claims payload a model would be sent (each sayable "
        "claim's statement and figures), of the code-written prose (the must-say claims in "
        "code's words), of the phase table code prints, of the code-written reply (the "
        "prose, then the table) and of the plain prose (every sayable claim in code's "
        "words). Min / median / max.",
        "- **Guard**: the guard's strict and lenient decisions on the code-written prose and "
        "the plain prose. A check is switched on only when both pass it on every plan.",
        "- **Canary**: each planted error is one edit a reworded reply could make to the "
        "code-written prose; it fits a plan that holds what it edits. Caught: one of the "
        "checks meant to catch it blocks it. Blocked by: every check that blocked it, over "
        "the plans it fits. The rule-line check is shown as rule-line wording.",
        "- **Leak scan**: the plain prose, the table and the reply hold no protected term "
        "and nothing the guard reads as stating a rule's line, and a tagged phase prints no "
        "single year's figure (a one-year span, the amount short in a single year, the year "
        "an account runs empty where it leaves one year on either side). Apart from it: "
        "the tagged phases where a reader could work out one year's taxable income from the "
        "bracket line (no taxable income in all but one year) and the average, which "
        "`tag_table`'s bound check covers.",
        "- **Packet 1**: the sizes of packet 1's payload, code-written reply and plain "
        "render, and its fields (claims by kind and tag, the need, the options, what reads "
        "worse, each weakness's status and direction), against the committed "
        "`packet_table.json` (packet 1's last record, from before the switch), on the "
        "records it holds.",
    ]


def _word(passed: bool) -> str:
    return "pass" if passed else "BLOCK"


def _counts(d: dict) -> str:
    return ", ".join(f"{_shown(k)} {v:,}" for k, v in d.items()) or "none"


# A committed table never prints the word the rule-line check is named by; it is shown
# by what it reads.
_SHOWN = {"threshold_language": "rule-line wording"}


def _shown(check: str) -> str:
    return _SHOWN.get(check, check)


def _markdown(rows: list[dict], planning_date: str, versions: dict | None = None) -> str:
    t = totals(rows)
    answered = [r for r in rows if r["status"] == "answered"]
    lines = [
        "# Packet 2, its code-written reply and the phase table on each MVP1 record",
        "",
        f"Owl plans pinned to {planning_date}; market set `{MARKET_SET}`; the interim weakness "
        "library; the scripted policy, so no model was called; packet 2 served with the Owl "
        "replay's rule words; written by `benchmark/mvp1/packet2_table.py`."
        + _versions_line(versions),
        "",
        *_legend(),
        "",
    ]
    if not answered:
        return "\n".join(lines + ["No record was answered."]) + "\n"
    n = t["answered"]
    phases, claims, load, sizes = t["phases"], t["claims"], t["load"], t["sizes"]
    design_today = " / ".join(str(x) for x in DESIGN["today"])
    design_added = " / ".join(str(x) for x in DESIGN["added"])
    leaks, p1 = t["leaks"], t["packet_1"]
    lines += [
        "## Totals",
        "",
        "| | |",
        "|---|---|",
        f"| Records | {t['records']}: {n} answered, {t['records'] - n} handed off |",
        f"| Phases | {phases['total']:,}: must-say {phases['must_say']:,}, may-say "
        f"{phases['total'] - phases['must_say']:,}; tagged {phases['tagged']:,}. The design "
        f"counted {DESIGN['phase_must_say']['dollar_floor']:,} must-say under the $500 floor |",
        f"| Claims | {claims['total']:,}; per packet {_mmm_cell(claims['per_packet'])} "
        "(min / median / max) |",
        f"| Must-say claims | {claims['must_say']:,}; per packet "
        f"{_mmm_cell(claims['must_say_per_packet'])} |",
        f"| Claims by kind and tag | {_counts(claims['by_kind_tag'])} |",
        "",
        "## The prose load",
        "",
        "| Numbers the prose must hold, per plan | Median / 90th percentile / most | Design |",
        "|---|---|---|",
        f"| Packet 1, today | {_spread_cell(load['today'])} | {design_today} |",
        f"| Packet 2, plan-level claims | {_spread_cell(load['plan'])} | |",
        f"| Packet 2, added by the phases and the roll-up | {_spread_cell(load['added'])} "
        f"| {design_added} |",
        f"| Packet 2, all | {_spread_cell(load['all'])} | |",
        f"| Phrases the must-say claims require | {_spread_cell(load['requires'])} | |",
        "",
        f"Packet 2's numbers by claim kind, over all plans: {_counts(load['by_kind'])}.",
        "",
        "## Sizes and the guard",
        "",
        "| | |",
        "|---|---|",
        f"| Payload characters, packet 1 | {_mmm_cell(sizes['payload_1'])} |",
        f"| Payload characters, packet 2 | {_mmm_cell(sizes['payload_2'])} |",
        f"| Code-written prose characters | {_mmm_cell(sizes['prose'])} |",
        f"| Phase table characters | {_mmm_cell(sizes['table'])} |",
        f"| Code-written reply characters | {_mmm_cell(sizes['reply'])} |",
        f"| Plain prose characters | {_mmm_cell(sizes['plain'])} |",
    ]
    for text, name in (("prose", "code-written prose"), ("plain", "plain prose")):
        g = t["guard"][text]
        failed = _counts(g["failed"])
        where = ", ".join(g["records"]) or "none"
        lines.append(
            f"| Guard on the {name} | strict {g['strict']} of {n}, lenient "
            f"{g['lenient']} of {n}; checks failed: {failed}; records: {where} |"
        )
    lines += [
        f"| Leak scan | protected terms {leaks['protected']}, a rule's line stated "
        f"{leaks['rule_line']}, single-year figures in a tagged phase {leaks['single_year']} "
        f"(on the {t['single_year_checked']} tagged phases that had one to show); a year "
        f"a reader could work out from the bracket line, apart: {t['years_worked_out']} "
        "tagged phases |",
        f"| Packet 1 | the same sizes and fields as the committed packet table on "
        f"{p1['equal']} of the {p1['compared']} records it holds ({p1['committed']} "
        "committed) |",
        "",
        "## Canary",
        "",
        f"Each check on the code-written texts, over the {n} plans:",
        "",
        "| Check | Code-written prose passes | Plain prose passes |",
        "|---|---:|---:|",
        *(
            f"| `{_shown(check)}` | {c['prose']} of {n} | {c['plain']} of {n} |"
            for check, c in t["canary"]["checks"].items()
        ),
        "",
        "Each planted error, on the plans it fits:",
        "",
        "| Error | Meant to be caught by | Fits | Caught | Blocked by |",
        "|---|---|---:|---:|---|",
        *(
            f"| {name} | {', '.join(f'`{_shown(c)}`' for c in seed['meant'])} | "
            f"{seed['applied']} | {seed['caught']} | {_counts(seed['blocked_by'])} |"
            for name, seed in t["canary"]["seeds"].items()
        ),
        "",
        "## Records",
        "",
        "| Record | Phases (must-say, tagged) | Claims (must-say) | Numbers: packet 1, "
        "plan-level, phases and roll-up | Payload 1, 2 | Prose | Table | Guard: prose, plain "
        "| Checks failed |",
        "|---|---|---:|---|---|---:|---:|---|---|",
    ]
    for r in rows:
        if r["status"] != "answered":
            lines.append(f"| {r['record_id']} | handed off: {r['status']} | | | | | | | |")
            continue
        ph, ld, sz = r["phases"], r["load"], r["sizes"]
        guard = ", ".join(_word(r["guard"][text]["strict"]) for text in TEXTS)
        failed = sorted({c for text in TEXTS for c in r["guard"][text]["failed"]})
        lines.append(
            f"| {r['record_id']} | {ph['total']} ({ph['must_say']}, {ph['tagged']}) | "
            f"{r['claims']['total']} ({r['claims']['must_say']}) | {ld['today']}, {ld['plan']}, "
            f"{ld['added']} | {sz['payload_1']:,}, {sz['payload_2']:,} | {sz['prose']:,} | "
            f"{sz['table']:,} | {guard} | {', '.join(map(_shown, failed)) or 'none'} |"
        )
    return "\n".join(lines) + "\n"


def table_versions() -> dict:
    """What the run's manifest names (prompts, guard policy, packet version, weakness
    library and contract, engine and its contract, comparison rules), the undo replays'
    version and the scenario library."""
    from analyst_agent import Analyst

    manifest = Analyst(_deps()).manifest
    return {
        "prompts": manifest.prompts,
        "guard_policy": manifest.guard_policy,
        "packet": manifest.packet,
        "weaknesses": manifest.weaknesses,
        "weakness_contract": manifest.weakness_contract,
        "engine": manifest.engine,
        "optimizer": _engines().optimizer.version,
        "simulator": _engines().simulator.version,
        "engine_contract": manifest.engine_contract,
        "comparison_rules": manifest.comparison_rules,
        "undo": _undo_version(),
        "library": engine_versions()["library"],
    }


def _undo_version() -> str:
    """The undo replays' version (`Comparison.undo`), or ``off`` with the switch off."""
    from analyst_agent.engines.owl.undo import UNDO_VERSION

    return UNDO_VERSION if _engines().simulator.undo_replays else "off"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--draws", type=int, default=14)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument(
        "--markdown-only",
        action="store_true",
        help="rewrite packet2_table.md from packet2_table.json without running",
    )
    args = parser.parse_args(argv)
    if args.markdown_only:
        saved = json.loads((HERE / "packet2_table.json").read_text())
        (HERE / "packet2_table.md").write_text(
            _markdown(saved["rows"], saved["planning_date"], saved.get("versions"))
        )
        return 0
    from analyst_agent.config import Settings

    ids = records.record_ids(args.draws)
    started = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        rows = list(pool.map(_one, ids))
    planning_date = Settings().planning_date
    versions = table_versions()
    (HERE / "packet2_table.json").write_text(
        json.dumps(
            {
                "planning_date": planning_date,
                "versions": versions,
                "market_set": MARKET_SET,
                "draws": args.draws,
                "workers": args.workers,
                "path_tax_detail": _engines().simulator.path_tax_detail,
                "total_s": round(time.monotonic() - started, 1),
                "totals": totals(rows),
                "rows": rows,
            },
            indent=1,
        )
        + "\n"
    )
    text = _markdown(rows, planning_date, versions)
    (HERE / "packet2_table.md").write_text(text)
    print(text.split("\n## Records")[0])
    found = problems(rows)
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
