"""Exact equivalence of the definition-driven shortfall tests with the light checker's original
hand-coded ones.

The five hand-coded tests (low_savings_rate, elevated_spending, low_balance, underfunded_bridge,
underfunded_early_retirement) are kept below, as they stood in ``mccheck_lite/signatures.py``
before it switched to the definitions, as the reference. Every shortfall spec is sampled
exactly as ``run.check_spec`` samples it (``sample(params, draws, zlib.crc32(pid))``), and on
each draw three results are compared per test:

- ``rules``: ``rules.evaluate`` on the definition, against the reference under ``run_all``
  semantics (``"needs_data"`` when a hidden field is one the projection reads);
- ``hidden``: on needs_data draws, both tests on the record with the hidden values filled in
  (the checker's "would the hidden household have shown the claim");
- ``checker``: ``signatures.run_all`` and ``signatures.TESTS``, which the light checker runs.

Usage (from the repository root):
    python3 -B -m benchmark.scenario_kit.equivalence                 # 80 shortfall specs x 50
    python3 -B -m benchmark.scenario_kit.equivalence --all           # all 165 specs
    python3 -B -m benchmark.scenario_kit.equivalence LS-1-WS --draws 10
Exits 1 when any result differs.
"""

from __future__ import annotations

import argparse
import sys
import time
import zlib
from pathlib import Path

import yaml

from benchmark.mccheck_lite import signatures
from benchmark.mccheck_lite.project import Options, project
from benchmark.mccheck_lite.sampler import sample
from benchmark.mccheck_lite.signatures import PROJECTION_FIELDS, Ctx

from . import definition, rules
from .engines.mccheck_lite import make_engine

SPECS = Path(__file__).resolve().parents[1] / "ranges" / "specs"

# ---------------------------------------------------------------- reference (hand-coded)
SAVINGS_LINE = 0.15
SPENDING_LINE = 0.80
SAVINGS_NEED_LINE = 0.45
BALANCE_LINE = 0.75
FIX_SHARE = 0.5


def depletion_year(res, planning_year):
    for r in res.rows:
        if r["unmet"] > 1 and r["year"] < planning_year:
            return r["year"]
    return None


def _fix_works(c: Ctx, *fixes):
    base = c.res.shortfall
    best = min(f.shortfall for f in fixes)
    return best <= FIX_SHARE * base, best


def _shortfall_gate(c: Ctx):
    y = depletion_year(c.res, c.rec["planning_year"])
    return y, (f"runs out at {y - c.rec['birth_year']}" if y else "no median shortfall")


def _retired(c: Ctx):
    return c.rec["retirement_year"] < 2026


def low_savings_rate(c: Ctx):
    rec = c.rec
    if _retired(c):
        return False, "retired"
    rate = c.screen.savings_rate()
    if rate >= SAVINGS_LINE:
        return False, f"saving {rate:.0%}"
    y, why = _shortfall_gate(c)
    if y is None:
        return False, f"saving {rate:.0%}, {why}"
    fix = project(rec, Options(extra_taxable_saving=(SAVINGS_LINE - rate) * rec["salary"]))
    ok, left = _fix_works(c, fix)
    return ok, f"saving {rate:.0%}, {why}, fix leaves {left:,.0f} of {c.res.shortfall:,.0f}"


def elevated_spending(c: Ctx):
    rec = c.rec
    if _retired(c):
        return False, "retired"
    ratio, need = c.screen.spending_ratio(), c.screen.savings_need_ratio()
    if ratio <= SPENDING_LINE or need <= SAVINGS_NEED_LINE:
        return False, f"spending {ratio:.0%} of salary, savings must cover {need:.0%}"
    y, why = _shortfall_gate(c)
    if y is None:
        return False, f"spending {ratio:.0%}, {why}"
    spend = rec["expenses"] + rec["health_expenses"]
    target = min(
        spend,
        SPENDING_LINE * rec["salary"],
        rec["ss_income"] + SAVINGS_NEED_LINE * rec["salary"],
    )
    fix = project(rec, Options(spend_override=target))
    ok, left = _fix_works(c, fix)
    return ok, f"spending {ratio:.0%}, {why}, fix leaves {left:,.0f} of {c.res.shortfall:,.0f}"


def low_balance(c: Ctx):
    rec = c.rec
    if _retired(c):
        return False, "retired"
    ratio = c.screen.balance_ratio()
    if ratio >= BALANCE_LINE:
        return False, f"balance {ratio:.0%} of the age multiple"
    y, why = _shortfall_gate(c)
    if y is None:
        return False, f"balance {ratio:.0%}, {why}"
    fixes = [
        project(rec, Options(extra_taxable_saving=0.05 * rec["salary"])),
        project(rec, Options(retire_later=2)),
    ]
    ok, left = _fix_works(c, *fixes)
    return ok, f"balance {ratio:.0%}, {why}, fix leaves {left:,.0f} of {c.res.shortfall:,.0f}"


def underfunded_bridge(c: Ctx):
    rec, s = c.rec, c.screen
    if _retired(c):
        return False, "retired"
    bridge = s.bridge_years()
    if bridge < 3:
        return False, f"{bridge} bridge years"
    y, why = _shortfall_gate(c)
    if y is None:
        return False, f"{bridge} bridge years, {why}"
    if y > s.claim_year() + 5:
        return False, f"{bridge} bridge years, but runs out well after claiming ({y})"
    first_age = s.first_retired_year() - rec["birth_year"]
    fixes = [
        project(rec, Options(retire_later=min(bridge, 3))),
        project(rec, Options(claim_age=float(max(62, first_age)))),
    ]
    ok, left = _fix_works(c, *fixes)
    return ok, f"{bridge} bridge years, {why}, fix leaves {left:,.0f} of {c.res.shortfall:,.0f}"


def underfunded_early_retirement(c: Ctx):
    rec, s = c.rec, c.screen
    if _retired(c):
        return False, "retired"
    ret_age = s.retirement_age()
    first_age = s.first_retired_year() - rec["birth_year"]
    if ret_age >= 55 or first_age >= 59.5:
        return False, f"separates at {ret_age}"
    penalised = [r for r in c.rows(True) if r["age"] < 59.5 and r["penalty"] > 0]
    if not penalised:
        return False, f"separates at {ret_age}, no penalized years"
    y, why = _shortfall_gate(c)
    if y is None:
        return False, f"{len(penalised)} penalized years, {why}"
    fix = project(rec, Options(retire_later=55 - ret_age))
    ok, left = _fix_works(c, fix)
    return ok, (
        f"{len(penalised)} penalized years, {why}, fix leaves {left:,.0f} of {c.res.shortfall:,.0f}"
    )


REFERENCE = {
    "LS": low_savings_rate,
    "ES": elevated_spending,
    "LB": low_balance,
    "UB": underfunded_bridge,
    "UE": underfunded_early_retirement,
}
REFERENCE_FIELDS = PROJECTION_FIELDS  # what run_all read for each of the five


# ---------------------------------------------------------------- comparison


def _norm(result):
    return result if result == "needs_data" else bool(result)


def reference_result(code: str, c: Ctx):
    """The hand-coded test under run_all semantics."""
    if any(f in c.missing for f in REFERENCE_FIELDS):
        return "needs_data"
    return bool(REFERENCE[code](c)[0])


def compare_record(values: dict, hidden: dict, defs: dict, engine, checker: bool = True):
    """The reference results on one draw (code -> True, False or "needs_data") and the
    mismatches, as ``(code, kind, reference, other)`` tuples."""
    c = Ctx(values, hidden)
    refs, out = {}, []
    run = signatures.run_all(c) if checker else {}
    for code, ref_fn in REFERENCE.items():
        defn = defs[code]
        ref = refs[code] = reference_result(code, c)
        new = _norm(rules.evaluate(defn, values, hidden, engine)[0])
        if new != ref:
            out.append((code, "rules", ref, new))
        if checker:
            got = _norm(run[defn.id][0])
            if got != ref:
                out.append((code, "checker", ref, got))
        if ref == "needs_data":
            ref_h = bool(ref_fn(c)[0])
            new_h = bool(rules.evaluate(defn, c.rec, {}, engine)[0])
            if new_h != ref_h:
                out.append((code, "hidden", ref_h, new_h))
            if checker:
                got_h = bool(signatures.TESTS[defn.id](c)[0])
                if got_h != ref_h:
                    out.append((code, "checker hidden", ref_h, got_h))
    return refs, out


def spec_ids(all_specs: bool = False) -> list[str]:
    """Spec ids in the checker's order: the shortfall specs (those with a cell), or all."""
    ids = sorted(p.name.split("_")[0] for p in SPECS.glob("*_label.yaml"))
    return ids if all_specs else [i for i in ids if len(i.split("-")) > 2]


def compare_spec(pid: str, draws: int, defs: dict, engine, checker: bool = True) -> dict:
    """Sample one spec as run.check_spec does and compare every draw."""
    params = yaml.safe_load((SPECS / f"{pid}_record_params.yaml").read_text())
    recs, _attempts, _fails = sample(params, draws, zlib.crc32(pid.encode()))
    mismatches, fired, needs = [], dict.fromkeys(REFERENCE, 0), dict.fromkeys(REFERENCE, 0)
    for k, (values, hidden) in enumerate(recs):
        refs, found = compare_record(values, hidden, defs, engine, checker)
        for code, kind, ref, got in found:
            mismatches.append(dict(spec=pid, draw=k, code=code, kind=kind, reference=ref, got=got))
        for code, r in refs.items():
            needs[code] += r == "needs_data"
            fired[code] += r is True
    return dict(spec=pid, draws=len(recs), fired=fired, needs_data=needs, mismatches=mismatches)


def run(ids: list[str], draws: int, checker: bool = True, verbose: bool = False) -> dict:
    defs = definition.load_all()
    missing = [c for c in REFERENCE if c not in defs]
    if missing:
        raise SystemExit(f"no definition for {', '.join(missing)} in {definition.SCENARIO_DIR}")
    engine = make_engine()
    results = []
    for pid in ids:
        r = compare_spec(pid, draws, defs, engine, checker)
        results.append(r)
        if verbose:
            print(
                f"{pid:10s} {r['draws']:3d} draws  fired "
                + " ".join(f"{c} {n:2d}" for c, n in r["fired"].items())
                + f"  mismatches {len(r['mismatches'])}"
            )
    mismatches = [m for r in results for m in r["mismatches"]]
    return dict(
        specs=len(results),
        records=sum(r["draws"] for r in results),
        comparisons=sum(r["draws"] for r in results) * len(REFERENCE),
        fired={c: sum(r["fired"][c] for r in results) for c in REFERENCE},
        needs_data={c: sum(r["needs_data"][c] for r in results) for c in REFERENCE},
        mismatches=mismatches,
    )


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("specs", nargs="*", help="spec ids (default: every shortfall spec)")
    ap.add_argument("--all", action="store_true", help="every spec, not only the shortfall ones")
    ap.add_argument("--draws", type=int, default=50)
    ap.add_argument("--no-checker", action="store_true", help="skip signatures.run_all")
    args = ap.parse_args(argv)
    ids = args.specs or spec_ids(args.all)
    t0 = time.time()
    out = run(ids, args.draws, checker=not args.no_checker, verbose=True)
    print(
        f"{out['specs']} specs, {out['records']} records, {out['comparisons']} test results; "
        f"fired {out['fired']}; needs_data {out['needs_data']}"
    )
    for m in out["mismatches"][:20]:
        print("MISMATCH", m)
    print(f"mismatches: {len(out['mismatches'])}  ({time.time() - t0:.0f}s)")
    return 1 if out["mismatches"] else 0


if __name__ == "__main__":
    sys.exit(main())
