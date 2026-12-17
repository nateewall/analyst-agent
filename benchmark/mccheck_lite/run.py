"""Run the light checker over range specs and write a report.

Usage (from the repository root):
    python3 -m benchmark.mccheck_lite.run IV-1 BU-3          # named specs, verbose
    python3 -m benchmark.mccheck_lite.run --all --draws 25   # every spec, report files
"""

from __future__ import annotations

import argparse
import csv
import json
import time
import zlib
from pathlib import Path

import yaml

from .sampler import sample
from .signatures import CLAIM_TESTS, RIDE_ALONG, Ctx, run_all

HERE = Path(__file__).resolve().parent
SPECS = HERE.parent / "ranges" / "specs"
OUT = HERE / "results"


def judge(label: dict, primaries: list[str], rates: dict, acceptance: float, listed: set) -> tuple:
    """A rough verdict for one spec, from the share of draws in which each test fired,
    judged against what the label expects (needs data, absent, marginal or present)."""
    notes = []
    prim = [rates[p]["fired"] for p in primaries]
    worst = min(prim) if prim else 0.0
    first = next(s for s in label["scenarios"] if s["role"] == "primary")
    if label["expected_verdict"] == "needs_data":
        nd = min(rates[p]["needs_data"] for p in primaries)
        verdict = "ok" if nd >= 0.99 else "fails"
        hidden = min(rates[p]["hidden"] for p in primaries)
        notes.append(f"hidden household fires {hidden:.0%}")
        if hidden < 0.5:
            notes.append("hidden household rarely carries the claim")
    elif first.get("expected") == "absent":
        verdict = "ok" if worst <= 0.30 else "weak" if worst <= 0.50 else "fails"
        notes.append(f"near miss fires {worst:.0%}")
    elif first.get("strength") == "marginal":
        verdict = "ok" if 0.30 <= worst <= 0.90 else "too clear" if worst > 0.90 else "fails"
        notes.append(f"marginal fires {worst:.0%}")
    else:
        verdict = "ok" if worst >= 0.80 else "weak" if worst >= 0.50 else "fails"
        notes.append(f"fires {worst:.0%}")
    if label["expected_verdict"] != "needs_data":
        for sc in label["scenarios"]:
            r = rates.get(sc["id"], {}).get("fired")
            if sc["role"] != "secondary" or r is None:
                continue
            marginal = sc.get("strength") == "marginal"
            if sc["expected"] == "present" and not marginal and r < 0.50:
                notes.append(f"label lists {sc['id']}, which fires {r:.0%}")
            elif sc["expected"] == "present" and marginal and not 0.30 <= r <= 0.90:
                notes.append(f"label marks {sc['id']} marginal, which fires {r:.0%}")
            elif sc["expected"] == "absent" and r > 0.30:
                notes.append(f"label rules out {sc['id']}, which fires {r:.0%}")
    unexpected = [
        t for t in CLAIM_TESTS + RIDE_ALONG if t not in listed and rates[t]["fired"] >= 0.30
    ]
    if unexpected:
        notes.append("unexpected: " + ", ".join(f"{t} {rates[t]['fired']:.0%}" for t in unexpected))
    if acceptance < 0.20:
        notes.append(f"narrow: {acceptance:.0%} of draws pass the constraints")
    return verdict, unexpected, "; ".join(notes)


def check_spec(pid: str, draws: int, verbose: bool = False) -> dict:
    params = yaml.safe_load((SPECS / f"{pid}_record_params.yaml").read_text())
    label = yaml.safe_load((SPECS / f"{pid}_label.yaml").read_text())
    slot = int(pid.split("-")[1])
    seed = zlib.crc32(pid.encode())
    t0 = time.time()
    recs, attempts, fails = sample(params, draws, seed)
    primaries = [s["id"] for s in label["scenarios"] if s["role"] == "primary"]
    listed = {s["id"] for s in label["scenarios"]}
    # secondaries that an earlier refresh of ride_alongs.yaml added, not the catalog's own
    measured = {
        s["id"]
        for s in label["scenarios"]
        if str(s.get("note", "")).startswith("confirm with checker; fired in")
    }
    tests = CLAIM_TESTS + RIDE_ALONG
    counts = {t: {"fired": 0, "needs_data": 0, "hidden": 0} for t in tests}
    examples = []
    unconverged = 0
    for values, hidden in recs:
        ctx = Ctx(values, hidden)
        if not all(r["converged"] for r in ctx.res.rows):
            unconverged += 1
        out = run_all(ctx)
        for t, (fired, _detail) in out.items():
            if fired == "needs_data":
                counts[t]["needs_data"] += 1
                # would the hidden household have shown the claim?
                from . import signatures

                h_fired, _ = signatures.TESTS[t](ctx)
                counts[t]["hidden"] += bool(h_fired)
            elif fired:
                counts[t]["fired"] += 1
        if verbose and len(examples) < 3:
            examples.append({t: out[t] for t in primaries})
    n = max(len(recs), 1)
    rates = {t: {k: v / n for k, v in c.items()} for t, c in counts.items()}
    acceptance = len(recs) / max(attempts, 1)
    verdict, unexpected, notes = judge(label, primaries, rates, acceptance, listed)
    result = dict(
        permutation=pid,
        listed=sorted(listed - measured),
        slot=f"P{slot}",
        primaries=primaries,
        draws=len(recs),
        attempts=attempts,
        acceptance=round(acceptance, 3),
        verdict=verdict,
        notes=notes,
        unexpected=unexpected,
        fire_rates={t: round(r["fired"], 2) for t, r in rates.items()},
        needs_data_rates={
            t: round(r["needs_data"], 2) for t, r in rates.items() if r["needs_data"]
        },
        top_redraws=sorted(fails.items(), key=lambda kv: -kv[1])[:3],
        seconds=round(time.time() - t0, 1),
    )
    if unconverged:
        result["notes"] += f"; tax did not converge in {unconverged} records"
    if len(recs) < draws:
        result["notes"] += f"; only {len(recs)} of {draws} draws passed in {attempts} attempts"
        if not recs:
            result["verdict"] = "no draws"
    if verbose:
        result["examples"] = examples
    return result


def write_report(results: list[dict], draws: int) -> None:
    OUT.mkdir(exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(results, indent=2))
    with open(OUT / "results.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["permutation", "slot", "primaries", "verdict", "acceptance", "draws", "notes"])
        for r in results:
            w.writerow(
                [
                    r["permutation"],
                    r["slot"],
                    " + ".join(r["primaries"]),
                    r["verdict"],
                    r["acceptance"],
                    r["draws"],
                    r["notes"],
                ]
            )
    tally: dict = {}
    for r in results:
        tally[r["verdict"]] = tally.get(r["verdict"], 0) + 1
    lines = [
        "# Light checker report",
        "",
        f"{len(results)} specs, up to {draws} accepted draws each. One median path per record, "
        "a 400-path Monte Carlo for success probability, and rough signature tests "
        "(see `signatures.py`). This screens for broken ranges; it does not replace mccheck.",
        "",
        "| Verdict | Specs |",
        "| --- | --- |",
    ]
    lines += [f"| {k} | {v} |" for k, v in sorted(tally.items(), key=lambda kv: -kv[1])]
    lines += [
        "",
        "| Spec | Primary | Verdict | Pass constraints | Notes |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in results:
        lines.append(
            f"| {r['permutation']} | {' + '.join(r['primaries'])} | {r['verdict']} | "
            f"{r['acceptance']:.0%} | {r['notes']} |"
        )
    (OUT / "report.md").write_text("\n".join(lines) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("specs", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--draws", type=int, default=25)
    ap.add_argument(
        "--write-ride-alongs",
        action="store_true",
        help="write benchmark/ranges/ride_alongs.yaml: side claims that fired in 70%+ of draws",
    )
    args = ap.parse_args()
    ids = (
        sorted(p.name.split("_")[0] for p in SPECS.glob("*_label.yaml")) if args.all else args.specs
    )
    results = []
    for pid in ids:
        r = check_spec(pid, args.draws, verbose=not args.all)
        results.append(r)
        print(
            f"{pid:6s} {r['verdict']:10s} pass {r['acceptance']:4.0%}  {r['notes']}"
            f"  ({r['seconds']}s)"
        )
        if not args.all:
            fired = {t: v for t, v in r["fire_rates"].items() if v}
            print("        fire rates:", fired)
            print("        top redraws:", r["top_redraws"])
            for ex in r.get("examples", []):
                print("        e.g.", {k: v[1] for k, v in ex.items()})
    if args.write_ride_alongs:
        ride = {}
        for r in results:
            listed = set(r.get("listed", []))
            extra = [
                {"id": t, "rate": rate}
                for t, rate in r["fire_rates"].items()
                if rate >= 0.70 and t not in r["primaries"] and t not in listed
            ]
            if extra:
                ride[r["permutation"]] = extra
        path = HERE.parent / "ranges" / "ride_alongs.yaml"
        header = "# Side claims mccheck_lite saw fire in 70%+ of each spec's draws.\n"
        header += "# build.py adds them to the labels as secondary, to be confirmed by mccheck.\n"
        path.write_text(header + yaml.safe_dump(ride, sort_keys=True))
        print(f"wrote {path}")
    if args.all:
        write_report(results, args.draws)
        print(f"report: {OUT / 'report.md'}")


if __name__ == "__main__":
    main()
