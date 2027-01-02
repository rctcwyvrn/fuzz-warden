"""Lends cores of the daemon to the gate, for as long as it measures."""

import dataclasses
import fcntl
import os
import sqlite3
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import IO

from warden.config import Config
from warden.rotation.lease import LIVE
from warden.service.holder import holder
from warden.store.events import record

LOCK = "borrow.lock"
PATIENCE = 180  # seconds; the daemon looks every ten, and a frozen fuzzer takes 30 to end


def _takes(lock: IO, how: int) -> bool:
    try:
        fcntl.flock(lock, how | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    return True


@contextmanager
def lent(config: Config) -> Iterator[frozenset[int]]:
    """For a round of the daemon: the cores to leave alone. None is claimed before the round is over."""
    if config.agent is None or not config.agent.borrow:
        yield frozenset()
        return
    with open(config.state / LOCK, "a") as lock:
        yield frozenset() if _takes(lock, fcntl.LOCK_SH) else frozenset(config.agent.borrow)


def away(config: Config) -> frozenset[int]:
    """The same for those who only look: it takes no lock."""
    if config.agent is None or not config.agent.borrow or holder(config.state / LOCK) is None:
        return frozenset()
    return frozenset(config.agent.borrow)


@contextmanager
def borrowed(conn: sqlite3.Connection, config: Config, say: Callable[[str], None] = lambda _: None,
             patience: float = PATIENCE) -> Iterator[Config]:
    """The settings with more cores: those of [agent].borrow that run no fuzzer any more."""
    if config.agent is None or not config.agent.borrow:
        yield config
        return
    until = time.monotonic() + patience
    with open(config.state / LOCK, "a") as lock:
        while not (claimed := _takes(lock, fcntl.LOCK_EX)) and time.monotonic() < until:
            time.sleep(0.2)
        wanted = set(config.agent.borrow)
        while (busy := wanted & {l["cpu"] for l in conn.execute(LIVE)} if claimed else wanted) and time.monotonic() < until:
            time.sleep(0.5)
        if busy:
            say(f"the daemon did not free cores {sorted(busy)} in {patience:.0f} s: is it running, with these settings?")
        cores = (*config.cores, *sorted(wanted - busy))
        record(conn, "cores_borrowed", cores=sorted(wanted - busy), busy=sorted(busy))
        # For what the gate starts itself, such as replays. Threads get it from the one that starts them.
        before = os.sched_getaffinity(0)
        os.sched_setaffinity(0, cores)
        try:
            yield dataclasses.replace(config, cores=cores)
        finally:
            os.sched_setaffinity(0, before)
            record(conn, "cores_returned", cores=sorted(wanted - busy))
