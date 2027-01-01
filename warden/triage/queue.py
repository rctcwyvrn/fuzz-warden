"""Makes a job of every group of crashes that nobody has judged."""

import sqlite3
import subprocess
from pathlib import Path

from warden.config import Config
from warden.crashes.group import groups
from warden.work import jobs

AT_ONCE = 3

NEWEST = """
select t.key, b.package, b.commit_id, b.store_path from crashes c
join targets t on t.id = c.target_id join builds b on b.id = t.build_id
where c.group_id = ? order by b.built_at desc, b.id desc, c.id desc limit 1
"""


def subject(group: int) -> str:
    return f"crash group {group}"


def has(source: Path, commit: str) -> bool:
    return subprocess.run(["git", "-C", source, "cat-file", "-e", f"{commit}^{{commit}}"],
                          check=False, capture_output=True).returncode == 0


def queue(conn: sqlite3.Connection, config: Config) -> int:
    """How many were added. Only a few wait at once, so that a flood leaves room for other work."""
    room = AT_ONCE - conn.execute("select count(*) from jobs where kind = 'triage' and state = 'waiting'").fetchone()[0]
    added = 0
    for group in groups(conn):
        if added >= room:
            break
        from_ = conn.execute(NEWEST, (group["id"],)).fetchone()
        if (from_["package"] not in config.packages or not has(config.source, from_["commit_id"])
                or conn.execute("select 1 from jobs where kind = 'triage' and subject = ?", (subject(group["id"]),)).fetchone()):
            continue
        evidence = (f"Target: {group['key'].removeprefix(from_['package'] + '/')}\nKind: {group['kind']}\n"
                    f"Error: {group['error']}\nSeen with {group['n']} different inputs.\n"
                    f"Functions that the smallest one reaches:\n{group['functions']}")
        if jobs.add(conn, "triage", from_["package"], subject(group["id"]), "Find out which side is wrong.", evidence):
            added += 1
    return added
