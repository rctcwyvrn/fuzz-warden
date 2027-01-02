"""What is to be done, and how the attempts went."""

import sqlite3
import time
from collections.abc import Sequence
from contextlib import contextmanager

from warden.agent.model import ASIDE
from warden.store.events import record

MAX_FAILURES = 2
# The last attempt before the job of the row [a] was opened again. Only later ones count.
SINCE = "(select coalesce(max(r.attempt_id), 0) from reopenings r where r.job_id = a.job_id)"


@contextmanager
def transaction(conn: sqlite3.Connection):
    conn.execute("begin immediate")
    try:
        yield
        conn.execute("commit")
    except BaseException:
        conn.execute("rollback")
        raise


def add(conn: sqlite3.Connection, kind: str, package: str, subject: str, goal: str, evidence: str,
        requested: bool = False) -> int | None:
    """None if it is open already, or was shelved. [requested] by a person, so it goes before the others."""
    with transaction(conn):
        if conn.execute("select 1 from jobs where kind = ? and package = ? and subject = ? and state != 'done'",
                        (kind, package, subject)).fetchone():
            return None
        number = conn.execute(
            "insert into jobs (kind, package, subject, goal, evidence, added_at, state)"
            " values (?, ?, ?, ?, ?, ?, 'waiting')", (kind, package, subject, goal, evidence, time.time())).lastrowid
        if requested:
            conn.execute("insert into requests (job_id) values (?)", (number,))
        record(conn, "job_added", job=number, kind_of_job=kind, package=package, subject=subject)
        return number


def begin(conn: sqlite3.Connection, without: Sequence[str] = ()) -> tuple[sqlite3.Row, int] | None:
    """The job that waits longest, those that a person asked for first. It is of no kind in [without]. And the number of the new attempt."""
    with transaction(conn):
        job = conn.execute(f"select * from jobs where state = 'waiting' and kind not in ({', '.join('?' * len(without))})"
                           " order by id not in (select job_id from requests), id limit 1", tuple(without)).fetchone()
        if job is None:
            return None
        conn.execute("update jobs set state = 'running' where id = ?", (job["id"],))
        attempt = conn.execute("insert into attempts (job_id, started_at) values (?, ?)",
                               (job["id"], time.time())).lastrowid
        record(conn, "attempt_started", job=job["id"], attempt=attempt)
        return job, attempt


def after_failure(conn: sqlite3.Connection, job: int) -> str:
    failures = conn.execute(f"select count(*) from attempts a where job_id = ? and outcome = 'failed' and id > {SINCE}", (job,)).fetchone()[0]
    return "shelved" if failures >= MAX_FAILURES else "waiting"


def undo(conn: sqlite3.Connection, attempt: int, reason: str) -> str:
    """A success turned out to be none. Returns the job's new state."""
    with transaction(conn):
        conn.execute("update attempts set outcome = 'failed', reason = ? || reason where id = ?", (f"{reason}\n\n", attempt))
        job = conn.execute("select * from jobs where id = (select job_id from attempts where id = ?)", (attempt,)).fetchone()
        again = conn.execute("select 1 from jobs where kind = ? and package = ? and subject = ? and state in ('waiting','running')",
                             (job["kind"], job["package"], job["subject"])).fetchone()
        state = "shelved" if again else after_failure(conn, job["id"])
        conn.execute("update jobs set state = ? where id = ?", (state, job["id"]))
        record(conn, "attempt_undone", job=job["id"], attempt=attempt, reason=reason, state=state)
        return state


def end(conn: sqlite3.Connection, attempt: int, outcome: str, reason: str, commit: str | None = None) -> str:
    """Returns the job's new state."""
    with transaction(conn):
        done = conn.execute("update attempts set ended_at = ?, outcome = ?, reason = ?, commit_id = ?"
                            " where id = ? and ended_at is null", (time.time(), outcome, reason, commit, attempt))
        if done.rowcount != 1:
            raise ValueError(f"attempt {attempt} is not running")
        job = conn.execute("select job_id from attempts where id = ?", (attempt,)).fetchone()["job_id"]
        state = "done" if outcome == "succeeded" else after_failure(conn, job)
        conn.execute("update jobs set state = ? where id = ?", (state, job))
        record(conn, "attempt_ended", job=job, attempt=attempt, outcome=outcome, reason=reason, state=state)
        return state


def recover(conn: sqlite3.Connection) -> int:
    """Ends what a loop that died has left. Only for the one that holds the agent's lock."""
    left = conn.execute("select id from attempts where ended_at is null").fetchall()
    for attempt in left:
        end(conn, attempt["id"], "interrupted", "the agent loop stopped")
    conn.execute(f"update sessions set ended_at = ?, outcome = 'interrupted' where ended_at is null and role not in {ASIDE}", (time.time(),))
    return len(left)


def changes(conn: sqlite3.Connection, job: int) -> list[sqlite3.Row]:
    """The attempts that left a commit, the oldest first. [finished]: the developer handed it in."""
    return conn.execute(
        "select id, commit_id, outcome, reason, exists (select 1 from sessions s where s.attempt_id = a.id and s.role = 'developer'"
        " and s.outcome = 'answered') finished from attempts a"
        " where job_id = ? and commit_id is not null and ended_at is not null order by id", (job,)).fetchall()


def history(conn: sqlite3.Connection, job: int) -> list[sqlite3.Row]:
    """The failed attempts, for whoever tries next."""
    return conn.execute(
        f"select id, started_at, ended_at, outcome, commit_id, case when id > {SINCE} then reason else '(This was before somebody opened"
        " the job again, and said: ' || (select r.reason from reopenings r where r.job_id = a.job_id and r.attempt_id >= a.id"
        " order by r.id limit 1) || ')' || char(10) || reason end reason"
        " from attempts a where job_id = ? and outcome = 'failed' order by id", (job,)).fetchall()
