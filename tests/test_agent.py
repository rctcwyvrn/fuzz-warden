"""The job store and the runner of sessions, with programs that stand in for Claude Code."""

import dataclasses
import io
import json
import os
import sqlite3
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest

from warden.agent.budget import DAY, wait
from warden.agent.command import command
from warden.agent.outcome import outcome
from warden.agent.run import Session, run
from warden.agent.serve import LONGEST, Tool, serve
from warden.cli.jobs import in_full, listing
from warden.config import load
from warden.store.events import record
from warden.store.schema import open_store
from warden.work import facts, jobs

CONFIG = load(Path(__file__).parent.parent / "example.toml")


@pytest.fixture
def conn(tmp_path):
    return open_store(tmp_path)


def add(conn, subject="a"):
    return jobs.add(conn, "harness", "jsonaf", subject, "goal", "evidence")


def state(conn):
    return conn.execute("select state from jobs").fetchone()["state"]


def test_two_failures_shelve(conn):
    assert add(conn) and add(conn) is None
    for outcome_, expected in [("failed", "waiting"), ("interrupted", "waiting"), ("failed", "shelved")]:
        _, attempt = jobs.begin(conn)
        assert jobs.begin(conn) is None
        assert jobs.end(conn, attempt, outcome_, "because") == expected
    assert jobs.begin(conn) is None and add(conn) is None
    assert [a["reason"] for a in jobs.history(conn, 1)] == ["because"] * 2
    with pytest.raises(ValueError):
        jobs.end(conn, attempt, "succeeded", "")
    assert state(conn) == "shelved"


def test_done_may_come_back(conn):
    add(conn)
    jobs.end(conn, jobs.begin(conn)[1], "succeeded", "merged", "abc")
    assert add(conn) == 2


def test_oldest_first(conn):
    add(conn, "a"), add(conn, "b")
    assert [jobs.begin(conn)[0]["subject"] for _ in range(2)] == ["a", "b"]


def test_recover(conn):
    add(conn)
    jobs.begin(conn)
    conn.execute("insert into sessions (role, started_at) values ('developer', 1)")
    assert jobs.recover(conn) == 1 and state(conn) == "waiting" and jobs.recover(conn) == 0
    assert conn.execute("select outcome from sessions").fetchone()[0] == "interrupted"


def test_store_refuses_a_second_open_job(conn):
    add(conn)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("insert into jobs (kind, package, subject, goal, evidence, added_at, state)"
                     " values ('harness', 'jsonaf', 'a', '', '', 0, 'waiting')")


def test_facts_expire(conn):
    facts.add(conn, "jsonaf", "a", "parse reaches 60 edges", "warden status")
    assert len(facts.current(conn, "jsonaf", "a")) == 1 and not facts.current(conn, "jsonaf", "b")


@pytest.mark.parametrize("writes,files", [(False, "Read,Glob,Grep"), (True, "Read,Glob,Grep,Edit,Write")])
def test_command_has_no_shell(writes, files):
    args = command(CONFIG.agent.models["claude"], 10, system=Path("s"), servers=Path("m"), schema={}, tools=["build"], writes=writes)
    assert args[args.index("--tools") + 1] == files
    assert args[args.index("--allowed-tools") + 1] == files + ",mcp__warden__build"
    assert {"--restricted", "--strict-mcp-config"} < set(args) and args[args.index("--setting-sources") + 1] == ""
    assert args[args.index("--permission-mode") + 1] == "dontAsk"


def result(**more):
    return json.dumps({"type": "result", "subtype": "success", "is_error": False, "total_cost_usd": 0.5} | more)


@pytest.mark.parametrize("output,kind", [
    (result(structured_output={"said": "the usage limit reached"}), "answered"),
    ('{"type": "system"}\n' + result(structured_output={}), "answered"),
    (result(result="I give up"), "failed"),
    (result(is_error=True, api_error_status=429), "limited"),
    (result(is_error=True, result="You've hit your session limit"), "limited"),
    (result(is_error=True, subtype="error_max_budget_usd"), "failed"),
    ("Claude usage limit reached", "limited"),
    ('{"type": "assistant"}\n{"type": "res', "failed"),
    ("", "failed"),
])
def test_outcome(output, kind):
    got = outcome(output, 1)
    assert got.kind == kind and (got.answer is not None) == (kind == "answered")


def test_budget(conn):
    now, agent = time.time(), dataclasses.replace(CONFIG.agent, planner_sessions=1, worker_sessions=2)
    def session(role, ago, outcome_="answered"):
        conn.execute("insert into sessions (role, started_at, ended_at, outcome) values (?, ?, ?, ?)",
                     (role, now - ago, now - ago + 60, outcome_))
    session("developer", DAY + 1)
    session("developer", 7200)
    session("reviewer", 5000)
    assert wait(conn, agent, "developer", now) == 0
    session("triage", 3600)
    assert wait(conn, agent, "developer", now) == pytest.approx(DAY - 7200)
    assert wait(conn, agent, "planner", now) == 0
    record(conn, "model_ended", session=1, by="claude", outcome="limited", cost_usd=0)
    more = dataclasses.replace(agent, planner_sessions=9, worker_sessions=9)
    assert wait(conn, more, "developer", now) == pytest.approx(60 * agent.limit_pause_minutes, abs=5)


def program(tmp_path, text):
    path = tmp_path / "claude"
    path.write_text("#!/bin/sh\n" + text)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


def ask(conn, tmp_path, text, minutes=1.0):
    config = dataclasses.replace(CONFIG, state=tmp_path, agent=dataclasses.replace(CONFIG.agent, session_minutes=minutes))
    session = Session("developer", tmp_path, "system", "the task", {})
    return run(conn, config, session, program=program(tmp_path, text))


def test_run(conn, tmp_path, monkeypatch):
    monkeypatch.setenv("SSH_AUTH_SOCK", "/agent")
    answer = result(structured_output={"ok": True})
    got = ask(conn, tmp_path, f"cat > task; env > environment; pwd > where; echo '{answer}'")
    assert got.kind == "answered" and got.answer == {"ok": True}
    assert (tmp_path / "task").read_text().startswith("the task\n\n# Time\n\nAfter 1 minutes")
    assert (tmp_path / "where").read_text().strip() == str(tmp_path)
    assert "SSH_AUTH_SOCK" not in (tmp_path / "environment").read_text()
    row = conn.execute("select * from sessions").fetchone()
    assert (row["outcome"], row["cost_usd"]) == ("answered", 0.5) and row["ended_at"]
    assert answer in (tmp_path / "sessions/1-developer.jsonl").read_text()
    assert [p.name for p in (tmp_path / "sessions").iterdir()] == ["1-developer.jsonl"]


def test_run_ends_what_takes_too_long(conn, tmp_path):
    got = ask(conn, tmp_path, "sleep 60 & echo $! > child; echo $$ > main; wait", minutes=0.02)
    assert got.kind == "failed" and "not done" in got.detail
    for name in ("child", "main"):
        pid = int((tmp_path / name).read_text())
        until = time.time() + 5
        while os.path.exists(f"/proc/{pid}") and time.time() < until:
            time.sleep(0.05)
        assert not os.path.exists(f"/proc/{pid}")


def test_session_dies_with_warden(tmp_path):
    stand_in = program(tmp_path, "echo $$ > main.new; mv main.new main; exec sleep 60")
    code = f"""
import dataclasses
from pathlib import Path
from warden.agent.run import Session, run
from warden.config import load
from warden.store.schema import open_store
here = Path({str(tmp_path)!r})
run(open_store(here), dataclasses.replace(load(Path("example.toml")), state=here),
    Session("developer", here, "", "", {{}}), program={stand_in!r})
"""
    warden = subprocess.Popen([sys.executable, "-c", code], cwd=Path(__file__).parent.parent)
    until = time.time() + 20
    while not (tmp_path / "main").exists() and time.time() < until:
        time.sleep(0.05)
    pid = int((tmp_path / "main").read_text())
    assert os.path.exists(f"/proc/{pid}")
    warden.kill()
    warden.wait()
    while os.path.exists(f"/proc/{pid}") and time.time() < until:
        time.sleep(0.05)
    assert not os.path.exists(f"/proc/{pid}")


def test_run_without_program(conn, tmp_path):
    config = dataclasses.replace(CONFIG, state=tmp_path)
    got = run(conn, config, Session("planner", tmp_path, "", "", {}), program=str(tmp_path / "none"))
    assert got.kind == "failed" and conn.execute("select outcome from sessions").fetchone()[0] == "failed"


def test_serve():
    def fail():
        raise RuntimeError("no such bug")
    tools = [Tool("double", "Doubles.", {"n": {"type": "integer"}}, lambda n: str(2 * n)),
             Tool("fail", "Fails.", {}, fail), Tool("long", "Long.", {}, lambda: "x" * 2 * LONGEST)]
    def ask_for(number, method, **params):
        return json.dumps({"jsonrpc": "2.0", "id": number, "method": method, "params": params})
    talk = [ask_for(0, "initialize", protocolVersion="2025-06-18"), '{"jsonrpc": "2.0", "method": "notifications/initialized"}',
            ask_for(1, "tools/list"), ask_for(2, "tools/call", name="double", arguments={"n": 4}),
            ask_for(3, "tools/call", name="fail"), ask_for(4, "tools/call", name="double"),
            ask_for(5, "tools/call", name="none"), ask_for(6, "tools/call", name="long"), ask_for(7, "other")]
    out = io.StringIO()
    serve(tools, io.StringIO("\n".join(talk)), out)
    got = [json.loads(line) for line in out.getvalue().splitlines()]
    assert [g["id"] for g in got] == list(range(8))
    assert [t["name"] for t in got[1]["result"]["tools"]] == ["double", "fail", "long"]
    assert got[2]["result"] == {"content": [{"type": "text", "text": "8"}], "isError": False}
    assert "no such bug" in got[3]["result"]["content"][0]["text"]
    assert all(g["result"]["isError"] for g in got[3:6]) and "error" in got[7]
    assert len(got[6]["result"]["content"][0]["text"]) < LONGEST + 100


def test_jobs_are_listed(conn):
    assert listing(conn, 0) == "none"
    for subject in ("first", "second"):
        jobs.add(conn, "harness", "jsonaf", subject, "a goal", "some evidence")
    _, number = jobs.begin(conn)
    jobs.end(conn, number, "failed", "it was too slow")
    _, number = jobs.begin(conn)
    first, second = listing(conn, time.time() + 300).splitlines()
    assert "running" in first and "jsonaf: first (2 tried; attempt 2: at work for 5 min)" in first
    assert "waiting" in second and second.endswith("jsonaf: second")
    conn.execute("insert into sessions (id, attempt_id, role, started_at) values (7, 1, 'developer', 1)")
    record(conn, "model_ended", session=7, role="developer", by="opencode", outcome="failed", detail="no answer", cost_usd=0.5)
    said = in_full(conn, 1)
    assert "- developer, opencode: failed, $0.50, no answer" in said
    assert "a goal" in said and "it was too slow" in said and "Attempt 2" in said and said.endswith("at work")
    with pytest.raises(SystemExit, match="no job 9"):
        in_full(conn, 9)
