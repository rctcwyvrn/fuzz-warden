"""Everything that the screen shows, read at one time."""

import json
import sqlite3
import time
from dataclasses import dataclass

from warden.agent.model import ASIDE
from warden.config import Config
from warden.crashes.group import groups
from warden.rotation.candidates import LATEST, abilities, quarantined, skipped
from warden.tui.agents import Agents, agents
from warden.tui.banner import Banner, banner
from warden.tui.cores import Core, cores

EVENTS = 300
DAY = 24 * 3600
LEASES = """
select target_id, count(*) n, sum(state = 'failed') failed, sum(cpu_seconds) seconds, max(edges) edges,
  sum(state in ('starting','running','ending')) live from leases group by target_id
"""
# With max(), sqlite takes the other columns of attempts from the same row.
JOBS = """
select j.*, count(a.id) tries, max(a.id) attempt, a.outcome, a.started_at begun
from jobs j left join attempts a on a.job_id = j.id group by j.id order by
  case j.state when 'running' then 0 when 'waiting' then 1 else 2 end,
  case when j.state = 'waiting' then j.id not in (select job_id from requests) end,
  case when j.state in ('running','waiting') then j.id else -coalesce(max(a.ended_at), j.added_at) end
"""


@dataclass(frozen=True)
class Target:
    key: str
    leases: int
    failed: int
    live: int
    cpu_hours: float
    edges: int
    quarantined: tuple[str, ...]  # variants
    skipped: bool
    unfit: bool  # its build has no manifest that can be used, so it gets no core


@dataclass(frozen=True)
class Snapshot:
    at: float
    draining: bool
    cores: list[Core]
    agents: Agents | None  # None without an [agent] in the settings
    banner: Banner | None  # None without an [agent.summary] in the settings
    heard: float | None  # when the daemon last wrote a sample or started a lease
    cpu_hours: float
    targets: list[Target]
    groups: list[sqlite3.Row]  # the latest crash first
    jobs: list[sqlite3.Row]  # what is done now, what waits in the order in which it is taken, then the latest
    findings: list[sqlite3.Row]
    sessions: list[sqlite3.Row]  # that have not ended
    usd: float  # of all models, for sessions begun in the last 24 hours
    events: list[dict]  # with their number as `event`


def targets(conn: sqlite3.Connection, config: Config) -> list[Target]:
    past, result = {row["target_id"]: row for row in conn.execute(LEASES)}, []
    for t in conn.execute(LATEST).fetchall():
        p = past.get(t["id"])
        out = tuple(v for v in config.variants if p and quarantined(conn, t["id"], v, config.max_failures))
        result.append(Target(t["key"], p["n"] if p else 0, p["failed"] if p else 0, p["live"] if p else 0,
                             p["seconds"] / 3600 if p else 0, (p["edges"] if p else 0) or 0, out, skipped(config, t), abilities(t) is None))
    return sorted(result, key=lambda t: t.key)


def events(conn: sqlite3.Connection) -> list[dict]:
    """The latest first."""
    return [{**json.loads(e["payload"]), "event": e["id"], "at": e["at"], "kind": e["kind"]}
            for e in conn.execute("select * from events order by id desc limit ?", (EVENTS,))]


def read(conn: sqlite3.Connection, config: Config) -> Snapshot:
    now = time.time()
    sample = conn.execute("select at from samples order by rowid desc limit 1").fetchone()
    lease = conn.execute("select started_at at from leases order by id desc limit 1").fetchone()
    return Snapshot(
        at=now, draining=(config.state / "drain").exists(), cores=cores(conn, config, now),
        agents=agents(conn, config, now),
        banner=banner(conn, config),
        heard=max((row["at"] for row in (sample, lease) if row), default=None),
        cpu_hours=conn.execute("select coalesce(sum(cpu_seconds), 0) / 3600 from leases").fetchone()[0],
        targets=targets(conn, config),
        groups=sorted(groups(conn), key=lambda g: -g["last"]),
        jobs=conn.execute(JOBS).fetchall(),
        findings=conn.execute("select * from findings order by id desc").fetchall(),
        sessions=conn.execute(f"select * from sessions where ended_at is null and role not in {ASIDE} order by id").fetchall(),
        usd=conn.execute("select coalesce(sum(cost_usd), 0) from sessions where started_at > ?", (now - DAY,)).fetchone()[0],
        events=events(conn))
