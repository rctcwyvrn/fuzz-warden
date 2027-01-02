"""The models that agents can use, and which agent uses which, as the settings name them."""

from dataclasses import dataclass
from pathlib import Path

WORKERS = ("developer", "explorer", "triage", "reporter")
ROLES = ("planner", *WORKERS, "reviewer")
ASIDE = "('summarizer', 'chat')"  # of SQL: roles with processes and limits of their own, which no settings name
KINDS = ("claude-code", "opencode")


@dataclass(frozen=True)
class Price:
    """In dollars, for a million tokens."""
    input: float
    output: float
    cached_input: float


@dataclass(frozen=True)
class Model:
    kind: str  # the program that runs its sessions, one of KINDS
    program: str  # its name or path
    model: str
    base_url: str | None = None
    api_key_file: Path | None = None  # kept outside the repository; without it, Claude Code uses its login
    usd_per_million: Price | None = None
    usd_a_day: float | None = None  # in any 24 hours; then it rests


def _model(name: str, raw: dict) -> Model:
    if raw.get("api_key_file") is not None:
        raw = raw | {"api_key_file": Path(raw["api_key_file"]).expanduser()}
    if raw.get("usd_per_million") is not None:
        raw = raw | {"usd_per_million": Price(**raw["usd_per_million"])}
    model = Model(**raw)
    if model.kind not in KINDS:
        raise ValueError(f"[agent.models.{name}]: kind has to be one of {', '.join(KINDS)}")
    if model.kind == "opencode" and None in (model.base_url, model.usd_per_million, model.usd_a_day):
        raise ValueError(f"[agent.models.{name}] needs base_url, usd_per_million and usd_a_day: no limit on its cost would hold")
    if model.kind == "claude-code" and model.base_url and not model.api_key_file:
        raise ValueError(f"[agent.models.{name}] needs an api_key_file, or another server would be sent the login")
    if model.usd_a_day is not None and model.usd_a_day <= 0:
        raise ValueError(f"[agent.models.{name}]: usd_a_day has to be more than 0")
    return model


def models(raw: dict[str, dict]) -> dict[str, Model]:
    return {name: _model(name, settings) for name, settings in raw.items()}


def roles(raw: dict[str, list[str]], known: dict[str, Model]) -> dict[str, tuple[str, ...]]:
    """For each role the primary model, and then the fallback if there is one."""
    if raw.keys() != set(ROLES):
        raise ValueError(f"[agent.roles] has to name exactly {', '.join(ROLES)}")
    for role, names in raw.items():
        if not isinstance(names, list) or len(names) not in (1, 2) or len(set(names)) != len(names):
            raise ValueError(f"[agent.roles]: {role} needs a list of a primary model and at most one other as fallback")
        if unknown := set(names) - known.keys():
            raise ValueError(f"[agent.roles]: {role} names models that are not there: {sorted(unknown)}")
    return {role: tuple(raw[role]) for role in ROLES}
