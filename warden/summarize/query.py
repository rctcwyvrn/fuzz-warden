"""Lets a session ask the store, and change nothing."""

import contextlib
import sqlite3
import time
from pathlib import Path

ROWS, SECONDS = 200, 20
ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}


def query(state: Path, sql: str) -> str:
    """One statement. Lines of JSON would repeat the names, so the columns come first."""
    with contextlib.closing(sqlite3.connect(f"{(state / 'warden.db').resolve().as_uri()}?mode=ro", uri=True, timeout=10)) as conn:
        # mode=ro alone would let VACUUM INTO and ATTACH make other files.
        conn.set_authorizer(lambda action, *_: sqlite3.SQLITE_OK if action in ALLOWED else sqlite3.SQLITE_DENY)
        until = time.monotonic() + SECONDS
        conn.set_progress_handler(lambda: time.monotonic() > until, 10_000)
        cursor = conn.execute(sql)
        rows = cursor.fetchmany(ROWS + 1)
        names = [column[0] for column in cursor.description or ()]
    lines = [" | ".join(names), *(" | ".join(map(str, row)) for row in rows[:ROWS])]
    return "\n".join(lines + ([f"... more than {ROWS} rows"] if len(rows) > ROWS else []))
