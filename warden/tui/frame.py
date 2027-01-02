"""Draws the whole screen, as lines of styled text."""

from warden.tui import banner
from warden.tui.agent_panels import note
from warden.tui.chat import KEYS as CHAT_KEYS
from warden.tui.chat import chat
from warden.tui.layout import WIDE, Box, layout, small, spare
from warden.tui.panels import NAMES, PANELS
from warden.tui.sheet import sheet
from warden.tui.snapshot import Snapshot
from warden.tui.text import Line, apart, fit, short, since
from warden.tui.view import CHAT, View

QUIET = 60  # seconds without a word from the daemon, while there are leases
LOW = 12  # rows of a screen that has none to give away
LATE = 20  # seconds after which a snapshot is called old
KEYS = " tab/1-8 panel  j/k move  g/G ends  enter open  c chat  s status  z zoom  r refresh  q quit"
PAGE_KEYS = " j/k scroll  space/pgup page  g/G ends  esc back"


def above(s: Snapshot, now: float, width: int, height: int) -> list[Line]:
    """The banner. All of it only if every panel still fits below, and otherwise its headline."""
    if height < LOW:
        return []
    return banner.lines(s.banner, now, width, max(1, spare(height, s.agents is not None) if width >= WIDE else 1))


def places(s: Snapshot, view: View, width: int, height: int) -> dict[str, Box]:
    alone = view.zoomed or small(width, height, s.agents is not None)
    rows = len(above(s, s.at, width, height))
    boxes = layout(width, height - rows, len(s.cores), s.agents is not None, view.focus if alone else None)
    return {name: box._replace(y=box.y + rows) for name, box in boxes.items()}


def header(s: Snapshot, now: float, error: str, width: int) -> Line:
    leased = sum(c.lease is not None for c in s.cores)
    parts = [(" fuzz-warden ", "title"), (f" {leased}/{len(s.cores)} cores", ""),
             (f"  {short(sum(c.rate or 0 for c in s.cores))}/s", "good"), (f"  {s.cpu_hours:.0f} CPU-hours", "")]
    if s.draining:
        parts.append(("  DRAINING" if leased else "  DRAINED", "warn"))
    if s.sessions:
        lost = s.agents and s.agents.loop != "agent"
        parts.append((("  left open: " if lost else "  agents: ")
                      + ", ".join(f"{a['role']} {since(now - a['started_at'])}" for a in s.sessions), "bad" if lost else "accent"))
    if s.usd:
        parts.append((f"  ${s.usd:.2f} in 24 h", ""))
    if error or now - s.at > LATE:
        return apart(tuple(parts), ((f"{since(now - s.at)} old {error[:60]} ", "bad"),), width)
    quiet = s.heard is None or now - s.heard > QUIET
    heard = "never heard of the daemon" if s.heard is None else f"daemon heard {since(now - s.heard)} ago"
    return apart(tuple(parts), ((heard + " ", "bad" if quiet and leased else "dim"),), width)


def panel(s: Snapshot, view: View, name: str, box: Box, now: float) -> list[Line]:
    """As many lines as the box is high, each as wide."""
    focused, inner, room = name == view.focus, max(0, box.width - 4), max(0, box.height - 2)
    edge = "accent" if focused else "dim"
    rows = PANELS[name](s, now, inner)
    at = view.cursor(len(rows)) if focused else 0
    first = max(0, min(at - room // 2, len(rows) - room))
    title = f" {NAMES.index(name) + 1} {name} {f'{at + 1}/' if focused and rows else ''}{len(rows)} "
    head = (("╭─", edge), (title, "title" if focused else ""), *note(s.agents, name))
    used = sum(len(text) for text, _ in head)
    lines: list[Line] = [fit((*head, ("─" * max(0, box.width - used - 1) + "╮", edge)), box.width)]
    for i in range(first, first + room):
        row = fit(rows[i] if i < len(rows) else (("none", "dim"),) if not rows and i == 0 else (), inner)
        if focused and rows and i == at:
            row = tuple((text, "selected") for text, _ in row)
        lines.append((("│ ", edge), *row, (" │", edge)))
    return [*lines, (("╰" + "─" * max(0, box.width - 2) + "╯", edge),)][:box.height]


def frame(s: Snapshot | None, view: View, now: float, error: str, width: int, height: int,
          text: str | None = None) -> list[Line]:
    """[height] lines of [width] cells. [text] is that of the open page, once it is read."""
    if s is None or width < 20 or height < 6:
        words = error or ("reading…" if s is None else "too small")
        return [fit(((words if y == 0 else "", "bad" if error else "dim"),), width) for y in range(height)]
    if view.page == CHAT:
        return [header(s, now, error, width), *chat(view, text, width, height - 2), fit(((CHAT_KEYS, "dim"),), width)]
    if view.page is not None:
        return [header(s, now, error, width), *sheet(view, text, width, height - 2), fit(((PAGE_KEYS, "dim"),), width)]
    rows: list[list[tuple[int, Line]]] = [[] for _ in range(height)]
    for name, box in places(s, view, width, height).items():
        for y, line in enumerate(panel(s, view, name, box, now), box.y):
            rows[y].append((box.x, line))
    for y, line in enumerate(above(s, now, width, height), 1):
        rows[y].append((0, line))
    body = [tuple(span for _, line in sorted(row, key=lambda r: r[0]) for span in line) for row in rows[1:-1]]
    return [header(s, now, error, width), *body, fit(((KEYS, "dim"),), width)]
