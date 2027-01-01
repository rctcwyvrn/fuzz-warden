"""The agent loop: one job after the other, as the budget allows."""

import dataclasses
import sqlite3
import time
from pathlib import Path

from warden.agent.budget import wait
from warden.build.build import commit_of
from warden.config import Config
from warden.develop.develop import develop
from warden.gate.gate import gate
from warden.review.review import review
from warden.store.lock import only_daemon
from warden.store.schema import open_store
from warden.work import jobs


def turn(conn: sqlite3.Connection, config: Config, settings: Path, program: str = "claude") -> str | None:
    """One attempt at one job, and what came of it. None if no job waits."""
    started = jobs.begin(conn)
    if started is None:
        return None
    job, attempt = started
    print(f"attempt {attempt}: {job['package']}: {job['subject']}", flush=True)
    outcome, reason, made = "interrupted", "warden stopped it", None
    try:
        base = commit_of(config.source, "main")
        done = develop(conn, config, settings, job, attempt, base, program)
        made = done.commit
        if done.outcome.kind == "limited":
            reason = done.outcome.detail
        elif done.outcome.kind == "failed":
            outcome, reason = "failed", done.outcome.detail
        elif made is None:
            outcome, reason = "failed", done.outcome.answer["summary"]
        else:
            print(f"for the gate: {made}\n{done.outcome.answer['summary']}", flush=True)
            verdict = gate(config, base, made, say=lambda line: print(line, flush=True))
            outcome = "succeeded" if verdict.passes else "failed"
            reason = f"{done.outcome.answer['summary']}\n\nThe gate: {verdict}"
            if verdict.passes:
                read = review(conn, config, attempt, base, made, program)
                outcome = "succeeded" if read.passes else "interrupted" if read.outcome.kind == "limited" else "failed"
                reason += f"\n\nThe review: {read}"
    except Exception as error:
        outcome, reason = "failed", f"{type(error).__name__}: {error}"
        raise
    finally:
        state = jobs.end(conn, attempt, outcome, reason, made)
    return f"{outcome}, and the job is {state}:\n{reason}"


def agent(config: Config, settings: Path, once: bool) -> None:
    if config.agent is None:
        raise SystemExit("the settings have no [agent]")
    with only_daemon(config.state) as alone:
        if not alone:
            raise SystemExit("a daemon uses this state directory")
        conn = open_store(config.state)
        jobs.recover(conn)
        while True:
            # One less, so that the review of what comes of it still fits.
            room = dataclasses.replace(config.agent, worker_sessions=config.agent.worker_sessions - 1)
            if (seconds := wait(conn, room, "developer", time.time())) > 0:
                if once:
                    raise SystemExit(f"no session may start for {seconds / 60:.0f} minutes")
                time.sleep(min(seconds, 600))
                continue
            came = turn(conn, config, settings)
            print(came or "no job waits", flush=True)
            if once:
                return
            if came is None:
                time.sleep(60)


def add_job(config: Config, package: str, subject: str, goal: str, evidence: str) -> None:
    if package not in config.packages:
        raise SystemExit(f"no such package; there are {', '.join(config.packages)}")
    number = jobs.add(open_store(config.state), "harness", package, subject, goal, evidence)
    print(f"job {number}" if number else "there is one with this subject, open or shelved")
