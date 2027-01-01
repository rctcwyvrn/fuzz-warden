"""What is to be done, and how the attempts went."""

import sqlite3
import time
from contextlib import contextmanager

from warden.store.events import record

MAX_FAILURES = 2


@contextmanager
def transaction(conn: sqlite3.Connection):
    conn.execute("begin immediate")
    try:
        yield
        conn.execute("commit")
    except BaseException:
        conn.execute("rollback")
        raise


def add(conn: sqlite3.Connection, kind: str, package: str, subject: str, goal: str, evidence: str) -> int | None:
    """None if it is open already, or was shelved."""
    with transaction(conn):
        if conn.execute("select 1 from jobs where kind = ? and package = ? and subject = ? and state != 'done'",
                        (kind, package, subject)).fetchone():
            return None
        number = conn.execute(
            "insert into jobs (kind, package, subject, goal, evidence, added_at, state)"
            " values (?, ?, ?, ?, ?, ?, 'waiting')", (kind, package, subject, goal, evidence, time.time())).lastrowid
        record(conn, "job_added", job=number, kind_of_job=kind, package=package, subject=subject)
        return number


def begin(conn: sqlite3.Connection) -> tuple[sqlite3.Row, int] | None:
    """The job that waits longest, and the number of the new attempt."""
    with transaction(conn):
        job = conn.execute("select * from jobs where state = 'waiting' order by id limit 1").fetchone()
        if job is None:
            return None
        conn.execute("update jobs set state = 'running' where id = ?", (job["id"],))
        attempt = conn.execute("insert into attempts (job_id, started_at) values (?, ?)",
                               (job["id"], time.time())).lastrowid
        record(conn, "attempt_started", job=job["id"], attempt=attempt)
        return job, attempt


def end(conn: sqlite3.Connection, attempt: int, outcome: str, reason: str, commit: str | None = None) -> str:
    """Returns the job's new state."""
    with transaction(conn):
        done = conn.execute("update attempts set ended_at = ?, outcome = ?, reason = ?, commit_id = ?"
                            " where id = ? and ended_at is null", (time.time(), outcome, reason, commit, attempt))
        if done.rowcount != 1:
            raise ValueError(f"attempt {attempt} is not running")
        job = conn.execute("select job_id from attempts where id = ?", (attempt,)).fetchone()["job_id"]
        failures = conn.execute("select count(*) from attempts where job_id = ? and outcome = 'failed'",
                                (job,)).fetchone()[0]
        state = "done" if outcome == "succeeded" else "shelved" if failures >= MAX_FAILURES else "waiting"
        conn.execute("update jobs set state = ? where id = ?", (state, job))
        record(conn, "attempt_ended", job=job, attempt=attempt, outcome=outcome, reason=reason, state=state)
        return state


def recover(conn: sqlite3.Connection) -> int:
    """Ends what a loop that died has left. Only for the one that holds the agent's lock."""
    left = conn.execute("select id from attempts where ended_at is null").fetchall()
    for attempt in left:
        end(conn, attempt["id"], "interrupted", "the agent loop stopped")
    conn.execute("update sessions set ended_at = ?, outcome = 'interrupted' where ended_at is null", (time.time(),))
    return len(left)


def history(conn: sqlite3.Connection, job: int) -> list[sqlite3.Row]:
    """The failed attempts, for whoever tries next."""
    return conn.execute("select * from attempts where job_id = ? and outcome = 'failed' order by id", (job,)).fetchall()
