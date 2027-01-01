"""What a harness is worth, from a short campaign."""

import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from warden.campaign.sandbox import sandbox
from warden.campaign.short import short
from warden.config import Config
from warden.crashes.error import error_of
from warden.crashes.reached import SOURCE, harness_directories
from warden.planted.replay import replay
from warden.target.discover import Target

# Generators and harnesses use these themselves, so what is reached there says nothing.
GENERAL = {"base", "base_for_tests", "command", "core", "filename_base", "heap_block", "md5_lib", "validate"}


@dataclass(frozen=True)
class Measurement:
    speed: float  # runs per second
    branches: frozenset[str]  # of the library and its special dependencies
    errors: dict[str, Path]  # what fails, with an example


def branches_in(lcov: str, leave_out: set[str]) -> frozenset[str]:
    found, file, counts = set(), "", False
    for line in lcov.splitlines():
        if line.startswith("SF:"):
            file = line[3:].rpartition(SOURCE)[2]
            first, _, rest = file.partition("/")
            counts = rest.partition("/")[0] not in GENERAL if first == "dependencies" else first not in leave_out
        elif line.startswith("BRDA:") and counts:
            place, _, hits = line[5:].rpartition(",")
            if hits not in ("0", "-"):
                found.add(f"{file}:{place}")
    return frozenset(found)


def coverage(store_path: Path, target: Target, campaign: Path) -> str:
    """In lcov's format, of everything in the campaign's queues."""
    with tempfile.TemporaryDirectory() as work:
        done = subprocess.run(
            sandbox([store_path / "bin/fuzz", target.fuzzer, f"--target={target.location}", "--coverage", "out",
                     campaign.resolve()], Path(work), (campaign,)),
            check=False, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
        if done.returncode:
            raise RuntimeError(f"{target.key}: no coverage: {done.stdout.decode(errors='replace')[-500:]}")
        return (Path(work) / "out").read_text()


def measure(config: Config, package: str, target: Target, store_path: Path, home: Path, cpu: int,
            seconds: float) -> Measurement:
    stats = short(config, package, target, store_path, home, cpu, seconds)
    errors = {}
    for crash in sorted((home / "out/plain/crashes").glob("id:*"))[:50]:
        passes, output = replay(store_path, target.fuzzer, target.location, crash)
        errors.setdefault("a crash that does not replay" if passes else error_of(output), crash)
    return Measurement(float(stats["execs_done"]) / max(1.0, float(stats["run_time"])),
                       branches_in(coverage(store_path, target, home / "out"), harness_directories(store_path)), errors)
