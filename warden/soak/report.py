"""What a soak showed."""

import json
import re
import sqlite3
import time

from warden.campaign import unit as units
from warden.config import Config
from warden.rotation.lease import LIVE


def report(conn: sqlite3.Connection, config: Config, since: float) -> str:
    now = time.time()
    events = [(r["at"], r["kind"], json.loads(r["payload"])) for r in conn.execute(
        "select * from events where at >= ? order by id", (since,))]
    failed = {p["lease"]: (at, p["reason"]) for at, kind, p in events if kind == "lease_failed"}
    injected = [(at, p) for at, kind, p in events if kind == "injected"]
    good, lines = True, []
    for at, p in injected:
        if "lease" not in p:
            back = any(k == "daemon_started" and at <= t < at + 60 for t, k, _ in events)
            good &= back
            lines.append(f"  {p['action']}: {'came back' if back else 'DID NOT COME BACK'}")
            continue
        limit = (config.stall_seconds if p["action"] == "freeze" else 0) + 90
        seen = failed.get(p["lease"])
        ok = seen is not None and at <= seen[0] <= at + limit
        good &= ok
        lines.append(f"  {p['action']} lease {p['lease']}: " + (
            f"noticed after {seen[0] - at:.0f} s: {seen[1]}" if ok else "NOT NOTICED"))
    broken = {p.get("lease") for _, p in injected}
    other = {n: why for n, (_, why) in failed.items() if n not in broken}
    trouble = [(k, p) for _, k, p in events if k in ("tick_failed", "stop_failed", "injection_failed")]
    leases = conn.execute("select * from leases where coalesce(ended_at, ?) >= ?", (now, since)).fetchall()
    used = sum(min(l["ended_at"] or now, now) - max(l["started_at"], since) for l in leases)
    share = used / ((now - since) * len(config.cores))
    known = {l["unit"] for l in conn.execute(LIVE)}
    listed = units.systemctl(
        "list-units", "--plain", "--no-legend", "--state=active", f"{config.unit_prefix}-*.service")
    # The daemon's own unit has no numbers.
    ours = re.compile(rf"{re.escape(config.unit_prefix)}-\d+-\d+\.service")
    running = {name for line in listed.splitlines() if ours.fullmatch(name := line.split()[0])}
    verified = sum(k == "lease_verified" for _, k, _ in events)
    good &= not other and not (running - known) and share > 0.9 and bool(injected)
    return "\n".join([
        (f"{'PASS' if good else 'FAIL'}: {(now - since) / 3600:.2f} hours, {len(leases)} leases,"
         f" {verified} verified, cores leased {share:.0%} of the time"),
        f"{len(injected)} things broken on purpose", *lines,
        f"{len(other)} other failures", *(f"  lease {n}: {why}" for n, why in other.items()),
        f"{len(running - known)} units that the store does not know", *(f"  {u}" for u in running - known),
        f"{len(trouble)} hiccups", *(f"  {k} {p}" for k, p in trouble),
    ])
