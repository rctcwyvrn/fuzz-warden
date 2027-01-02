"""The servers of tools start as a session starts them. No stand-in for Claude Code does that, so nothing else would notice."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from warden.agent.process import kept
from warden.develop import session
from warden.report import report
from warden.summarize import summarize

EXAMPLE = Path(__file__).parent.parent / "example.toml"


@pytest.mark.parametrize("server, arguments, names", [
    (session.SERVER, (str(EXAMPLE), "workspace", "jsonaf", "main", "wardentest"), session.TOOLS),
    (report.SERVER, ("repository", "main", "home"), ("source", "check")),
    (summarize.SERVER, ("state",), ("query",)),
], ids=["develop", "report", "summarize"])
def test_server_starts(tmp_path, server, arguments, names):
    asked = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
             {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
    done = subprocess.run([sys.executable, "-P", "-c", server, *arguments], input="".join(json.dumps(a) + "\n" for a in asked),
                          capture_output=True, text=True, cwd=tmp_path, env=kept(), timeout=30)
    assert done.returncode == 0, done.stderr
    answers = [json.loads(line) for line in done.stdout.splitlines()]
    assert [tool["name"] for tool in answers[1]["result"]["tools"]] == list(names)
