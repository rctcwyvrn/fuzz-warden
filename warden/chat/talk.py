"""What a person and the planner have said to each other."""

import sqlite3
import time

from warden.store.events import record

SHOWN = 200  # messages in the tui
TOLD = 30  # messages that a model gets to read
NAMES = {"person": "you", "planner": "planner", "error": "no answer"}


def say(conn: sqlite3.Connection, text: str) -> int:
    """Something that the person says."""
    number = conn.execute("insert into chat (at, who, text) values (?, 'person', ?)", (time.time(), text)).lastrowid
    record(conn, "chat_asked", message=number)
    return number


def reply(conn: sqlite3.Connection, who: str, text: str, upto: int) -> None:
    """[upto] is the last message that it answers: others can have come while it was written."""
    conn.execute("insert into chat (at, who, text, upto) values (?, ?, ?, ?)", (time.time(), who, text, upto))
    record(conn, "chat_answered" if who == "planner" else "chat_failed", message=upto)


def waiting(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """What nobody has answered yet."""
    return conn.execute("select * from chat where who = 'person' and id > (select coalesce(max(upto), 0) from chat) order by id").fetchall()


def _clock(at: float) -> str:
    return time.strftime("%m-%d %H:%M", time.localtime(at))


def _latest(conn: sqlite3.Connection, most: int) -> list[sqlite3.Row]:
    return conn.execute("select * from chat order by id desc limit ?", (most,)).fetchall()[::-1]


def told(conn: sqlite3.Connection) -> str:
    """For a model. Empty if nobody has said anything."""
    return "\n\n".join(f"[{_clock(m['at'])}, {m['who']}]\n{m['text']}" for m in _latest(conn, TOLD) if m["who"] != "error")


def page(conn: sqlite3.Connection) -> str:
    """For the tui."""
    parts = [f"# {_clock(m['at'])}, {NAMES[m['who']]}\n\n{m['text']}" for m in _latest(conn, SHOWN)]
    if asked := waiting(conn):
        parts.append(f"# planner\n\nis answering, asked {time.time() - asked[0]['at']:.0f} s ago…")
    return "\n\n".join(parts) or "Ask the planner something, or ask for work. Jobs that it adds from here go before all others."
