"""Small graphs in one line of text."""

BARS = "▁▂▃▄▅▆▇█"


def spark(values: list[float], width: int, floor: float | None = None) -> str:
    """The means of [width] stretches of time, from [floor], or else the least value, to the greatest."""
    if not values or width < 1:
        return " " * max(width, 0)
    n = min(width, len(values))
    parts = [values[i * len(values) // n:(i + 1) * len(values) // n] for i in range(n)]
    means = [sum(p) / len(p) for p in parts]
    low, high = min(means) if floor is None else floor, max(means)
    step = (high - low) / (len(BARS) - 1) or 1
    return "".join(BARS[max(0, round((m - low) / step))] for m in means).rjust(width)
