"""systemd user units, by exact name."""

import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

PATIENCE = 30  # seconds, with a systemd that does not answer


@dataclass(frozen=True)
class Unit:
    active: bool
    main_pid: int
    result: str
    exit_status: int
    pids: frozenset[int]
    cpu_seconds: float


def systemctl(*args: str) -> str:
    return subprocess.run(
        ["systemctl", "--user", *args], check=True, capture_output=True, text=True, timeout=90
    ).stdout


def query(*args: str) -> str:
    """Only for questions, as it asks again: a switch to another NixOS breaks the connection for a moment."""
    until = time.time() + PATIENCE
    while True:
        try:
            return systemctl(*args)
        except subprocess.CalledProcessError:
            if time.time() >= until:
                raise
        time.sleep(1)


def show(name: str) -> Unit:
    """Also answers for a unit that does not exist: it is not active."""
    text = query("show", name, "-p",
                 "ActiveState,MainPID,Result,ExecMainStatus,ControlGroup,CPUUsageNSec")
    p = dict(line.split("=", 1) for line in text.splitlines() if "=" in line)
    pids = frozenset()
    if group := p.get("ControlGroup"):
        try:
            pids = frozenset(map(int, Path(f"/sys/fs/cgroup{group}/cgroup.procs").read_text().split()))
        except OSError:
            pass
    cpu = p.get("CPUUsageNSec", "")
    return Unit(
        active=p["ActiveState"] in ("active", "activating", "deactivating"),
        main_pid=int(p["MainPID"]), result=p["Result"], exit_status=int(p["ExecMainStatus"]),
        pids=pids, cpu_seconds=int(cpu) / 1e9 if cpu.isdigit() and int(cpu) < 2**63 else 0.0,
    )


def manager() -> str:
    """Differs after a reboot or a restart of the user's systemd, which end every unit."""
    return query("show", "-p", "UserspaceTimestampMonotonic").strip() + " " + Path(
        "/proc/sys/kernel/random/boot_id").read_text().strip()


def forget_failure(name: str) -> None:
    subprocess.run(["systemctl", "--user", "reset-failed", name],
                   check=False, capture_output=True, timeout=90)
