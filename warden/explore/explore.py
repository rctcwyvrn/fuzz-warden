"""The reverse engineer: reads a library next to what its harness reaches, and has ideas. Changes nothing."""

import sqlite3
from pathlib import Path

from warden.config import Config
from warden.develop.session import TEXT, at_bench, listed
from warden.work import facts, findings, ideas
from warden.work.came import Came, unanswered

BRIEF = Path(__file__).with_name("brief.md")
MOST = 6
ANSWER = {
    "type": "object", "required": ["summary", "ideas", "facts"],
    "properties": {"summary": TEXT, "facts": listed(text=TEXT, command=TEXT),
                   "ideas": listed(subject=TEXT, goal=TEXT, evidence=TEXT, planted_bug=TEXT)}}


def task(conn: sqlite3.Connection, job: sqlite3.Row, base: str, library: Path) -> str:
    package, parts = job["package"], []
    parts.append(f"Package: {job['package']}\nThe library's source: {library}\n\n# Question: {job['subject']}\n\n"
                 f"{job['goal']}\n\n# Why\n\n{job['evidence']}")
    if had := ideas.waiting(conn, package):
        parts.append("# Ideas that wait already\n\n" + "\n".join(f"- {i['subject']}" for i in had))
    if done := conn.execute("select subject, state from jobs where package = ? and id != ? order by id", (package, job["id"])).fetchall():
        parts.append("# Jobs so far\n\n" + "\n".join(f"- {j['subject']}: {j['state']}" for j in done))
    if known := facts.current(conn, package, base):
        parts.append("# Measured on this version\n\n" + "\n".join(f"- {f['text']}" for f in known))
    if found := findings.of(conn, package):
        parts.append("# Known failures\n\n" + "\n".join(f"- {f['verdict']}: {f['title']}" for f in found))
    return "\n\n".join(parts)


def explore(conn: sqlite3.Connection, config: Config, settings: Path, job: sqlite3.Row, attempt: int, base: str,
            program: str | None = None) -> Came:
    package = job["package"]
    outcome, _ = at_bench(
        conn, config, settings, role="explorer", package=package, attempt=attempt, base=base, brief=BRIEF,
        task=lambda space: task(conn, job, base, space.library), schema=ANSWER, writes=False, program=program)
    if came := unanswered(outcome):
        return came
    for fact in outcome.answer["facts"]:
        facts.add(conn, package, base, fact["text"], fact["command"])
    for idea in outcome.answer["ideas"][:MOST]:
        ideas.add(conn, package, base, idea["subject"], idea["goal"],
                  f"{idea['evidence']}\n\nA planted bug that would show it: {idea['planted_bug']}")
    return Came("succeeded", f"{outcome.answer['summary']}\n\n{min(MOST, len(outcome.answer['ideas']))} ideas")
