"""Fuzzes a library with a planted bug until the check that it is for notices it."""

import shutil
import time
from dataclasses import dataclass
from pathlib import Path

from warden.campaign import unit as units
from warden.campaign.launch import Launch, launch
from warden.campaign.stop import stop
from warden.config import Config
from warden.planted.bug import Bug
from warden.planted.replay import replay
from warden.target.discover import Target, discover


@dataclass(frozen=True)
class Outcome:
    noticed: bool
    seconds: float
    detail: str
    cut_short: bool = False  # by an error around it, so that it does not show that the bug is missed


def one_target(package: str, store_path: Path, key: str) -> Target:
    for target in discover(package, store_path):
        if target.key == key:
            return target
    raise ValueError(f"no target {key}")


def judge(bug: Bug, planted: tuple[Path, Target], clean: tuple[Path, Target], crash: Path) -> str | None:
    """None if this is the bug: the right check fails, and only with the bug."""
    path, target = planted
    passes, output = replay(path, target.fuzzer, target.location, crash)
    if passes:
        return "a crash does not replay"
    if not bug.message.search(output):
        return "another failure: " + " ".join(output.split())[:300]
    path, target = clean
    passes, _ = replay(path, target.fuzzer, target.location, crash)
    return None if passes else "it also fails without the bug"


def hunt(config: Config, bug: Bug, planted: Path, clean: Path, inputs: Path, cpu: int,
         seconds: float) -> Outcome:
    with_bug = planted, one_target(bug.package, planted, bug.key)
    without = clean, one_target(bug.package, clean, bug.key)
    home = config.state / "planted" / bug.package / bug.name
    shutil.rmtree(home, ignore_errors=True)
    home.mkdir(parents=True)
    unit = f"{config.unit_prefix}-planted-{time.time_ns()}.service"
    settings = config.packages[bug.package]
    began, seen, others = time.time(), set(), []
    try:
        launch(Launch(
            unit=unit, store_path=planted, fuzzer=with_bug[1].fuzzer, location=with_bug[1].location,
            variant="plain", args=settings.args, inputs=inputs, directory=home, cpu=cpu, memory_max=config.memory_max,
            max_seconds=int(seconds) + 120,
            # An input may meet the bug at once. That counts.
            environment=settings.environment | {
                "AFL_CRASHING_SEEDS_AS_NEW_CRASH": "1",
                # It may also make one hang, and afl-fuzz would not start.
                "AFL_IGNORE_SEED_PROBLEMS": "1"}))
        while True:
            # Before looking for crashes, so that the last ones are seen too.
            over = time.time() - began > seconds
            running = units.show(unit).active
            for crash in sorted((home / "out/plain/crashes").glob("id:*")):
                if crash.name not in seen:
                    seen.add(crash.name)
                    if (problem := judge(bug, with_bug, without, crash)) is None:
                        return Outcome(True, time.time() - began, str(crash))
                    others.append(problem)
            if not running:
                return Outcome(False, time.time() - began, f"the fuzzer ended; see {home}/plain.log")
            if over:
                return Outcome(False, time.time() - began, others[0] if others else "no crash")
            time.sleep(1)
    finally:
        stop(unit, config.unit_prefix)
        units.forget_failure(unit)
