"""What sessions found out, for as long as it can be trusted."""

import sqlite3
import time


def add(conn: sqlite3.Connection, package: str, commit: str, text: str, command: str) -> int:
    return conn.execute("insert into facts (package, commit_id, text, command, at) values (?, ?, ?, ?, ?)",
                        (package, commit, text, command, time.time())).lastrowid


def current(conn: sqlite3.Connection, package: str, commit: str) -> list[sqlite3.Row]:
    return conn.execute("select * from facts where package = ? and commit_id = ? order by id",
                        (package, commit)).fetchall()
