"""One attempt of the harness developer at a job."""

import shutil
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

from warden.agent.outcome import Outcome
from warden.agent.run import Session, run
from warden.build.attempt import attempt as build
from warden.campaign.stop import stop
from warden.campaign.unit import systemctl
from warden.config import Config
from warden.develop.tree import commit, git
from warden.develop.workspace import prepare
from warden.work import facts, jobs

BRIEF = Path(__file__).with_name("brief.md")
TOOLS = ("build", "fuzz", "replay", "unreached", "planted")
TEXT = {"type": "string"}
# From wherever the session starts it, and not from a directory of the agent's.
SERVER = (f"import sys; sys.path.insert(0, {str(Path(__file__).parents[2])!r});"
          " from warden.develop.server import main; main()")


def listed(**fields: dict) -> dict:
    return {"type": "array", "items": {"type": "object", "properties": fields, "required": list(fields)}}


ANSWER = {
    "type": "object", "required": ["changed", "summary", "facts", "suspects"],
    "properties": {"changed": {"type": "boolean"}, "summary": TEXT, "facts": listed(text=TEXT, command=TEXT),
                   "suspects": listed(target=TEXT, error=TEXT, input=TEXT, reasons=TEXT)}}


@dataclass(frozen=True)
class Developed:
    outcome: Outcome
    commit: str | None  # None if there is nothing for the gate


def task(job: sqlite3.Row, failures: list[sqlite3.Row], known: list[sqlite3.Row], library: Path) -> str:
    parts = [f"Package: {job['package']}\nThe library's source: {library}", f"# Job: {job['subject']}", job["goal"],
             f"# Why\n\n{job['evidence']}"]
    if failures:
        parts.append("# Tried before, and refused\n\n" + "\n\n".join(f["reason"] for f in failures))
    if known:
        parts.append("# Known about this version of the harness\n\n" + "\n".join(
            f"- {f['text']} (shown by: {f['command']})" for f in known))
    return "\n\n".join(parts)


def sweep(prefix: str) -> None:
    """Stops what the session's tools have left."""
    for line in systemctl("list-units", "--all", "--plain", "--no-legend", f"{prefix}-*.service").splitlines():
        stop(line.split()[0], prefix)


def develop(conn: sqlite3.Connection, config: Config, settings: Path, job: sqlite3.Row, attempt: int, base: str,
            program: str = "claude") -> Developed:
    """[settings] is the file that [config] was read from. Needs the lock of the state directory."""
    home, prefix = config.state / "attempts" / str(attempt), f"{config.unit_prefix}-attempt{attempt}"
    built = build(config.source, base, job["package"], config.state / "attempts" / "roots" / str(attempt))
    if built.path is None:
        return Developed(Outcome("failed", None, f"the harness on main does not build:\n{built.log}"), None)
    space = prepare(home, config.source, base, built.path)
    session = Session(
        role="developer", directory=space.repository, also=(space.library,), writes=True, system=BRIEF.read_text(),
        task=task(job, jobs.history(conn, job["id"]), facts.current(conn, job["package"], base), space.library),
        schema=ANSWER, tools=TOOLS,
        server=(sys.executable, "-P", "-c", SERVER, str(settings.resolve()), str(space.home), job["package"], base, prefix))
    try:
        outcome = run(conn, config, session, attempt, program=program)
    finally:
        sweep(prefix)
        shutil.rmtree(space.campaigns, ignore_errors=True)
    if outcome.kind != "answered":
        return Developed(outcome, None)
    for fact in outcome.answer["facts"]:
        facts.add(conn, job["package"], base, fact["text"], fact["command"])
    if not outcome.answer["changed"]:
        return Developed(outcome, None)
    made = commit(config.source, base, space.repository, f"Improve the harness of {job['package']} (job {job['id']})")
    # So that git keeps it, and a person can look at it.
    git(config.source, "update-ref", f"refs/warden/attempt-{attempt}", made)
    return Developed(outcome, made)
