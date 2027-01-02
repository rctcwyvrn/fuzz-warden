"""What each agent and each model does, and what its limits still allow."""

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from warden.agent.allowance import DAY, costs, rests
from warden.agent.apart import LOCK
from warden.agent.budget import full, used
from warden.config import Agent, Config
from warden.loop.turn import ROLE
from warden.plan.plan import paused
from warden.service.holder import holder

KIND = {role: kind for kind, role in ROLE.items()}
# With max(), sqlite takes the other columns from the same row.
LAST = "select role, max(id), outcome, ended_at from sessions where ended_at is not null group by role"
OPEN = """
select s.*, (select json_extract(payload, '$.by') from events where kind = 'model_started'
  and json_extract(payload, '$.session') = s.id order by id desc limit 1) by from sessions s where ended_at is null order by id
"""
CAME = """
select json_extract(payload, '$.by') name, json_extract(payload, '$.outcome') outcome, count(*) n
from events where kind = 'model_ended' and at > ? group by 1, 2
"""
BUSY = "select j.kind, a.started_at from attempts a join jobs j on j.id = a.job_id where a.ended_at is null"


@dataclass(frozen=True)
class Role:
    name: str
    state: str  # runs, busy between sessions, LOST by a loop that died, rests, full, paused or idle
    when: float | None  # since when it runs, is busy or is lost; until when it rests, is full or is paused
    waiting: int | None  # jobs for it. None if it does not take jobs
    models: tuple[str, ...]  # the primary one first
    active: str | None  # the model that works now
    last: str | None  # what came of its last session
    ended: float | None  # when that was


@dataclass(frozen=True)
class Model:
    name: str
    model: str
    works: tuple[str, ...]  # the roles that it works for now
    until: float | None  # when it may start again, if it rests
    why: str  # it rests: limited, or spent
    usd: float  # in the last 24 hours, like the numbers below
    most: float | None  # of these dollars
    answered: int
    failed: int
    limited: int


@dataclass(frozen=True)
class Agents:
    loop: str | None  # what holds the agents' lock: agent, gate, planted or a process. None if nothing does
    plans: tuple[int, int]  # sessions in 24 hours, and the most there may be
    work: tuple[int, int]
    roles: list[Role]
    models: list[Model]


def loop(config: Config) -> str | None:
    """A session that is open says little: the loop may have died since."""
    pid = holder(config.state / LOCK)
    if pid is None:
        return None
    try:
        words = Path(f"/proc/{pid}/cmdline").read_text().split("\0")
    except OSError:
        return None
    return next((word for word in words if word in ("agent", "gate", "planted")), f"process {pid}")


def models(conn: sqlite3.Connection, agent: Agent, works: dict[str, str | None], now: float) -> list[Model]:
    came = {(row["name"], row["outcome"]): row["n"] for row in conn.execute(CAME, (now - DAY,))}
    result = []
    for name, model in agent.models.items():
        usd, rest = sum(usd for _, usd in costs(conn, name, now)), rests(conn, agent, name, now)
        why = "" if not rest else "spent" if model.usd_a_day is not None and usd >= model.usd_a_day else "limited"
        result.append(Model(name, model.model, tuple(role for role, by in works.items() if by == name),
                            now + rest if rest else None, why, usd, model.usd_a_day,
                            *(came.get((name, outcome), 0) for outcome in ("answered", "failed", "limited"))))
    return result


def held(conn: sqlite3.Connection, agent: Agent, role: str, until: dict[str, float | None], now: float) -> tuple[str, float | None]:
    """Why a role that does nothing may not start, and until when."""
    ends = [until[name] for name in agent.roles[role]]
    if None not in ends:
        return "rests", min(ends)
    if role != "reviewer" and (seconds := full(conn, agent, role, now)) > 0:
        return "full", now + seconds
    if role == "planner" and (pause := paused(conn, now)):
        return "paused", pause[0]
    return "idle", None


def agents(conn: sqlite3.Connection, config: Config, now: float) -> Agents | None:
    """None without an [agent] in the settings."""
    agent = config.agent
    if agent is None:
        return None
    at_work = loop(config)
    alive = at_work == "agent"
    sessions = {row["role"]: row for row in conn.execute(OPEN)}
    busy = {ROLE.get(row["kind"]): row["started_at"] for row in conn.execute(BUSY)} if alive else {}
    last = {row["role"]: row for row in conn.execute(LAST)}
    queue = dict(conn.execute("select kind, count(*) from jobs where state = 'waiting' group by kind").fetchall())
    known = models(conn, agent, {role: row["by"] for role, row in sessions.items()} if alive else {}, now)
    until, roles = {m.name: m.until for m in known}, []
    for name, names in agent.roles.items():
        mine, before = sessions.get(name), last.get(name)
        if mine:
            state, when = "runs" if alive else "LOST", mine["started_at"]
        elif name in busy:
            state, when = "busy", busy[name]
        else:
            state, when = held(conn, agent, name, until, now)
        roles.append(Role(name, state, when, queue.get(KIND[name], 0) if name in KIND else None, names,
                          mine["by"] if mine and alive else None, before and before["outcome"], before and before["ended_at"]))
    return Agents(at_work, used(conn, agent, "planner", now), used(conn, agent, "worker", now), roles, known)
