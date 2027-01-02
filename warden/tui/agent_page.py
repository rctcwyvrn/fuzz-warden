"""The latest sessions of an agent, or of a model, in full."""

import json
import sqlite3

from warden.config import Config
from warden.tui.text import clock, since

SESSIONS = 50


def role(conn: sqlite3.Connection, config: Config, name: str) -> str:
    agent = config.agent
    rows = conn.execute("select s.*, a.job_id from sessions s left join attempts a on a.id = s.attempt_id"
                        " where role = ? order by s.id desc limit ?", (name, SESSIONS)).fetchall()
    parts = [f"{name}: {', then '.join(agent.roles[name])}\nat most {agent.session_minutes:g} minutes"
             + f" and ${agent.session_usd:g} for each model in a session"]
    for s in rows:
        took = f"{s['outcome']}, {since(s['ended_at'] - s['started_at'])}, ${s['cost_usd']:.2f}" if s["ended_at"] else "has not ended"
        parts.append(f"{clock(s['started_at'])}  session {s['id']}" + (f", job {s['job_id']}" if s["job_id"] else "") + f": {took}"
                     + (f"\n    {s['detail']}" if s["detail"] else ""))
    return "\n\n".join(parts if rows else [*parts, "it has never run"])


def model(conn: sqlite3.Connection, config: Config, name: str) -> str:
    m = config.agent.models[name]
    roles = [role for role, names in config.agent.roles.items() if name in names]
    parts = [f"{name}: {m.model}, run by {m.kind}\n"
             + (f"${m.usd_a_day:g} in 24 hours" if m.usd_a_day is not None else "no limit of dollars in 24 hours")
             + f"\nfor {', '.join(roles) or 'no agent'}"]
    rows = conn.execute("select at, payload from events where kind = 'model_ended' and json_extract(payload, '$.by') = ?"
                        " order by id desc limit ?", (name, SESSIONS)).fetchall()
    for row in rows:
        e = json.loads(row["payload"])
        parts.append(f"{clock(row['at'])}  session {e['session']}, {e['role']}: {e['outcome']}, ${e['cost_usd']:.2f}"
                     + (f"\n    {e['detail']}" if e["detail"] else ""))
    return "\n\n".join(parts if rows else [*parts, "it has never ended a session"])
