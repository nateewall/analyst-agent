"""A worked example to run the scaffold against: a job loss at 58.

The base plan has the client retiring at 62 on $1.18 million, spending $84,000 a year,
with $30,000 a year of guaranteed income from 67. On the stub engines and the stub
weakness rules, the base plan's probability of success is 61%. The optimizer re-solves
conversions and withdrawals, and the optimized plan reaches 74%.
Shortfall risk improves but is still present, severe shortfalls are resolved, and the
early retirement income gap is unchanged. Median net to heirs gets worse.
"""

from .agent import AgentPolicy
from .bootstrap import build_deps
from .config import Settings
from .contracts import PlanDocument
from .engines import Engines
from .harness import Deps
from .logs import LogSink, MemoryLog
from .weaknesses import WeaknessLibrary

DEMO_SCHEMA = "scaffold-demo-0"


def job_loss_at_58(**overrides) -> PlanDocument:
    body = {
        "age": 58,
        "retirement_age": 62,
        "plan_end_age": 95,
        "savings": 1_180_000,
        "annual_contribution": 0,
        "annual_spending": 84_000,
        "guaranteed_income": 30_000,
        "guaranteed_income_age": 67,
        "tax_deferred_share": 0.72,
    }
    return PlanDocument(
        plan_id="demo-job-loss-58", schema_version=DEMO_SCHEMA, body=body | overrides
    )


def demo_deps(
    *,
    policy: AgentPolicy | None = None,
    log: LogSink | None = None,
    engines: Engines | None = None,
    weaknesses: WeaknessLibrary | None = None,
    serving: str = "local",
) -> Deps:
    """Stub engines, stub weaknesses, scripted policy and an in-memory log by default."""
    return build_deps(
        Settings(serving=serving),
        engines=engines,
        weaknesses=weaknesses,
        policy=policy,
        log=log or MemoryLog(),
    )


def job_loss_at_58_owl(planning_year: int | None = None, **case_overrides) -> PlanDocument:
    """The same household as an Owl case, for ``ANALYST_AGENT_ENGINES=owl``.

    Alex has not worked since the job loss and is treated as retired: no wages or
    contributions, spending from this year, Social Security at 67. That keeps the case
    inside the prototype's scope, which covers people in retirement only.

    Owl plans start in the year it treats as today (the planning date), so the birth
    date is set from it to keep the client 58. ``planning_year`` defaults to the date
    pinned in this process, or else the one the Owl engines will pin: the planning date
    in the environment, or today's with ``today``. Balances and the spending need are in
    thousands of dollars.
    """
    from .config import Settings
    from .engines.owl import clock
    from .engines.owl.case import OWL_SCHEMA

    if planning_year is None:
        day = clock.current_pin() or Settings.from_env().planning_day or clock.today()
        planning_year = day.year
    born = planning_year - 58
    case = {
        "case_name": "retired after a job loss at 58",
        "basic_info": {
            "names": ["Alex"],
            "sexes": ["F"],
            "date_of_birth": [f"{born}-03-15"],
            "life_expectancy": [92],
            "state": "MN",
        },
        "savings_assets": {
            "taxable_savings_balances": [150.0],
            "tax_deferred_savings_balances": [900.0],
            "tax_free_savings_balances": [130.0],
        },
        "fixed_income": {"social_security_pia_amounts": [2600], "social_security_ages": [67.0]},
        "rates_selection": {"heirs_rate_on_tax_deferred_estate": 30.0},
        "asset_allocation": {
            "interpolation_method": "linear",
            "type": "individual",
            "generic": [[[60, 40, 0, 0], [40, 60, 0, 0]]],
        },
        "optimization_parameters": {"spending_profile": "flat", "objective": "maxBequest"},
        "solver_options": {"netSpending": 52.0, "maxRothConversion": 100.0},
    }
    for section, values in case_overrides.items():
        case[section] = {**case.get(section, {}), **values} if isinstance(values, dict) else values
    return PlanDocument(
        plan_id="demo-job-loss-58-owl", schema_version=OWL_SCHEMA, body={"case": case}
    )
