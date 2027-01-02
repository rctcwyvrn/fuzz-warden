"""`warden answer`: answers the messages of the chat that wait. The tui starts it."""

import os
import time

from warden.chat.answer import answer
from warden.chat.talk import reply, waiting
from warden.cli.summarize import own_cores
from warden.config import Config
from warden.store.lock import only_daemon
from warden.store.schema import open_store

LOCK = "chat.lock"
SECONDS = 1


def answers(config: Config) -> None:
    """Until nothing waits. Another process may be at it, and may have looked before the last message came."""
    if config.agent is None:
        raise SystemExit("the settings have no [agent]")
    os.sched_setaffinity(0, own_cores(config))
    conn = open_store(config.state)
    while asked := waiting(conn):
        with only_daemon(config.state, LOCK) as alone:
            if alone:
                conn.execute("update sessions set ended_at = ?, outcome = 'interrupted' where ended_at is null and role = 'chat'", (time.time(),))
                try:
                    answer(conn, config)
                except Exception as error:
                    reply(conn, "error", f"{type(error).__name__}: {error}", asked[-1]["id"])
                    raise
        if not alone:
            time.sleep(SECONDS)
