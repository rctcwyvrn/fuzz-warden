"""Builds one fuzzer, and says why if it fails."""

import subprocess
from dataclasses import dataclass
from pathlib import Path

LINES = 60


@dataclass(frozen=True)
class Built:
    path: Path | None
    log: str  # its end, if it failed


def attempt(repository: Path, commit: str, attribute: str, root: Path) -> Built:
    root.parent.mkdir(parents=True, exist_ok=True)
    done = subprocess.run(
        ["nix", "build", f"git+file://{repository}?rev={commit}#{attribute}", "--out-link", root,
         "--max-jobs", "1", "--log-lines", str(LINES)],
        check=False, capture_output=True, text=True, errors="replace")
    if done.returncode:
        return Built(None, "\n".join(done.stderr.splitlines()[-LINES - 20:]))
    return Built(root.resolve(), "")
