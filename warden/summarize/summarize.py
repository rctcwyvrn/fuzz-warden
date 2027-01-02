"""Has a model say how the campaign goes, for the person who looks at the dashboard."""

import dataclasses
import sqlite3
import sys
import time
from pathlib import Path

from warden.agent.outcome import Outcome
from warden.agent.run import Session, run
from warden.config import Config
from warden.develop.session import TEXT
from warden.summarize.facts import facts

BRIEF = Path(__file__).with_name("brief.md")
ROOT = Path(__file__).resolve().parents[2]
SERVER = f"import sys; sys.path.insert(0, {str(ROOT)!r}); from warden.summarize.server import main; main()"
HEALTH = ("good", "warning", "bad")
ANSWER = {"type": "object", "required": ["health", "headline", "text"],
          "properties": {"health": {"type": "string", "enum": list(HEALTH)}, "headline": TEXT, "text": TEXT}}


def limited(config: Config) -> Config:
    """With the summaries' own limits, and their model for the only role that matters here."""
    s = config.agent.summary
    return dataclasses.replace(config, agent=dataclasses.replace(
        config.agent, roles=config.agent.roles | {"summarizer": (s.model,)}, session_minutes=s.session_minutes, session_usd=s.session_usd))


def summarize(conn: sqlite3.Connection, config: Config, program: str | None = None) -> Outcome:
    now = time.time()  # What happens from here on is news for the next one.
    session = Session(
        role="summarizer", directory=config.state.resolve(), also=(config.source.resolve(), ROOT), system=BRIEF.read_text(),
        task=f"The state directory: {config.state.resolve()}\nThe harnesses: {config.source.resolve()}\nWarden's source: {ROOT}\n\n{facts(conn, config, now)}",
        schema=ANSWER, tools=("query",), server=(sys.executable, "-P", "-c", SERVER, str(config.state.resolve())))
    outcome = run(conn, limited(config), session, program=program)
    if outcome.kind == "answered":
        a = outcome.answer
        conn.execute("insert into summaries (at, health, headline, text) values (?, ?, ?, ?)",
                     (now, a["health"], " ".join(a["headline"].split()), a["text"].strip()))
    return outcome
