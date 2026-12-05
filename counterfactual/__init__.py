"""Counterfactual analysis tools, core tier (Build Playbook Part 9).

Foundations F1 to F4, optimizer tools G1 to G3, simulator tools M1 and M2, and the
two composite tools built on them: the counterfactual card (C1) and the regret
matrix (C2). See ``README.md`` here and ``docs/counterfactual-tools/README.md``.
"""

from .card import CounterfactualCard, ThreeRuns, counterfactual_card
from .engines import (
    DIMENSION_BETTER,
    FixedEvaluation,
    OptimizerEngine,
    PathOutcomes,
    Sensitivity,
    SimulatorEngine,
    SolveFailed,
    SolveResult,
)
from .records import RunRecord, RunStore
from .regret import (
    MatrixTooLarge,
    RegretInvariantError,
    RegretLayer,
    RegretReport,
    candidate_rows,
    regret_matrix,
)
from .scenarios import (
    BASE,
    Assumption,
    Change,
    ResolvedScenario,
    Scenario,
    ScenarioError,
    ScenarioLibrary,
)
from .shocks import MarketSetSpec, ShockBank
from .strategies import OPTIMIZER_DEFAULT, SIMULATOR_DEFAULT, Carry, Strategy, StrategyForm
from .workbench import (
    NotPaired,
    PairedComparison,
    Workbench,
    compare_paired,
    evaluate_fixed,
    get_sensitivities,
    resolve_under,
    simulate_under,
)

__all__ = [
    "BASE",
    "DIMENSION_BETTER",
    "OPTIMIZER_DEFAULT",
    "SIMULATOR_DEFAULT",
    "Assumption",
    "Carry",
    "Change",
    "CounterfactualCard",
    "FixedEvaluation",
    "MarketSetSpec",
    "MatrixTooLarge",
    "NotPaired",
    "OptimizerEngine",
    "PairedComparison",
    "PathOutcomes",
    "RegretInvariantError",
    "RegretLayer",
    "RegretReport",
    "ResolvedScenario",
    "RunRecord",
    "RunStore",
    "Scenario",
    "ScenarioError",
    "ScenarioLibrary",
    "Sensitivity",
    "ShockBank",
    "SimulatorEngine",
    "SolveFailed",
    "SolveResult",
    "Strategy",
    "StrategyForm",
    "ThreeRuns",
    "Workbench",
    "candidate_rows",
    "compare_paired",
    "counterfactual_card",
    "evaluate_fixed",
    "get_sensitivities",
    "regret_matrix",
    "resolve_under",
    "simulate_under",
]
