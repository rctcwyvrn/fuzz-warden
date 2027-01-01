"""What could be done next, until the planner makes a job of it."""

import sqlite3
import time


def add(conn: sqlite3.Connection, package: str, commit: str, subject: str, goal: str, evidence: str) -> int:
    return conn.execute("insert into ideas (package, commit_id, subject, goal, evidence, at) values (?, ?, ?, ?, ?, ?)",
                        (package, commit, subject, goal, evidence, time.time())).lastrowid


def waiting(conn: sqlite3.Connection, package: str | None = None) -> list[sqlite3.Row]:
    return conn.execute("select * from ideas where job_id is null and (package = ? or ? is null) order by id",
                        (package, package)).fetchall()


def taken(conn: sqlite3.Connection, idea: int, job: int) -> None:
    conn.execute("update ideas set job_id = ? where id = ? and job_id is null", (job, idea))
