"""Starts, watches and ends leases: a fuzzer on a core, for a while."""

import hashlib
import shutil
import sqlite3
import subprocess
import time
from pathlib import Path

from warden.campaign import unit as units
from warden.campaign.check import Expected, problems
from warden.campaign.launch import Launch, launch
from warden.campaign.observe import observe
from warden.campaign.stats import percent
from warden.campaign.stop import stop
from warden.config import Config
from warden.rotation.candidates import Candidate
from warden.store.events import record
from warden.target.manifest import NoManifest, manifest

INPUTS = "inputs"  # in a campaign's directory: what it starts from, if an earlier build left something
# An input may fail with the new harness. That is a crash like any other, and no reason not to start.
WITH_INPUTS = {"AFL_CRASHING_SEEDS_AS_NEW_CRASH": "1", "AFL_IGNORE_SEED_PROBLEMS": "1"}
LENT = "lent to the gate"  # why a lease ended early

LIVE = """
select l.*, t.key, t.fuzzer, t.location, t.sequence, t.map_size, b.store_path, b.commit_id, b.package
from leases l join targets t on t.id = l.target_id join builds b on b.id = t.build_id
where l.state in ('starting','running','ending') order by l.id
"""


def directory(config: Config, store_path: str, key: str) -> Path:
    """Of a campaign. Another binary never gets the same one, so it cannot resume this."""
    digest = hashlib.sha256(f"{store_path}\0{key}".encode()).hexdigest()[:16]
    return config.state / "campaigns" / digest


def start(conn: sqlite3.Connection, config: Config, c: Candidate, cpu: int,
          environment: dict[str, str] | None = None) -> int:
    t, now = c.target, time.time()
    # Recorded before it is started, so that no fuzzer runs that the store does not know.
    lease = conn.execute(
        "insert into leases (target_id, variant, cpu, unit, manager, started_at, state)"
        " values (?, ?, ?, ?, ?, ?, 'starting')",
        (t["id"], c.variant, cpu, f"{config.unit_prefix}-{time.time_ns()}.service",
         units.manager(), now)).lastrowid
    name = f"{config.unit_prefix}-{lease}-{int(now)}.service"
    conn.execute("update leases set unit = ? where id = ?", (name, lease))
    home = directory(config, t["store_path"], t["key"])
    home.mkdir(parents=True, exist_ok=True)
    (home / "about").write_text(f"{t['key']}\n{t['location']}\n{t['store_path']}\n{t['commit_id']}\n")
    inputs = home / INPUTS if (home / INPUTS).is_dir() and not (home / "out" / c.variant).exists() else None
    record(conn, "lease_started", lease=lease, key=t["key"], variant=c.variant, cpu=cpu, unit=name)
    try:
        launch(Launch(
            unit=name, store_path=Path(t["store_path"]), fuzzer=t["fuzzer"],
            location=t["location"], variant=c.variant,
            args=config.packages[t["package"]].args + config.variants[c.variant].args,
            directory=home, cpu=cpu, memory_max=config.memory_max,
            max_seconds=int(config.lease_minutes * 60 + 600), inputs=inputs,
            environment=config.packages[t["package"]].environment | (WITH_INPUTS if inputs else {}) | (environment or {})))
    except (subprocess.SubprocessError, OSError) as error:
        finish(conn, config, lease, "failed", f"systemd did not start it: {error}")
    return lease


def finish(conn: sqlite3.Connection, config: Config, lease: int, state: str, reason: str) -> None:
    row = conn.execute("select * from leases where id = ?", (lease,)).fetchone()
    conn.execute("update leases set state = 'ending', reason = ? where id = ?", (reason, lease))
    stop(row["unit"], config.unit_prefix)
    if units.show(row["unit"]).active:
        record(conn, "stop_failed", lease=lease, unit=row["unit"])
        return  # Still has its core. The next round tries again.
    units.forget_failure(row["unit"])
    conn.execute("update leases set state = ?, ended_at = ? where id = ?", (state, time.time(), lease))
    record(conn, f"lease_{state}", lease=lease, reason=reason)


def watch(conn: sqlite3.Connection, config: Config, lease: sqlite3.Row, manager: str) -> None:
    now, number = time.time(), lease["id"]
    if lease["manager"] != manager:
        conn.execute("update leases set state = 'ended', ended_at = ?, reason = ? where id = ?",
                     (now, "systemd was restarted", number))
        record(conn, "lease_ended", lease=number, reason="systemd was restarted")
        return
    if lease["state"] == "ending":
        ended = (lease["reason"] or "").startswith("lease over") or lease["reason"] in ("drained", LENT)
        return finish(conn, config, number, "ended" if ended else "failed", lease["reason"])

    try:
        mutator = manifest(Path(lease["store_path"])).mutator
    except NoManifest as error:
        return finish(conn, config, number, "ended", str(error))
    home = directory(config, lease["store_path"], lease["key"])
    args = config.packages[lease["package"]].args + config.variants[lease["variant"]].args
    seen = observe(lease["unit"], home / "out" / lease["variant"] / "fuzzer_stats", mutator)
    wrong = problems(seen, Expected(
        binary=f"{lease['store_path']}/bin/{lease['fuzzer']}", sequence=bool(lease["sequence"]),
        map_size=lease["map_size"], args=args, cpu=lease["cpu"],
        min_stability=config.packages[lease["package"]].min_stability or config.min_stability))
    if wrong:
        return finish(conn, config, number, "failed", "; ".join(wrong))

    if seen.stats:
        execs, edges = int(seen.stats["execs_done"]), int(seen.stats["edges_found"])
        if lease["first_execs"] is None:
            conn.execute("update leases set first_execs = ?, first_edges = ?, execs = ?, edges = ?,"
                         " progress_at = ? where id = ?", (execs, edges, execs, edges, now, number))
        elif execs > lease["execs"]:
            conn.execute("update leases set execs = ?, edges = ?, progress_at = ?, cpu_seconds = ?"
                         " where id = ?", (execs, edges, now, seen.unit.cpu_seconds, number))
            conn.execute("insert into samples values (?, ?, ?, ?, ?, ?, ?, ?)", (
                number, now, execs, edges, int(seen.stats["corpus_count"]),
                int(seen.stats["saved_crashes"]), int(seen.stats["saved_hangs"]),
                percent(seen.stats["stability"])))
            if lease["state"] == "starting":
                conn.execute("update leases set state = 'running' where id = ?", (number,))
                record(conn, "lease_verified", lease=number, after=round(now - lease["started_at"]))
    current = conn.execute("select * from leases where id = ?", (number,)).fetchone()
    if current["state"] == "starting" and now - lease["started_at"] > config.grace_seconds:
        why = "it runs nothing" if seen.stats else "it has written no stats"
        finish(conn, config, number, "failed", f"{why} after {config.grace_seconds:.0f} s")
    elif current["state"] == "running" and now - current["progress_at"] > config.stall_seconds:
        finish(conn, config, number, "failed", f"stalled for {config.stall_seconds:.0f} s")
    elif now - lease["started_at"] > config.lease_minutes * 60:
        finish(conn, config, number, "ended", "lease over")
        if not in_use(conn, lease["target_id"]):
            shutil.rmtree(home / "tmp", ignore_errors=True)


def in_use(conn: sqlite3.Connection, target_id: int) -> bool:
    """Whether any variant still uses the campaign's directory."""
    return conn.execute("select 1 from leases where target_id = ? and state in"
                        " ('starting','running','ending')", (target_id,)).fetchone() is not None
