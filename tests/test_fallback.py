"""The Tinfoil fallback: config, schema, sandbox, relay and a session with stand-ins."""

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

from warden.agent import fallback, opencode, relay, sandbox, schema
from warden.agent.outcome import Outcome
from warden.agent.run import Session, run
from warden.config import Fallback, load
from warden.store.schema import open_store

CONFIG = load(Path(__file__).parent.parent / "janestreet.toml")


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


def test_should_fallback():
    failed, limited, answered = (Outcome(k, None, "") for k in ("failed", "limited", "answered"))
    assert fallback.should_fallback("explorer", failed)
    assert all(fallback.should_fallback(role, limited) for role in ("planner", "developer", "triage", "reporter"))
    # The model that wrote a change must not be the one that approves it.
    assert not any(fallback.should_fallback("reviewer", o) for o in (failed, limited, answered))
    assert not fallback.should_fallback("developer", failed)
    assert not fallback.should_fallback("explorer", answered)
    assert not fallback.should_fallback("planner", answered)


def test_fallback_config(tmp_path):
    text = (Path(__file__).parent.parent / "janestreet.toml").read_text()
    (tmp_path / "w.toml").write_text(text + '\n[agent.fallback]\nprogram = "opencode"\n'
                                        'base_url = "http://x/v1"\nmodel = "deepseek-v4-1-flash"\n'
                                        'api_key_file = "~/k"\n')
    got = load(tmp_path / "w.toml").agent.fallback
    assert got == Fallback("opencode", "http://x/v1", "deepseek-v4-1-flash", Path("~/k").expanduser())
    (tmp_path / "w.toml").write_text(text + '\n[agent.fallback]\nprogram = "opencode"\nbase_url = "x"\n'
                                        'model = "m"\napi_key_file = "k"\nextra = 1\n')
    with pytest.raises(TypeError):
        load(tmp_path / "w.toml")


def session(tmp_path, writes=True, tools=("build",), server=(), also=()):
    return Session("developer", tmp_path, "system prompt", "the task", {"type": "object", "required": ["ok"],
                   "properties": {"ok": {"type": "boolean"}}}, tools=tools, server=server, writes=writes, also=also)


def test_document(tmp_path):
    fallback_settings = Fallback("opencode", "http://x/v1", "deepseek-v4-1-flash", tmp_path / "key")
    (tmp_path / "lib").mkdir()
    doc, provider, agent, server = opencode.document(
        session(tmp_path, writes=False, also=(tmp_path / "lib",)), fallback_settings, 10)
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
        session(tmp_path, writes=True, server=("python3", "-c", "x")), fallback_settings, 10)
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


def test_fallback_run(tmp_path):
    program = executable(tmp_path / "opencode", """#!/bin/sh
cat > task
env > environment
cat /etc/opencode/opencode.json > managed.json
printf '%s\n' '{"type":"step_start","part":{}}' '{"type":"text","part":{"text":"{\\"ok\\": true}"}}' \
  '{"type":"step_finish","part":{"cost":0.25}}'
""")
    key = tmp_path / "key"
    key.write_text("tf_key\n")
    fallback_settings = Fallback(str(program), "http://x/v1", "deepseek-v4-1-flash", key)
    config = dataclasses.replace(CONFIG, state=tmp_path,
                                 agent=dataclasses.replace(CONFIG.agent, fallback=fallback_settings, session_usd=10))
    log = tmp_path / "session.jsonl"
    got = fallback.run(config, session(tmp_path), log, 1.0)
    assert got.kind == "answered" and got.answer == {"ok": True} and got.cost_usd == pytest.approx(0.25)
    assert (tmp_path / "task").read_text() == "the task"
    env = (tmp_path / "environment").read_text()
    assert "TINFOIL_API_KEY=tf_key" in env and "HOME=/home/warden" in env
    managed = json.loads((tmp_path / "managed.json").read_text())
    assert managed["model"].startswith("tinfoil")
    assert "tf_key" not in (tmp_path / "managed.json").read_text()
    assert "ok" in log.read_text()


def test_fallback_relay(tmp_path):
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
    fallback_settings = Fallback(str(program), "http://x/v1", "deepseek-v4-1-flash", key)
    config = dataclasses.replace(CONFIG, state=tmp_path,
                                 agent=dataclasses.replace(CONFIG.agent, fallback=fallback_settings, session_usd=10))
    got = fallback.run(config, session(tmp_path, server=server), tmp_path / "session.jsonl", 1.0)
    assert got.kind == "answered" and got.answer == {"ok": True}, (got, (tmp_path / "session.jsonl").read_text())
    assert json.loads((tmp_path / "received").read_text())["id"] == 1


def test_run_falls_back(tmp_path):
    claude = executable(tmp_path / "claude", '#!/bin/sh\ncat > /dev/null\n'
                                               'echo \'{"type":"result","is_error":true,"api_error_status":429,"total_cost_usd":0.5}\'\n')
    opencode_standin = executable(tmp_path / "opencode", """#!/bin/sh
cat > /dev/null
printf '%s\n' '{"type":"step_start","part":{}}' '{"type":"text","part":{"text":"{\\"ok\\": true}"}}' \
  '{"type":"step_finish","part":{"cost":0.25}}'
""")
    key = tmp_path / "key"
    key.write_text("tf_key")
    fallback_settings = Fallback(str(opencode_standin), "http://x/v1", "deepseek-v4-1-flash", key)
    config = dataclasses.replace(CONFIG, state=tmp_path,
                                 agent=dataclasses.replace(CONFIG.agent, fallback=fallback_settings, session_minutes=1))
    conn = open_store(tmp_path)
    (tmp_path / "half").write_text("a half-made change")
    fresh = dataclasses.replace(session(tmp_path), reset=(tmp_path / "half").unlink)
    got = run(conn, config, fresh, program=str(claude))
    assert not (tmp_path / "half").exists()
    assert got.kind == "answered" and got.answer == {"ok": True} and got.cost_usd == pytest.approx(0.75)
    rows = conn.execute("select * from sessions").fetchall()
    assert len(rows) == 1 and rows[0]["outcome"] == "answered"
    kinds = [r["kind"] for r in conn.execute("select kind from events order by id")]
    assert kinds.count("fallback_started") == 1 and kinds.count("fallback_ended") == 1
    assert "api_error_status" in (tmp_path / "sessions/1-developer.jsonl").read_text()


def test_fallback_cost_cap(tmp_path):
    program = executable(tmp_path / "opencode", """#!/bin/sh
cat > /dev/null
printf '%s\n' '{"type":"step_start","part":{}}' '{"type":"step_finish","part":{"cost":2.5}}'
""")
    key = tmp_path / "key"
    key.write_text("tf_key")
    fallback_settings = Fallback(str(program), "http://x/v1", "deepseek-v4-1-flash", key)
    config = dataclasses.replace(CONFIG, state=tmp_path,
                                 agent=dataclasses.replace(CONFIG.agent, fallback=fallback_settings, session_usd=1))
    got = fallback.run(config, session(tmp_path), tmp_path / "session.jsonl", 1.0)
    assert got.kind == "failed" and "exceeds" in got.detail and got.cost_usd == pytest.approx(2.5)


def test_fallback_missing_key(tmp_path):
    fallback_settings = Fallback("opencode", "http://x/v1", "deepseek-v4-1-flash", tmp_path / "missing")
    config = dataclasses.replace(CONFIG, state=tmp_path,
                                 agent=dataclasses.replace(CONFIG.agent, fallback=fallback_settings))
    got = fallback.run(config, session(tmp_path), tmp_path / "session.jsonl", 1.0)
    assert got.kind == "failed" and "missing" in got.detail
