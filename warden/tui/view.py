"""What the person looks at, and what each key does to it."""

from collections.abc import Sequence
from dataclasses import dataclass, field, replace

from warden.tui.panels import NAMES

CHAT = ("chat", "planner")  # the page that is drawn by chat.py


@dataclass(frozen=True)
class View:
    focus: str = NAMES[0]
    zoomed: bool = False
    cursors: dict[str, int] = field(default_factory=dict)
    page: tuple[str, int | str] | None = None  # the panel and the thing that is shown in full
    top: int = 0  # the first line of the page that is in view
    typed: str = ""  # a message to the planner that is not sent yet

    def cursor(self, count: int) -> int:
        """Of the panel in focus, which may have got shorter."""
        return max(0, min(self.cursors.get(self.focus, 0), count - 1))


def moves(at: int, last: int, room: int) -> dict[str, int]:
    """Where each key goes from line [at]."""
    to = {"j": at + 1, "down": at + 1, "k": at - 1, "up": at - 1, "pgdn": at + room, " ": at + room, "pgup": at - room,
          "g": 0, "home": 0, "G": last, "end": last}
    return {key: max(0, min(line, last)) for key, line in to.items()}


def turn(view: View, key: str, count: int, room: int) -> View:
    """While a page is open. [count] is the number of its lines, and [room] how many of them fit."""
    if key in ("esc", "enter", "q"):
        return replace(view, page=None, top=0)
    last = max(0, count - room)
    return replace(view, top=moves(min(view.top, last), last, room).get(key, view.top))


def follow(view: View, old: dict[str, list], new: dict[str, list]) -> View:
    """Keeps each cursor on its thing, given the ids of each panel. One at the top stays there, to see what comes."""
    cursors = {}
    for name, at in view.cursors.items():
        item = old[name][at] if 0 < at < len(old[name]) else None
        cursors[name] = new[name].index(item) if item is not None and item in new[name] else at
    return replace(view, cursors=cursors)


def press(view: View, key: str, ids: list, room: int, names: Sequence[str] = NAMES) -> View | None:
    """None to quit. [ids] are of the panel in focus, [room] is how many of its lines fit,
    and [names] are the panels that there are."""
    at, here = view.cursor(len(ids)), names.index(view.focus)
    to = moves(at, max(0, len(ids) - 1), room)
    if key == "q":
        return None
    if key in to:
        return replace(view, cursors=view.cursors | {view.focus: to[key]})
    if key in ("tab", "l", "right"):
        return replace(view, focus=names[(here + 1) % len(names)])
    if key in ("backtab", "h", "left"):
        return replace(view, focus=names[here - 1])
    if key.isdigit() and 1 <= int(key) <= len(NAMES) and NAMES[int(key) - 1] in names:
        return replace(view, focus=NAMES[int(key) - 1])
    if key == "enter" and ids:
        return replace(view, page=(view.focus, ids[at]), top=0)
    if key == "s":
        return replace(view, page=("status", "latest first"), top=0)
    if key == "c":
        return replace(view, page=CHAT, top=0)
    if key == "z":
        return replace(view, zoomed=not view.zoomed)
    if key == "esc":
        return replace(view, zoomed=False)
    return view
