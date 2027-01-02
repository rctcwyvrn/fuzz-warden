"""Decides whether a failure is the harness's fault or the library's."""

import re
import sqlite3
from pathlib import Path

from warden.config import Config
from warden.develop.session import TEXT, at_bench
from warden.report.report import queue as queue_report
from warden.triage.queue import NEWEST, subject
from warden.work import findings, jobs
from warden.work.came import Came, unanswered

BRIEF = Path(__file__).with_name("brief.md")
ANSWER = {
    "type": "object", "required": ["verdict", "title", "explanation", "reproduction", "attacker", "fix"],
    "properties": {"verdict": {"type": "string", "enum": [*findings.VERDICTS, "unclear"]}, "title": TEXT,
                   "explanation": TEXT, "reproduction": TEXT, "attacker": TEXT, "fix": TEXT}}


def group_of(conn: sqlite3.Connection, job: sqlite3.Row) -> tuple[int | None, sqlite3.Row | None]:
    """The group that the job is about, if any, and where its newest crash is from."""
    found = re.fullmatch(subject(0).replace("0", r"(\d+)"), job["subject"])
    return (None, None) if not found else (int(found[1]), conn.execute(NEWEST, (int(found[1]),)).fetchone())


def task(conn: sqlite3.Connection, job: sqlite3.Row, library: Path, saved: list[Path]) -> str:
    parts = [f"Package: {job['package']}\nThe library's source: {library}", f"# Failure: {job['subject']}", job["evidence"]]
    if saved:
        parts.append("Inputs for `replay`, the smallest first:\n" + "\n".join(f"- {path.name}" for path in saved))
    if known := findings.of(conn, job["package"]):
        parts.append("# Judged before\n\n" + "\n\n".join(f"{f['id']}. {f['verdict']}: {f['title']}\n{f['text'][:1500]}" for f in known))
    if failures := jobs.history(conn, job["id"]):
        parts.append("# Tried before, without a verdict\n\n" + "\n\n".join(f["reason"] for f in failures))
    return "\n\n".join(parts)


def triage(conn: sqlite3.Connection, config: Config, settings: Path, job: sqlite3.Row, attempt: int, base: str,
           program: str | None = None) -> Came:
    """[base] is for a failure without a saved input. Otherwise it is the commit that failed."""
    group, origin = group_of(conn, job)
    if group is not None and origin is None:
        return Came("succeeded", "this group is part of another now")
    base = origin["commit_id"] if origin else base
    saved = sorted((config.state / "crashes" / str(group)).glob("*"), key=lambda p: (p.stat().st_size, p.name)) if group else []
    outcome, _ = at_bench(
        conn, config, settings, role="triage", package=job["package"], attempt=attempt, base=base, brief=BRIEF,
        task=lambda space: task(conn, job, space.library, saved), schema=ANSWER, writes=True, saved=saved, program=program)
    if came := unanswered(outcome):
        return came
    a = outcome.answer
    text = (f"{a['explanation']}\n\nReproduction: {a['reproduction']}\n\nWho can cause it: {a['attacker']}\n\n"
            f"Fix: {a['fix']}\n\nFrom: {job['evidence']}")
    if a["verdict"] == "unclear":
        return Came("failed", f"{a['title']}\n\n{a['explanation']}")
    number = findings.add(conn, job, base, group, a["verdict"], a["title"], text)
    if a["verdict"] == "library":
        queue_report(conn, job["package"], number)
    if a["verdict"] == "harness":
        jobs.add(conn, "harness", job["package"], a["title"], f"Fix the harness, which fails although the library is right: {a['fix']}",
                 f"{a['explanation']}\n\nReproduction: {a['reproduction']}")
    return Came("succeeded", f"finding {number}, {a['verdict']}: {a['title']}")
