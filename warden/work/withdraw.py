"""Takes back a job that nobody has begun."""

import sqlite3
import time

from warden.store.events import record
from warden.work.jobs import transaction


def withdraw(conn: sqlite3.Connection, number: int, reason: str) -> None:
    """Raises ValueError if it does not wait."""
    with transaction(conn):
        job = conn.execute("select state from jobs where id = ?", (number,)).fetchone()
        if job is None or job["state"] != "waiting":
            raise ValueError(f"job {number} is {job['state']}, and not waiting" if job else f"there is no job {number}")
        conn.execute("update jobs set state = 'shelved' where id = ?", (number,))
        conn.execute("insert into withdrawals (job_id, at, reason) values (?, ?, ?)", (number, time.time(), reason))
        record(conn, "job_withdrawn", job=number, reason=reason)
