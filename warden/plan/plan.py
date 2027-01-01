"""Chooses what the agents do next."""

import shutil
import sqlite3
from pathlib import Path

from warden.agent.outcome import Outcome
from warden.agent.run import Session, run
from warden.build.build import commit_of
from warden.config import Config
from warden.develop.session import TEXT
from warden.develop.tree import export
from warden.plan.digest import digest
from warden.store.events import record
from warden.work import ideas, jobs

BRIEF = Path(__file__).with_name("brief.md")
MOST = 3
QUIET_HOURS = 6
ANSWER = {
    "type": "object", "required": ["reasons", "jobs"],
    "properties": {"reasons": TEXT, "jobs": {"type": "array", "items": {
        "type": "object", "required": ["kind", "package", "subject", "goal", "evidence", "idea"],
        "properties": {"kind": {"type": "string", "enum": ["harness", "explore"]}, "package": TEXT, "subject": TEXT,
                       "goal": TEXT, "evidence": TEXT, "idea": {"type": "integer"}}}}}}


def due(conn: sqlite3.Connection, now: float) -> bool:
    """If nothing waits, and something has happened since the last time, or that was long ago."""
    if conn.execute("select 1 from jobs where state = 'waiting'").fetchone():
        return False
    last = conn.execute("select max(started_at) at from sessions where role = 'planner' and outcome != 'limited'").fetchone()["at"]
    if last is None or now - last > QUIET_HOURS * 3600:
        return True
    return conn.execute("select 1 from attempts where ended_at > ?", (last,)).fetchone() is not None


def plan(conn: sqlite3.Connection, config: Config, program: str = "claude") -> tuple[Outcome, list[int]]:
    """Returns the numbers of the new jobs too."""
    home = config.state / "plan"
    shutil.rmtree(home, ignore_errors=True)
    export(config.source, commit_of(config.source, "main"), home)
    outcome = run(conn, config, Session(role="planner", directory=home, system=BRIEF.read_text(),
                                        task=digest(conn, config), schema=ANSWER), program=program)
    if outcome.kind != "answered":
        return outcome, []
    added, refused = [], []
    open_ideas = {i["id"]: i["package"] for i in ideas.waiting(conn)}
    for job in outcome.answer["jobs"][:MOST]:
        number = None
        if job["package"] in config.packages:
            number = jobs.add(conn, job["kind"], job["package"], job["subject"], job["goal"], job["evidence"])
        if number is None:
            refused.append(job["subject"])
            continue
        added.append(number)
        if open_ideas.get(job["idea"]) == job["package"]:
            ideas.taken(conn, job["idea"], number)
    record(conn, "planned", jobs=added, refused=refused, reasons=outcome.answer["reasons"])
    return outcome, added
