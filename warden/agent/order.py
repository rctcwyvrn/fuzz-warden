"""Which model works on a session, and which one takes over if it gives no answer."""

import sqlite3

from warden.agent.allowance import rests
from warden.config import Agent
from warden.work.jobs import SINCE

# Two failures shelve a job, so each model gets a first try. Not for triage, whose verdicts nothing checks.
TAKE_TURNS = ("developer", "explorer", "reporter")


def failed_before(conn: sqlite3.Connection, attempt: int | None) -> bool:
    return conn.execute("select 1 from attempts now join attempts a on a.job_id = now.job_id and a.id < now.id"
                        f" where now.id = ? and a.outcome = 'failed' and a.id > {SINCE}", (attempt,)).fetchone() is not None


def wrote(conn: sqlite3.Connection, attempt: int | None) -> str | None:
    """The model whose change this attempt is about."""
    row = conn.execute("select json_extract(payload, '$.by') name from events where kind = 'model_ended'"
                       " and json_extract(payload, '$.outcome') = 'answered' and json_extract(payload, '$.session') in"
                       " (select id from sessions where attempt_id = ? and role = 'developer') order by id desc limit 1",
                       (attempt,)).fetchone()
    return row and row["name"]


def order(conn: sqlite3.Connection, agent: Agent, role: str, attempt: int | None, now: float) -> tuple[str, ...]:
    """Without those that rest, so there may be none."""
    names = agent.roles[role]
    if role == "reviewer":
        # Nobody should review their own change if somebody else can.
        writer = wrote(conn, attempt)
        names = sorted(names, key=lambda name: name == writer)
    elif role in TAKE_TURNS and failed_before(conn, attempt):
        names = names[::-1]
    return tuple(name for name in names if not rests(conn, agent, name, now))
