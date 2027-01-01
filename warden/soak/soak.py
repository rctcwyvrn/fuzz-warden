"""Breaks running fuzzers and restarts the daemon, for a day, and then reports."""

import random
import subprocess
import time

from warden.campaign import unit as units
from warden.config import Config
from warden.soak.report import report
from warden.store.events import record
from warden.store.schema import open_store


def inject(conn, config: Config, action: str, daemon_unit: str) -> bool:
    """False if there is nothing suitable to break now."""
    if action == "restart daemon":
        record(conn, "injected", action=action)
        units.systemctl("restart", daemon_unit)
        return True
    lease = conn.execute(
        # One that ends by itself first would prove nothing.
        "select id, unit from leases where state = 'running' and started_at > ?"
        " order by random() limit 1",
        (time.time() + margin(config) - config.lease_minutes * 60,)).fetchone()
    if lease is None:
        return False
    record(conn, "injected", action=action, lease=lease["id"])
    signal = {"kill": "SIGKILL", "freeze": "SIGSTOP"}[action]
    units.systemctl("kill", f"--signal={signal}", lease["unit"])
    return True


def margin(config: Config) -> float:
    """What the daemon needs at most to notice, in seconds."""
    return config.stall_seconds + 90


def soak(config: Config, hours: float, every_minutes: float, daemon_unit: str) -> None:
    conn, started = open_store(config.state), time.time()
    record(conn, "soak_started", hours=hours)
    end, following = started + hours * 3600, started + every_minutes * 60
    actions: list[str] = []
    while time.time() < end:
        if time.time() >= following and time.time() < end - margin(config):
            # Each once, in random order, before any comes again.
            actions = actions or random.sample(["kill", "freeze", "restart daemon"], 3)
            try:
                if inject(conn, config, actions[-1], daemon_unit):
                    actions.pop()
                    following = time.time() + every_minutes * 60
            except subprocess.SubprocessError as error:
                record(conn, "injection_failed", reason=str(error))
                following = time.time() + every_minutes * 60
        time.sleep(min(5, max(0.1, end - time.time())))
    text = report(conn, config, started)
    (config.state / "soak-report.txt").write_text(text + "\n")
    print(text)
    (config.state / "drain").touch()
