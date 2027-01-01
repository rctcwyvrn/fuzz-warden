"""Reads what afl-fuzz says about itself."""

from pathlib import Path


def read_stats(path: Path) -> dict[str, str]:
    """Empty if there is no complete file."""
    try:
        text = path.read_text(errors="replace")
    except FileNotFoundError:
        return {}
    stats = {}
    for line in text.splitlines():
        key, colon, value = line.partition(":")
        if colon:
            stats[key.strip()] = value.strip()
    return stats if {"fuzzer_pid", "execs_done", "total_edges", "command_line"} <= stats.keys() else {}


def percent(text: str) -> float:
    return float(text.rstrip("%"))
