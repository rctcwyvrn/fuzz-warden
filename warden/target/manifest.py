"""What a built package says about itself. See INTERFACE.md."""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

VERSION = 1


class NoManifest(RuntimeError):
    pass


@dataclass(frozen=True)
class Entry:
    name: str  # without the package; stays the same when the harness is edited
    program: str
    location: str
    map_size: int
    operations: bool


@dataclass(frozen=True)
class Manifest:
    language: str
    aflplusplus: Path
    abilities: frozenset[str]
    harness: frozenset[str]
    general: frozenset[str]
    separator: bytes | None  # between operations, and None if no target takes any
    mutator: str | None
    limits_memory: bool  # replays end themselves if they use too much, and cannot start with a limit of ours
    targets: tuple[Entry, ...]


@lru_cache(maxsize=256)
def manifest(store_path: Path) -> Manifest:
    """What is in the store never changes, so each is read once."""
    try:
        raw = json.loads((store_path / "share/fuzz/manifest.json").read_text())
    except FileNotFoundError:
        raise NoManifest(f"{store_path} has no manifest: build it with a newer version of its fuzzer") from None
    if raw["interface"] != VERSION:
        raise NoManifest(f"{store_path} has version {raw['interface']} of the interface, and not {VERSION}")
    operations = raw.get("operations")
    found = Manifest(
        raw["language"], Path(raw["aflplusplus"]), frozenset(raw["abilities"]), frozenset(raw["harness"]), frozenset(raw["general"]),
        bytes.fromhex(operations["separator"]) if operations else None, operations["mutator"] if operations else None,
        raw.get("limits_memory", False),
        tuple(Entry(**t) for t in raw["targets"]))
    if len({t.name for t in found.targets}) != len(found.targets):
        raise NoManifest(f"{store_path} has two targets with one name")
    if operations is None and any(t.operations for t in found.targets):
        raise NoManifest(f"{store_path} has targets that take operations, and does not say what separates them")
    return found
