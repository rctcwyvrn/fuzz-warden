"""Stops exactly one unit."""

import contextlib
import os
import signal
import subprocess
import time
from pathlib import Path

from warden.campaign import unit as units
from warden.campaign.unit import show

PATIENCE = 20  # with afl-fuzz
NOT_LOADED = 5  # the exit status of systemctl if there is no such unit


def ask(unit: str) -> bool:
    """Interrupts afl-fuzz, which then writes its last stats. False if there is none."""
    asked = False
    for pid in show(unit).pids:
        with contextlib.suppress(OSError):
            if Path(f"/proc/{pid}/comm").read_text() == "afl-fuzz\n":
                os.kill(pid, signal.SIGINT)
                asked = True
    return asked


def stop(unit: str, prefix: str) -> None:
    """Waits until it has ended. Stopping one that is gone already is fine."""
    if not unit.startswith(f"{prefix}-") or not unit.endswith(".service") or "*" in unit:
        raise ValueError(f"not one of ours: {unit}")
    if ask(unit):
        until = time.time() + PATIENCE
        while show(unit).active and time.time() < until:
            time.sleep(0.1)
    until = time.time() + units.PATIENCE
    while subprocess.run(["systemctl", "--user", "stop", unit], check=False, capture_output=True,
                         timeout=90).returncode not in (0, NOT_LOADED) and time.time() < until:
        time.sleep(1)
