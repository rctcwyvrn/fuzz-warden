"""The targets of a built package."""

import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from warden.campaign.sandbox import sandbox
from warden.target.identity import keys, test_name
from warden.target.map_size import map_size


@dataclass(frozen=True)
class Target:
    key: str
    fuzzer: str
    location: str
    sequence: bool
    map_size: int


def takes_sequence(fuzzer: Path, location: str) -> bool:
    with tempfile.TemporaryDirectory() as work:
        code = subprocess.run(
            sandbox([fuzzer, f"--target={location}", "--takes-sequence"], Path(work)),
            check=False, cwd=work, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60,
        ).returncode
    if code not in (0, 1):
        raise RuntimeError(f"{fuzzer} --target={location} --takes-sequence exited with {code}")
    return code == 0


def discover(package: str, store_path: Path) -> list[Target]:
    listed = [line.split(" ", 1) for line in (store_path / "targets").read_text().splitlines()]
    names = []
    for _, location in listed:
        file, _, line = location.partition("#")[0].rpartition(":")
        source = store_path / "share/coverage/source" / file
        names.append(test_name(source.read_text(), int(line)) if source.is_file() else None)
    found = []
    for (fuzzer, location), key in zip(
        listed, keys(package, [(l, n) for (_, l), n in zip(listed, names)])
    ):
        path = store_path / "bin" / fuzzer
        found.append(Target(key, fuzzer, location, takes_sequence(path, location), map_size(path)))
    return found
