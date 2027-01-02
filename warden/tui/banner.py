"""The status of the campaign, as a model wrote it, above all panels."""

import sqlite3
from dataclasses import dataclass

from warden.config import Config
from warden.summarize.due import latest
from warden.tui.text import Line, apart, clock, fit, since
from warden.tui.wrap import wrap

MOST = 5  # lines below the headline
KEPT = 20  # summaries on the page
STYLES = {"good": "good", "warning": "warn", "bad": "bad"}


@dataclass(frozen=True)
class Banner:
    at: float | None  # None if there is no summary yet
    health: str
    headline: str
    text: str
    stale: float  # seconds after which it is too old to be believed
    writes: bool  # a new one is being written, or the process that did so has died
    failed: str | None  # why the last try gave none


def banner(conn: sqlite3.Connection, config: Config) -> Banner | None:
    """None if the settings do not ask for summaries."""
    if config.agent is None or config.agent.summary is None:
        return None
    last = latest(conn)
    tried = conn.execute("select * from sessions where role = 'summarizer' order by id desc limit 1").fetchone()
    writes = tried is not None and tried["ended_at"] is None
    failed = (tried["detail"] or tried["outcome"]) if tried and not writes and tried["outcome"] != "answered" else None
    return Banner(*(last["at"], last["health"], last["headline"], last["text"]) if last else (None, "", "", ""),
                  2 * 60 * config.agent.summary.every_minutes, writes, failed)


def lines(b: Banner | None, now: float, width: int, room: int) -> list[Line]:
    """At most [room] lines, and the headline alone if there is no room for more than it."""
    if b is None or room < 1:
        return []
    notes = ((" the last try failed ", "bad"),) if b.failed else ((" writing ", "dim"),) if b.writes else ()
    if b.at is None:
        why = b.failed or ("the first is being written" if b.writes else "`warden summarize` has written none")
        return [apart(((" no status yet: ", "dim"), (why, "")), notes, width)]
    old = now - b.at > b.stale
    age = (f" {'STALE, ' if old else ''}{since(now - b.at)} ago ", "bad" if old else "dim")
    style = "dim" if old else STYLES[b.health]
    head = apart(((f" {b.health.upper()} ", style), (b.headline, "title")), (*notes, age), width)
    body = wrap(b.text, max(1, width - 2))
    most = min(MOST, room - 1)
    if len(body) > most > 0:
        body = [*body[:most - 1], f"{body[most - 1]} … (s shows all)"]
    return [head, *(fit(((" ", ""), (line, "")), width) for line in body[:most])]


def page(conn: sqlite3.Connection) -> str:
    rows = conn.execute("select * from summaries order by id desc limit ?", (KEPT,)).fetchall()
    return "\n\n".join(f"# {clock(r['at'])}, {r['health']}: {r['headline']}\n\n{r['text']}" for r in rows) or "no status yet"
