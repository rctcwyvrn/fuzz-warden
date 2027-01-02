"""The loop. Keeps nothing in memory that matters, so it can be restarted at any time."""

import signal
import subprocess
import time

from warden.campaign import unit as units
from warden.config import Config
from warden.rotation.borrow import lent
from warden.rotation.candidates import candidates
from warden.rotation.lease import LENT, LIVE, finish, start, watch
from warden.store.events import record
from warden.store.lock import only_daemon
from warden.store.schema import open_store


def tick(conn, config: Config) -> None:
    manager = units.manager()
    draining = (config.state / "drain").exists()
    with lent(config) as away:
        for lease in conn.execute(LIVE).fetchall():
            if (draining or lease["cpu"] in away) and lease["manager"] == manager:
                finish(conn, config, lease["id"], "ended", "drained" if draining else LENT)
            else:
                watch(conn, config, lease, manager)
        if draining:
            return
        busy = away | {lease["cpu"] for lease in conn.execute(LIVE).fetchall()}
        for cpu in config.cores:
            if cpu in busy:
                continue
            # Again for each core: what has just started changes the order.
            best = candidates(conn, config, time.time())
            if not best:
                return
            start(conn, config, best[0], cpu)


def loop(config: Config, interval: float = 10, hours: float | None = None) -> None:
    conn = open_store(config.state)
    stopping = []
    for number in (signal.SIGTERM, signal.SIGINT):
        signal.signal(number, lambda *_: stopping.append(True))
    record(conn, "daemon_started")
    until = time.time() + hours * 3600 if hours else None
    while not stopping and (until is None or time.time() < until):
        try:
            tick(conn, config)
        except subprocess.SubprocessError as error:
            # systemd may be busy. Nothing is assumed: the next round looks again.
            record(conn, "tick_failed", error=str(error))
        deadline = time.time() + interval
        while not stopping and time.time() < deadline:
            time.sleep(0.2)
    # Fuzzers go on, and the next daemon takes them over.
    record(conn, "daemon_stopped")


def run(config: Config, interval: float = 10, hours: float | None = None) -> None:
    with only_daemon(config.state) as alone:
        if not alone:
            raise SystemExit("another daemon uses this state directory")
        loop(config, interval, hours)
