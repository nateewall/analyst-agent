"""Read a baseline log: pass rates, failed checks by kind, tokens, cost and time.

Reads the JSON-lines log `benchmark.mvp1.baseline` writes (any log of the harness will
do) and totals, from its records and nothing else. Each plan counts once: a plan run
again (``--resume`` runs again a plan whose model call failed or whose run did not
finish) counts by its last answered request, or its last request when none was
answered. The attempts of its other requests are listed as superseded and counted only
in the usage (they were paid for).

- the runs: requests and plans, answered, handed to the advisor (by reason), refused,
  the plans the log has no final output for, and the plans run more than once;
- the replies: what was sent (the model's wording or the code-written reply, and why),
  and over the wordings the guard read (no failed call, not declined) the strict and
  lenient pass rates, and the wordings only the strict decision blocked;
- each guard check: how many wordings it blocked, strict and lenient, and what it found,
  grouped by the item's kind (for status words: the weakness, the status it has and the
  status the text gave);
- each weakness, by its status in the packet: how many wordings had it and how many
  failed a check naming it;
- by spec, the pass rates; the model's stop reasons; tokens, cost and seconds.

With ``--reguard`` it also runs today's guard again on every logged wording, from the
logged packet, and lists each decision that changed: how a guard change would have
decided on the wordings already logged.

Writes ``<log>.report.md`` and ``<log>.report.json`` beside the log and prints the
Markdown.

    uv run python -m benchmark.mvp1.baseline_report logs/mvp1/NAME.jsonl [--reguard]
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

# The fields of a check's item that say what kind of failure it is. The rest (where in
# the text, the figure itself) vary from one wording to the next.
KIND_FIELDS = (
    "label",
    "kind",
    "expected",
    "found",
    "reason",
    "forbidden",
    "term",
    "word",
    "bound_to",
    "belongs_to",
    "option",
    "requires",
    "by",
    "strict_only",
)
EXAMPLES = 3
TOP = 12


def _spec(plan_id: str) -> str:
    spec, sep, k = plan_id.rpartition("_r")
    return spec if sep and k.isdigit() else plan_id


def _mmm(values: list[float]) -> dict | None:
    values = [v for v in values if isinstance(v, (int, float))]
    if not values:
        return None
    return {
        "n": len(values),
        "total": round(sum(values), 6),
        "median": statistics.median(values),
        "max": max(values),
    }


def _detail(item: dict) -> str:
    """What an item holds beyond its kind and place, for an example."""
    rest = {k: v for k, v in item.items() if k not in KIND_FIELDS and k not in ("at", "claim")}
    return ", ".join(f"{k}={v}" for k, v in rest.items())[:60]


def _kind(item: dict) -> str:
    key = {}
    for field in KIND_FIELDS:
        if field in item:
            value = item[field]
            key[field] = value.lower() if field == "word" and isinstance(value, str) else value
    return json.dumps(key, sort_keys=True)


def _labels(item: dict, label_of: dict[str, str]) -> set[str]:
    """The labels a failed item names, lowercased: its own label, its claim's, and the
    labels a figure was bound to or belongs to (plan attribution)."""
    names = [item.get("label"), label_of.get(item.get("claim"))]
    for field in ("bound_to", "belongs_to"):
        value = item.get(field)
        names += value if isinstance(value, list) else [value]
    return {n.lower() for n in names if isinstance(n, str)}


def _rate(n: int, d: int) -> float | None:
    return None if d == 0 else round(n / d, 4)


def summarize(records: list, reguard: bool = False) -> dict:
    """The totals of a log's records (`LogRecord`s)."""
    by_kind: dict[str, list] = defaultdict(list)
    for record in records:
        by_kind[record.kind].append(record)
    manifests = Counter(
        json.dumps(r.manifest.model_dump(mode="json"), sort_keys=True) for r in records
    )

    # the runs: each plan by its last answered request, or its last request
    requests = by_kind["request"]
    finals = {r.request_id: r.body for r in by_kind["final_output"]}
    refused = Counter(r.body["refused"] for r in requests if r.body.get("refused"))
    tried: dict[str, list[str]] = defaultdict(list)
    for r in requests:
        if not r.body.get("refused"):
            tried[r.body.get("plan_id") or r.request_id].append(r.request_id)
    chosen = {
        plan: ([rid for rid in rids if rid in finals] or rids)[-1] for plan, rids in tried.items()
    }
    outcomes = [finals[rid] for rid in chosen.values() if rid in finals]
    status = Counter(body["status"] for body in outcomes)
    handed = Counter(
        body.get("reason_code") for body in outcomes if body["status"] == "handed_to_advisor"
    )
    incomplete = sorted(plan for plan, rid in chosen.items() if rid not in finals)
    rerun = sorted(plan for plan, rids in tried.items() if len(rids) > 1)

    # the replies: each attempt keyed by its request and its number in the request. An
    # attempt whose request the log does not hold counts as its own.
    kept, known = set(chosen.values()), {r.request_id for r in requests}
    attempts = [
        r.body | {"_key": f"{r.request_id}#{r.body.get('attempt', 1)}"}
        for r in by_kind["reply_attempt"]
        if r.request_id in kept or r.request_id not in known
    ]
    superseded = [
        r.body
        for r in by_kind["reply_attempt"]
        if r.request_id in known and r.request_id not in kept
    ]
    worded = [a for a in attempts if a.get("error") is None and not a.get("declined")]
    sent = Counter(a["sent"] for a in attempts)
    because = Counter(a["code_written_because"] for a in attempts if a["code_written_because"])
    strict = sum(a["guard"]["strict"] for a in worded)
    lenient = sum(a["guard"]["lenient"] for a in worded)
    strict_only = sorted(
        a["plan_id"] for a in worded if a["guard"]["lenient"] and not a["guard"]["strict"]
    )
    fallback_failed = sorted(
        a["plan_id"]
        for a in attempts
        if a.get("code_written_guard") and not a["code_written_guard"]["strict"]
    )

    # each check, and what it found
    checks: dict[str, Counter] = defaultdict(Counter)
    kinds: dict[str, dict[str, dict]] = defaultdict(dict)
    for a in worded:
        lenient_failed = set(a["guard"]["lenient_failed"])
        for check in a["guard"]["checks"]:
            if check["passed"]:
                continue
            name = check["name"]
            checks[name]["strict"] += 1
            checks[name]["lenient"] += name in lenient_failed
            for item in check["items"] or [{}]:
                entry = kinds[name].setdefault(
                    _kind(item), {"items": 0, "wordings": set(), "examples": []}
                )
                entry["items"] += 1
                if a["_key"] not in entry["wordings"] and len(entry["examples"]) < EXAMPLES:
                    detail = _detail(item)
                    entry["examples"].append(a["plan_id"] + (f" ({detail})" if detail else ""))
                entry["wordings"].add(a["_key"])
    found = {
        name: sorted(
            (
                {
                    "kind": json.loads(key),
                    "items": e["items"],
                    "wordings": len(e["wordings"]),
                    "examples": e["examples"],
                }
                for key, e in entries.items()
            ),
            key=lambda e: (-e["wordings"], -e["items"], json.dumps(e["kind"])),
        )
        for name, entries in kinds.items()
    }

    # each weakness, by its status in the packet
    weaknesses: dict[str, Counter] = defaultdict(Counter)
    for a in worded:
        claims = [c for c in a["packet"]["claims"] if c["kind"] == "weakness"]
        label_of = {c["claim_id"]: c["label"] for c in a["packet"]["claims"] if c.get("label")}
        named = Counter()
        for check in a["guard"]["checks"]:
            for item in check["items"]:
                for label in _labels(item, label_of):
                    named[label] += 1
                    named[(label, check["name"])] += 1
        for c in claims:
            key = f"{c['label']} ({c['status']})"
            weaknesses[key]["wordings"] += 1
            weaknesses[key]["named_in_a_failure"] += bool(named[c["label"].lower()])
            for check in a["guard"]["checks"]:
                if named[(c["label"].lower(), check["name"])]:
                    weaknesses[key][check["name"]] += 1

    # by spec
    specs: dict[str, Counter] = defaultdict(Counter)
    for a in worded:
        row = specs[_spec(a["plan_id"])]
        row["worded"] += 1
        row["strict"] += a["guard"]["strict"]
        row["lenient"] += a["guard"]["lenient"]

    paid = [*attempts, *superseded]  # usage counts every attempt: each was paid for
    summary: dict[str, Any] = {
        "records": len(records),
        "versions": [{"manifest": json.loads(m), "records": n} for m, n in manifests.most_common()],
        "runs": {
            "requests": len(requests),
            "refused": dict(refused),
            "plans": len(tried),
            "answered": status.get("answered", 0),
            "handed_to_advisor": dict(handed),
            "incomplete": incomplete,
            "run_more_than_once": rerun,
        },
        "replies": {
            "attempts": len(attempts),
            "sent": dict(sent),
            "code_written_because": dict(because),
            "worded": len(worded),
            "strict_passed": strict,
            "lenient_passed": lenient,
            "strict_rate": _rate(strict, len(worded)),
            "lenient_rate": _rate(lenient, len(worded)),
            "blocked_only_by_strict": strict_only,
            "code_written_reply_failed": fallback_failed,
            "stop_reasons": dict(Counter(str(a.get("stop_reason")) for a in attempts)),
            "refusal_categories": dict(
                Counter(
                    str((a.get("stop_details") or {}).get("category"))
                    for a in attempts
                    if a.get("stop_reason") == "refusal"
                    and (a.get("stop_details") or {}).get("category")
                )
            ),
            "errors": dict(Counter(a["error"].split(":")[0] for a in attempts if a.get("error"))),
            "superseded": {
                "attempts": len(superseded),
                "plans": sorted({a["plan_id"] for a in superseded}),
                "because": dict(Counter(str(a.get("code_written_because")) for a in superseded)),
            },
        },
        "checks": {
            name: {
                "strict": c["strict"],
                "lenient": c["lenient"],
                "share": _rate(c["strict"], len(worded)),
            }
            for name, c in sorted(checks.items(), key=lambda kv: (-kv[1]["strict"], kv[0]))
        },
        "found": found,
        "weaknesses": {k: dict(v) for k, v in sorted(weaknesses.items())},
        "specs": {
            k: {
                **dict(v),
                "strict_rate": _rate(v["strict"], v["worded"]),
                "lenient_rate": _rate(v["lenient"], v["worded"]),
            }
            for k, v in sorted(specs.items())
        },
        "usage": {
            "calls": _mmm([a.get("calls") for a in paid]),
            "input_tokens": _mmm([a.get("input_tokens") for a in paid]),
            "output_tokens": _mmm([a.get("output_tokens") for a in paid]),
            "cost_usd": _mmm([a.get("cost_usd") for a in paid]),
            "model_seconds": _mmm([a.get("model_seconds") for a in paid]),
            "wording_seconds": _mmm([a.get("wording_seconds") for a in paid]),
            "guard_seconds": _mmm([a.get("guard_seconds") for a in paid]),
            "text_chars": _mmm([a["guard"]["text_chars"] for a in worded]),
        },
    }
    if reguard:
        summary["reguard"] = _reguard(worded)
    return summary


def _reguard(worded: list[dict]) -> dict:
    """Today's guard on every logged wording, from its logged packet."""
    from analyst_agent.contracts import ExplanationPacket
    from analyst_agent.explain.guard import GUARD_POLICY_VERSION, output_guard

    changed = []
    for a in worded:
        decision = output_guard(a["text"], ExplanationPacket.model_validate(a["packet"]))
        before = (a["guard"]["strict"], a["guard"]["lenient"])
        after = (decision.passed, decision.lenient_passed)
        if before != after or list(decision.failed()) != a["guard"]["failed"]:
            changed.append(
                {
                    "plan_id": a["plan_id"],
                    "logged": {
                        "strict": before[0],
                        "lenient": before[1],
                        "failed": a["guard"]["failed"],
                    },
                    "now": {
                        "strict": after[0],
                        "lenient": after[1],
                        "failed": list(decision.failed()),
                    },
                }
            )
    return {
        "policy_version": GUARD_POLICY_VERSION,
        "logged_policy_versions": sorted({a["guard"]["policy_version"] for a in worded}),
        "wordings": len(worded),
        "changed": changed,
        "now_passing": sum(c["now"]["strict"] and not c["logged"]["strict"] for c in changed),
        "now_blocked": sum(c["logged"]["strict"] and not c["now"]["strict"] for c in changed),
    }


# the Markdown ------------------------------------------------------------------------------


def _cell(text: str) -> str:
    """Text safe in a Markdown table cell: no pipe ends the cell, no line break the row."""
    return " ".join(str(text).replace("|", "\\|").split())


def _counts(counts: dict) -> str:
    return ", ".join(f"{k} {v}" for k, v in counts.items()) or "none"


def _ids(ids: list[str]) -> str:
    return ", ".join(ids[:10]) + (f" and {len(ids) - 10} more" if len(ids) > 10 else "")


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.1%}"


def _num(x: Any) -> str:
    if isinstance(x, float):
        return f"{x:,.4f}" if x < 10 else f"{x:,.1f}"
    return str(x)


def markdown(summary: dict, log: str) -> str:
    runs, replies, usage = summary["runs"], summary["replies"], summary["usage"]
    out = [f"# Baseline log: {log}", ""]
    out.append(f"{summary['records']} log records.")
    for v in summary["versions"]:
        fields = ", ".join(f"{k} `{val}`" for k, val in v["manifest"].items())
        out.append(f"- {fields}: {v['records']} records")
    if len(summary["versions"]) > 1:
        out.append("\n**The log mixes versions:** read its totals with care.")
    out += [
        "",
        "## Runs",
        "",
        f"{runs['requests']} requests for {runs['plans']} plans: {runs['answered']} answered; "
        f"handed to the advisor: {_counts(runs['handed_to_advisor'])}; refused: "
        f"{_counts(runs['refused'])}; with no final output: "
        f"{_ids(runs['incomplete']) or 'none'}; run more than once: "
        f"{_ids(runs['run_more_than_once']) or 'none'}.",
        "",
        "## Replies",
        "",
        f"{replies['attempts']} wordings. Sent: {replies['sent'].get('model', 0)} the model's, "
        f"{replies['sent'].get('code_written', 0)} the code-written reply (because: "
        f"{_counts(replies['code_written_because'])}).",
        "",
        f"Of the {replies['worded']} wordings the guard read (no failed call, not declined): "
        f"strict pass {replies['strict_passed']} ({_pct(replies['strict_rate'])}), lenient pass "
        f"{replies['lenient_passed']} ({_pct(replies['lenient_rate'])}). Blocked only by the "
        f"strict decision: {len(replies['blocked_only_by_strict'])}"
        + (
            f" ({_ids(replies['blocked_only_by_strict'])})"
            if replies["blocked_only_by_strict"]
            else ""
        )
        + ".",
        "",
        f"Stop reasons: {_counts(replies['stop_reasons'])}"
        + (
            f" (refusal categories: {_counts(replies['refusal_categories'])})"
            if replies.get("refusal_categories")
            else ""
        )
        + ". Failed calls: "
        f"{_counts(replies['errors'])}. Code-written replies the guard blocked: "
        f"{_ids(replies['code_written_reply_failed']) or 'none'}.",
        "",
        f"Superseded attempts (on plans run again; counted in Usage only): "
        f"{replies['superseded']['attempts']}"
        + (
            f" on {_ids(replies['superseded']['plans'])} (because: "
            f"{_counts(replies['superseded']['because'])})"
            if replies["superseded"]["attempts"]
            else ""
        )
        + ".",
        "",
        "## Failed checks",
        "",
        "| Check | Blocked (strict) | Blocked (lenient) | Share of wordings |",
        "| --- | --- | --- | --- |",
    ]
    for name, c in summary["checks"].items():
        out.append(f"| {name} | {c['strict']} | {c['lenient']} | {_pct(c['share'])} |")
    if not summary["checks"]:
        out.append("| (none) | 0 | 0 | |")
    out += ["", "## What each check found", ""]
    for name, kinds in summary["found"].items():
        out += [
            f"### {name}",
            "",
            "| Kind | Items | Wordings | Examples |",
            "| --- | --- | --- | --- |",
        ]
        for k in kinds[:TOP]:
            kind = ", ".join(f"{f}={v}" for f, v in k["kind"].items()) or "(no detail)"
            examples = ", ".join(k["examples"])
            out.append(f"| {_cell(kind)} | {k['items']} | {k['wordings']} | {_cell(examples)} |")
        if len(kinds) > TOP:
            out.append(f"| ... {len(kinds) - TOP} more kinds in the JSON | | | |")
        out.append("")
    out += [
        "## Weaknesses",
        "",
        "| Weakness (status in the packet) | Wordings | Named in a failure | By check |",
        "| --- | --- | --- | --- |",
    ]
    for key, c in summary["weaknesses"].items():
        by = ", ".join(
            f"{n} {v}" for n, v in c.items() if n not in ("wordings", "named_in_a_failure")
        )
        out.append(f"| {_cell(key)} | {c['wordings']} | {c['named_in_a_failure']} | {by} |")
    out += [
        "",
        "## By spec",
        "",
        "| Spec | Wordings | Strict pass | Lenient pass |",
        "| --- | --- | --- | --- |",
    ]
    for spec, c in summary["specs"].items():
        out.append(
            f"| {_cell(spec)} | {c['worded']} | {_pct(c['strict_rate'])} "
            f"| {_pct(c['lenient_rate'])} |"
        )
    out += [
        "",
        "## Usage",
        "",
        "Every attempt, superseded ones included.",
        "",
        "| Measure | Attempts | Total | Median | Max |",
        "| --- | --- | --- | --- | --- |",
    ]
    for name, m in usage.items():
        if m is None:
            out.append(f"| {name} | 0 | | | |")
        else:
            cells = (m["n"], _num(m["total"]), _num(m["median"]), _num(m["max"]))
            out.append(f"| {name} | " + " | ".join(str(c) for c in cells) + " |")
    if "reguard" in summary:
        r = summary["reguard"]
        out += [
            "",
            "## Today's guard on the logged wordings",
            "",
            f"Guard {r['policy_version']} (logged: {', '.join(r['logged_policy_versions'])}) on "
            f"{r['wordings']} wordings: {len(r['changed'])} decisions changed, "
            f"{r['now_passing']} now pass, {r['now_blocked']} now blocked.",
        ]
        for c in r["changed"][:20]:
            out.append(f"- {c['plan_id']}: {c['logged']} -> {c['now']}")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    from analyst_agent.logs import read_log

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("log", type=Path, help="a JSON-lines log")
    parser.add_argument("--reguard", action="store_true", help="run today's guard again")
    args = parser.parse_args(argv)
    summary = summarize(read_log(args.log), reguard=args.reguard)
    text = markdown(summary, str(args.log))
    stem = args.log.with_suffix("")
    Path(f"{stem}.report.json").write_text(json.dumps(summary, indent=1, default=str) + "\n")
    Path(f"{stem}.report.md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
