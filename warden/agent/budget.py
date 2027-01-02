"""When the next session may start."""

import sqlite3

from warden.agent.order import DAY, ONLY_CLAUDE, costs
from warden.config import Agent

# One that Claude's limit ended at once has cost nothing, and there can be many of them.
COUNTED = "(outcome is not 'limited' or cost_usd > 0)"


def claude_rests(conn: sqlite3.Connection, agent: Agent, now: float) -> bool:
    """If a role that needs Claude was refused lately. The others can go on."""
    last = conn.execute(f"select max(ended_at) at from sessions where outcome = 'limited' and role in {ONLY_CLAUDE}").fetchone()["at"]
    return agent.opencode is not None and last is not None and last + 60 * agent.limit_pause_minutes > now


def _until_it_may_cost(conn: sqlite3.Connection, agent: Agent, now: float) -> float:
    spent = costs(conn, now)
    over = sum(usd for _, usd in spent) - agent.opencode.usd_a_day
    for at, usd in spent:
        if over < 0:
            break
        over -= usd
        if over < 0:
            return at + DAY - now
    return 0


def wait(conn: sqlite3.Connection, agent: Agent, role: str, now: float) -> float:
    """In seconds; 0 if it may start now. Not for reviewers, of which there is at most one for each developer."""
    same, most = ("role = 'planner'", agent.planner_sessions) if role == "planner" else (
        "role not in ('planner', 'reviewer')", agent.worker_sessions)
    if most < 1:
        return DAY
    started = conn.execute(f"select started_at from sessions where {same} and {COUNTED} and started_at > ? order by started_at desc"
                           " limit 1 offset ?", (now - DAY, most - 1)).fetchone()
    last = conn.execute("select role, outcome, ended_at from sessions where ended_at is not null"
                        " order by ended_at desc limit 1").fetchone()
    # With two models, the limit of a role that needs Claude stops only such roles.
    stops = last and last["outcome"] == "limited" and not (agent.opencode and last["role"] in ONLY_CLAUDE)
    paused = last["ended_at"] + 60 * agent.limit_pause_minutes if stops else now
    poor = _until_it_may_cost(conn, agent, now) if agent.opencode and agent.opencode.first else 0
    return max(0.0, paused - now, poor, started["started_at"] + DAY - now if started else 0)
