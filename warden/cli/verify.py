"""Starts every target of the latest builds once, until it is seen to work."""

import time

from warden.campaign import unit as units
from warden.config import Config
from warden.rotation.candidates import LATEST, Candidate, skipped
from warden.rotation.lease import LIVE, finish, start, watch
from warden.store.lock import only_daemon
from warden.store.schema import open_store


def verify(config: Config, packages: list[str], variant: str = "plain") -> bool:
    """Prints a line for each, and returns whether all work. Needs the state to itself."""
    with only_daemon(config.state) as alone:
        if not alone:
            raise SystemExit("a daemon uses this state directory")
        conn = open_store(config.state)
        if conn.execute(LIVE).fetchone():
            raise SystemExit("there are live leases; drain first")
        waiting = [t for t in conn.execute(LATEST).fetchall()
                   if t["package"] in (packages or config.packages)
                   and variant not in config.packages[t["package"]].without and not skipped(config, t)]
        if not waiting:
            raise SystemExit("nothing to verify; build first")
        good, keys = True, {}
        try:
            while waiting or keys:
                busy = {l["cpu"] for l in conn.execute(LIVE).fetchall()}
                for cpu in config.cores:
                    if cpu not in busy and waiting:
                        target = waiting.pop(0)
                        keys[start(conn, config, Candidate(target, variant, 0), cpu)] = target["key"]
                for lease in conn.execute(LIVE).fetchall():
                    watch(conn, config, lease, units.manager())
                for number in list(keys):
                    row = conn.execute("select * from leases where id = ?", (number,)).fetchone()
                    if row["state"] == "running":
                        finish(conn, config, number, "ended", "drained")
                        print(f"works   {keys.pop(number)}: {row['execs']} runs,"
                              f" {row['edges']} edges", flush=True)
                    elif row["state"] in ("failed", "ended"):
                        good = False
                        print(f"FAILED  {keys.pop(number)}: {row['reason']}", flush=True)
                time.sleep(2)
        finally:
            for lease in conn.execute(LIVE).fetchall():
                finish(conn, config, lease["id"], "ended", "drained")
        return good
