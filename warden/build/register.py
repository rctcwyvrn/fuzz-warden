"""Records a built package and its targets."""

import sqlite3
import time
from pathlib import Path

from warden.store.events import record
from warden.target.discover import discover


def register(conn: sqlite3.Connection, package: str, commit: str, store_path: Path) -> None:
    """The latest one to be registered is the one that runs, also if it was known before."""
    targets = discover(package, store_path)
    conn.execute("begin immediate")
    try:
        known = conn.execute("select id from builds where package = ? and commit_id = ?",
                             (package, commit)).fetchone()
        if known:
            conn.execute("update builds set built_at = ? where id = ?", (time.time(), known["id"]))
        else:
            new = conn.execute(
                "insert into builds (package, commit_id, store_path, built_at)"
                " values (?, ?, ?, ?)", (package, commit, str(store_path), time.time())).lastrowid
            conn.executemany(
                "insert into targets (build_id, key, fuzzer, location, sequence, map_size)"
                " values (?, ?, ?, ?, ?, ?)",
                [(new, t.key, t.fuzzer, t.location, t.sequence, t.map_size) for t in targets])
        record(conn, "built", package=package, commit=commit, store_path=str(store_path),
               targets=len(targets))
        conn.execute("commit")
    except BaseException:
        conn.execute("rollback")
        raise
