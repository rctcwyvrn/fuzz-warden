"""Whether a harness has become better or worse."""

from collections.abc import Sequence
from dataclasses import dataclass

from warden.gate.measure import Measurement

SLOWEST = 0.5  # of the old speed


@dataclass(frozen=True)
class Comparison:
    problems: list[str]
    gained: frozenset[str]
    lost: frozenset[str]


def compare(key: str, old: Sequence[Measurement], new: Sequence[Measurement]) -> Comparison:
    """Several runs of each. [old] is empty for a new target."""
    problems = []
    if not any(m.branches for m in new):
        problems.append(f"{key}: no input reaches the library")
    known = {error for m in old for error in m.errors}
    for error, example in {e: p for m in new for e, p in m.errors.items()}.items():
        if error not in known:
            problems.append(f"{key}: fails on the library as it is, which the old harness did not: {error} ({example})")
    always = frozenset.intersection(*(m.branches for m in new))
    if not old:
        return Comparison(problems, always, frozenset())
    before, after = (sum(m.speed for m in runs) / len(runs) for runs in (old, new))
    if after < SLOWEST * before:
        problems.append(f"{key}: {after:.0f} runs per second, and it had {before:.0f}")
    return Comparison(problems, always - frozenset().union(*(m.branches for m in old)),
                      frozenset.intersection(*(m.branches for m in old)) - frozenset().union(*(m.branches for m in new)))
