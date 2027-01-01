"""When the next session may start."""

import sqlite3

from warden.config import Agent

DAY = 24 * 3600


def wait(conn: sqlite3.Connection, agent: Agent, role: str, now: float) -> float:
    """In seconds; 0 if it may start now. Not for reviewers, of which there is at most one for each developer."""
    same, most = ("role = 'planner'", agent.planner_sessions) if role == "planner" else (
        "role not in ('planner', 'reviewer')", agent.worker_sessions)
    if most < 1:
        return DAY
    started = conn.execute(f"select started_at from sessions where {same} and started_at > ? order by started_at desc"
                           " limit 1 offset ?", (now - DAY, most - 1)).fetchone()
    last = conn.execute("select outcome, ended_at from sessions where ended_at is not null"
                        " order by ended_at desc limit 1").fetchone()
    paused = last["ended_at"] + 60 * agent.limit_pause_minutes if last and last["outcome"] == "limited" else now
    return max(0.0, paused - now, started["started_at"] + DAY - now if started else 0)
