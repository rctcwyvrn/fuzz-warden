"""Takes an accepted change in, and takes it out again."""

import sqlite3
import time

from warden.build.build import build
from warden.config import Config
from warden.gate.affected import affected, derivations
from warden.merge.branch import combine, commit_tree, move, tip
from warden.store.events import record
from warden.work import jobs


def build_all(conn: sqlite3.Connection, config: Config, packages: list[str], commit: str) -> None:
    """The daemon runs the latest build that is registered, from its next lease on."""
    for package in packages:
        try:
            build(conn, config, package, commit)
        except SystemExit as error:  # The old build goes on, and a person should look.
            record(conn, "build_failed", package=package, commit=commit, error=str(error)[:500])


def merge(conn: sqlite3.Connection, config: Config, attempt: int, base: str, head: str) -> int:
    """[head] is a child of [base], which is where the branch is. Returns the number of the merge."""
    packages = sorted(affected(derivations(config.source, base), derivations(config.source, head)) & config.packages.keys())
    move(config, base, head)
    number = conn.execute("insert into merges (attempt_id, commit_id, base, packages, at, state) values (?, ?, ?, ?, ?, 'probation')",
                          (attempt, head, base, "\n".join(packages), time.time())).lastrowid
    record(conn, "merged", merge=number, attempt=attempt, commit=head, packages=packages)
    build_all(conn, config, packages, head)
    return number


def revert(conn: sqlite3.Connection, config: Config, merge: sqlite3.Row, reason: str) -> str:
    """Raises Conflict if later changes depend on it."""
    now = tip(config.source, config.agent.branch)
    tree = combine(config.source, now, merge["base"], base=merge["commit_id"])
    made = commit_tree(config.source, tree, [now], f"Revert {merge['commit_id'][:12]}, which failed its probation")
    move(config, now, made)
    conn.execute("update merges set state = 'reverted', ended_at = ?, reason = ? where id = ?", (time.time(), reason, merge["id"]))
    record(conn, "reverted", merge=merge["id"], commit=made, reason=reason)
    jobs.undo(conn, merge["attempt_id"], f"It was merged, and reverted later: {reason}")
    build_all(conn, config, merge["packages"].splitlines(), made)
    return made
