"""Runs a saved crash or hang again, and says what it is."""

import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from warden.crashes.error import error_of
from warden.crashes.reached import reached
from warden.crashes.shrink import shrink
from warden.planted.replay import replay
from warden.target.manifest import manifest

TIMES = 3
# A replay that takes longer is not worth shrinking.
QUICK = 1.0
SLOW = 5.0
SHRINK_SECONDS = 30


@dataclass(frozen=True)
class Verdict:
    kind: str  # crash, slow, unstable or fine
    error: str
    functions: frozenset[str]
    data: bytes


def examine(store_path: Path, fuzzer: str, location: str, operations: bool, data: bytes,
            hang: bool) -> Verdict:
    with tempfile.TemporaryDirectory() as work:
        file = Path(work) / "input"

        def error(candidate: bytes) -> str | None:
            file.write_bytes(candidate)
            passes, output = replay(store_path, fuzzer, location, file)
            return None if passes else error_of(store_path, output.replace(str(file), "FILE"))

        return judge(error, lambda d: reached(store_path, fuzzer, location, d),
                     manifest(store_path).separator if operations else None, data, hang)


def judge(error: Callable[[bytes], str | None], functions: Callable[[bytes], frozenset[str]],
          separator: bytes | None, data: bytes, hang: bool) -> Verdict:
    began = time.monotonic()
    first = error(data)
    took = time.monotonic() - began
    if first is None and hang:
        kind = "slow" if took > SLOW else "fine"
        return Verdict(kind, f"passes, but takes more than {SLOW:.0f} s" if kind == "slow" else "", frozenset(), data)
    if first is not None and took > QUICK:
        return Verdict("slow", first, frozenset(), data)
    errors = [first] + [error(data) for _ in range(TIMES - 1)]
    if len(set(errors)) > 1 or first is None:
        seen = sorted({e or "passes" for e in errors})
        return Verdict("unstable", " or ".join(seen), frozenset(), data)
    smaller, _ = shrink(data, separator, lambda d: error(d) == first, SHRINK_SECONDS)
    return Verdict("crash", first, functions(smaller), smaller)
