"""Runs what an agent wrote where it can do no harm."""

from collections.abc import Sequence
from pathlib import Path


def sandbox(command: Sequence[str | Path], writes: Path, reads: Sequence[Path] = ()) -> list[str]:
    """The same command, with nothing but the nix store, one directory, and what it may read."""
    home = str(writes.resolve())
    shown = [part for path in reads for part in ("--ro-bind", str(path.resolve()), str(path.resolve()))]
    return [
        "bwrap", "--unshare-net", "--unshare-ipc", "--unshare-uts", "--die-with-parent", "--new-session", "--cap-drop", "ALL",
        "--ro-bind", "/nix/store", "/nix/store", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
        *shown, "--bind", home, home, "--chdir", home, "--setenv", "HOME", "/nonexistent",
        "--", *map(str, command)]
