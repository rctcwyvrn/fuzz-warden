"""`warden summarize`: writes the status of the campaign, beside the daemon and the agents."""

import os
import time

from warden.config import Config
from warden.store.lock import only_daemon
from warden.store.schema import open_store
from warden.summarize.due import due
from warden.summarize.summarize import summarize

LOCK = "summary.lock"
SECONDS = 30


def own_cores(config: Config) -> set[int]:
    """Not where the gate measures speeds."""
    fuzzing = set(config.cores)
    return fuzzing - set(config.agent.borrow) or fuzzing


def summaries(config: Config, once: bool) -> None:
    """With [once] one summary, due or not."""
    if config.agent is None or config.agent.summary is None:
        raise SystemExit("the settings have no [agent.summary]")
    with only_daemon(config.state, LOCK) as alone:
        if not alone:
            raise SystemExit("summaries of this state directory are being written already")
        os.sched_setaffinity(0, own_cores(config))
        conn = open_store(config.state)
        conn.execute("update sessions set ended_at = ?, outcome = 'interrupted' where ended_at is null and role = 'summarizer'", (time.time(),))
        while True:
            if reason := "asked for" if once else due(conn, config.agent, time.time()):
                outcome = summarize(conn, config)
                said = outcome.answer["headline"] if outcome.kind == "answered" else f"no summary: {outcome.detail}"
                print(f"{reason}: {said} (${outcome.cost_usd:.3f})", flush=True)
            if once:
                return
            time.sleep(SECONDS)
