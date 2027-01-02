"""Runs one input again."""

import os
import resource
import signal
import subprocess
import tempfile
from pathlib import Path

from warden.campaign.sandbox import sandbox
from warden.target.manifest import manifest

MEMORY = 8 << 30
SECONDS = 30


def limit() -> None:
    # Of address space. Some inputs allocate many gigabytes. AddressSanitizer reserves terabytes before it starts.
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))


def replay(store_path: Path, fuzzer: str, location: str, crash: Path,
           environment: dict[str, str] | None = None) -> tuple[bool, str]:
    """Whether it passes, and what it prints. Taking too long is not passing."""
    ours = None if manifest(store_path).limits_memory else limit
    with tempfile.TemporaryDirectory() as work:
        try:
            done = subprocess.run(
                sandbox([store_path / "bin/fuzz", fuzzer, f"--target={location}", crash.resolve()], Path(work), (crash,)),
                check=False, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                timeout=SECONDS, preexec_fn=ours, env=os.environ | (environment or {}))
        except subprocess.TimeoutExpired:
            return False, f"no end after {SECONDS} s"
    output = done.stdout.decode(errors="replace")
    # The wrapper is a shell, which says 128 + N.
    number = -done.returncode if done.returncode < 0 else done.returncode - 128
    if number in set(signal.Signals):
        output += f"\nkilled by {signal.Signals(number).name}"
    return done.returncode == 0, output
