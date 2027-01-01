"""The log of what happened."""

import json
import sqlite3
import time


def record(conn: sqlite3.Connection, kind: str, **payload) -> None:
    conn.execute(
        "insert into events (at, kind, payload) values (?, ?, ?)",
        (time.time(), kind, json.dumps(payload, sort_keys=True)),
    )


def recent(conn: sqlite3.Connection, count: int) -> list[dict]:
    rows = conn.execute("select * from events order by id desc limit ?", (count,)).fetchall()
    return [
        {"at": r["at"], "kind": r["kind"], **json.loads(r["payload"])} for r in reversed(rows)
    ]
