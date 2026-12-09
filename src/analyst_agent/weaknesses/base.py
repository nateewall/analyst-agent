"""The weakness library: the harness-side contract the real weakness rules plug in behind.

The weakness signatures and rules are supplied separately. A factory named in
``ANALYST_AGENT_WEAKNESSES`` wraps them behind `WeaknessRule` and returns a
`WeaknessLibrary`. The harness runs the same library on the base plan and on the
optimized plan, and code compares the two.

What every rule must do (checked by ``tests/contract/test_weakness_contract.py``,
which runs against whatever ``ANALYST_AGENT_WEAKNESSES`` selects):

1. Have a stable ``weakness_id`` and a ``label`` the explanation can use verbatim.
2. ``evaluate`` a `PlanSubject` and return a `WeaknessMeasure` with that ID and label,
   or None when the weakness does not apply to the plan at all.
3. Measure the weakness the same way on the base and the optimized plan, in the same
   unit and direction, so the two values can be compared.
4. Be deterministic, and read only the subject: the plan, the optimizer's strategy
   (None for the base plan) and the simulation of that plan. The simulation's figures
   are on the run's market set. Since contract 0.2.0 (engine contract 0.4.0) it may
   also carry the plan's years on its mean path (`SimulateResult.yearly`, see
   `contracts.TaxYear`): they do not depend on the market set, and they are empty when
   the simulator does not compute them.
5. Keep its threshold to itself. ``present`` is its verdict; the threshold is a
   protected assumption and never appears in a measure.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from ..contracts import (
    Frozen,
    OptimizeResult,
    PlanDocument,
    SimulateResult,
    Subject,
    WeaknessMeasure,
)

WEAKNESS_CONTRACT_VERSION = "0.2.0"


class PlanSubject(Frozen):
    """Everything a rule may read about one plan."""

    subject: Subject
    plan: PlanDocument
    # The optimizer's strategy; None for the base plan as it stands.
    solution: OptimizeResult | None
    simulation: SimulateResult


class WeaknessRule(Protocol):
    weakness_id: str
    label: str

    def evaluate(self, subject: PlanSubject) -> WeaknessMeasure | None: ...


class WeaknessLibraryError(RuntimeError):
    """A rule broke the contract. This is a bug in the library, not a plan finding."""


@dataclass(frozen=True)
class WeaknessLibrary:
    version: str
    rules: Sequence[WeaknessRule]
    contract_version: str = WEAKNESS_CONTRACT_VERSION

    def __post_init__(self) -> None:
        ids = [rule.weakness_id for rule in self.rules]
        if len(ids) != len(set(ids)):
            raise WeaknessLibraryError(f"duplicate weakness IDs in library {self.version}")

    def evaluate(self, subject: PlanSubject) -> tuple[WeaknessMeasure, ...]:
        measures = []
        for rule in self.rules:
            measure = rule.evaluate(subject)
            if measure is None:
                continue
            if (measure.weakness_id, measure.label) != (rule.weakness_id, rule.label):
                raise WeaknessLibraryError(
                    f"rule {rule.weakness_id!r} returned a measure for {measure.weakness_id!r}"
                )
            measures.append(measure)
        return tuple(measures)
