"""Another chance for jobs that were shelved for no fault of theirs."""

import dataclasses
from pathlib import Path

import pytest

from warden.agent.model import ROLES
from warden.agent.order import order
from warden.cli.jobs import in_full
from warden.cli.unshelve import unshelve
from warden.config import load
from warden.store.schema import open_store
from warden.work import jobs


@pytest.fixture
def conn(tmp_path):
    return open_store(tmp_path)


def fail(conn, reason="no tools"):
    return jobs.end(conn, jobs.begin(conn)[1], "failed", reason)


def shelve(conn, subject):
    jobs.add(conn, "harness", "jsonaf", subject, "g", "e")
    assert [fail(conn), fail(conn)] == ["waiting", "shelved"]


def states(conn):
    return [row["state"] for row in conn.execute("select state from jobs order by id")]


def test_two_more_failures(conn):
    shelve(conn, "a")
    assert "no tools" in unshelve(conn, [], None) and states(conn) == ["shelved"]
    assert unshelve(conn, [1, 1], "the tools are back") == "waiting again: 1" and states(conn) == ["waiting"]
    agent = load(Path(__file__).parent.parent / "example.toml").agent
    agent = dataclasses.replace(agent, models=agent.models | {"other": agent.models["claude"]}, roles=dict.fromkeys(ROLES, ("claude", "other")))
    _, attempt = jobs.begin(conn)
    assert order(conn, agent, "developer", attempt, 0) == ("claude", "other")  # as on a first try
    assert jobs.end(conn, attempt, "failed", "too slow") == "waiting"
    _, attempt = jobs.begin(conn)
    assert order(conn, agent, "developer", attempt, 0) == ("other", "claude")
    reasons = [row["reason"] for row in jobs.history(conn, 1)]
    assert ["the tools are back" in r for r in reasons] == [True, True, False] and "no tools" in reasons[0]
    assert jobs.end(conn, attempt, "failed", "too slow") == "shelved"
    text = in_full(conn, 1)
    assert text.index("# Attempt 2") < text.index("# Opened again") < text.index("# Attempt 3") and text.count("the tools are back") == 1
    unshelve(conn, [1], "once more")
    assert fail(conn) == "waiting" and unshelve(conn, [], None) == "nothing is shelved"


def test_all_or_none(conn):
    shelve(conn, "a"), shelve(conn, "b")
    jobs.add(conn, "harness", "jsonaf", "c", "g", "e")
    for numbers, because, said in (([1, 3], "x", "job 3 is waiting"), ([1, 9], "x", "no job 9"), ([1], None, "--because"), ([1], " ", "--because")):
        with pytest.raises(SystemExit, match=said):
            unshelve(conn, numbers, because)
    assert states(conn) == ["shelved", "shelved", "waiting"]
    # The store forbids two open jobs with one subject.
    conn.execute("update jobs set subject = 'b' where id = 3")
    with pytest.raises(SystemExit, match="job 3 has the same subject as job 2"):
        unshelve(conn, [1, 2], "x")
    assert states(conn) == ["shelved", "shelved", "waiting"] and not conn.execute("select * from reopenings").fetchall()
