"""Whether the old harness notices a bug in any way, and not only with the check that the bug names."""

import dataclasses
import re
from collections.abc import Callable
from pathlib import Path

from warden.config import Config
from warden.planted.bug import Bug
from warden.planted.hunt import Outcome
from warden.planted.hunt_all import hunt_all
from warden.target.discover import discover

ANYTHING = re.compile("")


def anywhere(config: Config, found: list[Bug], built: dict[str, Path | None], seconds: float,
             on_end: Callable[[Bug, Outcome], None] = lambda *_: None) -> dict[str, Outcome]:
    """By PACKAGE/BUG. [built] is what build_all returns, for the old harness."""
    names = {package: [t.key.removeprefix(f"{package}/") for t in discover(package, built[package])]
            for package in {bug.package for bug in found} if built[package]}
    outcomes = {f"{b.package}/{b.name}": Outcome(False, 0, "the old harness has no target") for b in found}
    for number in range(max(map(len, names.values()), default=0)):
        left = [dataclasses.replace(b, target=names[b.package][number], message=ANYTHING) for b in found
                if not outcomes[f"{b.package}/{b.name}"].noticed and number < len(names.get(b.package, ()))]
        for name, outcome in hunt_all(config, left, built, seconds, on_end).items():
            # A target that could not be tried might have noticed it, whatever the next ones do.
            if outcome.noticed or not outcomes[name].cut_short:
                outcomes[name] = outcome
    return outcomes
