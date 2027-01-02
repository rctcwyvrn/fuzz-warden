"""One fuzzer for a minute or so, which must work to the end."""

import shutil
import time
from pathlib import Path

from warden.campaign import unit as units
from warden.campaign.check import Expected, problems
from warden.campaign.launch import Launch, launch
from warden.campaign.observe import observe
from warden.campaign.stats import read_stats
from warden.campaign.stop import stop
from warden.config import Config
from warden.target.discover import Target
from warden.target.manifest import manifest


def short(config: Config, package: str, target: Target, store_path: Path, home: Path, cpu: int,
          seconds: float) -> dict[str, str]:
    """Empties [home] first, and leaves out/plain there. Returns the last stats."""
    shutil.rmtree(home, ignore_errors=True)
    home.mkdir(parents=True)
    unit = f"{config.unit_prefix}-short-{time.time_ns()}.service"
    settings, stats = config.packages[package], home / "out/plain/fuzzer_stats"
    try:
        launch(Launch(
            unit=unit, store_path=store_path, fuzzer=target.fuzzer, location=target.location,
            variant="plain", args=settings.args, directory=home, cpu=cpu, memory_max=config.memory_max,
            max_seconds=int(seconds) + 120, environment=settings.environment))
        time.sleep(seconds)
        seen = observe(unit, stats, manifest(store_path).mutator)
        wrong = problems(seen, Expected(
            binary=f"{store_path}/bin/{target.fuzzer}", sequence=target.sequence, map_size=target.map_size,
            args=settings.args, cpu=cpu, min_stability=settings.min_stability or config.min_stability))
        if not seen.stats and not wrong:
            wrong = ["it has written no stats"]
        if wrong:
            raise RuntimeError(f"{target.key}: {'; '.join(wrong)}; see {home}/plain.log")
    finally:
        stop(unit, config.unit_prefix)
        units.forget_failure(unit)
    return read_stats(stats)
