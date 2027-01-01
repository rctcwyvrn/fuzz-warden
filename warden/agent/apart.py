"""Lets the agent work while the daemon fuzzes: with cores and a lock of its own."""

import dataclasses
import os
from collections.abc import Iterator
from contextlib import contextmanager

from warden.config import Config
from warden.store.lock import only_daemon

LOCK = "agent.lock"


def with_its_cores(config: Config) -> Config:
    return dataclasses.replace(config, cores=config.agent.cores) if config.agent else config


@contextmanager
def apart(config: Config) -> Iterator[Config]:
    """The settings to work with. Without an [agent] there are no such cores, and no daemon may run."""
    with only_daemon(config.state, LOCK if config.agent else "lock") as alone:
        if not alone:
            raise SystemExit("the agent, a gate or `planted` is at work in this state directory"
                             if config.agent else "a daemon uses this state directory")
        before, mine = os.sched_getaffinity(0), with_its_cores(config)
        if config.agent:
            # For what it starts itself, such as replays. Fuzzers are units, and are told their core.
            os.sched_setaffinity(0, mine.cores)
        try:
            yield mine
        finally:
            os.sched_setaffinity(0, before)
