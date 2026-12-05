"""Which range specs fit the prototype: people already in retirement, on Owl.

The prototype covers people in retirement only. A spec is in scope when every record
drawn from it:

- is retired: `retirement_year` (the last year with wages) is before 2026, the year the
  records are written in, so there are no wages or contributions from 2026 on;
- has no data gap: the prototype does not report data gaps, so a spec whose label
  expects `needs_data` (slot P8), or whose records leave a field empty, is out; and
- holds nothing Owl cannot model: Owl has no inherited-IRA account, so a record with an
  `inherited_ira_balance` is out.

The answer comes from drawing records with `mccheck_lite`'s sampler, the same draws the
benchmark would take, so it covers ranges written as expressions too.

Usage (from the repository root):
    python3 -m benchmark.ranges.retirees
"""

from __future__ import annotations

import csv
import zlib
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import yaml

from ..mccheck_lite.sampler import sample

HERE = Path(__file__).resolve().parent
SPECS = HERE / "specs"
RECORD_YEAR = 2026
DRAWS = 200
# Fields a complete record may leave empty: they are null by design when not married
# or with no inherited IRA.
NULLABLE = {"spouse_birth_year", "original_owner_birth_year", "original_owner_deceased_year"}


@dataclass(frozen=True)
class SpecScope:
    spec: str
    claim: str
    persona: str
    retirement_years: tuple[int, int] | None  # lowest and highest drawn
    inherited_ira: bool
    reason: str  # empty when in scope

    @property
    def in_scope(self) -> bool:
        return not self.reason


@cache
def _manifest() -> dict[str, dict[str, str]]:
    with (HERE / "manifest.csv").open(newline="") as handle:
        return {row["permutation"]: row for row in csv.DictReader(handle)}


def scope(spec: str, draws: int = DRAWS) -> SpecScope:
    params = yaml.safe_load((SPECS / f"{spec}_record_params.yaml").read_text())
    row = _manifest().get(spec, {})
    records, _, _ = sample(params, draws, zlib.crc32(spec.encode()))
    claim, persona = row.get("claim", "?"), row.get("persona", "?")
    if not records:
        return SpecScope(spec, claim, persona, None, False, "no record could be drawn")
    years = [int(values["retirement_year"]) for values, _ in records]
    inherited = any((values.get("inherited_ira_balance") or 0) > 0 for values, _ in records)
    empty = sorted(
        {k for values, _ in records for k, v in values.items() if v is None and k not in NULLABLE}
    )
    if max(years) >= RECORD_YEAR:
        reason = f"still working in {RECORD_YEAR} in some draws"
    elif row.get("expected_verdict") == "needs_data" or empty:
        reason = "a data gap ({}), which the prototype does not report".format(
            ", ".join(empty) or "the label expects needs_data"
        )
    elif inherited:
        reason = "holds an inherited IRA, which Owl cannot model"
    else:
        reason = ""
    return SpecScope(spec, claim, persona, (min(years), max(years)), inherited, reason)


def all_scopes(draws: int = DRAWS) -> list[SpecScope]:
    return [scope(spec, draws) for spec in sorted(_manifest())]


def retiree_specs(draws: int = DRAWS) -> list[str]:
    """The specs the prototype's benchmark set is drawn from."""
    return [s.spec for s in all_scopes(draws) if s.in_scope]


def main() -> None:
    scopes = all_scopes()
    print("| Spec | Claim | Persona | Retirement years drawn | In scope |")
    print("| --- | --- | --- | --- | --- |")
    for s in scopes:
        years = "-" if s.retirement_years is None else "{} to {}".format(*s.retirement_years)
        print(f"| {s.spec} | {s.claim} | {s.persona} | {years} | {s.reason or 'yes'} |")
    print(f"\n{sum(s.in_scope for s in scopes)} of {len(scopes)} specs are in scope.")


if __name__ == "__main__":
    main()
