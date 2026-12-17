"""Default engine: an adapter over benchmark.mccheck_lite's median-path projection.

Each Fix kind maps to one ``project.Options`` field, so a fix evaluated here runs exactly the
projection the light checker's hand-coded tests run for the same change. Base evaluations
(no fix) are kept in a small LRU cache, because the harness evaluates the same record once per
scenario test.
"""

from __future__ import annotations

from collections import OrderedDict

from benchmark.mccheck_lite import project as P

from ..engine import CannotRepresent, Evaluation, Fix

NAME = "mccheck_lite"
VERSION = "1"  # bump when a change to the projection changes its results

# Fields project() reads with no fallback; spouse_birth_year is also needed when married.
_NEEDED = (
    "balance_hsa",
    "balance_pre",
    "balance_roth",
    "balance_taxable",
    "birth_year",
    "contribution_hsa",
    "contribution_pre",
    "contribution_roth",
    "contributions_taxable",
    "expenses",
    "filing_status",
    "health_expenses",
    "match_percent",
    "planning_year",
    "profit_share_percent",
    "retirement_year",
    "salary",
    "salary_inflation_adjusted",
    "ss_age",
    "ss_income",
    "state",
    "target_asset_mix",
)


def make_engine() -> MccheckLiteEngine:
    """Factory named by the default ``SCENARIO_KIT_ENGINE`` import string."""
    return MccheckLiteEngine()


class MccheckLiteEngine:
    name = NAME
    version = VERSION

    def __init__(self, cache_size: int = 256):
        # Imported here rather than at module level: signatures may itself load scenario
        # definitions that run through this engine.
        from benchmark.mccheck_lite import signatures

        self.fields_read = frozenset(signatures.PROJECTION_FIELDS)
        self._depletion_year = signatures.depletion_year
        self._cache_size = cache_size
        self._cache: OrderedDict = OrderedDict()  # record key -> [Result, Evaluation, success]

    def options(self, record: dict, fix: Fix | None) -> P.Options:
        """The projection options that apply ``fix`` to ``record``. Raises CannotRepresent for
        a fix this engine lacks or cannot apply (``evaluate`` checks the record first)."""
        if fix is None:
            return P.Options()
        kind, amount = fix.kind, fix.amount
        if kind == "extra_taxable_saving":
            return P.Options(extra_taxable_saving=amount)
        if kind == "retire_later":
            years = round(amount)
            if abs(amount - years) > 1e-9:
                raise CannotRepresent(f"retire_later takes whole years, got {amount}")
            return P.Options(retire_later=int(years))
        if kind == "spend_override":
            return P.Options(spend_override=amount)
        if kind == "claim_age":
            return P.Options(claim_age=float(amount))
        if kind == "extra_pretax_deferral":
            return P.Options(extra_pretax_deferral=amount)
        if kind == "switch_to_roth":
            return P.Options(switch_to_roth=True)
        if kind == "annuity_income":
            year, last = fix.year, record.get("planning_year")
            if last is None:
                raise CannotRepresent(f"{NAME} cannot project a record without planning_year")
            if year is None or year != round(year) or not 2026 <= year <= last:
                raise CannotRepresent(
                    f"annuity_income needs a whole purchase year in 2026..{last}, got {year}"
                )
            return P.Options(annuity_income=amount, annuity_year=int(year))
        raise CannotRepresent(f"{NAME} cannot apply fix kind {kind!r}")

    def evaluate(self, record: dict, fix: Fix | None = None) -> Evaluation:
        if fix is None:
            return self._base(record)[1]
        _check_record(record)
        opt = self.options(record, fix)
        return self._evaluation(record, P.project(record, opt))

    def success_probability(self, record: dict) -> float:
        entry = self._base(record)
        if entry[2] is None:
            entry[2] = P.success_probability(entry[0])
        return entry[2]

    def _evaluation(self, record: dict, res: P.Result) -> Evaluation:
        return Evaluation(
            rows=res.rows,
            shortfall=res.shortfall,
            depletion_year=self._depletion_year(res, record["planning_year"]),
            end_balances=dict(res.end_balances),
            engine=f"{NAME} {VERSION}",
        )

    def _base(self, record: dict) -> list:
        """The cache entry [Result, Evaluation, success or None] for the record with no fix."""
        key = _key(record)
        entry = self._cache.get(key) if key is not None else None
        if entry is not None:
            self._cache.move_to_end(key)
            return entry
        _check_record(record)
        res = P.project(record)
        entry = [res, self._evaluation(record, res), None]
        if key is not None and self._cache_size > 0:
            self._cache[key] = entry
            while len(self._cache) > self._cache_size:
                self._cache.popitem(last=False)
        return entry


def _key(record: dict):
    """A hashable snapshot of the record's items (value types included, so 1 and 1.0 differ),
    or None when a value cannot be hashed."""
    key = tuple(sorted((k, type(v).__name__, v) for k, v in record.items()))
    try:
        hash(key)
    except TypeError:
        return None
    return key


def _check_record(record: dict) -> None:
    missing = [f for f in _NEEDED if record.get(f) is None]
    if record.get("filing_status") == "married" and record.get("spouse_birth_year") is None:
        missing.append("spouse_birth_year")
    if (
        record.get("original_owner_birth_year") is not None
        and record.get("original_owner_deceased_year") is None
    ):
        missing.append("original_owner_deceased_year")
    if missing:
        raise CannotRepresent(f"{NAME} cannot project a record without " + ", ".join(missing))
