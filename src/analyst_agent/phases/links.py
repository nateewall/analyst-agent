"""Links: causes code has tested on the two plans' rows, each an identity or arithmetic on
figures the comparison holds (grade ``exact``).

In each phase, in this order: ``income_parts`` (what taxable income moved by),
``bracket_from_income`` (the tax, the effective rate or the bracket moved with ordinary
income), ``pretax_balance`` (lower RMDs on a lower balance) and ``account_empty`` (a plan
draws nothing from its pre-tax account once it is empty). Over the plan:
``lifetime_parts`` and ``estate_parts``. The links on the path outcomes are in `paths`.

A link records every figure it read as a term. ``because`` is set only where the link
passed and the term it tests carries at least half of the change (`rules.carries`); an
identity that passed carries all of it.
"""

from collections.abc import Sequence

from ..contracts import Link, MeanPathEstate, Phase, PhaseChange, TaxYear
from . import rules
from .figures import pretax_runs_out

# The impacts `bracket_from_income` is tested on, each where it moved.
IMPACTS = ("total_tax", "effective_rate", "bracket")
# The balances an estate is made of, by the term each is recorded as.
ACCOUNTS = {
    "taxable": "taxable_balance",
    "pretax": "tax_deferred_balance",
    "roth": "roth_balance",
    "hsa": "hsa_balance",
}


def _years(rows: Sequence[TaxYear], phase: Phase) -> Sequence[TaxYear]:
    return rows[phase.first_plan_year : phase.first_plan_year + phase.years]


def _sum(rows: Sequence[TaxYear], field: str) -> float:
    return sum(getattr(r, field) for r in rows)


def _sign(moved: str) -> float:
    return 1.0 if moved == "higher" else -1.0


def income_parts(
    phase: Phase, change: PhaseChange, base: Sequence[TaxYear], optimized: Sequence[TaxYear]
) -> Link | None:
    """Taxable income is higher or lower by an amount made up of conversions, pre-tax
    withdrawals, taxed Social Security, interest, the taxed part of HSA withdrawals and
    other income, less the deduction used.

    Tested where the phase's taxable income moved. It passes when, in every year on both
    plans, the parts add to ordinary income within `rules.PARTS_TOL` and ordinary income
    less the deduction used is taxable income within `rules.TAXABLE_TOL`. "Because" when
    conversions and pre-tax withdrawals together moved the way taxable income did and
    carry at least half of the change in ordinary income, which moved that way too."""
    moved = change.line("taxable_income").moved
    if moved == "same":
        return None
    terms: dict[str, float] = {}
    parts_gap = taxable_gap = 0.0
    for subject, rows in (("base", _years(base, phase)), ("optimized", _years(optimized, phase))):
        for field in (*rules.PARTS, "ordinary_income", "deduction", "taxable_income"):
            terms[f"{field}_{subject}"] = _sum(rows, field)
        for r in rows:
            parts = sum(getattr(r, part) for part in rules.PARTS)
            parts_gap = max(parts_gap, abs(parts - r.ordinary_income))
            taxed = max(0.0, r.ordinary_income - r.deduction)
            taxable_gap = max(taxable_gap, abs(taxed - r.taxable_income))
    terms["parts_gap"], terms["taxable_gap"] = parts_gap, taxable_gap
    passed = parts_gap <= rules.PARTS_TOL and taxable_gap <= rules.TAXABLE_TOL

    def more(field: str) -> float:
        return terms[f"{field}_optimized"] - terms[f"{field}_base"]

    decided = more("roth_conversion") + more("pretax_withdrawal")
    ordinary = more("ordinary_income")
    return Link(
        link_id="income_parts",
        grade="exact",
        phase_id=phase.phase_id,
        terms=terms,
        passed=passed,
        because=passed and ordinary * _sign(moved) > 0.0 and rules.carries(decided, ordinary),
    )


def bracket_from_income(
    phase: Phase, change: PhaseChange, base: Sequence[TaxYear], optimized: Sequence[TaxYear]
) -> list[Link]:
    """The tax, the effective rate or the bracket (``about``) is higher, or lower,
    because ordinary income is.

    Tested on each of the three that moved, either way. It passes when ordinary income
    over the phase moved the same way, by more than the dollar floor a year. "Because"
    when taxable income moved that way too, ordinary income's change is at least half of
    taxable income's (the rest is the deduction used) and, for the tax and the effective
    rate, the tax at the ordinary rates carries at least half the change in total tax
    (the rest is capital-gains tax, the investment income tax, the penalty and state
    tax)."""
    rows_b, rows_o = _years(base, phase), _years(optimized, phase)
    ordinary = _sum(rows_b, "ordinary_income"), _sum(rows_o, "ordinary_income")
    taxable = _sum(rows_b, "taxable_income"), _sum(rows_o, "taxable_income")
    federal = _sum(rows_b, "federal_tax"), _sum(rows_o, "federal_tax")
    total = _sum(rows_b, "total_tax"), _sum(rows_o, "total_tax")
    more_ordinary = ordinary[1] - ordinary[0]
    ordinary_moved = rules.moved(
        ordinary[0] / phase.years, ordinary[1] / phase.years, rules.DOLLAR_FLOOR
    )
    taxable_moved = change.line("taxable_income").moved
    out = []
    for about in IMPACTS:
        if about == "bracket":
            moved = change.bracket.moved
            impact = max(change.bracket.base.rates), max(change.bracket.optimized.rates)
        else:
            line = change.line(about)
            moved, impact = line.moved, (line.base, line.optimized)
        if moved == "same":
            continue
        passed = ordinary_moved == moved
        carried = rules.carries(more_ordinary, taxable[1] - taxable[0])
        if about != "bracket":
            carried = carried and rules.carries(federal[1] - federal[0], total[1] - total[0])
        out.append(
            Link(
                link_id="bracket_from_income",
                grade="exact",
                phase_id=phase.phase_id,
                about=about,
                terms={
                    "ordinary_income_base": ordinary[0],
                    "ordinary_income_optimized": ordinary[1],
                    "taxable_income_base": taxable[0],
                    "taxable_income_optimized": taxable[1],
                    "federal_tax_base": federal[0],
                    "federal_tax_optimized": federal[1],
                    "total_tax_base": total[0],
                    "total_tax_optimized": total[1],
                    "impact_base": impact[0],
                    "impact_optimized": impact[1],
                },
                passed=passed,
                because=passed and taxable_moved == moved and carried,
            )
        )
    return out


def pretax_balance(
    phase: Phase, change: PhaseChange, base: Sequence[TaxYear], optimized: Sequence[TaxYear]
) -> Link | None:
    """RMDs are lower in ``phase`` because the pre-tax balance entering it is lower, and
    the balance is lower because more was converted or withdrawn before it.

    Tested where the phase's RMD line is lower, in any phase but the one holding the
    plan's first year. It passes when the RMD's share of the balance before is equal on
    both plans in every year of the phase (within `rules.SHARE_TOL`, where either plan
    has an RMD and both have a balance before over `rules.SHARE_BALANCE`; a year where
    only one plan has an RMD compares its share with none, and fails), the balance
    entering the phase is lower, and conversions plus pre-tax withdrawals before the
    phase are higher, each by more than the floor of its line. "Because" when what was
    drawn before carries at least half of the gap in the balance entering (growth the
    drawn money would have earned makes up the rest); the RMDs' own "because" is the
    equal share, an identity."""
    start = phase.first_plan_year
    if start == 0 or change.line("rmd").moved != "lower":
        return None
    gap, compared = 0.0, 0
    for i in range(start, start + phase.years):
        b, o = base[i], optimized[i]
        before_b, before_o = base[i - 1].tax_deferred_balance, optimized[i - 1].tax_deferred_balance
        if max(b.rmd, o.rmd) <= rules.CENT or min(before_b, before_o) <= rules.SHARE_BALANCE:
            continue
        compared += 1
        gap = max(gap, abs(o.rmd / before_o - b.rmd / before_b))
    entering = change.line("pretax_entering")
    drawn_b = sum(r.roth_conversion + r.pretax_withdrawal for r in base[:start])
    drawn_o = sum(r.roth_conversion + r.pretax_withdrawal for r in optimized[:start])
    more_drawn = rules.moved(drawn_b, drawn_o, rules.DOLLAR_FLOOR) == "higher"
    passed = gap <= rules.SHARE_TOL and entering.moved == "lower" and more_drawn
    return Link(
        link_id="pretax_balance",
        grade="exact",
        phase_id=phase.phase_id,
        terms={
            "rmd_base": change.line("rmd").base,
            "rmd_optimized": change.line("rmd").optimized,
            "entering_base": entering.base,
            "entering_optimized": entering.optimized,
            "before_base": drawn_b,
            "before_optimized": drawn_o,
            "share_gap": gap,
            "share_years": float(compared),
        },
        passed=passed,
        because=passed and rules.carries(drawn_o - drawn_b, entering.base - entering.optimized),
    )


def account_empty(
    subject: str, rows: Sequence[TaxYear], phases: Sequence[Phase]
) -> tuple[str, Link] | None:
    """A plan (``about``) draws nothing from its pre-tax account from a year on because
    the account is empty.

    Tested where the plan's pre-tax account runs out (`figures.pretax_runs_out`) before
    its last year; ``year`` is the first year after, and the link sits in the phase that
    holds it. It passes when the balance stays at or under `rules.EMPTY` from the year
    it runs out and nothing is converted or withdrawn after. Returns the phase id with
    the link."""
    out = pretax_runs_out(rows)
    if out is None or out + 1 >= len(rows):
        return None
    after = rows[out + 1 :]
    most = max(r.tax_deferred_balance for r in rows[out:])
    drawn = sum(r.roth_conversion + r.pretax_withdrawal for r in after)
    phase_id = next(
        p.phase_id for p in phases if p.first_plan_year <= out + 1 < p.first_plan_year + p.years
    )
    passed = most <= rules.EMPTY and drawn <= rules.CENT
    return phase_id, Link(
        link_id="account_empty",
        grade="exact",
        phase_id=phase_id,
        about=subject,
        terms={
            "year": float(rows[out + 1].year),
            "balance_after": most,
            "drawn_after": drawn,
        },
        passed=passed,
        because=passed,
    )


def lifetime_parts(
    phases: Sequence[Phase], base: Sequence[TaxYear], optimized: Sequence[TaxYear]
) -> Link:
    """Lifetime tax is the phases' tax added up: each plan's phases add to the tax of all
    its rows, within a cent."""
    terms = {}
    for subject, rows in (("base", base), ("optimized", optimized)):
        terms[f"phases_{subject}"] = sum(getattr(p, subject).sums["total_tax"] for p in phases)
        terms[f"rows_{subject}"] = sum(r.total_tax for r in rows)
    passed = all(
        abs(terms[f"phases_{s}"] - terms[f"rows_{s}"]) <= 2 * rules.CENT
        for s in ("base", "optimized")
    )
    return Link(
        link_id="lifetime_parts",
        grade="exact",
        phase_id=None,
        terms=terms,
        passed=passed,
        because=passed,
    )


def estate_parts(
    base: Sequence[TaxYear],
    optimized: Sequence[TaxYear],
    estates: tuple[MeanPathEstate | None, MeanPathEstate | None],
) -> Link | None:
    """The estate is what each account holds at the end, less heirs' tax on pre-tax and
    HSA money.

    Tested where the engine reports both estates. It passes when, on each plan, the last
    row's four balances add to the estate before heirs' tax (within `rules.ESTATE_TOL`)
    and heirs' tax is neither negative nor more than the pre-tax and HSA money held.
    The heirs' tax rate is not the agent's to check."""
    if estates[0] is None or estates[1] is None:
        return None
    terms: dict[str, float] = {}
    passed = True
    for subject, rows, estate in (("base", base, estates[0]), ("optimized", optimized, estates[1])):
        last = rows[-1]
        held = {name: getattr(last, field) for name, field in ACCOUNTS.items()}
        terms.update({f"{name}_{subject}": value for name, value in held.items()})
        terms[f"before_{subject}"] = estate.before_heirs_tax
        terms[f"after_{subject}"] = estate.after_heirs_tax
        heirs_tax = estate.before_heirs_tax - estate.after_heirs_tax
        passed = (
            passed
            and abs(sum(held.values()) - estate.before_heirs_tax) <= rules.ESTATE_TOL
            and -rules.ESTATE_TOL <= heirs_tax <= held["pretax"] + held["hsa"] + rules.ESTATE_TOL
        )
    return Link(
        link_id="estate_parts",
        grade="exact",
        phase_id=None,
        terms=terms,
        passed=passed,
        because=passed,
    )


def links(
    phases: Sequence[Phase],
    changes: Sequence[PhaseChange],
    base: Sequence[TaxYear],
    optimized: Sequence[TaxYear],
    estates: tuple[MeanPathEstate | None, MeanPathEstate | None] = (None, None),
) -> tuple[Link, ...]:
    """Every link tested on the rows: phase by phase, each phase's in the order of the
    module docstring, then those over the plan."""
    empty: dict[str, list[Link]] = {}
    for subject, rows in (("base", base), ("optimized", optimized)):
        found = account_empty(subject, rows, phases)
        if found is not None:
            empty.setdefault(found[0], []).append(found[1])
    out: list[Link] = []
    for phase, change in zip(phases, changes, strict=True):
        parts = income_parts(phase, change, base, optimized)
        if parts is not None:
            out.append(parts)
        out.extend(bracket_from_income(phase, change, base, optimized))
        balance = pretax_balance(phase, change, base, optimized)
        if balance is not None:
            out.append(balance)
        out.extend(empty.get(phase.phase_id, ()))
    out.append(lifetime_parts(phases, base, optimized))
    estate = estate_parts(base, optimized, estates)
    if estate is not None:
        out.append(estate)
    return tuple(out)
