"""When the next session may start."""

import sqlite3

from warden.agent.allowance import DAY, role_rests
from warden.agent.model import WORKERS
from warden.config import Agent

# One that a model's limit ended at once has cost nothing, and there can be many of them.
COUNTED = "(outcome is not 'limited' or cost_usd > 0)"


def wait(conn: sqlite3.Connection, agent: Agent, role: str, now: float) -> float:
    """In seconds; 0 if it may start now. [role] can also be "worker", for whichever can start first.
    Not for reviewers, of which there is at most one for each developer."""
    same, most = ("role = 'planner'", agent.planner_sessions) if role == "planner" else (
        "role not in ('planner', 'reviewer')", agent.worker_sessions)
    if most < 1:
        return DAY
    started = conn.execute(f"select started_at from sessions where {same} and {COUNTED} and started_at > ? order by started_at desc"
                           " limit 1 offset ?", (now - DAY, most - 1)).fetchone()
    resting = min(role_rests(conn, agent, r, now) for r in (WORKERS if role == "worker" else (role,)))
    return max(0.0, resting, started["started_at"] + DAY - now if started else 0)
