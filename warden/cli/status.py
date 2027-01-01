"""What runs. Measured now, not read from the store."""

import time

from warden.campaign.observe import observe
from warden.cli.crashes import listing
from warden.config import Config
from warden.rotation.candidates import LATEST, quarantined
from warden.rotation.lease import LIVE, directory
from warden.store.events import recent
from warden.store.schema import open_store


def status(config: Config) -> str:
    conn, now, lines = open_store(config.state), time.time(), []
    leases = conn.execute(LIVE).fetchall()
    lines.append(f"{len(leases)} of {len(config.cores)} cores leased")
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
    for t in conn.execute(LATEST).fetchall():
        past = conn.execute(
            "select count(*) n, coalesce(sum(cpu_seconds), 0) s, coalesce(sum(state = 'failed'), 0) f"
            " from leases where target_id = ?", (t["id"],)).fetchone()
        out = [v for v in config.variants if quarantined(conn, t["id"], v, config.max_failures)]
        lines.append(f"  {t['key']}: {past['n']} leases, {past['f']} failed,"
                     f" {past['s'] / 3600:.1f} CPU-hours" + (f", QUARANTINED {out}" if out else ""))
    lines.append("\ncrash groups, as of the last `crashes`")
    lines.append(listing(conn))
    lines.append("\nlatest events")
    for e in recent(conn, 10):
        when = time.strftime("%m-%d %H:%M:%S", time.localtime(e.pop("at")))
        lines.append(f"  {when} {e.pop('kind')} " + " ".join(f"{k}={v}" for k, v in e.items()))
    return "\n".join(lines)
