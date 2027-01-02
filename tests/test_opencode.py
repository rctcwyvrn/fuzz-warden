"""Sessions on Tinfoil through OpenCode: config, schema, sandbox, relay and a session with stand-ins."""

import dataclasses
import json
import os
import socket
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest

from warden.agent import opencode, opencode_run, relay, sandbox, schema
from warden.agent.budget import claude_rests, wait
from warden.agent.order import left, order, takes_over
from warden.agent.outcome import Outcome
from warden.agent.run import Session, run
from warden.config import OpenCode, load
from warden.store.events import record
from warden.store.schema import open_store
from warden.work import jobs

CONFIG = load(Path(__file__).parent.parent / "example.toml")


def executable(path: Path, text: str) -> Path:
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def test_answer():
    shape = {"type": "object", "required": ["ok", "n"], "properties": {
        "ok": {"type": "boolean"}, "n": {"type": "integer"},
        "kind": {"type": "string", "enum": ["a", "b"]}}}
    assert schema.answer(shape, '{"ok": true, "n": 2, "kind": "a"}') == {"ok": True, "n": 2, "kind": "a"}
    assert schema.answer(shape, 'here:\n```json\n{"ok": true, "n": 1}\n```') == {"ok": True, "n": 1}
    for bad in ('{"ok": true}', '{"ok": 1, "n": 2}', '{"ok": true, "n": 2, "kind": "c"}', "nothing"):
        with pytest.raises(ValueError):
            schema.answer(shape, bad)


def test_takes_over():
    failed, limited, answered = (Outcome(k, None, "") for k in ("failed", "limited", "answered"))
    for role in ("planner", "developer", "explorer", "reporter"):
        assert takes_over("opencode", role, failed) and takes_over("claude", role, limited)
        assert not takes_over("opencode", role, answered) and not takes_over("claude", role, answered)
    assert takes_over("claude", "explorer", failed) and not takes_over("claude", "developer", failed)


def settings(tmp_path, program="opencode", first=False, usd=100.0):
    return OpenCode(str(program), "http://x/v1", "deepseek-v4-1-flash", tmp_path / "key", first, usd)


def spend(conn, usd, by="opencode"):
    record(conn, "model_ended", session=1, by=by, cost_usd=usd)


def test_order(tmp_path):
    conn, now = open_store(tmp_path), time.time() + 1
    alone = dataclasses.replace(CONFIG.agent, opencode=None)
    second, first = (dataclasses.replace(alone, opencode=settings(tmp_path, first=f, usd=5.0)) for f in (False, True))
    jobs.add(conn, "harness", "jsonaf", "s", "g", "e")
    _, attempt = jobs.begin(conn)
    assert order(conn, alone, "developer", attempt, now) == ("claude",)
    assert order(conn, second, "developer", attempt, now) == ("claude", "opencode")
    for role in ("planner", "developer", "explorer", "reporter"):
        assert order(conn, first, role, attempt, now) == ("opencode", "claude")
    assert order(conn, first, "planner", None, now) == ("opencode", "claude")
    for role in ("reviewer", "triage"):
        assert order(conn, first, role, attempt, now) == order(conn, second, role, attempt, now) == ("claude",)
    jobs.end(conn, attempt, "interrupted", "stopped")
    _, attempt = jobs.begin(conn)
    assert order(conn, first, "developer", attempt, now) == ("opencode", "claude")
    jobs.end(conn, attempt, "failed", "refused")
    _, attempt = jobs.begin(conn)
    assert order(conn, first, "developer", attempt, now) == ("claude", "opencode")
    spend(conn, 3.0)
    spend(conn, 50.0, by="claude")
    assert left(conn, first, now) == pytest.approx(2)
    assert wait(conn, first, "developer", now) == 0
    spend(conn, 2.5)
    assert order(conn, first, "planner", None, now) == ("claude",)
    # Until the first of the two is a day old, as 2.5 are less than 5.
    assert wait(conn, first, "planner", now) == pytest.approx(24 * 3600, abs=5)
    assert wait(conn, second, "developer", now) == 0


def test_claude_rests(tmp_path):
    """Triage has to wait for Claude, and nothing else has to."""
    conn, now = open_store(tmp_path), time.time()
    alone = dataclasses.replace(CONFIG.agent, opencode=None, worker_sessions=2)
    both = dataclasses.replace(alone, opencode=settings(tmp_path, first=True))
    for ago in (300, 200, 100):
        conn.execute("insert into sessions (role, started_at, ended_at, outcome) values ('triage', ?, ?, 'limited')",
                     (now - ago, now - ago + 1))
    assert claude_rests(conn, both, now) and not claude_rests(conn, both, now + 3600) and not claude_rests(conn, alone, now)
    assert wait(conn, both, "worker", now) == 0 and wait(conn, alone, "worker", now) > 0
    for kind in ("triage", "harness"):
        jobs.add(conn, kind, "jsonaf", kind, "g", "e")
    assert jobs.begin(conn, "triage")[0]["kind"] == "harness" and jobs.begin(conn, "triage") is None
    assert jobs.begin(conn)[0]["kind"] == "triage"


def test_settings(tmp_path):
    text = (Path(__file__).parent.parent / "example.toml").read_text()
    (tmp_path / "w.toml").write_text(text + '\n[agent.opencode]\nprogram = "opencode"\n'
                                        'base_url = "http://x/v1"\nmodel = "deepseek-v4-1-flash"\n'
                                        'api_key_file = "~/k"\nfirst = true\nusd_a_day = 5\n')
    got = load(tmp_path / "w.toml").agent.opencode
    assert got == OpenCode("opencode", "http://x/v1", "deepseek-v4-1-flash", Path("~/k").expanduser(), True, 5)
    (tmp_path / "w.toml").write_text(text + '\n[agent.opencode]\nprogram = "opencode"\nbase_url = "x"\n'
                                        'model = "m"\napi_key_file = "k"\nfirst = true\nusd_a_day = 5\nextra = 1\n')
    with pytest.raises(TypeError):
        load(tmp_path / "w.toml")


def session(tmp_path, writes=True, tools=("build",), server=(), also=()):
    return Session("developer", tmp_path, "system prompt", "the task", {"type": "object", "required": ["ok"],
                   "properties": {"ok": {"type": "boolean"}}}, tools=tools, server=server, writes=writes, also=also)


def test_document(tmp_path):
    chosen = settings(tmp_path)
    (tmp_path / "lib").mkdir()
    doc, provider, agent, server = opencode.document(
        session(tmp_path, writes=False, also=(tmp_path / "lib",)), chosen, 10)
    assert doc["model"] == f"{provider}/deepseek-v4-1-flash" and doc["default_agent"] == agent
    assert doc["providers"][provider]["settings"]["baseURL"] == "http://x/v1"
    assert {"action": "provider.use", "resource": provider, "effect": "allow"} in doc["policies"]
    assert {"action": "provider.use", "resource": "*", "effect": "deny"} in doc["policies"]
    # The last rule that matches counts, and OpenCode has no model if this one is denied.
    integrations = [(p["resource"], p["effect"]) for p in doc["policies"] if p["action"] == "integration.use"]
    assert integrations == [("*", "deny"), (provider, "allow")]
    allowed = {(r["action"], r["resource"]) for r in doc["agents"][agent]["permissions"]}
    assert ("read", "*") in allowed and ("edit", "*") not in allowed
    assert ("external_directory", f"{(tmp_path / 'lib').resolve()}/*") in allowed
    assert any(r["action"].startswith("warden") and r["action"].endswith("_build") for r in doc["agents"][agent]["permissions"])
    assert doc["agents"][agent]["system"].endswith('"properties": {"ok": {"type": "boolean"}}}')
    assert "mcp" not in doc and "key" not in json.dumps(doc)

    doc, provider, agent, server = opencode.document(
        session(tmp_path, writes=True, server=("python3", "-c", "x")), chosen, 10)
    assert any(r["action"] == "edit" for r in doc["agents"][agent]["permissions"])
    mcp = doc["mcp"]["servers"][server]
    assert mcp["codemode"] is False and any(part.startswith("warden") for part in mcp["command"])
    assert {"action": "mcp.use", "resource": server, "effect": "allow"} in doc["policies"]


def test_sandbox_arguments(tmp_path):
    scratch = tmp_path / "scratch"
    (scratch / "etc" / "opencode").mkdir(parents=True)
    (tmp_path / "lib").mkdir()
    for writes, flag in ((True, "--bind"), (False, "--ro-bind")):
        args = sandbox.arguments(session(tmp_path, writes=writes, also=(tmp_path / "lib",), server=("x",)),
                                 scratch, ["opencode", "run"])
        at = args.index(str(tmp_path.resolve()))
        assert args[at - 1] == flag
        at = args.index(str((tmp_path / "lib").resolve()))
        assert args[at - 1] == flag
        assert "--chdir" in args and args[-3:] == ["--", "opencode", "run"]
    env = sandbox.environment({"PATH": "/bin", "SECRET": "no", "HOME": "/home/x"}, "tf_key")
    assert env["HOME"] == "/home/warden" and env["TINFOIL_API_KEY"] == "tf_key" and "SECRET" not in env


def test_relay(tmp_path):
    name, ready = "warden-relay-test-" + tmp_path.name[-8:], tmp_path / "ready"
    echo = "import sys\nfor line in sys.stdin:\n print(line, end='', flush=True)"
    code = f"import sys; sys.path.insert(0, {str(Path(__file__).resolve().parents[1])!r}); from warden.agent.relay import main; main()"
    process = subprocess.Popen([sys.executable, "-P", "-c", code, name, str(ready),
                                sys.executable, "-c", echo], start_new_session=True)
    try:
        until = time.time() + 10
        while not ready.exists() and time.time() < until:
            time.sleep(0.02)
        assert ready.exists()
        got = subprocess.run([sys.executable, "-P", "-c", relay.CLIENT, name],
                             input="hello\n", capture_output=True, text=True, timeout=10, check=True)
        assert got.stdout == "hello\n"
    finally:
        os.killpg(process.pid, 9)
        process.wait(timeout=5)


def test_relay_is_ours(monkeypatch):
    here, there = socket.socketpair()
    with here, there:
        assert relay.ours(here)
        monkeypatch.setattr(relay.os, "getuid", lambda: -5)
        assert not relay.ours(here)


def test_run(tmp_path):
    program = executable(tmp_path / "opencode", """#!/bin/sh
cat > task
env > environment
cat /etc/opencode/opencode.json > managed.json
printf '%s\n' '{"type":"step_start","part":{}}' '{"type":"text","part":{"text":"{\\"ok\\": true}"}}' \
  '{"type":"step_finish","part":{"cost":0.25}}'
""")
    key = tmp_path / "key"
    key.write_text("tf_key\n")
    chosen = settings(tmp_path, program)
    config = dataclasses.replace(CONFIG, state=tmp_path,
                                 agent=dataclasses.replace(CONFIG.agent, opencode=chosen, session_usd=10))
    log = tmp_path / "session.jsonl"
    got = opencode_run.run(config, session(tmp_path), log, 1.0)
    assert got.kind == "answered" and got.answer == {"ok": True} and got.cost_usd == pytest.approx(0.25)
    assert (tmp_path / "task").read_text() == "the task"
    env = (tmp_path / "environment").read_text()
    assert "TINFOIL_API_KEY=tf_key" in env and "HOME=/home/warden" in env
    managed = json.loads((tmp_path / "managed.json").read_text())
    assert managed["model"].startswith("tinfoil")
    assert "tf_key" not in (tmp_path / "managed.json").read_text()
    assert "ok" in log.read_text()


def test_run_with_relay(tmp_path):
    server = (sys.executable, "-P", "-c",
              "import sys\nfor line in sys.stdin:\n print(line, end='', flush=True)")
    program = executable(tmp_path / "opencode", """#!/usr/bin/env python3
import json, subprocess
doc = json.load(open('/etc/opencode/opencode.json'))
command = next(iter(doc['mcp']['servers'].values()))['command']
child = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
child.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}) + "\\n")
child.stdin.flush()
line = child.stdout.readline()
child.stdin.close()
child.wait()
open("received", "w").write(line)
print(json.dumps({"type": "step_start", "part": {}}))
print(json.dumps({"type": "text", "part": {"text": json.dumps({"ok": True})}}))
print(json.dumps({"type": "step_finish", "part": {"cost": 0.1}}))
""")
    key = tmp_path / "key"
    key.write_text("tf_key")
    chosen = settings(tmp_path, program)
    config = dataclasses.replace(CONFIG, state=tmp_path,
                                 agent=dataclasses.replace(CONFIG.agent, opencode=chosen, session_usd=10))
    got = opencode_run.run(config, session(tmp_path, server=server), tmp_path / "session.jsonl", 1.0)
    assert got.kind == "answered" and got.answer == {"ok": True}, (got, (tmp_path / "session.jsonl").read_text())
    assert json.loads((tmp_path / "received").read_text())["id"] == 1


def test_opencode_takes_over(tmp_path):
    claude = executable(tmp_path / "claude", '#!/bin/sh\ncat > /dev/null\n'
                                               'echo \'{"type":"result","is_error":true,"api_error_status":429,"total_cost_usd":0.5}\'\n')
    opencode_standin = executable(tmp_path / "opencode", """#!/bin/sh
cat > /dev/null
printf '%s\n' '{"type":"step_start","part":{}}' '{"type":"text","part":{"text":"{\\"ok\\": true}"}}' \
  '{"type":"step_finish","part":{"cost":0.25}}'
""")
    key = tmp_path / "key"
    key.write_text("tf_key")
    chosen = settings(tmp_path, opencode_standin)
    config = dataclasses.replace(CONFIG, state=tmp_path,
                                 agent=dataclasses.replace(CONFIG.agent, opencode=chosen, session_minutes=1))
    conn = open_store(tmp_path)
    (tmp_path / "half").write_text("a half-made change")
    fresh = dataclasses.replace(session(tmp_path), reset=(tmp_path / "half").unlink)
    got = run(conn, config, fresh, program=str(claude))
    assert not (tmp_path / "half").exists()
    assert got.kind == "answered" and got.answer == {"ok": True} and got.cost_usd == pytest.approx(0.75)
    rows = conn.execute("select * from sessions").fetchall()
    assert len(rows) == 1 and rows[0]["outcome"] == "answered"
    kinds = [r["kind"] for r in conn.execute("select kind from events order by id")]
    assert kinds.count("model_started") == kinds.count("model_ended") == 2
    assert "api_error_status" in (tmp_path / "sessions/1-developer.jsonl").read_text()


def test_cost_cap(tmp_path):
    program = executable(tmp_path / "opencode", """#!/bin/sh
cat > /dev/null
printf '%s\n' '{"type":"step_start","part":{}}' '{"type":"step_finish","part":{"cost":2.5}}'
""")
    key = tmp_path / "key"
    key.write_text("tf_key")
    chosen = settings(tmp_path, program)
    config = dataclasses.replace(CONFIG, state=tmp_path,
                                 agent=dataclasses.replace(CONFIG.agent, opencode=chosen, session_usd=1))
    got = opencode_run.run(config, session(tmp_path), tmp_path / "session.jsonl", 1.0)
    assert got.kind == "failed" and "exceeds" in got.detail and got.cost_usd == pytest.approx(2.5)


def test_missing_key(tmp_path):
    chosen = dataclasses.replace(settings(tmp_path), api_key_file=tmp_path / "missing")
    config = dataclasses.replace(CONFIG, state=tmp_path,
                                 agent=dataclasses.replace(CONFIG.agent, opencode=chosen))
    got = opencode_run.run(config, session(tmp_path), tmp_path / "session.jsonl", 1.0)
    assert got.kind == "failed" and "missing" in got.detail


def test_claude_takes_over(tmp_path):
    """Whatever keeps OpenCode from an answer. Claude's own answer is read, and not what OpenCode has printed."""
    log = '{"type":"result","is_error":false,"structured_output":{"ok":false}}'
    other = executable(tmp_path / "opencode", f"#!/bin/sh\ncat > /dev/null\necho '{log}'\n"
                       """printf '%s\n' '{"type":"step_start","part":{}}' '{"type":"step_finish","part":{"cost":0.25}}'\n""")
    (tmp_path / "key").write_text("tf_key")
    def claude(**more):
        message = json.dumps({"type": "result", "is_error": False, "total_cost_usd": 0.5} | more)
        return str(executable(tmp_path / "claude", f"#!/bin/sh\ncat > /dev/null\necho '{message}'\n"))
    config = dataclasses.replace(CONFIG, state=tmp_path, agent=dataclasses.replace(
        CONFIG.agent, session_minutes=1, opencode=settings(tmp_path, other, first=True)))
    conn = open_store(tmp_path)
    (tmp_path / "half").write_text("a half-made change")
    fresh = dataclasses.replace(session(tmp_path), reset=(tmp_path / "half").unlink)
    got = run(conn, config, fresh, program=claude(structured_output={"ok": True}))
    assert got.kind == "answered" and got.answer == {"ok": True} and got.cost_usd == pytest.approx(0.75)
    assert not (tmp_path / "half").exists()
    assert left(conn, config.agent, time.time() + 1) == pytest.approx(99.75)
    # A limit is not the job's fault, also if OpenCode has failed before it.
    got = run(conn, config, session(tmp_path), program=claude(is_error=True, api_error_status=429))
    assert got.kind == "limited" and "opencode:" in got.detail and "claude:" in got.detail
    got = run(conn, config, session(tmp_path), program=claude(is_error=True, result="broken"))
    assert got.kind == "failed"


def test_price_is_known(tmp_path):
    with pytest.raises(ValueError, match="no price"):
        opencode.document(session(tmp_path), dataclasses.replace(settings(tmp_path), model="another"), 1)
