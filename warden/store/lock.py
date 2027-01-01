"""Keeps two daemons from using one state directory."""

import contextlib
import fcntl
from pathlib import Path


@contextlib.contextmanager
def only_daemon(state: Path):
    """Yields whether nobody else holds the lock. The kernel drops it if we die."""
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    with open(state / "lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
        else:
            yield True
