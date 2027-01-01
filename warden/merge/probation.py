"""Watches merged changes for a day of CPU time, and takes out what does harm."""

import sqlite3
import time

from warden.config import Config
from warden.gate.bugs import judge
from warden.merge.branch import Conflict
from warden.merge.merge import revert
from warden.planted.bug import bugs
from warden.planted.build import build_all
from warden.planted.hunt_all import hunt_all
from warden.rotation.candidates import quarantined
from warden.store.events import record
from warden.work import jobs

HOURS = 24
FLOOD = 50  # crashes that one fuzzer has saved
HUNT_SECONDS = 300

SINCE = """
from leases l join targets t on t.id = l.target_id join builds b on b.id = t.build_id
where b.package in (select value from json_each(?)) and b.built_at >= ?
"""


def packages(merge: sqlite3.Row) -> str:
    """As JSON, for SINCE."""
    return "[" + ",".join(f'"{name}"' for name in merge["packages"].splitlines()) + "]"


def cpu_hours(conn: sqlite3.Connection, merge: sqlite3.Row) -> float:
    return conn.execute("select coalesce(sum(l.cpu_seconds), 0) s" + SINCE, (packages(merge), merge["at"])).fetchone()["s"] / 3600


def harm(conn: sqlite3.Connection, config: Config, merge: sqlite3.Row) -> str | None:
    """What the fuzzers show, if it is the harness's fault. Crashes alone are not: they may be what the change is for."""
    since = packages(merge), merge["at"]
    for row in conn.execute("select distinct t.id, t.key, l.variant" + SINCE, since).fetchall():
        if quarantined(conn, row["id"], row["variant"], config.max_failures):
            last = conn.execute("select reason from leases where target_id = ? and variant = ? and state = 'failed'"
                                " order by id desc limit 1", (row["id"], row["variant"])).fetchone()["reason"]
            return f"{row['key']} [{row['variant']}] does not run any more: {last}"
    for row in conn.execute("select t.id, t.key, max(s.crashes) n from samples s join leases l on l.id = s.lease_id"
                            " join targets t on t.id = l.target_id join builds b on b.id = t.build_id"
                            " where b.package in (select value from json_each(?)) and b.built_at >= ? group by t.id", since).fetchall():
        if row["n"] < FLOOD:
            continue
        fault = conn.execute("select f.title from findings f join crashes c on c.group_id = f.group_id"
                             " where f.verdict = 'harness' and c.target_id = ? limit 1", (row["id"],)).fetchone()
        if fault:
            return f"{row['key']} saved {row['n']} crashes, and the harness is at fault: {fault['title']}"
    return None


def lost_bugs(config: Config, merge: sqlite3.Row) -> list[str]:
    """The gate's question once more: chance may have helped the change then."""
    names = merge["packages"].splitlines()

    def hunter(commit: str):
        return lambda found: hunt_all(config, found, build_all(config, commit, found, config.state / "gate/roots/probation"), HUNT_SECONDS)

    old, new = (bugs(config.source, commit, names) for commit in (merge["base"], merge["commit_id"]))
    return judge(old, new, with_new=hunter(merge["commit_id"]), with_old=hunter(merge["base"]), anywhere=lambda _: {},
                 same=lambda _: False, only_problems=True).problems


def probation(conn: sqlite3.Connection, config: Config) -> list[str]:
    """What was decided. The newest change is the first to be blamed."""
    said, blamed = [], set()
    for merge in conn.execute("select * from merges where state = 'probation' order by id desc").fetchall():
        names = set(merge["packages"].splitlines())
        if names & blamed:
            continue  # It gets another look without the later change.
        reason, over = harm(conn, config, merge), not names or cpu_hours(conn, merge) >= HOURS
        if reason is None and over and (lost := lost_bugs(config, merge)):
            reason = "; ".join(lost)
        if reason is not None:
            blamed |= names
            try:
                revert(conn, config, merge, reason)
                said.append(f"reverted merge {merge['id']}: {reason}")
            except Conflict as error:
                conn.execute("update merges set state = 'stuck', ended_at = ?, reason = ? where id = ?",
                             (time.time(), f"{reason}; it cannot be reverted, as later changes touch {error}", merge["id"]))
                record(conn, "revert_failed", merge=merge["id"], files=str(error))
                jobs.add(conn, "harness", merge["packages"].splitlines()[0], f"Repair merge {merge['id']}",
                         "Undo or repair what an earlier change broke. It cannot be reverted, as later changes build on it.",
                         f"The change is {merge['commit_id']}. {reason}")
                said.append(f"merge {merge['id']} should be reverted, but later changes touch {error}")
        elif over:
            conn.execute("update merges set state = 'kept', ended_at = ? where id = ?", (time.time(), merge["id"]))
            record(conn, "probation_passed", merge=merge["id"])
            said.append(f"merge {merge['id']} passed its probation")
    return said
