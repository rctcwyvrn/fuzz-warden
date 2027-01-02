"""Whether a fuzzer really does what it was started for."""

from dataclasses import dataclass

from warden.campaign.observe import Observation
from warden.campaign.stats import percent


@dataclass(frozen=True)
class Expected:
    binary: str
    sequence: bool
    map_size: int
    args: tuple[str, ...]
    cpu: int
    min_stability: float


def problems(seen: Observation, expected: Expected) -> list[str]:
    """What is wrong now. Empty stats are not: they may still come."""
    if not seen.unit.active:
        return [f"it has exited: {seen.unit.result}, status {seen.unit.exit_status}"]
    if not seen.stats:
        return []
    stats, found = seen.stats, []
    if expected.binary not in seen.executables:
        found.append(f"{expected.binary} is not running")
    if int(stats["total_edges"]) != expected.map_size:
        found.append(f"the map has {stats['total_edges']} entries, not {expected.map_size}")
    if seen.mutator != expected.sequence:
        found.append("the operation mutator is " + ("loaded" if seen.mutator else "not loaded"))
    if seen.affinity != {expected.cpu}:
        found.append(f"it runs on cores {sorted(seen.affinity)}, not {expected.cpu}")
    if "persistent" not in stats.get("target_mode", ""):
        found.append("it is not persistent")
    if "-J" in expected.args:
        if "state_mode" not in stats:
            found.append("-J is not active")
        if stats.get("contract_check", "pass") != "pass":
            found.append("runs affect each other")
    if "-r0" in expected.args and "vp_start_time" not in stats:
        found.append("value profiling is not active")
    if percent(stats["stability"]) < expected.min_stability:
        found.append(f"stability is {stats['stability']}")
    return found
