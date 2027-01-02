"""The status of the campaign: when it is written, what it may read, and what is kept of it."""

import dataclasses
import json
import sqlite3
import time
from pathlib import Path

import pytest

from warden.config import Summary, load
from warden.service.file import LOCKS
from warden.cli.summarize import LOCK, own_cores, summaries
from warden.store.events import record
from warden.store.schema import open_store
from warden.summarize.due import due
from warden.summarize.facts import facts
from warden.summarize.query import ROWS, query
from warden.summarize.summarize import summarize
from warden.work import jobs

EXAMPLE = Path(__file__).parent.parent / "example.toml"


@pytest.fixture
def made_up(tmp_path):
    config = load(EXAMPLE)
    agent = dataclasses.replace(config.agent, summary=Summary("claude", 60, 3, 1, 0.05))
    (tmp_path / "source").mkdir()
    config = dataclasses.replace(config, agent=agent, state=tmp_path / "state", source=tmp_path / "source")
    return config, open_store(config.state)


def written(conn, at, outcome="answered"):
    conn.execute("insert into sessions (role, started_at, ended_at, outcome, cost_usd) values ('summarizer', ?, ?, ?, 0.01)", (at, at, outcome))
    if outcome == "answered":
        conn.execute("insert into summaries (at, health, headline, text) values (?, 'good', 'h', 't')", (at,))


def test_due(made_up):
    config, conn = made_up
    now = time.time()
    assert due(conn, config.agent, now) == "there is none"
    written(conn, now - 600, "failed")
    assert due(conn, config.agent, now) is None and due(conn, config.agent, now + 600) == "there is none"
    written(conn, now - 300)
    assert due(conn, config.agent, now) is None
    later = now + 3600
    assert due(conn, config.agent, later) is None  # nothing has happened
    record(conn, "model_ended", role="summarizer", by="claude", outcome="answered", cost_usd=0.01)
    assert due(conn, config.agent, later) is None
    record(conn, "lease_started", lease=1)
    assert due(conn, config.agent, later) == "60 minutes have passed"
    jobs.add(conn, "harness", "jsonaf", "s", "g", "e")
    jobs.end(conn, jobs.begin(conn)[1], "failed", "r")
    assert due(conn, config.agent, now + 1) == "attempt 1 has ended"
    written(conn, now - 200, "failed")
    assert due(conn, config.agent, later) is None  # three sessions were all


def test_query_changes_nothing(made_up, tmp_path):
    config, conn = made_up
    record(conn, "a", n=1)
    assert query(config.state, "select kind, payload from events") == 'kind | payload\na | {"n": 1}'
    assert query(config.state, "with recursive c(n) as (select 1 union all select n + 1 from c limit 999) select n from c").count("\n") == ROWS + 1
    for wrong in ("delete from events", "create table x (y)", f"vacuum into '{tmp_path}/copy'", f"attach '{tmp_path}/other' as o",
                  "pragma journal_mode = delete", "select 1; select 2"):
        with pytest.raises(sqlite3.Error):
            query(config.state, wrong)
    assert not (tmp_path / "copy").exists() and not (tmp_path / "other").exists()
    assert conn.execute("select count(*) from events").fetchone()[0] == 1


def test_summarize(made_up, tmp_path):
    config, conn = made_up
    jobs.add(conn, "triage", "jsonaf", "crash group 1", "g", "e")
    jobs.end(conn, jobs.begin(conn)[1], "failed", "the tools are missing")
    answer = {"health": "bad", "headline": "Triage\nfails", "text": "- a\n- b\n"}
    program = tmp_path / "claude"
    program.write_text(f"#!/bin/sh\necho \"$@\" > {tmp_path}/arguments\ncat > {tmp_path}/task\n"
                       f"echo '{json.dumps({'type': 'result', 'is_error': False, 'structured_output': answer, 'total_cost_usd': 0.02})}'\n")
    program.chmod(0o755)
    assert summarize(conn, config, program=str(program)).kind == "answered"
    row = conn.execute("select * from summaries").fetchone()
    assert (row["health"], row["headline"], row["text"]) == ("bad", "Triage fails", "- a\n- b")
    said, given = (tmp_path / "task").read_text(), (tmp_path / "arguments").read_text()
    assert "the tools are missing" in said and "NOTHING, so the agent loop does not run" in said
    assert "--max-budget-usd 0.05" in given and "Edit" not in given and "mcp__warden__query" in given
    assert "NO JOB MAY START" not in said
    full = dataclasses.replace(config, agent=dataclasses.replace(config.agent, worker_sessions=0))
    assert "the sessions of 24 hours are used up" in facts(conn, full, time.time())
    # Its sessions are not the workers', and a new agent loop leaves the one that runs alone.
    conn.execute("insert into sessions (role, started_at) values ('summarizer', ?), ('triage', ?)", (time.time(), time.time()))
    jobs.recover(conn)
    assert [r["role"] for r in conn.execute("select role from sessions where ended_at is null")] == ["summarizer"]


def test_settings(made_up, tmp_path):
    config, _ = made_up
    assert load(EXAMPLE).agent.summary is None and LOCKS["summarize"] == LOCK
    borrowing = dataclasses.replace(config, cores=(1, 2, 3), agent=dataclasses.replace(config.agent, borrow=(2, 3)))
    assert own_cores(borrowing) == {1}
    with pytest.raises(SystemExit, match="no .agent.summary"):
        summaries(load(EXAMPLE), True)
    text = EXAMPLE.read_text().replace("[packages.jsonaf]", "[agent.summary]\nmodel = \"MODEL\"\nevery_minutes = 60\nsessions = 80\n"
                                       "session_minutes = 10\nsession_usd = 0.05\n\n[packages.jsonaf]")
    (tmp_path / "w.toml").write_text(text)
    with pytest.raises(ValueError, match="agent.summary"):
        load(tmp_path / "w.toml")
    (tmp_path / "w.toml").write_text(text.replace("MODEL", "claude"))
    assert load(tmp_path / "w.toml").agent.summary == Summary("claude", 60, 80, 10, 0.05)
