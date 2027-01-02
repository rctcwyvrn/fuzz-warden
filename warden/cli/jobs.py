"""The agents' jobs: what each has come to, or one in full."""

import json
import sqlite3
import time


def clock(at: float) -> str:
    return time.strftime("%m-%d %H:%M", time.localtime(at))


def listing(conn: sqlite3.Connection, now: float) -> str:
    """By number, but those that wait and that a person asked for come first, as they are taken first."""
    lines = []
    for j in conn.execute("select * from jobs order by state = 'waiting' and id in (select job_id from requests) desc, id").fetchall():
        tries = conn.execute("select * from attempts where job_id = ? order by id", (j["id"],)).fetchall()
        what = f"{j['id']:3} {j['state']:8} {j['kind']:8} {j['package']}: {j['subject']}"
        if tries:
            last = tries[-1]
            came = last["outcome"] or f"at work for {(now - last['started_at']) / 60:.0f} min"
            what += f" ({len(tries)} tried; attempt {last['id']}: {came})"
        lines.append(what)
    return "\n".join(lines) or "none"


def in_full(conn: sqlite3.Connection, number: int) -> str:
    job = conn.execute("select * from jobs where id = ?", (number,)).fetchone()
    if job is None:
        raise SystemExit(f"there is no job {number}")
    parts = [f"job {number}, {job['state']}: {job['kind']}, {job['package']}: {job['subject']}", f"Goal: {job['goal']}",
             f"Why: {job['evidence']}"]
    gone = conn.execute("select * from withdrawals where job_id = ? order by id", (number,)).fetchall()
    if conn.execute("select 1 from requests where job_id = ?", (number,)).fetchone():
        parts.append("A person asked for it in the chat.")
    opened = conn.execute("select * from reopenings where job_id = ? order by id", (number,)).fetchall()
    for a in conn.execute("select * from attempts where job_id = ? order by id", (number,)).fetchall():
        ended = f" to {clock(a['ended_at'])}, {a['outcome']}" if a["ended_at"] else ", at work"
        ran = conn.execute("select payload from events where kind = 'model_ended' and json_extract(payload, '$.session') in"
                           " (select id from sessions where attempt_id = ?) order by id", (a["id"],)).fetchall()
        models = "".join(f"\n- {m['role']}, {m['by']}: {m['outcome']}, ${m['cost_usd']:.2f}" + (f", {m['detail']}" if m["detail"] else "")
                         for m in (json.loads(r["payload"]) for r in ran))
        parts.append(f"# Attempt {a['id']}, {clock(a['started_at'])}{ended}{models}" + (f"\n\n{a['reason']}" if a["reason"] else ""))
        parts += [f"# Opened again, {clock(r['at'])}\n\n{r['reason']}" for r in opened if r["attempt_id"] == a["id"]]
    parts += [f"# Withdrawn, {clock(w['at'])}\n\n{w['reason']}" for w in gone]
    return "\n\n".join(parts)
