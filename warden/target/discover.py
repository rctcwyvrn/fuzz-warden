"""The targets of a built package."""

from dataclasses import dataclass
from pathlib import Path

from warden.target.manifest import manifest


@dataclass(frozen=True)
class Target:
    key: str
    fuzzer: str
    location: str
    sequence: bool
    map_size: int


def discover(package: str, store_path: Path) -> list[Target]:
    return [Target(f"{package}/{t.name}", t.program, t.location, t.operations, t.map_size)
            for t in manifest(store_path).targets]
