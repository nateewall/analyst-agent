"""The spending need of every MVP1 record, as the Owl optimizer resolves it.

For each record: the need as the client states it (expenses plus health), the need Owl
is asked to fund (less Medicare's base premiums, which Owl adds itself), whether Owl
funds it at average returns, and if not, the most it can fund and that share of the
need. Writes ``need_table.json`` and ``need_table.md`` next to this file.

    uv run --group owl python -m benchmark.mvp1.need_table [--draws 8] [--workers 4]
    uv run python -m benchmark.mvp1.need_table --markdown-only   # rewrite the .md only

The optimizer solves under the base assumptions only (no simulated paths), so this
spends no model tokens and takes a few minutes.
"""

from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import records
from .convert import ConvertRefused, record_to_plan
from .replay_table import _versions_line, engine_versions

HERE = Path(__file__).resolve().parent


def _one(rid: str) -> dict:
    from analyst_agent.config import Settings
    from analyst_agent.engines import CannotRepresent
    from analyst_agent.engines.owl import owl_engines

    engines = owl_engines(Settings())
    spec, _ = records.split_id(rid)
    rec = records.record(rid)
    row: dict = {"record_id": rid, "spec": spec, "filing_status": rec["filing_status"]}
    try:
        converted = record_to_plan(rec, rid, spec=spec)
    except ConvertRefused as error:
        return row | {"status": "refused", "error": str(error)}
    source = converted.plan.body["source"]
    row |= {"need_record": source["need_record"], "need_owl": converted.mapping["net_spending"]}
    started = time.monotonic()
    try:
        result = engines.optimizer.optimize(converted.plan, "s1")
    except CannotRepresent as error:
        return row | {"status": "owl_failed", "error": str(error)}
    need = result.need
    assert need is not None
    return row | {
        "status": "short" if need.short else "funded",
        "objective": result.objective,
        "judged_at": need.judged_at,
        "fundable": need.fundable,
        "share": None if need.fundable is None else need.fundable / need.stated,
        "note": need.note,
        "wall_s": round(time.monotonic() - started, 2),
    }


def _markdown(rows: list[dict], planning_date: str, versions: dict | None = None) -> str:
    def money(v):
        return "" if v is None else f"${v:,.0f}"

    counts: dict[str, int] = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    lines = [
        "# The spending need of each MVP1 record",
        "",
        f"Owl plans pinned to {planning_date}; base assumptions, under which the 2025 tax "
        "law has no end date (Owl's senior bonus deduction still ends after 2028); written "
        "by `benchmark/mvp1/need_table.py`." + _versions_line(versions),
        "",
        "- **Stated need:** the record's expenses plus health, a year, in 2026 dollars.",
        "- **Owl's need:** the stated need less Medicare's base premiums (Owl adds them).",
        "- **Funded:** Owl can fund its need at average returns, and both plans are judged "
        "at it. The optimized plan is the largest estate that funds it (`maxBequest`); "
        "where Owl could not settle that solve, it is the plan that spends the most "
        "(`maxSpending`), and Fundable is what that plan spends.",
        "- **Short:** Owl cannot fund its need. The optimized plan is the one that spends "
        "the most (`maxSpending`), and both plans are judged at that level, Fundable.",
        "- **Share of Owl's need:** Fundable divided by Owl's need.",
        "",
        "Counts: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())),
        "",
        "| Record | Filing | Stated need | Owl's need | Status | Plan solved for | Fundable "
        "| Share of Owl's need |",
        "|---|---|---:|---:|---|---|---:|---:|",
    ]
    for row in rows:
        share = "" if row.get("share") is None else f"{row['share']:.3f}"
        lines.append(
            f"| {row['record_id']} | {row['filing_status']} | {money(row.get('need_record'))} "
            f"| {money(row.get('need_owl'))} | {row['status']} | {row.get('objective', '')} "
            f"| {money(row.get('fundable'))} | {share} |"
        )
    # One line per distinct note, with the records it applies to.
    grouped: dict[str, list[str]] = {}
    for row in rows:
        text = row.get("note") or row.get("error")
        if text:
            grouped.setdefault(text, []).append(row["record_id"])
    if grouped:
        lines += ["", "Notes:", ""]
        for text, ids in grouped.items():
            lines.append(f"- {text} ({len(ids)}: {', '.join(ids)})")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--draws", type=int, default=8)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument(
        "--markdown-only",
        action="store_true",
        help="rewrite need_table.md from need_table.json without solving",
    )
    args = parser.parse_args(argv)
    if args.markdown_only:
        saved = json.loads((HERE / "need_table.json").read_text())
        (HERE / "need_table.md").write_text(
            _markdown(saved["rows"], saved["planning_date"], saved.get("versions"))
        )
        return 0
    from analyst_agent.config import Settings

    ids = records.record_ids(args.draws)
    with ProcessPoolExecutor(args.workers) as pool:
        rows = list(pool.map(_one, ids))
    planning_date = Settings().planning_date
    versions = engine_versions()
    (HERE / "need_table.json").write_text(
        json.dumps({"planning_date": planning_date, "versions": versions, "rows": rows}, indent=1)
        + "\n"
    )
    text = _markdown(rows, planning_date, versions)
    (HERE / "need_table.md").write_text(text)
    print(text.split("\n\n| Record")[0])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
