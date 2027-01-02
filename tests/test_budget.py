"""The limits of a day, and a new start for them."""

import dataclasses
import time
from pathlib import Path

import pytest

from warden.agent.allowance import rests
from warden.agent.budget import wait
from warden.agent.model import Model, Price
from warden.agent.window import BUDGETS, DAY, begins
from warden.cli.budget import budget
from warden.config import Summary, load
from warden.store.events import record
from warden.store.schema import open_store
from warden.summarize.due import due


@pytest.fixture
def used_up(tmp_path):
    config, conn, then = load(Path(__file__).parent.parent / "example.toml"), open_store(tmp_path), time.time() - 7200
    cheap = Model("opencode", "opencode", "m", "http://x/v1", None, Price(1, 2, 0.5), 5)
    config = dataclasses.replace(config, agent=dataclasses.replace(
        config.agent, models=config.agent.models | {"cheap": cheap}, planner_sessions=1, worker_sessions=1, summary=Summary("claude", 60, 1, 10, 1)))
    for role in ("planner", "triage", "summarizer"):
        conn.execute("insert into sessions (role, started_at, ended_at, outcome, cost_usd) values (?, ?, ?, 'answered', 2)", (role, then, then))
    conn.execute("insert into events (at, kind, payload) values (?, 'model_ended', '{\"by\": \"cheap\", \"outcome\": \"answered\", \"cost_usd\": 6}')", (then,))
    return conn, config


def free(conn, config):
    now, agent = time.time(), config.agent
    return {name for name, is_free in zip(BUDGETS, (
        not wait(conn, agent, "planner", now), not wait(conn, agent, "worker", now), due(conn, agent, now), not rests(conn, agent, "cheap", now)),
        strict=True) if is_free}


@pytest.mark.parametrize("name", BUDGETS)
def test_each_apart(used_up, name):
    conn, config = used_up
    assert free(conn, config) == set()
    budget(conn, config, [name])
    assert free(conn, config) == {name}


def test_all_and_what_it_says(used_up):
    conn, config = used_up
    before = budget(conn, config, None)
    assert "workers    1 of 1 sessions, the next after" in before and "$6.00 of $5, rests until" in before and "reset" not in before
    with pytest.raises(SystemExit, match="no money, only planner"):
        budget(conn, config, ["workers", "money"])
    assert free(conn, config) == set()
    after = budget(conn, config, [])
    assert free(conn, config) == set(BUDGETS) and "workers    0 of 1 sessions  (reset" in after and "$0.00 of $5" in after
    assert "in all, $6.00 in the last 24 hours" in after and conn.execute("select count(*) from sessions").fetchone()[0] == 3
    # New ones count again, and an old reset makes the day no longer.
    conn.execute("insert into sessions (role, started_at) values ('triage', ?)", (time.time() + 1,))
    assert "workers" not in free(conn, config)
    assert begins(conn, "workers", time.time() + 2 * DAY) == pytest.approx(time.time() + DAY, abs=5)


def test_a_limit_of_the_provider_stays(used_up):
    conn, config = used_up
    record(conn, "model_ended", by="claude", outcome="limited", cost_usd=0)
    budget(conn, config, [])
    assert rests(conn, config.agent, "claude", time.time()) > 0
