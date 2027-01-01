"""Which campaign deserves a core next."""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class History:
    """Of one target and variant, with the current build."""

    weight: float
    # None if it never ran.
    hours_since: float | None
    new_edges: int
    cpu_hours: float
    # Other variants of the same target that run now.
    running: int


OVERDUE = 1e6
NEVER_RUN_RATE = 1000.0


def score(h: History, max_gap_hours: float) -> float:
    if h.hours_since is None:
        rate, waited = NEVER_RUN_RATE, max_gap_hours
    else:
        rate, waited = h.new_edges / max(h.cpu_hours, 0.1), h.hours_since
    value = h.weight * (1 + math.log2(1 + rate)) * (1 + waited / 12) / (1 + h.running)
    # The guarantee is for whole targets, so only for the main variant.
    overdue = h.weight >= 1 and h.hours_since is not None and waited > max_gap_hours
    return value + (OVERDUE if overdue else 0)
