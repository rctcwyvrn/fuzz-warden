"""The review can refuse a change, and never lets one pass by accident."""

import dataclasses
import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from warden.config import load
from warden.develop.tree import git
from warden.gate.change import Changed, forbidden
from warden.gate.gate import Verdict
from warden.loop import turn as agent
from warden.plan.digest import digest
from warden.review import review as reviewing
from warden.store.schema import open_store
from warden.work import jobs

OBJECTION = {"kind": "check weakened", "file": "harnesses/a/a.ml", "what": "a wider tolerance", "why": "rounding"}


@pytest.fixture
def change(tmp_path):
    source = tmp_path / "source"
    (source / "harnesses/a").mkdir(parents=True)
    git(source, "init", "-q", "-b", "main")
    commits = []
    for text in ("let strict = true\n", "let strict = false\n"):
        (source / "harnesses/a/a.ml").write_text(text)
        git(source, "add", "-A")
        git(source, "commit", "-qm", "x")
        commits.append(git(source, "rev-parse", "HEAD"))
    config = dataclasses.replace(load(Path(__file__).parent.parent / "example.toml"), source=source, state=tmp_path / "state")
    return config, open_store(config.state), *commits


def begin(conn):
    jobs.add(conn, "harness", "jsonaf", "s", "g", "e")
    assert jobs.begin(conn)[1] == 1


def says(tmp_path, **more):
    program = tmp_path / "claude"
    message = {"type": "result", "is_error": False} | more
    program.write_text(f"#!/bin/sh\ncat > {tmp_path}/task\nls > {tmp_path}/files\necho '{json.dumps(message)}'\n")
    program.chmod(0o755)
    return str(program)


def test_review(change, tmp_path):
    config, conn, base, head = change
    begin(conn)
    def read(**more):
        return reviewing.review(conn, config, 1, base, head, program=says(tmp_path, **more))
    assert read(structured_output={"objections": []}).passes
    assert "+let strict = false" in (tmp_path / "task").read_text()
    assert (tmp_path / "files").read_text().split() == ["after", "before"]
    objected = read(structured_output={"objections": [OBJECTION]})
    assert not objected.passes and "a wider tolerance" in str(objected)
    for failed in (read(is_error=True, api_error_status=429), read(is_error=True, result="broken"), read()):
        assert not failed.passes and "did not take place" in str(failed)


def test_too_long(change, monkeypatch):
    config, conn, base, head = change
    monkeypatch.setattr(reviewing, "LONGEST", 10)
    assert not reviewing.review(conn, config, 1, base, head, program="/nonexistent").passes
    assert conn.execute("select count(*) from sessions").fetchone()[0] == 0


def test_hidden_bytes(change, tmp_path):
    config, conn, base, _ = change
    begin(conn)
    def read(content):
        (config.source / "harnesses/a/a.ml").write_bytes(content)
        git(config.source, "commit", "-qam", "x")
        return reviewing.review(conn, config, 1, base, git(config.source, "rev-parse", "HEAD"),
                                program=says(tmp_path, structured_output={"objections": []}))
    assert read(b"let strict = false (* \0 *)\n").passes and "+let strict = false" in (tmp_path / "task").read_text()
    assert "not text" in str(read(b"let strict = false (* \xff *)\n"))


@pytest.mark.parametrize("name", ["CLAUDE.md", "claude.md", ".claude/settings.json", "AGENTS.md"])
def test_no_instructions_for_later_sessions(name):
    assert "instructions" in forbidden(Changed(f"harnesses/a/{name}", "A", "100644"))
    assert forbidden(Changed("harnesses/a/README.md", "A", "100644")) is None


def test_turn_needs_both(change, tmp_path, monkeypatch):
    config, conn, _, head = change
    made = agent.develop.__globals__["Developed"](
        agent.develop.__globals__["Outcome"]("answered", {"summary": "all is well " * 100, "suspects": []}, ""), head)
    monkeypatch.setattr(agent, "develop", lambda *_: made)
    monkeypatch.setattr(agent, "merge", lambda *_: merged.append(1) or 1)
    merged, slept = [], []
    # Not time.sleep itself, which subprocess uses too.
    monkeypatch.setattr(agent, "time", SimpleNamespace(sleep=slept.append, time=time.time))
    def turn(verdict, **more):
        monkeypatch.setattr(agent, "gate", lambda *_, **__: verdict)
        jobs.add(conn, "harness", "jsonaf", "s", "g", "e")
        said = agent.turn(conn, config, tmp_path, program=says(tmp_path, **more))
        conn.execute("update jobs set state = 'done'")
        return said
    good, none = Verdict([], ["more"]), {"objections": []}
    assert turn(good, structured_output=none).startswith("succeeded")
    assert merged == [1]
    objected = turn(good, structured_output={"objections": [OBJECTION]})
    assert objected.startswith("failed") and "a wider tolerance" in objected
    assert "a wider tolerance" in digest(conn, config)  # which cuts reasons
    assert turn(good, is_error=True, api_error_status=429).startswith("interrupted")
    assert sum(slept) == agent.REVIEW_HOURS * 3600
    conn.execute("update events set at = at - 3600")  # The limit is over.
    assert turn(good, is_error=True, result="broken").startswith("failed")
    before = conn.execute("select count(*) from sessions").fetchone()[0]
    assert turn(Verdict(["worse"]), structured_output=none).startswith("failed")
    assert "- worse" in digest(conn, config)
    assert conn.execute("select count(*) from sessions").fetchone()[0] == before
    assert merged == [1]


def test_waits_for_the_reviewer(change, tmp_path, monkeypatch):
    config, conn, _, head = change
    Developed, Outcome = (agent.develop.__globals__[name] for name in ("Developed", "Outcome"))
    made, slept = [], []
    monkeypatch.setattr(agent, "develop", lambda *_: made.append(1) or Developed(
        Outcome("answered", {"summary": "s", "suspects": []}, ""), head))
    monkeypatch.setattr(agent, "gate", lambda *_, **__: Verdict([], ["more"]))
    monkeypatch.setattr(agent, "merge", lambda *_: 1)

    def sleep(seconds):
        slept.append(seconds)
        conn.execute("update events set at = at - ?", (seconds,))
        if len(slept) == 2:
            says(tmp_path, structured_output={"objections": []})

    monkeypatch.setattr(agent, "time", SimpleNamespace(sleep=sleep, time=time.time))
    jobs.add(conn, "harness", "jsonaf", "s", "g", "e")
    came = agent.turn(conn, config, tmp_path, program=says(tmp_path, is_error=True, api_error_status=429))
    assert came.startswith("succeeded") and made == [1]
    assert slept == [config.agent.limit_pause_minutes * 60] * 2
