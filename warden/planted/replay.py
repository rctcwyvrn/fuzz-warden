"""Runs one input again."""

import resource
import subprocess
import tempfile
from pathlib import Path

MEMORY = 8 << 30
SECONDS = 30


def limit() -> None:
    # Of address space. Some inputs allocate many gigabytes.
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))


def replay(store_path: Path, fuzzer: str, location: str, crash: Path) -> tuple[bool, str]:
    """Whether it passes, and what it prints. Taking too long is not passing."""
    with tempfile.TemporaryDirectory() as work:
        try:
            done = subprocess.run(
                [store_path / "bin/fuzz", fuzzer, f"--target={location}", crash.resolve()],
                check=False, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                timeout=SECONDS, preexec_fn=limit)
        except subprocess.TimeoutExpired:
            return False, f"no end after {SECONDS} s"
    return done.returncode == 0, done.stdout.decode(errors="replace")
