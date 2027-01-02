"""`warden unshelve`: what is shelved, and another chance for some of it."""

import sqlite3

from warden.work.reopen import reopen

WIDTH = 160


def listing(conn: sqlite3.Connection) -> str:
    lines = []
    for j in conn.execute("select * from jobs where state = 'shelved' order by id").fetchall():
        last = conn.execute("select * from attempts where job_id = ? and outcome = 'failed' order by id desc limit 1", (j["id"],)).fetchone()
        why = " ".join((last["reason"] or "").split()) if last else ""
        lines.append(f"{j['id']:3} {j['kind']:8} {j['package']}: {j['subject']}"
                     + (f"\n    attempt {last['id']}: {why[:WIDTH]}{'…' if len(why) > WIDTH else ''}" if last else ""))
    return "\n".join(lines) or "nothing is shelved"


def unshelve(conn: sqlite3.Connection, numbers: list[int], because: str | None) -> str:
    if not numbers:
        return listing(conn)
    if not (because or "").strip():
        raise SystemExit("say why with --because: whoever tries next reads it")
    try:
        reopen(conn, numbers, because.strip())
    except ValueError as error:
        raise SystemExit(f"nothing was changed: {error}") from None
    return f"waiting again: {', '.join(map(str, dict.fromkeys(numbers)))}"
