"""F1. Scenario library: named, versioned sets of assumption changes.

A scenario is picked by ID. Nothing here lets a caller type an assumption value: the
library is written and approved outside the agent, like the rule-of-thumb library.

Each assumption carries the cost class from the assumption map in the playbook, which
says how it enters the optimization model and so what a counterfactual on it costs:

- ``objective_bound_rhs``: objective coefficients, bounds and right-hand sides. Cheapest.
- ``coefficient``: constraint coefficients. Change them and re-solve.
- ``structure``: the constraint set itself. Rebuild the model.
- ``None``: the assumption is not in the optimizer at all (simulator only).
"""

import hashlib
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Literal

CostClass = Literal["objective_bound_rhs", "coefficient", "structure"]
DrawMode = Literal["parametric", "resampled"]
Disclosure = Literal["key", "protected", "undecided"]

BASE = "base"
_COST_ORDER: dict[str, int] = {"objective_bound_rhs": 1, "coefficient": 2, "structure": 3}


class ScenarioError(ValueError):
    """The library is inconsistent, or a scenario ID is not in it."""


@dataclass(frozen=True)
class Assumption:
    """One row of the assumption map."""

    name: str
    base: float
    cost_class: CostClass | None
    owner: str
    disclosure: Disclosure = "undecided"
    # One step of change, for sensitivities measured by re-solving. None: not bumped.
    step: float | None = None


@dataclass(frozen=True)
class Change:
    """One assumption moved away from its base value."""

    assumption: str
    value: float
    mode: Literal["set", "shift", "scale"] = "set"

    def apply(self, base: float) -> float:
        if self.mode == "set":
            return self.value
        if self.mode == "shift":
            return base + self.value
        return base * self.value


@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    version: str
    label: str
    changes: tuple[Change, ...] = ()
    # The simulator's market model is an assumption too. None keeps the library's base mode.
    draw_mode: DrawMode | None = None
    # Optional. Without probabilities the tools report maximum regret only.
    probability: float | None = None
    owner: str = "placeholder"
    approved: bool = False


@dataclass(frozen=True)
class ResolvedScenario:
    """A scenario with every assumption value filled in. This is what the engines see."""

    scenario_id: str
    version: str
    assumptions: Mapping[str, float]
    base: Mapping[str, float]
    draw_mode: DrawMode
    library_version: str = ""

    def delta(self, name: str) -> float:
        """How far an assumption sits from its base value."""
        return self.assumptions[name] - self.base[name]

    @property
    def values_hash(self) -> str:
        """Identifies everything that changes a run: values, base values, draw mode, library.

        Cache keys and run records use this, not the scenario's own version string, so a
        library revision that moves a base value never serves a stale cached run.
        """
        text = json.dumps(
            [sorted(self.assumptions.items()), sorted(self.base.items()), self.draw_mode],
            sort_keys=True,
        )
        return hashlib.sha256(f"{self.library_version}|{text}".encode()).hexdigest()[:16]


@dataclass
class ScenarioLibrary:
    version: str
    assumptions: Iterable[Assumption]
    scenarios: Iterable[Scenario]
    base_draw_mode: DrawMode = "parametric"
    base_probability: float | None = None
    _assumptions: dict[str, Assumption] = field(init=False, repr=False)
    _scenarios: dict[str, Scenario] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._assumptions = {}
        for assumption in self.assumptions:
            if assumption.name in self._assumptions:
                raise ScenarioError(f"assumption {assumption.name!r} is listed twice")
            self._assumptions[assumption.name] = assumption
        base = Scenario(BASE, self.version, "Base assumptions", probability=self.base_probability)
        self._scenarios = {BASE: base}
        for scenario in self.scenarios:
            if scenario.scenario_id in self._scenarios:
                raise ScenarioError(f"scenario {scenario.scenario_id!r} is listed twice")
            for change in scenario.changes:
                if change.assumption not in self._assumptions:
                    raise ScenarioError(
                        f"scenario {scenario.scenario_id!r} changes {change.assumption!r}, "
                        "which is not in the assumption map"
                    )
            self._scenarios[scenario.scenario_id] = scenario

    def ids(self) -> tuple[str, ...]:
        """Every scenario ID, base first."""
        return tuple(self._scenarios)

    def get(self, scenario_id: str) -> Scenario:
        try:
            return self._scenarios[scenario_id]
        except KeyError:
            raise ScenarioError(f"scenario {scenario_id!r} is not in the library") from None

    def assumption(self, name: str) -> Assumption:
        return self._assumptions[name]

    def resolve(self, scenario_id: str) -> ResolvedScenario:
        scenario = self.get(scenario_id)
        base = {name: a.base for name, a in self._assumptions.items()}
        values = dict(base)
        for change in scenario.changes:
            values[change.assumption] = change.apply(values[change.assumption])
        return ResolvedScenario(
            scenario_id=scenario.scenario_id,
            version=scenario.version,
            assumptions=values,
            base=base,
            draw_mode=scenario.draw_mode or self.base_draw_mode,
            library_version=self.version,
        )

    def cost_class(self, scenario_id: str) -> CostClass | None:
        """The most expensive class among the scenario's changes. None: simulator only."""
        classes = [
            self._assumptions[c.assumption].cost_class for c in self.get(scenario_id).changes
        ]
        in_optimizer = [c for c in classes if c is not None]
        return max(in_optimizer, key=_COST_ORDER.__getitem__) if in_optimizer else None

    def probabilities(self, scenario_ids: Iterable[str]) -> dict[str, float] | None:
        """Probabilities for these scenarios, or None unless every one has a probability.

        They must sum to one over the scenarios asked for. Nothing is rescaled silently.
        """
        ids = tuple(scenario_ids)
        values = [self.get(i).probability for i in ids]
        if any(v is None for v in values):
            return None
        if any(v < 0 for v in values):
            raise ScenarioError("scenario probabilities cannot be negative")
        if len(set(ids)) != len(ids):
            raise ScenarioError("a scenario is listed twice, so its probability would count twice")
        if abs(sum(values) - 1.0) > 1e-9:
            raise ScenarioError("scenario probabilities do not sum to one")
        return dict(zip(ids, values, strict=True))
