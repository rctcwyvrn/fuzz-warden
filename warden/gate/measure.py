"""What a harness is worth, from a short campaign."""

import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from warden.campaign.sandbox import sandbox
from warden.campaign.short import short
from warden.config import Config
from warden.crashes.error import error_of
from warden.crashes.reached import SOURCE
from warden.planted.replay import replay
from warden.target.discover import Target
from warden.target.manifest import manifest


@dataclass(frozen=True)
class Measurement:
    speed: float  # runs per second
    branches: frozenset[str]  # of the library and its special dependencies
    errors: dict[str, Path]  # what fails, with an example


@dataclass(frozen=True)
class Ignored:
    """What says nothing about a harness if it is reached."""
    harness: frozenset[str]  # directories of the package's source
    general: frozenset[str]  # dependencies that generators and harnesses use themselves
    files: frozenset[str] = frozenset()  # of the harness, between those of the library


def ignored(*store_paths: Path, files: frozenset[str] = frozenset()) -> Ignored:
    """For several builds, what any of them names: a change must not decide that its own code counts. [files] as `own` finds them."""
    found = [manifest(path) for path in store_paths]
    return Ignored(frozenset().union(*(m.harness for m in found)), frozenset().union(*(m.general for m in found)), files)


def branches_in(lcov: str, leave_out: Ignored) -> frozenset[str]:
    found, file, counts = set(), "", False
    for line in lcov.splitlines():
        if line.startswith("SF:"):
            file = line[3:].rpartition(SOURCE)[2]
            first, _, rest = file.partition("/")
            counts = rest.partition("/")[0] not in leave_out.general if first == "dependencies" else (
                first not in leave_out.harness and file not in leave_out.files)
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
            seconds: float, leave_out: Ignored | None = None) -> Measurement:
    stats = short(config, package, target, store_path, home, cpu, seconds)
    errors = {}
    for crash in sorted((home / "out/plain/crashes").glob("id:*"))[:50]:
        passes, output = replay(store_path, target.fuzzer, target.location, crash)
        errors.setdefault("a crash that does not replay" if passes else error_of(store_path, output), crash)
    return Measurement(float(stats["execs_done"]) / max(1.0, float(stats["run_time"])),
                       branches_in(coverage(store_path, target, home / "out"), leave_out or ignored(store_path)), errors)
