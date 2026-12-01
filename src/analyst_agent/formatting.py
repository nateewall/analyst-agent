"""Display strings for figures. Code formats every number the model is given."""

from .contracts import Unit


def _trim(x: float) -> str:
    if abs(x - round(x)) < 0.05:
        return f"{round(x):,}"
    return f"{x:,.1f}"


def pct(value: float) -> str:
    return f"{_trim(value * 100)}%"


def points(value: float) -> str:
    text = _trim(abs(value) * 100)
    return f"{text} point" if text == "1" else f"{text} points"


def basis_points(value: float) -> str:
    count = round(abs(value) * 10_000)
    return f"{count} basis point" if count == 1 else f"{count} basis points"


def delta(value: float) -> str:
    """A difference between two shares: basis points when under one point."""
    return basis_points(value) if abs(value) < 0.01 else points(value)


def dollars(value: float) -> str:
    return f"${value:,.0f}"


def show(unit: Unit, value: float) -> str:
    """A value in its unit."""
    if unit == "percent":
        return pct(value)
    if unit == "points":
        return points(value)
    if unit == "dollars":
        return dollars(value)
    if unit == "dollars_per_year":
        return f"{dollars(value)} a year"
    if unit == "years":
        text = _trim(value)
        return f"{text} year" if text == "1" else f"{text} years"
    return _trim(value)


def show_change(unit: Unit, change: float) -> str:
    """The size of a change between two values in this unit, without its sign."""
    if unit in ("percent", "points"):
        return delta(change)
    if unit == "dollars_per_year":
        return f"{dollars(abs(change))} a year"
    return show(unit, abs(change))
