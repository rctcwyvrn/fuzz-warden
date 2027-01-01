"""Which functions of the library an input reaches."""

import subprocess
import tempfile
from pathlib import Path

from warden.campaign.sandbox import sandbox

SOURCE = "/share/coverage/source/"


def harness_directories(store_path: Path) -> set[str]:
    """Those that have targets. Tests at the top are the library's own."""
    places = [line.split(" ", 1)[1] for line in (store_path / "targets").read_text().splitlines()]
    return {place.partition("/")[0] for place in places if "/" in place}


def functions_in(lcov: str, leave_out: set[str]) -> frozenset[str]:
    found, file = set(), ""
    for line in lcov.splitlines():
        if line.startswith("SF:"):
            file = line[3:].rpartition(SOURCE)[2]
        elif line.startswith("FNDA:") and file.partition("/")[0] not in leave_out:
            count, _, name = line[5:].partition(",")
            if int(count):
                found.add(f"{file} {name}")
    return frozenset(found)


def reached(store_path: Path, fuzzer: str, location: str, data: bytes) -> frozenset[str]:
    with tempfile.TemporaryDirectory() as work:
        (Path(work) / "input").write_bytes(data)
        done = subprocess.run(
            sandbox([store_path / "bin/fuzz", fuzzer, f"--target={location}", "--coverage", "out", "input"], Path(work)),
            check=False, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
        if done.returncode:
            raise RuntimeError(f"no coverage: {done.stdout.decode(errors='replace')[-500:]}")
        lcov = (Path(work) / "out").read_text()
    return functions_in(lcov, harness_directories(store_path) | {"dependencies"})
