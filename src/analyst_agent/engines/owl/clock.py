"""The date Owl treats as today, pinned for the whole process.

Owl starts every plan in the year it reads as today, and reads today itself in more
than a dozen places: building the plan, Social Security and pensions, the tax tables,
the year the Roth conversion window opens. A plan run on 6 December and on 2 January
would start in different years and give different figures. So the adapter pins the
date: `pin` replaces ``date`` in every Owl module that imports it with a class whose
``today()`` returns the pinned day, and the adapter's own year checks read `today()`
here. Unpinned, both read the real date, as Owl does on its own.

The pin is process-wide, because Owl's modules are. Changing it while one is in place
is refused (`PinConflict`), except inside `pinned`, which tests use and which restores
the previous state on exit. Owl's paths run in threads of one process, so they all see
the same pin.

This module does not import Owl until a pin is applied, so code that only needs the
planning year (the fixtures) can read `today()` without the ``owl`` extra installed.
"""

import datetime
import importlib
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager

_REAL_DATE = datetime.date

# Every Owl module that does ``from datetime import date``, for the Owl version the
# adapter pins (tests check that this list covers the installed Owl). The assistant
# and command-line modules are not used by the adapter and are left alone.
OWL_DATE_MODULES = (
    "owlplanner.plan",
    "owlplanner.socialsecurity",
    "owlplanner.pension",
    "owlplanner.debts",
    "owlplanner.fixedassets",
    "owlplanner.hfp_io",
    "owlplanner.tax_federal",
    "owlplanner.tax_state",
    "owlplanner.utils",
    "owlplanner.config.plan_bridge",
    "owlplanner.config.ui_bridge",
    "owlplanner.config.defaults",
    "owlplanner.config.toml_io",
)


class PinConflict(RuntimeError):
    """A different planning date was asked for while one is pinned in this process."""


class _DateMeta(type):
    # A pinned class still recognises real dates, so Owl's isinstance checks hold.
    def __instancecheck__(cls, obj: object) -> bool:
        return isinstance(obj, _REAL_DATE)

    def __subclasscheck__(cls, sub: type) -> bool:
        return issubclass(sub, _REAL_DATE)


def _pinned_date_class(day: datetime.date) -> type:
    class PinnedDate(_REAL_DATE, metaclass=_DateMeta):
        pinned = day

        @classmethod
        def today(cls) -> datetime.date:
            return _REAL_DATE(day.year, day.month, day.day)

    return PinnedDate


_lock = threading.Lock()
_pin: datetime.date | None = None


def today() -> datetime.date:
    """The date the adapter and Owl treat as today: the pin, or the real date."""
    return _pin if _pin is not None else _REAL_DATE.today()


def current_pin() -> datetime.date | None:
    return _pin


def _apply(day: datetime.date | None) -> None:
    global _pin
    replacement = _REAL_DATE if day is None else _pinned_date_class(day)
    for name in OWL_DATE_MODULES:
        module = sys.modules.get(name) or importlib.import_module(name)
        current = getattr(module, "date", None)
        if current is not _REAL_DATE and not hasattr(current, "pinned"):
            raise RuntimeError(f"{name}.date is not datetime.date: Owl changed; check the pin")
        module.date = replacement
    _pin = day


def pin(day: datetime.date | None) -> None:
    """Pin Owl's today to ``day`` for this process (None: the real date).

    Asking again for the date already in place does nothing. Asking for another one
    raises `PinConflict`: an engine already built would start reading a different year.
    """
    with _lock:
        if day == _pin:
            if day is not None:
                _apply(day)  # also covers Owl modules imported since
            return
        if _pin is not None:
            raise PinConflict(
                f"Owl's date is pinned to {_pin.isoformat()} in this process; "
                f"{'the real date' if day is None else day.isoformat()} was asked for"
            )
        _apply(day)


@contextmanager
def pinned(day: datetime.date | None) -> Iterator[None]:
    """Pin Owl's today inside a block, then restore what was in place."""
    with _lock:
        before = _pin
        _apply(day)
    try:
        yield
    finally:
        with _lock:
            _apply(before)
