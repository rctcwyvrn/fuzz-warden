"""Reads the settings, such as example.toml."""

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from warden.agent.model import Model, models, roles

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
class Summary:
    model: str
    every_minutes: float  # also after every attempt of an agent
    sessions: int  # in 24 hours
    session_minutes: float
    session_usd: float


@dataclass(frozen=True)
class Agent:
    models: dict[str, Model]
    roles: dict[str, tuple[str, ...]]  # the primary model of each, and then the fallback
    planner_sessions: int  # in 24 hours
    worker_sessions: int  # in 24 hours, of all other roles together, except reviewers
    session_minutes: float
    session_usd: float  # for each model; Claude Code counts it also on a subscription
    limit_pause_minutes: float  # of a model whose account hit a limit
    cores: tuple[int, ...]  # besides those of the daemon
    branch: str  # where accepted changes go; brought up to date with main
    borrow: tuple[int, ...] = ()  # of the daemon's cores, while the gate measures; see rotation/borrow.py
    summary: Summary | None = None  # without it, nobody writes the status of the campaign
    push_to: str | None = None  # a private repository that gets the branch whenever it changes; see merge/push.py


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
        if settings.keys() & {"model", "opencode"} or not settings.keys() >= {"models", "roles"}:
            raise ValueError("[agent] does not say which model each agent uses: run `warden setup-agents`")
        known = models(settings["models"])
        summary = Summary(**settings["summary"]) if "summary" in settings else None
        if summary and (summary.model not in known or summary.every_minutes <= 0):
            raise ValueError("[agent.summary] needs one of [agent.models] as its model, and every_minutes above 0")
        agent = Agent(**settings | {"cores": tuple(settings["cores"]), "borrow": tuple(settings.get("borrow", ())), "summary": summary, "models": known, "roles": roles(settings["roles"], known)})
        if not agent.cores or len(set(agent.cores)) != len(agent.cores) or set(agent.cores) & set(raw["cores"]):
            raise ValueError("the agent needs cores of its own, each listed once")
        if len(set(agent.borrow)) != len(agent.borrow) or set(agent.borrow) - set(raw["cores"]):
            raise ValueError("the agent can only borrow cores of the daemon, each listed once")
    return Config(**raw, variants=variants, packages=packages, agent=agent)
