"""Hunts many planted bugs, several at once."""

import subprocess
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from warden.campaign.cores import Cores
from warden.config import Config
from warden.planted.bug import Bug
from warden.planted.hunt import Outcome, hunt, one_target
from warden.planted.seeds import seeds

SEED_SECONDS = 60
PASSING = (OSError, subprocess.SubprocessError)  # the machine's fault, and perhaps over soon
FAILURES = (*PASSING, RuntimeError, ValueError)
PAUSE = 10


def twice[T](work: Callable[[], T]) -> T:
    """Once more if something around it fails."""
    try:
        return work()
    except PASSING:
        time.sleep(PAUSE)
        return work()


def hunt_all(config: Config, found: list[Bug], built: dict[str, Path | None], seconds: float,
             on_end: Callable[[Bug, Outcome], None] = lambda *_: None) -> dict[str, Outcome]:
    """By PACKAGE/BUG. [built] is what build_all returns. Calls on_end as soon as one is over."""
    cores = Cores(config.cores)

    def prepare(package: str, key: str) -> Path:
        with cores.one() as cpu:
            clean = built[package]
            return twice(lambda: seeds(config, package, one_target(package, clean, key), clean, cpu, SEED_SECONDS))

    def run(bug: Bug) -> Outcome:
        with_bug, clean = built[f"{bug.package}/{bug.name}"], built[bug.package]
        if with_bug is None or clean is None:
            return Outcome(False, 0, "does not build")
        try:
            start = inputs[bug.key].result()
            with cores.one() as cpu:
                return twice(lambda: hunt(config, bug, with_bug, clean, start, cpu, seconds))
        except FAILURES as error:  # The others still get their turn.
            return Outcome(False, 0, str(error), cut_short=isinstance(error, PASSING))

    outcomes = {}
    with ThreadPoolExecutor(cores.count) as pool:
        # All of them first: a bug that waits for its inputs holds no core.
        inputs = {key: pool.submit(prepare, package, key) for package, key in
                  sorted({(b.package, b.key) for b in found if built[b.package]})}
        running = {pool.submit(run, bug): bug for bug in found}
        for done in as_completed(running):
            bug = running[done]
            outcomes[f"{bug.package}/{bug.name}"] = done.result()
            on_end(bug, done.result())
    return outcomes
