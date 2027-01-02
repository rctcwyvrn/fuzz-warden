"""Has the planner answer what the person said."""

import dataclasses
import shutil
import sqlite3
import sys
import time
from pathlib import Path

from warden.agent.outcome import Outcome
from warden.agent.run import Session, run
from warden.chat.talk import reply, told, waiting
from warden.config import Config
from warden.develop.session import TEXT
from warden.develop.tree import export
from warden.merge.branch import tip
from warden.plan.adopt import JOBS, adopt
from warden.summarize.facts import facts
from warden.summarize.summarize import ROOT, SERVER
from warden.work.withdraw import withdraw

BRIEF = Path(__file__).with_name("brief.md")
MINUTES, USD = 10, 1.0  # for one answer, if the settings do not allow less
ANSWER = {
    "type": "object", "required": ["text", "jobs", "withdraw"],
    "properties": {"text": TEXT, "jobs": JOBS, "withdraw": {"type": "array", "items": {
        "type": "object", "required": ["job", "reason"], "properties": {"job": {"type": "integer"}, "reason": TEXT}}}}}


def limited(config: Config) -> Config:
    """The planner's models, for a role that does not use up the planner's sessions."""
    agent = config.agent
    return dataclasses.replace(config, agent=dataclasses.replace(
        agent, roles=agent.roles | {"chat": agent.roles["planner"]}, session_minutes=min(agent.session_minutes, MINUTES),
        session_usd=min(agent.session_usd, USD)))


def act(conn: sqlite3.Connection, config: Config, answer: dict) -> list[str]:
    """Does what the answer asks for. Says what became of each part, as the model cannot know."""
    done = []
    for each in answer["withdraw"]:
        try:
            withdraw(conn, each["job"], each["reason"])
            done.append(f"- withdrawn: job {each['job']}")
        except ValueError as error:
            done.append(f"- not withdrawn: {error}")
    added, refused = adopt(conn, config, answer["jobs"], requested=True)
    for number in added:
        job = conn.execute("select * from jobs where id = ?", (number,)).fetchone()
        done.append(f"- added: job {number}, {job['kind']}, {job['package']}: {job['subject']}")
    return done + [f"- not added: {subject}: {why}" for subject, why in refused]


def answer(conn: sqlite3.Connection, config: Config, program: str | None = None) -> Outcome | None:
    """One answer to all that waits. None if nothing does."""
    asked = waiting(conn)
    if not asked:
        return None
    state, home, upto = config.state.resolve(), config.state.resolve() / "chat", asked[-1]["id"]
    shutil.rmtree(home, ignore_errors=True)
    export(config.source, tip(config.source, config.agent.branch) or "refs/heads/main", home)
    task = "\n\n".join([
        f"The state directory: {state}\nThe harness repository: {home}\nWarden's source: {ROOT}",
        "# The conversation so far\n\n" + told(conn), "# The messages to answer\n\n" + "\n\n".join(m["text"] for m in asked),
        facts(conn, config, time.time())])
    outcome = run(conn, limited(config), Session(
        role="chat", directory=state, also=(ROOT,), system=BRIEF.read_text(), task=task, schema=ANSWER, tools=("query",),
        server=(sys.executable, "-P", "-c", SERVER, str(state))), program=program)
    if outcome.kind == "answered":
        done = act(conn, config, outcome.answer)
        reply(conn, "planner", "\n\n".join(filter(None, [outcome.answer["text"].strip(), "\n".join(done)])), upto)
    else:
        reply(conn, "error", outcome.detail or outcome.kind, upto)
    return outcome
