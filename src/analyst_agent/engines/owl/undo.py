"""The undo replays (`engines.base.UndoReplays`): the optimized plan replayed on its
average-return path with one of its changes taken out of some years.

The plan is replayed by its own rule, V0h, from the same rule inputs `simulate` reads
(`replay.rule_inputs`), with the change's shares set to nothing in those years only:

- without its conversions, ``RuleParams.fx`` is 0 there, so the plan converts nothing;
- without its withdrawal mix, the taxable, pre-tax and Roth rows of ``RuleParams.fw``
  are 0 there, so the RMD is drawn first and the rest of the need comes from V0h's
  fallback order (taxable, pre-tax, the HSA within medical costs, Roth, the HSA beyond
  them). The HSA's planned share stays, but the fallback order can still draw it.

Every other year is left to the rule, which sets each year's conversions and
withdrawals as shares of what each account then holds, within the income the plan
targets that year; so taking a change out can change later years too, and every figure
here includes that.

Nothing here is cached on the core: `simulate` and every figure it reports are
unchanged. The handle lives for one comparison. It never returns an undone plan's
balances or its estate before heirs' tax.
"""

import dataclasses
from typing import Literal

import numpy as np

from ...counterfactual import BASE, Strategy
from ..base import Undo
from . import market, replay
from .core import OwlCore
from .replay import rule

# The reader's own version, on the comparison (`Comparison.undo`) and in the review
# tables' versions. Raise it whenever the same plan would give a different figure here.
UNDO_VERSION = "undo-1"
# The rows of `RuleParams.fw` and of the replay's withdrawals, by account.
ACCOUNTS = ("taxable", "pretax", "roth", "hsa")


class OwlUndo:
    """`engines.base.UndoReplays` for one optimized plan of one core."""

    version = UNDO_VERSION

    def __init__(self, core: OwlCore, strategy: Strategy, objective: str) -> None:
        self._case = core.case_inputs(market.replay_library().resolve(BASE))
        self._target = core.target()
        self._tolerance = core.success_tolerance()
        plan = core.plan_inputs(strategy)
        if plan is None:
            raise ValueError("the undo replays are of a strategy, not the plan as it stands")
        self._variant = replay.variant_for(plan)
        self._rule = replay.rule_inputs(self._case, plan, self._target)
        # The average-return path: the constant rates the plan was solved at.
        self._mean = self._rule.tau_exp[None]
        self.goal: Literal["estate", "spending"] = (
            "spending" if objective == "maxSpending" else "estate"
        )
        self._runs: dict[Undo, dict] = {}
        self._searched: dict[Undo, float] = {}

    def params(self, undo: Undo) -> rule.RuleParams:
        """The rule inputs with the change taken out of its years (copies: the core's
        cached arrays are never edited)."""
        if undo is None:
            return self._rule
        first, years, change = undo
        a, b = first, first + years
        if not (0 <= a < b <= self._case.N):
            raise ValueError(f"years {a} to {b - 1} are not in the plan's {self._case.N}")
        if change == "conversions":
            fx = self._rule.fx.copy()
            fx[a:b] = 0.0
            return dataclasses.replace(self._rule, fx=fx)
        if change == "withdrawals":
            fw = self._rule.fw.copy()
            fw[:3, a:b] = 0.0  # taxable, pre-tax and Roth; the HSA's planned share stays
            return dataclasses.replace(self._rule, fw=fw)
        raise ValueError(f"no change named {change!r}")

    def _run(self, undo: Undo) -> dict:
        out = self._runs.get(undo)
        if out is None:
            out = rule.replay_v(
                self.params(undo), self._mean, self._variant, replay.PRIMARY, detail=True
            )
            self._runs[undo] = out
        return out

    def _real(self, out: dict) -> tuple[np.ndarray, np.ndarray]:
        """The conversions (N,) and withdrawals (4, N), in today's dollars."""
        n = self._case.N
        g = out["gamma"][0, :n]
        return out["x_n"][0] / g, out["w_n"][0] / g[None, :]

    def mean_goal(self, undo: Undo) -> float:
        if self.goal == "estate":
            return float(self._run(undo)["bequest_real"][0])
        found = self._searched.get(undo)
        if found is None:
            lo, _ = rule._bisect(
                self.params(undo),
                self._mean,
                self._variant,
                replay.PRIMARY,
                np.zeros(1),
                np.full(1, 2.0 * self._target),
            )
            found = self._searched[undo] = float(lo[0])
        return found

    def mean_funds_at(self, undo: Undo, need: float | None = None) -> bool:
        if need is None:
            return bool(self._run(undo)["success"][0])
        out = rule.replay_v(
            self.params(undo), self._mean, self._variant, replay.PRIMARY, need_real=need
        )
        return bool(out["success"][0])

    def mean_estate(self, undo: Undo) -> float:
        mean = replay.mean_path_of(
            self._case, self.params(undo), self._variant, replay.PRIMARY, self._tolerance
        )
        return mean.estate_after_heirs_tax

    def span_draws(self, undo: Undo, first_year: int, years: int) -> dict[str, float]:
        _, w = self._real(self._run(undo))
        span = w[:, first_year : first_year + years].sum(axis=1)
        return {name: float(span[k]) for k, name in enumerate(ACCOUNTS)}

    def later_dollars(self, undo: Undo, first_year: int) -> dict[str, float]:
        x, w = self._real(self._run(undo))
        later = w[:, first_year:].sum(axis=1)
        return {
            "conversions": float(x[first_year:].sum()),
            **{name: float(later[k]) for k, name in enumerate(ACCOUNTS)},
        }


__all__ = ["ACCOUNTS", "UNDO_VERSION", "OwlUndo"]
