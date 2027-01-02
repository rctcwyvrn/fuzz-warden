"""Copies the agent's branch to a repository elsewhere, if the settings name one."""

import json
import os
import sqlite3
import subprocess

from warden.config import Config
from warden.merge.branch import tip
from warden.store.events import record

SECONDS = 300


def last(conn: sqlite3.Connection) -> dict | None:
    """What was pushed, and where to."""
    row = conn.execute("select payload from events where kind = 'pushed' order by id desc limit 1").fetchone()
    return json.loads(row["payload"]) if row else None


def push(conn: sqlite3.Connection, config: Config) -> str | None:
    """What to say about it. None if there is nothing new. A failure is no reason to stop: the next call tries again."""
    to, branch = config.agent.push_to, config.agent.branch
    now = tip(config.source, branch)
    this = {"to": to, "branch": branch, "commit": now}
    if to is None or now is None or last(conn) == this:
        return None
    # Nobody is there to answer a question.
    environment = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")} | {
        "GIT_TERMINAL_PROMPT": "0", "GIT_SSH_COMMAND": os.environ.get("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")}
    try:
        # Never with force: what is there and not here is somebody's.
        subprocess.run(["git", "-C", config.source, "-c", "core.hooksPath=/dev/null", "push", "--quiet", "--", to,
                        f"{now}:refs/heads/{branch}"],
                       check=True, capture_output=True, text=True, timeout=SECONDS, env=environment)
    except subprocess.CalledProcessError as error:
        return f"{branch} is not pushed to {to}: {error.stderr.strip()}"
    except subprocess.TimeoutExpired:
        return f"{branch} is not pushed to {to}: it took more than {SECONDS} seconds"
    record(conn, "pushed", **this)
    return f"pushed {branch} to {to}: {now}"
