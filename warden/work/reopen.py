"""Gives shelved jobs another chance, if what stopped them was not their fault."""

import sqlite3
import time
from collections.abc import Sequence

from warden.store.events import record
from warden.work.jobs import transaction


def reopen(conn: sqlite3.Connection, numbers: Sequence[int], reason: str) -> None:
    """All of them or, with a ValueError, none."""
    with transaction(conn):
        for number in dict.fromkeys(numbers):
            job = conn.execute("select * from jobs where id = ?", (number,)).fetchone()
            if job is None or job["state"] != "shelved":
                raise ValueError(f"job {number} is {job['state']}, and not shelved" if job else f"there is no job {number}")
            other = conn.execute("select id from jobs where kind = ? and package = ? and subject = ? and state in ('waiting','running')",
                                 (job["kind"], job["package"], job["subject"])).fetchone()
            if other:
                raise ValueError(f"job {other['id']} has the same subject as job {number}, and is open")
            conn.execute("insert into reopenings (job_id, attempt_id, at, reason) values"
                         " (?, (select coalesce(max(id), 0) from attempts where job_id = ?), ?, ?)", (number, number, time.time(), reason))
            conn.execute("update jobs set state = 'waiting' where id = ?", (number,))
            record(conn, "job_reopened", job=number, reason=reason)
