"""The agents that choose, explore and judge, with stand-ins for the model."""

import dataclasses
import json
import time

import pytest
from test_develop import HARNESSES, harnesses  # noqa: F401  A fixture.

from warden.cli import agent as loop
from warden.config import Package
from warden.loop import turn as turning
from warden.plan import plan as planning
from warden.plan.digest import digest
from warden.store.schema import open_store
from warden.triage import queue as queueing
from warden.work import findings, ideas, jobs


@pytest.fixture
def state(harnesses):  # noqa: F811
    settings, config, base = harnesses
    return settings, config, base, open_store(config.state)


def says(tmp_path, before="", **more):
    program = tmp_path / "claude"
    message = {"type": "result", "is_error": False} | more
    (tmp_path / "answer").write_text(json.dumps(message) + "\n")
    program.write_text(f"#!/bin/sh\ncat > {tmp_path}/task\n{before}\ncat {tmp_path}/answer\n")
    program.chmod(0o755)
    return str(program)


def job(**more):
    return {"kind": "harness", "package": "jsonaf", "subject": "s", "goal": "g", "evidence": "e", "idea": 0} | more


def test_plan(state, tmp_path):
    _, config, base, conn = state
    idea = ideas.add(conn, "jsonaf", base, "an idea", "a goal", "x.ml:3")
    now = time.time()
    assert planning.due(conn, now)
    chosen = [job(idea=idea), job(package="nothing"), job(subject="other", kind="explore"), job(subject="a fourth")]
    outcome, added = planning.plan(conn, config, says(tmp_path, structured_output={"reasons": "r", "jobs": chosen}))
    assert outcome.kind == "answered" and len(added) == 2
    assert "idea 1: an idea" in (tmp_path / "task").read_text()
    assert not ideas.waiting(conn) and not planning.due(conn, now)
    # An idea of another package stays.
    conn.execute("update jobs set state = 'done'")
    other = ideas.add(conn, "sexp", base, "i", "g", "e")
    planning.plan(conn, config, says(tmp_path, structured_output={"reasons": "r", "jobs": [job(idea=other)]}))
    assert [i["id"] for i in ideas.waiting(conn)] == [other]


def test_when_it_is_due(state, tmp_path):
    _, config, _, conn = state
    nothing = says(tmp_path, structured_output={"reasons": "r", "jobs": []})
    planning.plan(conn, config, nothing)
    now = time.time()
    assert not planning.due(conn, now) and planning.due(conn, now + planning.QUIET_HOURS * 3600 + 1)
    jobs.add(conn, "harness", "jsonaf", "s", "g", "e")
    assert not planning.due(conn, now + 1e6)
    jobs.end(conn, jobs.begin(conn)[1], "succeeded", "r")
    assert planning.due(conn, now)
    planning.plan(conn, config, says(tmp_path, is_error=True, api_error_status=429))
    assert planning.due(conn, time.time())


def test_digest(state):
    _, config, base, conn = state
    conn.execute("insert into builds values (1, 'jsonaf', ?, '/x', 1)", (base,))
    conn.execute("insert into targets values (1, 1, 'jsonaf/a/b.ml/t', 'f', 'b.ml:1', 0, 100)")
    conn.execute("insert into leases (id, target_id, variant, cpu, unit, manager, started_at, state, cpu_seconds)"
                 " values (1, 1, 'plain', 1, 'u', 'm', 1, 'ended', 7200)")
    now = time.time()
    for ago, edges in ((9000, 10), (7200, 20), (100, 20)):
        conn.execute("insert into samples values (1, ?, 1, ?, 1, 0, 0, 99.5)", (now - ago, edges))
    jobs.add(conn, "harness", "jsonaf", "a subject", "g", "e")
    jobs.end(conn, jobs.begin(conn)[1], "failed", "too slow " * 200)
    text = digest(conn, config, now)
    assert "- a/b.ml/t: 2.0 h of CPU in 1 leases, 20 edges, nothing new for 2.0 h, stability 100%" in text
    assert "a subject" in text and "too slow" in text and len(text) < 3000
    assert text.count("never fuzzed") == len(config.packages) - 1
    config = dataclasses.replace(config, packages=config.packages | {"jsonaf": Package(skip=("a/b.ml/t",))})
    assert "- a/b.ml/t: skipped on purpose" in digest(conn, config, now)


def crash(conn, config, base, group=1):
    conn.execute("insert or ignore into builds values (1, 'jsonaf', ?, '/x', 1)", (base,))
    conn.execute("insert or ignore into targets values (1, 1, 'jsonaf/sequence/json_text.ml/parse', 'f', 'b.ml:1', 0, 100)")
    conn.execute("insert into crash_groups values (?, 'jsonaf/sequence/json_text.ml/parse', 'crash', ?, 'f')", (group, f"e{group}"))
    conn.execute("insert into crashes values (?, 1, ?, 'p', 1, 1, ?)", (group, f"d{group}", group))
    home = config.state / "crashes" / str(group)
    home.mkdir(parents=True)
    (home / "abcd").write_bytes(b"{")


def test_queue(state):
    _, config, base, conn = state
    for group in range(1, 6):
        crash(conn, config, base, group)
    assert queueing.queue(conn, config) == queueing.AT_ONCE and queueing.queue(conn, config) == 0
    jobs.end(conn, jobs.begin(conn)[1], "succeeded", "r")
    assert queueing.queue(conn, config) == 1  # not the first again
    assert [j["subject"] for j in conn.execute("select * from jobs order by id")] == [f"crash group {n}" for n in range(1, 5)]
    conn.execute("delete from attempts")
    conn.execute("delete from jobs")
    conn.execute("update builds set commit_id = ?", ("0" * 40,))
    assert queueing.queue(conn, config) == 0


VERDICT = {"verdict": "library", "title": "t", "explanation": "x", "reproduction": "r", "attacker": "a", "fix": "f"}


def test_triage(state, tmp_path):
    settings, config, base, conn = state
    crash(conn, config, base)
    queueing.queue(conn, config)
    edits = "echo more >> harnesses/jsonaf/README.md; ls ../saved > ../listed"
    unclear = says(tmp_path, structured_output=VERDICT | {"verdict": "unclear"})
    assert turning.turn(conn, config, settings, unclear).startswith("failed, and the job is waiting")
    came = turning.turn(conn, config, settings, says(tmp_path, edits, structured_output=VERDICT | {"verdict": "harness"}))
    assert came.startswith("succeeded") and "without a verdict" in (tmp_path / "task").read_text()
    assert (config.state / "attempts/2/listed").read_text() == "abcd\n" and "- abcd" in (tmp_path / "task").read_text()
    [found] = findings.of(conn, "jsonaf")
    assert (found["verdict"], found["group_id"], found["commit_id"]) == ("harness", 1, base)
    [fix] = conn.execute("select * from jobs where state = 'waiting'").fetchall()
    assert fix["kind"] == "harness" and "Fix the harness" in fix["goal"]
    assert not conn.execute("select 1 from attempts where commit_id is not null").fetchone()
    assert "harness  jsonaf: t" in findings.listing(conn) and "Reproduction: r" in findings.listing(conn, found["id"])


def test_explore(state, tmp_path):
    settings, config, _, conn = state
    jobs.add(conn, "explore", "jsonaf", "a question", "g", "e")
    answer = {"summary": "looked", "facts": [], "ideas": [
        {"subject": f"i{n}", "goal": "g", "evidence": "e", "planted_bug": "flip it"} for n in range(9)]}
    assert turning.turn(conn, config, settings, says(tmp_path, structured_output=answer)).startswith("succeeded")
    kept = ideas.waiting(conn, "jsonaf")
    assert len(kept) == 6 and "flip it" in kept[0]["evidence"]


def test_suspects_become_jobs(state, tmp_path):
    settings, config, _, conn = state
    jobs.add(conn, "harness", "jsonaf", "s", "g", "e")
    answer = {"changed": False, "summary": "s", "facts": [],
              "suspects": [{"target": "t", "error": "an error", "input": "i", "reasons": "r"}]}
    turning.turn(conn, config, settings, says(tmp_path, structured_output=answer))
    [suspect] = conn.execute("select * from jobs where kind = 'triage'").fetchall()
    assert suspect["subject"] == "an error" and "Input: i" in suspect["evidence"]


def test_step(state, tmp_path, monkeypatch):
    """Plans, as nothing waits, and does the first job at once."""
    settings, config, _, conn = state
    monkeypatch.setattr(loop, "crashes", lambda *_: None)
    both = {"reasons": "why", "jobs": [job(kind="explore")], "summary": "looked", "facts": [], "ideas": []}
    said, seconds = loop.step(conn, config, settings, says(tmp_path, structured_output=both))
    assert "planned 1 jobs: why" in said and "succeeded, and the job is done" in said and seconds == 0
    both["jobs"] = []
    said, seconds = loop.step(conn, config, settings, says(tmp_path, structured_output=both))
    assert "planned 0 jobs" in said and "no job waits" in said and seconds > 0
    said, _ = loop.step(conn, config, settings, "/nonexistent")
    assert said.startswith("no job waits, and planning is paused until") and "nothing has happened" in said


def test_idle(state):
    """A planner that cannot work must not look like a lack of work."""
    _, config, _, conn = state
    now = time.time()
    assert loop.idle(conn, config, now) == "no job waits"
    conn.execute("insert into sessions (role, started_at, ended_at, outcome, detail) values ('planner', ?, ?, 'failed', ?)",
                 (now - 60, now - 60, "no such\nmodel"))
    at = time.strftime("%H:%M", time.localtime(now - 60 + 60 * planning.RETRY_MINUTES))
    assert loop.idle(conn, config, now) == f"no job waits, and planning is paused until {at}: the last session failed: no such model"
    spent = dataclasses.replace(config, agent=dataclasses.replace(config.agent, planner_sessions=0))
    assert "used up" in loop.idle(conn, spent, now)
    jobs.add(conn, "harness", "jsonaf", "s", "g", "e")
    assert "rest" in loop.idle(conn, config, now) and "planning" not in loop.idle(conn, config, now)


def test_step_waits_for_a_person(state, monkeypatch):
    settings, config, _, conn = state
    def conflict(_):
        raise loop.Conflict("a.ml")
    monkeypatch.setattr(loop, "crashes", lambda *_: None)
    monkeypatch.setattr(loop, "up_to_date", conflict)
    said, seconds = loop.step(conn, config, settings, "/nonexistent")
    assert "both change a.ml" in said and seconds > 0 and not conn.execute("select 1 from sessions").fetchone()
