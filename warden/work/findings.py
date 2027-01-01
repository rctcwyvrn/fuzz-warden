"""What triage decided. These can describe bugs that nobody has reported, and stay in the state directory."""

import sqlite3
import time

from warden.store.events import record

VERDICTS = ("harness", "library", "known")


def add(conn: sqlite3.Connection, job: sqlite3.Row, commit: str, group: int | None, verdict: str, title: str,
        text: str) -> int:
    number = conn.execute("insert into findings (package, job_id, commit_id, group_id, verdict, title, text, at)"
                          " values (?, ?, ?, ?, ?, ?, ?, ?)",
                          (job["package"], job["id"], commit, group, verdict, title, text, time.time())).lastrowid
    record(conn, "finding", finding=number, package=job["package"], verdict=verdict)
    return number


def of(conn: sqlite3.Connection, package: str) -> list[sqlite3.Row]:
    return conn.execute("select * from findings where package = ? order by id", (package,)).fetchall()


def listing(conn: sqlite3.Connection, number: int | None = None) -> str:
    """All by title, or one in full."""
    if number is not None:
        f = conn.execute("select * from findings where id = ?", (number,)).fetchone()
        return f"{f['package']}, {f['verdict']}: {f['title']}\nharness: {f['commit_id']}\n\n{f['text']}" if f else "no such finding"
    lines = [f"{f['id']:4}  {f['verdict']:8} {f['package']}: {f['title']}" for f in conn.execute("select * from findings order by id")]
    return "\n".join(lines) or "none"
