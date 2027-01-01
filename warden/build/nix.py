"""Runs nix, and again if it only got in its own way."""

import subprocess
import time

TRIES = 8


def nix(*args: object) -> subprocess.CompletedProcess[str]:
    for number in range(TRIES):
        done = subprocess.run(["nix", *map(str, args)], check=False, capture_output=True, text=True, errors="replace")
        if done.returncode == 0 or not ("SQLite database" in done.stderr and "is busy" in done.stderr):
            break
        time.sleep(0.5 * 2**number if number < 4 else 8)
    return done
