"""Measures a running fuzzer, from systemd, /proc and its stats."""

import os
from dataclasses import dataclass
from pathlib import Path

from warden.campaign.stats import read_stats
from warden.campaign.unit import Unit, show


@dataclass(frozen=True)
class Observation:
    unit: Unit
    # Only if they come from a process of this unit, and not from an earlier lease.
    stats: dict[str, str]
    executables: frozenset[str]
    mutator: bool
    affinity: frozenset[int]


def executable(pid: int) -> str | None:
    try:
        return os.readlink(f"/proc/{pid}/exe")
    except OSError:
        return None


def observe(unit_name: str, stats_path: Path, mutator_path: str | None = None) -> Observation:
    unit = show(unit_name)
    stats = read_stats(stats_path)
    if not stats or int(stats["fuzzer_pid"]) not in unit.pids:
        stats = {}
    mutator, affinity = False, frozenset()
    if stats:
        pid = int(stats["fuzzer_pid"])
        try:
            mutator = mutator_path is not None and mutator_path in Path(f"/proc/{pid}/maps").read_text()
            affinity = frozenset(os.sched_getaffinity(pid))
        except OSError:
            pass
    executables = frozenset(filter(None, map(executable, unit.pids)))
    return Observation(unit, stats, executables, mutator, affinity)
