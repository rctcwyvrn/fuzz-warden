"""Builds one fuzzer, and says why if it fails."""

from dataclasses import dataclass
from pathlib import Path

from warden.build.nix import nix

LINES = 60


@dataclass(frozen=True)
class Built:
    path: Path | None
    log: str  # its end, if it failed


def attempt(repository: Path, commit: str, attribute: str, root: Path) -> Built:
    root.parent.mkdir(parents=True, exist_ok=True)
    done = nix("build", f"git+file://{repository}?rev={commit}#{attribute}", "--out-link", root,
               "--max-jobs", "1", "--cores", "4", "--log-lines", LINES)
    if done.returncode:
        return Built(None, "\n".join(done.stderr.splitlines()[-LINES - 20:]))
    return Built(root.resolve(), "")
