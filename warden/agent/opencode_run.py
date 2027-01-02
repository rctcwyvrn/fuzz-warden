"""Runs one session on Tinfoil through OpenCode."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import TYPE_CHECKING

from warden.agent import opencode, sandbox, watch
from warden.agent.outcome import Outcome
from warden.config import Config

if TYPE_CHECKING:
    from warden.agent.run import Session

ROOT = Path(__file__).resolve().parents[2]
RELAY = f"import sys; sys.path.insert(0, {str(ROOT)!r}); from warden.agent.relay import main; main()"


def _start_relay(session: "Session", scratch: Path, name: str, base: dict[str, str],
                 log: Path) -> subprocess.Popen:
    from warden.agent.run import die_with_parent

    stderr = log.open("ab")
    try:
        process = subprocess.Popen(
            [sys.executable, "-P", "-c", RELAY, name, str(scratch / "relay-ready"), *session.server],
            cwd=session.directory, env=base, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=stderr,
            start_new_session=True, preexec_fn=die_with_parent)  # noqa: PLW1509  Warden has one thread.
    finally:
        stderr.close()
    until = time.monotonic() + 10
    while not (scratch / "relay-ready").exists():
        if process.poll() is not None:
            raise OSError(f"the MCP relay exited with status {process.returncode}")
        if time.monotonic() > until:
            raise OSError("the MCP relay did not start")
        time.sleep(0.02)
    return process


def run(config: Config, session: "Session", log: Path, minutes: float) -> Outcome:
    """One session, from the key file to the checked answer. Never raises for its own failures."""
    from warden.agent.run import KEPT

    settings, relay = config.agent.opencode, None
    try:
        key = settings.api_key_file.read_text().strip()
        if not key:
            raise ValueError(f"the API key file {settings.api_key_file} is empty")
        program = shutil.which(settings.program)
        if program is None:
            raise OSError(f"cannot find {settings.program}")
        base = {name: os.environ[name] for name in KEPT if name in os.environ}
        with tempfile.TemporaryDirectory(dir=log.parent) as scratch_name:
            scratch = Path(scratch_name)
            (scratch / "home").mkdir(mode=0o700)
            managed = scratch / "etc" / "opencode"
            managed.mkdir(parents=True, mode=0o700)
            document, provider, agent, server = opencode.document(session, settings, minutes)
            config_path = managed / "opencode.json"
            config_path.write_text(json.dumps(document))
            os.chmod(config_path, 0o600)
            try:
                if session.server:
                    relay = _start_relay(session, scratch, server, base, log)
                command = sandbox.arguments(session, scratch, opencode.arguments(program, settings, provider, agent))
                environment = sandbox.environment(base, key)
                return watch.watch(config, session, command, environment, log, minutes)
            finally:
                watch.stop(relay)
    except (OSError, ValueError) as error:
        return Outcome("failed", None, f"{type(error).__name__}: {error}")
