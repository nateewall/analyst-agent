"""Display strings for figures. Code formats every number the model is given."""

from .placeholders import DIMENSIONS


def _trim(x: float) -> str:
    if abs(x - round(x)) < 0.05:
        return f"{round(x)}"
    return f"{x:.1f}"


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


def plain(value: float) -> str:
    return _trim(value)


def display(dimension: str, value: float) -> str:
    unit = DIMENSIONS[dimension].unit
    if unit == "percent":
        return pct(value)
    if unit == "points":
        return points(value)
    if unit == "dollars_per_year":
        return f"{dollars(value)} a year"
    return dollars(value)
