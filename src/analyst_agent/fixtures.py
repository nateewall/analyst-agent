"""A worked example to run the scaffold against: a job loss at 58.

The base plan has the client retiring at 62 on $1.18 million, spending $84,000 a year,
with $30,000 a year of guaranteed income from 67. On the stub engines and the stub
weakness rules, the base plan's probability of success is 61%. The optimizer re-solves
contributions, conversions and withdrawals, and the optimized plan reaches 74%.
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
