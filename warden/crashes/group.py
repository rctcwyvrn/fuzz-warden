"""Puts examined crashes into groups, and lists the groups."""

import sqlite3
from pathlib import Path

from warden.crashes.examine import Verdict
from warden.crashes.saved import Saved
from warden.store.events import record

EXAMPLES = 5

GROUPS = """
select g.*, count(*) n, min(c.found_at) first, max(c.found_at) last
from crash_groups g join crashes c on c.group_id = g.id
group by g.id order by g.key, n desc, g.id
"""


def group_for(conn: sqlite3.Connection, state: Path, key: str, verdict: Verdict) -> int:
    which = (key, verdict.kind, verdict.error)
    alike = [(g["id"], set(g["functions"].splitlines())) for g in conn.execute(
        "select * from crash_groups where key = ? and kind = ? and error = ? order by id", which)]
    if within := [(len(functions), number) for number, functions in alike if functions <= verdict.functions]:
        return min(within)[1]
    text = "\n".join(sorted(verdict.functions))
    if wider := [number for number, functions in alike if verdict.functions < functions]:
        kept, *others = wider
        for other in others:
            for path in (state / "crashes" / str(other)).glob("*"):
                path.rename(state / "crashes" / str(kept) / path.name)
            conn.execute("update crashes set group_id = ? where group_id = ?", (kept, other))
            conn.execute("delete from crash_groups where id = ?", (other,))
            record(conn, "crash_groups_joined", group=kept, gone=other)
        conn.execute("update crash_groups set functions = ? where id = ?", (text, kept))
        return kept
    number = conn.execute("insert into crash_groups (key, kind, error, functions) values (?, ?, ?, ?)",
                          (*which, text)).lastrowid
    record(conn, "crash_group", group=number, key=key, crash=verdict.kind, error=verdict.error)
    return number


def add(conn: sqlite3.Connection, state: Path, item: Saved, verdict: Verdict) -> None:
    # All or nothing: if we die, the input is examined again.
    conn.execute("begin immediate")
    try:
        group = None
        if verdict.kind != "fine":
            group = group_for(conn, state, item.target["key"], verdict)
            home = state / "crashes" / str(group)
            home.mkdir(parents=True, exist_ok=True)
            (home / item.digest[:16]).write_bytes(verdict.data)
            for extra in sorted(home.iterdir(), key=lambda p: (p.stat().st_size, p.name))[EXAMPLES:]:
                extra.unlink()
        conn.execute("insert into crashes (target_id, digest, path, found_at, size, group_id)"
                     " values (?, ?, ?, ?, ?, ?)", (item.target["id"], item.digest, str(item.path),
                                                    item.found_at, len(item.data), group))
    except BaseException:
        conn.execute("rollback")
        raise
    conn.execute("commit")


def groups(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(GROUPS).fetchall()
