"""Where each panel goes."""

from typing import NamedTuple

WIDE, HIGH = 100, 28  # the smallest screen that shows all panels but those of the agents
BAND = 8  # rows for the agents: a line for each of the six, and the borders


class Box(NamedTuple):
    x: int
    y: int
    width: int
    height: int


def layout(width: int, height: int, cores: int, agents: bool = False, only: str | None = None) -> dict[str, Box]:
    """Covers everything but the first and the last row. One panel alone if the screen is small, or [only] is given."""
    body = height - 2
    if only is not None:
        return {only: Box(0, 1, width, body)}
    band = BAND if agents else 0
    top = min(cores + 2, (body - band) // 3)
    rest, below = body - band - top, 1 + top + band
    low = max(5, rest // 4)
    first = (rest - low + 1) // 2
    second = rest - low - first
    half = width // 2
    beside = {"agents": Box(0, 1 + top, half, band), "models": Box(half, 1 + top, width - half, band)} if agents else {}
    return beside | {
        "cores": Box(0, 1, width, top),
        "targets": Box(0, below, half, first), "crashes": Box(half, below, width - half, first),
        "jobs": Box(0, below + first, half, second), "findings": Box(half, below + first, width - half, second),
        "events": Box(0, below + first + second, width, low)}


def spare(height: int, agents: bool = False) -> int:
    """Rows that all panels together do not need."""
    return height - HIGH - (BAND if agents else 0)


def small(width: int, height: int, agents: bool = False) -> bool:
    return width < WIDE or spare(height, agents) < 0
