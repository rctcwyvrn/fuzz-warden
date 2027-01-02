"""What each core does, as systemd and the samples say."""

import sqlite3
import subprocess
from dataclasses import dataclass
from itertools import pairwise

from warden.campaign.observe import observe
from warden.config import Config
from warden.rotation.borrow import away
from warden.rotation.lease import LIVE, directory

SETTLE = 30  # seconds in which a new lease may have no unit yet
SAMPLE_SECONDS = 10  # between the daemon's rounds


@dataclass(frozen=True)
class Core:
    cpu: int
    lease: sqlite3.Row | None = None
    state: str = "idle"  # or lent, or the lease's, or DEAD if its unit has gone, or unknown if systemd does not say
    stats: dict[str, str] | None = None
    rates: tuple[float, ...] = ()  # executions per second, between samples of this lease
    edges: tuple[int, ...] = ()

    @property
    def rate(self) -> float | None:
        """Now. What has died runs nothing, whatever its last samples say."""
        return self.rates[-1] if self.rates and self.state != "DEAD" else None


def samples(conn: sqlite3.Connection, config: Config) -> dict[int, list[sqlite3.Row]]:
    """Of the latest leases. From the end of the table, as it is long and has no index."""
    count = int(config.lease_minutes * 60 / SAMPLE_SECONDS * (len(config.cores) + 1))
    result: dict[int, list[sqlite3.Row]] = {}
    for s in reversed(conn.execute("select * from samples order by rowid desc limit ?", (count,)).fetchall()):
        result.setdefault(s["lease_id"], []).append(s)
    return result


def rates(past: list[sqlite3.Row]) -> tuple[float, ...]:
    return tuple((b["execs"] - a["execs"]) / (b["at"] - a["at"]) for a, b in pairwise(past) if b["at"] > a["at"])


def cores(conn: sqlite3.Connection, config: Config, now: float) -> list[Core]:
    """Of the settings, and any others that still have a lease."""
    gone = away(config)
    past, answers = samples(conn, config), True
    result = {cpu: Core(cpu, state="lent" if cpu in gone else "idle") for cpu in config.cores}
    for lease in conn.execute(LIVE).fetchall():
        state, stats = "unknown", None
        if answers:
            stats_path = directory(config, lease["store_path"], lease["key"]) / "out" / lease["variant"] / "fuzzer_stats"
            try:
                seen = observe(lease["unit"], stats_path)
            except (subprocess.SubprocessError, OSError):
                answers = False  # It was patient already. Do not wait as long for every other lease.
            else:
                state, stats = lease["state"], seen.stats
                if not seen.unit.active and state != "ending" and now - lease["started_at"] > SETTLE:
                    # The daemon may have ended it since we read the store.
                    current = conn.execute("select state from leases where id = ?", (lease["id"],)).fetchone()["state"]
                    if current in ("ended", "failed"):
                        continue
                    state = "DEAD" if current != "ending" else current
        mine = past.get(lease["id"], [])
        result[lease["cpu"]] = Core(lease["cpu"], lease, state, stats, rates(mine), tuple(s["edges"] for s in mine))
    return [result[cpu] for cpu in sorted(result)]
