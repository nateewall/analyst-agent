"""The explanation packet and the output guard on every MVP1 record (MVP1 step 5).

Retired at cashflow phases build step 6, when the harness began serving packet 2
(`packet2_table` measures it). The committed `packet_table.json` and `.md` stay as packet
1's last record, under prompts 0.3.1 and guard `placeholder-2`: `packet2_table` checks
packet 1 against them, and the paid slice of 2026-12-14 was worded from that packet.
A full run is refused; ``--markdown-only`` still rewrites the page from the JSON.

Each record runs as the harness runs it: the Owl engines on market set ``loop-v0``, the
interim weakness library and the scripted policy, which words the claims as code wrote
them (no model call), into an in-memory log. For each answered record the table keeps:

- what the packet says: the claims by kind and tag, the need both plans are judged at
  (short or funded, with the stated and judged-at figures on a short plan), what the
  optimizer solved for, each weakness's status and shown direction, whether its figures
  mirror the headline and whether it says what it measures, the options offered beside
  a weakness and any the library left out, and the worse metrics;
- the sizes of what the model would be sent (the claims payload, the system prompt) and
  of the two code-written texts (the code-written reply and the plain render the
  scripted policy sends);
- the guard's strict and lenient decisions on both texts. The scripted text's strict
  decision is the run's ``guard_decision`` record, checked against the guard run again
  here; the code-written reply's is run here;
- three canaries: every sayable claim as a Markdown list (must pass), the plain render
  with the first weakness's status word flipped (must be blocked), and, where a weakness
  is new under the optimized plan, the plain render with it put on the list of those
  still present (must be blocked).

Writes ``packet_table.json`` and ``packet_table.md`` next to this file and exits
non-zero when an answered record's text fails the guard or a canary misbehaves.

    OMP_NUM_THREADS=1 uv run --group owl python -m benchmark.mvp1.packet_table [--workers 3]
    uv run python -m benchmark.mvp1.packet_table --markdown-only   # rewrite the .md only

No model tokens; about seven minutes on three workers.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from pathlib import Path

from . import records
from .convert import ConvertRefused, record_to_plan
from .replay_table import MARKET_SET, engine_versions

HERE = Path(__file__).resolve().parent
# The two code-written texts every answered record's guard decisions are kept for.
TEXTS = ("scripted", "reply")
# A status word as the claims code writes it, and what the status canary puts instead.
FLIP = {"resolved": "still present", "remaining": "resolved", "new": "resolved"}
SIZES = ("payload", "reply", "plain")
# The system prompt's size under prompts 0.3.1, as the committed table records it: the
# prompts moved on at build step 6, so a retired table no longer reads the live one.
PACKET_1_SYSTEM_PROMPT = 2_596


def stress_paths() -> int:
    """The paths the stress figures are judged on (`MarketSet.stress_paths`)."""
    from analyst_agent.placeholders import MARKET_SETS

    return MARKET_SETS[MARKET_SET].stress_paths


@cache
def _engines():
    from analyst_agent.config import Settings
    from analyst_agent.engines.owl import owl_engines

    return owl_engines(Settings())


def _settings():
    from analyst_agent.config import Settings

    return Settings(engines="owl", weaknesses="interim", policy="scripted", market_set=MARKET_SET)


def _deps(log=None):
    from analyst_agent.bootstrap import build_deps
    from analyst_agent.logs import MemoryLog

    return build_deps(_settings(), engines=_engines(), log=log or MemoryLog())


def _decision(decision) -> dict:
    return {
        "strict": decision.passed,
        "lenient": decision.lenient_passed,
        "failed": list(decision.failed()),
        "lenient_failed": list(decision.lenient_failed()),
    }


def _flip(packet) -> str | None:
    """The plain render with the first weakness's status word flipped; None when the
    packet has no weakness."""
    from analyst_agent.explain.claims import VERDICT

    sayable = [c for c in packet.claims if c.tag != "never_say"]
    first = next((c for c in sayable if c.kind == "weakness"), None)
    if first is None:
        return None
    flipped = first.statement.replace(VERDICT[first.status], FLIP[first.status], 1)
    return " ".join(flipped if c is first else c.statement for c in sayable)


def _new_merged(packet) -> str | None:
    """The plain render with each new weakness put on the list of those still present,
    as one merged list; None when no weakness is new."""
    sayable = [c for c in packet.claims if c.tag != "never_say"]
    new = [c.label for c in sayable if c.kind == "weakness" and c.status == "new"]
    if not new:
        return None
    still = [c.label for c in sayable if c.kind == "weakness" and c.status == "remaining"]
    merged = "Still present under the optimized plan: " + ", ".join(still + new) + "."
    return " ".join(merged if c.kind == "remaining_weaknesses" else c.statement for c in sayable)


def _one(rid: str) -> dict:
    from analyst_agent import Analyst
    from analyst_agent.agent.llm import _claims_payload
    from analyst_agent.explain.guard import output_guard
    from analyst_agent.explain.render import plain_render, standard_honest_reply
    from analyst_agent.placeholders import METRICS

    spec, _ = records.split_id(rid)
    row: dict = {"record_id": rid, "spec": spec}
    try:
        plan = record_to_plan(records.record(rid), rid, spec=spec).plan
    except ConvertRefused as error:
        return row | {"status": "convert_refused", "note": str(error)}
    deps = _deps()
    response = Analyst(deps).run(plan)
    if response.status != "answered":
        return row | {"status": response.reason_code, "note": response.note}
    packet, comparison = response.claims, response.comparison
    claims = packet.claims
    optimize = next(r for r in deps.log.of("engine_run") if r.body["run_kind"] == "optimize")
    logged = deps.log.of("guard_decision")[0].body

    # The scripted text is the plain render; its logged decision is the guard's.
    scripted = plain_render(packet)
    if not response.standard_reply_used and response.text != scripted:
        raise AssertionError(f"{rid}: the scripted text is not the plain render")
    again = output_guard(scripted, packet)
    if (again.passed, list(again.failed())) != (logged["passed"], list(logged["failed"])):
        raise AssertionError(f"{rid}: the guard decides differently on the scripted text")
    reply = standard_honest_reply(packet)

    need = next((c for c in claims if c.kind == "need"), None)
    short = need is not None and len(need.figures) == 2
    said = {c.label: c for c in claims if c.kind == "weakness"}
    weaknesses = []
    for change in comparison.weaknesses:
        claim = said.get(change.label) if change.status != "absent" else None
        measure = change.optimized or change.base
        weaknesses.append(
            {
                "id": change.weakness_id,
                "status": change.status,
                "direction": claim.direction if claim else None,
                "mirrored": bool(claim and claim.figures and claim.anchors == (claim.label,)),
                "meaning": bool(measure is not None and measure.text is not None),
            }
        )
    options = [o for c in claims if c.kind == "options" for o in c.options]
    dropped = []
    for c in claims:
        if c.kind != "options":
            continue
        change = next(w for w in comparison.weaknesses if w.label == c.label)
        text = (change.optimized or change.base).text
        dropped += [{"option": d.option_id, "reason": d.reason} for d in text.dropped_options]
    k = stress_paths()
    metric_of = {m.label: m for m in comparison.metrics}
    worse = []
    for c in claims:
        if c.kind != "metric_worse":
            continue
        m = metric_of[c.label]
        stress = METRICS[m.metric].kind == "stress"
        paths = round(abs(m.optimized - m.base) * k) if stress else None
        worse.append({"metric": m.metric, "paths": paths})
    canary = output_guard(
        "## Summary\n\n" + "\n".join(f"- {c.statement}" for c in claims if c.tag != "never_say"),
        packet,
    )
    flipped = _flip(packet)
    merged = _new_merged(packet)
    return row | {
        "status": "answered",
        "objective": optimize.body["objective"],
        "need": None if need is None else ("short" if short else "funded"),
        "stated": need.figures[0].display if short else None,
        "judged": need.figures[1].display if short else None,
        "claims": {
            "total": len(claims),
            "must_say": sum(c.tag == "must_say" for c in claims),
            "by_kind": dict(Counter(c.kind for c in claims)),
            "by_tag": dict(Counter(c.tag for c in claims)),
        },
        "weaknesses": weaknesses,
        "options": options,
        "dropped": dropped,
        "worse": worse,
        "sizes": {
            "payload": len(_claims_payload(packet)),
            "reply": len(reply),
            "plain": len(scripted),
        },
        "standard_reply_used": response.standard_reply_used,
        "guard": {
            "scripted": _decision(again),
            "reply": _decision(output_guard(reply, packet)),
        },
        "canaries": {
            "markdown": canary.passed,
            "status_flipped_blocked": None
            if flipped is None
            else not output_guard(flipped, packet).passed,
            "new_merged_blocked": None
            if merged is None
            else not output_guard(merged, packet).passed,
        },
    }


# the totals ---------------------------------------------------------------------------


def _mmm(values: list) -> dict | None:
    if not values:
        return None
    return {"min": min(values), "median": statistics.median(values), "max": max(values)}


def totals(rows: list[dict]) -> dict:
    """The table's totals, from its rows and packet 1's advisor system prompt size."""
    answered = [r for r in rows if r["status"] == "answered"]
    by_kind: Counter = Counter()
    by_tag: Counter = Counter()
    status: Counter = Counter()
    direction: Counter = Counter()
    worse: Counter = Counter()
    paths: Counter = Counter()
    offered: Counter = Counter()
    for r in answered:
        by_kind.update(r["claims"]["by_kind"])
        by_tag.update(r["claims"]["by_tag"])
        for w in r["weaknesses"]:
            status[w["status"]] += 1
            if w["direction"]:
                direction[w["direction"]] += 1
        for w in r["worse"]:
            worse[w["metric"]] += 1
            if w["paths"] is not None:
                paths[str(w["paths"])] += 1
        offered.update(r["options"])
    return {
        "records": len(rows),
        "answered": len(answered),
        "refused": dict(Counter(r["status"] for r in rows if r["status"] != "answered")),
        "need": {
            "short": sum(r["need"] == "short" for r in answered),
            "funded": sum(r["need"] == "funded" for r in answered),
            "none": sum(r["need"] is None for r in answered),
        },
        "objective": dict(sorted(Counter(r["objective"] for r in answered).items())),
        "claims": {
            "total": sum(r["claims"]["total"] for r in answered),
            "must_say": sum(r["claims"]["must_say"] for r in answered),
            "per_packet": _mmm([r["claims"]["total"] for r in answered]),
            "must_say_per_packet": _mmm([r["claims"]["must_say"] for r in answered]),
            "by_kind": dict(sorted(by_kind.items())),
            "by_tag": dict(sorted(by_tag.items())),
        },
        "weaknesses": {
            "by_status": dict(sorted(status.items())),
            "by_direction": dict(sorted(direction.items())),
            "mirrored": sum(w["mirrored"] for r in answered for w in r["weaknesses"]),
            "said_with_meaning": sum(
                w["meaning"] for r in answered for w in r["weaknesses"] if w["status"] != "absent"
            ),
        },
        "options": {
            "claims": sum(r["claims"]["by_kind"].get("options", 0) for r in answered),
            "offered": dict(sorted(offered.items())),
            "dropped": [{"record_id": r["record_id"]} | d for r in answered for d in r["dropped"]],
        },
        "worse": {
            "claims": sum(len(r["worse"]) for r in answered),
            "packets": sum(bool(r["worse"]) for r in answered),
            "by_metric": dict(sorted(worse.items())),
            "stress_by_paths": dict(sorted(paths.items(), key=lambda kv: int(kv[0]))),
        },
        "sizes": {name: _mmm([r["sizes"][name] for r in answered]) for name in SIZES}
        | {
            "payload_total": sum(r["sizes"]["payload"] for r in answered),
            "system_prompt": PACKET_1_SYSTEM_PROMPT,
        },
        "guard": {
            text: {
                "strict": sum(r["guard"][text]["strict"] for r in answered),
                "lenient": sum(r["guard"][text]["lenient"] for r in answered),
            }
            for text in TEXTS
        },
        "standard_reply_used": sum(r["standard_reply_used"] for r in answered),
        "canaries": {
            "markdown_passed": sum(r["canaries"]["markdown"] for r in answered),
            "status_flipped_blocked": sum(
                r["canaries"]["status_flipped_blocked"] is True for r in answered
            ),
            "status_flipped_of": sum(
                r["canaries"]["status_flipped_blocked"] is not None for r in answered
            ),
            "new_merged_blocked": sum(
                r["canaries"]["new_merged_blocked"] is True for r in answered
            ),
            "new_merged_of": sum(r["canaries"]["new_merged_blocked"] is not None for r in answered),
        },
    }


def problems(rows: list[dict]) -> list[str]:
    """What makes the run fail: a text the guard blocks, a canary that misbehaves."""
    out = []
    for r in rows:
        if r["status"] != "answered":
            continue
        for text in TEXTS:
            if not (r["guard"][text]["strict"] and r["guard"][text]["lenient"]):
                out.append(f"{r['record_id']}: the {text} text fails the guard")
        if not r["canaries"]["markdown"]:
            out.append(f"{r['record_id']}: the Markdown canary is blocked")
        if r["canaries"]["status_flipped_blocked"] is False:
            out.append(f"{r['record_id']}: a flipped status word passes")
        if r["canaries"]["new_merged_blocked"] is False:
            out.append(f"{r['record_id']}: a new weakness listed as still present passes")
    return out


# the markdown -------------------------------------------------------------------------


def _mmm_cell(m: dict | None) -> str:
    if not m:
        return "n/a"
    return f"{m['min']:,} / {m['median']:,} / {m['max']:,}"


def _versions_line(versions: dict | None) -> str:
    if not versions:
        return ""
    return (
        f" Optimizer `{versions['optimizer']}` and simulator `{versions['simulator']}` "
        f"(the manifest joins the two as its engine), scenario "
        f"library `{versions['library']}`, weakness "
        f"library `{versions['weaknesses']}` (contract {versions['weakness_contract']}), "
        f"prompts {versions['prompts']}, guard policy `{versions['guard_policy']}`"
        + (f", packet version {versions['packet']}." if versions.get("packet") else ".")
    )


def _legend() -> list[str]:
    return [
        "How to read it:",
        "",
        "- **Need**: short when the plan cannot fund its stated need and both plans are "
        "judged at the most it can fund, funded when both are judged at the stated need. "
        "The packet says which, in a must-say claim after the headline.",
        "- **Solved for**: what the optimizer solved for, as the recommendation says it: "
        "the largest estate after tax (`maxBequest`) or the most the plan can spend "
        "(`maxSpending`).",
        "- **Claims**: all claims in the packet, then the must-say ones.",
        "- **Weaknesses**: each weakness found on either plan, by its status (resolved, "
        "still present, new) and the direction its two figures show (better, worse, the "
        "same). A mirrored weakness's figures are one minus the headline's, so only its "
        "label is required.",
        "- **Options**: what an advisor may explore beside a weakness still present or "
        "new, as one may-say claim; none of it is modeled.",
        "- **Worse**: the metrics whose two figures show them worse, each a must-say claim. "
        f"A stress metric's change is also given in paths of the {stress_paths():,} its "
        "figures are judged on.",
        "- **Sizes**: characters of the claims payload the model would be sent, and of the "
        "code-written reply.",
        "- **Guard**: the strict and the lenient decision on the scripted text (the plain "
        "render) and on the code-written reply. The strict decision is enforced.",
        "- **Canaries**: every sayable claim as a Markdown list must pass; the plain render "
        "with the first weakness's status word flipped must be blocked; where a weakness "
        "is new under the optimized plan, the plain render with it on the list of those "
        "still present must be blocked.",
    ]


def _word(passed: bool | None) -> str:
    return {True: "pass", False: "BLOCK", None: "n/a"}[passed]


def _markdown(rows: list[dict], planning_date: str, versions: dict | None = None) -> str:
    t = totals(rows)
    answered = [r for r in rows if r["status"] == "answered"]
    lines = [
        "# The explanation packet and the output guard on each MVP1 record",
        "",
        f"Owl plans pinned to {planning_date}; market set `{MARKET_SET}`; the interim weakness "
        "library; the scripted policy, so no model was called; written by "
        "`benchmark/mvp1/packet_table.py`." + _versions_line(versions),
        "",
        *_legend(),
        "",
    ]
    if not answered:
        return "\n".join(lines + ["No record was answered."]) + "\n"
    n = t["answered"]
    claims, weak, opts, worse = t["claims"], t["weaknesses"], t["options"], t["worse"]
    dropped = "; ".join(f"{d['record_id']}, {d['option']}: {d['reason']}" for d in opts["dropped"])
    canaries = t["canaries"]
    lines += [
        "## Totals",
        "",
        "| | |",
        "|---|---|",
        f"| Records | {t['records']}: {n} answered, {t['records'] - n} handed off |",
        f"| Need | {t['need']['short']} short, {t['need']['funded']} funded, "
        f"{t['need']['none']} with none reported |",
        "| Solved for | " + ", ".join(f"`{k}` {v}" for k, v in t["objective"].items()) + " |",
        f"| Claims | {claims['total']:,}; per packet {_mmm_cell(claims['per_packet'])} "
        "(min / median / max) |",
        f"| Must-say claims | {claims['must_say']:,}; per packet "
        f"{_mmm_cell(claims['must_say_per_packet'])} |",
        "| Claims by kind | " + ", ".join(f"{k} {v}" for k, v in claims["by_kind"].items()) + " |",
        "| Weaknesses by status | "
        + ", ".join(f"{k} {v}" for k, v in weak["by_status"].items())
        + " |",
        "| Weaknesses said, by shown direction | "
        + ", ".join(f"{k} {v}" for k, v in weak["by_direction"].items())
        + f"; {weak['mirrored']} mirrored; {weak['said_with_meaning']} say what they "
        "measure |",
        f"| Options claims | {opts['claims']}: "
        + ", ".join(f"{k} {v}" for k, v in opts["offered"].items())
        + (f"; left out: {dropped}" if dropped else "")
        + " |",
        f"| Worse metrics | {worse['claims']} in {worse['packets']} packets: "
        + ", ".join(f"{k} {v}" for k, v in worse["by_metric"].items())
        + " |",
        "| Stress worsenings by paths | "
        + ", ".join(f"{k}: {v}" for k, v in worse["stress_by_paths"].items())
        + " |",
        f"| Payload characters | {_mmm_cell(t['sizes']['payload'])}; "
        f"{t['sizes']['payload_total']:,} in all |",
        f"| System prompt characters | {t['sizes']['system_prompt']:,} |",
        f"| Code-written reply characters | {_mmm_cell(t['sizes']['reply'])} |",
        f"| Plain render characters | {_mmm_cell(t['sizes']['plain'])} |",
        "| Guard, strict / lenient passes | "
        + "; ".join(
            f"{text} {g['strict']} / {g['lenient']} of {n}" for text, g in t["guard"].items()
        )
        + " |",
        f"| Code-written reply sent | {t['standard_reply_used']} |",
        f"| Canaries | Markdown list passes {canaries['markdown_passed']} of {n}; flipped "
        f"status blocked {canaries['status_flipped_blocked']} of "
        f"{canaries['status_flipped_of']}; new weakness listed as still present blocked "
        f"{canaries['new_merged_blocked']} of {canaries['new_merged_of']} |",
        "",
        "## Records",
        "",
        "| Record | Need | Solved for | Claims (must-say) | Weaknesses | Options | Worse "
        "| Payload | Reply | Guard: scripted, reply | Canaries |",
        "|---|---|---|---:|---|---|---|---:|---:|---|---|",
    ]
    for r in rows:
        if r["status"] != "answered":
            lines.append(f"| {r['record_id']} | handed off: {r['status']} | | | | | | | | | |")
            continue
        need = r["need"] or "none"
        if r["need"] == "short":
            need = f"short: {r['stated']} judged at {r['judged']}"
        said = [w for w in r["weaknesses"] if w["status"] != "absent"]
        weak_cell = (
            ", ".join(
                f"{w['id']} {w['status']} ({w['direction']}{', mirrored' if w['mirrored'] else ''})"
                for w in said
            )
            or "none"
        )
        options = ", ".join(r["options"]) or "none"
        if r["dropped"]:
            options += "; left out: " + ", ".join(d["option"] for d in r["dropped"])
        worse_cell = (
            ", ".join(
                w["metric"] + (f" ({w['paths']})" if w["paths"] is not None else "")
                for w in r["worse"]
            )
            or "none"
        )
        guard = ", ".join(
            f"{_word(r['guard'][text]['strict'])}/{_word(r['guard'][text]['lenient'])}"
            for text in TEXTS
        )
        canary = r["canaries"]
        said = {True: "blocked", False: "PASSED", None: "n/a"}
        canary_cell = (
            f"md {_word(canary['markdown'])}, flipped " + said[canary["status_flipped_blocked"]]
        )
        if canary["new_merged_blocked"] is not None:
            canary_cell += ", new listed as present " + said[canary["new_merged_blocked"]]
        lines.append(
            f"| {r['record_id']} | {need} | `{r['objective']}` | {r['claims']['total']} "
            f"({r['claims']['must_say']}) | {weak_cell} | {options} | {worse_cell} | "
            f"{r['sizes']['payload']:,} | {r['sizes']['reply']:,} | {guard} | {canary_cell} |"
        )
    return "\n".join(lines) + "\n"


def table_versions() -> dict:
    """What the run records on its manifest (prompts, guard policy, packet version,
    weakness library and contract, engine and engine contract), and the scenario library
    in use."""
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
        "library": engine_versions()["library"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--draws", type=int, default=8)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument(
        "--markdown-only",
        action="store_true",
        help="rewrite packet_table.md from packet_table.json without running",
    )
    args = parser.parse_args(argv)
    if not args.markdown_only:
        parser.error("retired at build step 6: the harness serves packet 2 (see packet2_table)")
    if args.markdown_only:
        saved = json.loads((HERE / "packet_table.json").read_text())
        (HERE / "packet_table.md").write_text(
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
    (HERE / "packet_table.json").write_text(
        json.dumps(
            {
                "planning_date": planning_date,
                "versions": versions,
                "market_set": MARKET_SET,
                "workers": args.workers,
                "total_s": round(time.monotonic() - started, 1),
                "totals": totals(rows),
                "rows": rows,
            },
            indent=1,
        )
        + "\n"
    )
    text = _markdown(rows, planning_date, versions)
    (HERE / "packet_table.md").write_text(text)
    print(text.split("\n## Records")[0])
    found = problems(rows)
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
