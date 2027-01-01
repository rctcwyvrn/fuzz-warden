"""One attempt at the next job, by the agent that it is for."""

import sqlite3
from pathlib import Path

from warden.build.build import commit_of
from warden.config import Config
from warden.develop.develop import develop
from warden.explore.explore import explore
from warden.gate.gate import gate
from warden.review.review import review
from warden.triage.triage import triage
from warden.work import jobs
from warden.work.came import Came, unanswered


def say(text: str) -> None:
    print(text, flush=True)


def harness(conn: sqlite3.Connection, config: Config, settings: Path, job: sqlite3.Row, attempt: int, base: str,
            program: str = "claude") -> Came:
    """A change passes only if both the gate and the review let it."""
    done = develop(conn, config, settings, job, attempt, base, program)
    if came := unanswered(done.outcome):
        return came
    summary = done.outcome.answer["summary"]
    for s in done.outcome.answer["suspects"]:
        jobs.add(conn, "triage", job["package"], s["error"][:200], "Find out which side is wrong.",
                 f"The harness developer suspects this. The harness in front of you may not check it.\n"
                 f"Target: {s['target']}\nError: {s['error']}\nInput: {s['input']}\nReasons: {s['reasons']}")
    if done.commit is None:
        return Came("failed", summary)
    say(f"for the gate: {done.commit}\n{summary}")
    verdict = gate(config, base, done.commit, say=say)
    reason = f"{summary}\n\nThe gate: {verdict}"
    if not verdict.passes:
        return Came("failed", reason, done.commit)
    read = review(conn, config, attempt, base, done.commit, program)
    outcome = "succeeded" if read.passes else "interrupted" if read.outcome.kind == "limited" else "failed"
    return Came(outcome, f"{reason}\n\nThe review: {read}", done.commit)


def turn(conn: sqlite3.Connection, config: Config, settings: Path, program: str = "claude") -> str | None:
    """What came of it. None if no job waits."""
    started = jobs.begin(conn)
    if started is None:
        return None
    job, attempt = started
    say(f"attempt {attempt}, {job['kind']}: {job['package']}: {job['subject']}")
    came = Came("interrupted", "warden stopped it")
    try:
        does = {"harness": harness, "explore": explore, "triage": triage}[job["kind"]]
        came = does(conn, config, settings, job, attempt, commit_of(config.source, "main"), program)
    except Exception as error:
        came = Came("failed", f"{type(error).__name__}: {error}")
        raise
    finally:
        state = jobs.end(conn, attempt, came.outcome, came.reason, came.commit)
    return f"{came.outcome}, and the job is {state}:\n{came.reason}"
