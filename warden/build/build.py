"""Builds a package from a commit."""

import sqlite3
import subprocess
from pathlib import Path

from warden.build.nix import nix
from warden.build.register import register
from warden.campaign.carry import carry
from warden.config import Config
from warden.target.discover import discover


def commit_of(source: Path, revision: str) -> str:
    return subprocess.run(
        ["git", "-C", source, "rev-parse", "--verify", f"{revision}^{{commit}}"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()


def build(conn: sqlite3.Connection, config: Config, package: str, revision: str) -> Path:
    """From the commit itself, so changes that are not committed never run by accident."""
    commit = commit_of(config.source, revision)
    roots = config.state / "roots"
    roots.mkdir(parents=True, exist_ok=True)
    root = roots / f"{package}-{commit[:12]}"
    done = nix("build", f"git+file://{config.source}?rev={commit}#{package}", "--out-link", root, "--max-jobs", "1", "--cores", "4")
    if done.returncode:
        raise SystemExit(f"{package} does not build:\n{done.stderr[-4000:]}")
    carry(conn, config, package, discover(package, root.resolve()), root.resolve())
    register(conn, package, commit, root.resolve())
    return root.resolve()
