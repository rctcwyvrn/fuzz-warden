"""The gate takes cores of the daemon for a while."""

import dataclasses
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from warden.campaign import unit as units
from warden.cli.status import status
from warden.config import load
from warden.daemon import tick
from warden.rotation.borrow import LOCK, away, borrowed, lent
from warden.rotation.lease import LENT, LIVE
from warden.store.schema import open_store
from warden.tui.cores import cores

SETTINGS = Path(__file__).parent.parent / "example.toml"


def lending(config, own, borrow):
    return dataclasses.replace(config, agent=dataclasses.replace(load(SETTINGS).agent, cores=(own,), borrow=borrow))


@pytest.fixture
def config(tmp_path):
    first, second = sorted(os.sched_getaffinity(0))[:2]
    return lending(dataclasses.replace(load(SETTINGS), state=tmp_path, cores=(first,)), second, (first,))


def test_daemon_gives_and_takes(box):
    [core] = box.config.cores
    own = next(c for c in sorted(os.sched_getaffinity(0)) if c != core)
    daemon = lending(box.config, own, (core,))
    agent, before = dataclasses.replace(daemon, cores=(own,)), os.sched_getaffinity(0)
    tick(box.conn, daemon)
    [lease] = box.conn.execute(LIVE).fetchall()
    with ThreadPoolExecutor(1) as pool:
        def borrow():
            conn = open_store(agent.state)
            with borrowed(conn, agent, patience=60) as wider:
                assert set(wider.cores) == {own, core} == os.sched_getaffinity(0)
                assert not units.show(lease["unit"]).active
                tick(conn, daemon)
                assert not conn.execute(LIVE).fetchall()
                assert away(daemon) == {core} and "1 lent to the gate" in status(daemon)
                assert [c.state for c in cores(conn, daemon, time.time())] == ["lent"]
            return os.sched_getaffinity(0)
        running = pool.submit(borrow)
        while not running.done():
            # Like the daemon's rounds. They stop mattering once the core is free.
            if box.conn.execute(LIVE).fetchall() and away(daemon):
                tick(box.conn, daemon)
        assert running.result() == before
    ended = box.lease(lease["id"])
    assert (ended["state"], ended["reason"]) == ("ended", LENT)
    tick(box.conn, daemon)
    [following] = box.conn.execute(LIVE).fetchall()
    assert following["cpu"] == core and not away(daemon)


def test_a_dead_borrower(config):
    code = f"import fcntl, time; f = open({str(config.state / LOCK)!r}, 'a'); fcntl.flock(f, 2); print('has it', flush=True); time.sleep(60)"
    with subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True) as other:
        assert other.stdout.readline() == "has it\n"
        with lent(config) as gone:
            assert gone == set(config.agent.borrow) == away(config)
        other.kill()
    with lent(config) as gone:
        assert not gone
    assert not away(config)


def test_goes_on_without(config):
    conn, said = open_store(config.state), []
    conn.execute("pragma foreign_keys = off")
    conn.execute("insert into builds values (1, 'jsonaf', 'c', '/p', 0)")
    conn.execute("insert into targets values (1, 1, 'k', 'f', 'l', 0, 1)")
    conn.execute("insert into leases (target_id, variant, cpu, unit, manager, started_at, state)"
                 " values (1, 'plain', ?, 'u', 'm', 0, 'running')", config.cores)
    mine = dataclasses.replace(config, cores=config.agent.cores)
    with borrowed(conn, mine, said.append, patience=0.1) as same:
        assert same.cores == config.agent.cores
    assert "did not free" in said[0]


def test_no_claim_in_a_round(config):
    conn = open_store(config.state)
    mine = dataclasses.replace(config, cores=config.agent.cores)
    with lent(config) as gone, borrowed(conn, mine, patience=0.3) as same:
        assert not gone and same.cores == config.agent.cores
    with borrowed(conn, mine, patience=5) as wider:
        assert set(wider.cores) == {*config.agent.cores, *config.cores}


def test_settings(tmp_path):
    text = SETTINGS.read_text()
    assert load(SETTINGS).agent.borrow == ()
    for borrow, fine in (("[6]", True), ("[7]", False), ("[6, 6]", False), ("[5]", False)):
        (tmp_path / "x.toml").write_text(text.replace("# borrow = [6]", f"borrow = {borrow}"))
        if fine:
            assert load(tmp_path / "x.toml").agent.borrow == (6,)
        else:
            with pytest.raises(ValueError, match="borrow"):
                load(tmp_path / "x.toml")
