"""The agent loop: looks at new crashes, plans when nothing waits, and does one job after the other."""

import sqlite3
import time
from pathlib import Path

from warden.agent.apart import apart
from warden.agent.budget import wait
from warden.cli.crashes import crashes
from warden.config import Config
from warden.loop.turn import turn
from warden.merge.branch import Conflict, up_to_date
from warden.merge.probation import probation
from warden.merge.push import push
from warden.plan.plan import due, paused, plan
from warden.store.schema import open_store
from warden.triage.queue import queue
from warden.work import jobs

MINUTES = 10


def idle(conn: sqlite3.Connection, config: Config, now: float) -> str:
    """Says also why there is no new plan, or a wrong setting looks like a lack of work."""
    if conn.execute("select 1 from jobs where state = 'waiting'").fetchone():
        return "no job may start: the models for those that wait rest"
    until, reason = paused(conn, now) or (now, "")
    if (seconds := wait(conn, config.agent, "planner", now)) > until - now:
        until, reason = now + seconds, "the planner's models rest, or its sessions of the day are used up"
    if not reason:
        return "no job waits"
    return f"no job waits, and planning is paused until {time.strftime('%H:%M', time.localtime(until))}: {' '.join(reason.split())[:300]}"


def step(conn: sqlite3.Connection, config: Config, settings: Path, program: str | None = None) -> tuple[str, float]:
    """Plans if need be, then one job. Returns what came of it, and for how long there is nothing to do."""
    crashes(config, MINUTES, config.cores[0])
    queue(conn, config)
    said = probation(conn, config)
    try:
        up_to_date(config)
    except Conflict as error:
        return "\n".join([*said, f"main and {config.agent.branch} both change {error}: somebody has to merge them"]), 600
    if due(conn, time.time()) and not wait(conn, config.agent, "planner", time.time()):
        outcome, added = plan(conn, config, program)
        said.append(f"planned {len(added)} jobs: {outcome.answer['reasons']}" if outcome.answer else f"no plan: {outcome.detail}")
    if (seconds := wait(conn, config.agent, "worker", time.time())) > 0:
        return "\n".join([*said, f"no job may start for {seconds / 60:.0f} minutes"]), min(seconds, 600)
    came = turn(conn, config, settings, program)
    return "\n".join([*said, came or idle(conn, config, time.time())]), 0 if came else 300


def agent(config: Config, settings: Path, once: bool) -> None:
    if config.agent is None:
        raise SystemExit("the settings have no [agent]: run `warden setup-agents`")
    with apart(config) as mine:
        conn = open_store(mine.state)
        jobs.recover(conn)
        while True:
            came, seconds = step(conn, mine, settings)
            print(came, flush=True)
            if said := push(conn, mine):
                print(said, flush=True)
            if once:
                return
            time.sleep(seconds)


def add_job(config: Config, package: str, subject: str, goal: str, evidence: str) -> None:
    if package not in config.packages:
        raise SystemExit(f"no such package; there are {', '.join(config.packages)}")
    number = jobs.add(open_store(config.state), "harness", package, subject, goal, evidence)
    print(f"job {number}" if number else "there is one with this subject, open or shelved")
