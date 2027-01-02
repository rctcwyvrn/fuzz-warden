"""Which model works on a session, and which one takes over."""

import sqlite3

from warden.agent.outcome import Outcome
from warden.config import Agent

DAY = 24 * 3600
# The reviewer must not be the model that wrote the change. Nothing checks what triage decides.
ONLY_CLAUDE = ("reviewer", "triage")


def costs(conn: sqlite3.Connection, now: float) -> list[tuple[float, float]]:
    """When OpenCode's sessions of the last 24 hours ended, and what each cost. The oldest first."""
    return [(row["at"], row["usd"]) for row in conn.execute(
        "select at, json_extract(payload, '$.cost_usd') usd from events where kind = 'model_ended'"
        " and json_extract(payload, '$.by') = 'opencode' and at > ? order by at", (now - DAY,))]


def left(conn: sqlite3.Connection, agent: Agent, now: float) -> float:
    """Of the day's dollars for OpenCode."""
    return agent.opencode.usd_a_day - sum(usd for _, usd in costs(conn, now)) if agent.opencode else 0


def failed_before(conn: sqlite3.Connection, attempt: int | None) -> bool:
    return conn.execute("select 1 from attempts now join attempts old on old.job_id = now.job_id and old.id < now.id"
                        " where now.id = ? and old.outcome = 'failed'", (attempt,)).fetchone() is not None


def order(conn: sqlite3.Connection, agent: Agent, role: str, attempt: int | None, now: float) -> tuple[str, ...]:
    if role in ONLY_CLAUDE or left(conn, agent, now) <= 0:
        return ("claude",)
    # Two failures shelve a job, so each model gets a try.
    if agent.opencode.first and not failed_before(conn, attempt):
        return ("opencode", "claude")
    return ("claude", "opencode")


def takes_over(by: str, role: str, outcome: Outcome) -> bool:
    """If the other model should try, after [by] has."""
    if outcome.kind == "answered":
        return False
    # Claude refuses some questions of the reverse engineer, which looks like any failure.
    return by == "opencode" or outcome.kind == "limited" or role == "explorer"
