"""The agent and the daemon at the same time."""

import dataclasses
import os
from pathlib import Path

import pytest

from warden.agent.apart import LOCK, apart
from warden.campaign.short import short
from warden.cli.planted import planted
from warden.config import load
from warden.daemon import tick
from warden.rotation.lease import LIVE
from warden.store.lock import only_daemon
from warden.target.discover import discover

SETTINGS = Path(__file__).parent.parent / "janestreet.toml"


@pytest.fixture
def config(tmp_path):
    return dataclasses.replace(load(SETTINGS), state=tmp_path)


def test_locks(config):
    before = os.sched_getaffinity(0)
    with only_daemon(config.state) as daemon, apart(config) as mine:
        assert daemon and mine.cores == config.agent.cores and os.sched_getaffinity(0) == set(mine.cores)
        with pytest.raises(SystemExit, match="at work"), apart(config):
            pass
    assert os.sched_getaffinity(0) == before
    with apart(config), pytest.raises(SystemExit, match="the agent"):
        planted(config, [], "main", 1)
    with only_daemon(config.state, LOCK) as free:
        assert free
    alone = dataclasses.replace(config, agent=None)
    with only_daemon(config.state), pytest.raises(SystemExit, match="a daemon"), apart(alone):
        pass


def test_cores_are_not_shared(tmp_path):
    text = SETTINGS.read_text()
    for wrong in ("cores = [6]", "cores = []", "cores = [7, 7]"):
        (tmp_path / "x.toml").write_text(text.replace("cores = [7]", wrong))
        with pytest.raises(ValueError, match="of its own"):
            load(tmp_path / "x.toml")


def test_campaign_goes_on(box, package):
    tick(box.conn, box.config)
    [lease] = box.conn.execute(LIVE).fetchall()
    box.watch_until(lease["id"], {"running"})
    other = next(c for c in sorted(os.sched_getaffinity(0), reverse=True) if c not in box.config.cores)
    settings = dataclasses.replace(box.config, agent=dataclasses.replace(load(SETTINGS).agent, cores=(other,)))
    with apart(settings) as mine:
        target = discover("jsonaf", package)[0]
        stats = short(mine, "jsonaf", target, package, mine.state / "s", mine.cores[0], 12)
        tick(box.conn, box.config)
    assert int(stats["execs_done"]) > 100
    after = box.conn.execute(LIVE).fetchall()
    assert [(l["id"], l["state"]) for l in after] == [(lease["id"], "running")]
