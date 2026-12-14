"""A hard stop on what the model-backed policy spends, kept across runs.

Every model call goes through a `SpendLedger`, a JSON-lines file that persists across
runs and processes. Each attempt the policy sends (it retries itself, so every attempt
is seen):

1. **Reserve** the attempt's worst case before it is sent: the whole prompt read as one
   token per byte and the reply at ``max_tokens``, at the highest price modifier that
   can apply (US-only inference). If what has been spent, plus what is reserved, plus
   this would pass the cap, the attempt is not sent: `SpendCapReached`.
2. **Settle** at the attempt's price from the usage reported (input, output, cache
   writes and reads, the inference region; thinking tokens are already inside output).
   A reply with no usage, or with a price modifier not known here, is settled at its
   reservation. An attempt that failed is settled at nothing when the API refused it (a
   4xx status, which is not billed) and at its reservation otherwise (a timeout or
   dropped connection may have been billed).

A reservation never settled (the process died mid-call) keeps counting, and a write
that did not finish is dropped (a reservation that could not be written was never sent;
a settlement that could not be written leaves its reservation counting), so the ledger
overstates rather than understates. A line it cannot read stops every call until it is
fixed (`SpendLedgerCorrupt`). The cap is the ledger's, so it holds across runs only
while the ledger file is kept: a new or lost ledger has spent nothing. A run that keeps
its own log can count the log's spend back in (`SpendLedger.catch_up`). The Anthropic
Console's own spend limit is the backstop for anything the ledger cannot see.

Prices are per million tokens. The default model's list prices are built in (from the
Claude API pricing table, cached 2026-11-03); any other model needs its prices set in
the settings, or the model-backed policy refuses to start with the stop on.
"""

import json
import math
import os
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..config import DEFAULT_MODEL, Settings
from ..plugins import PluginError

# Cache writes cost 1.25x the input price for 5 minutes and 2x for 1 hour; a write
# reported without its duration is charged as 1 hour. Cache reads cost 0.1x.
CACHE_WRITE_5M, CACHE_WRITE_1H, CACHE_READ = 1.25, 2.0, 0.1
# The price multiplier for the region inference ran in (usage ``inference_geo``): US-only
# inference costs 1.1x. Any region not listed is settled at the reservation.
GEO_PRICE: Mapping[str | None, float] = {None: 1.0, "": 1.0, "global": 1.0, "us": 1.1}
WORST_GEO = max(GEO_PRICE.values())
# Framing the messages adds a few tokens the prompt's bytes do not count.
FRAMING_TOKENS = 200


def _finite(name: str, value: float) -> float:
    if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a finite number, not negative: {value!r}")
    return float(value)


@dataclass(frozen=True)
class Price:
    """USD per million tokens. Above ``long_after`` input tokens a request is billed at
    the long-context prices, on all its tokens."""

    input: float
    output: float
    long_input: float | None = None
    long_output: float | None = None
    long_after: int | None = None

    def __post_init__(self) -> None:
        for name in ("input", "output", "long_input", "long_output"):
            if getattr(self, name) is not None:
                _finite(f"the {name} price", getattr(self, name))

    def rates(self, input_tokens: int) -> tuple[float, float]:
        if self.long_after is not None and input_tokens > self.long_after:
            return (self.long_input or self.input, self.long_output or self.output)
        return (self.input, self.output)


# The default model: $0.10 in and $0.50 out, and $0.50 / $2.50 above 100K input tokens.
KNOWN_PRICES: Mapping[str, Price] = {
    DEFAULT_MODEL: Price(0.10, 0.50, long_input=0.50, long_output=2.50, long_after=100_000),
}


class SpendStop(RuntimeError):
    """The spend stop: no model call is sent, and the run stops."""


class SpendCapReached(SpendStop):
    """The call was not sent: it could take the ledger past the cap."""


class SpendLedgerCorrupt(SpendStop):
    """A ledger line cannot be read, so the spend so far is unknown and nothing is sent."""


class SpendLedgerUnusable(SpendStop):
    """The ledger could not be read or written (a file error, or no file locks), so the
    spend so far is not known and nothing more is sent."""


class UnpricedUsage(ValueError):
    """The usage carries a price modifier this module does not know."""


def price_for(settings: Settings) -> Price:
    """The configured prices, or the default model's; refuse a model with neither."""
    if settings.price_input_per_mtok is not None or settings.price_output_per_mtok is not None:
        if settings.price_input_per_mtok is None or settings.price_output_per_mtok is None:
            raise PluginError(
                "set both ANALYST_AGENT_PRICE_INPUT_PER_MTOK and ..._OUTPUT_PER_MTOK, or neither"
            )
        return Price(settings.price_input_per_mtok, settings.price_output_per_mtok)
    if settings.model in KNOWN_PRICES:
        return KNOWN_PRICES[settings.model]
    raise PluginError(
        f"no price is known for model {settings.model!r}, so the spend cap cannot hold: set "
        "ANALYST_AGENT_PRICE_INPUT_PER_MTOK and ANALYST_AGENT_PRICE_OUTPUT_PER_MTOK (USD per "
        "million tokens), or ANALYST_AGENT_SPEND_CAP_USD=off"
    )


def cost_of(usage: Mapping[str, Any], price: Price) -> float:
    """USD for one reply, from Anthropic's raw usage (``response_metadata["usage"]``).

    ``input_tokens`` there excludes cache reads and writes, which are listed apart.
    Raises `UnpricedUsage` for an inference region not in `GEO_PRICE`."""
    geo = usage.get("inference_geo")
    if geo not in GEO_PRICE:
        raise UnpricedUsage(f"no price multiplier is known for inference_geo {geo!r}")
    base = int(usage.get("input_tokens") or 0)
    read = int(usage.get("cache_read_input_tokens") or 0)
    written = int(usage.get("cache_creation_input_tokens") or 0)
    split = usage.get("cache_creation") or {}
    w5 = int(split.get("ephemeral_5m_input_tokens") or 0)
    w1 = int(split.get("ephemeral_1h_input_tokens") or 0)
    unsplit = max(0, written - w5 - w1)
    output = int(usage.get("output_tokens") or 0)
    rate_in, rate_out = price.rates(base + read + written)
    tokens_in = base + read * CACHE_READ + w5 * CACHE_WRITE_5M + (w1 + unsplit) * CACHE_WRITE_1H
    return GEO_PRICE[geo] * (tokens_in * rate_in + output * rate_out) / 1_000_000


def worst_case(prompt_bytes: int, max_tokens: int, attempts: int, price: Price) -> float:
    """The most ``attempts`` attempts can cost: one token per byte, a full reply each, in
    the dearest region."""
    tokens_in = prompt_bytes + FRAMING_TOKENS
    rate_in, rate_out = price.rates(tokens_in)
    return attempts * WORST_GEO * (tokens_in * rate_in + max_tokens * rate_out) / 1_000_000


def cap_text(usd: float) -> str:
    """A cap as the messages show it: in cents, or to a hundredth of a cent when it is
    not a whole number of cents."""
    return f"{usd:,.2f}" if round(usd, 2) == usd else f"{usd:,.4f}"


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _flock(handle, exclusive: bool) -> None:
    try:
        import fcntl
    except ImportError as error:  # not a POSIX system
        raise PluginError(
            "the spend ledger needs POSIX file locks (fcntl), which this platform does not "
            "have; set ANALYST_AGENT_SPEND_CAP_USD=off to run without the stop"
        ) from error
    fcntl.flock(handle, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)


def _unlock(handle) -> None:
    import fcntl

    fcntl.flock(handle, fcntl.LOCK_UN)


class SpendLedger:
    """The spend so far, in a JSON-lines file shared by every run and process."""

    def __init__(self, path: str | os.PathLike, cap_usd: float, price: Price) -> None:
        self.path = Path(os.path.expanduser(str(path)))
        self.cap_usd = _finite("the spend cap", cap_usd)
        self.price = price

    @classmethod
    def from_settings(cls, settings: Settings) -> "SpendLedger | None":
        if settings.spend_cap_usd is None:
            return None
        return cls(settings.spend_ledger_path, settings.spend_cap_usd, price_for(settings))

    # the file --------------------------------------------------------------------------

    def _entry(self, number: int, line: bytes) -> dict:
        """One line, checked: a line that cannot be read stops the ledger."""
        try:
            entry = json.loads(line)
            if entry["kind"] not in ("reserve", "settle") or not isinstance(entry["id"], str):
                raise ValueError("an entry's kind must be reserve or settle, with a string id")
            entry["usd"] = _finite("usd", entry["usd"])
        except (ValueError, KeyError, TypeError) as error:
            raise SpendLedgerCorrupt(
                f"line {number} of the spend ledger {self.path} cannot be read "
                f"({type(error).__name__}: {error}); no model call is sent until it is fixed"
            ) from None
        return entry

    def _load(self, handle) -> tuple[list[dict], int | None]:
        """The entries, and where an unfinished last write starts (None if there is none).

        A last line with no newline is a write that did not finish. If it reads as a whole
        entry it counts; otherwise it is left out. Leaving it out cannot understate: a
        reservation whose write failed was never sent, and a settlement whose write failed
        leaves its reservation counting."""
        handle.seek(0)
        data = handle.read()
        *lines, tail = data.split(b"\n")
        entries = [self._entry(n, line) for n, line in enumerate(lines, 1) if line.strip()]
        if not tail.strip():
            return entries, None
        try:
            entries.append(self._entry(len(lines) + 1, tail))
        except SpendLedgerCorrupt:
            return entries, len(data) - len(tail)
        return entries, len(data)

    @staticmethod
    def _total(entries: list[dict]) -> tuple[float, float]:
        """(settled, still reserved) in USD."""
        settled: dict[str, float] = {}
        reserved: dict[str, float] = {}
        for entry in entries:
            (settled if entry["kind"] == "settle" else reserved)[entry["id"]] = entry["usd"]
        open_ = sum(usd for key, usd in reserved.items() if key not in settled)
        return sum(settled.values()), open_

    def _write(self, decide) -> None:
        """Under the exclusive lock: read the ledger, let ``decide(entries)`` return the
        entry to add (or raise, or return None to add nothing), and append it."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a+b") as handle:
            _flock(handle, exclusive=True)
            try:
                entries, unfinished = self._load(handle)
                entry = decide(entries)
                if entry is None:
                    return
                line = json.dumps(entry, sort_keys=True, allow_nan=False).encode() + b"\n"
                if unfinished is not None:
                    size = os.fstat(handle.fileno()).st_size
                    if unfinished < size:  # a partial line: drop it
                        os.ftruncate(handle.fileno(), unfinished)
                    else:  # a whole entry missing its newline: end it
                        line = b"\n" + line
                handle.write(line)
                handle.flush()
                os.fsync(handle.fileno())
            finally:
                _unlock(handle)

    def _read(self) -> list[dict]:
        if not self.path.exists():
            return []
        with open(self.path, "rb") as handle:
            _flock(handle, exclusive=False)
            try:
                return self._load(handle)[0]
            finally:
                _unlock(handle)

    # the two steps -----------------------------------------------------------------------

    def spent(self) -> tuple[float, float]:
        """(settled, still reserved) in USD. A missing ledger has spent nothing."""
        return self._total(self._read())

    def entries(self) -> list[dict]:
        """Every entry, in order (a missing ledger has none)."""
        return self._read()

    def catch_up(self, recorded_usd: float, **detail: Any) -> float:
        """Count spend recorded elsewhere (a run's log) that this ledger does not hold.

        A ledger that is new, or was lost, has spent nothing, while the logs of earlier
        runs show what they cost. If what the ledger has settled and holds is less than
        ``recorded_usd``, the difference is settled now, so the cap counts it; otherwise
        nothing is added. Returns the USD added."""
        recorded_usd = _finite("recorded spend", recorded_usd)
        added = 0.0
        if recorded_usd <= 0:
            return added

        def decide(entries: list[dict]) -> dict | None:
            nonlocal added
            settled, held = self._total(entries)
            missing = recorded_usd - settled - held
            if missing <= 1e-9:
                return None
            added = missing
            return {
                "kind": "settle",
                "id": uuid.uuid4().hex,
                "usd": missing,
                "at": _now(),
                "basis": "spend recorded in a log that this ledger did not hold",
                **detail,
            }

        self._write(decide)
        return added

    def reserve(self, usd: float, **detail: Any) -> str:
        """Hold ``usd`` for one attempt, or raise `SpendCapReached` without holding it."""
        usd = _finite("a reservation", usd)
        key = uuid.uuid4().hex

        def decide(entries: list[dict]) -> dict:
            settled, held = self._total(entries)
            if settled + held + usd > self.cap_usd:
                raise SpendCapReached(
                    f"the model call was not sent: ${settled:,.4f} spent and ${held:,.4f} held "
                    f"of the ${cap_text(self.cap_usd)} cap, and this attempt could cost "
                    f"${usd:,.4f} (ledger {self.path})"
                )
            return {"kind": "reserve", "id": key, "usd": usd, "at": _now(), **detail}

        self._write(decide)
        return key

    def settle(self, key: str, usd: float, **detail: Any) -> float:
        """Record what the reserved attempt cost. Returns ``usd``."""
        usd = _finite("a settlement", usd)
        self._write(lambda _: {"kind": "settle", "id": key, "usd": usd, "at": _now(), **detail})
        return usd

    def reserved(self, key: str) -> float:
        for entry in self._read():
            if entry["kind"] == "reserve" and entry["id"] == key:
                return entry["usd"]
        raise KeyError(key)
