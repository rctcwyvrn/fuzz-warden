"""One attempt at the next job, by the agent that it is for."""

import sqlite3
import time
from dataclasses import replace
from pathlib import Path

from warden.agent.allowance import role_rests
from warden.config import Config
from warden.develop.develop import develop
from warden.explore.explore import explore
from warden.gate.gate import gate
from warden.merge.branch import up_to_date
from warden.merge.merge import merge
from warden.report.report import report
from warden.review.review import Review, review
from warden.rotation.borrow import borrowed
from warden.triage.triage import triage
from warden.work import jobs
from warden.work.came import Came, unanswered

REVIEW_HOURS = 6  # longer than the limit of 5 hours that Claude's accounts have
ROLE = {"harness": "developer", "explore": "explorer", "triage": "triage", "report": "reporter"}  # by kind of job


def say(text: str) -> None:
    print(text, flush=True)


def reviewed(conn: sqlite3.Connection, config: Config, attempt: int, base: str, head: str, program: str | None) -> Review:
    """Waits while the reviewer is limited: otherwise a change that the gate has passed would be made all over again."""
    read, minutes = review(conn, config, attempt, base, head, program), config.agent.limit_pause_minutes
    for _ in range(int(REVIEW_HOURS * 60 / minutes) if minutes > 0 else 0):
        if read.outcome.kind != "limited":
            break
        say(f"{head} waits {minutes:g} minutes for its review: {read.outcome.detail}")
        time.sleep(minutes * 60)
        read = review(conn, config, attempt, base, head, program)
    return read


def harness(conn: sqlite3.Connection, config: Config, settings: Path, job: sqlite3.Row, attempt: int, base: str,
            program: str | None = None) -> Came:
    """A change passes only if both the gate and the review let it."""
    done = develop(conn, config, settings, job, attempt, base, program)
    if came := unanswered(done.outcome):
        if done.unfinished:
            came = replace(came, reason=f"{came.reason}\n\nWhat it changed until then is kept for the next attempt.", commit=done.unfinished)
        return came
    summary = done.outcome.answer["summary"]
    for s in done.outcome.answer["suspects"]:
        jobs.add(conn, "triage", job["package"], s["error"][:200], "Find out which side is wrong.",
                 f"The harness developer suspects this. The harness in front of you may not check it.\n"
                 f"Target: {s['target']}\nError: {s['error']}\nInput: {s['input']}\nReasons: {s['reasons']}")
    if done.commit is None:
        return Came("failed", summary)
    say(f"for the gate: {done.commit}\n{summary}")
    with borrowed(conn, config, say) as wider:
        verdict = gate(wider, base, done.commit, say=say)
    # What decided comes first: many readers, such as the planner, only see the start.
    reason = f"The gate: {verdict}\n\nThe developer: {summary}"
    if not verdict.passes:
        return Came("failed", reason, done.commit)
    read = reviewed(conn, config, attempt, base, done.commit, program)
    outcome = "succeeded" if read.passes else "interrupted" if read.outcome.kind == "limited" else "failed"
    reason = f"The review: {read}\n\n{reason}"
    if outcome == "succeeded":
        reason = f"Merge {merge(conn, config, attempt, base, done.commit)}, on probation.\n\n{reason}"
    return Came(outcome, reason, done.commit)


def turn(conn: sqlite3.Connection, config: Config, settings: Path, program: str | None = None) -> str | None:
    """What came of it. None if no job waits."""
    # While the models of one agent rest, the jobs of others go first.
    started = jobs.begin(conn, [kind for kind, role in ROLE.items() if role_rests(conn, config.agent, role, time.time())])
    if started is None:
        return None
    job, attempt = started
    say(f"attempt {attempt}, {job['kind']}: {job['package']}: {job['subject']}")
    came = Came("interrupted", "warden stopped it")
    try:
        does = {"harness": harness, "explore": explore, "triage": triage, "report": report}[job["kind"]]
        came = does(conn, config, settings, job, attempt, up_to_date(config), program)
    except Exception as error:
        came = Came("failed", f"{type(error).__name__}: {error}")
        raise
    finally:
        state = jobs.end(conn, attempt, came.outcome, came.reason, came.commit)
    return f"{came.outcome}, and the job is {state}:\n{came.reason}"
