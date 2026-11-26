"""A worked example to run the scaffold against: the spec's job loss at 58.

Illustrative figures: the current plan sits at 61% against an 85% target. Pass 1
re-optimizes and reaches 74%. The agent then tests retiring 12 months later, pass 2
reaches 86%, the check passes and the loop stops.
"""

from .agent import AgentPolicy, ScriptedPolicy
from .contracts import LeverBound, ObjectiveRecord, PlanModel, PresetEdit, ScopeRecord
from .engines import Engines, StubCalibration, StubEngine
from .gateway import Token
from .harness import Deps
from .logs import LogSink, MemoryLog
from .workspace import InMemoryWorkspaceStore, Workspace

WORKSPACE_ID = "ws-demo"
ADVISOR_ID = "advisor-1"
HOUSEHOLD_KEY = "hh-7f3a"  # pseudonymous

EXPERIENCE_AGENT = Token(
    subject="experience-agent",
    caller_type="experience_agent",
    advisor_id=ADVISOR_ID,
    household_key=HOUSEHOLD_KEY,
)
OUTSIDE_AGENT = Token(
    subject="advisor-own-agent",
    caller_type="advisor_agent",
    advisor_id=ADVISOR_ID,
    household_key=HOUSEHOLD_KEY,
)

LEVERS = (
    LeverBound(
        lever="retirement_age",
        minimum=62,
        maximum=67,
        step=1,
        helpful_direction="up",
        sacrifice_per_step=1.0,
    ),
    LeverBound(
        lever="retirement_expenses",
        minimum=6_000,
        maximum=7_000,
        step=250,
        helpful_direction="down",
        sacrifice_per_step=0.5,
    ),
    LeverBound(
        lever="take_home_pay",
        minimum=5_500,
        maximum=6_500,
        step=250,
        helpful_direction="down",
        sacrifice_per_step=0.5,
    ),
)
PRESET_MENU = (
    PresetEdit(
        preset_id="roth_to_24pct", kind="constraint", label="convert only up to the 24% bracket"
    ),
    PresetEdit(
        preset_id="delay_social_security_70", kind="constraint", label="claim Social Security at 70"
    ),
    PresetEdit(
        preset_id="bear_market_first_5y",
        kind="scenario",
        label="a bear market in the first five years of retirement",
    ),
    PresetEdit(preset_id="high_inflation", kind="scenario", label="a decade of high inflation"),
    PresetEdit(
        preset_id="median_net_to_heirs", kind="objective", label="maximize median net to heirs"
    ),
    PresetEdit(
        preset_id="sustainable_spending", kind="objective", label="maximize sustainable spending"
    ),
)


def current_plan(**overrides) -> PlanModel:
    fields = {
        "retirement_age": 62,
        "take_home_pay": 6_500,
        "retirement_expenses": 7_000,
        "field_status": {"account_balances": "ok", "social_security_statement": "estimated"},
    }
    return PlanModel(**(fields | overrides))


def scope_record(**overrides) -> ScopeRecord:
    fields = {
        "workspace_id": WORKSPACE_ID,
        "objective": ObjectiveRecord(
            dimension="probability_of_success",
            direction="at_least",
            threshold=0.85,
            set_by="advisor",
            set_at="2026-11-24",
        ),
        "levers": LEVERS,
        "preset_menu": PRESET_MENU,
    }
    return ScopeRecord(**(fields | overrides))


def job_loss_at_58(
    policy: AgentPolicy | None = None,
    log: LogSink | None = None,
    *,
    plan: PlanModel | None = None,
    scope: ScopeRecord | None = None,
    engines: Engines | None = None,
    serving: str = "local",
) -> Deps:
    """Everything the harness needs, in memory. The stub engines unless others are given."""
    plan = plan or current_plan()
    scope = scope or scope_record()
    store = InMemoryWorkspaceStore()
    store.add(Workspace(WORKSPACE_ID, ADVISOR_ID, HOUSEHOLD_KEY, scope, plan))
    return Deps(
        workspaces=store,
        engines=engines or stub_engines(plan, scope),
        policy=policy or ScriptedPolicy(),
        log=log or MemoryLog(),
        serving=serving,
    )


def stub_engines(plan: PlanModel, scope: ScopeRecord) -> Engines:
    """The toy engines, calibrated to the job-loss example's figures."""
    engine = StubEngine(
        StubCalibration(
            base=plan,
            levers=scope.levers,
            as_is_success=0.61,
            optimized_success=0.74,
            gain_per_step={
                "retirement_age": 0.12,
                "retirement_expenses": 0.03,
                "take_home_pay": 0.02,
            },
            constraint_cost_bp={"roth_to_24pct": 3.0, "delay_social_security_70": 40.0},
            constraint_labels={p.preset_id: p.label for p in scope.presets("constraint")},
            rule_success={"four_percent_withdrawal": 0.68, "taxable_first_order": 0.74},
            scenario_shift={"bear_market_first_5y": -0.09, "high_inflation": -0.05},
            objective_shift={"sustainable_spending": -0.02},
        )
    )
    return Engines(optimizer=engine, simulator=engine)
