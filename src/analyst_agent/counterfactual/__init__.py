"""Counterfactual analysis tools, core tier (Build Playbook Part 9).

Foundations F1 to F4, optimizer tools G1 to G3, simulator tools M1 and M2, and the
two composite tools built on them: the counterfactual card (C1) and the regret
matrix (C2). See docs/counterfactual-tools/.

The tools run on the same engine plug-in as the single run: when the configured
`Engines` carry a `CounterfactualEngines`, `workbench_for` binds it to one plan.
"""

from .card import CounterfactualCard, ThreeRuns, counterfactual_card
from .engines import (
    CounterfactualEngines,
    FixedEvaluation,
    OptimizerEngine,
    PathOutcomes,
    Sensitivity,
    SimulatorEngine,
    SolveFailed,
    SolveResult,
    better,
)
from .records import RunRecord, RunStore, plan_version
from .regret import (
    MatrixTooLarge,
    RegretInvariantError,
    RegretLayer,
    RegretReport,
    beaten_flag,
    beats_optimum,
    candidate_rows,
    is_exact,
    optimizer_regret,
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
from .strategies import (
    OPTIMIZER_DEFAULT,
    SIMULATOR_DEFAULT,
    Carry,
    Strategy,
    StrategyForm,
    strategy_from_optimize,
)
from .workbench import (
    NoCounterfactualEngines,
    NotPaired,
    PairedComparison,
    Workbench,
    compare_paired,
    evaluate_fixed,
    get_sensitivities,
    resolve_under,
    simulate_under,
    workbench_for,
)

__all__ = [
    "BASE",
    "OPTIMIZER_DEFAULT",
    "SIMULATOR_DEFAULT",
    "Assumption",
    "Carry",
    "Change",
    "CounterfactualCard",
    "CounterfactualEngines",
    "FixedEvaluation",
    "MarketSetSpec",
    "MatrixTooLarge",
    "NoCounterfactualEngines",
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
    "better",
    "candidate_rows",
    "compare_paired",
    "counterfactual_card",
    "evaluate_fixed",
    "get_sensitivities",
    "optimizer_regret",
    "beaten_flag",
    "beats_optimum",
    "is_exact",
    "plan_version",
    "regret_matrix",
    "resolve_under",
    "simulate_under",
    "strategy_from_optimize",
    "workbench_for",
]
