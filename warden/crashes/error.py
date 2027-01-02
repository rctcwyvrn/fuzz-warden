"""What went wrong, without what differs from input to input."""

import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

from warden.campaign.sandbox import sandbox

LONGEST = 200


@lru_cache(maxsize=4096)
def error_of(store_path: Path, output: str) -> str:
    """[output] is what a replay printed. The fuzzer knows how to read it."""
    with tempfile.TemporaryDirectory() as work:
        done = subprocess.run(sandbox([store_path / "bin/fuzz", "--error"], Path(work)), check=False, cwd=work,
                              input=output.encode(errors="replace"), capture_output=True, timeout=60)
    if done.returncode:
        raise RuntimeError(f"{store_path}/bin/fuzz --error exited with {done.returncode}: {done.stderr.decode(errors='replace')[-500:]}")
    return done.stdout.decode(errors="replace").removesuffix("\n")[:LONGEST] or "an empty error"
