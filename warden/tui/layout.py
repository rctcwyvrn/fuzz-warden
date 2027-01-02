"""Where each panel goes."""

from typing import NamedTuple

WIDE, HIGH = 100, 28  # the smallest screen that shows all panels


class Box(NamedTuple):
    x: int
    y: int
    width: int
    height: int


def layout(width: int, height: int, cores: int, only: str | None = None) -> dict[str, Box]:
    """Covers everything but the first and the last row. One panel alone if the screen is small, or [only] is given."""
    body = height - 2
    if only is not None:
        return {only: Box(0, 1, width, body)}
    top = min(cores + 2, body // 3)
    low = max(5, (body - top) // 4)
    first = (body - top - low + 1) // 2
    second = body - top - low - first
    half = width // 2
    return {
        "cores": Box(0, 1, width, top),
        "targets": Box(0, 1 + top, half, first), "crashes": Box(half, 1 + top, width - half, first),
        "jobs": Box(0, 1 + top + first, half, second), "findings": Box(half, 1 + top + first, width - half, second),
        "events": Box(0, 1 + top + first + second, width, low)}


def small(width: int, height: int) -> bool:
    return width < WIDE or height < HIGH
