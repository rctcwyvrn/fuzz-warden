"""When the next summary is written."""

import sqlite3

from warden.agent.allowance import rests
from warden.agent.budget import COUNTED
from warden.agent.window import begins
from warden.config import Agent

RETRY_MINUTES = 15  # after a session that gave no summary


def latest(conn: sqlite3.Connection) -> sqlite3.Row | None:
    return conn.execute("select * from summaries order by id desc limit 1").fetchone()


def due(conn: sqlite3.Connection, agent: Agent, now: float) -> str | None:
    """Why there should be one now, or None."""
    settings = agent.summary
    begun = [row["started_at"] for row in conn.execute(
        f"select started_at from sessions where role = 'summarizer' and {COUNTED} and started_at > ?", (begins(conn, "summaries", now),))]
    if len(begun) >= settings.sessions or rests(conn, agent, settings.model, now) > 0:
        return None
    last = latest(conn)
    tried = conn.execute("select started_at, outcome from sessions where role = 'summarizer' order by id desc limit 1").fetchone()
    if tried and tried["outcome"] != "answered" and now - tried["started_at"] < 60 * RETRY_MINUTES:
        return None
    if last is None:
        return "there is none"
    if ended := conn.execute("select max(id) id from attempts where ended_at > ?", (last["at"],)).fetchone()["id"]:
        return f"attempt {ended} has ended"
    if now - last["at"] < 60 * settings.every_minutes:
        return None
    # Its own sessions are no news.
    news = conn.execute("select 1 from events where at > ? and coalesce(json_extract(payload, '$.role'), '') != 'summarizer'"
                        " and kind != 'session_ended' limit 1", (last["at"],)).fetchone()
    return f"{settings.every_minutes:g} minutes have passed" if news else None
