"""F3. Shock bank: the simulator's random draws, stored once per market set.

Every strategy and every scenario runs on the same underlying draws, so differences
are paired and reproducible. The bank has two forms because the simulator has two
draw modes:

- parametric: stored standard-normal shocks by path, year and factor. A scenario's
  returns are a fixed transform of them (mean, volatility, correlation).
- resampled: stored indices into a history of yearly returns. A scenario's returns
  are the drawn history, shifted and rescaled.

The base market set stays locked. Scenario market sets are only ever produced here,
by code, from the bank and a scenario's assumption values.
"""

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass, field
from functools import cached_property

import numpy as np

from ..placeholders import MarketSet


@dataclass(frozen=True)
class MarketSetSpec:
    name: str
    paths: int
    years: int
    seed: int
    factors: tuple[str, ...] = ("portfolio",)


@dataclass(frozen=True)
class ShockBank:
    spec: MarketSetSpec
    # Yearly returns by factor, shape (history years, factors). Needed for resampling.
    history: np.ndarray | None = field(default=None, compare=False)
    # Years drawn together in the resampled mode, to keep some serial structure.
    block: int = 1

    @classmethod
    def for_market_set(
        cls,
        market_set: MarketSet,
        years: int,
        factors: Sequence[str] = ("portfolio",),
        history: np.ndarray | None = None,
        block: int = 1,
    ) -> "ShockBank":
        """The bank for one of the run's market sets (`placeholders.MARKET_SETS`).

        Name, path count and seed come from the market set, so the single run and the
        counterfactual tools draw from the same stored shocks. ``years`` is the plan's
        horizon.
        """
        spec = MarketSetSpec(
            market_set.name, market_set.paths, years, market_set.seed, tuple(factors)
        )
        return cls(spec, history=history, block=block)

    @cached_property
    def fingerprint(self) -> str:
        """Identifies the stored draws themselves.

        It covers the factor names, the block length, the history and a digest of the
        drawn values, so a numpy upgrade that changes the generated draws under the
        same seed also changes the fingerprint, and so every cached run and run ID.
        """
        s = self.spec
        digest = hashlib.sha256(repr((s.factors, self.block)).encode())
        digest.update(np.ascontiguousarray(self.z).tobytes())
        if self.history is not None:
            history = np.ascontiguousarray(self.history, dtype=float)
            digest.update(repr(history.shape).encode())
            digest.update(history.tobytes())
            digest.update(np.ascontiguousarray(self.indices).tobytes())
        return f"{s.name}:{s.seed}:{s.paths}x{s.years}x{len(s.factors)}:{digest.hexdigest()[:10]}"

    @cached_property
    def _streams(self) -> tuple[np.random.SeedSequence, np.random.SeedSequence]:
        # One independent stream per draw mode, both fixed by the market set's seed.
        normal, resample = np.random.SeedSequence(self.spec.seed).spawn(2)
        return normal, resample

    @cached_property
    def z(self) -> np.ndarray:
        """Standard-normal shocks, shape (paths, years, factors)."""
        s = self.spec
        rng = np.random.default_rng(self._streams[0])
        return rng.standard_normal((s.paths, s.years, len(s.factors)))

    @cached_property
    def indices(self) -> np.ndarray:
        """Rows of the history drawn for each path and year, shape (paths, years)."""
        if self.history is None:
            raise ValueError("the resampled draw mode needs a return history")
        s = self.spec
        rng = np.random.default_rng(self._streams[1])
        length = len(self.history)
        blocks = -(-s.years // self.block)
        starts = rng.integers(0, length, size=(s.paths, blocks))
        offsets = np.arange(self.block)
        rows = (starts[:, :, None] + offsets[None, None, :]) % length
        return rows.reshape(s.paths, blocks * self.block)[:, : s.years]

    def parametric(
        self,
        mean: float | np.ndarray,
        volatility: float | np.ndarray,
        correlation: np.ndarray | None = None,
    ) -> np.ndarray:
        """Returns under a parametric model, shape (paths, years, factors)."""
        z = self.z
        if correlation is not None:
            z = z @ np.linalg.cholesky(np.asarray(correlation, dtype=float)).T
        return np.asarray(mean, dtype=float) + np.asarray(volatility, dtype=float) * z

    def resampled(
        self, shift: float | np.ndarray = 0.0, scale: float | np.ndarray = 1.0
    ) -> np.ndarray:
        """Returns drawn from history, shape (paths, years, factors).

        ``shift`` moves the level. ``scale`` stretches each return about the history's
        mean, which changes volatility and leaves the level alone.
        """
        history = np.asarray(self.history, dtype=float)
        if history.ndim == 1:
            history = history[:, None]
        center = history.mean(axis=0)
        drawn = history[self.indices]
        # Written so that the base case (scale 1, shift 0) returns the history exactly.
        return drawn + (np.asarray(scale, dtype=float) - 1.0) * (drawn - center) + shift
