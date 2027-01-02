"""What the planner gets to read: everything measured, and nothing judged."""

import sqlite3
import time

from warden.agent.budget import COUNTED
from warden.config import Config
from warden.rotation.candidates import LATEST, quarantined, skipped
from warden.work import findings, ideas

DAY = 24 * 3600
REASON = 500
JOBS = 12

GROWTH = """
select max(s.edges) edges, max(s.stability) stability, sum(s.at > ?) recent,
  (select min(s2.at) from samples s2 join leases l2 on l2.id = s2.lease_id
   where l2.target_id = ? and s2.edges = (select max(s3.edges) from samples s3 join leases l3 on l3.id = s3.lease_id
                                          where l3.target_id = ?)) reached_at
from samples s join leases l on l.id = s.lease_id where l.target_id = ?
"""


def hours(seconds: float) -> str:
    return f"{seconds / 3600:.1f} h"


def short(text: str, most: int = REASON) -> str:
    text = " ".join(text.split())
    return text if len(text) <= most else text[:most] + " ..."


def targets(conn: sqlite3.Connection, config: Config, package: str, now: float) -> list[str]:
    lines = []
    for t in conn.execute(LATEST).fetchall():
        if t["package"] != package:
            continue
        if skipped(config, t):
            lines.append(f"- {t['key'].removeprefix(package + '/')}: skipped on purpose, and not to be worked on")
            continue
        ran = conn.execute("select coalesce(sum(cpu_seconds), 0) s, coalesce(sum(state = 'failed'), 0) f, count(*) n"
                           " from leases where target_id = ?", (t["id"],)).fetchone()
        grew = conn.execute(GROWTH, (now - DAY, t["id"], t["id"], t["id"])).fetchone()
        line = f"- {t['key'].removeprefix(package + '/')}: {hours(ran['s'])} of CPU in {ran['n']} leases"
        if grew["edges"] is not None:
            line += f", {grew['edges']} edges, nothing new for {hours(now - grew['reached_at'])}, stability {grew['stability']:.0f}%"
        if ran["f"]:
            line += f", {ran['f']} leases failed"
        if out := [v for v in config.variants if quarantined(conn, t["id"], v, config.max_failures)]:
            line += f", NOT RUN ANY MORE: {', '.join(out)}"
        lines.append(line)
    return lines or ["- never fuzzed: no build of it is registered"]


def history(conn: sqlite3.Connection, package: str) -> list[str]:
    lines = []
    for j in conn.execute("select * from jobs where package = ? order by id desc limit ?", (package, JOBS)).fetchall():
        last = conn.execute("select reason from attempts where job_id = ? and ended_at is not null order by id desc limit 1",
                            (j["id"],)).fetchone()
        merged = conn.execute("select m.state from merges m join attempts a on a.id = m.attempt_id where a.job_id = ?"
                              " order by m.id desc limit 1", (j["id"],)).fetchone()
        state = f"{j['state']}, merge: {merged['state']}" if merged else j["state"]
        lines.append(f"- job {j['id']}, {j['kind']}, {state}: {j['subject']}" + (f"\n  {short(last['reason'])}" if last else ""))
    return lines


def digest(conn: sqlite3.Connection, config: Config, now: float | None = None) -> str:
    now = time.time() if now is None else now
    used = conn.execute(f"select count(*) n from sessions where role not in ('planner', 'reviewer', 'summarizer') and {COUNTED} and started_at > ?",
                        (now - DAY,)).fetchone()["n"]
    parts = [f"{len(config.cores)} cores fuzz. {used} of {config.agent.worker_sessions} jobs of the last 24 hours are used."]
    for package in config.packages:
        groups = conn.execute("select count(distinct c.group_id) n from crashes c join targets t on t.id = c.target_id"
                              " join builds b on b.id = t.build_id where b.package = ?", (package,)).fetchone()["n"]
        lines = [f"# {package}", *targets(conn, config, package, now)]
        if groups:
            lines.append(f"{groups} groups of crashes")
        if found := findings.of(conn, package):
            lines += ["Findings:", *(f"- {f['verdict']}: {f['title']}" for f in found)]
        if waiting := ideas.waiting(conn, package):
            lines += ["Ideas:", *(f"- idea {i['id']}: {i['subject']}\n  {short(i['goal'])}\n  {short(i['evidence'])}" for i in waiting)]
        if jobs := history(conn, package):
            lines += ["Jobs, the newest first:", *jobs]
        parts.append("\n".join(lines))
    return "\n\n".join(parts)
