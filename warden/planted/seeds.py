"""Inputs to start a hunt from: what the library without bugs made of a short campaign."""

import shutil
from pathlib import Path

from warden.campaign.short import short
from warden.config import Config
from warden.target.discover import Target


def seeds(config: Config, package: str, target: Target, clean: Path, cpu: int, seconds: float) -> Path:
    home = config.state / "planted" / "seeds" / target.key.replace("/", "_").replace(" ", "_")
    short(config, package, target, clean, home, cpu, seconds)
    # Only the inputs: the queue has a directory of AFL++'s own state too.
    inputs = home / "inputs"
    inputs.mkdir()
    for path in (home / "out/plain/queue").glob("id:*"):
        shutil.copy(path, inputs)
    if not any(inputs.iterdir()):
        raise RuntimeError(f"the fuzzer without bugs found no inputs; see {home}/plain.log")
    return inputs
