"""The replay: Owl's plan played forward on every market path by a fixed rule.

Ported from the replay study in ``benchmark/owl_replay/married/rules/`` (rules revision
2026-12-06b; the study's reports are in ``benchmark/owl_replay/``). The optimized plan
is replayed by V0h; the base plan, the plan as it stands, by B0, the fixed order. Each
path costs a few array operations a year, not an Owl solve. See `rule` for the rules
and `params` for what is read from Owl.

V0h is the study's V0, "shares with guardrails", with one change since MVP1 step 2b
(2026-12-08, `RULE_REVISION`): from the year the HSA holder turns 65, the HSA pays for
anything, the part of a draw above the year's medical costs is taxed as ordinary income,
and the HSA is spent down to zero by the plan's end. The base plan still draws the HSA
last, capped at the year's medical costs. V0 and B0 are kept as the study has them
(`STUDY_REVISION`); the goldens run V0 by name.

Three steps, each a plain function, so a caller can cache the parts:

1. `case_inputs(plan)`: the case under one scenario, from the Owl plan built for it.
2. `plan_inputs(solved)`: the strategy's decisions, from its solved Owl plan.
3. `simulate(case, plan, target=..., rates=...)`: the seven figures and the per-path
   results, by V0h; with ``plan=None``, by B0 (`variant_for`).

`replay` does all three from Owl plans. Steps 1 and 2 refuse what the replay does not
cover (`gate`), raising `OutOfScope` with a note for the advisor. Nothing here reads the
clock: the planning year is the plan's own first year.

Where the study read a case differently from Owl's solve, the replay follows Owl (since
MVP1 step 2): balances entered after 1 January are taken back to 1 January
(`params.jan1_balances`; on each path at its own first-year return,
`rule.start_balances`), Social Security is read after the earnings test on wages from
before the plan (`params.social_security`), and Roth draws before 59 1/2 stay within
Owl's limit (`rule.roth_room`). None of these touches a case the study covered (a
holder 59 1/2 or older, a 1 January start, no wages before the plan), so its figures
are the study's.
"""

import numpy as np

from . import gate
from . import params as _params
from .params import CaseInputs, PlanInputs, base_plan_inputs
from .rule import (
    B0,
    DRAW_KINDS,
    EARLY_SHOCK,
    EARLY_YEARS,
    HEALTHCARE_SHOCK,
    INFLATION_SHOCK,
    PRIMARY,
    V0,
    V0H,
    Outcome,
    RuleParams,
    Settings,
    Variant,
    figures_v,
    rule_params,
)

# The study's rules revision, which V0 and B0 follow bit for bit (the goldens).
STUDY_REVISION = "2026-12-06b"
# The engine's rules: since MVP1 step 2b, V0h for a strategy, B0 for the plan as it stands.
RULE_REVISION = "2026-12-08"

__all__ = [
    "B0",
    "DRAW_KINDS",
    "EARLY_SHOCK",
    "EARLY_YEARS",
    "HEALTHCARE_SHOCK",
    "INFLATION_SHOCK",
    "PRIMARY",
    "RULE_REVISION",
    "STUDY_REVISION",
    "V0",
    "V0H",
    "CaseInputs",
    "Outcome",
    "PlanInputs",
    "RuleParams",
    "Settings",
    "Variant",
    "case_inputs",
    "plan_inputs",
    "replay",
    "rule_inputs",
    "simulate",
    "variant_for",
]


def case_inputs(plan, horizon: int | None = None) -> CaseInputs:
    """The case part from an Owl plan built for one scenario (solved or not), after the
    coverage checks. With ``horizon`` (the base plan's years), a scenario that changes
    how long the plan runs is refused."""
    gate.check_case(plan)
    if horizon is not None:
        gate.check_horizon(plan, horizon)
    return _params.case_inputs(plan)


def plan_inputs(solved) -> PlanInputs:
    """The plan part from the strategy's solved Owl plan, after the holder checks."""
    holder = gate.check_solved(solved)
    return _params.plan_inputs(solved, holder)


def rule_inputs(case: CaseInputs, plan: PlanInputs | None, target: float) -> RuleParams:
    """What the year loop reads for one plan in one case: ``plan`` is the optimized
    plan's part, or None for the base plan. ``target`` is first-year spending in today's
    dollars. For `rule.replay_v`, which gives the yearly flows with ``detail=True``."""
    if plan is None:
        plan = base_plan_inputs(case)
    P = _params.params(case, plan, float(target))
    return rule_params(P, plan, case.xmax)


def variant_for(plan: PlanInputs | None) -> Variant:
    """The engine's rule for a plan: V0h for a strategy Owl solved, B0 for the plan as it
    stands (``plan=None``)."""
    return B0 if plan is None else V0H


def simulate(
    case: CaseInputs,
    plan: PlanInputs | None,
    *,
    target: float,
    rates: np.ndarray,
    tolerance: float = 0.0,
    variant: Variant | None = None,
    settings: Settings = PRIMARY,
) -> Outcome:
    """One plan on a set of market paths.

    ``plan`` is the optimized plan's part, replayed by V0h, or None for the base plan,
    replayed by B0 (`variant_for`; ``variant`` overrides it, as the study's V0 does for
    the goldens). ``target`` is first-year spending in today's dollars. ``rates`` is
    (paths, years, 4): S&P 500, Baa bonds, T-notes, inflation, as `market.paths` gives.
    ``tolerance`` is the share of the target a path may miss and still count as funded
    (0 reproduces the study; see `rule.figures_v`)."""
    if variant is None:
        variant = variant_for(plan)
    if plan is None and variant.step1 != "none":
        raise ValueError(f"{variant.name} replays a plan's own draws: pass the plan")
    if plan is not None and variant.step1 == "none":
        raise ValueError(f"{variant.name} is the base plan, which plans no draws: pass plan=None")
    if rates.ndim != 3 or rates.shape[1] < case.N or rates.shape[2] != 4:
        raise ValueError(f"rates must be (paths, at least {case.N} years, 4), not {rates.shape}")
    R = rule_inputs(case, plan, target)
    return figures_v(R, rates, variant, settings, tolerance=float(tolerance))


def replay(
    case_plan,
    solved=None,
    *,
    target: float,
    rates: np.ndarray,
    tolerance: float = 0.0,
    horizon: int | None = None,
    variant: Variant | None = None,
) -> Outcome:
    """`simulate` from Owl plans: ``case_plan`` built under the scenario simulated, and
    ``solved`` the strategy's solved plan (None for the base plan, B0). ``horizon`` is
    the base plan's years, to refuse a scenario that changes them."""
    case = case_inputs(case_plan, horizon)
    plan = None if solved is None else plan_inputs(solved)
    return simulate(case, plan, target=target, rates=rates, tolerance=tolerance, variant=variant)
