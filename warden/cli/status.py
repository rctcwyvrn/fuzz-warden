"""What runs. Measured now, not read from the store."""

import time

from warden.campaign.observe import observe
from warden.cli.crashes import listing
from warden.config import Config
from warden.rotation.borrow import away
from warden.rotation.candidates import LATEST, abilities, quarantined, skipped
from warden.rotation.lease import LIVE, directory
from warden.store.events import recent
from warden.store.schema import open_store


def status(config: Config) -> str:
    conn, now, lines = open_store(config.state), time.time(), []
    leases = conn.execute(LIVE).fetchall()
    lines.append(f"{len(leases)} of {len(config.cores)} cores leased"
                 + (f", {len(gone)} lent to the gate" if (gone := away(config)) else ""))
    for l in leases:
        home = directory(config, l["store_path"], l["key"])
        seen = observe(l["unit"], home / "out" / l["variant"] / "fuzzer_stats")
        s = seen.stats
        what = (f"{s['execs_done']} runs, {s['edges_found']} edges, {s['saved_crashes']} crashes,"
                f" {s['saved_hangs']} hangs, stability {s['stability']}"
                if s else "no stats of its own yet")
        alive = l["state"] if seen.unit.active else "DEAD"
        lines.append(f"  core {l['cpu']:2} {alive:8} {(now - l['started_at']) / 60:5.0f} min"
                     f"  {l['key']} [{l['variant']}] {l['commit_id'][:8]}: {what}")
    lines.append("\ntargets")
    latest = conn.execute(LATEST).fetchall()
    for t in latest:
        past = conn.execute(
            "select count(*) n, coalesce(sum(cpu_seconds), 0) s, coalesce(sum(state = 'failed'), 0) f"
            " from leases where target_id = ?", (t["id"],)).fetchone()
        out = [v for v in config.variants if quarantined(conn, t["id"], v, config.max_failures)]
        lines.append(f"  {t['key']}: {past['n']} leases, {past['f']} failed,"
                     f" {past['s'] / 3600:.1f} CPU-hours" + (f", QUARANTINED {out}" if out else "")
                     + (", SKIPPED by the settings" if skipped(config, t) else "")
                     + (", NOT RUN: its build has no manifest, build it again" if abilities(t) is None else ""))
    built, keys = {t["package"] for t in latest}, {t["key"] for t in latest}
    lines += [f"  {name}/{target}: to be skipped, but THERE IS NO SUCH TARGET" for name, package in config.packages.items()
              for target in package.skip if name in built and f"{name}/{target}" not in keys]
    lines.append("\ncrash groups, as of the last `crashes`")
    lines.append(listing(conn))
    lines.append("\nlatest events")
    for e in recent(conn, 10):
        when = time.strftime("%m-%d %H:%M:%S", time.localtime(e.pop("at")))
        lines.append(f"  {when} {e.pop('kind')} " + " ".join(f"{k}={v}" for k, v in e.items()))
    return "\n".join(lines)
