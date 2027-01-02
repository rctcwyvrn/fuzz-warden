"""What fuzzers saved and nobody has examined yet."""

import hashlib
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from warden.config import Config
from warden.rotation.candidates import abilities
from warden.rotation.lease import directory


@dataclass(frozen=True)
class Saved:
    target: sqlite3.Row
    path: Path
    data: bytes
    digest: str
    found_at: float
    hang: bool


def saved(conn: sqlite3.Connection, config: Config) -> list[Saved]:
    """Crashes before hangs, and small ones first."""
    known = {(r["target_id"], r["digest"]) for r in conn.execute("select target_id, digest from crashes")}
    found = []
    for target in conn.execute("select t.*, b.store_path from targets t join builds b on b.id = t.build_id"):
        if abilities(target) is None:
            continue  # Nobody can say what its errors mean.
        home = directory(config, target["store_path"], target["key"])
        for kind in ("crashes", "hangs"):
            for path in sorted(home.glob(f"out/*/{kind}*/id:*")):
                try:
                    data, at = path.read_bytes(), path.stat().st_mtime
                except FileNotFoundError:
                    continue  # afl-fuzz renames the directory when it resumes.
                digest = hashlib.sha256(data).hexdigest()
                if data and (target["id"], digest) not in known:
                    known.add((target["id"], digest))
                    found.append(Saved(target, path, data, digest, at, kind == "hangs"))
    return sorted(found, key=lambda s: (s.hang, len(s.data), s.digest))
