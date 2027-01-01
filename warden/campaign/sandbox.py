"""Runs what an agent wrote where it can do no harm."""

from collections.abc import Sequence
from pathlib import Path


def sandbox(command: Sequence[str | Path], writes: Path) -> list[str]:
    """The same command, with nothing but the nix store and one directory."""
    home = str(writes.resolve())
    return [
        "bwrap", "--unshare-net", "--unshare-ipc", "--unshare-uts", "--die-with-parent", "--new-session", "--cap-drop", "ALL",
        "--ro-bind", "/nix/store", "/nix/store", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
        "--bind", home, home, "--chdir", home, "--setenv", "HOME", "/nonexistent",
        "--", *map(str, command)]
