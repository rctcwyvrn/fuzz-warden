"""Takes what a campaign found along to the next build of its harness."""

import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
from pathlib import Path

from warden.campaign.sandbox import sandbox
from warden.config import Config
from warden.rotation.candidates import LATEST
from warden.rotation.lease import INPUTS, directory
from warden.store.events import record
from warden.target.discover import Target

MOST = 5000
SECONDS = 120


def showmap(store_path: Path) -> Path:
    """The one that belongs to the fuzzer, from the path that its wrapper sets."""
    found = re.search(rb"/nix/store/[\w.+-]*aflplusplus[\w.+-]*/bin", (store_path / "bin/fuzz").read_bytes())
    if not found:
        raise RuntimeError(f"{store_path}/bin/fuzz does not say where AFL++ is")
    return Path(os.fsdecode(found[0])) / "afl-showmap"


def saved(campaign: Path) -> list[Path]:
    """The plain fuzzer's first: it takes over what the others find, as far as it is new code."""
    queues = sorted(campaign.glob("out/*/queue"), key=lambda p: (p.parent.name != "plain", p))
    return [path for queue in queues for path in sorted(queue.glob("id:*"))][:MOST]


def smallest(maps: dict[Path, frozenset[str]]) -> list[Path]:
    """Files that reach together what all of them reach, small ones first."""
    reached, kept = set(), []
    for path in sorted(maps, key=lambda p: (p.stat().st_size, p.name)):
        if not maps[path] <= reached:
            reached |= maps[path]
            kept.append(path)
    return kept


def choose(config: Config, package: str, target: Target, store_path: Path, files: list[Path], into: Path) -> int:
    """Runs the files with the new fuzzer, and copies those that are worth it. Returns how many."""
    with tempfile.TemporaryDirectory(dir=into.parent) as work:
        copies, maps = Path(work) / "in", Path(work) / "maps"
        copies.mkdir()
        for number, path in enumerate(files):
            try:
                shutil.copyfile(path, copies / f"{number:06}")
            except FileNotFoundError:
                continue  # afl-fuzz may be at work there.
        command = [showmap(store_path), "-q", "-i", copies, "-o", maps, "-m", "none", "-t", "2000", "--",
                   store_path / "bin" / target.fuzzer, f"--target={target.location}"]
        try:
            subprocess.run(sandbox(command, Path(work)), check=False, cwd=work, capture_output=True, timeout=SECONDS,
                           env=os.environ | config.packages[package].environment)
        except subprocess.TimeoutExpired:
            pass  # What it got to will do.
        seen = {copies / m.name: frozenset(m.read_text().split()) for m in maps.glob("*")} if maps.is_dir() else {}
        if kept := smallest(seen):
            chosen = Path(work) / "chosen"
            chosen.mkdir()
            for path in kept:
                path.rename(chosen / path.name)
            shutil.rmtree(into, ignore_errors=True)
            chosen.rename(into)
        return len(kept)


def carry(conn: sqlite3.Connection, config: Config, package: str, targets: list[Target], store_path: Path) -> None:
    """To be called before the new build is registered, or the daemon starts without it. Never raises for one target."""
    old = {t["key"]: t for t in conn.execute(LATEST).fetchall() if t["package"] == package}
    for target in targets:
        before, home = old.get(target.key), directory(config, str(store_path), target.key)
        if before is None or before["store_path"] == str(store_path) or (home / "out").exists():
            continue
        if not (files := saved(directory(config, before["store_path"], target.key))):
            continue
        home.mkdir(parents=True, exist_ok=True)
        try:
            kept = choose(config, package, target, store_path, files, home / INPUTS)
            record(conn, "inputs_carried", key=target.key, had=len(files), kept=kept)
        except (OSError, RuntimeError, subprocess.SubprocessError) as error:
            record(conn, "inputs_lost", key=target.key, error=str(error)[:500])
