"""The loop itself: restarts, draining, and leases that end."""

import dataclasses
import time

import pytest

from warden.campaign import unit as units
from warden.cli.drain import drain, resume
from warden.cli.status import status
from warden.config import Package
from warden.daemon import tick
from warden.rotation.candidates import candidates
from warden.rotation.lease import LIVE
from warden.store.lock import only_daemon
from warden.store.schema import open_store


def live(box):
    return box.conn.execute(LIVE).fetchall()


def test_adopts_ends_and_drains(box):
    tick(box.conn, box.config)
    [lease] = live(box)
    box.watch_until(lease["id"], {"running"})
    # Another daemon, which knows only what the store says.
    again = open_store(box.config.state)
    tick(again, box.config)
    assert [l["unit"] for l in live(box)] == [lease["unit"]]
    assert units.show(lease["unit"]).active
    assert "running" in status(box.config)
    # Time is up: it ends, and its core goes to something else.
    tick(again, dataclasses.replace(box.config, lease_minutes=0))
    assert box.lease(lease["id"])["state"] == "ended"
    assert not units.show(lease["unit"]).active
    [following] = live(box)
    assert (following["target_id"], following["variant"]) != (lease["target_id"], lease["variant"])
    drain(box.config)
    assert not live(box) and not units.show(following["unit"]).active
    tick(again, box.config)
    assert not live(box)
    resume(box.config)
    tick(again, box.config)
    assert len(live(box)) == 1


def test_systemd_restart_is_no_failure(box):
    number = box.start()
    unit = box.lease(number)["unit"]
    box.conn.execute("update leases set manager = 'before the reboot'")
    units.systemctl("stop", unit)
    assert box.watch_until(number, {"ended", "failed"})["state"] == "ended"


def test_quarantine(box, monkeypatch):
    from warden.rotation import lease as leases
    real = leases.launch
    monkeypatch.setattr(leases, "launch", lambda l: real(dataclasses.replace(l, location="no.ml:1")))
    config = dataclasses.replace(box.config, variants={"plain": box.config.variants["plain"]})
    targets = box.conn.execute("select count(*) n from targets").fetchone()["n"]
    until = time.time() + 50
    while time.time() < until:
        tick(box.conn, config)
        failed = box.conn.execute("select count(*) n from leases where state = 'failed'").fetchone()["n"]
        if failed == targets * config.max_failures and not live(box):
            break
        time.sleep(0.3)
    tick(box.conn, config)
    assert failed == targets * config.max_failures and not live(box)
    assert "QUARANTINED" in status(config)


def test_without_a_variant(box):
    config = dataclasses.replace(box.config, packages={"jsonaf": Package(without=("state",))})
    found = {c.variant for c in candidates(box.conn, config, time.time())}
    assert found == {"plain", "values"}


def test_skip(box):
    config = dataclasses.replace(box.config, packages={"jsonaf": Package(skip=("sequence/json_text.ml/parse", "gone.ml/x"))})
    assert {c.target["key"] for c in candidates(box.conn, config, time.time())} == {"jsonaf/sequence/json_text.ml/valid"}
    [parse] = [line for line in status(config).splitlines() if line.startswith("  jsonaf/sequence/json_text.ml/parse:")]
    assert parse.endswith("SKIPPED by the settings")
    assert "jsonaf/gone.ml/x: to be skipped, but THERE IS NO SUCH TARGET" in status(config)


def test_one_daemon(tmp_path):
    with only_daemon(tmp_path) as first, only_daemon(tmp_path) as second:
        assert first and not second


def test_stop_refuses_others():
    from warden.campaign.stop import stop
    for name in ("sshd.service", "warden-*.service", "wardenx-1.service"):
        with pytest.raises(ValueError):
            stop(name, "warden")
