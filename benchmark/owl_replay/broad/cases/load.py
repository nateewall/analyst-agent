"""Load a broad-run case in one call.

    import sys; sys.path.insert(0, ".../replay_scope/broad/cases")
    import load
    doc = load.get_doc("BU-1_r0")          # PlanDocument (schema owl-case-1)
    ids = load.case_ids()                   # the cases the replay can run (status "ok")
    s = load.setup("BU-1_r0")               # rules_hsa/cases.Setup for this case (settles in Owl)

Record cases are rebuilt from the record values stored in manifest.json through convert.py and
checked against the stored document body, so a change to the converter cannot pass unnoticed.
vcases cases come from perf/damping/verify/vcases.CASES, as the prototype builds them.

The manifest's Owl results were computed with plans starting in 2026. Owl plans start in the
current calendar year and the record cases carry absolute birth years, so from 2027 on every
age would shift by one year; get_doc refuses then unless allow_other_year=True.
"""

from __future__ import annotations

import json
import os
from datetime import date
from functools import cache

import catalog  # noqa: F401  sets sys.path and ANALYST_AGENT_ENGINES
import convert

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(HERE, "manifest.json")


@cache
def manifest() -> dict:
    with open(MANIFEST) as f:
        return json.load(f)


def entries() -> dict[str, dict]:
    return {e["id"]: e for e in manifest()["cases"]}


def case_ids(status: str | None = "ok", source: str | None = None) -> list[str]:
    """Case ids by status ("ok": built, solved and accepted by the replay; None: all)."""
    return [e["id"] for e in manifest()["cases"]
            if (status is None or e["status"] == status) and (source is None or e["source_kind"] == source)]


def get_doc(case_id: str, *, allow_other_year: bool = False):
    """The PlanDocument for a case id in manifest.json."""
    m = manifest()
    year = date.today().year
    if year != m["plan_start_year"] and not allow_other_year:
        raise RuntimeError(
            f"manifest.json was built for plans starting in {m['plan_start_year']}; Owl would start "
            f"this plan in {year}, shifting every age by {year - m['plan_start_year']} year(s)")
    e = entries()[case_id]
    build = e["build"]
    if build["kind"] == "record":
        doc, _ = convert.record_to_doc(e["record"], case_id, xmax_k=build["max_roth_conversion_k"],
                                       plan_year=m["plan_start_year"])
        stored = build["document_body"]
        if json.loads(json.dumps(doc.body)) != stored:
            raise RuntimeError(f"{case_id}: convert.py no longer reproduces the stored document")
        return doc
    if build["kind"] == "vcases":
        import vcases

        return vcases.CASES[build["name"]]()
    raise KeyError(f"{case_id}: no document ({build['kind']})")


def setup(case_id: str):
    """The replay prototype's Setup (replay_scope/rules_hsa/cases.py) for this case: settles the
    optimized plan and solves the base plan with Owl, exactly as the prototype does. Registers the
    document under the case id in vcases.CASES for this process only (no file is changed)."""
    import sys

    sys.path.insert(0, os.path.join(catalog.SCR, "replay_scope", "rules_hsa"))
    import cases as rcases

    doc = get_doc(case_id)
    rcases.vcases.CASES[case_id] = lambda: doc
    return rcases.Setup(case_id)
