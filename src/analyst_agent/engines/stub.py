"""A closed-form stand-in for both engines, so a run works without the real ones.

It is a toy. It reads a few fields from the plan body, works out a coverage ratio,
and turns it into figures with linear effects. It is deterministic, so a logged run
re-runs to the same figures. It is never a reference for the real engines' figures.

Plan body fields it reads (all required):

    age, retirement_age, plan_end_age        years
    savings                                  dollars today
    annual_contribution                      dollars a year until retirement
    annual_spending                          dollars a year in retirement
    guaranteed_income                        dollars a year (Social Security, pensions)
    guaranteed_income_age                    age the guaranteed income starts
    tax_deferred_share                       share of savings in tax-deferred accounts
"""

from ..contracts import OptimizeResult, PlanDocument, SimulateResult, YearCashflow
from ..placeholders import MarketSet
from .base import CannotRepresent, Engines

FIELDS = (
    "age",
    "retirement_age",
    "plan_end_age",
    "savings",
    "annual_contribution",
    "annual_spending",
    "guaranteed_income",
    "guaranteed_income_age",
    "tax_deferred_share",
)
GROWTH = 0.03


def _read(plan: PlanDocument) -> dict[str, float]:
    missing = [name for name in FIELDS if name not in plan.body]
    if missing:
        raise CannotRepresent(f"the stub cannot model a plan without {', '.join(missing)}")
    try:
        return {name: float(plan.body[name]) for name in FIELDS}
    except (TypeError, ValueError) as error:
        raise CannotRepresent(f"the stub cannot read the plan: {error}") from None


def base_success(p: dict[str, float]) -> float:
    years_to_retire = max(0.0, p["retirement_age"] - p["age"])
    years_retired = max(1.0, p["plan_end_age"] - p["retirement_age"])
    have = p["savings"] * (1 + GROWTH) ** years_to_retire + p["annual_contribution"] * (
        years_to_retire
    )
    need = max(1.0, (p["annual_spending"] - p["guaranteed_income"]) * years_retired)
    return min(0.99, max(0.01, 0.2 + 0.55 * have / need))


class StubEngine:
    """Implements both the Optimizer and the Simulator interfaces."""

    version = "stub-0.3"

    def optimize(self, plan: PlanDocument, strategy_id: str) -> OptimizeResult:
        p = _read(plan)
        success = self._success(p, optimized=True)
        age, retire, end = int(p["age"]), int(p["retirement_age"]), int(p["plan_end_age"])
        withdrawal = round(p["annual_spending"] - p["guaranteed_income"], -2)
        yearly = []
        for at in range(age, end + 1):
            retired = at >= retire
            # Conversions in the first three years of retirement, largest first.
            k = at - retire
            conversion = round(p["savings"] * p["tax_deferred_share"] * 0.02 * (3 - k), -2)
            yearly.append(
                YearCashflow(
                    age=at,
                    contribution=0.0 if retired else p["annual_contribution"],
                    conversion=conversion if 0 <= k < 3 else 0.0,
                    withdrawal=withdrawal if retired else 0.0,
                )
            )
        return OptimizeResult(
            strategy_id=strategy_id,
            plan_id=plan.plan_id,
            yearly=tuple(yearly),
            objective="probability_of_success",
            objective_value=success,
            decisions={
                "contribution": tuple(y.contribution for y in yearly),
                "conversion": tuple(y.conversion for y in yearly),
                "withdrawal": tuple(y.withdrawal for y in yearly),
            },
        )

    def simulate(
        self, plan: PlanDocument, solution: OptimizeResult | None, market_set: MarketSet
    ) -> SimulateResult:
        p = _read(plan)
        optimized = solution is not None
        success = self._success(p, optimized=optimized)
        if market_set.used_by != "run":
            # A different set of paths gives slightly different figures.
            success = round(max(0.01, success - 0.01), 3)
        return SimulateResult(
            plan_id=plan.plan_id,
            strategy_id=solution.strategy_id if solution else None,
            metrics=self._metrics(p, success, optimized),
            # The optimizer plans on an approximation of growth, so on some paths a
            # planned withdrawal or conversion cannot be funded as planned.
            unfunded_rate=round(0.08 * (1 - success), 4) if optimized else 0.0,
        )

    @staticmethod
    def _success(p: dict[str, float], *, optimized: bool) -> float:
        value = base_success(p)
        if optimized:
            # Better contributions, conversions and withdrawal order.
            value += 0.08 + 0.07 * p["tax_deferred_share"]
        return round(min(0.99, max(0.01, value)), 3)

    @staticmethod
    def _metrics(p: dict[str, float], success: float, optimized: bool) -> dict[str, float]:
        fail = 1 - success
        return {
            "probability_of_success": success,
            "shortfall_severity": round(0.4 * fail, 4),
            "sustainable_spending": round(p["annual_spending"] * (0.8 + 0.3 * success), -2),
            # Spending down tax-deferred savings earlier leaves less to heirs.
            "median_net_to_heirs": round(
                300_000 + 700_000 * success - (100_000 if optimized else 0), -3
            ),
            "healthcare_risk": round(0.02 + 0.20 * fail, 4),
            "early_retirement_risk": round(0.03 + 0.25 * fail, 4),
            "inflation_risk": round(0.02 + 0.15 * fail, 4),
        }


def stub_engines(settings: object | None = None) -> Engines:
    engine = StubEngine()
    return Engines(optimizer=engine, simulator=engine)
