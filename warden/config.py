"""Reads warden.toml."""

import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Variant:
    name: str
    weight: float
    args: tuple[str, ...]


@dataclass(frozen=True)
class Config:
    state: Path
    source: Path
    unit_prefix: str
    cores: tuple[int, ...]
    memory_max: str
    lease_minutes: float
    grace_seconds: float
    stall_seconds: float
    min_stability: float
    max_failures: int
    max_gap_hours: float
    variants: dict[str, Variant]
    packages: dict[str, tuple[str, ...]]


def load(path: Path) -> Config:
    raw = tomllib.loads(Path(path).read_text())
    variants = {
        name: Variant(name, float(v["weight"]), tuple(v["args"]))
        for name, v in raw.pop("variants").items()
    }
    packages = {name: tuple(p["args"]) for name, p in raw.pop("packages").items()}
    for key in ("state", "source"):
        raw[key] = Path(raw[key]).expanduser()
    raw["cores"] = tuple(raw["cores"])
    if len(set(raw["cores"])) != len(raw["cores"]):
        raise ValueError("a core is listed twice")
    return Config(**raw, variants=variants, packages=packages)
