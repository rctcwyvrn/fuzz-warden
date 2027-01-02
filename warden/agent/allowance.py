"""For how long a model has to rest: it hit a limit, or the day's dollars for it are spent."""

import math
import sqlite3

from warden.agent.window import DAY, begins
from warden.config import Agent


def costs(conn: sqlite3.Connection, name: str, now: float) -> list[tuple[float, float]]:
    """When the model's sessions of the last 24 hours ended, and what each cost, since the last reset. The oldest first."""
    return [(row["at"], row["usd"]) for row in conn.execute(
        "select at, json_extract(payload, '$.cost_usd') usd from events where kind = 'model_ended'"
        " and json_extract(payload, '$.by') = ? and at > ? order by at", (name, begins(conn, "dollars", now)))]


def left(conn: sqlite3.Connection, agent: Agent, name: str, now: float) -> float:
    """Of the day's dollars."""
    most = agent.models[name].usd_a_day
    return math.inf if most is None else most - sum(usd for _, usd in costs(conn, name, now))


def _poor(conn: sqlite3.Connection, agent: Agent, name: str, now: float) -> float:
    """Until enough of what it cost is a day old."""
    if (over := -left(conn, agent, name, now)) < 0:
        return 0
    for at, usd in costs(conn, name, now):
        over -= usd
        if over < 0:
            return at + DAY - now
    return 0


def _limited(conn: sqlite3.Connection, agent: Agent, name: str, now: float) -> float:
    pause = 60 * agent.limit_pause_minutes
    last = conn.execute("select at, json_extract(payload, '$.outcome') outcome from events where kind = 'model_ended'"
                        " and json_extract(payload, '$.by') = ? and at > ? order by id desc limit 1", (name, now - pause)).fetchone()
    return last["at"] + pause - now if last and last["outcome"] == "limited" else 0


def rests(conn: sqlite3.Connection, agent: Agent, name: str, now: float) -> float:
    """In seconds; 0 if it may start now."""
    return max(0.0, _limited(conn, agent, name, now), _poor(conn, agent, name, now))


def role_rests(conn: sqlite3.Connection, agent: Agent, role: str, now: float) -> float:
    """Until the first of its models may start."""
    return min(rests(conn, agent, name, now) for name in agent.roles[role])
