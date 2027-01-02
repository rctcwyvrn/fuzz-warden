"""One thing of a panel in full."""

import json
import sqlite3
import time

from warden.chat import talk
from warden.cli.jobs import in_full
from warden.config import Config
from warden.report.report import place
from warden.rotation.candidates import LATEST
from warden.rotation.lease import LIVE
from warden.tui import agent_page, banner
from warden.tui.text import clock, since
from warden.work.findings import listing

LEASES = 50


def target(conn: sqlite3.Connection, key: str) -> str:
    """Its latest leases, and how they ended."""
    t = next((t for t in conn.execute(LATEST) if t["key"] == key), None)
    if t is None:
        return "no longer in the latest build"
    parts = [f"{key}\n{t['location']}, harness {t['commit_id']}\n{t['store_path']}/bin/{t['fuzzer']}"]
    for l in conn.execute("select * from leases where target_id = ? order by id desc limit ?", (t["id"], LEASES)):
        took = since((l["ended_at"] or time.time()) - l["started_at"])
        found = f", {l['first_edges']} to {l['edges']} edges" if l["first_edges"] is not None else ""
        parts.append(f"{clock(l['started_at'])}  lease {l['id']}, {l['variant']}, core {l['cpu']}: {l['state']}, {took}{found}"
                     + (f"\n    {l['reason']}" if l["reason"] else ""))
    return "\n\n".join(parts)


def crash(conn: sqlite3.Connection, config: Config, number: int) -> str:
    g = conn.execute("select * from crash_groups where id = ?", (number,)).fetchone()
    if g is None:
        return "this group was joined with another"
    c = conn.execute("select count(*) n, min(found_at) first, max(found_at) last from crashes where group_id = ?", (number,)).fetchone()
    when = f", {clock(c['first'])} to {clock(c['last'])}" if c["n"] else ""
    inputs = sorted((config.state / "crashes" / str(number)).glob("*"))
    about = conn.execute("select id, verdict, title from findings where group_id = ? order by id", (number,)).fetchall()
    return "\n\n".join([
        f"{g['key']}\n{c['n']}× {g['kind']}{when}", g["error"],
        "# Findings\n\n" + ("\n".join(f"{f['id']}, {f['verdict']}: {f['title']}" for f in about) or "none yet"),
        "# Inputs\n\n" + ("\n".join(map(str, inputs)) or "none kept"),
        "# Functions of the library that it needs\n\n" + (g["functions"] or "none")])


def finding(conn: sqlite3.Connection, config: Config, number: int) -> str:
    text, kept = listing(conn, number), place(config, number)
    if (kept / "README.md").is_file():
        text += f"\n\n# Report: {kept}\n\n" + (kept / "README.md").read_text(errors="replace")
    return text


def event(conn: sqlite3.Connection, number: int) -> str:
    e = conn.execute("select * from events where id = ?", (number,)).fetchone()
    return "\n".join([f"{clock(e['at'])}  {e['kind']}", "", *(f"{k}: {v}" for k, v in json.loads(e["payload"]).items())])


def page(conn: sqlite3.Connection, config: Config, panel: str, item: int | str) -> str:
    """[item] is one of the panel's `ids`. "status" is the banner and "chat" the talk with the planner: no panels, with one page each."""
    match panel:
        case "cores":
            lease = next((l for l in conn.execute(LIVE) if l["cpu"] == item), None)
            return target(conn, lease["key"]) if lease else "this core runs no fuzzer: it is idle, or lent to the gate"
        case "agents":
            return agent_page.role(conn, config, item)
        case "models":
            return agent_page.model(conn, config, item)
        case "status":
            return banner.page(conn)
        case "chat":
            return talk.page(conn)
        case "targets":
            return target(conn, item)
        case "crashes":
            return crash(conn, config, item)
        case "jobs":
            return in_full(conn, item)
        case "findings":
            return finding(conn, config, item)
        case _:
            return event(conn, item)
