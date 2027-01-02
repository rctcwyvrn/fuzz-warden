"""The command line of a headless session."""

import json
from collections.abc import Sequence
from pathlib import Path

from warden.agent.model import Model

READ = ("Read", "Glob", "Grep")
WRITE = ("Edit", "Write")


def command(model: Model, usd: float, *, system: Path, servers: Path, schema: dict, tools: Sequence[str],
            writes: bool, also: Sequence[Path] = ()) -> list[str]:
    """[tools] are names of the server "warden"."""
    files = READ + (WRITE if writes else ())
    return [
        model.program, "--print", "--restricted", "--setting-sources", "", "--disable-slash-commands", "--no-chrome",
        "--strict-mcp-config", "--mcp-config", str(servers),
        *(part for path in also for part in ("--add-dir", str(path))),
        "--tools", ",".join(files),
        "--allowed-tools", ",".join([*files, *(f"mcp__warden__{name}" for name in tools)]),
        "--permission-mode", "dontAsk",
        "--model", model.model, "--max-budget-usd", str(usd),
        "--system-prompt-file", str(system), "--json-schema", json.dumps(schema),
        "--output-format", "stream-json", "--verbose", "--no-session-persistence",
    ]
