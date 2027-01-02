"""The unit files of the daemon and the agents."""

import shlex
from pathlib import Path

from warden.agent.apart import LOCK
from warden.config import Config

ROOT = Path(__file__).resolve().parents[2]
LOCKS = {"daemon": "lock", "agent": LOCK, "summarize": "summary.lock"}  # by the command that the service runs


def name(config: Config, which: str) -> str:
    return f"{config.unit_prefix}-{which}.service"


def quoted(argument: str) -> str:
    """For ExecStart, where systemd replaces % and $."""
    return '"' + argument.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%").replace("$", "$$") + '"'


def text(which: str, settings: Path, nix_shell: str, root: Path = ROOT) -> str:
    """[settings] and [root] are absolute."""
    command = f"exec python -m warden --config {shlex.quote(str(settings))} {which}"
    arguments = [nix_shell, str(root / "shell.nix"), "--run", command]
    return f"""# Written by `warden service install {which}`.
[Unit]
Description=fuzz-warden: {which} for {str(settings).replace("%", "%%")}

[Service]
WorkingDirectory={str(root).replace("%", "%%")}
ExecStart={" ".join(map(quoted, arguments))}
Restart=on-failure
RestartSec=30

[Install]
WantedBy=default.target
"""
