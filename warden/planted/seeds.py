"""Inputs to start a hunt from: what the library without bugs made of a short campaign."""

import shutil
import time
from pathlib import Path

from warden.campaign import unit as units
from warden.campaign.launch import Launch, launch
from warden.campaign.stop import stop
from warden.config import Config
from warden.target.discover import Target


def seeds(config: Config, package: str, target: Target, clean: Path, cpu: int, seconds: float) -> Path:
    name = target.key.replace("/", "_").replace(" ", "_")
    home = config.state / "planted" / "seeds" / name
    shutil.rmtree(home, ignore_errors=True)
    home.mkdir(parents=True)
    unit = f"{config.unit_prefix}-planted-{time.time_ns()}.service"
    settings = config.packages[package]
    try:
        launch(Launch(
            unit=unit, store_path=clean, fuzzer=target.fuzzer, location=target.location,
            variant="plain", args=settings.args, directory=home, cpu=cpu, memory_max=config.memory_max,
            max_seconds=int(seconds) + 120, environment=settings.environment))
        time.sleep(seconds)
        if not units.show(unit).active:
            raise RuntimeError(f"the fuzzer without bugs ended; see {home}/plain.log")
    finally:
        stop(unit, config.unit_prefix)
        units.forget_failure(unit)
    # Only the inputs: the queue has a directory of AFL++'s own state too.
    inputs = home / "inputs"
    inputs.mkdir()
    for path in (home / "out/plain/queue").glob("id:*"):
        shutil.copy(path, inputs)
    if not any(inputs.iterdir()):
        raise RuntimeError(f"the fuzzer without bugs found no inputs; see {home}/plain.log")
    return inputs
