"""Who holds a lock of `store/lock.py`. Trying to take it instead could keep a daemon that just starts from it."""

import contextlib
from pathlib import Path


def _has_open(pid: int, path: Path) -> bool:
    try:
        open_now = list(Path(f"/proc/{pid}/fd").iterdir())
    except OSError:  # It has ended, or is not ours.
        return False
    for fd in open_now:
        with contextlib.suppress(OSError):  # Closed since. The others still count.
            if fd.readlink() == path:
                return True
    return False


def holder(path: Path) -> int | None:
    """The process, or None if the lock is free."""
    try:
        path = path.resolve(strict=True)
        inode = str(path.stat().st_ino)
    except FileNotFoundError:
        return None
    for line in Path("/proc/locks").read_text().splitlines():
        # NUMBER: FLOCK ADVISORY WRITE PID MAJOR:MINOR:INODE START END. Some file systems show another device than stat.
        fields = line.split()
        if fields[1] == "FLOCK" and fields[5].rpartition(":")[2] == inode and _has_open(int(fields[4]), path):
            return int(fields[4])
    return None


def unit_of(pid: int) -> str:
    """The systemd unit that it runs in, or the empty string."""
    try:
        return Path(f"/proc/{pid}/cgroup").read_text().strip().rpartition("/")[2]
    except OSError:
        return ""
