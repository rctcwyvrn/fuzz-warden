"""What the summarizer gets to read first: what everything does now, and what has happened lately."""

import sqlite3
import time

from warden.agent.budget import full, wait
from warden.config import Config
from warden.crashes.group import groups
from warden.merge.branch import tip
from warden.merge.push import last as pushed
from warden.plan.digest import digest, short
from warden.summarize.due import latest
from warden.tui.agents import agents

ATTEMPTS = 12
REASON = 1200


def clock(at: float) -> str:
    return time.strftime("%m-%d %H:%M", time.localtime(at))


def at_work(conn: sqlite3.Connection, config: Config, now: float) -> list[str]:
    a = agents(conn, config, now)
    lines = [f"The agents' lock is held by: {a.loop or 'NOTHING, so the agent loop does not run'}",
             f"Sessions in 24 hours: {a.plans[0]} of {a.plans[1]} of the planner, {a.work[0]} of {a.work[1]} of the workers"]
    if (seconds := wait(conn, config.agent, "worker", now)) > 0:
        why = "the sessions of 24 hours are used up" if full(conn, config.agent, "worker", now) > 0 else "all models of the workers rest"
        lines.append(f"NO JOB MAY START before {clock(now + seconds)}: {why}")
    lines += [f"- {r.name}: {r.state}" + (f", {clock(r.when)}" if r.when else "") + (f", {r.waiting} jobs wait" if r.waiting else "")
              for r in a.roles]
    lines += [f"- model {m.name}: ${m.usd:.2f}" + (f" of ${m.most:g}" if m.most else "") + " in 24 hours, "
              f"{m.answered} answered, {m.failed} failed, {m.limited} limited" + (f", rests until {clock(m.until)}: {m.why}" if m.until else "")
              for m in a.models]
    live = conn.execute("select count(*) from leases where state in ('starting','running','ending')").fetchone()[0]
    sample = conn.execute("select max(at) from samples").fetchone()[0]
    lines.append(f"Fuzzers with a lease: {live} on {len(config.cores)} cores. The daemon wrote its last sample: {clock(sample) if sample else 'never'}")
    if config.agent.push_to:
        there, here = pushed(conn), tip(config.source, config.agent.branch)
        if here and (there is None or there["commit"] != here):
            lines.append(f"NOT PUSHED: the branch {config.agent.branch} is at {here[:12]}, and the copy at {there['commit'][:12] if there else 'nothing'}")
    return lines


def attempts(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute("select a.*, j.kind, j.package, j.subject, j.state from attempts a join jobs j on j.id = a.job_id"
                        " order by a.id desc limit ?", (ATTEMPTS,)).fetchall()
    return [f"- attempt {a['id']}, {a['kind']}, {a['package']}: {a['subject']}\n  {clock(a['started_at'])}, "
            f"{a['outcome'] or 'goes on'}, and the job is {a['state']}. {short(a['reason'] or '', REASON)}" for a in rows] or ["none"]


def facts(conn: sqlite3.Connection, config: Config, now: float) -> str:
    parts = [f"It is {clock(now)}.", "# At work\n\n" + "\n".join(at_work(conn, config, now)),
             "# The latest attempts, the newest first\n\n" + "\n".join(attempts(conn))]
    if seen := groups(conn):
        newest = sorted(seen, key=lambda g: -g["last"])[:ATTEMPTS]
        parts.append(f"# Groups of crashes: {len(seen)}, the latest first\n\n" + "\n".join(
            f"- group {g['id']}, {g['n']} {g['kind']}, last {clock(g['last'])}, {g['key']}: {short(g['error'], 200)}" for g in newest))
    if last := latest(conn):
        parts.append(f"# Your last summary, of {clock(last['at'])}: {last['health']}\n\n{last['headline']}\n\n{last['text']}")
    return "\n\n".join([*parts, "# What was measured for each package", digest(conn, config, now)])
