"""A session can see how much of its time is used."""

import dataclasses
import io
import json
import sys
import time
from pathlib import Path

from warden.agent import claude_run, opencode_run
from warden.agent.clock import VARIABLE, rule, started, used
from warden.agent.model import Model, Price
from warden.agent.process import kept
from warden.agent.run import Session
from warden.agent.serve import Tool, serve
from warden.config import load

CONFIG = load(Path(__file__).parent.parent / "example.toml")


def minutes_of(text):
    began, minutes = map(float, text.split())
    assert abs(time.time() - began) < 30
    return minutes


def test_used():
    assert used({}) == ""
    assert used({VARIABLE: f"{time.time() - 23.5 * 60} 60"}) == "\n\n[23 of 60 minutes used]"
    assert "0 of 0.5 minutes" in used(started(0.5))
    assert "tools return" in rule(60, True) and "tools return" not in rule(60, False)


def test_replies_say_the_time(monkeypatch):
    monkeypatch.setenv(VARIABLE, f"{time.time() - 600} 60")
    asked = [{"id": n, "method": "tools/call", "params": {"name": "half", "arguments": {"of": of}}} for n, of in enumerate((8, 0))]
    out = io.StringIO()
    serve([Tool("half", "", {"of": {}}, lambda of: str(8 // of))], io.StringIO("\n".join(map(json.dumps, asked))), out)
    replies = [json.loads(line)["result"] for line in out.getvalue().splitlines()]
    assert [r["isError"] for r in replies] == [False, True]
    assert all(r["content"][0]["text"].endswith("\n\n[10 of 60 minutes used]") for r in replies)


def test_servers_get_the_clock(tmp_path, monkeypatch):
    session = Session("developer", tmp_path, "", "", {}, server=(sys.executable, "-c", ""))
    program = tmp_path / "claude"
    program.write_text('#!/bin/sh\nwhile [ "$1" != --mcp-config ]; do shift; done\ncp "$2" servers\n')
    program.chmod(0o755)
    claude_run.run(dataclasses.replace(CONFIG.agent.models["claude"], program=str(program)), session, tmp_path / "log", 7, 1)
    server = json.loads((tmp_path / "servers").read_text())["mcpServers"]["warden"]
    assert server["command"] == sys.executable and minutes_of(server["env"][VARIABLE]) == 7
    given = []

    def relay(session, scratch, name, environment, log):
        given.append(environment)
        raise OSError("enough")

    monkeypatch.setattr(opencode_run, "_start_relay", relay)
    model = Model("opencode", "sh", "m", "http://x/v1", None, Price(1, 1, 1), 5)
    assert "enough" in opencode_run.run(model, session, tmp_path / "log", 9, 1).detail
    assert minutes_of(given[0][VARIABLE]) == 9 and kept().items() <= given[0].items()
