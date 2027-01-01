"""The command line of a headless session."""

import json
from collections.abc import Sequence
from pathlib import Path

from warden.config import Agent

READ = ("Read", "Glob", "Grep")
WRITE = ("Edit", "Write")


def command(agent: Agent, *, system: Path, servers: Path, schema: dict, tools: Sequence[str],
            writes: bool, also: Sequence[Path] = (), program: str = "claude") -> list[str]:
    """[tools] are names of the server "warden"."""
    files = READ + (WRITE if writes else ())
    return [
        program, "--print", "--restricted", "--setting-sources", "", "--disable-slash-commands", "--no-chrome",
        "--strict-mcp-config", "--mcp-config", str(servers),
        *(part for path in also for part in ("--add-dir", str(path))),
        "--tools", ",".join(files),
        "--allowed-tools", ",".join([*files, *(f"mcp__warden__{name}" for name in tools)]),
        "--permission-mode", "dontAsk",
        "--model", agent.model, "--max-budget-usd", str(agent.session_usd),
        "--system-prompt-file", str(system), "--json-schema", json.dumps(schema),
        "--output-format", "stream-json", "--verbose", "--no-session-persistence",
    ]
