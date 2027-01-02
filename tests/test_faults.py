"""Every way to break a launch must be noticed, and a good launch must pass."""

import dataclasses
import os
import shutil
import signal
import time

import pytest

from warden.campaign import unit as units
from warden.rotation import lease as leases


def broken(monkeypatch, **changes):
    real = leases.launch
    monkeypatch.setattr(leases, "launch", lambda l: real(dataclasses.replace(
        l, **{k: v(l) if callable(v) else v for k, v in changes.items()})))


@pytest.mark.parametrize("variant", ["plain", "values", "state"])
def test_good_launch(box, variant):
    row = box.watch_until(box.start(variant), {"running", "failed"})
    assert row["state"] == "running", row["reason"]


def fails(box, number, *parts):
    row = box.watch_until(number, {"running", "failed"})
    assert row["state"] == "failed"
    for part in parts:
        assert part in row["reason"]
    assert not units.show(row["unit"]).active


def test_no_such_target(box, monkeypatch):
    broken(monkeypatch, location="nowhere.ml:1")
    fails(box, box.start(), "exited")


def test_no_such_binary(box, monkeypatch, tmp_path):
    broken(monkeypatch, store_path=tmp_path / "gone")
    fails(box, box.start())


def test_mutator_off(box):
    fails(box, box.start(environment={"DUNE_FUZZ_MUTATOR": ""}), "mutator is not loaded")


@pytest.mark.parametrize("variant,message", [("state", "-J is not active"), ("values", "value profiling")])
def test_mode_missing(box, monkeypatch, variant, message):
    broken(monkeypatch, args=())
    fails(box, box.start(variant), message)


def test_stale_binary(box, package, tmp_path):
    """The store expects another build than the one that runs."""
    number = box.start()
    other = tmp_path / "other"
    shutil.copytree(package / "share/fuzz", other / "share/fuzz")
    box.conn.execute("update builds set store_path = ?", (str(other),))
    old = box.config.state / "campaigns"
    [home] = old.iterdir()
    key = box.conn.execute("select key from targets t join leases l on l.target_id = t.id").fetchone()["key"]
    os.symlink(home, leases.directory(box.config, str(other), key))
    fails(box, number, f"{other}/bin/fuzz_json_text is not running")


def test_wrong_map(box):
    number = box.start()
    box.conn.execute("update targets set map_size = 65536")
    fails(box, number, "not 65536")


def test_wrong_core(box, monkeypatch):
    broken(monkeypatch, cpu=lambda l: max(os.sched_getaffinity(0) - {l.cpu}))
    fails(box, box.start(), "it runs on cores")


def test_too_little_memory(box, monkeypatch):
    broken(monkeypatch, memory_max="6M")
    fails(box, box.start(), "exited")


def test_old_stats_do_not_count(box, monkeypatch):
    """An earlier lease left good stats, and the new fuzzer hangs before it writes any."""
    first = box.start()
    box.watch_until(first, {"running"})
    leases.finish(box.conn, box.config, first, "ended", "drained")
    second = box.start(environment={"AFL_DEBUG": ""})
    units.systemctl("kill", "--signal=SIGSTOP", box.lease(second)["unit"])
    fails(box, second, "no stats")


def test_frozen_while_running(box):
    number = box.start()
    row = box.watch_until(number, {"running"})
    units.systemctl("kill", "--signal=SIGSTOP", row["unit"])
    fails_later(box, number, "stalled")


def test_killed_by_someone_else(box):
    number = box.start()
    row = box.watch_until(number, {"running"})
    os.kill(units.show(row["unit"]).main_pid, signal.SIGKILL)
    fails_later(box, number, "exited")


def fails_later(box, number, part):
    row = box.watch_until(number, {"failed"})
    assert part in row["reason"]
    assert not units.show(row["unit"]).active


def test_resumes_the_same_campaign(box):
    first = box.start()
    box.watch_until(first, {"running"})
    time.sleep(5)
    leases.finish(box.conn, box.config, first, "ended", "drained")
    second = box.start()
    row = box.watch_until(second, {"running", "failed"})
    assert row["state"] == "running", row["reason"]
    assert row["first_edges"] >= 0.8 * box.lease(first)["edges"]
