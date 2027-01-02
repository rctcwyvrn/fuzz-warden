"""Makes an input smaller while it fails in the same way."""

import time
from collections.abc import Callable, Sequence


class OutOfTime(Exception):
    pass


def fewest(items: Sequence, same: Callable[[Sequence], bool]) -> Sequence:
    """Removes ever smaller runs of items, until no single one can go."""
    step = max(1, len(items))
    while True:
        at, removed = 0, False
        while at < len(items):
            fewer = items[:at] + items[at + step:]
            if same(fewer):
                items, removed = fewer, True
            else:
                at += step
        if step == 1 and not removed:
            return items
        step = max(1, step // 2)


def shrink(data: bytes, separator: bytes | None, same: Callable[[bytes], bool], seconds: float) -> tuple[bytes, bool]:
    """The smaller input, and whether it was done in time."""
    until, best = time.monotonic() + seconds, data

    def still(candidate: bytes) -> bool:
        nonlocal best
        if time.monotonic() > until:
            raise OutOfTime
        # afl-fuzz does not run an empty input.
        if not candidate or not same(candidate):
            return False
        best = candidate
        return True

    try:
        if separator is None:
            return bytes(fewest(data, still)), True
        # Whole operations first: most are not needed, and each takes many bytes with it.
        parts = fewest(data.split(separator), lambda parts: still(separator.join(parts)))
        for i in range(len(parts)):
            before, after = parts[:i], parts[i + 1:]
            part = fewest(parts[i], lambda p, b=before, a=after: still(separator.join([*b, p, *a])))
            parts = [*before, part, *after]
        return separator.join(parts), True
    except OutOfTime:
        return best, False
