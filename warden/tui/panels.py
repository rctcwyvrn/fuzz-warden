"""What each panel says: a title, and a line for each thing."""

from collections.abc import Callable

from warden.tui import agent_panels
from warden.tui.cores import Core
from warden.tui.snapshot import Snapshot
from warden.tui.spark import spark
from warden.tui.text import Line, apart, clock, short, since

STATES = {"running": "good", "starting": "warn", "ending": "warn", "unknown": "warn", "DEAD": "bad", "idle": "dim", "lent": "accent",
          "waiting": "accent", "done": "dim", "shelved": "warn"}


def core(c: Core, now: float, width: int) -> Line:
    head = ((f"{c.cpu:3} ", "accent"), (f"{c.state:9}", STATES.get(c.state, "")))
    if c.lease is None:
        return head
    # The name of the target matters more than the graphs, and these more than long words.
    graph, wide = max(0, min(30, (width - 120) // 2)), width >= 120
    stats = c.stats or {}
    found = [(f"{stats.get(key, '-'):>3} {name if wide else name[0]} ", style if stats.get(key, "0") != "0" else "dim")
             for key, name, style in (("saved_crashes", "crashes", "bad"), ("saved_hangs", "hangs", "warn"))]
    right = ((spark(list(c.rates), graph, floor=0), "good"), (f" {'-' if c.rate is None else short(c.rate):>6}/s  ", ""),
             (spark(list(c.edges), graph), "accent"), (f" {c.edges[-1] if c.edges else '-':>6} edges ", ""),
             *found, (f"{stats.get('stability', '-'):>7}" if wide else "", "dim"))
    return apart((*head, (f"{since(now - c.lease['started_at']):>4}  ", "dim"), (c.lease["key"], ""),
                  (f" [{c.lease['variant']}]", "dim")), right, width)


def cores(s: Snapshot, now: float, width: int) -> list[Line]:
    return [core(c, now, width) for c in s.cores]


def targets(s: Snapshot, now: float, width: int) -> list[Line]:
    lines = []
    for t in s.targets:
        mark = ("● ", "good") if t.live else ("✗ ", "bad") if t.quarantined or t.unfit else ("  ", "")
        notes = ([("skipped ", "dim")] if t.skipped else []) + ([("build it again ", "bad")] if t.unfit else []) + (
            [(f"quarantined: {', '.join(t.quarantined)} ", "bad")] if t.quarantined else []) + (
            [(f"{t.failed} failed ", "warn")] if t.failed else [])
        lines.append(apart((mark, (t.key, "dim" if t.skipped else "")),
                           (*notes, (f"{t.edges:6} edges {t.cpu_hours:6.1f} h", "dim")), width))
    return lines


def crashes(s: Snapshot, now: float, width: int) -> list[Line]:
    return [apart(((f"{g['id']:4} ", "dim"), (f"{g['n']}× {g['kind']} ", "warn" if g["kind"] == "hang" else "bad"),
                   (f"{g['key']} ", "accent"), (g["error"], "")), ((since(now - g["last"]), "dim"),), width)
            for g in s.groups]


def jobs(s: Snapshot, now: float, width: int) -> list[Line]:
    lines = []
    for j in s.jobs:
        came = f"{j['tries']} tried" if j["tries"] else ""
        if j["state"] == "running" and j["begun"]:
            came = since(now - j["begun"])
        lines.append(apart(((f"{j['id']:4} ", "dim"), (f"{j['state']:8}", STATES[j["state"]]), (f"{j['kind']:8} ", "dim"),
                            (f"{j['package']} ", "accent"), (j["subject"], "")), ((came, "dim"),), width))
    return lines


def findings(s: Snapshot, now: float, width: int) -> list[Line]:
    styles = {"library": "bad", "harness": "warn", "known": "dim"}
    return [apart(((f"{f['id']:4} ", "dim"), (f"{f['verdict']:8}", styles[f["verdict"]]), (f"{f['package']} ", "accent"),
                   (f["title"], "")), ((since(now - f["at"]), "dim"),), width) for f in s.findings]


def events(s: Snapshot, now: float, width: int) -> list[Line]:
    return [((f"{clock(e['at'])} ", "dim"), (e["kind"], "bad" if "failed" in e["kind"] else "accent"),
             (" " + " ".join(f"{k}={v}" for k, v in e.items() if k not in ("event", "at", "kind")), "")) for e in s.events]


def agents(s: Snapshot, now: float, width: int) -> list[Line]:
    return agent_panels.roles(s.agents, now, width)


def models(s: Snapshot, now: float, width: int) -> list[Line]:
    return agent_panels.models(s.agents, now, width)


PANELS: dict[str, Callable[[Snapshot, float, int], list[Line]]] = {
    "cores": cores, "agents": agents, "models": models, "targets": targets, "crashes": crashes, "jobs": jobs,
    "findings": findings, "events": events}
NAMES = tuple(PANELS)


def present(s: Snapshot) -> tuple[str, ...]:
    """Without the panels of the agents if the settings have none."""
    return tuple(name for name in NAMES if s.agents or name not in ("agents", "models"))


def ids(s: Snapshot, name: str) -> list[int | str]:
    """What stays the same about each line of a panel while others come and go."""
    match name:
        case "cores":
            return [c.cpu for c in s.cores]
        case "agents" | "models":
            return [each.name for each in (getattr(s.agents, "roles" if name == "agents" else name) if s.agents else ())]
        case "targets":
            return [t.key for t in s.targets]
        case "events":
            return [e["event"] for e in s.events]
        case _:
            return [row["id"] for row in (s.groups if name == "crashes" else getattr(s, name))]
