"""(audit round 1) Probe setups outside the pilot: married code paths the IV-1 pilot never exercises.

All 8 IV-1 records draw states with no income tax (TX, TN, FL, NV, WA), both spouses are under 65 in 2026, and
nobody has claimed Social Security. So the pilot never checks, for a couple:
- the state income tax path (per-filer brackets, deductions and credits, the per-person retirement exclusion,
  a state that taxes Social Security): IV-5 draws one record in each of its states, NY, MN, CA, NJ, OR, and
  IV-5_r2 also runs as the survivor arm S2 (single state filing from n_d);
- Social Security already in payment and Medicare from year 0 (no MAGI look-back): BU-4_r0 (both born 1956);
- option-B gap years with p1 already claimed in year 0: BU-4_r1;
- an SR record: SR-3_r1 (funded ratio 0.79, p1 65 in 2026) and SR-5_r3 (MN, funded ratio 1.95: likely
  owl_failed; its maxSpending probe is recorded).
These are setups only (no grid cell): Owl solves under the CPU lock with the date pinned, through
run_married.solve_case (cases.load_run_setup in build mode), so the setup cache files are the normal ones
(rules/out/setup_cache/<id>.pkl, the key the full married grid will use). Checks E2, E3, E4, E7 and E11 run on
them with --probe.

Writes cases/manifest_probe.json (entries with "probe": true; read by load.py as a third manifest) and
cases/out_probe/<id>.json. Resumable: a case with a final result is skipped unless --force.
usage: run_probe.py [--force]
"""

from __future__ import annotations

import json
import os
import sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_married as rm  # noqa: E402  (sets sys.path for run/ and rules/)

import catalog  # noqa: E402
import catalog_married as cm  # noqa: E402
import convert_married as cv  # noqa: E402
import grid  # noqa: E402

PROBES = (
    ("IV-5_r0", "M1", "NY: brackets and the $20k exclusion fixed in statute, per person from 59 1/2; s = 0.015"),
    ("IV-5_r2", "M1", "MN: a state that taxes Social Security; s = 0.327 (no option-B gap)"),
    ("IV-5_r1", "M1", "CA: no tax on Social Security, personal credits"),
    ("IV-5_r4", "M1", "NJ"),
    ("IV-5_r5", "M1", "OR: spouse 4 years younger"),
    ("IV-5_r2", "S2", "MN with the survivor arm S2: single state filing and per-filer items from n_d"),
    ("BU-4_r0", "M1", "both born 1956: Social Security in payment and Medicare from year 0, RMDs from 2029"),
    ("BU-4_r1", "M1", "p1 claimed in 2025, p2 in 2029: option-B gap years from year 0"),
    ("SR-3_r1", "M1", "SR record, funded ratio 0.79; p1 turns 65 in 2026"),
    ("SR-5_r3", "M1", "SR record in MN, funded ratio 1.95 (likely owl_failed)"),
)
MANIFEST = os.path.join(HERE, "manifest_probe.json")
OUT = os.path.join(HERE, "out_probe")


def entries() -> list[dict]:
    rows = catalog.spec_manifest()
    out = []
    for rid, arm, why in PROBES:
        spec, k = rid.rsplit("_r", 1)
        row = rows.get(spec, {})
        cid = cm.case_id(rid, arm)
        rec = cm.record_by_id(rid)
        a = cm.ARMS[arm]
        e = {"id": cid, "probe": True, "probe_reason": why, "source_kind": "married", "source": spec,
             "draw_index": int(k), "record_id": rid, "arm": arm, "arm_note": cm.ARM_NOTE[arm],
             "married_rev": rm.MARRIED_REV, "spec_claim": row.get("claim"), "spec_slot": row.get("slot"),
             "persona": row.get("persona"), "record": rec}
        try:
            doc, m = cv.record_to_doc_married(rec, cid, **a["flags"])
            e.update(build={"kind": "married_record", "flags": dict(a["flags"]),
                            "how": "convert_married.record_to_doc_married(record, id, **flags) -> PlanDocument",
                            "document_body": json.loads(json.dumps(doc.body))},
                     mapping=m, status="pending")
        except cv.ConvertRefused as err:
            e.update(build={"kind": "refused"}, status="refused", error=str(err))
        out.append(e)
    return out


def assemble(es: list[dict]) -> dict:
    import owlplanner

    cases_ = []
    for e in es:
        path = os.path.join(OUT, f"{e['id']}.json")
        if e["status"] == "pending" and os.path.exists(path):
            with open(path) as f:
                r = json.load(f)
            e = {**e, **{k: v for k, v in r.items() if k != "id"}}
        cases_.append(e)
    counts = {}
    for c in cases_:
        counts.setdefault(c["status"], 0)
        counts[c["status"]] += 1
    m = {"built": date.today().isoformat(), "plan_start_year": 2026, "owl": owlplanner.__version__,
         "married_rev": rm.MARRIED_REV, "mapping": cv.MAPPING_ID, "ss_option": cv.SS_OPTION,
         "purpose": "audit round 1: probe setups for married code paths the IV-1 pilot does not exercise "
                    "(state income tax, Social Security and Medicare in year 0, an SR record); setups and checks "
                    "only, no grid cells",
         "date_pin": grid.DATE_PIN, "counts": counts, "cases": cases_}
    with open(MANIFEST + ".tmp", "w") as f:
        json.dump(m, f, indent=1, default=catalog.jsonable)
    os.replace(MANIFEST + ".tmp", MANIFEST)
    return m


def main(argv):
    import load

    os.makedirs(OUT, exist_ok=True)
    es = entries()
    assemble(es)
    load.clear()
    sys.modules.get("married_cases_load") and sys.modules["married_cases_load"].clear()
    force = "--force" in argv
    for e in es:
        cid = e["id"]
        if e["status"] != "pending":
            continue
        path = os.path.join(OUT, f"{cid}.json")
        if os.path.exists(path) and not force:
            with open(path) as f:
                if json.load(f).get("status") in rm.FINAL:
                    continue
        try:
            r = rm.solve_case(cid)
        except Exception as err:  # noqa: BLE001  keep going; the error is the result
            import traceback

            r = {"id": cid, "status": "crashed", "error": f"{type(err).__name__}: {err}",
                 "traceback": traceback.format_exc()}
        with open(path + ".tmp", "w") as f:
            json.dump(r, f, indent=1, default=catalog.jsonable)
        os.replace(path + ".tmp", path)
        o = r.get("owl", {})
        grid.log(f"probe setup {cid:<16} {r['status']:<11} {r.get('wall_s', '-')}s "
                 f"opt={o.get('optimized', {}).get('objective_value')} "
                 f"conv={o.get('optimized', {}).get('convergence')} base={o.get('base', {}).get('objective_value')} "
                 f"probe={r.get('max_spending_probe', {}).get('share_of_need')} {r.get('error', '')[:160]}")
        assemble(es)
        load.clear()
        sys.modules.get("married_cases_load") and sys.modules["married_cases_load"].clear()
    m = assemble(es)
    print(json.dumps(m["counts"]))


if __name__ == "__main__":
    main(sys.argv[1:])
