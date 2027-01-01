"""Stops exactly one unit."""

import subprocess


def stop(unit: str, prefix: str) -> None:
    """Waits until it has ended. Stopping one that is gone already is fine."""
    if not unit.startswith(f"{prefix}-") or not unit.endswith(".service") or "*" in unit:
        raise ValueError(f"not one of ours: {unit}")
    subprocess.run(["systemctl", "--user", "stop", unit], check=False, capture_output=True, timeout=90)
