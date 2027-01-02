"""Reads the settings, such as example.toml."""

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

# afl-fuzz's options that do nothing unless the fuzzer was built for them, as INTERFACE.md names them.
ABILITIES = {"-J": "state", "-r0": "values"}


@dataclass(frozen=True)
class Variant:
    name: str
    weight: float
    args: tuple[str, ...]


@dataclass(frozen=True)
class Package:
    args: tuple[str, ...] = ()
    environment: dict[str, str] = field(default_factory=dict)
    # Exceptions, for harnesses whose runs differ for a known reason.
    min_stability: float | None = None
    without: tuple[str, ...] = ()  # variants that it does not run
    skip: tuple[str, ...] = ()  # targets that get no core, as FILE/TEST


@dataclass(frozen=True)
class OpenCode:
    program: str  # opencode, or a path to it
    base_url: str
    model: str
    api_key_file: Path  # holds the Tinfoil key; kept outside the repository
    first: bool  # it starts, and Claude takes over; otherwise the other way round
    usd_a_day: float  # in any 24 hours; then the agents pause


@dataclass(frozen=True)
class Agent:
    model: str
    planner_sessions: int  # in 24 hours
    worker_sessions: int  # in 24 hours, of all other roles together, except reviewers
    session_minutes: float
    session_usd: float  # as Claude Code counts it, also on a subscription
    limit_pause_minutes: float  # after the account's own limit was hit
    cores: tuple[int, ...]  # besides those of the daemon
    branch: str  # where accepted changes go; brought up to date with main
    push_to: str | None = None  # a private repository that gets the branch whenever it changes; see merge/push.py
    opencode: OpenCode | None = None  # another model, which shares the work with Claude; see agent/order.py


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
    packages: dict[str, Package]
    agent: Agent | None = None  # without it, no model is ever called


def load(path: Path) -> Config:
    raw = tomllib.loads(Path(path).read_text())
    variants = {
        name: Variant(name, float(v["weight"]), tuple(v["args"]))
        for name, v in raw.pop("variants").items()
    }
    packages = {
        name: Package(tuple(p.pop("args", ())), p.pop("environment", {}),
                      p.pop("min_stability", None), tuple(p.pop("without", ())), tuple(p.pop("skip", ())))
        for name, p in raw["packages"].items()
    }
    if unknown := {key for p in raw.pop("packages").values() for key in p}:
        raise ValueError(f"unknown settings of packages: {sorted(unknown)}")
    if unknown := {v for p in packages.values() for v in p.without} - variants.keys():
        raise ValueError(f"no such variants: {sorted(unknown)}")
    for key in ("state", "source"):
        raw[key] = Path(raw[key]).expanduser()
    raw["cores"] = tuple(raw["cores"])
    if len(set(raw["cores"])) != len(raw["cores"]):
        raise ValueError("a core is listed twice")
    agent = None
    if "agent" in raw:
        settings = raw.pop("agent")
        opencode = settings.pop("opencode", None)
        if opencode is not None:
            opencode = OpenCode(**opencode | {"api_key_file": Path(opencode["api_key_file"]).expanduser()})
            if opencode.usd_a_day <= 0:
                raise ValueError("usd_a_day of [agent.opencode] has to be more than 0")
        agent = Agent(**settings | {"cores": tuple(settings["cores"]), "opencode": opencode})
        if not agent.cores or len(set(agent.cores)) != len(agent.cores) or set(agent.cores) & set(raw["cores"]):
            raise ValueError("the agent needs cores of its own, each listed once")
    return Config(**raw, variants=variants, packages=packages, agent=agent)
