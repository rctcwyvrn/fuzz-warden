"""When the next session may start."""

import sqlite3

from warden.agent.allowance import role_rests
from warden.agent.model import ASIDE, WORKERS
from warden.agent.window import DAY, begins
from warden.config import Agent

# One that a model's limit ended at once has cost nothing, and there can be many of them.
COUNTED = "(outcome is not 'limited' or cost_usd > 0)"


def _shared(agent: Agent, role: str) -> tuple[str, int]:
    """Which sessions count together with those of [role], and how many there may be."""
    return ("role = 'planner'", agent.planner_sessions) if role == "planner" else (
        f"role not in ('planner', 'reviewer') and role not in {ASIDE}", agent.worker_sessions)


def _begins(conn: sqlite3.Connection, role: str, now: float) -> float:
    return begins(conn, "planner" if role == "planner" else "workers", now)


def used(conn: sqlite3.Connection, agent: Agent, role: str, now: float) -> tuple[int, int]:
    """Sessions of the last 24 hours, since the last reset, and the most there may be."""
    same, most = _shared(agent, role)
    return conn.execute(f"select count(*) from sessions where {same} and {COUNTED} and started_at > ?",
                        (_begins(conn, role, now),)).fetchone()[0], most


def full(conn: sqlite3.Connection, agent: Agent, role: str, now: float) -> float:
    """In seconds, until the number of sessions allows another one."""
    same, most = _shared(agent, role)
    if most < 1:
        return DAY
    started = conn.execute(f"select started_at from sessions where {same} and {COUNTED} and started_at > ? order by started_at desc"
                           " limit 1 offset ?", (_begins(conn, role, now), most - 1)).fetchone()
    return started["started_at"] + DAY - now if started else 0


def wait(conn: sqlite3.Connection, agent: Agent, role: str, now: float) -> float:
    """In seconds; 0 if it may start now. [role] can also be "worker", for whichever can start first.
    Not for reviewers, of which there is at most one for each developer."""
    resting = min(role_rests(conn, agent, r, now) for r in (WORKERS if role == "worker" else (role,)))
    return max(0.0, resting, full(conn, agent, role, now))
