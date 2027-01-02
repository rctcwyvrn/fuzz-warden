"""Runs one session on Claude Code."""

import json
import os
import signal
import subprocess
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

from warden.agent.clock import started
from warden.agent.command import command
from warden.agent.model import Model
from warden.agent.outcome import Outcome, outcome
from warden.agent.process import die_with_parent, kept

if TYPE_CHECKING:
    from warden.agent.run import Session


def environment(model: Model, minutes: float) -> dict[str, str]:
    # Builds and fuzzing take minutes, and the session's own limit still holds.
    given = kept() | {"MCP_TOOL_TIMEOUT": str(int(minutes * 60_000))}
    if model.api_key_file:
        key = model.api_key_file.read_text().strip()
        if not key:
            raise ValueError(f"the API key file {model.api_key_file} is empty")
        given["ANTHROPIC_API_KEY"] = key
    if model.base_url:
        given["ANTHROPIC_BASE_URL"] = model.base_url
    return given


def run(model: Model, session: "Session", log: Path, minutes: float, usd: float) -> Outcome:
    """Never raises for its own failures."""
    try:
        with tempfile.TemporaryDirectory(dir=log.parent) as scratch:
            system, servers = Path(scratch) / "system", Path(scratch) / "servers"
            system.write_text(session.system)
            served = {"warden": {"command": session.server[0], "args": list(session.server[1:]),
                                 "env": started(minutes)}} if session.server else {}
            servers.write_text(json.dumps({"mcpServers": served}))
            args = command(model, usd, system=system, servers=servers, schema=session.schema,
                           tools=session.tools, writes=session.writes, also=session.also)
            before = log.stat().st_size if log.exists() else 0  # what the other model said
            with log.open("a") as out:
                process = subprocess.Popen(args, cwd=session.directory, env=environment(model, minutes), stdin=subprocess.PIPE,
                                           stdout=out, stderr=subprocess.STDOUT, text=True, start_new_session=True,
                                           preexec_fn=die_with_parent)  # noqa: PLW1509  One thread.
                try:
                    process.communicate(session.task, timeout=minutes * 60)
                    return outcome(log.read_bytes()[before:].decode(errors="replace"), process.returncode)
                except subprocess.TimeoutExpired:
                    return Outcome("failed", None, f"not done after {minutes:g} minutes")
                finally:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
    except (OSError, ValueError) as error:
        return Outcome("failed", None, f"{type(error).__name__}: {error}")
