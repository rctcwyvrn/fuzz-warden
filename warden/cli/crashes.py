"""Puts what the fuzzers saved into groups."""

import os
import subprocess
import time
from pathlib import Path

from warden.config import Config
from warden.crashes.examine import examine
from warden.crashes.group import add, groups
from warden.crashes.saved import saved
from warden.store.events import record
from warden.store.lock import only_daemon
from warden.store.schema import open_store


def spare_core(config: Config) -> int:
    allowed = os.sched_getaffinity(0)
    return max(allowed - set(config.cores) or allowed)


def crashes(config: Config, minutes: float, cpu: int | None = None) -> str:
    with only_daemon(config.state, "crashes.lock") as alone:
        if not alone:
            raise SystemExit("crashes of this state directory are being examined already")
        os.sched_setaffinity(0, {spare_core(config) if cpu is None else cpu})
        conn, until = open_store(config.state), time.monotonic() + minutes * 60
        work, done, failed = saved(conn, config), 0, 0
        for item in work:
            if time.monotonic() > until:
                break
            t = item.target
            try:
                verdict = examine(Path(t["store_path"]), t["fuzzer"], t["location"], bool(t["sequence"]),
                                  item.data, item.hang)
            except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                record(conn, "examine_failed", path=str(item.path), error=str(error)[:500])
                failed += 1
                continue
            add(conn, config.state, item, verdict)
            done += 1
    left = len(work) - done - failed
    return f"{done} examined, {failed} could not be, {left} left\n{listing(conn)}"


def listing(conn) -> str:
    lines = []
    for g in groups(conn):
        last = time.strftime("%m-%d %H:%M", time.localtime(g["last"]))
        lines.append(f"  group {g['id']}: {g['n']} {g['kind']}, last {last}, {g['key']}: {g['error']}")
    return "\n".join(lines) or "  none"
