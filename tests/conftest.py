"""Real packages and real systemd units, in a state directory and under names of their own."""

import contextlib
import dataclasses
import os
import subprocess
import time
import uuid
from pathlib import Path

import pytest

from warden.build.register import register
from warden.campaign import unit as units
from warden.config import Package, load
from warden.rotation.candidates import candidates
from warden.rotation.lease import LIVE, finish, start, watch
from warden.store.schema import open_store

ROOT = Path(__file__).parent.parent
SOURCE = os.environ.get("DUNE_FUZZ", str(Path.home() / "code/dune-fuzz-public"))


@pytest.fixture(scope="session")
def package():
    return Path(subprocess.run(
        ["nix", "build", f"git+file://{SOURCE}#jsonaf", "--no-link", "--print-out-paths"],
        check=True, capture_output=True, text=True).stdout.strip())


class Box:
    def __init__(self, config, conn):
        self.config, self.conn = config, conn

    def start(self, variant="plain", index=0, cpu=None, **more):
        found = [c for c in candidates(self.conn, self.config, time.time()) if c.variant == variant]
        cpu = self.config.cores[0] if cpu is None else cpu
        return start(self.conn, self.config, sorted(found, key=lambda c: c.target["key"])[index], cpu, **more)

    def lease(self, number):
        return self.conn.execute("select * from leases where id = ?", (number,)).fetchone()

    def watch_until(self, number, states, seconds=45):
        """Like the daemon, but only this lease."""
        until = time.time() + seconds
        while time.time() < until:
            for lease in self.conn.execute(LIVE).fetchall():
                if lease["id"] == number:
                    watch(self.conn, self.config, lease, units.manager())
            if self.lease(number)["state"] in states:
                return self.lease(number)
            time.sleep(1)
        raise AssertionError(f"still {dict(self.lease(number))}")


@pytest.fixture
def box(tmp_path, package, worker_id):
    worker = int(worker_id.removeprefix("gw")) if worker_id.startswith("gw") else 0
    cores = sorted(os.sched_getaffinity(0))
    config = dataclasses.replace(
        load(ROOT / "example.toml"), agent=None, state=tmp_path, unit_prefix=f"wardentest{uuid.uuid4().hex[:8]}",
        cores=(cores[worker % len(cores)],), grace_seconds=25, stall_seconds=15,
        packages={"jsonaf": Package()})
    conn = open_store(tmp_path)
    register(conn, "jsonaf", "0" * 40, package)
    yield Box(config, conn)
    for lease in conn.execute(LIVE).fetchall():
        with contextlib.suppress(ProcessLookupError):
            units.systemctl("kill", "--signal=SIGCONT", lease["unit"]) if units.show(lease["unit"]).active else None
        finish(conn, config, lease["id"], "ended", "drained")
