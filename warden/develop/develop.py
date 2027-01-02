"""One attempt of the harness developer at a job."""

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from warden.agent.outcome import Outcome
from warden.config import Config
from warden.develop.earlier import Earlier, earlier, told
from warden.develop.session import TEXT, at_bench, listed
from warden.develop.tree import commit, git
from warden.work import facts, jobs

BRIEF = Path(__file__).with_name("brief.md")
ANSWER = {
    "type": "object", "required": ["changed", "summary", "facts", "suspects"],
    "properties": {"changed": {"type": "boolean"}, "summary": TEXT, "facts": listed(text=TEXT, command=TEXT),
                   "suspects": listed(target=TEXT, error=TEXT, input=TEXT, reasons=TEXT)}}


@dataclass(frozen=True)
class Developed:
    outcome: Outcome
    commit: str | None  # None if there is nothing for the gate


def task(job: sqlite3.Row, failures: list[sqlite3.Row], known: list[sqlite3.Row], library: Path,
         change: Earlier | None = None) -> str:
    parts = [f"Package: {job['package']}\nThe library's source: {library}", f"# Job: {job['subject']}", job["goal"],
             f"# Why\n\n{job['evidence']}"]
    if failures:
        parts.append("# Tried before, and refused\n\n" + "\n\n".join(f"Attempt {f['id']}: {f['reason']}" for f in failures))
    if change:
        parts.append(told(change))
    if known:
        parts.append("# Known about this version of the harness\n\n" + "\n".join(
            f"- {f['text']} (shown by: {f['command']})" for f in known))
    return "\n\n".join(parts)


def develop(conn: sqlite3.Connection, config: Config, settings: Path, job: sqlite3.Row, attempt: int, base: str,
            program: str | None = None) -> Developed:
    """[settings] is the file that [config] was read from. Needs to be `apart`."""
    failures = jobs.history(conn, job["id"])
    change = earlier(config.source, failures, base)
    outcome, space = at_bench(
        conn, config, settings, role="developer", package=job["package"], attempt=attempt, base=base, brief=BRIEF,
        task=lambda space: task(job, failures, facts.current(conn, job["package"], base), space.library, change),
        schema=ANSWER, writes=True, files=change and change.files, program=program)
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
